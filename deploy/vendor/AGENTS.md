# Vendors

How to set up the outside services an environment uses. Each has a folder here, with a guide for coding agents and any
scripts it needs. `gb` doesn't know about them. It only needs the settings and secrets they leave behind.

- Creating, resizing or deleting something can cost money or lose data. Say what you'll do, and get a yes first.
- Put settings in `deploy/environments.yaml` and secrets in `deploy/.env.<name>`. Write a secret straight to the file,
  and never print it, paste it in a chat or commit it.
- Finish with `gb check --target <name>`.
- To add a vendor, add a folder with an `AGENTS.md`. Keep its name out of every part's code, and out of `gb`.

| Folder | For |
|---|---|
| `neon` | The databases. What we recommend for `dev` and `prod` |

## Move a database

From one Postgres to another, without losing anything. `gb` can't back up, restore or deploy yet.

1. Set up the new place, but don't change `GB_DB_OWNER_URL` yet.
2. Stop the world and API containers on their server, so that nothing changes after the backup.
3. Run `gb db backup --target <name>`.
4. Put the new owner's address in `GB_DB_OWNER_URL`, then run `gb db restore <backup> --target <name>`.
5. Run `gb deploy world api --target <name>`. Restarting the old containers isn't enough: they keep the old address.
6. Delete the old database only when the user says so.
