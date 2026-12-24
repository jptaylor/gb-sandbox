# Codebase structure

Where everything lives, how the code fits together, and what to touch when you change something.

> [!WARNING] Mostly not built yet
> The folders and their jobs are agreed, but most hold no real code. [Architecture](/architecture) shows the same
> design as running parts.

## Where everything lives

<!--@include: ../AGENTS.md#where-->

## How the code fits together

Parts never import each other. The one thing they all share is the **protocol**, which defines the messages between
them. These are the main imports, and "Uses" in the table above has them all:

```mermaid
flowchart LR
  voice["agents/voice"] --> shared["agents/shared"]
  text["agents/text"] --> shared
  shared --> sdk["packages/sdk"]
  tui["clients/tui"] --> sdk
  cli["cli"] --> sdk
  tests["tests"] --> sdk
  sdk --> protocol["<b>packages/protocol</b>"]
  world["server/world"] --> protocol
  api["server/api"] --> protocol
  web["clients/web"] --> protocol
```

The Python code reaches the protocol through the SDK, and the rest uses it directly.

### What each one is built with

There are two languages. The servers, the protocol and the web client are planned in TypeScript. The rest is Python,
3.12 or newer.

| Code | Built with | Status |
|---|---|---|
| Protocol, world half | TypeScript. [Zod](https://zod.dev) defines the messages, sent as [MessagePack](https://msgpack.org) | Planned |
| Protocol, client half | [RTVI](https://docs.pipecat.ai/client/rtvi-standard), Pipecat's own messages between a client and an agent | Planned |
| World server | Postgres | Agreed |
| | TypeScript on [Node.js](https://nodejs.org), with [ws](https://github.com/websockets/ws) for WebSockets | Planned |
| Python SDK | Python | Agreed |
| | [Pydantic](https://docs.pydantic.dev) for the messages, [websockets](https://websockets.readthedocs.io) to connect | Planned |
| Agents | Python and [Pipecat](https://docs.pipecat.ai) | In use |
| | OpenAI for the model. Voice also uses Deepgram for speech, and Daily or SmallWebRTC for audio | Agreed |
| API | [Better Auth](https://www.better-auth.com) for sign-in, Postgres | Agreed |
| | TypeScript on Node.js, with [Hono](https://hono.dev) as the web server | Planned |
| Web client | TypeScript, [React](https://react.dev), [Vite](https://vite.dev), [Tailwind CSS](https://tailwindcss.com), and [Zustand](https://zustand.docs.pmnd.rs) for state | Planned |
| | [Pipecat's JavaScript client](https://docs.pipecat.ai/client/js/introduction) to reach the voice agent | Planned |
| | [Three.js](https://threejs.org), through [React Three Fiber](https://r3f.docs.pmnd.rs), for the starfield | Planned |
| Terminal client | Python, with [Textual](https://textual.textualize.io) | Planned |
| `gb` | Python, with [Typer](https://typer.tiangolo.com) and [Rich](https://rich.readthedocs.io), and Docker Compose | In use |
| Docs | [VitePress](https://vitepress.dev) and [Mermaid](https://mermaid.js.org) | In use |

- **In use:** the code here already has it.
- **Agreed:** decided, but not in the code yet.
- **Planned:** expected to carry over from earlier work, and confirmed when that part is built.

[uv](https://docs.astral.sh/uv/) manages the Python packages, and [pnpm](https://pnpm.io) the JavaScript ones. Each
project's `pyproject.toml` or `package.json` lists what it needs, and its lockfile has the exact versions.

The rest of this section takes them in order of importance.

### The protocol

`packages/protocol` is the list of what the parts can say to each other about the game: each message's name, what
it carries and what can come back. It's definitions, not a program. It doesn't run anywhere, and it holds no game rules.

It matters most because the parts deploy separately, so the messages are all they have in common. If the protocol has no
message for something, an agent can't ask the world server for it. That's why a new feature usually starts there.

It has two halves, each with its own version:

| Half | Between | Carries |
|---|---|---|
| World | The world server and everyone who connects to it: agents, the API and `gb` | Commands, queries, and what changed in the world |
| Client | A client and its agent | What the agent passes on for the client to show. TODO: the messages themselves |

> [!NOTE] TODO: the calls around play
> Signing in, starting an agent and checking a play token are ordinary HTTPS calls to or from the API. Whether the
> protocol defines those too isn't decided.

**What the world half says.** Someone asks, and the world server answers:

| Message | What it's for | For example |
|---|---|---|
| **Command** | Asks to change something | Sell 10 units of a commodity |
| **Query** | Asks for something, and changes nothing | What does this port pay? |
| **Refusal** | Turns a command down, with a code saying why | There isn't that much on board |

A command that's allowed gets its **result** back, and a query gets what it asked for.

The world server also speaks without being asked, so that nobody has to keep checking:

| Message | What it's for | For example |
|---|---|---|
| **Snapshot** | Everything on a topic at one moment, to start from | The sector you just entered |
| **Patch** | One change to a thing in the world, such as a ship | Your ship now carries 20 units |
| **Event** | Something that happened. It never carries state | A trade was made |

Patches and events do different jobs. Patches keep everyone's picture of the world right. Events are the
story, which is what the agent talks about.

**Who hears what.** Patches and events go out on **topics**, such as one for each sector. Each audience gets only the
parts of a thing it may see, called a **projection**: a ship's owner sees all of it, and a stranger in the same sector
sees less. The world server decides this, so a client can't show what its player shouldn't know.

**Changing it safely.** Parts don't all update at once, so in the world half, the world server accepts the current
version and the one before.

- **A compatible change** is one that older parts can ignore, such as a new optional field.
- **Anything else is a breaking change,** such as a renamed field. It needs a new version, and asking first.
- **The world server deploys first** and rolls back last, so it understands parts that haven't updated yet.

### One request, through the code

What happens in the code when a player says "sell my cargo":

```mermaid
%%{init: {"sequence": {"actorMargin": 12, "width": 118, "mirrorActors": false}}}%%
sequenceDiagram
  participant Web as clients/web
  participant Voice as agents/voice
  participant Shared as agents/shared
  participant SDK as packages/sdk
  participant World as server/world
  Web->>Voice: Audio
  Note over Voice: The model<br>picks a tool
  Voice->>Shared: Trade tool
  Shared->>SDK: Trade
  SDK->>World: Command
  Note over World: Checks the<br>rules, then saves
  World-->>SDK: Result, patches,<br>an event
  SDK-->>Shared: Result
  Shared-->>Voice: Result
  Voice-->>Web: Audio, and<br>what changed
```

The middle three run together in one process, the voice agent. Two of its links are shown here: one to the web client,
and one to the world server. Apart from the audio, everything on those two is a protocol message.

### The world server

`server/world` is the only code that knows the rules. Everything else asks it, so each price, limit and
chance is written once, here.

- **It acts on** commands, and on its own heartbeat, which finishes anything that takes time. It also tidies up after a
  lost connection or an expired task lease.
- **It sends out** patches and events, but only after the change is saved.
- **Nothing gets around it.** Even operators send commands, and no other part uses the world database.

[How a command works](/architecture#how-a-command-works) and [The heartbeat](/architecture#the-heartbeat) have the
steps.

### The Python SDK

`packages/sdk` is how Python code plays the game. Without it, the agents, `gb`, the terminal client and the tests would
each need their own code to connect.

- **It connects** to the world server, sends commands and queries, and hears what changed.
- **Part of it is generated** from the protocol, so Python can't disagree with the messages. Nobody edits that part.
- **It lets code read the game.** A **mirror** is a local copy of what the world server has said, so code can look there
  instead of asking again.

It isn't used by the web client, which isn't Python.

### The agents

An agent turns talk into commands, and patches and events back into talk. The code is in three folders:

| Folder | What goes there |
|---|---|
| `agents/voice` | Only what voice needs: speech, its prompts, and tools such as volume |
| `agents/text` | Only what text needs |
| `agents/shared` | What both use unchanged: most [tools](/agents/tools), and all of [tasks](/agents/tasks) |

A **tool** is where the model meets the game. It's one function that the model can call. Most ask the world server
through the SDK, and a few, such as the volume, are the agent's own business. None works out a game rule itself.

### The API

`server/api` is everything before play. It knows who someone is, but nothing about the game: it asks the world server
for their characters, then starts an agent with a play token. After that it's out of the way, except to confirm that
the token is still good.

### The clients

`clients/web` and `clients/tui` show the game and pass on what the player says or types. They talk to the API to sign
in, and then only to their agent. They hold no rules and no secrets.

### gb and the settings

`cli` and `deploy` run the game rather than being part of it. `deploy/environments.yaml` says where each part runs and
with which settings. `gb` turns that into the environment variables each part reads, so no part ever opens the file.
See [Environments](/environments).

### TODO

- Which parts of the SDK are generated from the protocol, and how.
- What the terminal client uses the SDK for, since it talks to its agent and not the world server.
- What happens when a client and its agent have different versions of their half.
- What's inside the world server, the API and the web client, once each is built.

## Guides

Each folder with code has an `AGENTS.md`: a short guide for coding agents, and a good first read for people. One that
says **Stub** has no real code yet.

| File | What it holds |
|---|---|
| `AGENTS.md` | What every task needs, and where to find the rest |
| `RULES.md` | How code is written and reviewed here |
| `GLOSSARY.md` | What the project's words mean |

## Making a change

<!--@include: ../AGENTS.md#change-->

## How a change lands

1. **Work on a branch.** `main` only changes through a pull request.
2. **Say what players or operators would notice** in a one-line note in `changelog/`.
3. **Run every check:** `uv run lefthook run check --all-files`.
4. **Get it reviewed** by an agent that didn't write it.
5. **Open a pull request.** GitHub runs the same checks, and merging needs them to pass.

Your coding agent does all of this when you ask it to push or open a pull request. See [Skills](/skills).
