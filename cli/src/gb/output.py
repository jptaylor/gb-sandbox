"""How everything `gb` prints looks. Commands say what happened, and this decides how to show it.

In a terminal it's live and in colour, using the terminal's own colours so that it reads on any
background. Anywhere else, such as in a script or an agent, it's plain lines.
"""

import re
import signal
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from typing import Self

import typer
from rich import box
from rich.console import Console, Group, RenderableType
from rich.live import Live
from rich.markup import escape
from rich.panel import Panel
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

from gb.environments import ConfigError, Environment

out = Console(highlight=False, soft_wrap=True)
err = Console(stderr=True, highlight=False, soft_wrap=True)

MARKS = {
    "waiting": ("·", "dim"),
    "done": ("✓", "green"),
    "failed": ("×", "red"),
    "needs you": ("!", "yellow"),
}
GRADIENT = """\
 ██████╗ ██████╗  █████╗ ██████╗ ██╗███████╗███╗   ██╗████████╗
██╔════╝ ██╔══██╗██╔══██╗██╔══██╗██║██╔════╝████╗  ██║╚══██╔══╝
██║  ███╗██████╔╝███████║██║  ██║██║█████╗  ██╔██╗ ██║   ██║
██║   ██║██╔══██╗██╔══██║██║  ██║██║██╔══╝  ██║╚██╗██║   ██║
╚██████╔╝██║  ██║██║  ██║██████╔╝██║███████╗██║ ╚████║   ██║
 ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝ ╚═╝╚══════╝╚═╝  ╚═══╝   ╚═╝"""
BANG = """\
██████╗  █████╗ ███╗   ██╗ ██████╗
██╔══██╗██╔══██╗████╗  ██║██╔════╝
██████╔╝███████║██╔██╗ ██║██║  ███╗
██╔══██╗██╔══██║██║╚██╗██║██║   ██║
██████╔╝██║  ██║██║ ╚████║╚██████╔╝
╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝"""
FADE = ((31, 182, 217), (150, 100, 240), (255, 92, 138))  # cyan, violet, rose

WIDEST = 100  # a box as wide as a big terminal is hard to read


def banner() -> None:
    """The game's name in big letters, on one line or two, whichever fits. Only in a terminal."""
    top, bottom = GRADIENT.splitlines(), BANG.splitlines()
    wide = max(map(len, top))
    beside = [f"{left:<{wide}}    {right}" for left, right in zip(top, bottom, strict=True)]
    for lines in (beside, top + bottom):
        across = max(map(len, lines))
        if out.is_terminal and across <= out.width:
            out.print(Text("\n").join(_faded(line, across) for line in lines))
            out.print()
            return


def _faded(line: str, across: int) -> Text:
    text = Text()
    for column, letter in enumerate(line):
        place = column / across * (len(FADE) - 1)
        before, after = FADE[int(place)], FADE[int(place) + 1]
        mix = [round(a + (b - a) * (place % 1)) for a, b in zip(before, after, strict=True)]
        text.append(letter, f"rgb({mix[0]},{mix[1]},{mix[2]})")
    return text


def heading(env: Environment, action: str) -> None:
    """Always say which environment this is about, and make a protected one hard to miss."""
    title(env.name, action, env.protected)


def title(env: str, action: str, protected: bool = False) -> None:
    screen = out if out.is_terminal else err  # so a script reads only what was found
    style = "bold white on red" if protected else "bold cyan"
    name = f"[{style}] {escape(env)} [/]" if protected else f"[{style}]{escape(env)}[/]"
    screen.print(f"[cyan]◢◢◢[/] [bold]gb {escape(action)}[/] [dim]·[/] {name}\n")


def mark(state: str, text: str) -> None:
    """One line with a mark in front."""
    sign, style = MARKS[state]
    out.print(f"[{style}]{sign}[/]  {escape(text)}")


def would(steps: Iterable[str]) -> None:
    for step in steps:
        out.print(f"[dim]·[/]  would {escape(step)}")


def commands(rows: Iterable[tuple[str, str]]) -> None:
    """What to run next, with nothing around it that would be copied too."""
    table = Table.grid(padding=(0, 3))
    for command, meaning in rows:
        table.add_row(Text(command, "bold cyan"), meaning)
    out.print()
    out.print(table)


def rows(columns: list[str], found: list[list[str | None]]) -> None:
    """What a query found. A table if it fits, or each row down the page. Outside a terminal, one
    line for each row, with tabs between."""
    columns = [clean(name) for name in columns]
    if not columns:
        return
    if not out.is_terminal:
        for row in (columns, *found):
            line = ("null" if cell is None else clean(cell) for cell in row)
            cells = (cell.replace("\t", "\\t").replace("\n", "\\n") for cell in line)
            print("\t".join(cells), file=out.file, flush=True)  # Rich turns tabs into spaces
        return
    cells = [
        [Text("null", "dim") if c is None else Text(clean(c).expandtabs(4)) for c in row]
        for row in found
    ]
    table = Table(box=None, pad_edge=False, header_style="bold")
    for name in columns:
        table.add_column(Text(name))
    for row in cells:
        table.add_row(*row)
    endless = out.options.update(width=1_000_000)  # or it says that everything fits
    if out.measure(table, options=endless).maximum <= out.width:
        out.print(table)
        return
    for number, row in enumerate(cells):
        table = Table(box=None, pad_edge=False, show_header=False)
        table.add_column(style="bold", overflow="fold", max_width=out.width // 2)
        table.add_column(overflow="fold")
        for name, cell in zip(columns, row, strict=True):
            table.add_row(Text(name), cell)
        if number:
            out.print()
        out.print(table)


def clean(text: str) -> str:
    """Without control codes, which could change what a terminal shows. Players choose some of what
    we print, such as names."""
    plain = re.sub(r"\x1b\[[0-9;]*m", "", text)  # colours, which logs often have
    return "".join(c if c.isprintable() or c in "\n\t" else "�" for c in plain)


def stub(only: str = "") -> None:
    """End a command that isn't built. It fails, so that a script never takes it for a success.
    `only` names the part that is a stub, when the rest really ran."""
    if only:
        out.print(f"\n[yellow]![/]  Nothing ran for {only}. That part isn't built yet.")
        return
    err.print("\n[yellow]![/]  Nothing ran. This command isn't built yet.")
    raise typer.Exit(1)


def problem(error: ConfigError) -> None:
    if not err.is_terminal:
        err.print(f"Error: {escape(error.title)}")
        for line in error.problems:
            err.print(f"  • {escape(line)}")
        err.print(escape(error.hint))
        for line in error.log:
            err.print(f"  | {escape(clean(line))}")
        return
    parts: list[RenderableType] = [Text(f"• {line}") for line in error.problems]
    fix = Table.grid(padding=(0, 2))
    fix.add_row(Text("Fix", "dim"), Text(error.hint))
    parts += [Text(), fix] if parts else [fix]
    if error.log:
        parts += [
            Text("\nLast lines", "dim"),
            *(Text(f"  {clean(line)}", "red") for line in error.log),
        ]
    heading = f"[bold red]{escape(error.title)}[/]"
    width = min(err.width, WIDEST)
    # Without soft_wrap, long lines fold inside the box instead of breaking it.
    panel = Panel(
        Group(*parts), title=heading, title_align="left", border_style="red", box=box.ROUNDED
    )
    err.print()
    err.print(panel, width=width, soft_wrap=False)


@dataclass
class Step:
    name: str
    state: str = "waiting"
    note: str = ""
    began: float = 0
    took: float | None = None

    def seconds(self) -> str:
        if not self.began:
            return ""
        passed = self.took if self.took is not None else time.monotonic() - self.began
        return f"{passed:.1f}s" if passed < 10 else f"{passed:.0f}s"


@contextmanager
def _signals_wait() -> Iterator[None]:
    """Ctrl+C and the like take effect after this, instead of partway through."""
    stops = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    before = signal.pthread_sigmask(signal.SIG_BLOCK, stops)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, before)


class Display(Live):
    """Something that stays on screen while it changes. Ctrl+C waits while it appears or goes. Rich
    can't stop halfway: it would crash, or never show the next one."""

    def start(self, refresh: bool = False) -> None:
        try:
            with _signals_wait():
                super().start(refresh)
        except BaseException:
            with suppress(IndexError):  # it failed before there was anything to take away
                self.stop()
            raise

    def stop(self) -> None:
        with _signals_wait():
            super().stop()


class Steps:
    """A list of steps, all shown from the start, that stays on screen when it ends."""

    def __init__(self, *names: str):
        self.steps = [Step(name) for name in names]
        self._spinner = Spinner("dots", style="cyan")
        self._live = Display(get_renderable=self._table, console=out, refresh_per_second=10)

    def __enter__(self) -> Self:
        if out.is_terminal:
            self._live.start()
        return self

    def __exit__(self, *_: object) -> None:
        if out.is_terminal:
            self._live.stop()

    @contextmanager
    def run(self, name: str) -> Iterator[Step]:
        """Do one step. Set its `note` to say how it's going, then what came of it."""
        step = next(step for step in self.steps if step.name == name)
        step.state, step.began = "running", time.monotonic()
        try:
            yield step
        except BaseException:
            step.state, step.note = "failed", ""
            raise
        else:
            step.state = "done"
        finally:
            step.took = time.monotonic() - step.began
            if not out.is_terminal:
                mark(step.state, "  ".join(filter(None, (step.name, step.note, step.seconds()))))

    def _table(self) -> Table:
        table = Table.grid(padding=(0, 2))
        table.add_column(width=1)
        table.add_column(no_wrap=True)
        table.add_column(no_wrap=True, overflow="ellipsis", max_width=60)
        table.add_column(justify="right", no_wrap=True)
        for step in self.steps:
            sign: RenderableType = self._spinner
            if step.state != "running":
                sign = Text(*MARKS[step.state])
            name = Text(step.name, "dim" if step.state == "waiting" else "")
            table.add_row(sign, name, Text(step.note, "dim"), Text(step.seconds(), "dim"))
        return table
