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

## Add your keys

```bash
gb setup
gb env check
```

`gb setup` creates `deploy/.env.local`, which Git ignores. It makes the secrets it can and lists the keys to fill in,
from [OpenAI](https://platform.openai.com/api-keys) and [Deepgram](https://console.deepgram.com). `gb env check` says
whether anything is missing.

Only the agents need those keys, so you can't play without them. `gb up` still starts everything else, and tells you
which agents it left out.

## Play

```bash
gb up
gb play
```

`gb up` starts the game in Docker, in the background, with these docs beside it. `gb play` opens the terminal client.
`gb down` stops everything and keeps your data.

To keep the game in your terminal instead, use `gb up --attach`. It shows the logs, Ctrl+C stops everything, and `d`
leaves it running. `gb logs` only shows the logs, so Ctrl+C there stops nothing.

## Change something

To run one part from source and restart it as you edit, name it: `gb watch world`.

Coding agents read `AGENTS.md`, so you can ask yours for a change and it knows how the project works. Before the
first commit in a new clone, turn on the Git hooks:

```bash
uv run lefthook install
```

This runs every check, as GitHub does. It also needs [Node](https://nodejs.org) and
[pnpm](https://pnpm.io/installation):

```bash
uv run lefthook run check --all-files
```
