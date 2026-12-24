"""What each command promises to whoever runs it, before the game exists."""

import sys
from io import StringIO
from pathlib import Path

import pytest
from rich.text import Text
from typer.testing import CliRunner

from gb import env_files, main
from gb.environments import FILE, Config, ConfigError
from gb.main import app


@pytest.fixture(autouse=True)
def every_secret(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(env_files, "path_for", lambda name: tmp_path / f".env.{name}")
    monkeypatch.setattr(env_files, "read", lambda env, known: dict.fromkeys(known, "x"))


@pytest.mark.parametrize(
    "command",
    [
        "watch world",
        "play",
        "play web --target dev",
        "status",
        "logs world",
        "logs --target dev",
        "tui",
        "tui --target dev",
        "deploy --dry-run --target dev",
        "deploy --all --target dev",
        "deploy world --target prod --confirm prod",
        "rollback world --target dev",
        "call admin.server.stats",
        "up voice",
    ],
)
def test_a_stub_never_looks_like_a_success(command: str) -> None:
    result = CliRunner().invoke(app, command.split())
    assert result.exit_code == 1
    assert "isn't built yet" in result.output
    assert not isinstance(result.exception, ConfigError)


@pytest.mark.parametrize("command", ["deploy --all", "deploy --dry-run", "rollback world"])
def test_a_deploy_needs_a_target(command: str) -> None:
    result = CliRunner().invoke(app, command.split())
    assert result.exit_code == 2
    # GitHub gets colours, and their codes can fall in the middle of a word.
    assert "--target" in Text.from_ansi(result.output).plain


@pytest.mark.parametrize(
    "command",
    ["environment", "config", "check", "plan --target dev", "dashboard", "world list", "play tui"],
)
def test_old_names_are_gone(command: str) -> None:
    assert CliRunner().invoke(app, command.split()).exit_code == 2


def test_a_protected_environment_never_waits_for_an_answer_nobody_can_give() -> None:
    with pytest.raises(ConfigError) as error:
        CliRunner().invoke(app, ["deploy", "world", "-t", "prod"], catch_exceptions=False)
    assert "--confirm prod" in error.value.hint


@pytest.mark.parametrize("command", ["up", "logs"])
def test_a_mistyped_part_gets_the_whole_list(command: str) -> None:
    with pytest.raises(ConfigError) as error:
        CliRunner().invoke(app, [command, "dosc"], catch_exceptions=False)
    assert "docs" in error.value.hint


def test_env_lists_every_environment() -> None:
    result = CliRunner().invoke(app, ["env"])
    assert result.exit_code == 0
    assert all(name in result.output for name in ("local", "dev", "prod", "pipecat-cloud"))


@pytest.mark.parametrize("value", ["[team]", "[/]"])
def test_show_prints_setting_values_literally(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    yaml = tmp_path / "environments.yaml"
    yaml.write_text(FILE.read_text().replace("noreply@example.com", f'"{value}"'))
    monkeypatch.setattr(main, "Config", lambda: Config(yaml))
    result = CliRunner().invoke(app, ["env", "show", "api"])
    assert result.exit_code == 0
    assert value in result.output


@pytest.mark.parametrize(("stdout", "stderr"), [(False, True), (True, False), (False, False)])
def test_a_confirmation_must_be_visible(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], stdout: bool, stderr: bool
) -> None:
    answer = StringIO("local\n")
    monkeypatch.setattr(sys, "stdin", answer)
    monkeypatch.setattr(answer, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: stdout)
    monkeypatch.setattr(sys.stderr, "isatty", lambda: stderr)
    env = Config().environment("local")
    if not stdout and not stderr:
        with pytest.raises(ConfigError) as error:
            main.confirm(env, "reset", None, always=True)
        assert "--confirm local" in error.value.hint
        assert answer.tell() == 0
    else:
        main.confirm(env, "reset", None, always=True)
        out, err = capsys.readouterr()
        assert ('Type "local"' in out) is stdout
        assert ('Type "local"' in err) is stderr
