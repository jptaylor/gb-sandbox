# Neon

Postgres for an environment's `world` and `api` databases. Read `../AGENTS.md` first.

Steps 4, 6 and 7 have been run on a real Neon branch. Nobody has run the rest yet, so correct them as you go.

## What `gb` expects

- `database: external` for the environment in `deploy/environments.yaml`.
- `GB_DB_OWNER_URL` in `deploy/.env.<name>`: the owner's **direct** address, not the pooled one, because migrations and
  backups need a direct connection.

`gb db migrate` makes the databases and logins. Don't create them in Neon.

## Set up an environment

Use Neon's command line, 4.9.0 or newer (`neon --version`). Don't use its MCP server for this: it would put the
password in your conversation.

1. Ask the user to run `neon login`.
2. Agree the plan and region with the user: the region nearest the environment's world server. Then create one project.
   Without `--no-secrets` this prints the password.

   ```bash
   neon projects create --name gradient-bang-<name> --region-id <region> --no-secrets
   ```

3. Write the owner's address straight to the secrets file. This keeps any old address as a comment.

   ```bash
   (umask 077 && f=deploy/.env.<name> && touch $f && url=$(neon connection-string --project-id <id>) &&
     perl -pi -e 's/^(?=GB_DB_OWNER_URL=)/# /' $f && printf '\nGB_DB_OWNER_URL=%s\n' "$url" >> $f)
   ```

4. Run `gb setup --target <name>`. It adds the login passwords, and leaves the address alone.
5. Run `gb env check --target <name>`. It fails until every other secret is filled in too, apart from
   the agents' keys, which it only warns about.
6. Run `gb db status --target <name>`, which connects. It needs only the database secrets.
7. Ask the user, then run `gb db migrate --target <name>`. It creates the databases, logins and tables.

## TODO

- Correct the other steps once a project is made with them.
- Branches, which are instant copies: try each migration on a branch of `prod` before `prod` itself, over the direct
  address. Also Neon's own restore to a moment in the past, beside `gb db backup`.
