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

**Don't start yet.** Deployment is still a preview. A move must stop writes before backup,
keep the old address as a comment in the secrets file, restart both parts and verify the data before players
return. Agree how to verify it first. Keep the old database and address until the user approves removal.
