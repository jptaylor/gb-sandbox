# Databases

The world server and the API each have a Postgres database. `local` runs Postgres in Docker, and `dev` and `prod`
use [Neon](https://neon.com). Parts don't know which: each gets one ordinary Postgres address.

| Login | Can | Who has it |
|---|---|---|
| Running, `world` or `api` | Read and write data | The part, inside its address |
| Migrating, `world_migrate` or `api_migrate` | Change the structure | `gb`, while it migrates |
| Owner | Create the databases and logins | `gb` |

## Set up Neon for an environment

1. Create one Neon project for the environment, in the same region as its world server.
2. Run `gb setup --target <name>`. It makes the passwords for the running and migrating logins.
3. Copy the owner's direct connection string from Neon, not the pooled one, into `GB_DB_OWNER_URL` in
   `deploy/.env.<name>`.
4. Run `gb check --target <name>`.

## Move off Neon

1. Add a module in `cli/src/gb/databases/` for the new place, listed in its `__init__.py`. For another managed
   Postgres, copying `neon.py` and changing its words is enough.
2. Stop the world and API containers on their server, so that nothing changes after the backup. `gb` can't do
   that yet. Then run `gb db backup --target <name>`.
3. Change `database:` for that environment and put the new owner's address in `GB_DB_OWNER_URL`.
4. Run `gb db restore <backup> --target <name>`. It creates the databases and logins first.
5. Run `gb deploy world api --target <name>`. Containers keep the address they were created with, so restarting
   the old ones would go back to Neon.

No part's code changes.
