// Applies a part's new migrations. Given `status` it only lists them, and given `query` it runs the
// one in GB_QUERY. `gb` runs this.
import { join } from "node:path";

import postgres from "postgres";

import { migrate, status } from "./migrations.ts";
import { query } from "./query.ts";

const address = process.env.GB_MIGRATE_URL;
if (!address) throw new Error("GB_MIGRATE_URL isn't set.");
const folder = join(import.meta.dirname, "migrations");
const sql = postgres(address, { max: 1, onnotice: ({ message }) => console.error(message) });
try {
  if (process.argv[2] === "query") {
    await sql`SET statement_timeout = '30s'`;
    console.log(JSON.stringify(await query(sql, process.env.GB_QUERY ?? "")));
  } else if (process.argv[2] === "status") {
    const { applied, pending } = await status(sql, folder);
    for (const name of applied) console.log(`applied  ${name}`);
    for (const name of pending) console.log(`waiting  ${name}`);
  } else {
    const applied = await migrate(sql, folder);
    console.log(applied.length ? `applied ${applied.join(", ")}` : "no new migrations");
  }
} catch (error) {
  // Only the message. The whole error can hold the address, with its password.
  console.error(error instanceof Error ? error.message : "Postgres gave no reason.");
  process.exitCode = 1;
} finally {
  await sql.end();
}
