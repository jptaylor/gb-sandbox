# World server

Owns the rules and the live world. Game rules live nowhere else. One long-lived process with its own database.

**Build the heartbeat before the first feature that needs it,** with a clock that tests can move by hand.

- Ends a task when its lease runs out, which covers an agent that crashed.
- Lists and creates characters for the API, whose service token allows nothing else.

**Stub.** Only the first tables are built, in `src/schema.ts`. Add others with the feature that uses them.
`docs/deployment/migrations.md` says how. Never edit a merged migration.
