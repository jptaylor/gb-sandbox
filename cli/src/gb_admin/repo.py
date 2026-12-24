"""The folders of this repository, what each one uses, and what a change affects."""

import os
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from gb_admin.environments import ConfigError

ROOT = Path(__file__).resolve().parents[3]
MAIN = "origin/main"


@dataclass(frozen=True)
class Folder:
    path: str
    uses: tuple[str, ...] = ()


# AGENTS.md shows this same table, and `check` fails if the two differ.
FOLDERS = {
    "world": Folder("server/world", ("protocol",)),
    "api": Folder("server/api"),
    "voice": Folder("agents/voice", ("shared", "sdk")),
    "text": Folder("agents/text", ("shared", "sdk")),
    "task": Folder("agents/task", ("shared", "sdk")),
    "shared": Folder("agents/shared", ("sdk",)),
    "web": Folder("clients/web", ("protocol",)),
    "tui": Folder("clients/tui", ("sdk",)),
    "protocol": Folder("packages/protocol"),
    "sdk": Folder("packages/sdk", ("protocol",)),
    "cli": Folder("cli", ("sdk",)),
    "system": Folder("tests", ("sdk",)),
    "docs": Folder("docs", ("protocol",)),
}

# The checks themselves. Changing them could hide a failure anywhere, so everything runs.
CHECKS = (".github/", "cli/src/gb_admin/checks.py", "cli/src/gb_admin/repo.py")
GUIDES = ("AGENTS.md", "README.md")


def run(*command: str, cwd: Path = ROOT) -> str:
    """Run a command and return what it printed, or stop with what went wrong."""
    try:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError:
        raise ConfigError(f"This needs {command[0]}, which isn't installed.") from None
    if done.returncode:
        said = (done.stderr or done.stdout).strip().splitlines()
        raise ConfigError(f"{' '.join(command[:3])} failed.", said[-12:])
    return done.stdout.strip()


def comparable(ref: str) -> bool:
    """Whether `ref` is here and shares history with this branch."""
    command = ["git", "merge-base", ref, "HEAD"]
    return subprocess.run(command, cwd=ROOT, capture_output=True).returncode == 0


def use_hooks() -> None:
    """Git ignores a repository's own hooks until it is told where they are."""
    if (ROOT / ".git").exists():  # a downloaded copy has none
        run("git", "config", "core.hooksPath", ".githooks")


def changed(base: str) -> list[str]:
    """Every file that differs from where this branch left `base`, committed or not."""
    start = run("git", "merge-base", base, "HEAD")
    tracked = run("git", "diff", "--name-only", "--no-renames", "-z", start)
    new = run("git", "ls-files", "--others", "--exclude-standard", "-z")
    return sorted({name for name in (tracked + "\0" + new).split("\0") if name})


def affected(files: Iterable[str]) -> list[str]:
    """The folders these files belong to, plus every folder that uses one of them."""
    found: set[str] = set()
    for file in files:
        if file.startswith(CHECKS):
            return list(FOLDERS)
        if os.path.basename(file) in GUIDES:
            continue
        owner = next((n for n, f in FOLDERS.items() if file.startswith(f.path + "/")), None)
        if owner:
            found.add(owner)
        elif not file.endswith(".md"):
            found.add("cli")  # deploy/, gb-admin and the hooks are what the CLI runs on
    while more := {n for n, f in FOLDERS.items() if found & set(f.uses)} - found:
        found |= more
    return [name for name in FOLDERS if name in found]
