# Backups and recovery

How to save the databases, and put them back when something goes wrong. These commands act on `local` unless you add
`--target`.

## Save a backup

```bash
gb db backup --target prod
```

This copies both databases to a folder in `backups/` in your checkout, named after the environment and the time, such as
`prod-2026-12-24-093000`. The game can keep running.

- **Look after it.** It holds players' email addresses and password hashes. Git ignores the folder and only you can
  read it. Copy it somewhere safe if you need it to outlive your machine.
- **It's saved in the checkout you're in.** Deleting a Git worktree deletes the backups in it, without a warning.
- **Nothing deletes old ones.** Delete the ones you no longer need.
- **The two are saved one after the other.** If someone signs up or makes a character in that moment, one database may
  know about it and the other not. Stop the game first when that matters.

`gb` also saves one by itself, and stops if it can't, before:

- `gb db restore`
- `gb db reset`
- `gb db migrate` on any protected target when an existing database has pending SQL

> [!NOTE] TODO
> Backups on a schedule. Until then, they happen only when you run one of these.

## Restore one

Restoring replaces everything in the databases, so anything that happened after the backup is lost.

1. Stop the world server and the API. It refuses while anything is connected, and keeps them out while it works.
2. Verify the destination and recover the intended secrets file. Restore sets the login passwords from it.
   Confirm by typing the target name or passing a matching `--confirm` flag.

   ```bash
   gb db restore prod-2026-12-24-093000 --target prod
   ```

3. Look at what came back:

   ```bash
   gb db sql "SELECT count(*) FROM characters" --target prod
   ```

4. If the backup is older than your checkout, apply what's missing with `gb db migrate --target prod`.
5. Start the world server and the API, then turn maintenance mode off.

> [!NOTE] TODO
> Commands to stop and start the parts on a server, and to turn maintenance mode off. They need the world server.

What to expect:

- **If it fails or you stop it partway, nothing is replaced.** It loads the backup beside the databases you have, and
  swaps them only once everything is in. The swap takes a moment and can't be stopped. If the connection is lost right
  then, it tells you to look.
- **The world comes back in maintenance mode,** which keeps players out until you've looked.
- **What you replaced was saved first,** so you can go back to that the same way.
- **You can restore into another environment,** such as `prod` into `local` to look into a problem. Players' details
  come with it. If Postgres there is an older version, it may refuse the backup, and nothing is replaced.
- **If a part can't connect afterwards,** check the destination and secrets file first. An interrupted restore
  can also leave a database closed. `gb db migrate --target prod` or `gb up world api` on `local` reopens it
  and [sets the login passwords](/deployment/migrations#apply-them).
- **If what's there is too damaged to save, it stops.** As the owner, rename that database out of the way, such as with
  `ALTER DATABASE world RENAME TO world_damaged`, then restore again.
