"""Docker, on this machine or on a server over SSH. The only host that can run every part."""

from typing import TYPE_CHECKING

from gb_admin.hosts.base import Host

if TYPE_CHECKING:
    from gb_admin.environments import Part

ALL = frozenset({"world", "api", "voice", "text", "task"})
DATABASES = {"world", "api"}


def _where(part: "Part") -> str:
    return part.address or "this machine"


def check(part: "Part") -> list[str]:
    return [f"check Docker is running on {_where(part)}"]


def deploy(part: "Part") -> list[str]:
    steps = [f"fetch the {part.name} image ({part.version}) on {_where(part)}"]
    if part.name in DATABASES:
        steps.append(f"migrate the {part.name} database")
    return [*steps, f"replace the {part.name} container", "wait until it reports healthy"]


def status(part: "Part") -> list[str]:
    return [f"ask Docker on {_where(part)} for the {part.name} container"]


def logs(part: "Part") -> list[str]:
    return [f"follow the {part.name} container on {_where(part)}"]


def rollback(part: "Part") -> list[str]:
    return [f"start the previous {part.name} image on {_where(part)}", "wait until it is healthy"]


def _host(name: str, needs: tuple[str, ...]) -> Host:
    return Host(name, ALL, needs, False, check, deploy, status, logs, rollback)


LOCAL = _host("docker", ())
SSH = _host("ssh", ("address", "version"))
