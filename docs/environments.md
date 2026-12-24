# Environments

An environment is one complete copy of the game. The example file defines three.

| | `local` | `dev` and `prod` |
|---|---|---|
| World server and API | Docker, on your machine | Docker, on a server reached over SSH |
| Voice agent | Docker, on your machine | Pipecat Cloud |
| Text agent | Docker, on your machine | Doesn't run |
| Databases | Postgres in Docker | External Postgres. See [Databases](#databases) |
| Email | Caught by Mailpit, never sent | TODO: choose a service |

`protected: true` requires confirmation for migration and blocks reset. The example sets it on `prod`.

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
gb env show voice   # settings, their sources and secret status
gb env              # every environment, and where each part runs
```

Secrets are never printed. Add `--target dev` to act on another environment.

## Change a setting

Edit `deploy/environments.yaml`. A default goes under `defaults`, and an environment lists only what it changes. A name
that isn't under `defaults` is treated as a typo. List all readers of a shared setting together in one group.
A part can override an environment's value.

Keep credentials out of public URLs. Use `ws://` or `wss://` for the world server and an HTTP(S) origin without
a path or trailing slash for the API. Hosted voice needs an HTTPS start URL and a `wss://` world address.
`gb` derives the connection variables, so leave them out of defaults and secrets.

A setting's name starts with who reads it: `GB_` for the world server or several parts, and `API_`, `VOICE_` or `TEXT_`
for one part.

## Databases

The world server and the API each have a Postgres database. With `database: docker`, `gb` runs Postgres itself.
For `database: external` use Postgres 17 or newer. Set `GB_DB_OWNER_URL` to a direct, unpooled connection to a separate
database on that server.
Reserve `world` and `api` for the game and all four login names below for `gb`. Each running or migrating login can
connect only to its own game database.

| Login | Can | Who has it |
|---|---|---|
| Running, `world` or `api` | Read and write data | The part, inside its address |
| Migrating, `world_migrate` or `api_migrate` | Change the structure | `gb`, while it migrates |
| Owner | Create the databases and logins | `gb` |

The external owner needs permission to create databases, manage these logins and join the migrating roles.
Check the template's `public` schema privileges. Migrating roles need to create objects there. Running roles need
usage only. Older templates may grant everyone [creation rights](https://www.postgresql.org/docs/18/ddl-schemas.html#DDL-SCHEMAS-PRIV).
Restrict access to Postgres logs. Even when `psql` sends only password verifiers, statement and error logs may
contain those verifiers.

With the default local setup, `gb up world` or `gb up api` starts Postgres and creates that part's database. Data
stays until you [reset it](/databases#start-again) or delete the Docker volume. Use `gb db migrate --target <name>`
to set up both databases. [Migrations](/deployment/migrations) explains how this affects existing passwords and tables.

`gb` and the parts always encrypt the connection to a Postgres elsewhere and check who it's from, even if its address
asks for less. Its certificate has to come from a public authority. `sslmode=disable` at the end of the address turns
that off, for a private network.

### Docker and other checkouts

Check `docker context show` and any Docker environment overrides before running `gb`. The selected daemon runs the
helpers even for external databases and receives credentials. Use only a daemon you trust.

On the same daemon, checkouts share the default Compose project, including the Postgres volume and migration
image tags. Different target names don't isolate them. For an independent second checkout, set a distinct
`COMPOSE_PROJECT_NAME` consistently for every command there. The fixed ports still conflict if both copies run.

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
