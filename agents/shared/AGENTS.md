# Shared agent code

What the voice and text agents both use unchanged. Code that needs to know which agent it is in belongs in that
agent instead.

- Both agents cancel every task when the active session ends.
- The character is fixed for the session, so there are no tools to create or switch one.
- Tasks get their own module. It is given its world connection and limits, and never imports conversation code,
  so tasks could run on their own one day.

**Stub.** Nothing is built here yet.
