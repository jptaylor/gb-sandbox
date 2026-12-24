"""Watching what runs on this machine from a terminal: `gb up --attach` and `gb logs`."""

import errno
import os
import re
import selectors
import signal
import sys
import termios
import time
import tty
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext, suppress
from types import FrameType

from rich.text import Text

from gb import compose
from gb.environments import ConfigError
from gb.output import Display, Steps, mark, out

COLOURS = ("cyan", "magenta", "green", "yellow", "blue")
LEAVE = b"d"
ASKED_TO_STOP = (0, 143)  # finished, or ended by SIGTERM


class Interrupted(BaseException):
    """Ctrl+C, or a request to end. Not an Exception, so that nothing handles it by accident."""


class HungUp(BaseException):
    """The terminal has gone."""


class Signals:
    """Turns signals into exceptions, but never so many that stopping gets interrupted too."""

    def __init__(self) -> None:
        self.presses = 0
        self.over = False  # nothing is left to interrupt

    def interrupt(self, number: int, frame: FrameType | None) -> None:
        self.presses += 1
        if self.presses <= 2 and not self.over:
            raise Interrupted

    def hang_up(self, number: int, frame: FrameType | None) -> None:
        if self.over:
            return
        self.over = True
        # Printing to a closed terminal fails, and tidying up on the way out prints.
        nowhere = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nowhere, sys.stdout.fileno())
        os.dup2(nowhere, sys.stderr.fileno())
        raise HungUp

    @contextmanager
    def caught(self) -> Iterator[None]:
        handlers = {signal.SIGINT: self.interrupt, signal.SIGTERM: self.interrupt}
        if signal.getsignal(signal.SIGHUP) is not signal.SIG_IGN:  # as `nohup` leaves it
            handlers[signal.SIGHUP] = self.hang_up
        before = {number: signal.signal(number, handler) for number, handler in handlers.items()}
        try:
            yield
        finally:
            if self.presses:  # one press too many shouldn't spoil a clean end
                before |= {signal.SIGINT: signal.SIG_IGN, signal.SIGTERM: signal.SIG_IGN}
            for number, handler in before.items():
                signal.signal(number, handler)


def run(services: Sequence[str], start: Callable[[], bool]) -> None:
    """Start them, show their logs, and stop them on Ctrl+C or when the terminal closes. `start`
    says whether they were running already."""
    signals = Signals()
    with signals.caught():
        try:
            _attend(services, start, signals)
        except (HungUp, SystemExit, OSError) as error:  # Rich exits when its output is cut off
            signals.over = True
            compose.stop_later(services)
            if isinstance(error, OSError) and error.errno != errno.EIO:  # EIO: no terminal
                raise ConfigError(
                    "gb had to stop.", [str(error)], hint="Fix that, then run this again."
                ) from None
            raise SystemExit(1) from None


def _attend(services: Sequence[str], start: Callable[[], bool], signals: Signals) -> None:
    try:
        try:
            _stay(services, start())
        except Interrupted:
            _stop(services, at_once=signals.presses > 1)
        signals.over = True
    except Interrupted:
        compose.kill(services)
        mark("done", "Stopped at once")


def _stay(services: Sequence[str], joined: bool) -> None:
    keys = Text.assemble(
        ("Ctrl+C", "bold cyan"),
        " stop, though it was already running    " if joined else " stop    ",
        ("d", "bold cyan"),
        " leave it running",
    )
    if _show(services, keys):
        mark("done", "Still running in the background. Stop it with: gb down")
    else:
        _say_why(services)


def follow(services: Sequence[str]) -> None:
    """Only look. Ctrl+C ends this and nothing else."""
    for service in services:
        if not compose.container(service):
            again = compose.SERVICES[service]
            raise ConfigError(f"{service} isn't running.", hint=f"Start it with: gb up {again}")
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
    diagnostics: deque[str] = deque(maxlen=compose.KEPT)
    try:
        with _keyboard(keys is not None) as keyboard, selectors.DefaultSelector() as ready:
            ready.register(logs, selectors.EVENT_READ)
            if keyboard is not None:
                ready.register(keyboard, selectors.EVENT_READ)
            footer = Display(keys, console=out, transient=True, auto_refresh=False)
            with footer if keyboard is not None and out.is_terminal else nullcontext():
                while True:
                    for key, _ in ready.select():
                        data = os.read(key.fd, 65536)
                        if key.fd == keyboard:
                            if data.lower() == LEAVE:  # arrow keys and pasted text can contain it
                                return True
                            if not data:
                                ready.unregister(key.fd)
                            continue
                        *lines, pending = (pending + data).split(b"\n")
                        for line in lines if data else [*lines, pending]:
                            text = line.decode(errors="replace")
                            if text.strip() and not _print(text, services, width):
                                diagnostics.append(text.strip())
                        if not data:
                            # Attached sessions diagnose a lost reader from container state
                            # when Compose gave no reason (for example after a signal).
                            if process.wait() and (keys is None or diagnostics):
                                raise compose.explain(list(diagnostics))
                            return False
    finally:
        compose.close(process)


def _print(line: str, services: Sequence[str], width: int) -> bool:
    name, found, text = line.rstrip("\r").partition(" | ")
    service = re.sub(r"-\d+$", "", name.strip())
    if not found or service not in services:
        return False  # Compose's own remarks, such as that a container ended
    colour = COLOURS[services.index(service) % len(COLOURS)]
    out.print(Text.assemble((f"{service:<{width}} │ ", colour), Text.from_ansi(text)))
    return True


def _stop(services: Sequence[str], at_once: bool) -> None:
    if at_once:
        raise Interrupted
    out.print()
    name = f"Stop {' and '.join(services)}"
    with Steps(name) as steps, steps.run(name) as step:
        step.note = "Ctrl+C again to stop at once"
        compose.stop(services)
        step.note = "data kept"


def _say_why(services: Sequence[str]) -> None:
    """The logs ended without us. `gb down` removes the containers, so give it a moment to."""
    for _ in range(6):
        left = {name: found for name in services if (found := compose.container(name))}
        if not any(
            found.running or found.exit_code not in ASKED_TO_STOP for found in left.values()
        ):
            mark("done", "Stopped from somewhere else, such as gb down")
            return
        time.sleep(0.5)
    names = " and ".join(left)
    if any(found.running for found in left.values()):
        raise ConfigError(
            f"The logs of {names} ended, but it's still running.",
            hint=f"See them again with: gb logs {' '.join(left)}\nStop it with: gb down",
        )
    raise ConfigError(
        f"{names} stopped without being asked to.",
        [f"{name} ended with code {found.exit_code}" for name, found in left.items()],
        hint="Its last lines are above. Start it again with: "
        f"gb up {' '.join(compose.SERVICES[name] for name in left)} --attach",
    )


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
        with suppress(termios.error):  # the terminal may have gone
            termios.tcsetattr(keyboard, termios.TCSADRAIN, before)
