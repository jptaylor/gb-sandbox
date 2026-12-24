# Neon

Postgres for an environment's `world` and `api` databases. Read `../AGENTS.md` first.

**Stub.** These steps are the plan. Nobody has run them yet, so correct them as you go.

## What `gb` expects

- `database: external` for the environment in `deploy/environments.yaml`.
- `GB_DB_OWNER_URL` in `deploy/.env.<name>`: the owner's **direct** address, not the pooled one, because migrations and
  backups need a direct connection.

`gb` makes the databases and logins itself. Don't create them in Neon.

## Set up an environment

1. Use Neon's own MCP server, skill or command line, whichever you have. The user signs in, not you.
2. Create one project for the environment, in the region nearest its world server.
3. Run `gb setup --target <name>`. It makes the login passwords and leaves `GB_DB_OWNER_URL` empty.
4. Fill in `GB_DB_OWNER_URL`.
5. Run `gb check --target <name>`. It checks the address is there, but can't connect yet.

## TODO

- The exact commands, once the first environment is set up.
- Branches for trying out migrations, backups and restores.
