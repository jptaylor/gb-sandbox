# Gradient Bang

A multiplayer space trading game you play by talking to an AI agent. The player says what they want,
the agent turns it into commands, and one server decides what happens.

This is the main guide: what the parts are, where they live and how they work together. Each part
has its own `AGENTS.md` about its insides. Read that one too before you change the part.

> **This branch is a sketch.** It describes the layout we are moving to. The part folders hold only
> stubs, and the working code and its detailed rules are still on `main`. In `gb-admin`, choosing an
> environment and changing the code both work. Running, deploying and operating the game don't yet.

## How it works

1. The player signs in through the **API**. It keeps the accounts, issues play tokens and starts an
   agent session.
2. The client talks only to that **agent**, by voice or text.
3. The agent connects to the **world server** with the player's token. It sends commands and passes the
   world's updates on to the client.
4. For a long job, the agent starts a **task agent**: a separate process with permission for that one
   task. It can keep flying after the player leaves.
5. The **world server** checks each command and saves the result before it tells anyone.

Operators use `gb-admin`, which has its own private connection to the world server.

The **protocol** has two halves, each with its own version: the world server to everyone, and clients to
agents. The world server accepts the current version and the one before, so newer agents can follow it.

## Where everything lives

A **part** deploys on its own. Everything else is code the parts use, or tools for running them.

| Folder | What it is | Uses |
|---|---|---|
| `server/world` | **Part.** The rules and the live world. One long-running process, own database | `protocol` |
| `server/api` | **Part.** Sign-in, play tokens and starting agents. Own database | |
| `agents/voice` | **Part.** The agent you talk to | `shared`, `sdk` |
| `agents/text` | **Part.** The agent behind the terminal client | `shared`, `sdk` |
| `agents/task` | **Part.** Flies one ship through one task, then exits | `shared`, `sdk` |
| `agents/shared` | Tools, prompts and conversation logic for more than one agent | `sdk` |
| `clients/web` | The web client | `protocol` |
| `clients/tui` | The terminal client | `sdk` |
| `packages/protocol` | The protocol: every message the parts send each other | |
| `packages/sdk` | Python library for the game, partly generated from the protocol | `protocol` |
| `cli` | `gb-admin`, which sets up, deploys and operates all of it | `sdk` |
| `deploy` | `environments.yaml`, secrets files, Compose, database and release files | |
| `tests` | Tests that need several parts running. A part's own tests live with it | `sdk` |
| `docs` | Long reference, such as every world command and agent tool | `protocol` |
| `design` | Design files | |
| `plans` | Work that is planned or under way, one short file each | |

**Uses** is the full list of what a folder may import. If you need something from anywhere else, it
belongs in `packages/`, or in `agents/shared` when only agents need it. `./gb check` reads the same list
to decide what to test, from `cli/src/gb_admin/repo.py`.

## Rules

**Read `RULES.md` before you write or review code.** It says where values, game logic and helpers
belong, how settings are named, and what to ask the user about first. Every push that changes code is
reviewed against the same rules.

## Plans

**Look in `plans/` before you start a piece of work,** and follow the plan if there is one. The `plans`
skill, `.agents/skills/plans/SKILL.md`, says how to write, use and finish one. Anything in `plans/done/`
is history.

## Environments

`deploy/environments.yaml` says where each part runs, its version and its settings, for `local`, `dev`
and `prod`. `gb-admin` reads it and gives each part environment variables. Parts read only those
variables, never the file.

- **A setting's default lives in that file and nowhere else.** An environment lists only what it
  changes.
- **A setting that several parts read is listed once,** under all their names: `voice, text`.
- **Clients aren't in it.** Each keeps its own `.env`.
- **Secrets are named in the file.** Their values live in `deploy/.env.<name>`, which Git ignores.
- **Commands act on `local`** unless you pass `--target`. A `protected` environment needs its name
  typed before a change.

`./gb config --target dev` shows every value and where it came from.

## Git

**Follow the `git` skill, `.agents/skills/git/SKILL.md`, before any Git or GitHub action, however the
user words it.** They never run Git themselves.

`main` only takes pull requests with green checks. Every branch leaves a note in `changelog/`, and a
release turns the waiting notes into one version for the whole game. Merging never makes a version.

| What holds the rules | Where |
|---|---|
| Quick rules on every commit and push | `lefthook.yml`, called by `.githooks/`. `./gb setup` or `./gb check` turns them on in a new clone |
| The checks, here and on GitHub | `./gb check`, in `cli/src/gb_admin/checks.py` |
| The review before a push | `REVIEW.md` says what it looks for. `cli/src/gb_admin/reviews.py` runs it |
| When GitHub runs them, and tagging a version | `.github/workflows/checks.yml` |
| The lock on `main` | `.github/ruleset.json`, applied by `./gb lock-main` |

## Running and deploying

`./gb` is short for `./gb-admin`. On its own it lists every command, and `./gb <command> --help` explains
one.

Deploying is separate from releasing, and still a stub. Put the versions in
`deploy/environments.yaml`, then use `plan`, `deploy` and `status`, on `dev` first and then on `prod`.
`rollback` undoes one part. The world server deploys first and rolls back last.

The `host` of each part picks a module in `cli/src/gb_admin/hosts/`. Docker, here or over SSH, runs any
part. Pipecat Cloud runs `voice`, and Vercel runs `task`. Both connect over the internet, so the
world server then needs a `wss://` address.

## Making a change

| To add or change | Touch, in order |
|---|---|
| A message between parts | `packages/protocol`, `./gb gen`, `server/world`, whoever uses it, `docs` |
| A setting | `defaults` in `deploy/environments.yaml`, then the part that reads it |
| A secret | `secrets` in `deploy/environments.yaml`, then `./gb setup` for each environment |
| An environment | A section in `deploy/environments.yaml`, then `./gb setup --target <name>` |
| A host | A module in `cli/src/gb_admin/hosts/`, listed in its `__init__.py` |
| A `gb-admin` command | `cli/src/gb_admin/main.py` |
| A folder, or what one uses | `FOLDERS` in `cli/src/gb_admin/repo.py`, the table above |
| A part | Its folder and `AGENTS.md`, `PARTS` in `cli/src/gb_admin/environments.py`, `deploy/environments.yaml`, then as for a folder |

## Keeping this guide true

Update this file in the same change whenever you add, move or rename a folder in the table, change
what one uses, or change how the parts talk, deploy or get their settings.

Each fact has one home:

| File | Holds |
|---|---|
| `AGENTS.md` | How the project works and where things live |
| `RULES.md` | How to build things here, for writing and for reviewing. Add a rule when an agent gets the same thing wrong twice |
| A part's `AGENTS.md` | Rules and layout that matter only inside that part |
| `README.md` | The few commands a newcomer needs. It is public, so keep it short |
| `GLOSSARY.md` | What our words mean, and which to avoid. Use its words in code, docs and prompts |
| `docs` | Reference too long to read every time |
| `.agents/skills/git/SKILL.md` | How to commit, open pull requests, merge and release |

Leave out anything one command or one file already answers, such as a command's options, a setting's
value or a version number. Copies of those go stale first. `./gb check` fails when a guide names a
file, command or option that doesn't exist.
