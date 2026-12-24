# `gb`

Sets up, checks, deploys and operates an environment, and serves the docs. Only that: tools for changing
the code are standard ones, set up at the root. `gb <command> --help` explains each command.

**Working today:** `setup` and `env`, everything in `db`, and on `local`, `up`, `logs` and `down` for the docs and the
databases. The rest print what they would do, then fail.

## Environments

`gb` turns `deploy/environments.yaml` and `deploy/.env.<name>` into environment variables. Parts read only those.
See `docs/environments.md` for setup. `gb env show` shows settings and secret status.

- Define each default once under all its readers. Environments list only overrides.
- Name settings consistently in YAML, code and docs. Use `GB_` for the world server, shared settings and
  `gb`, or `API_`, `VOICE_` or `TEXT_` for one part. End with the unit where applicable, as in
  `GB_TASK_MAX_SECS`. Keep names providers and libraries require.
- Only `gb` reads the database secrets. Give each part just its own runtime connection URL.
- Protection depends on `protected`, regardless of the environment name.

## Deploying

Deploy and status are previews. The world server will deploy first and roll back last.

Each part's `host` picks a module in `src/gb/hosts/`. Pipecat Cloud runs only `voice`, and reaches the world
server over the internet, so that needs a `wss://` address. Its guide is in `deploy/vendor/pipecat-cloud/`.

An environment's `database` is `docker`, which `gb` runs, or `external`, Postgres 17+ with a direct owner address in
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
