| Tool | Voice | Text | Tasks |
| --- | --- | --- | --- |
| [`ship_status`](#ship_status) | Yes | Yes | Yes |
| [`plot_route`](#plot_route) | Yes | Yes | Yes |
| [`trade`](#trade) | Yes | Yes | Yes |
| [`start_task`](#start_task) | Yes | Yes |  |
| [`cancel_task`](#cancel_task) | Yes | Yes |  |
| [`set_volume`](#set_volume) | Yes |  |  |
| [`finish`](#finish) |  |  | Yes |

## `ship_status` {#ship_status}

Look up the ship's sector, warp power, cargo, fighters and shields.

It takes no arguments.

## `plot_route` {#plot_route}

Find the shortest route from the ship's sector to another one. The ship doesn't move.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `destination` | integer | Yes | The sector to reach. |
| `avoid` | list of integer | No | Sectors the route must not pass through. |

## `trade` {#trade}

Buy a commodity from the port in the ship's sector, or sell one to it.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `side` | `buy` or `sell` | Yes | Whether to buy or sell. |
| `commodity` | string | Yes | The commodity's name, such as "quantum foam". |
| `quantity` | integer | Yes | How many units to trade. |
| `price_limit` | integer | No | The worst price to accept for each unit. Without one, any price will do. |

## `start_task` {#start_task}

Start a task that works through a longer job while the conversation carries on.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `job` | string | Yes | What to do and when to stop, in full. The task agent can't hear the conversation. |
| `ship` | string | No | The corp ship to use, by name. Without one, it uses the player's own ship. |

## `cancel_task` {#cancel_task}

Cancel a running task.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `ship` | string | No | The corp ship whose task to cancel, by name. Without one, it's the player's own ship. |

## `set_volume` {#set_volume}

Change how loud the agent's voice is.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `volume` | `quieter` or `louder` or `mute` or `unmute` | Yes | What to change it to. |

## `finish` {#finish}

End this task and report back to the player's agent.

| Argument | Type | Required | Meaning |
| --- | --- | --- | --- |
| `outcome` | `completed` or `failed` | Yes | Whether the job was done. |
| `summary` | string | Yes | What happened, in a sentence or two. |
