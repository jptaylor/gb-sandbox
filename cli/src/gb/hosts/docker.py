"""Docker, on this machine or on a server over SSH. Only this machine runs the text agent."""

from typing import TYPE_CHECKING

from gb.databases import SETTINGS, migrating
from gb.hosts.base import Host

if TYPE_CHECKING:
    from gb.environments import Part

ANYWHERE = frozenset({"world", "api", "voice"})


def _where(part: "Part") -> str:
    return part.address or "this machine"


def check(part: "Part") -> list[str]:
    return [f"check Docker is running on {_where(part)}"]


def deploy(part: "Part") -> list[str]:
    steps = [f"fetch the {part.name} image ({part.version}) on {_where(part)}"]
    if part.name in SETTINGS:
        steps.append(f"migrate the {part.name} database as {migrating(part.name)}")
    return [*steps, f"replace the {part.name} container", "wait until it reports healthy"]


def status(part: "Part") -> list[str]:
    return [f"ask Docker on {_where(part)} for the {part.name} container"]


def logs(part: "Part") -> list[str]:
    return [f"follow the {part.name} container on {_where(part)}"]


def rollback(part: "Part") -> list[str]:
    return [f"start the previous {part.name} image on {_where(part)}", "wait until it is healthy"]


def _host(name: str, parts: frozenset[str], needs: tuple[str, ...]) -> Host:
    return Host(name, parts, needs, False, check, deploy, status, logs, rollback)


LOCAL = _host("docker", ANYWHERE | {"text"}, ())
SSH = _host("ssh", ANYWHERE, ("address", "version"))
