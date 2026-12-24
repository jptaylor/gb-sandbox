# World server

Owns the rules and the live world. Game rules live nowhere else. One long-lived process with its own database.

**The heartbeat is the heart of this part.** Every system that takes time runs on it, and none keeps its own timer.
`RULES.md` has the rules. Build it before the first feature that needs it, with a clock that tests can move by hand.

- Ends a task when its lease runs out, which covers an agent that crashed.
- Lists and creates characters for the API, whose service token allows nothing else.

**Stub.** Nothing is built here yet.
