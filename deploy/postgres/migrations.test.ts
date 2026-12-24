import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { cp, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, relative } from "node:path";
import { after, afterEach, before, beforeEach, test } from "node:test";
import { setTimeout } from "node:timers/promises";
import { promisify } from "node:util";

import postgres, { type Sql } from "postgres";

import { migrate, status } from "./migrations.ts";
import { MOST, query } from "./query.ts";

const run = promisify(execFile);
const SERVERS = join(import.meta.dirname, "../../server");
const PARTS = { world: "characters", api: "user" }; // and a table each must have

// A throwaway Postgres, on a port Docker picks.
let container = "";
let address = "";
let admin: Sql;
let sql: Sql;
let folder: string;
let count = 0;

before(async () => {
  const compose = join(import.meta.dirname, "../compose/local.yaml");
  const images = ["compose", "--file", compose, "config", "--images", "postgres"];
  const image = (await run("docker", images)).stdout.trim(); // the one `gb up` runs
  const options = ["--env", "POSTGRES_HOST_AUTH_METHOD=trust", "--tmpfs", "/var/lib/postgresql"];
  const args = ["run", "--detach", "--rm", "--publish", "127.0.0.1::5432", ...options, image];
  container = (await run("docker", args)).stdout.trim();
  const port = (await run("docker", ["port", container, "5432"])).stdout.trim();
  address = `postgresql://postgres@${port}`;
  admin = postgres(`${address}/postgres`, { max: 1 });
  for (let tries = 0; ; tries++) {
    try {
      await admin`SELECT 1`;
      break;
    } catch (error) {
      if (tries === 100) throw error;
      await setTimeout(100);
    }
  }
});

after(async () => {
  await sql?.end();
  await admin?.end();
  if (container) await run("docker", ["stop", "--time", "0", container]);
});

beforeEach(async () => {
  await sql?.end();
  const name = `test_${++count}`;
  await admin`CREATE DATABASE ${admin(name)}`;
  sql = postgres(`${address}/${name}`, { max: 2 });
  folder = await mkdtemp(join(tmpdir(), "migrations-"));
  await writeFile(join(folder, "0001_one.sql"), "CREATE TABLE one (id int);");
});

afterEach(() => rm(folder, { recursive: true }));

const tables = async () => {
  const rows = await sql<{ name: string }[]>`
    SELECT tablename AS name FROM pg_tables WHERE schemaname = 'public' ORDER BY 1`;
  return rows.map((row) => row.name).filter((name) => name !== "schema_migrations");
};

for (const [part, table] of Object.entries(PARTS)) {
  const ours = join(SERVERS, part, "migrations");

  test(`an empty database gets the ${part}'s tables, once`, async () => {
    const journal = await readFile(join(ours, "meta/_journal.json"), "utf8");
    const { entries }: { entries: { tag: string }[] } = JSON.parse(journal);
    const applied = await migrate(sql, ours);
    assert.deepEqual(applied, entries.map(({ tag }) => `${tag}.sql`));
    assert.ok(applied.includes("0000_init.sql"));
    assert.ok((await tables()).includes(table));
    if (part === "world") await sql`SELECT maintenance, game_time FROM game LIMIT 0`;
    assert.deepEqual(await migrate(sql, ours), []);
  });

  test(`the ${part}'s migrations include every change to its schema.ts`, async () => {
    // Drizzle writes a file for whatever is missing. If this fails, run `pnpm generate` there.
    await cp(ours, folder, { recursive: true });
    const cwd = join(SERVERS, part);
    const drizzle = join(cwd, "node_modules/.bin/drizzle-kit");
    const options = ["--dialect", "postgresql", "--schema", "src/schema.ts", "--out"];
    const args = ["generate", ...options, relative(cwd, folder)]; // it breaks absolute paths
    const { stdout } = await run(drizzle, args, { cwd });
    assert.match(stdout, /No schema changes/); // it also exits with 0 when it fails
  });
}

test("only new files are applied, in order", async () => {
  await migrate(sql, folder);
  await writeFile(join(folder, "0003_three.sql"), "CREATE TABLE three AS SELECT * FROM two;");
  await writeFile(join(folder, "0002_two.sql"), "CREATE TABLE two (id int);");
  assert.deepEqual(await migrate(sql, folder), ["0002_two.sql", "0003_three.sql"]);
});

test("a file that changed after it was applied is refused", async () => {
  await migrate(sql, folder);
  await writeFile(join(folder, "0001_one.sql"), "CREATE TABLE one (id bigint);");
  await assert.rejects(migrate(sql, folder), /0001_one.sql changed after it was applied/);
});

test("an applied file that has gone, or a new one before it, is refused", async () => {
  await migrate(sql, folder);
  await writeFile(join(folder, "0000_zero.sql"), "CREATE TABLE zero (id int);");
  await assert.rejects(migrate(sql, folder), /New files go after every applied one/);
  await rm(join(folder, "0000_zero.sql"));
  await rm(join(folder, "0001_one.sql"));
  await assert.rejects(migrate(sql, folder), /the next file here is missing/);
  assert.deepEqual(await tables(), ["one"]);
});

test("a migration that fails leaves nothing behind", async () => {
  await writeFile(join(folder, "0002_two.sql"), "CREATE TABLE two (id int); SELECT nonsense;");
  await assert.rejects(migrate(sql, folder), /nonsense/);
  assert.deepEqual(await tables(), []);
});

test("two runs at once take turns", async () => {
  const both = await Promise.all([migrate(sql, folder), migrate(sql, folder)]);
  assert.deepEqual(both.flat(), ["0001_one.sql"]);
});

test("status says what is applied and what is waiting, and changes nothing", async () => {
  assert.deepEqual(await status(sql, folder), { applied: [], pending: ["0001_one.sql"] });
  const [made] = await sql`SELECT to_regclass('schema_migrations') AS name`;
  assert.equal(made?.name, null);
  await migrate(sql, folder);
  await writeFile(join(folder, "0002_two.sql"), "CREATE TABLE two (id int);");
  const expected = { applied: ["0001_one.sql"], pending: ["0002_two.sql"] };
  assert.deepEqual(await status(sql, folder), expected);
  assert.deepEqual(await tables(), ["one"]);
  await writeFile(join(folder, "0001_one.sql"), "CREATE TABLE one (id bigint);");
  await assert.rejects(status(sql, folder), /changed after it was applied/);
});

for (const end of ["COMMIT", "/* x */ commit", "END", "ROLLBACK", "ABORT"]) {
  test(`a migration that ends the transaction with ${end} leaves nothing behind`, async () => {
    const body = `CREATE TABLE two (id int); ${end}; SELECT nonsense;`;
    await writeFile(join(folder, "0002_two.sql"), body);
    await assert.rejects(migrate(sql, folder), /^Error: 0002_two.sql: .*transaction/);
    assert.deepEqual(await tables(), []);
  });
}

test("a migration can hold a function, and a column with an awkward name", async () => {
  const body = `CREATE TABLE two (
    id int,
    commit text
  );
  CREATE FUNCTION f() RETURNS int LANGUAGE plpgsql AS $$ BEGIN RETURN 1; END $$;`;
  await writeFile(join(folder, "0002_two.sql"), body);
  assert.ok((await migrate(sql, folder)).includes("0002_two.sql"));
});

test("the running login can read what was applied, but not rewrite it", async () => {
  const [{ name } = { name: "" }] = await sql<{ name: string }[]>`SELECT current_database() AS name`;
  await sql`CREATE ROLE ${sql(name)}`;
  await sql`ALTER DEFAULT PRIVILEGES GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ${sql(name)}`;
  await migrate(sql, folder);
  const can = async (table: string, privilege: string) => {
    const [row] = await sql`SELECT has_table_privilege(${name}, ${table}, ${privilege}) AS yes`;
    return row?.yes;
  };
  assert.equal(await can("schema_migrations", "SELECT"), true);
  for (const change of ["INSERT", "UPDATE", "DELETE"]) {
    assert.equal(await can("schema_migrations", change), false);
    assert.equal(await can("one", change), true);
  }
});

test("a query gives its columns and rows, even when two share a name", async () => {
  await migrate(sql, folder);
  await sql`INSERT INTO one VALUES (1)`;
  const answer = await query(sql, "SELECT id AS a, NULL AS a FROM one");
  assert.deepEqual(answer, { columns: ["a", "a"], rows: [["1", null]], more: false });
  const none = await query(sql, "SELECT id FROM one WHERE false");
  assert.deepEqual(none, { columns: ["id"], rows: [], more: false });
  assert.deepEqual((await query(sql, "DO $$ BEGIN END $$")).columns, []);
  const many = await query(sql, "SELECT generate_series(1, 1000)");
  assert.deepEqual([many.rows.length, many.more], [MOST, true]);
});

test("a query shows values as Postgres writes them", async () => {
  const text = `SELECT 'infinity'::timestamptz, 'NaN'::float8, '2026-12-24'::date, '\\xdead'::bytea,
    ARRAY[1, 2], '2026-12-24 01:02:03.123456+00'::timestamptz AT TIME ZONE 'UTC'`;
  const { rows } = await query(sql, text);
  const last = "2026-12-24 01:02:03.123456";
  assert.deepEqual(rows, [["infinity", "NaN", "2026-12-24", "\\xdead", "{1,2}", last]]);
});

test("a query can't change anything", async () => {
  await migrate(sql, folder);
  await sql`INSERT INTO one VALUES (1)`;
  for (const text of [
    "DELETE FROM one",
    "SELECT 1; DELETE FROM one",
    "COMMIT; DELETE FROM one",
    "WITH gone AS (DELETE FROM one RETURNING *) SELECT * FROM gone",
    "SELECT set_config('transaction_read_only', 'off', false)",
    "DO $$ BEGIN COMMIT; DELETE FROM one; END $$",
    "DO $$ BEGIN SET TRANSACTION READ WRITE; DELETE FROM one; END $$",
  ]) {
    const why = /read-only transaction|read-write mode|multiple commands|transaction termination/;
    await assert.rejects(query(sql, text), why, text);
  }
  assert.equal((await sql`SELECT * FROM one`).length, 1);
});

test("a query never shows a password or a sign-in token", async () => {
  await migrate(sql, join(SERVERS, "api/migrations"));
  await sql`INSERT INTO "user" (id, name, email) VALUES ('u', 'Ada', 'ada@example.com')`;
  await sql`INSERT INTO account (id, account_id, provider_id, user_id, password, updated_at)
    VALUES ('a', 'a', 'credential', 'u', 'secret-hash', now())`;
  const all = await query(sql, "SELECT * FROM account");
  const renamed = await query(sql, "SELECT password AS harmless, access_token FROM account");
  assert.ok(!JSON.stringify(all).includes("secret-hash"));
  assert.deepEqual(renamed.rows, [["(hidden)", null]]);
});
