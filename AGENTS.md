# Gradient Bang

A multiplayer space trading game you play by talking to an AI agent. The player says what they want, the
agent turns it into commands, and one server decides what happens.

> **Early days.** Parts are built one at a time. A folder whose `AGENTS.md` says **Stub** has no real code yet. In
> `gb`, choosing and checking an environment work, and so do the docs and the databases on `local`. Running, deploying
> and operating the game don't yet.

## What to open, and when

Open these only when the task needs them.

| When | Open |
|---|---|
| Before you change a folder | Its own `AGENTS.md` |
| Before you write or review code | `RULES.md` |
| You meet or need a project word | Search `GLOSSARY.md` for it. Don't read it all |
| Before you start a piece of work | The list of files in `plans/`, then the one that covers it |
| Planning | The `plans` skill |
| Any Git or GitHub action, however it's worded | The `git` skill |
| Reviewing | The `review-changes` skill |
| Settings, secrets, hosts, databases or deploying | `cli/AGENTS.md` |

Skills are in `.agents/skills/`.

## How it works

<!-- #region how -->
1. The player signs in on the **API** and picks or creates a character. The API asks the world server for the
   characters, and checks that the chosen one belongs to the account.
2. The API issues a play token and starts a voice or text **agent** with that character.
3. The agent connects to the **world server**, which begins the **active session**. The client talks only to
   the agent. The agent sends commands and passes the world's updates on.
4. For a long job, the agent runs a **task** inside its own process.
5. The active session ends when the player leaves or the connection is lost, and its tasks stop with it. To
   change character, the player starts another.

The **world server** checks each command and saves the result before it tells anyone. Operators use `gb`,
which reaches it over SSH, or through Docker on `local`.

The world server's **heartbeat** is the master clock for the whole game. Everything in the game that takes time runs
on it, such as jumps, combat rounds and salvage. When something is due, the world server does it and tells whoever
may know. Nothing else keeps game time, and nobody polls.
<!-- #endregion how -->

The **protocol** has two halves, each with its own version: the world server to everyone, and clients to
agents. The world server accepts the current version and the one before.

## Where everything lives

<!-- #region where -->
A **part** deploys on its own. **Uses** is the full list of what a folder may import. Shared code goes in
`packages/`, or in `agents/shared` when only agents need it.

| Folder | What it is | Uses |
|---|---|---|
| `server/world` | **Part.** The rules and the live world. One long-running process, own database | `protocol` |
| `server/api` | **Part.** Sign-in, characters, play tokens and starting agents. Own database | `protocol` |
| `agents/voice` | **Part.** The agent you talk to | `shared`, `sdk` |
| `agents/text` | **Part.** The agent behind the terminal client. Runs only on `local` | `shared`, `sdk` |
| `agents/shared` | What both agents use unchanged, including tasks. Their lockfile and the script that lists tools are in `agents/` | `sdk` |
| `clients/web` | The web client | `protocol` |
| `clients/tui` | The terminal client | `sdk` |
| `packages/protocol` | Every message the parts send each other | |
| `packages/sdk` | Python library for the game, partly generated from the protocol | `protocol` |
| `cli` | `gb`, the command that sets up, deploys and operates all of it | `sdk` |
| `deploy` | `environments.yaml`, secrets files, Compose, database and release files, and a guide for each vendor | |
| `tests` | Tests that start several parts, without importing them, and load tests. A part's own tests live with it | `sdk` |
| `docs` | The docs site, for people and agents. `gb up docs` serves it | `protocol` |
| `design` | Design files | |
| `plans` | Planned work. Git ignores it for now, because the repository is public. Never copy a plan's text into anything public | |
<!-- #endregion where -->

## Making a change

<!-- #region change -->
| To add or change | Touch, in order |
|---|---|
| A message between parts | `packages/protocol`, what `packages/sdk` generates from it, `server/world`, whoever uses it, `docs` |
| An agent tool | `agents/shared/AGENTS.md` says where it goes. A commit rewrites the docs' list of tools |
| A database's tables | `docs/deployment/migrations.md` |
| A setting | `defaults` in `deploy/environments.yaml`, then the part that reads it |
| A secret | `secrets` in `deploy/environments.yaml`, then `gb setup` for each environment |
| A check, a Git hook or a tool's settings | `.config/lefthook.yml`, or `pyproject.toml` at the root |
| A part | Its folder and `AGENTS.md`, `PARTS` in `cli/src/gb/environments.py`, the hosts that can run it, `deploy/environments.yaml`, its lint and tests in `.config/lefthook.yml`, the table above |

<!-- #endregion change -->

`uv run lefthook run check --all-files` runs every check, as GitHub does.

## Keeping guides useful

Agents pay for every line of these on every task, so keep them terse.

- **This file** holds only what every task needs. Anything else goes in the folder it's about, a skill or `docs`.
- **Say each thing once,** where the reader will need it. Leave out what the code, a command's `--help` or a
  file already shows.
- **Fix what your change made untrue,** in the same change. That includes the tables above.
- `README.md` is for people and is public, so keep it to the few commands a newcomer needs.
