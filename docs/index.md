# Getting started

Set up Gradient Bang on your machine.

> [!WARNING] Early days
> The docs work today, and so do the databases and the commands that set up and check an environment. The game isn't
> built yet, so the commands that run it only print what they would do.

## Install

You need [Git](https://git-scm.com/downloads), [Docker](https://docs.docker.com/get-docker/) and
[uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/jptaylor/gb-sandbox.git
cd gb-sandbox
uv tool install --editable ./cli
```

The last line adds `gb`, the command that runs everything. If your terminal can't find it, run
`uv tool update-shell` and open a new one. If `gb` already means something else in your shell, use `uv run gb`.

## Read the docs

```bash
gb up docs
```

This needs no keys. The site is at `http://localhost:5180`, and reloads when you edit a page in `docs/`.

## Set up the local databases

```bash
gb setup
gb env check
gb up
gb db status
```

`gb setup` creates `deploy/.env.local`, which Git ignores. It generates passwords and lists missing keys.
`gb env check` checks your settings and secrets. Only the agents need [OpenAI](https://platform.openai.com/api-keys)
and [Deepgram](https://console.deepgram.com) keys, so you can leave those blank.

`gb up` starts the docs and Postgres in the background and applies migrations to both databases. Use
`gb db status` to check the result. `gb down` stops both services and keeps the data.

To follow the logs, use `gb logs docs postgres`. Ctrl+C stops the reader. With `gb up --attach`, Ctrl+C stops
the services too, even if they were already running. Press `d` to leave them running.

## Previews

`gb play` (terminal on `local`), `gb watch world` (run from source) and `gb deploy --dry-run --target dev`
only describe what they would do and exit with an error.

## Change something

Coding agents read `AGENTS.md`, so you can ask yours for a change and it knows how the project works. Before the
first commit in a new clone, turn on the Git hooks:

```bash
uv run lefthook install
```

Run the checks relevant to your change. GitHub runs the full suite. The following command runs it locally
with [Node](https://nodejs.org) and [pnpm](https://pnpm.io/installation) installed.

```bash
uv run lefthook run check --all-files
```
