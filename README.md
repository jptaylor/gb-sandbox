# Gradient Bang

<img width="640" src="design/intro.png" alt="Gradient Bang" />

Gradient Bang is an online multiplayer universe where you explore, trade, battle, and collaborate with
other players and with LLMs. Everything in the game is an AI agent, including the ship you command.

The project demonstrates the full capabilities of realtime agentic workflows, such as multi-tasking,
advanced tool calling and low latency voice.

➡️ [Join the play test](https://www.gradient-bang.com)

> Early days: running and deploying the game only print what they would do.

## Play it locally

You need [Docker](https://docs.docker.com/get-docker/) and [uv](https://docs.astral.sh/uv/).

```bash
./gb setup    # create your secrets file, then fill in the keys it lists
./gb doctor   # check that everything is ready
./gb up       # start the game
./gb play     # open the terminal client
./gb down     # stop, and keep your data
```

## Work on it

Pushing code runs a review, which needs [Claude Code](https://code.claude.com/docs), signed in.

```bash
./gb watch world   # run one part from source
./gb logs voice    # follow one part's logs
./gb check         # lint and test what you changed
```

## Deploy it

```bash
./gb env                           # list the environments
./gb setup --target dev            # once for each environment
./gb plan --target dev             # see what would change
./gb deploy --all --target dev     # deploy
./gb status --target dev           # see what is running
```

Run `./gb` for every command. It is short for `./gb-admin`. [AGENTS.md](AGENTS.md) explains how the
project works.
