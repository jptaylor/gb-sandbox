# Environments

An environment is one complete copy of the game. There are three.

| | `local` | `dev` and `prod` |
|---|---|---|
| World server and API | Docker, on your machine | Docker, on a server reached over SSH |
| Voice agent | Docker, on your machine | Pipecat Cloud |
| Text agent | Docker, on your machine | Doesn't run |
| Databases | Postgres in Docker | [Neon](https://neon.com) |
| Email | Caught by Mailpit, never sent | TODO: choose a service |

`prod` is protected: a command that changes it asks you to type its name first.

> [!WARNING] Early days
> `gb` can set up and check an environment today. It can't start or deploy the game yet, and the addresses for `dev`
> and `prod` are placeholders.

## Where values live

| Kind | Where | In Git? |
|---|---|---|
| Settings, hosts, addresses and versions | `deploy/environments.yaml` | Yes |
| Secrets, such as API keys | `deploy/.env.<name>`, such as `deploy/.env.local` | Never |
| A client's own settings | `.env` in that client's folder | Only its `.env.example` |

Parts never read these files. `gb` works out what each part needs and passes it on as environment variables, including
the addresses parts reach each other at.

## Set one up

```bash
gb setup
```

This creates `deploy/.env.local`, makes the secrets it can, and lists the ones to fill in. To see the result:

```bash
gb check          # is anything missing?
gb config voice   # every value voice gets, and where it came from
gb environment    # every environment, and where each part runs
```

Secrets are never printed. Add `--target dev` to act on another environment.

## Change a setting

Edit `deploy/environments.yaml`. A default goes under `defaults`, and an environment lists only what it changes. A name
that isn't under `defaults` is treated as a typo.

A setting's name starts with who reads it: `GB_` for the world server or several parts, and `API_`, `VOICE_` or `TEXT_`
for one part.

## Databases

The world server and the API each have a Postgres database. `local` runs Postgres in Docker, and `dev` and `prod`
use [Neon](https://neon.com). Parts don't know which: each gets one ordinary Postgres address.

| Login | Can | Who has it |
|---|---|---|
| Running, `world` or `api` | Read and write data | The part, inside its address |
| Migrating, `world_migrate` or `api_migrate` | Change the structure | `gb`, while it migrates |
| Owner | Create the databases and logins | `gb` |

### Set up Neon for an environment

1. Create one Neon project for the environment, in the same region as its world server.
2. Run `gb setup --target <name>`. It makes the passwords for the running and migrating logins.
3. Copy the owner's direct connection string from Neon, not the pooled one, into `GB_DB_OWNER_URL` in
   `deploy/.env.<name>`.
4. Run `gb check --target <name>`.

### Move off Neon

1. Add a module in `cli/src/gb/databases/` for the new place, listed in its `__init__.py`. For another managed
   Postgres, copying `neon.py` and changing its words is enough.
2. Stop the world and API containers on their server, so that nothing changes after the backup. `gb` can't do
   that yet. Then run `gb db backup --target <name>`.
3. Change `database:` for that environment and put the new owner's address in `GB_DB_OWNER_URL`.
4. Run `gb db restore <backup> --target <name>`. It creates the databases and logins first.
5. Run `gb deploy world api --target <name>`. Containers keep the address they were created with, so restarting
   the old ones would go back to Neon.

No part's code changes.

## The whole file

<<< ../deploy/environments.yaml
