"""Docker Compose on this machine. So far it runs Postgres, the migrations and the docs."""

import json
import os
import re
import subprocess
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from uuid import uuid4

from gb.databases import migrate_password, password
from gb.environments import ROOT, ConfigError

FILE = ROOT / "deploy" / "compose" / "local.yaml"
DATABASE = ROOT / "deploy" / "postgres" / "database.sql"
DOCS = "docs"
POSTGRES = "postgres"
SERVICES = {DOCS: "docs", POSTGRES: "world api"}  # and what to give `gb up` to start each
KEPT = 8  # lines of output worth showing when something fails


@dataclass(frozen=True)
class Container:
    id: str
    healthy: bool
    running: bool
    exit_code: int
    port: int | None


@dataclass(frozen=True)
class Answer:
    columns: list[str]
    rows: list[list[str | None]]
    more: bool  # there were others, left out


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


type Owner = Mapping[str, str] | None  # how psql signs in, or None for our own Postgres


def create_database(part: str, secrets: Mapping[str, str], owner: Owner = None) -> None:
    """Create a part's database and its two logins, or give existing ones today's passwords."""
    given = {
        "part": part,
        "password": secrets[password(part)],
        "migrate_password": secrets[migrate_password(part)],
    }
    # Sent as input, because other programs on this machine can read a command's arguments.
    script = "".join(f"\\set {name} {_quoted(value)}\n" for name, value in given.items())
    try:
        _psql(owner, "--quiet", send=script + DATABASE.read_text())
    except ConfigError as error:
        if error.log:
            error.title = f"The {part} database couldn't be created."
        raise


def has_database(part: str, owner: Owner = None) -> bool:
    ask = f"SELECT 1 FROM pg_database WHERE datname = '{part}'"
    return bool(_psql(owner, "--tuples-only", "--command", ask))


def in_use(parts: Iterable[str], owner: Owner = None) -> list[str]:
    """The databases that something is connected to."""
    names = ", ".join(f"'{part}'" for part in parts)
    # Postgres's own cleanup has no user.
    ask = f"""SELECT DISTINCT datname FROM pg_stat_activity WHERE datname IN ({names})
        AND usesysid IS NOT NULL ORDER BY 1"""
    return _psql(owner, "--tuples-only", "--no-align", "--command", ask).split()


def not_ours(parts: Iterable[str], owner: Owner = None) -> list[str]:
    """The databases with one of our names that `gb` didn't make."""
    names = ", ".join(f"'{part}'" for part in parts)
    ask = f"""SELECT datname FROM pg_database WHERE datname IN ({names})
        AND pg_get_userbyid(datdba) <> datname || '_migrate' ORDER BY 1"""
    return _psql(owner, "--tuples-only", "--no-align", "--command", ask).split()


def drop_databases(parts: Iterable[str], owner: Owner = None) -> None:
    """Delete them and everything in them. Postgres refuses while anything is connected."""
    drops = [word for part in parts for word in ("--command", f"DROP DATABASE IF EXISTS {part}")]
    _psql(owner, "--set", "ON_ERROR_STOP=1", *drops)


def query(part: str, address: str, text: str) -> Answer:
    """What one query finds. It can only read."""
    build(service := f"{part}-migrate", lambda line: None)
    env = {"GB_MIGRATE_URL": address, "GB_QUERY": text}
    try:
        return Answer(**json.loads(_once(service, "node", "main.ts", "query", env=env)))
    except ConfigError as error:
        if error.log:
            error.title = "The query didn't run."
            error.hint = "Fix what it says is wrong. This takes one query, which can only read."
        raise


def migrate(part: str, address: str, said: Callable[[str], None]) -> str:
    """Apply a part's new migrations, from this checkout, and say which."""
    return _migrations(part, address, said)


def list_migrations(part: str, address: str) -> list[str]:
    """Each one, with whether it's applied or waiting."""
    listed = _migrations(part, address, lambda line: None, "node", "main.ts", "status")
    return [line.strip() for line in listed.splitlines()]


def _migrations(part: str, address: str, said: Callable[[str], None], *command: str) -> str:
    service = f"{part}-migrate"
    build(service, said)
    try:
        return _once(service, *command, env={"GB_MIGRATE_URL": address})
    except ConfigError as error:
        if error.log:
            error.title = f"The {part} database's migrations stopped."
            error.hint = "See docs/deployment/migrations.md, under When one is refused or fails."
        raise


def _once(service: str, *command: str, env: Mapping[str, str], send: str | None = None) -> str:
    """Run a service that does one thing and stops, and return only what it says itself."""
    name = f"gb-{service}-{uuid4().hex[:8]}"
    env = {**env, "COMPOSE_PROGRESS": "quiet"}
    try:
        return _read(
            "run", "--rm", "--no-TTY", "--name", name, service, *command, send=send, env=env
        )
    except ConfigError:
        raise
    except BaseException:  # ending Compose leaves the container working, so end that too
        remove = ["docker", "rm", "--force", name]
        subprocess.run(remove, capture_output=True, start_new_session=True)
        raise


def _psql(owner: Owner, *args: str, send: str | None = None) -> str:
    """Run SQL as the owner, who needs no password from inside our own container."""
    try:
        if owner is None:
            psql = ("psql", "--username", "postgres", "--no-psqlrc", *args)
            return _read("exec", "--no-TTY", POSTGRES, *psql, send=send)
        return _once("owner", "psql", "--no-psqlrc", *args, send=send, env=owner)
    except ConfigError as error:
        if error.log:
            error.title = "Postgres refused, or couldn't be reached."
            error.hint = "Fix what it says is wrong, then run this again."
        raise


def _quoted(value: str) -> str:
    """A value for psql's `\\set`."""
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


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


def stop_later(services: Iterable[str]) -> None:
    """Stop them without waiting, for when `gb` itself is about to go."""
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


def _open(
    *args: str,
    errors: int = subprocess.STDOUT,
    input: int = subprocess.DEVNULL,
    env: Mapping[str, str] | None = None,
) -> subprocess.Popen[bytes]:
    try:
        return subprocess.Popen(
            _command(*args),
            stdin=input,
            stdout=subprocess.PIPE,
            stderr=errors,
            env={**os.environ, **(env or {})},
            start_new_session=True,  # Ctrl+C comes only to `gb`, which decides what to stop
        )
    except FileNotFoundError:
        raise ConfigError(
            "gb needs Docker, which isn't installed.",
            hint="Get it from https://docs.docker.com/get-docker/ and run this again.",
        ) from None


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


def _read(*args: str, send: str | None = None, env: Mapping[str, str] | None = None) -> str:
    """Run a command and return what it printed. `send` is its input, and `env` is added to its
    environment."""
    given = subprocess.DEVNULL if send is None else subprocess.PIPE
    process = _open(*args, errors=subprocess.PIPE, input=given, env=env)
    try:
        output, errors = process.communicate(None if send is None else send.encode())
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
    return ConfigError(
        "Docker couldn't do that.",
        hint="Fix what Docker says is wrong, then run this again.",
        log=lines or ["Docker gave no reason."],
    )
