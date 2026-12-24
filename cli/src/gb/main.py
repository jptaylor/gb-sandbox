"""gb: set up, deploy and run Gradient Bang.

It is for running the game and its docs. Tools for changing the code are set up in the root
pyproject.toml.

Choosing and checking an environment work, and so do the docs and setting up databases.
Running, deploying and operating the game are stubs that say what they would do, then fail.
"""

import json
import signal
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from functools import partial
from typing import Annotated, Literal

import typer
from rich.table import Table

from gb import attached, backups, checkout, compose, env_files
from gb.databases import DATABASES, SETTINGS, migrate_password, migrating, password
from gb.databases.base import Database
from gb.environments import OWN, PARTS, Config, ConfigError, Environment, Part, known
from gb.hosts import HOSTS
from gb.output import (
    Steps,
    banner,
    commands,
    err,
    heading,
    mark,
    out,
    problem,
    rows,
    stub,
    title,
    would,
)

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,  # a traceback could print secrets
    help="Set up, deploy and run Gradient Bang. Commands act on local unless you pass --target.",
)
environments = typer.Typer(help="List the environments, or look at one. Works today.")
db = typer.Typer(
    no_args_is_help=True, help="Check, query, migrate, back up, restore or reset the databases."
)

SAVE = "Save a backup first"
MIGRATE = "create any missing databases and logins, and apply new migrations"

RUN = "Run it on this machine"
ENV = "Look at an environment"
SHIP = "Deploy"
GAME = "Operate the game"
EXAMPLE = "Write it like this: '{\"limit\": 5}'"

app.add_typer(environments, name="env", rich_help_panel=ENV)
app.add_typer(db, name="db", rich_help_panel=GAME)

Target = Annotated[
    str, typer.Option("--target", "-t", metavar="NAME", help="Environment to act on.")
]
Remote = Annotated[
    str, typer.Option("--target", "-t", metavar="NAME", help="Environment to deploy to.")
]
Confirm = Annotated[
    str | None,
    typer.Option("--confirm", metavar="NAME", help="Confirm by naming the target, for scripts."),
]
Parts = Annotated[
    list[str] | None, typer.Argument(metavar="[PART]...", help=f"Any of {', '.join(PARTS)}.")
]


def confirm(env: Environment, action: str, given: str | None, always: bool = False) -> None:
    """Protected environments, and anything destructive, need the name typed out."""
    if not (env.protected or always) or given == env.name:
        return
    if given is not None:
        raise ConfigError(
            f'--confirm says "{given}", but the target is {env.name}.',
            hint="Pass the same name to both.",
        )
    if not sys.stdin.isatty():
        raise ConfigError(
            f"This will {action} on {env.name}, so it needs confirming.",
            hint=f"Add --confirm {env.name} to go ahead.",
        )
    if typer.prompt(f'Type "{env.name}" to {action}') != env.name:
        raise ConfigError(
            "Names didn't match. Nothing was changed.", hint=f"Run it again and type {env.name}."
        )


def ready(config: Config, env: Environment, names: Iterable[str], own: bool = False) -> list[Part]:
    """The chosen parts, once every secret they need is present. `own` checks the ones gb needs to
    reach their databases too."""
    parts = env.pick(names)
    own = own and any(part.name in SETTINGS for part in parts)
    env_files.load(env.name, parts, config.secrets_for(env.name), own)
    return parts


def leave_out(env: Environment, agents: dict[str, list[str]]) -> None:
    for name, secrets in agents.items():
        file = env_files.show(env_files.path_for(env.name))
        mark("needs you", f"{name} is left out. To use it, fill in {', '.join(secrets)} in {file}")


def database(env: Environment) -> Database:
    if not env.database:
        raise ConfigError(
            f"{env.name} has no database.",
            hint=f"Set database under {env.name} in deploy/environments.yaml.",
        )
    return DATABASES[env.database]


# ------------------------------------------------------------------ run it on this machine


@app.command(rich_help_panel=RUN)
def setup(target: Target = "local") -> None:
    """Create an environment's secrets file. Works today."""
    config = Config()
    env = config.environment(target)
    banner()
    heading(env, "setup")
    path = env_files.show(env_files.path_for(target))
    generated, empty = env_files.create(target, config.secrets_for(target))
    mark(
        "done",
        f"{len(generated)} secrets generated in {path}" if generated else f"{path} is up to date",
    )
    for name in empty:
        mark("needs you", f"Fill in {name}, used by {', '.join(config.secrets[name].readers)}")
    if generated and target != "local":
        mark("needs you", "Back this file up in a password manager. It is the only copy")
    check_it = "gb env check" + ("" if target == "local" else f" --target {target}")
    commands([(check_it, "See whether anything is missing")])


@app.command(rich_help_panel=RUN)
def up(
    parts: Annotated[
        list[str] | None,
        typer.Argument(metavar="[PART]...", help=f"Any of {', '.join(PARTS)}, or docs."),
    ] = None,
    attach: Annotated[
        bool,
        typer.Option("--attach", "-a", help="Stay here and show the logs. Ctrl+C stops it all."),
    ] = False,
) -> None:
    """Build and start the game and its docs, in the background. Only the docs and the databases
    work today.

    Name parts to start only those. Parts that already run are left alone, and agents without their
    keys are left out."""
    banner()
    known(parts or [], (*PARTS, compose.DOCS))
    wanted = parts or [*PARTS, compose.DOCS]
    starts: dict[str, Callable[[], bool]] = {}
    if game := [part for part in wanted if part != compose.DOCS]:
        if stored := _up_game(game if parts else []):
            starts[compose.POSTGRES] = lambda: _start_databases("local", stored)
        stub("the game" if starts or compose.DOCS in wanted else "")
        out.print()
    else:
        title("local", "up docs")
    if compose.DOCS in wanted:
        starts[compose.DOCS] = _start_docs

    def start() -> bool:
        return any([begin() for begin in starts.values()])

    if attach:
        attached.run([*starts], start)
    else:
        start()
        commands([(f"gb logs {' '.join(starts)}", "Follow the logs"), ("gb down", "Stop it all")])


def _start_docs() -> bool:
    """Also says whether they were running already."""
    with Steps("Build the docs", "Start the docs") as steps:
        with steps.run("Build the docs") as step:
            compose.build(compose.DOCS, lambda line: setattr(step, "note", line))
            step.note = ""
        with steps.run("Start the docs") as step:
            step.note = "waiting until they answer"
            docs, untouched = compose.start(compose.DOCS)
            step.note = (
                f"{'already running' if untouched else 'ready'} at http://localhost:{docs.port}"
            )
    return untouched


def _start_databases(target: str, names: list[str], empty: bool = False) -> bool:
    """Give each part its database, logins and tables, after starting Postgres if it's ours. `empty`
    deletes what they hold first. That, and changing a protected environment, saves a backup. Also
    says whether ours was running already."""
    config = Config()
    env = config.environment(target)
    spec = database(env)
    secrets = _own_secrets(config, env)
    owner = spec.owner and spec.owner(secrets)
    untouched = False

    def address(name: str) -> str:
        return spec.address(name, migrating(name), secrets[migrate_password(name)], secrets, True)

    delete = f"Delete the {' and '.join(names)} data"
    first = [
        *(["Start Postgres"] if spec.only_here else []),
        *([SAVE] if empty or env.protected else []),
        *([delete] if empty else []),
    ]
    with Steps(*first, *(f"Set up the {name} database" for name in names)) as steps:
        if spec.only_here:
            untouched = _start_postgres(steps)
        if empty:
            _check_ours(names, owner)
            _check_unused(names, owner)
            with _closed(names, target, spec, owner):
                with steps.run(SAVE) as step:
                    _check_unused(names, owner)
                    step.note = _save(target, owner)
                with steps.run(delete):
                    try:
                        compose.drop_databases(names, owner)
                    except ConfigError as error:
                        error.hint = "Some of it may be gone. Running this again finishes the job."
                        raise
        elif env.protected:
            with steps.run(SAVE) as step:
                there = [name for name in names if compose.has_database(name, owner)]
                for name in there:  # its logins may still have old passwords
                    compose.create_database(name, secrets, owner)
                listed = [
                    line for name in there for line in compose.list_migrations(name, address(name))
                ]
                waiting = any(line.startswith("waiting") for line in listed)
                step.note = _save(target, owner) if waiting else "nothing is waiting"
        for name in names:
            with steps.run(f"Set up the {name} database") as step:
                compose.create_database(name, secrets, owner)
                step.note = compose.migrate(name, address(name), partial(setattr, step, "note"))
    return untouched


def _start_postgres(steps: Steps) -> bool:
    """Start our own, and say whether it was running already."""
    with steps.run("Start Postgres") as step:
        step.note = "waiting until it answers"
        _, untouched = compose.start(compose.POSTGRES)
        step.note = "already running" if untouched else "ready"
    return untouched


def _check_ours(names: list[str], owner: compose.Owner) -> None:
    """Refuse to delete a database that someone else made."""
    if others := compose.not_ours(names, owner):
        raise ConfigError(
            f"gb didn't create the {' and '.join(others)} database there, so it won't delete it.",
            hint="Look at whose it is, and rename or delete it yourself.",
        )


def _check_unused(names: list[str], owner: compose.Owner) -> None:
    if busy := compose.in_use(names, owner):
        raise ConfigError(
            f"Something still uses the {' and '.join(busy)} data. Nothing was changed.",
            hint="Stop the world and API there, and anything else that's connected.",
        )


@contextmanager
def _closed(names: list[str], target: str, spec: Database, owner: compose.Owner) -> Iterator[None]:
    """Keep the running parts out of their databases, and let them back in if this fails. Otherwise
    one could save something just before its database is replaced."""
    try:
        compose.let_in(names, False, owner)
        yield
    except BaseException:
        try:
            compose.let_in(names, True, owner)
        except ConfigError:
            again = _creates(target, spec, *names)
            mark("needs you", f"the {' and '.join(names)} can't connect until you run: {again}")
        raise


def _creates(target: str, spec: Database, *names: str) -> str:
    """The command that creates missing databases, and lets the running parts connect."""
    return f"gb up {' '.join(names)}" if spec.only_here else f"gb db migrate --target {target}"


def _ours(owner: compose.Owner) -> list[str]:
    there = [name for name in SETTINGS if compose.has_database(name, owner)]
    others = compose.not_ours(there, owner) if there else []
    return [name for name in there if name not in others]


def _save(target: str, owner: compose.Owner) -> str:
    """Save whichever of our databases exist, and say where."""
    there = _ours(owner)
    if not there:
        return "nothing to save yet"
    return f"saved in {backups.show(backups.save(target, there, owner))}"


def _up_game(parts: list[str]) -> list[str]:
    """Say what would start, and return the parts whose databases really can."""
    config = Config()
    env = config.environment("local")
    waiting = {} if parts else env_files.agents_without_keys(env, config.secrets_for("local"))
    chosen = ready(config, env, [p for p in parts or env.parts if p not in waiting], own=True)
    names = [part.name for part in chosen]
    heading(env, f"up {' '.join(names)}")
    leave_out(env, waiting)
    would([f"build {', '.join(names)} from this checkout"])
    stored = [name for name in names if name in SETTINGS]
    here = bool(stored) and database(env).only_here
    if stored and not here:  # someone else's Postgres, which `gb db migrate` sets up
        would([MIGRATE])
        would([f"migrate the {name} database as {migrating(name)}" for name in stored])
    if "api" in names:
        would(["start Mailpit, which catches email instead of sending it"])
    would([f"start {', '.join(names)}"])
    if "world" in names:
        would(["create the first world if there isn't one"])
    return stored if here else []


@app.command(rich_help_panel=RUN)
def down() -> None:
    """Stop the game and its docs. Data is kept. Only the docs and the databases work today."""
    title("local", "down")
    name = "Stop the docs and the databases"
    with Steps(name) as steps, steps.run(name) as step:
        compose.down()
        step.note = "data kept"
    stub("the game")


@app.command(rich_help_panel=RUN)
def watch(part: Annotated[str, typer.Argument(help=f"One of {', '.join(PARTS)}.")]) -> None:
    """Run one part from source and restart it when code changes."""
    config = Config()
    env = config.environment("local", from_source=part)
    ready(config, env, [part], own=True)
    heading(env, f"watch {part}")
    would(
        [
            f"stop the {part} container",
            f"run {part} from source with its settings and secrets",
            f"point the parts that use {part} at it",
        ]
    )
    stub()


@app.command(rich_help_panel=RUN)
def play(
    client: Annotated[
        Literal["terminal", "web"], typer.Argument(help="Which client.")
    ] = "terminal",
    target: Target = "local",
) -> None:
    """Start a client on this machine, connected to any environment."""
    env = Config().environment(target)
    if client == "terminal" and "text" not in env.parts:
        raise ConfigError(
            "The terminal client only plays on local.",
            hint=f"Use gb play web --target {target}, or leave out --target.",
        )
    [api, _] = env.pick(["api", "text" if client == "terminal" else "voice"])
    heading(env, f"play {client}")
    would([f"start the {client} client", f"connect it to {api.url}"])
    stub()


# ------------------------------------------------------------------ look at an environment


@environments.callback(invoke_without_command=True)
def env_list(context: typer.Context) -> None:
    """List the environments and where each part runs, or look at one. Works today."""
    if context.invoked_subcommand:
        return
    config = Config()
    table = Table("part", box=None, pad_edge=False, header_style="bold")
    columns: list[list[str]] = []
    broken: list[ConfigError] = []
    for name in config.names:
        try:
            env = config.environment(name)
        except ConfigError as error:
            broken.append(error)
            table.add_column(f"{name} [red](has problems)[/]")
            columns.append(["[red]?[/]"] * len(PARTS))
            continue
        table.add_column(f"{name} [red](protected)[/]" if env.protected else name)
        found = [env.parts.get(part) for part in PARTS]
        columns.append([f"{p.host} {p.version or ''}".rstrip() if p else "–" for p in found])
    for part, *cells in zip(PARTS, *columns, strict=True):
        table.add_row(part, *cells)
    out.print(table)
    for error in broken:
        out.print()
        problem(error)
    if broken:
        raise typer.Exit(1)


@environments.command("show")
def env_show(parts: Parts = None, target: Target = "local") -> None:
    """Show every setting, its value and where the value came from. Works today."""
    config = Config()
    env = config.environment(target)
    chosen = env.pick(parts or [])
    try:
        held = env_files.read(target, config.secrets_for(target))
        note = None
    except ConfigError as error:
        held, note = {}, error
    heading(env, "env show")
    for part in chosen:
        table = Table(box=None, pad_edge=False, show_header=False, title_justify="left")
        table.add_column(no_wrap=True)
        table.add_column(overflow="fold")  # a cut-off address is no use
        for name, item in part.settings.items():
            value = str(item.value).lower() if isinstance(item.value, bool) else str(item.value)
            source = "[dim]default[/]" if item.source == "default" else f"[cyan]{item.source}[/]"
            table.add_row("  " + name, value, source)
        for name in part.secrets:
            state = "[green]set, hidden[/]" if held.get(name) else "[red]missing[/]"
            table.add_row("  " + name, state, "[dim]secret[/]")
        if part.name in SETTINGS:
            table.add_row("  " + SETTINGS[part.name], "[dim]hidden[/]", f"{env.database} database")
        if part is not chosen[0]:
            out.print()
        out.print(f"[bold]{part.name}[/] on {part.host} {part.version or ''}".rstrip())
        out.print(table)
    if own := [s.name for s in config.secrets_for(target).values() if OWN in s.readers]:
        table = Table(box=None, pad_edge=False, show_header=False)
        for name in own:
            table.add_row(
                "  " + name, "[green]set, hidden[/]" if held.get(name) else "[red]missing[/]"
            )
        out.print("\n[bold]gb[/] itself, for the databases")
        out.print(table)
    if note:
        out.print()
        problem(note)


@environments.command("check")
def env_check(target: Target = "local") -> None:
    """Check an environment is ready: its settings and secrets. Doesn't reach the hosts yet.

    An agent without its keys is only a warning, since the rest runs without it."""
    config = Config()
    env = config.environment(target)
    heading(env, "env check")
    mark("done", "deploy/environments.yaml")
    known_secrets = config.secrets_for(target)
    waiting = env_files.agents_without_keys(env, known_secrets)
    parts = [part for name, part in env.parts.items() if name not in waiting]
    values = env_files.load(target, parts, known_secrets, own=True)
    mark("done", env_files.show(env_files.path_for(target)))
    leave_out(env, waiting)
    for part in parts:
        count = len(env_files.variables(env, part, values))
        mark("done", f"{part.name} would start with {count} variables")
    would(dict.fromkeys(step for p in env.parts.values() for step in HOSTS[p.host].check(p)))
    if env.database:
        would(["connect to the databases"])


@app.command(rich_help_panel=ENV)
def status(target: Target = "local") -> None:
    """Show what is running, its version and its health."""
    env = Config().environment(target)
    heading(env, "status")
    for part in env.parts.values():
        would(HOSTS[part.host].status(part))
    stub()


@app.command(rich_help_panel=ENV)
def logs(
    parts: Annotated[
        list[str] | None,
        typer.Argument(metavar="[PART]...", help=f"Any of {', '.join(PARTS)}, docs or postgres."),
    ] = None,
    target: Target = "local",
) -> None:
    """Follow the logs, wherever the parts run. Only the docs and Postgres work today.

    Ctrl+C stops looking, and leaves everything running."""
    known(parts or [], (*PARTS, *compose.SERVICES))
    env = Config().environment(target)
    wanted = parts or [*env.parts, *([compose.DOCS] if target == "local" else [])]
    heading(env, " ".join(["logs", *(parts or [])]))
    services = [name for name in wanted if name in compose.SERVICES]
    if game := [part for part in wanted if part not in services]:
        for part in env.pick(game):
            would(HOSTS[part.host].logs(part))
        stub("the game" if services else "")
        out.print()
    if target != "local":
        names = " and ".join(services)
        raise ConfigError(
            f"gb runs {names} only on local.", hint=f"Leave out {names}, or leave out --target."
        )
    attached.follow(services)


@app.command(rich_help_panel=ENV)
def tui(
    target: Annotated[
        str | None,
        typer.Option("--target", "-t", metavar="NAME", help="Environment to watch."),
    ] = None,
) -> None:
    """Watch an environment live. Asks which one unless you pass --target."""
    if target is None:
        would(["ask which environment to watch"])
    else:
        heading(Config().environment(target), "tui")
    would(["show the health, logs and events of every part"])
    stub()


# ------------------------------------------------------------------ deploy


@app.command(rich_help_panel=SHIP)
def deploy(
    target: Remote,
    parts: Parts = None,
    everything: Annotated[bool, typer.Option("--all", help="Deploy every part.")] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show what it would do, in order, without doing it.")
    ] = False,
    confirm_target: Confirm = None,
) -> None:
    """Deploy one or more parts at the versions in environments.yaml."""
    if parts and everything:
        raise ConfigError(
            "Parts and --all can't go together.", hint="Name the parts to deploy, or pass --all."
        )
    if not (parts or everything or dry_run):
        raise ConfigError(
            "Nothing was chosen to deploy.",
            hint=f"Name any of {', '.join(PARTS)}, or pass --all.",
        )
    config = Config()
    env = config.environment(target)
    _remote(env)
    if dry_run:
        heading(env, "deploy --dry-run")
        for part in env.pick(parts or []):
            would([f"deploy {part.name} {part.version} on {part.host}"])
        would(["skip parts that are already up to date", "check each one fits the world there"])
        stub()
    chosen = ready(config, env, parts or [], own=True)
    names = ", ".join(part.name for part in chosen)
    confirm(env, f"deploy {names}", confirm_target)
    heading(env, f"deploy {names}")
    would(["check the versions fit together"])
    if any(part.name in SETTINGS for part in chosen):
        would([MIGRATE])
    for part in chosen:
        out.print(f"[bold]{part.name}[/] {part.version} on {part.host}")
        would(HOSTS[part.host].deploy(part))
    stub()


@app.command(rich_help_panel=SHIP)
def rollback(
    part: Annotated[str, typer.Argument(help=f"One of {', '.join(PARTS)}.")],
    target: Remote,
    confirm_target: Confirm = None,
) -> None:
    """Put back the version of one part that ran before."""
    config = Config()
    env = config.environment(target)
    _remote(env)
    [chosen] = ready(config, env, [part], own=True)
    confirm(env, f"roll back {part}", confirm_target)
    heading(env, f"rollback {part}")
    would(["check the older version still fits the others", *HOSTS[chosen.host].rollback(chosen)])
    stub()


def _remote(env: Environment) -> None:
    if all(part.host == "docker" for part in env.parts.values()):
        raise ConfigError(
            f"{env.name} runs straight from this checkout, so there is nothing to deploy.",
            hint="Use gb up, or pick an environment with --target.",
        )


# ------------------------------------------------------------------ operate the game


@app.command(rich_help_panel=GAME)
def call(
    name: Annotated[str, typer.Argument(help="For example admin.server.stats.")],
    body: Annotated[str, typer.Argument(metavar="[JSON]", help="Its input.")] = "{}",
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Send any single admin command or query."""
    try:
        value = json.loads(body)
    except ValueError as error:
        raise ConfigError(f"The input isn't valid JSON: {error}.", hint=EXAMPLE) from None
    if not isinstance(value, dict):
        raise ConfigError("The input isn't a JSON object.", hint=EXAMPLE)
    _operate(target, f"call {name}", [f"send {name} to the world server"], confirm_target)


@db.command("status")
def db_status(target: Target = "local") -> None:
    """Show which migrations each database has had, and which are waiting. Changes nothing, and
    fails if one it has had was edited. Works today."""
    look = _look(target, "db status")
    for name in SETTINGS:
        out.print(f"[bold]{name}[/] database")
        if not compose.has_database(name, look.owner):
            mark("needs you", f"not created yet. Create it with: {look.create(name)}")
            continue
        with look.passwords(name):
            listed = compose.list_migrations(name, look.address(name))
        for line in listed:
            mark("done" if line.startswith("applied") else "waiting", line)


@db.command("sql")
def db_sql(
    query: Annotated[str, typer.Argument(help="For example 'SELECT * FROM characters'.")],
    name: Annotated[
        Literal["world", "api"], typer.Option("--database", "-d", help="Which one to ask.")
    ] = "world",
    target: Target = "local",
) -> None:
    """Run one query that can only read, and show what it finds. Works today.

    A plain query hides passwords and sign-in tokens, but not other personal details."""
    look = _look(target, "db sql")
    if not compose.has_database(name, look.owner):
        raise ConfigError(
            f"The {name} database isn't created yet.", hint=f"Create it with: {look.create(name)}"
        )
    with look.passwords(name):
        found = compose.query(name, look.address(name), query)
    rows(found.columns, found.rows)
    count = f"{len(found.rows)} row{'' if len(found.rows) == 1 else 's'}"
    screen = out if out.is_terminal else err
    screen.print(f"\n[dim]{f'Only the first {count}' if found.more else count}[/]")


@db.command("migrate")
def db_migrate(
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Create any missing databases and logins, and apply new migrations. On a protected environment
    it saves a backup first. `gb up` does this too, and so will deploying the world or API. Works
    today."""
    env = Config().environment(target)
    database(env)  # before asking anything
    confirm(env, "migrate the databases", confirm_target)
    heading(env, "db migrate")
    _start_databases(target, list(SETTINGS))


@db.command("backup")
def db_backup(target: Target = "local") -> None:
    """Save a copy of both databases in backups/ on this machine. It holds players' personal
    details, so look after it. Works today."""
    look = _look(target, "db backup")
    there = _ours(look.owner)
    others = [name for name in SETTINGS if name not in there]
    theirs = [name for name in others if compose.has_database(name, look.owner)]
    missing = [name for name in others if name not in theirs]
    if not there and not theirs:
        raise ConfigError(
            f"{target} has no databases yet.", hint=f"Create them with: {look.create(*missing)}"
        )
    if not there:
        raise ConfigError(
            f"gb didn't create the {' and '.join(theirs)} database there, so it won't save it.",
            hint="Look at whose it is.",
        )
    with Steps("Save a backup") as steps, steps.run("Save a backup") as step:
        step.note = _save(target, look.owner)
    for name in missing:
        mark("needs you", f"the {name} database isn't created yet, so it isn't in there")
    for name in theirs:
        mark("needs you", f"gb didn't create the {name} database there, so it isn't in there")


@db.command("restore")
def db_restore(
    backup: Annotated[str, typer.Argument(help="Its name in backups/, or its folder.")],
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Replace the databases with a backup. Always asks first, saves a backup of what's there, and
    changes nothing if it fails. The world comes back in maintenance mode. Works today."""
    config = Config()
    env = config.environment(target)
    spec = database(env)  # this and the next before asking anything
    files = backups.find(backup)
    parts = " and ".join(files)
    confirm(env, f"replace the {parts} data with {backup}", confirm_target, always=True)
    secrets = _own_secrets(config, env)
    owner = spec.owner and spec.owner(secrets)
    names = {name: (f"{name}_loading", f"{name}_replaced") for name in files}
    loading = [new for new, _ in names.values()]
    spare = [name for pair in names.values() for name in pair]
    load, swap = f"Load the {parts} data", "Put it in place"
    heading(env, f"db restore {backup}")
    with Steps(*(["Start Postgres"] if spec.only_here else []), SAVE, load, swap) as steps:
        if spec.only_here:
            _start_postgres(steps)
        _check_ours([*files, *spare], owner)
        _check_unused(list(files), owner)
        with _closed(list(files), target, spec, owner):
            with steps.run(SAVE) as step:
                _check_unused(list(files), owner)
                step.note = _save(target, owner)
            try:
                with steps.run(load):
                    compose.drop_databases(spare, owner, force=True)  # from one that was stopped
                    for name, file in files.items():
                        compose.load(name, names[name][0], file, secrets, owner)
                    paused = "world" in files and compose.pause(names["world"][0], owner)
            except BaseException as error:
                if isinstance(error, ConfigError):
                    error.title = f"{error.title.rstrip('.')}. Nothing was replaced."
                with suppress(ConfigError):  # the next restore deletes them too
                    compose.drop_databases(loading, owner, force=True)
                raise
            with steps.run(swap):
                _swap(names, owner)
    if paused:
        mark("needs you", "the world is in maintenance mode, so players can't get in yet")
    elif "world" in files:
        mark("needs you", "this backup is from before maintenance mode, so players can get in")
    try:
        compose.drop_databases(spare, owner, force=True)
    except ConfigError:
        mark("needs you", "the replaced data is still there too. The next restore deletes it")


def _swap(names: Mapping[str, tuple[str, str]], owner: compose.Owner) -> None:
    """Put the loaded databases in place, and be sure what happened. Nothing may stop `gb` here,
    because Postgres would carry on without it."""
    part, (_, old) = next(iter(names.items()))
    proof = old if compose.has_database(part, owner) else part  # is only there once they're swapped
    stops = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    before = [signal.signal(stop, signal.SIG_IGN) for stop in stops]
    try:
        compose.swap_databases(names, owner)
    except ConfigError as error:
        try:
            # This waits for a swap that's still going, and is too late to undo one.
            compose.drop_databases([new for new, _ in names.values()], owner, force=True)
            replaced = compose.has_database(proof, owner)
        except ConfigError:
            error.title = "The connection was lost, so the data may or may not have been replaced."
            error.hint = "Look with gb db sql. The backup saved first holds what was there."
            raise error from None
        if not replaced:
            error.title = f"{error.title.rstrip('.')}. Nothing was replaced."
            raise
    finally:
        for stop, handler in zip(stops, before, strict=True):
            signal.signal(stop, handler)


@db.command("reset")
def db_reset(
    part: Annotated[
        Literal["world"] | None,
        typer.Argument(help="Only the world, which keeps everyone's accounts."),
    ] = None,
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Delete all data and start again, or only the world's. Always asks first, saves a backup, and
    never runs on a protected environment. Works today."""
    env = Config().environment(target)
    if env.protected:
        raise ConfigError(
            f"{target} is protected, so its data can't be reset.",
            hint="Reset another environment with --target.",
        )
    database(env)  # before asking anything
    names = [part] if part else list(SETTINGS)
    confirm(env, f"delete the {' and '.join(names)} data", confirm_target, always=True)
    heading(env, f"db reset {part or ''}".rstrip())
    _start_databases(target, names, empty=True)


@dataclass(frozen=True)
class Look:
    """What it takes to read an environment's databases. It signs in as the parts do, which can't
    change how a database is built."""

    target: str
    spec: Database
    secrets: Mapping[str, str]
    owner: compose.Owner

    def address(self, name: str) -> str:
        return self.spec.address(name, name, self.secrets[password(name)], self.secrets, True)

    def create(self, *names: str) -> str:
        return _creates(self.target, self.spec, *names)

    @contextmanager
    def passwords(self, name: str) -> Iterator[None]:
        """Say what to do when the secrets file has other ones than the database, or when a stopped
        restore left it closed."""
        try:
            yield
        except ConfigError as error:
            if any("password authentication failed" in line for line in error.log):
                file = env_files.show(env_files.path_for(self.target))
                error.title = f"The {name} database has other passwords than {file}."
                again = f"gb db migrate --target {self.target}"
                error.hint = f"Give it the ones in that file with: {again}"
            elif any("permission denied for database" in line for line in error.log):
                error.title = f"The {name} database is closed. A restore or reset closes it."
                error.hint = f"Wait if one is running. If it was cut off, use: {self.create(name)}"
            raise


def _look(target: str, action: str) -> Look:
    config = Config()
    env = config.environment(target)
    spec = database(env)
    secrets = _own_secrets(config, env)
    heading(env, action)
    if spec.only_here:
        found = compose.container(compose.POSTGRES)
        if not found or not found.healthy:
            again = compose.SERVICES[compose.POSTGRES]
            raise ConfigError("Postgres isn't running.", hint=f"Start it with: gb up {again}")
    return Look(target, spec, secrets, spec.owner and spec.owner(secrets))


def _own_secrets(config: Config, env: Environment) -> dict[str, str]:
    """Only the ones `gb` needs to reach the databases."""
    secrets = env_files.load(env.name, [], config.secrets_for(env.name), own=True)
    if owner := database(env).owner:
        with env_files.checking_the_address(env):
            owner(secrets)
    return secrets


def _operate(
    target: str,
    title: str,
    steps: list[str],
    confirmed: str | None = None,
    *,
    reads: bool = False,
    destructive: bool = False,
) -> None:
    config = Config()
    env = config.environment(target)
    ready(config, env, ["world", "api"])
    if not reads:
        confirm(env, f"run {title}", confirmed, always=destructive)
    heading(env, title)
    would(steps)
    stub()


def main() -> None:
    # Unwind when asked to end or when the terminal closes, so no Docker command is left behind.
    for number in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(number) is signal.SIG_DFL:  # `nohup` ignores one on purpose
            signal.signal(number, lambda number, frame: sys.exit(128 + number))
    try:
        checkout.hand_over()
        if sys.argv[1:] in ([], ["--help"]):
            banner()
        app()
    except ConfigError as error:
        problem(error)
        sys.exit(1)
