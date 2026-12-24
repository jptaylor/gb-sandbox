"""Watching what runs on this machine from a terminal: `gb up --attach` and `gb logs`."""

import os
import re
import selectors
import signal
import sys
import termios
import time
import tty
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from types import FrameType

from rich.live import Live
from rich.text import Text

from gb import compose
from gb.environments import ConfigError
from gb.output import Steps, mark, out

COLOURS = ("cyan", "magenta", "green", "yellow", "blue")
LEAVE = b"d"
ASKED_TO_STOP = (0, 143)  # finished, or ended by SIGTERM


class Interrupted(BaseException):
    """Ctrl+C, or a request to end. Not an Exception, so that nothing handles it by accident."""


def run(services: Sequence[str], start: Callable[[], None]) -> None:
    """Start them, show their logs, and stop them on Ctrl+C or when the terminal closes."""
    with _signals(services):
        try:
            start()
            keys = Text.assemble(
                ("Ctrl+C", "bold cyan"), " stop    ", ("d", "bold cyan"), " leave it running"
            )
            if _show(services, keys):
                mark("done", "Still running in the background. Stop it with: gb down")
                return
        except Interrupted:
            _stop(services)
            return
    _say_why(services)


def follow(services: Sequence[str]) -> None:
    """Only look. Ctrl+C ends this and nothing else."""
    for service in services:
        if not compose.container(service):
            raise ConfigError(f"{service} isn't running.", hint=f"Start it with: gb up {service}")
    try:
        # With nobody there to press Ctrl+C, show what there is and end.
        _show(services, follow=sys.stdin.isatty(), tail=50)
    except KeyboardInterrupt:
        out.print()


def _show(
    services: Sequence[str], keys: Text | None = None, follow: bool = True, tail: int = 20
) -> bool:
    """Print the logs until they end, which is False, or until someone leaves, which is True."""
    process = compose.logs(services, follow, tail)
    assert process.stdout
    logs = process.stdout.fileno()
    width = max(map(len, services))
    pending = b""
    try:
        with _keyboard(keys is not None) as keyboard, selectors.DefaultSelector() as ready:
            ready.register(logs, selectors.EVENT_READ)
            if keyboard is not None:
                ready.register(keyboard, selectors.EVENT_READ)
            footer = Live(keys, console=out, transient=True, auto_refresh=False)
            with footer if keyboard is not None and out.is_terminal else _nothing():
                while True:
                    for key, _ in ready.select():
                        data = os.read(key.fd, 65536)
                        if key.fd == keyboard:
                            if LEAVE in data.lower():
                                return True
                            if not data:
                                ready.unregister(key.fd)
                            continue
                        *lines, pending = (pending + data).split(b"\n")
                        for line in lines if data else [*lines, pending]:
                            _print(line.decode(errors="replace"), services, width)
                        if not data:
                            return False
    finally:
        compose.close(process)


def _print(line: str, services: Sequence[str], width: int) -> None:
    name, found, text = line.rstrip("\r").partition(" | ")
    service = re.sub(r"-\d+$", "", name.strip())
    if not found or service not in services:
        return  # Compose's own remarks, such as that a container ended
    colour = COLOURS[services.index(service) % len(COLOURS)]
    out.print(Text.assemble((f"{service:<{width}} │ ", colour), Text.from_ansi(text)))


def _stop(services: Sequence[str]) -> None:
    out.print()
    name = f"Stop {' and '.join(services)}"
    try:
        with Steps(name) as steps, steps.run(name) as step:
            step.note = "Ctrl+C again to stop at once"
            compose.stop(services)
            step.note = "data kept"
    except Interrupted:
        compose.kill(services)
        mark("done", "Stopped at once")


def _say_why(services: Sequence[str]) -> None:
    """The logs ended without us. `gb down` removes the containers, so give it a moment to."""
    for _ in range(6):
        left = {name: found for name in services if (found := compose.container(name))}
        if all(found.exit_code in ASKED_TO_STOP for found in left.values()):
            mark("done", "Stopped from somewhere else, such as gb down")
            return
        time.sleep(0.5)
    names = " and ".join(left)
    raise ConfigError(
        f"{names} stopped without being asked to.",
        [f"{name} ended with code {found.exit_code}" for name, found in left.items()],
        hint=f"Its last lines are above. Start it again with: gb up {' '.join(left)} --attach",
    )


@contextmanager
def _signals(services: Sequence[str]) -> Iterator[None]:
    def interrupt(number: int, frame: FrameType | None) -> None:
        raise Interrupted

    def hang_up(number: int, frame: FrameType | None) -> None:
        # The terminal has gone, so printing would fail. Stop them and leave at once.
        compose.abandon(services)
        os._exit(1)

    handlers = {signal.SIGINT: interrupt, signal.SIGTERM: interrupt, signal.SIGHUP: hang_up}
    before = {number: signal.signal(number, handler) for number, handler in handlers.items()}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


@contextmanager
def _keyboard(wanted: bool) -> Iterator[int | None]:
    """Read single keys, without waiting for Enter or showing them. Ctrl+C still works."""
    if not wanted or not sys.stdin.isatty():
        yield None
        return
    keyboard = sys.stdin.fileno()
    before = termios.tcgetattr(keyboard)
    try:
        tty.setcbreak(keyboard)
        yield keyboard
    finally:
        termios.tcsetattr(keyboard, termios.TCSADRAIN, before)


@contextmanager
def _nothing() -> Iterator[None]:
    yield
