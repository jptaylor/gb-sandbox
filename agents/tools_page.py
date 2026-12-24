"""Writes the docs' lists of tools from the agents' own code, so nobody has to keep them up to date.

    uv run --project agents agents/tools_page.py

A commit that changes an agent runs this for you: see .config/lefthook.yml.
"""

import inspect
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pipecat.adapters.llm.schemas.direct_function import DirectFunctionWrapper
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema

from gb_agents.tasks.tools import TOOLS as TASK_TOOLS
from gb_text.tools import TOOLS as TEXT_TOOLS
from gb_voice.tools import TOOLS as VOICE_TOOLS

GENERATED = Path(__file__).parents[1] / "docs" / "generated"
# After renaming or removing one, delete its old tools-<name>.md and fix the page that includes it.
AGENTS = {"Voice": VOICE_TOOLS, "Text": TEXT_TOOLS, "Tasks": TASK_TOOLS}


def page(agents: Mapping[str, Sequence[Callable[..., Any]]]) -> str:
    """Every tool once, read the way Pipecat reads it for the model."""
    tools: dict[str, DirectFunctionWrapper] = {}
    users: dict[str, list[str]] = {}
    for agent, listed in agents.items():
        for tool in ToolsSchema(standard_tools=list(listed)).direct_functions:
            if tools.setdefault(tool.name, tool).function is not tool.function:
                raise ValueError(f"Two different tools are called {tool.name}. Share one of them.")
            readers = users.setdefault(tool.name, [])
            if agent in readers:
                raise ValueError(f"{agent} lists {tool.name} twice.")
            readers.append(agent)
    header = ["Tool", *agents]
    rows = [
        [f"[`{name}`](#{name})", *("Yes" if agent in users[name] else "" for agent in agents)]
        for name in tools
    ]
    return "\n\n".join([_table(header, rows), *map(_section, tools.values())]) + "\n"


def summary(tools: Sequence[Callable[..., Any]]) -> str:
    """One agent's tools, each linked to its place on the full page."""
    listed = ToolsSchema(standard_tools=list(tools)).direct_functions
    rows = [
        [f"[`{tool.name}`](/agents/tools#{tool.name})", _plain(tool.description)] for tool in listed
    ]
    return _table(["Tool", "What it does"], rows) + "\n"


def _section(tool: DirectFunctionWrapper) -> str:
    if not tool.description:
        raise ValueError(f"{tool.name} has no docstring, so the model can't tell what it does.")
    text = f"## `{tool.name}` {{#{tool.name}}}\n\n{_plain(tool.description)}"
    signature = inspect.signature(tool.function).parameters
    rows = []
    for name, schema in tool.properties.items():
        if not schema.get("description"):
            raise ValueError(f"{tool.name} doesn't say what {name} is. Add it to the docstring.")
        default = signature[name].default
        needed = "No" if default is None else f"No, default `{default!r}`"
        if name in tool.required:
            needed = "Yes"
        try:
            kind = _type(schema)
        except ValueError as error:
            raise ValueError(f"{tool.name}: {name} {error}") from None
        rows.append([f"`{name}`", kind, needed, _plain(schema["description"])])
    if not rows:
        return f"{text}\n\nIt takes no arguments."
    return f"{text}\n\n{_table(['Argument', 'Type', 'Required', 'Meaning'], rows)}"


def _plain(text: str) -> str:
    """Keep `<` from being read as HTML. The page keeps text in backticks, and `{{`, safe itself."""
    return re.sub(r"(`[^`]*`)|<", lambda found: found[1] or "&lt;", text)


def _type(schema: Mapping[str, Any]) -> str:
    if "properties" in schema or schema.get("additionalProperties"):
        raise ValueError("has fields of its own, which the docs can't show yet. Add that to _type.")
    if "enum" in schema:
        return " or ".join(f"`{value}`" for value in schema["enum"])
    if "anyOf" in schema:  # None only means that it can be left out, which has its own column
        return " or ".join(_type(kind) for kind in schema["anyOf"] if kind != {"type": "null"})
    if schema.get("type") == "array" and "items" in schema:
        return f"list of {_type(schema['items'])}"
    return schema.get("type", "any")


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    cells = [[" ".join(cell.split()).replace("|", "\\|") for cell in line] for line in lines]
    return "\n".join(f"| {' | '.join(line)} |" for line in cells)


if __name__ == "__main__":
    (GENERATED / "tools.md").write_text(page(AGENTS))
    for agent, tools in AGENTS.items():
        (GENERATED / f"tools-{agent.lower()}.md").write_text(summary(tools))
