# Gradient Bang

A multiplayer space trading game you play by talking to an AI agent.

> Early sketch: running and deploying the game only print what they would do.

## Play it locally

You need [Docker](https://docs.docker.com/get-docker/), [uv](https://docs.astral.sh/uv/) and
[just](https://just.systems/).

```bash
just setup    # create your secrets file, then fill in the keys it lists
just doctor   # check that everything is ready
just up       # start the game
just play     # open the terminal client
just down     # stop, and keep your data
```

## Work on it

```bash
just watch world   # run one part from source
just logs voice    # follow one part's logs
just check         # lint and test what you changed
```

## Deploy it

```bash
just env                           # list the environments
just setup --target dev            # once for each environment
just plan --target dev             # see what would change
just deploy --all --target dev     # deploy
just status --target dev           # see what is running
```

Run `just` for every command. [AGENTS.md](AGENTS.md) explains how the project works.
