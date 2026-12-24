# Migrations

A migration is a file of SQL that changes a database's structure, such as adding a column. Every environment gets the
same files in the same order, so `local`, `dev` and `prod` end up the same.

## How they work

Each part owns its database, so each keeps its own tables and migrations. The world's are in `server/world`, and the
API's are in `server/api`:

| In each | What it is |
|---|---|
| `src/schema.ts` | The tables as they should be, in TypeScript. This is the one you edit |
| `migrations/*.sql` | The steps that get a database there, applied in the order of their names |
| `migrations/meta/` | [Drizzle](https://orm.drizzle.team)'s record of the last step, for working out the next one |

Drizzle compares `schema.ts` with its record and writes the SQL. We apply it with our own code, in
`deploy/postgres`, because Drizzle's skips a file that was edited, or that arrived late from another branch, and still
reports success. Ours refuses.

- **All or nothing.** New files are applied in one transaction, so a failure changes nothing.
- **Once each.** The database remembers what it has had, in a table called `schema_migrations`.
- **Never edited.** Once a file has been merged, put any correction in a new one.
- **With their own login.** Migrations use one that can change the structure. A running part's
  [login](/environments#databases) can't.

Migrations never add game data, because they run on `prod` too.

## Make one

This is for the world. For the API, use `server/api` and `gb up api`.

1. Change the tables in `server/world/src/schema.ts`.
2. Write the migration, named after what changed:

   ```bash
   cd server/world
   pnpm install
   pnpm generate --name add_ship_colour
   ```

3. Read the new file in `migrations/`. Look for anything that deletes data, or that fails when a table already has rows,
   such as a new column that is `NOT NULL` without a default.
4. Run `gb up world` to apply it on your machine.
5. Commit all of it together: `schema.ts`, the SQL and `migrations/meta/`.

Some cases need more care:

- **Renaming.** Drizzle can't tell a rename from a deletion and something new, so it asks, and its first choice deletes
  the data. Check that the SQL says `RENAME`. It only asks in a real terminal, so a coding agent has to start one from a
  script to answer.
- **Something Drizzle can't describe,** or a change to the data itself. `pnpm generate --custom --name <what>` starts an
  empty file for you to write. Each file already runs in a transaction, so leave out `COMMIT` and savepoints.
- **Two branches each added one.** Git shows a conflict in `migrations/meta/`. Keep the other branch's files, delete
  yours, and generate it again.

If you forget to generate one, the checks fail.

## Apply them

`gb up world` applies whatever is waiting. To do only that, for every database:

```bash
gb db migrate
```

For another environment, name it. `prod` also asks you to type its name:

```bash
gb db migrate --target prod
```

It uses the files in your checkout, so be on the version that will run there. Both ways create any database or login
that's missing.

> [!NOTE] TODO
> Deploying will apply them before the new version starts, on `dev` first and then `prod`. This will also cover trying
> one on a copy of `prod`, and going back.

## Check an environment

```bash
gb db status
```

This changes nothing. Add `--target prod` to check `prod`. It lists each migration as `applied` or `waiting`:

```text
world database
✓  applied  0000_init.sql
·  waiting  0001_maintenance.sql
api database
!  not created yet. Create it with: gb up api
```

It compares the database with the files in your checkout, so be on the version you're asking about.

## When one is refused or fails

Nothing was changed in that database, and the reason is printed.

| It says | Do this |
|---|---|
| A file changed after it was applied | Put the file back as it was, and the change in a new migration |
| The database has had a file that isn't next here | You may be on an older branch, or one from another branch was applied first. Switch to a branch that has it, or generate yours again so it comes last |
| An error from Postgres | If the file has never been merged or applied anywhere, fix it and try again |

On `local`, trying an unfinished migration often leads to the first two. The quickest way out is to
[start again](/databases#start-again) with `gb db reset`.

On `prod`, `gb db migrate` saves a backup first when something is waiting, and stops if that fails. If a migration
turns out to be wrong after it's applied, [restore that backup](/recovery#restore-one).
