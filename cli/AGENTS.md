# `gb`

Sets up, checks, deploys and operates an environment, and serves the docs. Only that: tools for changing
the code are standard ones, set up at the root. `gb <command> --help` explains each command.

**Working today:** `setup` and `env`, `db status`, `migrate`, `sql` and `reset`, and on `local`, `up`, `logs` and
`down` for the docs and the databases. The rest print what they would do, then fail.

## Environments

`deploy/environments.yaml` says where each part runs, its version and its settings, for `local`, `dev` and
`prod`. `gb` turns that into environment variables. Parts read only those, never the file.

- A setting's default lives in that file and nowhere else. An environment lists only what it changes.
- A setting that several parts read is listed once, under all their names: `voice, text`.
- Secrets are named there. Their values live in `deploy/.env.<name>`, which Git ignores.
- A secret can name the environments that need it, with `only`. One read by `gb` never reaches a part.
- `gb` works out the addresses parts reach each other at, from each part's `url`.
- Clients aren't in it. Each keeps its own `.env`.
- Commands act on `local` unless you pass `--target`. A `protected` environment needs its name typed first.

`gb env show --target dev` shows every value and where it came from.

## Deploying

Separate from releasing. Put the versions in the file, then use `deploy --dry-run`, `deploy` and `status`, on `dev`
first and then `prod`. The world server deploys first and rolls back last.

Each part's `host` picks a module in `src/gb/hosts/`. Pipecat Cloud runs only `voice`, and reaches the world
server over the internet, so that needs a `wss://` address. Its guide is in `deploy/vendor/pipecat-cloud/`.

An environment's `database` is `docker`, which `gb` runs, or `external`, any Postgres whose owner's address is in
`GB_DB_OWNER_URL`. That owner is rarely a superuser, so test SQL for both kinds. `gb` never names or sets up a
database provider: follow its guide in `deploy/vendor/`. `docs/environments.md` has the logins.

## Layout

| To add | Touch |
|---|---|
| A command | `src/gb/main.py` |
| A host | A module in `src/gb/hosts/`, listed in its `__init__.py` |
| A database spec | A module in `src/gb/databases/`, listed in its `__init__.py` |
| An environment | A section in `deploy/environments.yaml`, its name in the `only` of each secret it needs, then `gb setup --target <name>` |

`src/gb/compose.py` runs `deploy/compose/local.yaml`: Postgres, the docs, and containers that run once, to apply
migrations or to run SQL as the owner of a Postgres elsewhere. `src/gb/attached.py` keeps it in a terminal.
`deploy/postgres` holds the SQL that creates the databases and logins, and the code that applies migrations and runs
queries. `pnpm check` there tests every migration, and needs Docker.

Everything printed goes through `src/gb/output.py`, so every command looks the same. Raise a `ConfigError` for anything
that goes wrong, and always say what to do about it. Check for a terminal before asking anything.

An installed `gb` acts on the checkout you are standing in: `src/gb/checkout.py`.
