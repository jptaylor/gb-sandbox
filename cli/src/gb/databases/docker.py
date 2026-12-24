"""Postgres in Docker, on this machine."""

from collections.abc import Mapping
from urllib.parse import quote

from gb.databases.base import Database


def address(database: str, login: str, password: str, own: Mapping[str, str], inside: bool) -> str:
    host = "postgres" if inside else "localhost"
    return f"postgresql://{login}:{quote(password, safe='')}@{host}:5432/{database}"


SPEC = Database(
    name="docker",
    address=address,
    check=["check the Postgres container is healthy"],
    create=[
        "start Postgres in Docker",
        "create any missing databases and logins",
        "let each login connect only to its own database",
    ],
    backup=["save both databases to a file with pg_dump"],
    restore=["load both databases with pg_restore from"],
    only_here=True,
)
