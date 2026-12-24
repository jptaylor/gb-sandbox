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


def ends(code: int) -> None:
    STATE.write_text(json.dumps({"State": "exited", "ExitCode": code}))


with (HOME / "calls").open("a") as calls:
    calls.write(" ".join([command, *args]) + "\n")

if (HOME / f"{command}.fails").exists():
    print((HOME / f"{command}.fails").read_text(), file=sys.stderr)
    sys.exit(1)
if command == "up":
    STATE.write_text(json.dumps({"State": "running", "ExitCode": 0}))
elif command == "ps" and STATE.exists():
    row = {"ID": "1", "Health": "healthy", "Publishers": [{"PublishedPort": 5180}]}
    print(json.dumps(row | json.loads(STATE.read_text())))
elif command == "logs":
    prefix = "" if "--no-log-prefix" in args else "docs-1  | "
    print(f"{prefix}hello from the docs", flush=True)
    while "--follow" in args and STATE.exists() and "running" in STATE.read_text():
        time.sleep(0.02)
elif command == "stop":
    if (HOME / "stop.is-slow").exists():
        time.sleep(60)
    ends(143)
elif command == "kill":
    ends(137)
elif command == "down":
    STATE.unlink(missing_ok=True)
