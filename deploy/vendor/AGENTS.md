# Vendors

How to set up the outside services an environment uses. Each has a folder here, with a guide for coding agents and any
scripts it needs. `gb` doesn't set them up. It only needs the settings and secrets they leave behind.

- Creating, resizing or deleting something can cost money or lose data. Say what you'll do, and get a yes first.
- Put settings in `deploy/environments.yaml` and secrets in `deploy/.env.<name>`. Never open that file, because
  it would show you every secret. Write to it with a command, and never print a secret, paste it in a chat or commit it.
  Many vendors' tools print secrets unless told not to, so check first.
- Finish with `gb env check --target <name>`.
- To add a vendor, add a folder with an `AGENTS.md`. Keep its name out of every part's code. `gb` may name a host, but
  never a database provider.

| Folder | For |
|---|---|
| `neon` | The databases. What we recommend for `dev` and `prod` |
| `pipecat-cloud` | The voice agent on `dev` and `prod` |

## Move a database

From one Postgres to another, without losing anything. **Don't start yet.** `gb` can't back up, restore or deploy, and
those commands only say what they would do. Before they are built, settle how to check the data before players return.

1. Set up the new place with its guide, but stop before the step that writes its address.
2. Stop the world and API containers on their server, so that nothing changes after the backup. `gb` has no command
   for that.
3. Run `gb db backup --target <name>`.
4. Write the new address with the command in the new vendor's guide. It must keep the old one as a comment.
5. Run `gb db restore <backup> --target <name>`. It creates the databases and logins first, and replaces both containers
   at the end, because the old ones keep the old address. Check the data is there.
6. Delete the old database, and its commented address, only when the user says so.
