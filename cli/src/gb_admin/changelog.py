"""Changelog notes, and turning them into a version.

Every branch adds small files to changelog/. A release gathers them into CHANGELOG.md, so branches
never edit the same lines.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from gb_admin.environments import ConfigError
from gb_admin.repo import ROOT

# The headings of keepachangelog.com, in its order.
HEADINGS = ("added", "changed", "deprecated", "removed", "fixed", "security")
INTERNAL = "internal"  # nothing a player or operator would notice, so it isn't published
SMALL = {"fixed", "security"}  # a release with only these raises the last number
LONGEST = 140

NAME = re.compile(rf"[a-z0-9][a-z0-9-]*\.({'|'.join((*HEADINGS, INTERNAL))})\.md")
VERSION = re.compile(r"^## \[(\d+)\.(\d+)\.(\d+)\]", re.M)


@dataclass(frozen=True)
class Note:
    file: str
    kind: str
    lines: tuple[str, ...]


def notes(root: Path = ROOT) -> tuple[list[Note], list[str]]:
    """The notes waiting for a release, and anything wrong with them."""
    found: list[Note] = []
    problems: list[str] = []
    for path in sorted((root / "changelog").glob("*")):
        if path.name.startswith("."):
            continue
        where = f"changelog/{path.name}"
        match = NAME.fullmatch(path.name)
        if not match:
            kinds = ", ".join((*HEADINGS, INTERNAL))
            problems.append(f"{where} should be named <branch>.<type>.md. Types: {kinds}")
            continue
        lines = tuple(line.rstrip() for line in path.read_text().splitlines() if line.strip())
        if not lines or any(not re.match(r"- \S", line) for line in lines):
            problems.append(f'{where} needs one or more lines that start with "- "')
        elif any(len(line) > LONGEST for line in lines):
            problems.append(f"{where} has a line over {LONGEST} characters. Keep it short")
        else:
            found.append(Note(where, match[1], lines))
    return found, problems


def current(text: str) -> str:
    match = VERSION.search(text)
    return ".".join(match.groups()) if match else "0.0.0"


def following(version: str, kinds: set[str]) -> str:
    """Fixes raise the last number. Anything else raises the middle one."""
    major, minor, patch = map(int, version.split("."))
    return f"{major}.{minor}.{patch + 1}" if kinds <= SMALL else f"{major}.{minor + 1}.0"


def entry(version: str, day: date, waiting: list[Note], parts: list[str]) -> str:
    blocks = [f"## [{version}] - {day.isoformat()}"]
    if parts:
        blocks.append(f"Parts: {', '.join(parts)}")
    for kind in HEADINGS:
        if lines := [line for note in waiting if note.kind == kind for line in note.lines]:
            blocks.append(f"### {kind.capitalize()}\n\n" + "\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def insert(text: str, new: str) -> str:
    """Put a version above the newest one."""
    match = VERSION.search(text)
    at = match.start() if match else len(text)
    return f"{text[:at].rstrip()}\n\n{new}\n{text[at:]}".rstrip() + "\n"


def newest(text: str) -> tuple[str, str]:
    """The newest version and what its entry says, for the GitHub release."""
    found = list(VERSION.finditer(text))
    if not found:
        raise ConfigError("CHANGELOG.md has no version yet.")
    end = found[1].start() if len(found) > 1 else len(text)
    body = text[found[0].start() : end].split("\n", 1)
    return current(text), body[1].strip() if len(body) > 1 else ""
