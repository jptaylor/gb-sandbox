"""Read deploy/environments.yaml and work out what each part gets in one environment."""

import difflib
import re
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from gb.databases import DATABASES, SETTINGS, migrate_password, password
from gb.databases.base import Database
from gb.hosts import HOSTS

ROOT = Path(__file__).resolve().parents[3]
FILE = ROOT / "deploy" / "environments.yaml"

AGENTS = ("voice", "text")
PARTS = ("world", "api", *AGENTS)  # also the order they deploy in
OWN = "gb"  # reads a secret itself, and never passes it to a part
RESERVED = ("defaults", "secrets")
PART_KEYS = ("host", "address", "url", "version", "settings")

VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DATABASE_SECRETS = {key for spec in DATABASES.values() for key in spec.needs} | {
    key for part in SETTINGS for key in (password(part), migrate_password(part))
}

type Scalar = str | int | float | bool


CORRECT = "Correct the file, then check it with: gb env check"
RESTORE = "Put back the last version with: git restore deploy/environments.yaml"


class ConfigError(Exception):
    """Something to fix, with every problem found rather than only the first."""

    def __init__(
        self,
        title: str,
        problems: Iterable[str] = (),
        *,
        hint: str,  # what to do about it
        log: Iterable[str] = (),  # the last lines of whatever failed
    ):
        super().__init__(title)
        self.title, self.problems, self.hint = title, tuple(problems), hint
        self.log = tuple(log)


@dataclass(frozen=True)
class Value:
    value: Scalar
    source: str


@dataclass(frozen=True)
class Part:
    name: str
    host: str
    settings: Mapping[str, Value]
    secrets: tuple[str, ...]
    address: str | None = None
    url: str | None = None
    version: str | None = None


@dataclass(frozen=True)
class Environment:
    name: str
    protected: bool
    parts: Mapping[str, Part]
    database: str | None = None  # which spec, for the parts that have one
    from_source: str = ""  # the part running outside Docker, if any

    def pick(self, names: Iterable[str]) -> list[Part]:
        """The named parts in deploy order, or all of them when none are named."""
        wanted = list(names) or list(self.parts)
        known(wanted, PARTS)
        for name in wanted:
            if name not in self.parts:
                raise ConfigError(
                    f"{self.name} doesn't run {name}.",
                    hint=f"To change that, add {name} to {self.name} in deploy/environments.yaml.",
                )
        return [self.parts[name] for name in PARTS if name in wanted]


@dataclass(frozen=True)
class Secret:
    name: str
    readers: tuple[str, ...]  # parts, or OWN
    generated: bool
    only: tuple[str, ...] = ()  # the environments that need it, or none for all of them


class _Loader(yaml.SafeLoader):
    """YAML keeps the last of two equal keys without a word. Refuse them instead."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, Hashable):
                continue  # super() reports it
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f'"{key}" appears twice', key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep)


def parts_in(group: object) -> tuple[str, ...]:
    """The parts a group of defaults is for: one, or several with commas."""
    return tuple(name.strip() for name in str(group).split(","))


def known(names: Iterable[str], choices: tuple[str, ...]) -> None:
    """Refuse a part that doesn't exist, and say what does."""
    for name in names:
        if name not in choices:
            raise ConfigError(
                f'There is no part called "{name}".{closest(name, choices)}',
                hint=f"Choose from {', '.join(choices)}.",
            )


def closest(name: object, options: Iterable[str]) -> str:
    match = difflib.get_close_matches(str(name), list(options), n=1)
    return f' Did you mean "{match[0]}"?' if match else ""


def _table(value: object, where: str, problems: list[str]) -> dict[Any, Any]:
    """A section of the file. Leaving one empty is fine, but anything else is a mistake."""
    if value is None or isinstance(value, dict):
        return value or {}
    problems.append(f"{where} should be a list of names and values, not {value!r}")
    return {}


class Config:
    """The whole file. `environment` checks and resolves one environment at a time, so a mistake
    in one never stops you from working with another."""

    def __init__(self, path: Path = FILE):
        self.data = self._read(path)
        self.names = tuple(key for key in self.data if key not in RESERVED)
        problems: list[str] = []
        for name in self.names:
            if not isinstance(name, str):
                problems.append("environment names must be text, so put them in quotes")
            elif not name.strip() or not name.isprintable() or "/" in name or "\\" in name:
                problems.append(f"environment {name!r} needs a name usable in one filename")
        self.secrets = self._secrets(problems)
        self.defaults = self._defaults(problems)
        if not self.names:
            problems.append("no environments are defined")
        if problems:
            raise ConfigError("deploy/environments.yaml has problems.", problems, hint=CORRECT)

    @staticmethod
    def _read(path: Path) -> dict[str, Any]:
        try:
            data = yaml.load(path.read_text(), Loader=_Loader)  # noqa: S506 (a SafeLoader)
        except FileNotFoundError:
            raise ConfigError("deploy/environments.yaml is missing.", hint=RESTORE) from None
        except yaml.MarkedYAMLError as error:
            mark = error.problem_mark
            where = f"line {mark.line + 1}: " if mark else ""
            raise ConfigError(
                "deploy/environments.yaml isn't valid YAML.",
                [f"{where}{error.problem}"],
                hint=CORRECT,
            ) from None
        if not isinstance(data, dict):
            raise ConfigError("deploy/environments.yaml is empty.", hint=RESTORE)
        return data

    def _secrets(self, problems: list[str]) -> dict[str, Secret]:
        result: dict[str, Secret] = {}
        for kind, group in _table(self.data.get("secrets"), "secrets", problems).items():
            if kind not in ("generated", "provided"):
                problems.append(f'secrets: "{kind}" should be "generated" or "provided"')
                continue
            for name, value in _table(group, f"secrets.{kind}", problems).items():
                if name in result:
                    problems.append(f"secrets: {name} is both generated and provided")
                limited = isinstance(value, dict)
                readers = value.get("readers") if limited else value
                only = value.get("only") if limited else []
                if not isinstance(readers, list) or not readers:
                    problems.append(f"secrets: {name} needs a list of the parts that use it")
                    continue
                if not isinstance(only, list) or (limited and (not only or len(value) != 2)):
                    problems.append(f"secrets: {name} should have readers and only, both lists")
                    continue
                for reader in readers:
                    if reader not in (*PARTS, OWN):
                        problems.append(f'secrets: {name} lists "{reader}", which isn\'t a part')
                _check_variable(name, readers, problems)
                if OWN in readers and len(readers) > 1:
                    problems.append(f"secrets: {name} is read by {OWN}, so no part can have it")
                for env in only:
                    if env not in self.names:
                        problems.append(
                            f'secrets: {name} lists "{env}", which isn\'t an environment'
                        )
                result[name] = Secret(
                    name, tuple(map(str, readers)), kind == "generated", tuple(map(str, only))
                )
        return result

    def secrets_for(self, env: str) -> dict[str, Secret]:
        """The secrets one environment needs."""
        return {s.name: s for s in self.secrets.values() if not s.only or env in s.only}

    def _defaults(self, problems: list[str]) -> dict[str, dict[str, Scalar]]:
        """Settings per part. A group can name several, such as `voice, text`."""
        result: dict[str, dict[str, Scalar]] = {part: {} for part in PARTS}
        for group, settings in _table(self.data.get("defaults"), "defaults", problems).items():
            readers = parts_in(group)
            if unknown := [part for part in readers if part not in PARTS]:
                wrong = unknown[0]
                problems.append(f'defaults: "{wrong}" isn\'t a part.{closest(wrong, PARTS)}')
                continue
            for name, value in _table(settings, f"defaults.{group}", problems).items():
                _check_variable(name, readers, problems)
                if any(name in defaults for defaults in result.values()):
                    problems.append(f"defaults: list all readers of {name} in one group")
                elif name in self.secrets:
                    problems.append(f"defaults.{group}: {name} is a secret, so it can't be here")
                elif not isinstance(value, (str, int, float, bool)):
                    problems.append(f"defaults.{group}: {name} needs a single value")
                else:
                    for part in readers:
                        if name in result[part]:
                            problems.append(f"defaults: {part} gets {name} twice")
                        result[part][name] = value
        return result

    def environment(self, name: str, from_source: str = "") -> Environment:
        """One environment. `from_source` names a part that runs outside Docker on this machine."""
        if name not in self.names:
            raise ConfigError(
                f'There is no environment called "{name}".{closest(name, self.names)}',
                hint=f"Choose from {', '.join(self.names)}.",
            )
        problems: list[str] = []
        raw = _table(self.data[name], name, problems)
        for key in raw:
            if key not in ("host", "database", "protected", "settings", *PARTS):
                problems.append(f'"{key}" isn\'t a part or an option.{closest(key, PARTS)}')
        protected = raw.get("protected", False)
        if not isinstance(protected, bool):
            problems.append("protected should be true or false")
        shared = _table(raw.get("settings"), "settings", problems)
        self._check_shared(name, shared, problems)

        parts: dict[str, Part] = {}
        for part in PARTS:
            section = _table(raw.get(part), part, problems)
            host = section.get("host", raw.get("host"))
            if host is None:
                if part in raw:
                    problems.append(f"{part}: say which host runs it")
                continue
            parts[part] = self._part(name, part, str(host), section, shared, problems)
        if not parts and not problems:
            problems.append("no part has a host, so nothing would run")
        database = raw.get("database")
        if database is not None and str(database) not in DATABASES:
            problems.append(
                f'there is no database called "{database}".{closest(database, DATABASES)}'
            )
        elif database is None and (stored := [part for part in parts if part in SETTINGS]):
            problems.append(f"say which database {' and '.join(stored)} use, such as docker")
        elif database is not None:
            self._check_database(name, DATABASES[database], parts, problems)
        self._check_reachable(parts, problems)
        if problems:
            raise ConfigError(
                f"{name} has problems in deploy/environments.yaml.",
                problems,
                hint=f"{CORRECT} --target {name}",
            )
        return Environment(
            name, protected, _with_addresses(parts, from_source), database, from_source
        )

    def _part(
        self,
        env: str,
        part: str,
        host: str,
        section: dict[Any, Any],
        shared: dict[Any, Any],
        problems: list[str],
    ) -> Part:
        for key in section:
            if key not in PART_KEYS:
                problems.append(f'{part}: "{key}" isn\'t an option.{closest(key, PART_KEYS)}')
        if host not in HOSTS:
            problems.append(f'{part}: there is no host called "{host}".{closest(host, HOSTS)}')
        else:
            if part not in HOSTS[host].parts:
                problems.append(f"{part}: can't run on {host}")
            for key in HOSTS[host].needs:
                if section.get(key) is None or not str(section[key]).strip():
                    problems.append(f"{part}: {host} needs {key}")
            url = section.get("url")
            if url is None:
                problems.append(f"{part}: needs a url, because other parts connect to it")
            elif isinstance(url, str) and (problem := _url_problem(url, part, HOSTS[host].hosted)):
                problems.append(f"{part}: url {problem}")
        for key in ("address", "url", "version"):
            if key in section and not isinstance(section[key], str):
                # YAML reads an unquoted 0.10 as the number 0.1.
                problems.append(f"{part}: {key} should be text, so put it in quotes")

        settings = {key: Value(value, "default") for key, value in self.defaults[part].items()}
        settings |= {k: Value(v, env) for k, v in shared.items() if k in settings}
        own = _table(section.get("settings"), f"{part}.settings", problems)
        for key, value in own.items():
            if problem := self._setting_problem(env, part, key, value):
                problems.append(f"{part}: {problem}")
            else:
                settings[key] = Value(value, env)
        return Part(
            name=part,
            host=host,
            settings=settings,
            secrets=tuple(s.name for s in self.secrets_for(env).values() if part in s.readers),
            address=section.get("address"),
            url=section.get("url"),
            version=section.get("version"),
        )

    def _setting_problem(self, env: str, part: str, key: str, value: object) -> str | None:
        known = self.defaults[part]
        if key in self.secrets:
            return f"{key} is a secret, so it goes in deploy/.env.{env}"
        if key not in known:
            return f"{key} isn't a setting of {part}.{closest(key, known)}"
        if not _same_kind(known[key], value):
            return f"{key} should be {_kind(known[key])}, not {value!r}"
        return None

    def _check_shared(self, env: str, shared: dict[Any, Any], problems: list[str]) -> None:
        """An environment's own settings reach every part that has them. At least one must."""
        known = {name for settings in self.defaults.values() for name in settings}
        for key, value in shared.items():
            users = [part for part in PARTS if key in self.defaults[part]]
            if not users and key not in self.secrets:
                problems.append(f"settings: no part has {key}.{closest(key, known)}")
            elif problem := self._setting_problem(env, (users or PARTS)[0], key, value):
                problems.append(f"settings: {problem}")

    def _check_database(
        self, env: str, spec: Database, parts: dict[str, Part], problems: list[str]
    ) -> None:
        for secret in spec.needs:
            if secret not in self.secrets_for(env):
                problems.append(f"the {spec.name} database needs {secret}, so list {env} for it")
        stored = [p for p in parts.values() if p.name in SETTINGS and p.host in HOSTS]
        away = [p.name for p in stored if p.host != "docker"]
        if spec.only_here and away:
            problems.append(f"{' and '.join(away)} can't reach the {spec.name} database from there")

    @staticmethod
    def _check_reachable(parts: dict[str, Part], problems: list[str]) -> None:
        world = parts.get("world")
        away = [p.name for p in parts.values() if p.host in HOSTS and HOSTS[p.host].hosted]
        if away and not (world and str(world.url).startswith("wss://")):
            problems.append(
                f"world: url must start with wss:// because {' and '.join(away)} "
                "connect to it over the internet"
            )


# Who is given each part's address, and under what name.
ADDRESSES = {
    "world": {"api": "GB_WORLD_URL", "voice": "GB_WORLD_URL", "text": "GB_WORLD_URL"},
    "api": {"world": "GB_API_URL"},
    "voice": {"api": "API_VOICE_URL"},
    "text": {"api": "API_TEXT_URL"},
}
ORIGIN = "GB_API_ORIGIN"  # the address players see, so it never becomes a container name
ORIGIN_READERS = ("world", "api")
MAIL, MAIL_CONTAINER = "API_SMTP_HOST", "mailpit"


def _check_variable(name: object, readers: Iterable[str], problems: list[str]) -> None:
    if not isinstance(name, str) or not VARIABLE.fullmatch(name):
        problems.append(f"{name!r} needs a variable name like GB_ENV")
        return
    for reader in readers:
        if reader not in PARTS:
            continue
        if name in DATABASE_SECRETS:
            problems.append(f"only {OWN} may read {name}")
            return
        if (
            any(group.get(reader) == name for group in ADDRESSES.values())
            or (reader in ORIGIN_READERS and name == ORIGIN)
            or SETTINGS.get(reader) == name
        ):
            problems.append(f"{reader}: gb sets {name} from the configured address")


def _with_addresses(parts: dict[str, Part], from_source: str) -> dict[str, Part]:
    """Give each part the addresses it needs, so nobody has to type them twice."""
    extra: dict[str, dict[str, Value]] = {name: {} for name in parts}
    for target, readers in ADDRESSES.items():
        if target not in parts:
            continue
        for reader, setting in readers.items():
            if reader in parts:
                url = _reach(parts[target], parts[reader], from_source)
                extra[reader][setting] = Value(url, f"{target}.url")
    if "api" in parts:
        for reader in ORIGIN_READERS:
            if reader in parts:
                extra[reader][ORIGIN] = Value(str(parts["api"].url), "api.url")
    result = {n: replace(p, settings={**extra[n], **p.settings}) for n, p in parts.items()}
    if from_source == "api" and "api" in result:
        api = result["api"]
        if MAIL in api.settings and api.settings[MAIL].value == MAIL_CONTAINER:
            mail = Value("localhost", api.settings[MAIL].source)
            result["api"] = replace(api, settings={**api.settings, MAIL: mail})
    return result


def _reach(target: Part, reader: Part, from_source: str) -> str:
    """Containers on this machine find each other by name. Everything else uses the url."""
    url = str(target.url)
    if not target.host == reader.host == "docker" or from_source == reader.name:
        return url
    # A container reaches a part that runs outside Docker through the machine itself.
    name = "host.docker.internal" if from_source == target.name else target.name
    parsed = urlsplit(url)
    return parsed._replace(netloc=f"{name}:{parsed.port}" if parsed.port else name).geturl()


def _url_problem(text: str, part: str, hosted: bool) -> str | None:
    try:
        url = urlsplit(text)
        _ = url.port  # refuses a port that isn't a number
    except ValueError:
        return "needs a valid address and port"
    if not url.hostname or any(c.isspace() for c in text):
        return "needs a valid address and port"
    if url.username is not None:
        return "is public, so leave out the login and password"
    if part == "world" and url.scheme not in ("ws", "wss"):
        return "must start with ws:// or wss://"
    if part == "api" and (
        url.scheme not in ("http", "https") or url.path or "?" in text or "#" in text
    ):
        return "must be an HTTP or HTTPS origin without a path, query or fragment"
    if hosted and url.scheme != "https":
        return "must start with https://"
    if url.scheme not in ("http", "https", "ws", "wss"):
        return "should look like https://example.com"
    return None


def _same_kind(default: Scalar, value: object) -> bool:
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float))
    return type(value) is type(default)


def _kind(value: Scalar) -> str:
    if isinstance(value, bool):
        return "true or false"
    return {int: "a whole number", float: "a number"}.get(type(value), "text")
