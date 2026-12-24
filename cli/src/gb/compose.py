"""Docker Compose on this machine. So far it runs only the docs."""

import json
import re
import subprocess
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from gb.environments import ROOT, ConfigError

FILE = ROOT / "deploy" / "compose" / "local.yaml"
DOCS = "docs"
KEPT = 8  # lines of output worth showing when something fails

# Commands under way. They run outside the terminal's reach, so that Ctrl+C comes only to `gb`,
# which then decides what to stop.
_running: set[subprocess.Popen[bytes]] = set()


@dataclass(frozen=True)
class Container:
    id: str
    healthy: bool
    running: bool
    exit_code: int
    port: int | None


def container(service: str) -> Container | None:
    """What Docker knows about a service, or None if it has no container."""
    found = _read("ps", "--all", "--format", "json", service).splitlines()
    if not found:
        return None
    row = json.loads(found[0])
    ports = [p["PublishedPort"] for p in row.get("Publishers") or [] if p["PublishedPort"]]
    return Container(
        id=row["ID"],
        healthy=row["State"] == "running" and row.get("Health") in ("healthy", ""),
        running=row["State"] == "running",
        exit_code=row["ExitCode"],
        port=ports[0] if ports else None,
    )


def build(service: str, said: Callable[[str], None]) -> None:
    if service == DOCS:
        # On Linux, Docker would create this folder as root, and `pnpm install` would then fail.
        (ROOT / "docs" / "node_modules").mkdir(exist_ok=True)
    _run("build", service, said=said)


def start(service: str) -> tuple[Container, bool]:
    """Start a service and wait until it answers. Also says whether it was left as it was, which
    it is when it's already healthy and nothing about it changed."""
    before = container(service)
    # A container left by a failed start can come back without its port, so make a new one.
    fresh = () if before and before.healthy else ("--force-recreate",)
    try:
        _run("up", "--detach", "--wait", *fresh, service)
    except ConfigError as error:
        if error.log and (lines := last_lines(service)):
            error.title, error.log = f"The {service} container didn't start.", lines
            error.hint = f"See more of its log with: gb logs {service}"
        raise
    after = container(service)
    if after is None or not after.running:
        raise ConfigError(
            f"The {service} container stopped straight away.",
            hint=f"See more of its log with: gb logs {service}",
            log=last_lines(service),
        )
    return after, bool(before and before.healthy and before.id == after.id)


def last_lines(service: str) -> list[str]:
    text = _read("logs", "--no-color", "--no-log-prefix", "--tail", str(KEPT), service)
    return [line for line in text.splitlines() if line.strip()]


def logs(services: Iterable[str], follow: bool, tail: int) -> subprocess.Popen[bytes]:
    """Each line comes as `docs-1  | text`. Following ends by itself once they all stop."""
    options = ("--follow",) if follow else ()
    return _open("logs", *options, "--no-color", "--tail", str(tail), *services)


def stop(services: Iterable[str]) -> None:
    """Ask them to finish. Their containers and data stay."""
    _run("stop", *services)


def kill(services: Iterable[str]) -> None:
    _run("kill", *services)


def abandon(services: Iterable[str]) -> None:
    """Stop them without waiting, for when `gb` itself is about to go."""
    for process in list(_running):
        close(process)
    subprocess.Popen(
        _command("stop", *services),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def down() -> None:
    """Stop everything in the file. Volumes are kept."""
    _run("down")


def close(process: subprocess.Popen[bytes]) -> None:
    """End a command, whether or not it has finished."""
    _running.discard(process)
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if process.stdout:
        process.stdout.close()


def _command(*args: str) -> list[str]:
    return ["docker", "compose", "--file", str(FILE), *args]


def _open(*args: str, errors: int = subprocess.STDOUT) -> subprocess.Popen[bytes]:
    try:
        process = subprocess.Popen(
            _command(*args),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=errors,
            start_new_session=True,
        )
    except FileNotFoundError:
        raise ConfigError(
            "gb needs Docker, which isn't installed.",
            hint="Get it from https://docs.docker.com/get-docker/ and run this again.",
        ) from None
    _running.add(process)
    return process


def _run(*args: str, said: Callable[[str], None] = lambda line: None) -> None:
    """Run a command, passing on each line it prints."""
    process = _open(*args)
    kept: deque[str] = deque(maxlen=KEPT)
    try:
        assert process.stdout
        for raw in process.stdout:
            if line := raw.decode(errors="replace").strip():
                kept.append(line)
                said(line)
        code = process.wait()
    finally:
        close(process)
    if code:
        raise _explain(list(kept))


def _read(*args: str) -> str:
    process = _open(*args, errors=subprocess.PIPE)
    try:
        output, errors = process.communicate()
    finally:
        close(process)
    if process.returncode:
        raise _explain(errors.decode(errors="replace").strip().splitlines()[-KEPT:])
    return output.decode(errors="replace").strip()


def _explain(lines: list[str]) -> ConfigError:
    """Turn what Docker said into what to do about it."""
    text = "\n".join(lines)
    if re.search(r"(cannot|failed to) connect to the docker (daemon|api)", text, re.I):
        return ConfigError("Docker isn't running.", hint="Start Docker, then run this again.")
    if re.search(r"port is already allocated|address already in use", text, re.I):
        found = re.search(r"(?:\d+\.\d+\.\d+\.\d+|\]):(\d+)", text)
        again = "Stop it, then run this again."
        if not found:
            return ConfigError("Something else on this machine uses the same port.", hint=again)
        return ConfigError(
            f"Something else on this machine already uses port {found[1]}.",
            hint=f"See what it is with: lsof -i :{found[1]}\n{again}",
        )
    if "no space left on device" in text.lower():
        return ConfigError(
            "Docker has run out of disk space.", hint="See what is using it with: docker system df"
        )
    return ConfigError("Docker couldn't do that.", log=lines or ["Docker gave no reason."])
