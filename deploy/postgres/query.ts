// Runs one query that can only read.
import type postgres from "postgres";
import type { Sql } from "postgres";

export const MOST = 200; // rows worth printing
// Never shown. This stops accidents, not someone determined: the operator could reach them anyway.
const HIDDEN: Record<string, string[]> = {
  account: ["password", "access_token", "refresh_token", "id_token"],
  session: ["token"],
  verification: ["identifier", "value"],
};

export type Answer = { columns: string[]; rows: (string | null)[][]; more: boolean };

export async function query(sql: Sql, text: string): Promise<Answer> {
  // Postgres enforces both halves. Nothing can turn a read-only transaction back once it has begun
  // to read, and a prepared statement is only ever one, so none can follow it.
  return sql.begin("read only", async (tx) => {
    const secret = await tx<{ table: number; number: number }[]>`
      SELECT attrelid::int AS table, attnum AS number FROM pg_attribute
      JOIN jsonb_each(${tx.json(HIDDEN)}) AS hidden ON attrelid = to_regclass(quote_ident(hidden.key))
      WHERE hidden.value ? attname`;
    const found = tx.unsafe(text, [], { prepare: true }).raw().cursor(MOST + 1);
    for await (const rows of found) {
      const { columns } = rows as unknown as { columns: postgres.ColumnList<string> }; // its types forget
      const hide = columns.map((column) =>
        secret.some(({ table, number }) => table === column.table && number === column.number),
      );
      return {
        columns: columns.map(({ name }) => name),
        rows: rows
          .slice(0, MOST)
          .map((row) =>
            // Postgres's own text, because turning it into numbers and dates loses some of it.
            row.map((value: Buffer | null, at: number) =>
              value === null ? null : hide[at] ? "(hidden)" : value.toString(),
            ),
          ),
        more: rows.length > MOST,
      };
    }
    const { columns } = await tx.unsafe(text, [], { prepare: true }).describe(); // it found nothing
    return { columns: columns.map(({ name }) => name), rows: [], more: false };
  }) as Promise<Answer>;
}
