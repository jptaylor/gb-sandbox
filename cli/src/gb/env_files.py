"""Read and create deploy/.env.<name>. Nothing else touches these files, so moving to a secret
manager later means replacing this module and nothing more."""

import os
import secrets
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from gb.databases import DATABASES, SETTINGS, migrate_password, password
from gb.environments import (
    AGENTS,
    OWN,
    ROOT,
    VARIABLE,
    ConfigError,
    Environment,
    Part,
    Secret,
    closest,
)


def path_for(env: str) -> Path:
    return ROOT / "deploy" / f".env.{env}"


def show(path: Path) -> str:
    return str(path.relative_to(ROOT))


def read(env: str, known: Mapping[str, Secret]) -> dict[str, str]:
    """Only the file counts. A key exported in your shell never slips into a deployment."""
    path = path_for(env)
    if not path.exists():
        raise ConfigError(
            f"{show(path)} doesn't exist.", hint=f"Create it with: gb setup --target {env}"
        )
    if path.stat().st_mode & 0o077:
        raise ConfigError(
            f"Other people on this machine can read {show(path)}.",
            hint=f"Fix it with: chmod 600 {show(path)}",
        )
    values: dict[str, str] = {}
    problems: list[str] = []
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if not separator or not VARIABLE.fullmatch(name):
            # Never echo the line. It may hold a secret.
            problems.append(f"line {number} should look like NAME=value")
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name in values:
            problems.append(f"line {number}: {name} appears twice")
        elif name not in known:
            problems.append(
                f"line {number}: {name} isn't a secret {env} uses, by deploy/environments.yaml."
                f"{closest(name, known) or ' Settings go in that file.'}"
            )
        values[name] = value
    if problems:
        raise ConfigError(
            f"{show(path)} has problems.", problems, hint=f"Correct them in {show(path)}"
        )
    return values


def load(
    env: Environment,
    parts: Iterable[Part],
    values: Mapping[str, str],
    databases: Iterable[str] | None = None,
    *,
    migrating: bool = True,
) -> dict[str, str]:
    """Select secrets from one read. Database reads need only the running login and owner."""
    needed: dict[str, list[str]] = {}
    for part in parts:
        for name in part.secrets:
            needed.setdefault(name, []).append(part.name)
    if databases is not None and env.database:
        # An owner-only backup needs no part passwords.
        for secret in DATABASES[env.database].needs:
            needed[secret] = [OWN]
        for db in databases:
            needed[password(db)] = [OWN]
            if migrating:
                needed[migrate_password(db)] = [OWN]
    missing = [
        f"{name} is empty (needed by {', '.join(users)})"
        for name, users in needed.items()
        if not values.get(name)
    ]
    if missing:
        file = show(path_for(env.name))
        raise ConfigError(
            f"{file} is missing secrets.",
            missing,
            hint=f"Declare each secret in deploy/environments.yaml and set it in {file}.",
        )
    return {name: values[name] for name in needed}


def agents_without_keys(env: Environment, values: Mapping[str, str]) -> dict[str, list[str]]:
    """The agents that can't start yet, and the secrets each still needs. Nothing else needs them,
    so they never hold up the rest."""
    lacking = {
        name: [secret for secret in part.secrets if not values.get(secret)]
        for name, part in env.parts.items()
        if name in AGENTS
    }
    return {name: secrets for name, secrets in lacking.items() if secrets}


def variables(env: Environment, part: Part, values: Mapping[str, str]) -> dict[str, str]:
    """Exactly what one part starts with: its settings, its own secrets and its database's address,
    nobody else's."""
    settings = {
        name: str(item.value).lower() if isinstance(item.value, bool) else str(item.value)
        for name, item in part.settings.items()
    }
    result = settings | {name: values[name] for name in part.secrets}
    if part.name in SETTINGS and env.database:
        inside = env.from_source != part.name
        secret = values[password(part.name)]
        address = DATABASES[env.database].address
        with checking_the_address(env):
            result[SETTINGS[part.name]] = address(part.name, part.name, secret, values, inside)
    return result


@contextmanager
def checking_the_address(env: Environment) -> Iterator[None]:
    try:
        yield
    except ValueError:  # its message could hold part of the address, so leave it out
        raise ConfigError(
            f"GB_DB_OWNER_URL in {show(path_for(env.name))} isn't a Postgres address.",
            hint="It should look like postgresql://name:password@host/database.",
        ) from None


def create(env: str, known: Mapping[str, Secret]) -> tuple[list[str], list[str]]:
    """Add whatever the file lacks and leave existing lines alone. Returns the names it generated
    and the names you still have to fill in."""
    path = path_for(env)
    current = read(env, known) if path.exists() else {}
    generated: list[str] = []
    lines: list[str] = []
    for secret in known.values():
        if secret.name in current:
            continue
        lines.append(f"{secret.name}={_token() if secret.generated else ''}")
        if secret.generated:
            generated.append(secret.name)
    if lines:
        # Append only. An interrupted write must never cost you the secrets already there.
        new = not path.exists()
        gap = "" if new or path.read_text().endswith("\n") else "\n"
        header = f"# Secrets for {env}. Never commit this file.\n" if new else gap
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "w") as file:
            file.write(header + "\n".join(lines) + "\n")
    final = read(env, known)
    return generated, [name for name in known if not final.get(name)]


def _token() -> str:
    return secrets.token_hex(32)
