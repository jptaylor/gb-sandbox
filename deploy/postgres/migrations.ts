import { createHash } from "node:crypto";
import { readdir, readFile } from "node:fs/promises";
import { join } from "node:path";

import type { ISql, Sql } from "postgres";

const LOCK = 472011; // any number, as long as every runner uses the same one

type File = { name: string; body: string; checksum: string };

/** Which of the files in `folder` this database has had, and which are waiting. Changes nothing. */
export async function status(sql: Sql, folder: string) {
  const files = await read(folder);
  const [table] = await sql`SELECT to_regclass('schema_migrations') IS NOT NULL AS exists`;
  const pending = table?.exists ? await waiting(sql, files) : files;
  return {
    applied: names(files.slice(0, files.length - pending.length)),
    pending: names(pending),
  };
}

/**
 * Applies the files that are waiting, in order, and returns their names. All of them are applied or
 * none are.
 */
export async function migrate(sql: Sql, folder: string): Promise<string[]> {
  const files = await read(folder);
  return sql.begin(async (tx) => {
    await tx`SELECT pg_advisory_xact_lock(${LOCK})`; // two runners at once take turns
    await tx`SET LOCAL client_min_messages = warning`;
    await tx`CREATE TABLE IF NOT EXISTS schema_migrations (
      name text PRIMARY KEY,
      checksum text NOT NULL,
      applied_at timestamptz NOT NULL DEFAULT now()
    )`;
    // The running login has the database's name. It can use every other table, but not rewrite this.
    const [running] = await tx`SELECT rolname FROM pg_roles WHERE rolname = current_database()`;
    if (running) {
      await tx`REVOKE INSERT, UPDATE, DELETE ON schema_migrations FROM ${tx(running.rolname)}`;
    }
    const pending = await waiting(tx, files);
    for (const { name, body, checksum } of pending) {
      // Run from inside a block, because there Postgres refuses to end the transaction halfway.
      await tx`SELECT set_config('gb.migration', ${body}, true)`;
      try {
        await tx`DO $$ BEGIN EXECUTE current_setting('gb.migration'); END $$`;
      } catch (error) {
        throw new Error(`${name}: ${error instanceof Error ? error.message : error}`);
      }
      await tx`INSERT INTO schema_migrations (name, checksum) VALUES (${name}, ${checksum})`;
    }
    return names(pending);
  });
}

async function read(folder: string): Promise<File[]> {
  const sorted = (await readdir(folder)).filter((name) => name.endsWith(".sql")).sort();
  return Promise.all(
    sorted.map(async (name) => {
      const body = await readFile(join(folder, name), "utf8");
      return { name, body, checksum: createHash("sha256").update(body).digest("hex") };
    }),
  );
}

/** The files after the last applied one. Refuses if an applied file has changed, moved or gone. */
async function waiting(sql: ISql, files: File[]): Promise<File[]> {
  const applied = await sql<{ name: string; checksum: string }[]>`
    SELECT name, checksum FROM schema_migrations ORDER BY name COLLATE "C"`;
  for (const [index, row] of applied.entries()) {
    const file = files[index];
    if (file?.name !== row.name) {
      throw new Error(
        `This database has had ${row.name}, but the next file here is ${file?.name ?? "missing"}. ` +
          "New files go after every applied one.",
      );
    }
    if (file.checksum !== row.checksum) {
      throw new Error(`${row.name} changed after it was applied. Put the change in a new file.`);
    }
  }
  return files.slice(applied.length);
}

const names = (files: File[]) => files.map(({ name }) => name);
