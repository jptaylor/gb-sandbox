"""Pipecat Cloud. Starts one agent per session, so it only suits agents people talk to."""

from typing import TYPE_CHECKING

from gb_admin.hosts.base import Host

if TYPE_CHECKING:
    from gb_admin.environments import Part


def check(part: "Part") -> list[str]:
    return ["check you are signed in to Pipecat Cloud"]


def deploy(part: "Part") -> list[str]:
    return [
        f"update the {part.name} secret set with its settings and secrets",
        f"run pipecat cloud deploy with the {part.name} image ({part.version})",
        "wait until the deployment is ready",
    ]


def status(part: "Part") -> list[str]:
    return [f"ask Pipecat Cloud for the {part.name} deployment"]


def logs(part: "Part") -> list[str]:
    return [f"follow the {part.name} logs on Pipecat Cloud"]


def rollback(part: "Part") -> list[str]:
    return [f"run pipecat cloud deploy with the previous {part.name} image", "wait until ready"]


HOST = Host(
    name="pipecat-cloud",
    parts=frozenset({"voice"}),
    needs=("version",),
    hosted=True,
    check=check,
    deploy=deploy,
    status=status,
    logs=logs,
    rollback=rollback,
)
