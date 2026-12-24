"""What every database spec has to say."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

type Address = Callable[[str, str, str, Mapping[str, str], bool], str]


@dataclass(frozen=True)
class Database:
    name: str
    address: Address  # from a database, login, password, gb's own secrets, and whether in Docker
    # How psql signs in as the owner, from gb's own secrets. None is from inside its container.
    owner: Callable[[Mapping[str, str]], dict[str, str]] | None = None
    needs: tuple[str, ...] = ()  # secrets that `address` reads
    only_here: bool = False  # runs on this machine, so parts elsewhere can't reach it
