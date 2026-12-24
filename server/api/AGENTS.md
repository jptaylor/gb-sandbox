# API

Everything before an active session: sign-in, characters, play tokens and starting the agent. Has its own
database.

- Sign-in is Better Auth, with email and password and a confirmed address. There are no guests.
- Characters belong to the world server. Ask it for them, and check the chosen one belongs to the account.

**Stub.** Only the sign-in tables are built, in `src/schema.ts`. Better Auth decides their shape, so check them against
its generator when you upgrade it. `docs/deployment/migrations.md` says how to change them. Never edit a merged
migration.
