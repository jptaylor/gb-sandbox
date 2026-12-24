"""Starting, watching and stopping what runs on this machine, with a stand-in for Docker."""

import json
import os
import pty
import select
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from gb import env_files
from gb.environments import ConfigError
from gb.main import app

CTRL_C = b"\x03"


class Docker:
    """The stand-in: what it was asked, and what state its container is in."""

    def __init__(self, home: Path):
        self.home = home

    @property
    def calls(self) -> list[str]:
        file = self.home / "calls"
        return [line.split()[0] for line in file.read_text().splitlines()] if file.exists() else []

    @property
    def state(self) -> str:
        file = self.home / "state.json"
        return json.loads(file.read_text())["State"] if file.exists() else "gone"

    def ends(self, code: int) -> None:
        (self.home / "state.json").write_text(json.dumps({"State": "exited", "ExitCode": code}))

    def fails(self, command: str, message: str) -> None:
        (self.home / f"{command}.fails").write_text(message)


@pytest.fixture
def docker(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Docker:
    """On a machine with no secrets files."""
    fake = tmp_path / "docker"
    fake.write_text(
        f"#!{sys.executable}\n" + (Path(__file__).parent / "fake_docker.py").read_text()
    )
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)
    monkeypatch.setenv("FAKE_DOCKER", str(tmp_path))
    monkeypatch.setattr(env_files, "path_for", lambda name: tmp_path / f".env.{name}")
    return Docker(tmp_path)


def gb(*args: str) -> Result:
    return CliRunner().invoke(app, args)


class Terminal:
    """`gb` in a terminal of its own, which can be typed into and closed."""

    def __init__(self, *args: str):
        self.seen = ""
        self.pid, self.screen = pty.fork()
        if self.pid == 0:
            os.environ["TERM"] = "xterm-256color"
            command = str(Path(sys.executable).parent / "gb")
            os.execv(command, [command, *args])

    def press(self, keys: bytes) -> None:
        os.write(self.screen, keys)

    def read(self) -> bool:
        """Take in what it printed, or say that it has gone."""
        if select.select([self.screen], [], [], 0.05)[0]:
            try:
                data = os.read(self.screen, 65536)
            except OSError:  # how Linux says the other end has closed
                return False
            self.seen += data.decode(errors="replace")
            return bool(data)
        return True

    def shows(self, text: str) -> None:
        end = time.monotonic() + 20
        while text not in self.seen:
            assert self.read() and time.monotonic() < end, f"never showed {text!r}:\n{self.seen}"

    def exit_code(self) -> int:
        end = time.monotonic() + 20
        while self.read():
            assert time.monotonic() < end, f"never ended:\n{self.seen}"
        return os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])


@pytest.fixture
def terminal(docker: Docker) -> Iterator[Callable[..., Terminal]]:
    opened: list[Terminal] = []

    def start(*args: str) -> Terminal:
        opened.append(Terminal(*args))
        return opened[-1]

    yield start
    for one in opened:
        try:
            os.kill(one.pid, signal.SIGKILL)
            os.waitpid(one.pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass  # it had ended, as it should


def eventually(true: Callable[[], bool]) -> bool:
    end = time.monotonic() + 10
    while not true() and time.monotonic() < end:
        time.sleep(0.05)
    return true()


# ------------------------------------------------------------------ in the background


def test_the_docs_start_without_secrets(docker: Docker) -> None:
    result = gb("up", "docs")
    assert result.exit_code == 0
    assert "http://localhost:5180" in result.output
    assert docker.state == "running"


def test_docs_that_already_run_are_left_alone(docker: Docker) -> None:
    gb("up", "docs")
    assert "already running" in gb("up", "docs").output
    starts = [line for line in (docker.home / "calls").read_text().splitlines() if "up" in line]
    assert ["--force-recreate" in line for line in starts] == [True, False]


def test_naming_a_part_leaves_the_docs_alone(
    docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(env_files, "load", lambda *args, **kwargs: {})
    assert gb("up", "world").exit_code == 1  # nothing ran, so it mustn't look like it did
    assert docker.calls == []
    assert gb("up").exit_code == 0
    assert docker.state == "running"


def test_down_keeps_data(docker: Docker) -> None:
    gb("up", "docs")
    assert gb("down").exit_code == 0
    assert docker.state == "gone"
    asked = (docker.home / "calls").read_text().split()
    assert not any("volume" in word or word == "-v" for word in asked)


@pytest.mark.parametrize(
    ("command", "said", "title"),
    [
        ("build", "Cannot connect to the Docker daemon at unix:///x", "Docker isn't running"),
        ("build", "failed to connect to the docker API at unix:///x", "Docker isn't running"),
        ("build", "write /x: no space left on device", "out of disk space"),
        ("up", "Bind for 127.0.0.1:5180 failed: port is already allocated", "uses port 5180"),
        ("up", "listen tcp 127.0.0.1:5180: bind: address already in use", "uses port 5180"),
        ("build", "something nobody expected", "Docker couldn't do that"),
    ],
)
def test_a_docker_failure_says_what_to_do(
    docker: Docker, command: str, said: str, title: str
) -> None:
    docker.fails(command, said)
    result = gb("up", "docs")
    assert isinstance(result.exception, ConfigError)
    assert title in result.exception.title
    assert result.exception.hint or said in result.exception.log


def test_a_container_that_never_answers_shows_its_log(docker: Docker) -> None:
    docker.fails("up", "container gradient-bang-docs-1 is unhealthy")
    error = gb("up", "docs").exception
    assert isinstance(error, ConfigError)
    assert list(error.log) == ["hello from the docs"]
    assert "gb logs docs" in error.hint


def test_no_docker_at_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ConfigError, match="isn't installed"):
        CliRunner().invoke(app, ["down"], catch_exceptions=False)


# ------------------------------------------------------------------ in a terminal


def test_ctrl_c_stops_the_docs(docker: Docker, terminal: Callable[..., Terminal]) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("hello from the docs")
    screen.shows("leave it running")
    screen.press(CTRL_C)
    assert screen.exit_code() == 0
    assert "data kept" in screen.seen
    assert docker.state == "exited"


def test_a_second_ctrl_c_stops_them_at_once(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    (docker.home / "stop.is-slow").touch()
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    screen.press(CTRL_C)
    screen.shows("again to stop at once")
    screen.press(CTRL_C)
    assert screen.exit_code() == 0
    assert docker.calls[-1] == "kill"


def test_d_leaves_the_docs_running(docker: Docker, terminal: Callable[..., Terminal]) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    screen.press(b"d")
    assert screen.exit_code() == 0
    assert "stop" not in docker.calls
    assert docker.state == "running"


def test_closing_the_terminal_leaves_nothing_running(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    os.close(screen.screen)
    assert eventually(lambda: docker.state == "exited")


def test_gb_down_elsewhere_ends_it_normally(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    gb("down")
    assert screen.exit_code() == 0
    assert "somewhere else" in screen.seen


def test_docs_that_stop_by_themselves_are_a_failure(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    docker.ends(1)
    assert screen.exit_code() == 1
    assert "without being asked" in screen.seen


def test_ctrl_c_on_logs_stops_nothing(docker: Docker, terminal: Callable[..., Terminal]) -> None:
    gb("up", "docs")
    screen = terminal("logs", "docs")
    screen.shows("hello from the docs")
    screen.press(CTRL_C)
    assert screen.exit_code() == 0
    assert docker.state == "running"


def test_logs_end_when_nobody_can_press_ctrl_c(docker: Docker) -> None:
    gb("up", "docs")
    command = str(Path(sys.executable).parent / "gb")
    done = subprocess.run(
        [command, "logs", "docs"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20
    )
    assert b"hello from the docs" in done.stdout
    assert b"\x1b" not in done.stdout  # plain, with no colours or movement
