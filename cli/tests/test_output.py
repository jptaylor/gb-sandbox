"""How things look, where it depends on the terminal."""

import io

import pytest
from rich.console import Console

from gb import output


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
    console = Console(file=screen, width=width, force_terminal=terminal, soft_wrap=True)
    monkeypatch.setattr(output, "out", console)
    output.banner()
    assert len(screen.getvalue().strip().splitlines()) == lines
