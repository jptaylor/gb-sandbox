# Voice agent

The agent a player talks to. It listens, decides what to do, and answers out loud.

> [!WARNING] Not built yet
> This is the agreed design. The code has only placeholder [tools](/agents/tools).

## What it does

- Turns what the player says into commands, and says what happened.
- Tells the player about events that matter to them.
- Starts [tasks](/agents/tasks) for longer jobs, and carries on talking.

It plays one character for the whole active session, so it has no tools to create or switch one.

## Its tools

Placeholders for now, listed from its code. Each links to its arguments.

::: v-pre
<!--@include: ../generated/tools-voice.md-->
:::

## What it runs on

| | |
|---|---|
| Framework | [Pipecat](https://docs.pipecat.ai) |
| Language model | OpenAI |
| Speech | Deepgram |
| Transport | SmallWebRTC on `local`, and Daily when deployed. See [Real-time transport](/architecture#real-time-transport) |
| Where | Docker on `local`, and Pipecat Cloud on `dev` and `prod`, which starts one agent for each session |
| Code | `agents/voice`, and `agents/shared` for what it shares with text |

## What it needs

The API starts it with a play token. It also gets the [task limits](/agents/tasks#limits) and these:

| Setting | What it controls |
|---|---|
| `GB_WORLD_URL` | Where the world server is. `gb` works this out |
| `GB_WORLD_CALL_CAP_SECS` | The longest it waits for the world server to answer |
| `GB_WORLD_LINK_WAIT_SECS` | How long a call waits for a lost connection to come back |
| `VOICE_LLM_SERVICE_TIER` | The OpenAI service tier for the conversation |

| Secret | What it's for |
|---|---|
| `OPENAI_API_KEY` | The language model |
| `DEEPGRAM_API_KEY` | Speech |
| `GB_GATEWAY_TOKEN` | Connecting to the world server |

`gb env show voice` shows settings and secret status.

## TODO

- Which models and voice it uses.
- How it's put together: its workers, prompts, and how it decides what to mention.
