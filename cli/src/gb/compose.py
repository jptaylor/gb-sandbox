"""Docker Compose on this machine. So far it runs Postgres, the migrations and the docs."""

import json
import os
import re
import subprocess
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import IO
from uuid import uuid4

from gb.databases import migrate_password, migrating, password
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


def create_database(
    part: str, secrets: Mapping[str, str], owner: Owner = None, database: str = ""
) -> None:
    """Create a part's database and its two logins, or give existing ones today's passwords."""
    given = {
        "part": part,
        "database": database or part,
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


def not_ours(names: Iterable[str], owner: Owner = None) -> list[str]:
    """The databases with these names that `gb` didn't make. One such as `world_loading` is the
    world's too."""
    quoted = ", ".join(f"'{name}'" for name in names)
    ask = f"""SELECT datname FROM pg_database WHERE datname IN ({quoted})
        AND pg_get_userbyid(datdba) <> split_part(datname, '_', 1) || '_migrate' ORDER BY 1"""
    return _psql(owner, "--tuples-only", "--no-align", "--command", ask).split()


def let_in(parts: Iterable[str], allowed: bool, owner: Owner = None) -> None:
    """Whether the running parts may connect to their databases."""
    verb, to = ("GRANT", "TO") if allowed else ("REVOKE", "FROM")
    names = ", ".join(f"'{part}'" for part in parts)
    change = f"""SELECT format('{verb} CONNECT ON DATABASE %I {to} %I', datname, datname)
        FROM pg_database WHERE datname IN ({names}) \\gexec"""
    _psql(owner, "--quiet", "--set", "ON_ERROR_STOP=1", send=change)


def drop_databases(names: Iterable[str], owner: Owner = None, force: bool = False) -> None:
    """Delete them and everything in them. Postgres refuses while anything is connected, unless
    it's told to `force` them off."""
    how = " WITH (FORCE)" if force else ""
    drops = [w for name in names for w in ("--command", f"DROP DATABASE IF EXISTS {name}{how}")]
    _psql(owner, "--quiet", "--set", "ON_ERROR_STOP=1", *drops)


def dump(part: str, file: Path, owner: Owner = None) -> None:
    """Save a part's database to a new file, which only you can read."""
    file.touch(mode=0o600, exist_ok=False)
    with file.open("wb") as into:
        _postgres(owner, "pg_dump", "--format=custom", f"--dbname={part}", into=into)


# `pg_restore` can only leave things out with a list of what to keep. We leave out the rights that
# future tables get, because we set those ourselves, and a provider adds some that only it may set.
LOAD = """set -e
rm -rf /tmp/gb-restore.* # left behind if this container was killed
folder=$(mktemp -d /tmp/gb-restore.XXXXXX)
trap 'rm -rf "$folder"' EXIT
cat > "$folder/dump"
pg_restore --list "$folder/dump" > "$folder/all"
grep -vE '^[0-9]+; [0-9]+ [0-9]+ DEFAULT ACL ' "$folder/all" > "$folder/keep"
set -- --single-transaction --exit-on-error --no-owner "$@"
pg_restore --use-list="$folder/keep" "$@" "$folder/dump" 2> "$folder/errors" || {
  head -n 4 "$folder/errors" >&2 # the first says why, and the rest is the SQL
  exit 1
}
"""


def load(
    part: str, database: str, file: Path, secrets: Mapping[str, str], owner: Owner = None
) -> None:
    """Make a new database from a file, with all of it or nothing."""
    create_database(part, secrets, owner, database)
    # The file says what the running part may do with each table, and can only add to this.
    defaults = f"ALTER DEFAULT PRIVILEGES FOR ROLE {migrating(part)} IN SCHEMA public REVOKE ALL ON"
    none = [f"{defaults} {things} FROM {part}" for things in ("TABLES", "SEQUENCES")]
    _psql(owner, "--quiet", f"--dbname={database}", "--command", "; ".join(none))
    into = (f"--role={migrating(part)}", f"--dbname={database}")
    with file.open("rb") as send:
        _postgres(owner, "sh", "-c", LOAD, "sh", *into, send=send)
    create_database(part, secrets, owner, database)  # for the tables that come later


def pause(database: str, owner: Owner = None) -> bool:
    """Put a world in maintenance mode, unless it's from before there was one."""
    change = """SELECT to_regclass('public.game') IS NOT NULL AS found \\gset
\\if :found
  UPDATE game SET maintenance = true;
  INSERT INTO game (maintenance) SELECT true WHERE NOT EXISTS (SELECT FROM game);
  \\echo paused
\\endif
"""
    told = ("--quiet", "--set", "ON_ERROR_STOP=1", f"--dbname={database}")
    return _psql(owner, *told, send=change) == "paused"


def swap_databases(names: Mapping[str, tuple[str, str]], owner: Owner = None) -> None:
    """Give each part the database called the first name, and call the one it had the second. All of
    them change or none do. Postgres refuses while anything is connected."""
    swaps = [
        f"ALTER DATABASE {before} RENAME TO {after}"
        for part, (loaded, old) in names.items()
        for before, after in ((part, old), (loaded, part))
        if before == loaded or has_database(part, owner)
    ]
    sql = f"BEGIN; {'; '.join(swaps)}; COMMIT"
    _psql(owner, "--quiet", "--set", "ON_ERROR_STOP=1", "--command", sql)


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


def _once(
    service: str,
    *command: str,
    env: Mapping[str, str],
    send: str | IO[bytes] | None = None,
    into: IO[bytes] | None = None,
) -> str:
    """Run a service that does one thing and stops, and return only what it says itself."""
    name = f"gb-{service}-{uuid4().hex[:8]}"
    env = {**env, "COMPOSE_PROGRESS": "quiet"}
    try:
        options = ("--rm", "--no-TTY", "--name", name)
        return _read("run", *options, service, *command, send=send, env=env, into=into)
    except ConfigError:
        raise
    except BaseException:  # ending Compose leaves the container working, so end that too
        remove = ["docker", "rm", "--force", "--volumes", name]
        subprocess.run(remove, capture_output=True, start_new_session=True)
        raise


def _psql(owner: Owner, *args: str, send: str | None = None) -> str:
    return _postgres(owner, "psql", "--no-psqlrc", *args, send=send)


def _postgres(
    owner: Owner,
    program: str,
    *args: str,
    send: str | IO[bytes] | None = None,
    into: IO[bytes] | None = None,
) -> str:
    """Run one of Postgres's own programs as the owner, who needs no password from inside our own
    container."""
    try:
        if owner is None:
            inside = ("exec", "--no-TTY", "--env", "PGUSER=postgres", POSTGRES)
            return _read(*inside, program, *args, send=send, into=into)
        return _once("owner", program, *args, send=send, env=owner, into=into)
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
    input: int | IO[bytes] = subprocess.DEVNULL,
    output: int | IO[bytes] = subprocess.PIPE,
    env: Mapping[str, str] | None = None,
) -> subprocess.Popen[bytes]:
    try:
        return subprocess.Popen(
            _command(*args),
            stdin=input,
            stdout=output,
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


def _read(
    *args: str,
    send: str | IO[bytes] | None = None,
    env: Mapping[str, str] | None = None,
    into: IO[bytes] | None = None,
) -> str:
    """Run a command and return what it printed, unless that goes `into` a file. `send` is its
    input, and `env` is added to its environment."""
    given = subprocess.PIPE if isinstance(send, str) else send or subprocess.DEVNULL
    process = _open(
        *args, errors=subprocess.PIPE, input=given, output=into or subprocess.PIPE, env=env
    )
    try:
        output, errors = process.communicate(send.encode() if isinstance(send, str) else None)
    finally:
        close(process)
    if process.returncode:
        raise _explain(errors.decode(errors="replace").strip().splitlines()[-KEPT:])
    return (output or b"").decode(errors="replace").strip()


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
            "A disk is full: this machine's, or the one Docker uses.",
            hint="Free some space. See what Docker is using with: docker system df",
        )
    return ConfigError(
        "Docker couldn't do that.",
        hint="Fix what Docker says is wrong, then run this again.",
        log=lines or ["Docker gave no reason."],
    )
