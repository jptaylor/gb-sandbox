# World server

Owns the rules and the live world. Game rules live nowhere else. One long-lived process with its own database.

- Ends a task when its lease runs out, which covers an agent that crashed.
- Lists and creates characters for the API, whose service token allows nothing else.

**Stub.** Nothing is built here yet.
