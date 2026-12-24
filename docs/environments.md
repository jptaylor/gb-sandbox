# Environments

An environment is one complete copy of the game. There are three.

| | `local` | `dev` and `prod` |
|---|---|---|
| World server and API | Docker, on your machine | Docker, on a server reached over SSH |
| Voice agent | Docker, on your machine | Pipecat Cloud |
| Text agent | Docker, on your machine | Doesn't run |
| Databases | Postgres in Docker | Any Postgres you choose. See [Using Neon](#using-neon) |
| Email | Caught by Mailpit, never sent | TODO: choose a service |

`prod` is protected: a command that changes it asks you to type its name first.

> [!WARNING] Early days
> `gb` can set up and check an environment today, and create and migrate its databases. It can't start or deploy the
> game yet, and the addresses for `dev` and `prod` are placeholders.

## Where values live

| Kind | Where | In Git? |
|---|---|---|
| Settings, hosts, addresses and versions | `deploy/environments.yaml` | Yes |
| Secrets, such as API keys | `deploy/.env.<name>`, such as `deploy/.env.local` | Never |

Parts never read these files. `gb` works out what each part needs and passes it on as environment variables, including
the addresses parts reach each other at.

## Set one up

```bash
gb setup
```

This creates `deploy/.env.local`, makes the secrets it can, and lists the ones to fill in. To see the result:

```bash
gb env check        # is anything missing?
gb env show voice   # every value voice gets, and where it came from
gb env              # every environment, and where each part runs
```

Secrets are never printed. Add `--target dev` to act on another environment.

## Change a setting

Edit `deploy/environments.yaml`. A default goes under `defaults`, and an environment lists only what it changes. A name
that isn't under `defaults` is treated as a typo.

A setting's name starts with who reads it: `GB_` for the world server or several parts, and `API_`, `VOICE_` or `TEXT_`
for one part.

## Databases

The world server and the API each have a Postgres database. On `local`, `gb` runs Postgres in Docker. Anywhere else it
can be any Postgres from version 17 on: `gb` only needs its owner's address, in `GB_DB_OWNER_URL`. There are three
kinds of login. Of the game's databases, all but the owner can connect only to their own part's.

| Login | Can | Who has it |
|---|---|---|
| Running, `world` or `api` | Read and write data | The part, inside its address |
| Migrating, `world_migrate` or `api_migrate` | Change the structure | `gb`, while it migrates |
| Owner | Create the databases and logins | `gb` |

`gb up world` or `gb up api` starts Postgres on `local` and creates that part's database. It keeps its data until you
[reset it](/databases#start-again) or delete the Docker volume. Anywhere else, `gb db migrate --target <name>` creates
both. [Migrations](/deployment/migrations) covers the tables inside.

`gb` and the parts always encrypt the connection to a Postgres elsewhere and check who it's from, even if its address
asks for less. Its certificate has to come from a public authority. `sslmode=disable` at the end of the address turns
that off, for a private network.

### Using Neon

We recommend [Neon](https://neon.com) for `dev` and `prod`. It's ordinary Postgres that someone else keeps running, and
nothing in the game depends on it.

To get started, create a Neon account, then ask your coding agent:

> Set up Neon for dev

It follows the guide in `deploy/vendor/neon`: it creates the project, puts the address in `deploy/.env.dev` and checks
the result. It asks before creating anything.

> [!NOTE] TODO
> Setting up the databases with it has been tried on Neon. Creating the project hasn't.

## The whole file

<<< ../deploy/environments.yaml
