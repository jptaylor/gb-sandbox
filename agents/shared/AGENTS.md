# Shared agent code

What the voice and text agents both use unchanged. Code that needs to know which agent it is in belongs in that
agent instead.

- Both agents cancel every task when the active session ends.
- The character is fixed for the session, so there are no tools to create or switch one.
- Tasks get their own module. It is given its world connection and limits, and never imports conversation code,
  so tasks could run on their own one day.

## Tools

`docs/agents/tools.md` shows how to add one, and lists them all from the code.

- A tool is a Pipecat direct function: one async function whose signature and docstring are its whole definition.
  Not Pipecat's `@tool`, which ties a tool to one class.
- A tool that several agents use is written once, in `src/gb_agents/tools`. It never knows which agent called it.
- Each agent has one plain list, `TOOLS`. Task agents have theirs in `src/gb_agents/tasks/tools.py`.
- The ship and world connection will arrive through Pipecat's `app_resources`.
- Use `@tool_options` only where a tool needs its own timeout or interruption.

**Stub.** The tools are placeholders, and nothing else is built here yet.
