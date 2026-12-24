# Text agent

The agent for playing by typing. The player types, and it types back. It runs only on `local`.

> [!WARNING] Not built yet
> This is the agreed design. The code has only placeholder [tools](/agents/tools).

## How it differs from voice

It plays the same game with the same [tasks](/agents/tasks). It has no speech, so it needs no Deepgram key.

Neither agent has code that caters for the other. What both use unchanged is in `agents/shared`, and anything else
belongs to one of them.

## Its tools

Placeholders for now, listed from its code. Each links to its arguments.

::: v-pre
<!--@include: ../generated/tools-text.md-->
:::

## What it runs on

| | |
|---|---|
| Framework | [Pipecat](https://docs.pipecat.ai) |
| Language model | OpenAI |
| Where | Docker, on your machine |
| Code | `agents/text`, and `agents/shared` for what it shares with voice |

## What it needs

The API starts it with a play token. It also gets the [task limits](/agents/tasks#limits) and these:

| Setting | What it controls |
|---|---|
| `GB_WORLD_URL` | Where the world server is. `gb` works this out |
| `GB_WORLD_CALL_CAP_SECS` | The longest it waits for the world server to answer |
| `GB_WORLD_LINK_WAIT_SECS` | How long a call waits for a lost connection to come back |

| Secret | What it's for |
|---|---|
| `OPENAI_API_KEY` | The language model |
| `GB_GATEWAY_TOKEN` | Connecting to the world server |

`gb env show text` shows settings and secret status.

## TODO

- Which model it uses.
- How it's put together.
