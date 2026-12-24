# Gradient Bang

A multiplayer space trading game you play by talking to an AI agent. The player says what they want,
the agent turns it into commands, and one server decides what happens.

This is the main guide: what the parts are, where they live and how they work together. Each part
has its own `AGENTS.md` about its insides. Read that one too before you change the part.

> **Early days.** The game is being built here one part at a time. A folder whose own `AGENTS.md` says
> **Stub** has no code yet. In `gb`, choosing and checking an environment work. Running, deploying and
> operating the game don't yet.

## How it works

1. The player signs in through the **API**. It keeps the accounts, issues play tokens and starts an
   agent session.
2. The client talks only to that **agent**, by voice or text.
3. The agent connects to the **world server** with the player's token. It sends commands and passes the
   world's updates on to the client.
4. For a long job, the agent starts a **task agent**: a separate process with permission for that one
   task. It can keep flying after the player leaves.
5. The **world server** checks each command and saves the result before it tells anyone.

Operators use `gb`, which has its own private connection to the world server.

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
| `cli` | `gb`, the command that sets up, deploys and operates all of it | `sdk` |
| `deploy` | `environments.yaml`, secrets files, Compose, database and release files | |
| `tests` | Tests that need several parts running. They start the parts instead of importing them. A part's own tests live with it | `sdk` |
| `docs` | Long reference, such as every world command and agent tool | `protocol` |
| `design` | Design files | |
| `plans` | Work that is planned or under way, one short file each. Git ignores them for now | |

**Uses** is the full list of what a folder may import. If you need something from anywhere else, it
belongs in `packages/`, or in `agents/shared` when only agents need it.

## Rules

**Read `RULES.md` before you write or review code.** It says where values, game logic and helpers
belong, how settings are named, and what to ask the user about first. Every push is reviewed
against the same rules.

## Plans

**Look in `plans/` before you start a piece of work,** and follow the plan if there is one. The `plans`
skill, `.agents/skills/plans/SKILL.md`, says how to write, use and finish one. Each is named
`plans/<date>-<feature>.md`, such as `2026-12-24-jump-tolls.md`. Anything in `plans/done/` is history.

For now Git ignores plans, because the repository is public. They exist only on the machine that wrote them,
so don't commit one, or copy its text into a commit, pull request or guide.

## Environments

`deploy/environments.yaml` says where each part runs, its version and its settings, for `local`, `dev`
and `prod`. `gb` reads it and gives each part environment variables. Parts read only those
variables, never the file.

- **A setting's default lives in that file and nowhere else.** An environment lists only what it
  changes.
- **A setting that several parts read is listed once,** under all their names: `voice, text`.
- **Clients aren't in it.** Each keeps its own `.env`.
- **Secrets are named in the file.** Their values live in `deploy/.env.<name>`, which Git ignores.
- **Commands act on `local`** unless you pass `--target`. A `protected` environment needs its name
  typed before a change.

`gb config --target dev` shows every value and where it came from.

## Git

**Follow the `git` skill, `.agents/skills/git/SKILL.md`, before any Git or GitHub action, however the
user words it.** They never run Git, the checks or a release themselves: you do, as the skill says.

`main` only takes pull requests with green checks. A branch that changes something players or
operators would notice leaves a note in `changelog/`, and a release gathers the notes into `CHANGELOG.md` as
one version for the whole game. Merging never makes a version.

| What holds the rules | Where |
|---|---|
| Quick rules on every commit | `.config/lefthook.yml`. `uv run lefthook install` turns them on in a new clone |
| The checks, here and on GitHub | `uv run lefthook run check --all-files`, listed in the same file |
| Settings for Ruff, pytest and Towncrier, which builds the changelog | `pyproject.toml` at the root |
| The review before a push | The `review-changes` skill, which also runs whenever the user asks. `REVIEW.md` says what it looks for |
| When GitHub runs them, and tagging a version | `.github/workflows/checks.yml` |
| The lock on `main` | `.github/ruleset.json`, applied with `gh api` |

## Running and deploying

`uv tool install --editable ./cli` puts `gb` on the path, and `uv run gb` works without that. On its own
it lists every command, and `gb <command> --help` explains one. An installed `gb` acts on the checkout you
are standing in. The Python tools share the `pyproject.toml` and `uv.lock` at the root.

Deploying is separate from releasing, and still a stub. Put the versions in
`deploy/environments.yaml`, then use `plan`, `deploy` and `status`, on `dev` first and then on `prod`.
`rollback` undoes one part. The world server deploys first and rolls back last.

The `host` of each part picks a module in `cli/src/gb/hosts/`. Docker, here or over SSH, runs any
part. Pipecat Cloud runs `voice`, and Vercel runs `task`. Both connect over the internet, so the
world server then needs a `wss://` address.

## Making a change

| To add or change | Touch, in order |
|---|---|
| A message between parts | `packages/protocol`, what `packages/sdk` generates from it, `server/world`, whoever uses it, `docs` |
| A setting | `defaults` in `deploy/environments.yaml`, then the part that reads it |
| A secret | `secrets` in `deploy/environments.yaml`, then `gb setup` for each environment |
| An environment | A section in `deploy/environments.yaml`, then `gb setup --target <name>` |
| A host | A module in `cli/src/gb/hosts/`, listed in its `__init__.py` |
| A `gb` command | `cli/src/gb/main.py` |
| A check or a Git hook | `.config/lefthook.yml` |
| A folder, or what one uses | The table above |
| A part | Its folder and `AGENTS.md`, `PARTS` in `cli/src/gb/environments.py`, the hosts that can run it, `deploy/environments.yaml`, its lint and tests in `.config/lefthook.yml`, the table above |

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
value or a version number. Copies of those go stale first. The review reports a guide that names a file,
command or option that doesn't exist.
