# World server

Owns the rules and the live world. Game rules live nowhere else. One long-lived process with its own database.

**Build the heartbeat before the first feature that needs it,** with a clock that tests can move by hand.

- Only commands, the heartbeat, lost connections and expired task leases may change game state. Operators
  send commands too.
- Save the current game time and store each in-game deadline in game time with the thing it belongs to.
  Use real time for sign-ins, connections, task leases, task limits and logs. End a task when its lease expires.
- For anything timed, describe freeze and restart behaviour in the plan or pull request. Test that game time
  stays still through maintenance and a restart, then resumes with the same deadlines.

**Stub.** Only the first tables are built, in `src/schema.ts`. Add others with the feature that uses them.
`docs/deployment/migrations.md` says how. Never edit a merged migration.
