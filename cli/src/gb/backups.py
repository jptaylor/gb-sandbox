"""Copies of the databases, in `backups/` on this machine. They hold email addresses and password
hashes, so Git ignores them and only you can read them."""

import shutil
from collections.abc import Iterable
from datetime import datetime
from itertools import count
from pathlib import Path

from gb import compose
from gb.databases import SETTINGS
from gb.environments import ROOT, ConfigError

FOLDER = ROOT / "backups"


def save(target: str, parts: Iterable[str], owner: compose.Owner) -> Path:
    """Save each part's database to a new folder, which only gets its name once it's complete."""
    named = folder = FOLDER / f"{target}-{datetime.now():%Y-%m-%d-%H%M%S}"
    more = count(2)
    while folder.exists():  # another in the same second
        folder = named.with_name(f"{named.name}-{next(more)}")
    unfinished = folder.with_name(f".{folder.name}")
    FOLDER.mkdir(mode=0o700, exist_ok=True)
    unfinished.mkdir(mode=0o700)
    try:
        for part in parts:
            compose.dump(part, unfinished / f"{part}.dump", owner)
        unfinished.rename(folder)
    except BaseException:
        shutil.rmtree(unfinished, ignore_errors=True)
        raise
    return folder


def find(name: str) -> dict[str, Path]:
    """The file for each part in a backup, given its name or its folder."""
    folder = next((path for path in (FOLDER / name, Path(name)) if path.is_dir()), None)
    if folder is None:
        kept = sorted(
            (p for p in FOLDER.glob("[!.]*") if p.is_dir()), key=lambda p: p.stat().st_mtime
        )
        latest = "\n".join(path.name for path in kept[-5:])
        raise ConfigError(
            f"There's no backup called {name}.",
            hint=f"The latest are:\n{latest}" if kept else "Save one with: gb db backup",
        )
    files = {part: folder / f"{part}.dump" for part in SETTINGS}
    if not (found := {part: file for part, file in files.items() if file.is_file()}):
        raise ConfigError(f"{show(folder)} has no backup in it.", hint="Choose another folder.")
    return found


def show(folder: Path) -> str:
    return str(folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder)
