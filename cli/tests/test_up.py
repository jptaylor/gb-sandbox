"""Starting, watching and stopping what runs on this machine, with a stand-in for Docker."""

import json
import os
import pty
import select
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import suppress
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from gb import attached, compose, env_files, main
from gb.environments import FILE, Config, ConfigError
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
        whole = self.home / "state.test"
        whole.write_text(json.dumps({"State": "exited", "ExitCode": code}))
        whole.replace(self.home / "state.json")

    def is_slow(self, command: str) -> None:
        (self.home / f"{command}.is-slow").touch()

    def still_runs(self, command: str) -> bool:
        try:
            os.kill(int((self.home / f"{command}.pid").read_text()), 0)
        except ProcessLookupError:
            return False
        return True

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
    monkeypatch.setattr(env_files, "show", lambda path: path.name)
    return Docker(tmp_path)


def fill_in(docker: Docker, *, without: Iterable[str] = ()) -> None:
    """Give `local` a value for every secret but these."""
    names = [name for name in Config().secrets_for("local") if name not in without]
    file = docker.home / ".env.local"
    file.write_text("".join(f"{name}=x\n" for name in names))
    file.chmod(0o600)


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


def test_naming_a_part_leaves_the_docs_alone(docker: Docker) -> None:
    fill_in(docker)
    assert gb("up", "voice").exit_code == 1  # nothing ran, so it mustn't look like it did
    assert docker.calls == []  # and it has no database
    assert gb("up", "world").exit_code == 0
    assert "docs" not in (docker.home / "calls").read_text()
    assert gb("up").exit_code == 0
    assert "docs" in (docker.home / "calls").read_text()


def test_a_part_with_a_database_gets_it_ready(docker: Docker) -> None:
    fill_in(docker)
    result = gb("up", "world")
    assert [call for call in docker.calls if call != "ps"] == ["build", "up", "exec", "run"]
    assert "gb logs postgres" in result.output


@pytest.mark.parametrize(
    ("command", "title"),
    [("exec", "database couldn't be created"), ("run", "database's migrations stopped")],
)
def test_a_database_that_fails_shows_why(docker: Docker, command: str, title: str) -> None:
    fill_in(docker)
    docker.fails(command, "the reason")
    error = gb("up", "world").exception
    assert isinstance(error, ConfigError)
    assert title in error.title
    assert list(error.log) == ["the reason"]


def test_a_reset_empties_nothing_that_is_in_use(
    docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    fill_in(docker)
    dropped: list[object] = []
    monkeypatch.setattr(compose, "drop_databases", lambda *args: dropped.append(args[0]))
    monkeypatch.setattr(compose, "not_ours", lambda *args: ["api"])
    monkeypatch.setattr(compose, "in_use", lambda *args: ["world"])
    error = gb("db", "reset", "--confirm", "local").exception
    assert isinstance(error, ConfigError)
    assert "didn't create the api" in error.title
    monkeypatch.setattr(compose, "not_ours", lambda *args: [])
    error = gb("db", "reset", "--confirm", "local").exception
    assert isinstance(error, ConfigError)
    assert "Nothing was changed" in error.title
    assert dropped == []
    monkeypatch.setattr(compose, "in_use", lambda *args: [])
    assert gb("db", "reset", "world", "--confirm", "local").exit_code == 0
    assert dropped == [["world"]]


def test_postgres_that_is_stopped_says_how_to_start_it(docker: Docker) -> None:
    error = gb("logs", "postgres").exception
    assert isinstance(error, ConfigError)
    assert "gb up world" in error.hint


def test_agents_without_keys_hold_up_nothing_else(docker: Docker) -> None:
    fill_in(docker, without=["DEEPGRAM_API_KEY"])  # which only voice uses
    result = gb("up")
    assert result.exit_code == 0
    assert "voice is left out. To use it, fill in DEEPGRAM_API_KEY" in result.output
    assert "would start world, api, text" in result.output
    check = gb("env", "check")
    assert check.exit_code == 0
    assert "voice is left out" in check.output


def test_an_agent_you_name_needs_its_keys(docker: Docker) -> None:
    fill_in(docker, without=["DEEPGRAM_API_KEY"])
    error = gb("up", "world", "voice").exception
    assert isinstance(error, ConfigError)
    assert error.problems == ("DEEPGRAM_API_KEY is empty (needed by voice)",)


def test_everything_else_still_needs_its_secrets(docker: Docker) -> None:
    fill_in(docker, without=["GB_DB_WORLD_PASSWORD"])
    assert isinstance(gb("up").exception, ConfigError)
    assert isinstance(gb("env", "check").exception, ConfigError)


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
        ("build", "write /x: no space left on device", "A disk is full"),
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
    docker.is_slow("stop")
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    screen.press(CTRL_C)
    screen.shows("again to stop at once")
    screen.press(CTRL_C)
    assert screen.exit_code() == 0
    assert docker.calls[-1] == "kill"


def test_leaning_on_ctrl_c_still_stops_them(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    docker.is_slow("stop")
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    with suppress(OSError):  # it may have ended before the last press
        for _ in range(6):
            screen.press(CTRL_C)
            time.sleep(0.05)
    assert screen.exit_code() == 0
    assert docker.state == "exited"


def test_an_arrow_key_is_not_d(docker: Docker, terminal: Callable[..., Terminal]) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("leave it running")
    screen.press(b"\x1b[D")
    time.sleep(0.3)
    screen.press(CTRL_C)
    assert screen.exit_code() == 0
    assert docker.state == "exited"


def test_it_says_when_it_joins_docs_that_already_run(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    gb("up", "docs")
    screen = terminal("up", "docs", "--attach")
    screen.shows("though it was already running")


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


def test_closing_the_terminal_while_they_start_leaves_nothing_running(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    docker.is_slow("up")
    screen = terminal("up", "docs", "--attach")
    screen.shows("waiting until they answer")
    assert eventually(lambda: docker.state == "running")
    os.close(screen.screen)
    assert eventually(lambda: docker.state == "exited")
    assert not docker.still_runs("up")


@pytest.mark.parametrize(
    ("command", "shown", "child"),
    [("logs docs", "hello from the docs", "logs"), ("up docs", "Build the docs", "build")],
)
def test_closing_the_terminal_leaves_no_docker_command_behind(
    docker: Docker, terminal: Callable[..., Terminal], command: str, shown: str, child: str
) -> None:
    gb("up", "docs")
    if child == "build":
        docker.is_slow("build")
        (docker.home / "build.pid").unlink()
    screen = terminal(*command.split())
    screen.shows(shown)
    assert eventually((docker.home / f"{child}.pid").exists)
    os.close(screen.screen)
    assert eventually(lambda: not docker.still_runs(child))


def test_an_unexpected_error_is_shown_and_stops_the_docs(docker: Docker) -> None:
    def start() -> bool:
        raise PermissionError("can't write there")

    with pytest.raises(ConfigError) as error:
        attached.run(["docs"], start)
    assert "can't write there" in error.value.problems
    assert eventually(lambda: "stop" in docker.calls)


def test_docs_that_outlive_their_logs_are_reported(
    docker: Docker, terminal: Callable[..., Terminal]
) -> None:
    screen = terminal("up", "docs", "--attach")
    screen.shows("hello from the docs")
    os.kill(int((docker.home / "logs.pid").read_text()), signal.SIGKILL)
    assert screen.exit_code() == 1
    assert "still running" in screen.seen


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


@pytest.mark.parametrize(
    "replacement",
    [
        "",
        "    GB_DB_API_MIGRATE_PASSWORD: [api]\n",
        "    GB_DB_API_MIGRATE_PASSWORD: {readers: [gb], only: [dev]}\n",
        "    GB_DB_API_MIGRATE_TYPO: [gb]\n",
    ],
)
def test_bad_second_database_credentials_stop_before_any_write(
    docker: Docker, monkeypatch: pytest.MonkeyPatch, replacement: str
) -> None:
    key = "GB_DB_API_MIGRATE_PASSWORD"
    yaml = docker.home / "environments.yaml"
    yaml.write_text(FILE.read_text().replace(f"    {key}: [gb]\n", replacement))
    monkeypatch.setattr(main, "Config", lambda: Config(yaml))
    if "[api]" in replacement:
        fill_in(docker)
    else:
        assert gb("setup").exit_code == 0
    for name in ("world", "api"):
        (docker.home / f"{name}.dump").touch()
    for command in (
        ("env", "check"),
        ("up",),
        ("db", "migrate"),
        ("db", "reset", "--confirm", "local"),
        ("db", "restore", str(docker.home), "--confirm", "local"),
    ):
        error = gb(*command).exception
        assert isinstance(error, ConfigError)
        assert any(key in problem for problem in error.problems)
    assert docker.calls == []
    if not replacement:
        assert gb("db", "reset", "world", "--confirm", "local").exit_code == 0
        assert docker.calls.count("build") == 1
        assert "api-migrate" not in (docker.home / "calls").read_text()


def test_reset_builds_both_images_before_deleting(
    docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    fill_in(docker)
    builds = []

    def build(service: str, said: Callable[[str], None]) -> None:
        builds.append(service)
        if service == "api-migrate":
            raise ConfigError("failed build", hint="")

    monkeypatch.setattr(compose, "build", build)
    error = gb("db", "reset", "--confirm", "local").exception
    assert isinstance(error, ConfigError) and error.title == "failed build"
    assert builds == ["world-migrate", "api-migrate"]
    assert docker.calls == []


def test_migration_refuses_a_different_confirmation_even_on_local(docker: Docker) -> None:
    fill_in(docker)
    error = gb("db", "migrate", "--confirm", "elsewhere").exception
    assert isinstance(error, ConfigError) and "the target is local" in error.title
    assert docker.calls == []


def test_protection_refuses_reset_before_reading_secrets(
    docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    yaml = docker.home / "environments.yaml"
    yaml.write_text(FILE.read_text().replace("prod", "archive"))
    monkeypatch.setattr(main, "Config", lambda: Config(yaml))
    error = gb("db", "reset", "--target", "archive", "--confirm", "archive").exception
    assert isinstance(error, ConfigError) and "archive is protected" in error.title
    assert docker.calls == []


@pytest.mark.parametrize("command", ["up", "env check"])
def test_agent_choice_and_validation_share_one_read(
    docker: Docker, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    fill_in(docker)
    read = env_files.read

    def once(*args) -> dict[str, str]:
        values = read(*args)
        (docker.home / ".env.local").unlink()
        return values

    monkeypatch.setattr(env_files, "read", once)
    assert gb(*command.split()).exit_code == 0


def test_log_failure_reports_only_recent_diagnostics(docker: Docker) -> None:
    fill_in(docker)
    assert gb("up", "world").exit_code == 0
    messages = [f"reason {i}" for i in range(compose.KEPT + 1)]
    docker.fails("logs", "\n".join([*messages, "postgres-1 | database message"]))
    result = gb("logs", "postgres")
    assert result.exit_code == 1
    assert isinstance(result.exception, ConfigError)
    assert list(result.exception.log) == messages[1:]
    assert "database message" in result.output
    assert docker.state == "running"
