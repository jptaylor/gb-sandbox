"""What each part gets from environments.yaml."""

from pathlib import Path

import pytest

from gb import env_files, main
from gb.environments import Config, ConfigError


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
  database: docker
  settings:
    GB_TOLL: 2
  world:
    url: ws://localhost:7400
  api:
    url: http://localhost:3000
    settings:
      GB_TOLL: 3
  voice:
    url: http://localhost:7860
  text:
    url: http://localhost:7861
"""


@pytest.mark.parametrize("key", ["on", "123", '""', '"  "', "some/path"])
def test_an_environment_needs_a_text_filename_suffix(tmp_path: Path, key: str) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("local:", f"{key}:"))
    assert "environment" in error.value.problems[0]
    if key == "on":
        assert "quote" in error.value.problems[0]


@pytest.mark.parametrize("name", ["on", "TeamA", "example"])
def test_quoted_target_names_are_preserved(tmp_path: Path, name: str) -> None:
    found = config(tmp_path, SHARED.replace("local:", f'"{name}":'))
    assert found.environment(name).name == name


def test_disjoint_groups_cannot_give_one_setting_different_types(tmp_path: Path) -> None:
    broken = SHARED.replace("VOICE_SPEED: 1", "GB_TOLL: true")
    with pytest.raises(ConfigError) as error:
        config(tmp_path, broken)
    assert "GB_TOLL" in error.value.problems[0]


@pytest.mark.parametrize(
    ("reader", "name"),
    [("voice", "GB_WORLD_URL"), ("world", "GB_API_ORIGIN"), ("api", "API_DATABASE_URL")],
)
@pytest.mark.parametrize("secret", [True, False])
def test_derived_settings_cannot_be_replaced(
    tmp_path: Path, reader: str, name: str, secret: bool
) -> None:
    if secret:
        broken = f"secrets:\n  provided:\n    {name}: [{reader}]\n" + SHARED
    else:
        broken = SHARED.replace("voice:\n    VOICE_SPEED: 1", f"{reader}:\n    {name}: override")
    with pytest.raises(ConfigError) as error:
        config(tmp_path, broken)
    assert name in error.value.problems[0]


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


@pytest.mark.parametrize("name", Config().names)
def test_our_environments_resolve(name: str) -> None:
    assert Config().environment(name).parts


def addresses(tmp_path: Path, part: str, from_source: str = "") -> dict[str, object]:
    found = config(tmp_path, SHARED).environment("local", from_source).parts[part]
    return {
        name: item.value for name, item in found.settings.items() if item.source.endswith(".url")
    }


def test_containers_find_each_other_by_name(tmp_path: Path) -> None:
    assert addresses(tmp_path, "voice") == {"GB_WORLD_URL": "ws://world:7400"}
    assert addresses(tmp_path, "world") == {
        "GB_API_URL": "http://api:3000",
        "GB_API_ORIGIN": "http://localhost:3000",  # what a player's browser sees
    }


def test_a_part_run_from_source_is_outside_docker(tmp_path: Path) -> None:
    assert addresses(tmp_path, "voice", "voice") == {"GB_WORLD_URL": "ws://localhost:7400"}
    outside = {"GB_WORLD_URL": "ws://host.docker.internal:7400"}
    assert addresses(tmp_path, "voice", "world") == outside


def test_other_environments_use_public_addresses() -> None:
    dev = Config().environment("dev").parts
    for reader, setting, target in (
        ("api", "GB_WORLD_URL", "world"),
        ("voice", "GB_WORLD_URL", "world"),
        ("world", "GB_API_URL", "api"),
        ("api", "API_VOICE_URL", "voice"),
    ):
        assert dev[reader].settings[setting].value == dev[target].url


def test_every_part_needs_a_url(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("    url: ws://localhost:7400", "")).environment("local")
    assert error.value.problems == ("world: needs a url, because other parts connect to it",)


def test_text_runs_only_on_this_machine(tmp_path: Path) -> None:
    moved = "  text:\n    host: ssh\n    address: ops@example.com\n    version: 1.0.0"
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("  text:", moved)).environment("local")
    assert error.value.problems == ("text: can't run on ssh",)


SECRETS = """
secrets:
  provided:
    CLOUD_KEY: { readers: [api], only: [dev] }
    OWNER_KEY: [gb]
"""


def test_setup_rejects_an_unreadable_secret_name_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = "secrets:\n  generated:\n    BAD-NAME: [api]\n" + SHARED
    monkeypatch.setattr(main, "Config", lambda: config(tmp_path, broken))
    monkeypatch.setattr(env_files, "ROOT", tmp_path)
    (tmp_path / "deploy").mkdir()
    with pytest.raises(ConfigError) as error:
        main.setup("local")
    assert "BAD-NAME" in error.value.problems[0]
    assert not env_files.path_for("local").exists()


@pytest.mark.parametrize(
    "key", ["GB_DB_API_PASSWORD", "GB_DB_API_MIGRATE_PASSWORD", "GB_DB_OWNER_URL"]
)
def test_only_gb_can_read_database_credentials(tmp_path: Path, key: str) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, f"secrets:\n  provided:\n    {key}: [voice]\n" + SHARED)
    assert key in error.value.problems[0]
    assert "gb" in error.value.problems[0]


def test_a_secret_reaches_only_who_needs_it(tmp_path: Path) -> None:
    both = SECRETS + SHARED + SHARED[SHARED.index("local:") :].replace("local:", "dev:")
    found = config(tmp_path, both)
    assert set(found.secrets_for("local")) == {"OWNER_KEY"}
    assert set(found.secrets_for("dev")) == {"OWNER_KEY", "CLOUD_KEY"}
    assert found.environment("dev").parts["api"].secrets == ("CLOUD_KEY",)
    assert not any(part.secrets for part in found.environment("local").parts.values())


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("[]", "needs a list of the parts that use it"),
        ("[bank]", 'lists "bank", which isn\'t a part'),
        ("[gb, api]", "is read by gb, so no part can have it"),
        ("{ readers: [api] }", "should have readers and only, both lists"),
        ("{ readers: [api], only: [moon] }", 'lists "moon", which isn\'t an environment'),
    ],
)
def test_a_secret_must_say_who_reads_it(tmp_path: Path, value: str, problem: str) -> None:
    text = SECRETS.replace("{ readers: [api], only: [dev] }", value) + SHARED
    with pytest.raises(ConfigError) as error:
        config(tmp_path, text)
    assert error.value.problems == (f"secrets: CLOUD_KEY {problem}",)


def started_with(name: str, from_source: str = "", **changed: str) -> dict[str, dict[str, str]]:
    """What every part in a real environment starts with, when each secret's value is its name."""
    config = Config()
    env = config.environment(name, from_source)
    values = {secret: secret for secret in config.secrets_for(name)}
    values |= {"GB_DB_OWNER_URL": "postgresql://owner:hush@db.example.com/main?sslmode=require"}
    return {p.name: env_files.variables(env, p, values | changed) for p in env.parts.values()}


@pytest.mark.parametrize("name", Config().names)
def test_a_running_part_never_gets_another_login(name: str) -> None:
    parts = started_with(name)
    for part, setting in (("world", "GB_DATABASE_URL"), ("api", "API_DATABASE_URL")):
        assert f"{part}:GB_DB_{part.upper()}_PASSWORD@" in parts[part][setting]
    for given in parts.values():
        assert "MIGRATE" not in str(given)
        assert "hush" not in str(given)
        assert not any(key.startswith("GB_DB_") for key in given)


def test_each_database_builds_its_address() -> None:
    login = "world:GB_DB_WORLD_PASSWORD"
    for found, place in (
        (started_with("local"), "postgres:5432/world"),
        (started_with("local", "world"), "localhost:5432/world"),
        (started_with("dev"), "db.example.com:5432/world?sslmode=verify-full"),
    ):
        assert found["world"]["GB_DATABASE_URL"] == f"postgresql://{login}@{place}"


@pytest.mark.parametrize("wrong", ["db.example.com", "postgresql://o:hush@db:hush/main"])
def test_a_wrong_owner_address_is_never_shown(wrong: str) -> None:
    with pytest.raises(ConfigError) as error:
        started_with("dev", GB_DB_OWNER_URL=wrong)
    assert "hush" not in f"{error.value.title}{error.value.hint}"


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("", "say which database world and api use, such as docker"),
        (
            "  database: [docker]\n",
            'there is no database called "[\'docker\']". Did you mean "docker"?',
        ),
        ("  database: dokcer\n", 'there is no database called "dokcer". Did you mean "docker"?'),
    ],
)
def test_an_environment_picks_a_real_database(tmp_path: Path, line: str, problem: str) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("  database: docker\n", line)).environment("local")
    assert error.value.problems == (problem,)


@pytest.mark.parametrize("wrong", ["localhost:7400", "ws://localhost:74OO", "ws://"])
def test_a_mistyped_url_is_a_problem(tmp_path: Path, wrong: str) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("ws://localhost:7400", wrong)).environment("local")
    assert error.value.problems == ("world: url needs a valid address and port",)


def test_env_show_never_prints_credentials_in_public_urls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = SHARED.replace("http://localhost:3000", "http://name:marker@localhost:3000")
    monkeypatch.setattr(main, "Config", lambda: config(tmp_path, broken))
    monkeypatch.setattr(env_files, "read", lambda *_: {})
    with pytest.raises(ConfigError) as error:
        main.env_show(["world"])
    main.problem(error.value)
    out, err = capsys.readouterr()
    assert "api" in err and "url" in err
    assert "marker" not in out + err


@pytest.mark.parametrize(
    ("part", "url"),
    [
        ("world", "https://localhost"),
        ("api", "ws://localhost"),
        ("api", "http://localhost/path"),
        ("api", "https://localhost?query"),
        ("voice", "http://example.com/start"),
    ],
)
def test_public_urls_match_their_use(part: str, url: str) -> None:
    found = Config()
    target = "dev" if part == "voice" else "local"
    found.data[target][part]["url"] = url
    with pytest.raises(ConfigError) as error:
        found.environment(target)
    assert error.value.problems[0].startswith(f"{part}: url")


@pytest.mark.parametrize("key", ["address", "version"])
def test_ssh_needs_nonblank_text(key: str) -> None:
    found = Config()
    found.data["dev"]["world"][key] = "  "
    with pytest.raises(ConfigError) as error:
        found.environment("dev")
    assert error.value.problems == (f"world: ssh needs {key}",)


def test_a_database_needs_its_secrets(tmp_path: Path) -> None:
    text = SHARED.replace("database: docker", "database: external")
    with pytest.raises(ConfigError) as error:
        config(tmp_path, text).environment("local")
    problem = "the external database needs GB_DB_OWNER_URL, so list local for it"
    assert error.value.problems == (problem,)


def test_a_server_cannot_use_the_database_on_this_machine(tmp_path: Path) -> None:
    moved = "  world:\n    host: ssh\n    address: ops@example.com\n    version: 1.0.0"
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("  world:", moved)).environment("local")
    assert error.value.problems == ("world can't reach the docker database from there",)


def test_the_api_finds_the_mail_catcher() -> None:
    assert started_with("local")["api"]["API_SMTP_HOST"] == "mailpit"
    assert started_with("local", "api")["api"]["API_SMTP_HOST"] == "localhost"


def test_a_mistyped_host_is_one_problem_per_part(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as error:
        config(tmp_path, SHARED.replace("host: docker", "host: dokcer")).environment("local")
    assert all('no host called "dokcer"' in problem for problem in error.value.problems)
