# Rules

Read these before you write or review code here. They cover what needs judgement, and
linting and tests cover the rest. `GLOSSARY.md` says what our words mean, such as part and setting.

If a task seems to need a rule broken, ask the user first. When you review, check the change against
every rule, and report each break with the rule's name and the line.

## Values

**Every value has one home.** Use the first line that fits.

| Kind of value | Home |
|---|---|
| A game rule, such as how many corp ships a member can have | One place in `server/world`. Everyone else asks the world server |
| Part of the protocol, such as the largest message | `packages/protocol` |
| It differs by environment, more than one folder uses it, or whoever runs the game would tune it, such as how long a task can run | `deploy/environments.yaml` |
| Several files in one folder use it | One place in that folder |
| Only one file uses it | That file |

- Look for: a limit, time, price, URL or model name typed at the top of a file, a second default for the
  same setting, or a game rule written into a prompt.

**A setting's name says who reads it.** Start with the reader, then say what it controls, then the unit
if it has one: `GB_RESUME_GRACE_MS`, `GB_TASK_MAX_SECS`. Use that one name in the file, the code and the
docs.

| Starts with | Read by |
|---|---|
| `GB_` | The world server, more than one part, or `gb` itself |
| `API_`, `VOICE_`, `TEXT_` | Only that part |
| The name it came with, such as `OPENAI_API_KEY` | A provider or library that expects it |

**Clients keep their own settings.** They are exempt from the two rules above. A client's settings live
in its own `.env`, with a committed `.env.example`, and never in `deploy/environments.yaml`.

- Players can read everything in the web client, so nothing secret goes in its `.env`.
- Game rules still come from the world server.

## Where code goes

**Game logic lives only in `server/world`.** Everything else shows what the world server tells it. If a
client or agent needs an answer, such as combat odds, it asks.

- Look for: a price, chance, limit or permission worked out in a client or agent.

**Look for an existing helper before you write one.** When a second folder needs it, move it instead of
copying it: to `agents/shared` for agents, `packages/sdk` for Python that talks to the game, or
`packages/protocol` for anything about messages.

- Look for: a function that does the same job as another under a different name.

**Game state changes only through commands, the heartbeat, lost connections and expired task leases.** Operators use
commands too: `gb call`, not the database.

**Only the heartbeat moves game time.** It belongs to the world server. Anything that takes time saves when it is due,
in game time, with the thing it belongs to. The heartbeat acts on it, then everyone who may know is told. The current
game time is saved too. Real time is only for the world outside the game: sign-ins, connections, task leases and limits,
and logs.

- Look for: the system clock, a sleep, a timer or a cron job used for something in the game, a due time kept only in
  memory, or a loop in any part that asks whether something has happened yet.

**Anything that takes time must survive the heartbeat stopping.** It can freeze for maintenance or a restart, then carry
on. Say in the plan or pull request what that does to it, and test it.

**Voice and text never cater for each other.** `agents/shared` holds only what both use unchanged. If shared
code starts needing to know which agent it is in, split it completely.

- Look for: `text_only`, `if voice` or any other switch between the two.

**`gb` is only for running the game and its docs:** setting up, checking, deploying and operating an
environment, running a part from source, and serving the docs. For linting, tests, hooks and releases, use a
standard tool and set it up in the root `pyproject.toml` or `.config/lefthook.yml`. Don't write our own.

- Look for: a `gb` command that only makes sense to someone editing this repository, or a script that does
  what a standard tool already does.

**Tokens and secrets stay on servers,** out of browser responses and logs.

## Ask first

**Ask before adding a dependency or an outside service.** Say what it's for, and what it would take to
do without it.

**Ask before anything that's hard to undo:** deleting or rewriting stored data, or a protocol change that
isn't an optional addition.

Say in the commit message that the user agreed. When you review and can't see that they did, report it.

## Finishing well

**Fix the cause.** Skipping a test, hiding an error or adding a fallback leaves the problem in place.

**Go easy on the user's machine.** They are working on it too. Never load it on purpose, such as with busy loops
or by running a suite over and over to catch a flaky test. Reason about it instead, or write a load test, which
belongs in `tests/` and runs only when the user asks. Anything you start in the background has its own time limit,
and is gone before you finish.

**Replacing something includes deleting the old version,** with its settings, tests and docs.

**Keep guides terse.** Every agent pays for them. `AGENTS.md` says what goes where.

- Look for: a line in a guide that repeats another, or that the code already shows.

**Stay on the task.** Report other problems you notice, and leave them for the user to decide.
