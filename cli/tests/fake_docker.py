#!/usr/bin/env python3
"""Stands in for `docker compose` with one container, so tests need no Docker. It keeps the
container's state in a file, and writes down every command it was given."""

import json
import os
import sys
import time
from pathlib import Path

HOME = Path(os.environ["FAKE_DOCKER"])
STATE = HOME / "state.json"
command, *args = sys.argv[4:]  # after: docker compose --file FILE


def becomes(state: str, code: int) -> None:
    whole = STATE.with_suffix(".new")
    whole.write_text(json.dumps({"State": state, "ExitCode": code}))
    whole.replace(STATE)  # in one go, since tests read it at any moment


with (HOME / "calls").open("a") as calls:
    calls.write(" ".join([command, *args]) + "\n")

(HOME / f"{command}.pid").write_text(str(os.getpid()))
if (HOME / f"{command}.fails").exists():
    print((HOME / f"{command}.fails").read_text(), file=sys.stderr)
    sys.exit(1)
if command == "up":
    becomes("running", 0)
elif command == "ps" and STATE.exists():
    row = {"ID": "1", "Health": "healthy", "Publishers": [{"PublishedPort": 5180}]}
    print(json.dumps(row | json.loads(STATE.read_text())))
elif command == "logs":
    prefix = "" if "--no-log-prefix" in args else "docs-1  | "
    print(f"{prefix}hello from the docs", flush=True)
    while "--follow" in args and STATE.exists() and "running" in STATE.read_text():
        time.sleep(0.02)
elif command == "stop" and not (HOME / "stop.is-slow").exists():
    becomes("exited", 143)
elif command == "kill":
    becomes("exited", 137)
elif command == "down":
    STATE.unlink(missing_ok=True)
if (HOME / f"{command}.is-slow").exists():
    time.sleep(60)
