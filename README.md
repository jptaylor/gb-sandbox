# Gradient Bang

<img width="640" src="design/intro.png" alt="Gradient Bang" />

Gradient Bang is an online multiplayer universe where you explore, trade, battle, and collaborate with
other players and with LLMs. Everything in the game is an AI agent, including the ship you command.

The project demonstrates the full capabilities of realtime agentic workflows, such as multi-tasking,
advanced tool calling and low latency voice.

➡️ [Join the play test](https://www.gradient-bang.com)

> Early days. The docs and databases work in this checkout. The game is still under construction.

The docs start at [Getting started](docs/index.md). `gb up docs` serves them at `localhost:5180`.

## Install

You need [Docker](https://docs.docker.com/get-docker/) and [uv](https://docs.astral.sh/uv/). From this
folder:

```bash
uv tool install --editable ./cli
```

That adds the `gb` command. If your terminal can't find it, run `uv tool update-shell` and open a new one.
If `gb` already means something else in your shell, use `uv run gb` from this folder instead.

## Run it locally

```bash
gb up docs   # serve the docs without any keys
gb setup     # create deploy/.env.local
gb env check # check settings and list missing keys
gb up        # start the docs and set up both databases
gb db status # see which migrations have run
```

Missing agent keys won't block these steps. `gb down` stops both the docs and Postgres and keeps your data.

**Previews only.** `gb play` (terminal on `local`), `gb watch world` and `gb deploy --dry-run --target dev`
describe what they would do and exit with an error.

## Work on it

Coding agents test, review and release changes. Ask yours to "review my changes" at any time.
[AGENTS.md](AGENTS.md) explains how the project works.
