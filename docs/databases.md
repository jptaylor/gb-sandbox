# Databases

How to look inside one, and how to start again. The world server and the API each have [their
own](/environments#databases). [Migrations](/deployment/migrations) covers their structure. These commands act on
`local` unless you add `--target`.

## Ask it something

```bash
gb db sql "SELECT id, name FROM characters"
```

Scripts get a header, then one line per row with tabs between fields. An empty string gives an empty field.
SQL NULL prints as `null`. Tabs and line breaks inside a field print as `\t` and `\n`. The default database is the
world's. Add `--database api` for accounts:

```bash
gb db sql --database api 'SELECT name, email FROM "user"'
```

- **It can't change the data.** Postgres refuses anything that would. A slow or careless query can still hold up a
  running game, or even disconnect it, so take care on `prod`.
- **One query at a time,** for up to 30 seconds. It shows the first 200 rows.
- **Masking only works when Postgres identifies the source column.** Direct password and sign-in token columns
  show as `(hidden)`. Whole rows, expressions, aggregates, `UNION` and errors can reveal the original values.
- **Names, email addresses and other personal details do show,** so think about who can see your screen.

To see the tables:

```bash
gb db sql "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
```

`gb` never edits what's in a database for you. The world server keeps the world in memory, so it would miss the
change, then overwrite it.

> [!NOTE] TODO
> Commands to change accounts, characters and maintenance mode, which need the API and the world server.

## Start again

```bash
gb db reset
```

This deletes **everything** in both databases and creates them again, empty, with every migration applied. To keep
everyone's accounts, reset only the world:

```bash
gb db reset world
```

> [!WARNING] Check which game you are resetting
> Check the destination before confirming. For external Postgres, `gb` shows the host, port and database names.
> A valid owner URL in the wrong file can point to another game with the same database owners.
> `gb` cannot tell those games apart.

Reset refuses any target with `protected: true`. Otherwise type the target name at the prompt or pass a matching
`--confirm <name>`. Before deleting anything, `gb` checks the required settings and secrets, builds the migration images
and checks database ownership and active connections. A later failure can leave a database missing or partly set up.
Fix the cause and rerun the reset only if the remaining data can still be discarded.

Before the drop, `gb` [saves a backup](/recovery) of both game databases that exist, even for a world-only reset.
It stops if that fails. [Restoring the backup](/recovery#restore-one) replaces every database it contains,
including accounts if the backup includes the API.
