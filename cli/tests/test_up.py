"""Starting and stopping what runs on this machine, without Docker."""

import subprocess

import pytest
from typer.testing import CliRunner

from gb import compose, env_files
from gb.environments import ConfigError
from gb.main import app


@pytest.fixture
def docker(monkeypatch: pytest.MonkeyPatch, tmp_path) -> list[tuple[str, ...]]:
    """Every Compose command, in order, on a machine with no secrets files."""
    calls: list[tuple[str, ...]] = []

    def record(*args: str, quiet: bool = False) -> str:
        calls.append(args)
        return '{"Publishers": [{"PublishedPort": 5180}]}'

    monkeypatch.setattr(compose, "_compose", record)
    monkeypatch.setattr(env_files, "path_for", lambda name: tmp_path / f".env.{name}")
    return calls


def test_the_docs_start_without_secrets(docker: list[tuple[str, ...]]) -> None:
    result = CliRunner().invoke(app, ["up", "docs"])
    assert result.exit_code == 0
    assert "http://localhost:5180" in result.output
    assert docker[0][0] == "up"


def test_naming_a_part_leaves_the_docs_alone(
    docker: list[tuple[str, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(env_files, "load", lambda *args, **kwargs: {})
    assert CliRunner().invoke(app, ["up", "world"]).exit_code == 0
    assert docker == []
    assert CliRunner().invoke(app, ["up"]).exit_code == 0
    assert docker != []


def test_down_keeps_data(docker: list[tuple[str, ...]]) -> None:
    assert CliRunner().invoke(app, ["down"]).exit_code == 0
    assert not any("volume" in word or word == "-v" for call in docker for word in call)


@pytest.mark.parametrize("command", [["up", "docs"], ["down"]])
def test_a_docker_failure_is_reported(command: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    failed = subprocess.CompletedProcess([], returncode=1)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: failed)
    with pytest.raises(ConfigError, match="Docker couldn't do that"):
        CliRunner().invoke(app, command, catch_exceptions=False)
