"""Vercel Sandbox. Deploying publishes a snapshot. Each task then starts its own sandbox."""

from typing import TYPE_CHECKING

from gb_admin.hosts.base import Host

if TYPE_CHECKING:
    from gb_admin.environments import Part


def check(part: "Part") -> list[str]:
    return ["check you are signed in to Vercel"]


def deploy(part: "Part") -> list[str]:
    return [
        f"build a sandbox snapshot of {part.name} ({part.version})",
        "update the launcher's settings and secrets",
        "point the launcher at the new snapshot",
    ]


def status(part: "Part") -> list[str]:
    return ["ask Vercel for the launcher and the sandboxes that are running"]


def logs(part: "Part") -> list[str]:
    return ["follow the launcher and sandbox logs on Vercel"]


def rollback(part: "Part") -> list[str]:
    return ["point the launcher at the previous snapshot"]


HOST = Host(
    name="vercel",
    parts=frozenset({"task"}),
    needs=("version",),
    hosted=True,
    check=check,
    deploy=deploy,
    status=status,
    logs=logs,
    rollback=rollback,
)
