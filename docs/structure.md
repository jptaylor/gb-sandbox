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
  cli["cli"] --> sdk
  tests["tests"] --> sdk
  sdk --> protocol["<b>packages/protocol</b>"]
  world["server/world"] --> protocol
  api["server/api"] --> protocol
```

The Python code reaches the protocol through the SDK, and the rest uses it directly.

### What each one is built with

There are two languages. The servers and the protocol are planned in TypeScript. The rest is Python, 3.12 or
newer. Clients are standalone, so they aren't covered here.

| Code | Built with | Status |
|---|---|---|
| Protocol, world half | TypeScript. [Zod](https://zod.dev) defines the messages, sent as [MessagePack](https://msgpack.org) | Planned |
| Protocol, client half | Our own messages, carried inside [RTVI](https://docs.pipecat.ai/client/rtvi-standard), Pipecat's format for talking to an agent | Planned |
| World server | TypeScript on [Node.js](https://nodejs.org), and Postgres. [Drizzle](https://orm.drizzle.team) writes its [migrations](/deployment/migrations) | In use |
| | [ws](https://github.com/websockets/ws) for WebSockets | Planned |
| Python SDK | Python | Agreed |
| | [Pydantic](https://docs.pydantic.dev) for the messages, [websockets](https://websockets.readthedocs.io) to connect | Planned |
| Agents | Python and [Pipecat](https://docs.pipecat.ai) | In use |
| | OpenAI for the model. Voice also uses Deepgram for speech, and Daily or SmallWebRTC for audio | Agreed |
| API | TypeScript on Node.js, and Postgres, with migrations as above | In use |
| | [Better Auth](https://www.better-auth.com) for sign-in | Agreed |
| | [Hono](https://hono.dev) as the web server | Planned |
| `gb` | Python, with [Typer](https://typer.tiangolo.com) and [Rich](https://rich.readthedocs.io), and Docker Compose | In use |
| Docs | [VitePress](https://vitepress.dev) and [Mermaid](https://mermaid.js.org) | In use |

- **In use:** the code here already has it.
- **Agreed:** decided, but not in the code yet.
- **Planned:** expected to carry over from earlier work, and confirmed when that part is built.

[uv](https://docs.astral.sh/uv/) manages the Python packages, and [pnpm](https://pnpm.io) the JavaScript ones. Each
project's `pyproject.toml` or `package.json` lists what it needs, and its lockfile has the exact versions.

The rest of this section takes them in order of importance: what each one is, then what it's for. Only `gb`, the docs,
the first database tables and the agents' placeholder tools exist so far. The rest describes what each will be.

### The protocol

**What it is (planned):** a TypeScript package, in `packages/protocol`, that defines each message with Zod: its name,
what it carries and what can come back. The servers import it. Python code gets the same messages through the SDK,
which is partly generated from it. The package never runs on its own. What defines the client half isn't decided.

**What it's for:** letting parts that deploy separately understand each other. It's the list of everything they can say
to each other about the game, so if it has no message for something, an agent can't ask the world server for it. That's
why a new feature usually starts here. It holds no game rules.

It has two halves, each with its own version:

| Half | Between | Carries |
|---|---|---|
| World | The world server and everyone who connects to it: agents, the API and `gb` | Commands, queries, and what changed in the world |
| Client | A client and its agent | What the agent passes on for the client to show |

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
sees less. The world server decides this, so nobody is told more than they should know.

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
  participant Client
  participant Voice as agents/voice
  participant Shared as agents/shared
  participant SDK as packages/sdk
  participant World as server/world
  Client->>Voice: Audio
  Note over Voice: The model<br>picks a tool
  Voice->>Shared: Trade tool
  Shared->>SDK: Trade
  SDK->>World: Command
  Note over World: Checks the<br>rules, then saves
  World-->>SDK: Result, patches,<br>an event
  SDK-->>Shared: Result
  Shared-->>Voice: Result
  Voice-->>Client: Audio, and<br>what changed
```

The middle three run together in one process, the voice agent. Two of its links are shown here: one to the player's
client, and one to the world server. Apart from the audio, everything on those two is a protocol message.

### The world server

**What it is (planned):** a TypeScript program on Node.js, in `server/world`. It runs as one long-lived process with
its own Postgres database, and agents and the API connect to it over WebSockets. So far only its first tables exist.

**What it's for:** running the game. It's the only code that knows the rules. Everything else asks it, so each price,
limit and chance is written once, here.

- **It acts on** commands, and on its own heartbeat, which finishes anything that takes time. It also tidies up after a
  lost connection or an expired task lease.
- **It sends out** patches and events, but only after the change is saved.
- **Nothing gets around it.** Even operators send commands, and no other part uses the world database.

[How a command works](/architecture#how-a-command-works) and [The heartbeat](/architecture#the-heartbeat) have the
steps.

### The Python SDK

**What it is (planned):** a Python package, in `packages/sdk`. It has a Pydantic model for each message and a WebSocket
client that sends and receives them.

**What it's for:** letting Python code play the game. Without it, the agents, `gb` and the tests would each need their
own code to connect.

- **It connects** to the world server, sends commands and queries, and hears what changed.
- **Part of it is generated** from the protocol, so Python can't disagree with the messages. Nobody edits that part.
- **It lets code read the game.** A **mirror** is a local copy of what the world server has said, so code can look there
  instead of asking again.

### The agents

**What they are:** two Python programs built on Pipecat, one for voice and one for text, and a Python package they
share.

**What they're for:** turning what the player says into commands, and patches and events back into conversation. The
code is in three folders:

| Folder | What goes there |
|---|---|
| `agents/voice` | Only what voice needs: speech, its prompts, and tools such as volume |
| `agents/text` | Only what text needs |
| `agents/shared` | What both use unchanged: most [tools](/agents/tools), and all of [tasks](/agents/tasks) |

A **tool** is where the model meets the game. It's one function that the model can call. Most ask the world server
through the SDK, and a few, such as the volume, are the agent's own business. None works out a game rule itself.

### The API

**What it is (planned):** a TypeScript web server on Node.js, in `server/api`. It uses Hono to answer HTTPS requests
and Better Auth for sign-in, and has its own Postgres database.

**What it's for:** everything before play. It knows who someone is, but nothing about the game: it asks the world
server for their characters, then starts an agent with a play token. After that it's out of the way, except to confirm
that the token is still good.

### gb and the settings

**What they are:** `cli` is a Python command-line program built with Typer. `deploy` holds its YAML and secrets files,
and a guide for each vendor.

**What they're for:** running the game, rather than being part of it. `deploy/environments.yaml` says where each part
runs and with which settings. `gb` turns that into the environment variables each part reads, so no part ever opens the
file. See [Environments](/environments).

### TODO

- Which parts of the SDK are generated from the protocol, and how.
- The messages in the protocol's client half, and what happens when the two sides have different versions.
- What's inside the world server and the API, once each is built.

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
