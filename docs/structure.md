# Codebase structure

Where everything lives, and what to touch when you change something.

## Where everything lives

<!--@include: ../AGENTS.md#where-->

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
