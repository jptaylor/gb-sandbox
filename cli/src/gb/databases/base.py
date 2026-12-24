"""What every database spec can do. The lists only describe steps, for commands that
aren't built."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

type Address = Callable[[str, str, str, Mapping[str, str], bool], str]


@dataclass(frozen=True)
class Database:
    name: str
    address: Address  # from a database, login, password, gb's own secrets, and whether in Docker
    check: list[str]
    create: list[str]  # safe to run again
    backup: list[str]
    restore: list[str]  # the name of the backup goes on the end
    # How psql signs in as the owner, from gb's own secrets. None is from inside its container.
    owner: Callable[[Mapping[str, str]], dict[str, str]] | None = None
    needs: tuple[str, ...] = ()  # secrets that `address` reads
    only_here: bool = False  # runs on this machine, so parts elsewhere can't reach it
