"""How things look, where it depends on the terminal."""

import io
import signal

import pytest
from rich.console import Console
from rich.text import Text

from gb import output
from gb.environments import ConfigError


@pytest.mark.parametrize(
    ("width", "terminal", "lines"),
    [
        (120, True, 6),
        (102, True, 6),
        (101, True, 12),
        (63, True, 12),
        (62, True, 0),
        (120, False, 0),
    ],
)
def test_the_name_fits_or_stays_away(
    monkeypatch: pytest.MonkeyPatch, width: int, terminal: bool, lines: int
) -> None:
    screen = io.StringIO()
    console = Console(file=screen, width=width, height=24, force_terminal=terminal, soft_wrap=True)
    monkeypatch.setattr(output, "out", console)
    output.banner()
    assert len(screen.getvalue().strip().splitlines()) == lines


def shown(monkeypatch: pytest.MonkeyPatch, width: int, terminal: bool) -> str:
    screen = io.StringIO()
    console = Console(file=screen, width=width, height=24, force_terminal=terminal, soft_wrap=True)
    monkeypatch.setattr(output, "out", console)
    found = [["1", "Ada\tL\x1b[2J", "ada@example.com"], ["2", None, None]]
    output.rows(["id", "name\x1b[2J", "email"], found)
    return screen.getvalue()


def test_rows_are_plain_lines_in_a_script(monkeypatch: pytest.MonkeyPatch) -> None:
    text = shown(monkeypatch, width=5, terminal=False)
    assert text.splitlines() == [
        "id\tname�[2J\temail",
        "1\tAda\\tL�[2J\tada@example.com",
        "2\tnull\tnull",
    ]


def test_rows_that_are_too_wide_go_down_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    beside = Text.from_ansi(shown(monkeypatch, width=80, terminal=True)).plain.splitlines()
    below = Text.from_ansi(shown(monkeypatch, width=26, terminal=True)).plain.splitlines()
    assert len(beside) == 3
    assert [line.split()[0] for line in below if line.strip()] == ["id", "name�[2J", "email"] * 2


@pytest.mark.parametrize("terminal", [True, False])
def test_an_error_never_passes_on_control_codes(
    monkeypatch: pytest.MonkeyPatch, terminal: bool
) -> None:
    screen = io.StringIO()
    monkeypatch.setattr(output, "err", Console(file=screen, width=80, force_terminal=terminal))
    output.problem(ConfigError("No", hint="", log=["\x1b[31mred\x1b[0m \x1b[2Jgone"]))
    assert "\x1b[2J" not in screen.getvalue()
    assert "red �[2Jgone" in screen.getvalue()


# What Rich is doing when Ctrl+C comes.
MOMENTS = {
    "before it's drawn": "show_cursor",
    "as it's drawn": "print",
    "as it goes": "clear_live",
}


@pytest.mark.parametrize("moment", MOMENTS)
def test_ctrl_c_at_a_bad_moment_doesnt_hide_the_next_display(
    monkeypatch: pytest.MonkeyPatch, moment: str
) -> None:
    monkeypatch.setenv("TERM", "xterm-256color")  # Rich needs a live terminal to redraw.
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    screen = io.StringIO()
    console = Console(file=screen, width=60, force_terminal=True)
    first = output.Display("first", console=console, auto_refresh=False)
    name = MOMENTS[moment]
    real = getattr(console, name)
    calls = 0

    def pressed(*args: object, **kwargs: object) -> object:
        nonlocal calls
        calls += 1
        if calls == 1:
            signal.raise_signal(signal.SIGINT)
        return real(*args, **kwargs)

    monkeypatch.setattr(console, name, pressed)
    try:
        with pytest.raises(KeyboardInterrupt), first:
            pass
        with output.Display("second", console=console, auto_refresh=False):
            assert "second" in screen.getvalue()
    finally:
        signal.signal(signal.SIGINT, before)
    assert screen.getvalue().endswith("\x1b[?25h")  # the cursor is back
