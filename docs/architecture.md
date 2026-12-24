# Architecture

The player tells an AI agent what they want. The agent turns it into commands, and one server decides what happens.

> [!WARNING] This is the agreed design
> Only the first tables and placeholder tools exist. This page describes how play will work.

## The parts

A part is something that deploys on its own. There are four: the API, the world server and two agents.

```mermaid
flowchart TB
  client["<b>Client</b><br>web or terminal"]
  api["<b>API</b><br>sign-in and characters"]
  agent["<b>Agent</b><br>voice or text, with its tasks"]
  world["<b>World server</b><br>the rules and the live world"]
  admin["<b>Admin</b><br>CLI"]
  subgraph postgres["Postgres"]
    apidb[("API database")]
    worlddb[("World database")]
  end

  client -- "1. sign in, pick a character" --> api
  api -- "2. start" --> agent
  client <-- "3. talk or type" --> agent
  agent <-- "4. commands and updates" --> world
  api <-- "characters, token checks" --> world
  admin -- "SSH" --> world
  api --- apidb
  world --- worlddb
```

| Part | Its job | What it keeps |
|---|---|---|
| **World server** | Runs the game: every rule, price and result. One long-running process | The world, characters and tasks, in its own database |
| **API** | Everything before play: sign-in, choosing a character, play tokens and starting an agent | Accounts and sign-ins, in its own database |
| **Voice agent** | Talks with the player, sends commands, and runs tasks | Nothing |
| **Text agent** | The same by typing | Nothing |

A client is how a player gets in. It isn't a part, and it never connects to the world server.

### Why two databases

Each environment has one Postgres server with two databases in it. They're separate because:

- **Each part can only touch its own data.** Its login doesn't work on the other database, so a bug or a stolen
  login in one part can't reach the other's.
- **Sign-ins stay away from the game.** Email addresses and passwords are kept only in the API's database.
- **The rules stay in one place.** The API has to ask the world server about characters. It can't change the game behind
  its back.
- **Each part changes its own tables.** A migration for one never touches the other's.

There are two costs. Nothing can be saved to both at once, so a change that needs both takes two steps. And because they
share a server, both parts lose their database if it goes down.

## What they connect with

The same parts, and what each connection uses. A dashed line isn't settled yet.

```mermaid
flowchart TB
  client["<b>Client</b><br>web or terminal"]
  api["<b>API</b>"]
  agent["<b>Agent</b><br>voice or text"]
  world["<b>World server</b>"]
  admin["<b>Admin</b><br>CLI"]
  ai["OpenAI, Deepgram"]
  subgraph postgres["Postgres"]
    apidb[("API database")]
    worlddb[("World database")]
  end

  client -- "HTTPS" --> api
  api -- "HTTPS" --> agent
  client <-- "voice: WebRTC" --> agent
  client <-. "text: TODO" .-> agent
  agent <-- "WebSocket" --> world
  agent -. "TODO" .-> ai
  api -- "WebSocket" --> world
  world -- "HTTPS" --> api
  admin -- "SSH" --> world
  api -- "Postgres" --> apidb
  world -- "Postgres" --> worlddb
```

On `local`, HTTPS is plain HTTP, WebSockets aren't encrypted, and the CLI goes through Docker instead of SSH.

## Real-time transport

The transport carries live audio between the player and the voice agent. It's WebRTC everywhere, but what provides
it depends on where the agent runs:

| Where the voice agent runs | Transport | Why |
|---|---|---|
| On your machine (`local`) | SmallWebRTC | The client connects straight to the agent, with no account or outside service |
| Deployed to Pipecat Cloud (`dev` and `prod`) | [Daily](https://www.daily.co) | Its network carries the call, so it holds up better on real players' connections |

Pipecat supports both, so only the transport changes. The rest of the agent is the same.

## From sign-in to sign-off

<!--@include: ../AGENTS.md#how-->

```mermaid
sequenceDiagram
  actor Player as Player's client
  participant API
  participant Agent
  participant World as World server
  Player->>API: Sign in
  API->>World: List characters with play token and API token
  World-->>API: Characters
  Player->>API: Play as this one
  Note over API: Check the character belongs to this account
  API->>Agent: Start with the chosen character and play token
  Agent->>World: Connect with play token and gateway token
  World->>API: Is this token still good?
  API-->>World: Yes
  Note over Player,World: The active session begins
  loop Until the player leaves
    Player->>Agent: "Sell my cargo"
    Agent->>World: Command
    World-->>Agent: Result and updates
    Agent-->>Player: What happened
  end
  Agent->>World: Cancel any tasks
  Note over Player,World: The active session ends
```

## How a command works

1. An agent sends a **command**, such as a trade. A **query** asks for something and changes nothing.
2. The world server checks it against the rules. If it isn't allowed, it answers with a **refusal** that says why.
3. If it is, the world server makes the change and saves it.
4. Only then does it answer the agent, and tell everyone else who may see the change.

This is why nobody ever hears of something that a crash could undo.

- **Only the world server works out a price, a limit or the odds.** Everything else asks it.
- **Operators follow the same path.** `gb` sends commands too, and never edits the database.

## The heartbeat

A jump, a combat round and salvage expiring all work the same way:

1. A command starts something that takes time. The world server saves when it is due, along with the change.
2. When that moment comes, the heartbeat makes it happen and saves the result.
3. The world server tells every agent that may know.

This matters a great deal, because the first game had no such clock:

| The first game | Now |
|---|---|
| A scheduled job called the server every 5 seconds to look for finished combat rounds | A round ends when it is due |
| Each jump held a request open until the ship arrived | The world server finishes the jump itself, even after a restart |
| Agents kept asking for new events | Agents are told |

One clock can also be stopped. Freeze the heartbeat and the whole world waits, then carries on from the same moment.
Each feature that takes time has to work with that, and is tested for it. Task leases run on real time instead, because
they are there to notice an agent that crashed.

> [!NOTE] TODO
> How it beats, at a fixed rate or by waking for whatever is due next, gets settled when the world server is built.

## Tasks

A task is a longer job for one ship, such as a trade run. It has its own model, tools and limits, and runs inside
the agent's process while the conversation carries on.

A task stops when the active session ends. If the agent crashes, the world server ends the task once its lease on the
ship runs out. [Tasks](/agents/tasks) has the limits.

## Who may connect

| Proof | Who holds it | What it allows |
|---|---|---|
| Sign-in | A player's client | Using the API as that account |
| Play token | The API, which issues it, and the agent | Identifies the player to the world server. Each caller also needs its own service token |
| `GB_GATEWAY_TOKEN` | Agents | Acting as the chosen character with a play token |
| `GB_API_TOKEN` | The API | Only listing and creating characters for the player identified by the play token |
| `GB_INTROSPECTION_SECRET` | The world server | Asking the API whether a play token is still good |

## Built to change

- **Hosts and databases are swappable.** A part only sees its settings and an ordinary Postgres address, so moving one
  doesn't change its code. See [Environments](/environments).
- **Voice and text never cater for each other.** They share only code that both use unchanged.
- **Tasks could run on their own one day.** Their code never relies on the conversation.

## TODO

- How a client first reaches the voice agent on `local`.
- The dashed lines above.
- What runs inside the world server and the API, once each is built.
