# Tasks

A task is a longer job for one ship, such as a trade run. A **task agent**, a model of its own, works through it while
the player keeps talking.

> [!WARNING] Not built yet
> This is the agreed design. The code has only placeholder [tools](/agents/tools).

## How one works

1. The player asks for something that takes a while. Their agent starts a task and describes the job.
2. The task agent works in steps. Each step is one tool call.
3. It finishes and reports back, or it reaches a limit, or the player cancels it.

A task holds a **lease** on its ship and keeps renewing it. If the agent crashes, the lease runs out and the world
server ends the task.

**Tasks stop when the active session ends.** They run inside the voice or text agent, not on their own.

## Its tools

Placeholders for now, listed from the task agent's code. Each links to its arguments.

::: v-pre
<!--@include: ../generated/tools-tasks.md-->
:::

## Limits

| Setting | What it controls |
|---|---|
| `GB_TASK_MAX_STEPS` | The most steps in one task |
| `GB_TASK_MAX_SECS` | The longest a task can run |
| `GB_TASK_MAX_CORP_RUNS` | How many corp ships one character can have on tasks at once |
| `GB_TASKS_OUTLIVE_SESSION` | Nothing yet. It's for tasks that could carry on without the player, which aren't built |

`gb env show voice` shows their values.

## What it needs

A task needs nothing of its own. It uses the model key and world connection of the agent it runs in, and never relies
on the conversation. Its code is in `agents/shared/src/gb_agents/tasks`.

## TODO

- Which model it uses, and its prompt.
- How it asks the player before doing something costly.
