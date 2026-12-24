# Tools

A tool is something an agent can do or look up. This page is written from the agents' code
each time a tool is committed, and the model is told the same names, arguments and meanings.

> [!WARNING] These are placeholders
> They show how tools are written and listed. Each has a real name, arguments and description, but does nothing yet.

::: v-pre
<!--@include: ../generated/tools.md-->
:::

## Add a tool

A tool is one async function. Its name, arguments and docstring say everything about it:

<<< ../../agents/shared/src/gb_agents/tools/game.py#trade{python}

1. **Write it once.** A tool that several agents use goes in `agents/shared/src/gb_agents/tools`. One that only a single
   agent uses goes in that agent's `tools.py`.
2. **Describe every argument** in the docstring. Use `Literal` when only a few values are allowed.
3. **Add it to the `TOOLS` list** of each agent that should have it.
4. **Commit.** The commit hook rewrites this page. To see it sooner:

```bash
uv run --project agents agents/tools_page.py
```

It stops if two different tools share a name, or an argument has no description.
