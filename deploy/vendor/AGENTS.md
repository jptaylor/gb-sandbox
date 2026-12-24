# Vendors

How to set up the outside services an environment uses. Each has a folder here, with a guide for coding agents and any
scripts it needs. `gb` doesn't know about them. It only needs the settings and secrets they leave behind.

- Creating, resizing or deleting something can cost money or lose data. Say what you'll do, and get a yes first.
- Put settings in `deploy/environments.yaml` and secrets in `deploy/.env.<name>`. Write a secret straight to the file,
  and never print it, paste it in a chat or commit it. Many vendors' tools print secrets unless told not to, so check
  first.
- Finish with `gb check --target <name>`.
- To add a vendor, add a folder with an `AGENTS.md`. Keep its name out of every part's code, and out of `gb`.

| Folder | For |
|---|---|
| `neon` | The databases. What we recommend for `dev` and `prod` |

## Move a database

From one Postgres to another, without losing anything. **Don't start yet.** `gb` can't back up, restore or deploy, and
those commands only say what they would do.

1. Set up the new place with its guide, but stop before the step that writes its address.
2. Stop the world and API containers on their server, so that nothing changes after the backup. `gb` has no command
   for that.
3. Run `gb db backup --target <name>`.
4. In `deploy/.env.<name>`, turn the old `GB_DB_OWNER_URL` line into a comment and add the new one. Moving from `docker`,
   change the environment's `database` to `external` too.
5. Run `gb db restore <backup> --target <name>`. It creates the databases and logins first. Check the data is there.
6. Run `gb deploy world api --target <name>`. Restarting the old containers isn't enough: they keep the old address.
7. Delete the old database, and its commented address, only when the user says so.
