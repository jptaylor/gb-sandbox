"""What every host can do. For now each action only describes its steps."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gb_admin.environments import Part

type Steps = Callable[["Part"], list[str]]


@dataclass(frozen=True)
class Host:
    name: str
    parts: frozenset[str]  # the parts it can run
    needs: tuple[str, ...]  # keys a part must set in environments.yaml
    hosted: bool  # someone else's machines, so the world needs a public address
    check: Steps  # can we reach it, and are we signed in?
    deploy: Steps
    status: Steps
    logs: Steps
    rollback: Steps
