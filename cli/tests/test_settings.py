"""Shared settings, and how settings are named."""

from pathlib import Path

import pytest

from gb_admin.checks import setting_names
from gb_admin.environments import Config, ConfigError


def config(tmp_path: Path, text: str) -> Config:
    file = tmp_path / "environments.yaml"
    file.write_text(text)
    return Config(file)


SHARED = """
defaults:
  world, api:
    GB_TOLL: 1
  voice:
    VOICE_SPEED: 1
local:
  host: docker
  settings:
    GB_TOLL: 2
  api:
    settings:
      GB_TOLL: 3
"""


def test_a_shared_setting_is_written_once(tmp_path: Path) -> None:
    parts = config(tmp_path, SHARED).environment("local").parts
    assert parts["world"].settings["GB_TOLL"].value == 2
    assert parts["api"].settings["GB_TOLL"].value == 3  # a part's own value wins
    assert "GB_TOLL" not in parts["voice"].settings


def test_a_shared_setting_nobody_has_is_a_typo(tmp_path: Path) -> None:
    broken = SHARED.replace("  settings:\n    GB_TOLL: 2", "  settings:\n    GB_TOL: 2")
    with pytest.raises(ConfigError) as error:
        config(tmp_path, broken).environment("local")
    assert error.value.problems == ('settings: no part has GB_TOL. Did you mean "GB_TOLL"?',)


def test_our_settings_follow_the_naming_rule() -> None:
    assert setting_names(Config()) == []


@pytest.mark.parametrize(
    ("group", "name", "start"),
    [
        ("world", "TOLL", "GB_"),
        ("agents", "AGENT_SPEED", "GB_"),
        ("voice, text", "VOICE_SPEED", "GB_"),
        ("voice", "GB_SPEED", "VOICE_"),
        ("api", "REQUIRE_TLS", "API_"),
    ],
)
def test_a_name_must_say_who_reads_it(tmp_path: Path, group: str, name: str, start: str) -> None:
    text = f"defaults:\n  {group}:\n    {name}: 1\nlocal:\n  host: docker\n"
    [problem] = setting_names(config(tmp_path, text))
    assert problem.endswith(f"so start it with {start}")
