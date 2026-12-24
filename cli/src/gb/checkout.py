"""Makes an installed `gb` act on the checkout you are standing in, with that checkout's own code.

`uv tool install` ties `gb` to the folder it was installed from. Without this, running it in a
second clone would read the first one's environments and secrets.
"""

import os
import sys
from pathlib import Path

from gb.environments import FILE, ROOT, ConfigError

HANDED = "GB_CHECKOUT"  # set once we have handed over, so it can only happen once


def find(start: Path) -> Path | None:
    """The checkout that holds this folder, if there is one."""
    marks = (FILE.relative_to(ROOT), Path("cli/src/gb"))
    for folder in (start, *start.parents):
        if all((folder / mark).exists() for mark in marks):
            return folder
    return None


def hand_over() -> None:
    """Run again from the right checkout's locked environment, unless this already is it."""
    root = find(Path.cwd().resolve()) or ROOT
    if Path(sys.prefix) == root / ".venv" or os.environ.get(HANDED) == str(root):
        return
    os.environ[HANDED] = str(root)
    command = ["uv", "run", "--quiet", "--locked", "--project", str(root), "gb", *sys.argv[1:]]
    try:
        os.execvp("uv", command)
    except FileNotFoundError:
        raise ConfigError(
            "gb needs uv, which isn't installed.", hint="See https://docs.astral.sh/uv/"
        ) from None
