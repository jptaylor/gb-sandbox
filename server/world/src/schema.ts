// The world as saved. The world server keeps all of it in memory, and nothing else writes here.
//
// Changing this changes nothing by itself. `pnpm generate --name <what-changed>` writes the migration.
//
// Tables come with the features that use them. Columns are named as they are in the database.
import { sql } from "drizzle-orm";
import {
  bigint,
  boolean,
  check,
  index,
  integer,
  pgTable,
  smallint,
  text,
  timestamp,
  uniqueIndex,
} from "drizzle-orm/pg-core";

const big = () => bigint({ mode: "number" });
const time = () => timestamp({ withTimezone: true });

// One row. Whoever starts last raises the epoch. Every save checks it, so an older server can't
// overwrite a newer one.
export const world_lease = pgTable(
  "world_lease",
  {
    id: smallint().primaryKey().default(1),
    epoch: big().notNull(),
    holder: text().notNull(),
    acquired_at: time().notNull().defaultNow(),
    renewed_at: time().notNull().defaultNow(),
  },
  (t) => [check("world_lease_id_check", sql`${t.id} = 1`)],
);

// One row, about the game as a whole. Saved, so both survive a restart.
export const game = pgTable(
  "game",
  {
    id: smallint().primaryKey().default(1),
    maintenance: boolean().notNull().default(false), // true keeps players out and stops the heartbeat
    game_time: big().notNull().default(0), // milliseconds the heartbeat has run, ever
  },
  (t) => [check("game_id_check", sql`${t.id} = 1`)],
);

// The next id of each kind, so a deleted row's id is never used again.
export const id_counters = pgTable("id_counters", {
  entity: text().primaryKey(),
  next: big().notNull(),
});

export const characters = pgTable(
  "characters",
  {
    id: big().primaryKey(),
    rev: integer().notNull(), // counts the changes to this row
    user_id: text().notNull(), // the account, which the API's database holds
    name: text().notNull(),
    created_at: time().notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex("characters_name_key").on(sql`lower(${t.name})`),
    index("characters_user_idx").on(t.user_id),
  ],
);
