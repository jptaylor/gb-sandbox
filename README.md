# Gradient Bang

<img width="640" src="design/intro.png" alt="Gradient Bang" />

Gradient Bang is an online multiplayer universe where you explore, trade, battle, and collaborate with
other players and with LLMs. Everything in the game is an AI agent, including the ship you command.

The project demonstrates the full capabilities of realtime agentic workflows, such as multi-tasking,
advanced tool calling and low latency voice.

➡️ [Join the play test](https://www.gradient-bang.com)

> Early days: `gb up` starts only the docs and the databases. Playing and deploying only print what they would do.

The docs start at [Getting started](docs/index.md). `gb up docs` serves them at `localhost:5180`.

## Install

You need [Docker](https://docs.docker.com/get-docker/) and [uv](https://docs.astral.sh/uv/). From this
folder:

```bash
uv tool install --editable ./cli
```

That adds the `gb` command. If your terminal can't find it, run `uv tool update-shell` and open a new one.
If `gb` already means something else in your shell, use `uv run gb` from this folder instead.

## Play it locally

```bash
gb setup     # create your secrets file, then fill in the keys it lists
gb env check # check that everything is ready
gb up        # start the game in the background
gb play      # open the terminal client
gb down      # stop, and keep your data
```

`gb up --attach` keeps the game in your terminal instead, where Ctrl+C stops it.

To work on one part, `gb watch world` runs it from source and `gb logs voice` follows its logs.

## Deploy it

```bash
gb env                               # list the environments
gb setup --target dev                # once for each environment
gb env check --target dev            # check its settings and secrets
gb deploy --dry-run --target dev     # see what would change
gb deploy --all --target dev         # deploy
gb status --target dev               # see what is running
```

Run `gb` for every command.

## Work on it

Coding agents test, review and release changes. Ask yours to "review my changes" at any time.
[AGENTS.md](AGENTS.md) explains how the project works.
