# Databases

How to look inside one, and how to start again. The world server and the API each have [their
own](/environments#databases). [Migrations](/deployment/migrations) covers their structure. These commands act on
`local` unless you add `--target`.

## Ask it something

```bash
gb db sql "SELECT id, name FROM characters"
```

In a script it prints one line for each row, with tabs between the values. An empty value shows as `null`, and a tab
or line break inside one as `\t` or `\n`. This asks the world's. Add `--database api` for accounts:

```bash
gb db sql --database api 'SELECT name, email FROM "user"'
```

- **It can't change the data.** Postgres refuses anything that would. A slow or careless query can still hold up a
  running game, or even disconnect it, so take care on `prod`.
- **One query at a time,** for up to 30 seconds. It shows the first 200 rows.
- **Passwords and sign-in tokens show as `(hidden)`** in plain queries, to stop accidents. Working something out from
  one, or joining queries with `UNION`, still shows it.
- **Names, email addresses and other personal details do show,** so think about who can see your screen.

To see the tables:

```bash
gb db sql "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
```

`gb` never changes what's in a database for you. The world server keeps the world in memory, so it would miss the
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

- It always asks you to type the environment's name, and never runs on `prod`.
- It checks first that nothing is still connected, and stops if something is.
- If it's interrupted, a database may be missing. Running it again finishes the job.
- There's no way back, because it doesn't save a backup.

> [!NOTE] TODO
> Backups, restoring one, and saving one before a reset.
