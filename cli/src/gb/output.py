"""Everything the CLI prints."""

from collections.abc import Iterable

from rich.console import Console
from rich.markup import escape

from gb.environments import ConfigError, Environment

out = Console(highlight=False, soft_wrap=True)
err = Console(stderr=True, highlight=False, soft_wrap=True)


def heading(env: Environment, action: str) -> None:
    """Always say which environment this is about, and make a protected one hard to miss."""
    style = "bold white on red" if env.protected else "bold cyan"
    out.print(f"[{style}] {escape(env.name)} [/] {escape(action)}")


def would(steps: Iterable[str]) -> None:
    for step in steps:
        out.print(f"  would {escape(step)}")


def stub(only: str = "") -> None:
    """`only` names the part of the command that is a stub, when the rest really ran."""
    if only:
        out.print(f"[dim]Nothing ran for {only}. That part is a stub.[/]")
    else:
        out.print("[dim]Nothing ran. This command is a stub.[/]")


def problem(error: ConfigError) -> None:
    err.print(f"[bold red]Error:[/] {escape(error.title)}")
    for line in error.problems:
        err.print(f"  • {escape(line)}")
    if error.hint:
        err.print(escape(error.hint))
