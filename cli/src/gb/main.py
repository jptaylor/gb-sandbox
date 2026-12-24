"""gb: set up, deploy and run Gradient Bang.

It is for running the game and its docs. Tools for changing the code are set up in the root
pyproject.toml.

Choosing and checking an environment work, and so do the docs. Running, deploying and operating the
game are stubs that say what they would do.
"""

import json
import sys
from collections.abc import Iterable
from typing import Annotated, Literal

import typer
from rich.table import Table

from gb import checkout, compose, env_files
from gb.databases import DATABASES, SETTINGS, migrating
from gb.databases.base import Database
from gb.environments import OWN, PARTS, Config, ConfigError, Environment, Part
from gb.hosts import HOSTS
from gb.output import heading, out, problem, stub, would

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,  # a traceback could print secrets
    help="Set up, deploy and run Gradient Bang. Commands act on local unless you pass --target.",
)
account = typer.Typer(no_args_is_help=True, help="Manage player and operator accounts.")
world = typer.Typer(no_args_is_help=True, help="Create and list game worlds.")
db = typer.Typer(no_args_is_help=True, help="Migrate, back up, restore or reset the databases.")

RUN = "Run it on this machine"
ENV = "Look at an environment"
SHIP = "Deploy"
GAME = "Operate the game"

app.add_typer(account, name="account", rich_help_panel=GAME)
app.add_typer(world, name="world", rich_help_panel=GAME)
app.add_typer(db, name="db", rich_help_panel=GAME)

Target = Annotated[
    str, typer.Option("--target", "-t", metavar="NAME", help="Environment to act on.")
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
        raise ConfigError(f'--confirm says "{given}", but the target is {env.name}.')
    if not sys.stdin.isatty():
        raise ConfigError(
            f"This will {action} on {env.name}, so it needs confirming.",
            hint=f"Add --confirm {env.name} to go ahead.",
        )
    if typer.prompt(f'Type "{env.name}" to {action}') != env.name:
        raise ConfigError("Names didn't match. Nothing was changed.")


def ready(config: Config, env: Environment, names: Iterable[str], own: bool = False) -> list[Part]:
    """The chosen parts, once every secret they need is present. `own` checks the ones gb needs to
    reach their databases too."""
    parts = env.pick(names)
    own = own and any(part.name in SETTINGS for part in parts)
    env_files.load(env.name, parts, config.secrets_for(env.name), own)
    return parts


def database(env: Environment) -> Database:
    if not env.database:
        raise ConfigError(f"{env.name} has no database.")
    return DATABASES[env.database]


# ------------------------------------------------------------------ run it on this machine


@app.command(rich_help_panel=RUN)
def setup(target: Target = "local") -> None:
    """Create an environment's secrets file. Works today."""
    config = Config()
    env = config.environment(target)
    heading(env, "setup")
    path = env_files.show(env_files.path_for(target))
    generated, empty = env_files.create(target, config.secrets_for(target))
    out.print(
        f"  generated {len(generated)} secrets in {path}"
        if generated
        else f"  {path} is up to date"
    )
    for name in empty:
        out.print(f"  fill in {name} (used by {', '.join(config.secrets[name].readers)})")
    if generated and target != "local":
        out.print("  back this file up in a password manager. It is the only copy")


@app.command(rich_help_panel=RUN)
def up(
    parts: Annotated[
        list[str] | None,
        typer.Argument(metavar="[PART]...", help=f"Any of {', '.join(PARTS)}, or docs."),
    ] = None,
) -> None:
    """Build and start the game and its docs in Docker. Name parts to start only those. Only the
    docs work today."""
    wanted = parts or [*PARTS, compose.DOCS]
    if game := [part for part in wanted if part != compose.DOCS]:
        _up_game(game if parts else [])
    if compose.DOCS in wanted:
        out.print(f"  docs are at {compose.start_docs()}")
    if game:
        stub("the game")


def _up_game(parts: list[str]) -> None:
    config = Config()
    env = config.environment("local")
    chosen = ready(config, env, parts, own=True)
    names = [part.name for part in chosen]
    heading(env, f"up {' '.join(names)}")
    would([f"build {', '.join(names)} from this checkout"])
    if stored := [name for name in names if name in SETTINGS]:
        would(database(env).create)
        would([f"migrate the {name} database as {migrating(name)}" for name in stored])
    if "api" in names:
        would(["start Mailpit, which catches email instead of sending it"])
    would([f"start {', '.join(names)}"])
    if "world" in names:
        would(["create the first world if there isn't one"])


@app.command(rich_help_panel=RUN)
def down() -> None:
    """Stop the game and its docs. Data is kept. Only the docs work today."""
    env = Config().environment("local")
    heading(env, "down")
    would(["stop every container", "keep the database"])
    compose.stop()
    out.print("  the docs are stopped")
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
    client: Annotated[Literal["tui", "web"], typer.Argument(help="Which client.")] = "tui",
    target: Target = "local",
) -> None:
    """Start a client on this machine, connected to any environment."""
    env = Config().environment(target)
    if client == "tui" and "text" not in env.parts:
        raise ConfigError(
            "The terminal client only plays on local.",
            hint=f"Use gb play web --target {target}, or leave out --target.",
        )
    [api, _] = env.pick(["api", "text" if client == "tui" else "voice"])
    heading(env, f"play {client}")
    would([f"start the {client} client", f"connect it to {api.url}"])
    stub()


# ------------------------------------------------------------------ look at an environment


@app.command("env", hidden=True)
@app.command(rich_help_panel=ENV)
def environment() -> None:
    """List the environments and where each part runs. Short form: env. Works today."""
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


@app.command("config", rich_help_panel=ENV)
def show_config(parts: Parts = None, target: Target = "local") -> None:
    """Show every setting, its value and where the value came from. Works today."""
    config = Config()
    env = config.environment(target)
    chosen = env.pick(parts or [])
    try:
        held = env_files.read(target, config.secrets_for(target))
        note = None
    except ConfigError as error:
        held, note = {}, error
    heading(env, "config")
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
        out.print(f"\n[bold]{part.name}[/] on {part.host} {part.version or ''}".rstrip())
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


@app.command(rich_help_panel=ENV)
def check(target: Target = "local") -> None:
    """Check an environment is ready: its settings and secrets. Doesn't reach the hosts yet."""
    config = Config()
    env = config.environment(target)
    heading(env, "check")
    out.print("  [green]ok[/] deploy/environments.yaml")
    values = env_files.load(target, env.parts.values(), config.secrets_for(target), own=True)
    out.print(f"  [green]ok[/] {env_files.show(env_files.path_for(target))}")
    for part in env.parts.values():
        count = len(env_files.variables(env, part, values))
        out.print(f"  [green]ok[/] {part.name} would start with {count} variables")
    would(dict.fromkeys(step for p in env.parts.values() for step in HOSTS[p.host].check(p)))
    if env.database:
        would(database(env).check)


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
    part: Annotated[str, typer.Argument(help=f"One of {', '.join(PARTS)}.")],
    target: Target = "local",
) -> None:
    """Follow the logs of one part, wherever it runs."""
    env = Config().environment(target)
    [chosen] = env.pick([part])
    heading(env, f"logs {part}")
    would(HOSTS[chosen.host].logs(chosen))
    stub()


# ------------------------------------------------------------------ deploy


@app.command(rich_help_panel=SHIP)
def plan(parts: Parts = None, target: Target = "local") -> None:
    """Show what a deploy would do, in order, without doing it."""
    env = Config().environment(target)
    _remote(env)
    heading(env, "plan")
    for number, part in enumerate(env.pick(parts or []), 1):
        out.print(f"  {number}. {part.name} {part.version} on {part.host}")
    would(["skip parts that are already up to date", "check each one fits the world there"])
    stub()


@app.command(rich_help_panel=SHIP)
def deploy(
    parts: Parts = None,
    everything: Annotated[bool, typer.Option("--all", help="Deploy every part.")] = False,
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Deploy one or more parts at the versions in environments.yaml."""
    if bool(parts) == everything:
        raise ConfigError("Name the parts to deploy, or pass --all.")
    config = Config()
    env = config.environment(target)
    _remote(env)
    chosen = ready(config, env, parts or [], own=True)
    names = ", ".join(part.name for part in chosen)
    confirm(env, f"deploy {names}", confirm_target)
    heading(env, f"deploy {names}")
    would(["check the versions fit together"])
    if any(part.name in SETTINGS for part in chosen):
        would(database(env).create)
    for part in chosen:
        out.print(f"  [bold]{part.name}[/] {part.version} on {part.host}")
        would(HOSTS[part.host].deploy(part))
    stub()


@app.command(rich_help_panel=SHIP)
def rollback(
    part: Annotated[str, typer.Argument(help=f"One of {', '.join(PARTS)}.")],
    target: Target = "local",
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
def dashboard(target: Target = "local") -> None:
    """Open the live operator dashboard."""
    config = Config()
    env = config.environment(target)
    ready(config, env, ["world", "api"])
    heading(env, "dashboard")
    would(["sign in as an operator", "open the live dashboard"])
    stub()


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
        raise ConfigError(f"The input isn't valid JSON: {error}.") from None
    if not isinstance(value, dict):
        raise ConfigError("The input should be a JSON object, such as '{\"limit\": 5}'.")
    _operate(target, f"call {name}", [f"send {name} to the world server"], confirm_target)


@account.command("list")
def account_list(target: Target = "local") -> None:
    """List accounts."""
    _operate(target, "account list", ["list accounts"], reads=True)


@account.command("set")
def account_set(
    action: Annotated[
        Literal["admin", "player", "banned", "unbanned", "signed-out"],
        typer.Argument(help="What the account should become."),
    ],
    user: Annotated[str, typer.Argument(help="The account ID.")],
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Make an account an admin or a player, ban or unban it, or sign it out everywhere."""
    _operate(target, f"account set {action}", [f"make {user} {action}"], confirm_target)


@world.command("list")
def world_list(target: Target = "local") -> None:
    """List the worlds on a server."""
    _operate(target, "world list", ["list worlds"], reads=True)


@world.command("create")
def world_create(
    name: str,
    seed: Annotated[int, typer.Option(help="The same seed gives the same map.")] = 42,
    sectors: Annotated[int, typer.Option(min=1, help="Size of the map.")] = 5000,
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Generate a new world."""
    steps = [f'generate "{name}" with {sectors} sectors from seed {seed}']
    _operate(target, "world create", steps, confirm_target)


@db.command("migrate")
def db_migrate(
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Apply new migrations. Deploying the world or API does this too."""
    logins = " and ".join(migrating(part) for part in SETTINGS)
    steps = [*_database(target).create, f"apply new migrations to both databases as {logins}"]
    _operate(target, "db migrate", steps, confirm_target, own=True)


@db.command("backup")
def db_backup(target: Target = "local") -> None:
    """Save a copy of both databases."""
    _operate(target, "db backup", _database(target).backup, reads=True, own=True)


@db.command("restore")
def db_restore(
    backup: str,
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Replace both databases with a backup. Always asks first."""
    spec = _database(target)
    replace = [*spec.create, *(f"{step} {backup}" for step in spec.restore)]
    steps = ["stop the world and API", *replace]
    steps.append("replace both containers, so they use this database's address")
    _operate(target, "db restore", steps, confirm_target, destructive=True, own=True)


@db.command("reset")
def db_reset(
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Delete all data and start again. Always asks first, and never runs on a protected one."""
    if Config().environment(target).protected:
        raise ConfigError(f"{target} is protected, so its data can't be reset.")
    steps = ["stop everything", "delete both databases", *_database(target).create]
    steps.append("migrate and create the first world")
    _operate(target, "db reset", steps, confirm_target, destructive=True, own=True)


def _database(target: str) -> Database:
    return database(Config().environment(target))


def _operate(
    target: str,
    title: str,
    steps: list[str],
    confirmed: str | None = None,
    *,
    reads: bool = False,
    destructive: bool = False,
    own: bool = False,
) -> None:
    config = Config()
    env = config.environment(target)
    ready(config, env, ["world", "api"], own)
    if not reads:
        confirm(env, f"run {title}", confirmed, always=destructive)
    heading(env, title)
    would(steps)
    stub()


def main() -> None:
    try:
        checkout.hand_over()
        app()
    except ConfigError as error:
        problem(error)
        sys.exit(1)
