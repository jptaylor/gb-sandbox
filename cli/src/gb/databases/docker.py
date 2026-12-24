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
    only_here=True,
)
