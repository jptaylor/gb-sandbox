"""Docker Compose on this machine. So far it runs only the docs."""

import json
import subprocess

from gb.environments import ROOT, ConfigError

FILE = ROOT / "deploy" / "compose" / "local.yaml"
DOCS = "docs"


def start_docs() -> str:
    """Start the docs, wait until they answer, and return their address."""
    # On Linux, Docker would create this folder as root, and `pnpm install` would then fail there.
    (ROOT / "docs" / "node_modules").mkdir(exist_ok=True)
    # A container left by a failed start can come back without its port, so always make a new one.
    _compose("up", "--build", "--force-recreate", "--detach", "--wait", DOCS)
    [service] = json.loads(f"[{_compose('ps', DOCS, '--format', 'json', quiet=True)}]")
    return f"http://localhost:{service['Publishers'][0]['PublishedPort']}"


def stop() -> None:
    """Stop everything in the file. Volumes are kept."""
    _compose("down")


def _compose(*args: str, quiet: bool = False) -> str:
    """Run a command, showing its progress unless `quiet`, and return what it printed."""
    command = ["docker", "compose", "--file", str(FILE), *args]
    try:
        done = subprocess.run(command, text=True, stdout=subprocess.PIPE if quiet else None)
    except FileNotFoundError:
        raise ConfigError(
            "gb needs Docker, which isn't installed.",
            hint="See https://docs.docker.com/get-docker/",
        ) from None
    if done.returncode:
        logs = f"docker compose --file {FILE.relative_to(ROOT)} logs"
        raise ConfigError(
            "Docker couldn't do that. Its message is above.",
            hint="Check that Docker is running and that nothing else uses the port.\n"
            f"If a container started and then stopped, see why with: {logs}",
        )
    return done.stdout or ""
