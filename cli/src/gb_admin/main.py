"""gb-admin: set up, deploy and run Gradient Bang.

Choosing an environment and changing the code both work. Running, deploying and operating the game
are stubs that say what they would do.
"""

import json
import re
import sys
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import typer
from rich.markup import escape
from rich.table import Table

from gb_admin import changelog, checks, env_files, github, repo, reviews
from gb_admin.environments import PARTS, Config, ConfigError, Environment, Part
from gb_admin.hosts import HOSTS
from gb_admin.output import heading, out, problem, stub, would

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
CHANGE = "Change the code"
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


def ready(config: Config, env: Environment, names: Iterable[str]) -> list[Part]:
    """The chosen parts, once every secret they need is present."""
    parts = env.pick(names)
    env_files.load(env.name, parts, config.secrets)
    return parts


# ------------------------------------------------------------------ run it on this machine


@app.command(rich_help_panel=RUN)
def setup(target: Target = "local") -> None:
    """Create an environment's secrets file. Works today."""
    config = Config()
    env = config.environment(target)
    heading(env, "setup")
    repo.use_hooks()
    path = env_files.show(env_files.path_for(target))
    generated, empty = env_files.create(target, config.secrets)
    out.print(
        f"  generated {len(generated)} secrets in {path}"
        if generated
        else f"  {path} is up to date"
    )
    for name in empty:
        out.print(f"  fill in {name} (used by {', '.join(config.secrets[name].parts)})")
    if generated and target != "local":
        out.print("  back this file up in a password manager. It is the only copy")


@app.command(rich_help_panel=RUN)
def up(parts: Parts = None) -> None:
    """Build and start the game in Docker. Name parts to start only those."""
    config = Config()
    env = config.environment("local")
    chosen = ready(config, env, parts or [])
    names = [part.name for part in chosen]
    heading(env, f"up {' '.join(names)}")
    would([f"build {', '.join(names)} from this checkout", "start Postgres"])
    if databases := [name for name in names if name in ("world", "api")]:
        would([f"migrate the {' and '.join(databases)} databases"])
    would([f"start {', '.join(names)}"])
    if "world" in names:
        would(["create the first world if there isn't one"])
    stub()


@app.command(rich_help_panel=RUN)
def down() -> None:
    """Stop the game. Data is kept."""
    env = Config().environment("local")
    heading(env, "down")
    would(["stop every container", "keep the database"])
    stub()


@app.command(rich_help_panel=RUN)
def watch(part: Annotated[str, typer.Argument(help=f"One of {', '.join(PARTS)}.")]) -> None:
    """Run one part from source and restart it when code changes."""
    config = Config()
    env = config.environment("local")
    ready(config, env, [part])
    heading(env, f"watch {part}")
    would([f"stop the {part} container", f"run {part} from source with its settings and secrets"])
    stub()


@app.command(rich_help_panel=RUN)
def play(
    client: Annotated[Literal["tui", "web"], typer.Argument(help="Which client.")] = "tui",
    target: Target = "local",
) -> None:
    """Start a client on this machine, connected to any environment."""
    env = Config().environment(target)
    api = env.parts.get("api")
    if not api or not api.url:
        raise ConfigError(f"{target} has no address to play on.", hint=f"Set {target}.api.url.")
    env.pick(["text" if client == "tui" else "voice"])  # the agent this client talks to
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
        held = env_files.read(target, config.secrets)
        note = None
    except ConfigError as error:
        held, note = {}, error
    heading(env, "config")
    for part in chosen:
        table = Table(box=None, pad_edge=False, show_header=False, title_justify="left")
        for name, item in part.settings.items():
            value = str(item.value).lower() if isinstance(item.value, bool) else str(item.value)
            source = "[dim]default[/]" if item.source == "default" else f"[cyan]{item.source}[/]"
            table.add_row("  " + name, value, source)
        for name in part.secrets:
            state = "[green]set, hidden[/]" if held.get(name) else "[red]missing[/]"
            table.add_row("  " + name, state, "[dim]secret[/]")
        out.print(f"\n[bold]{part.name}[/] on {part.host} {part.version or ''}".rstrip())
        out.print(table)
    if note:
        out.print()
        problem(note)


@app.command(rich_help_panel=ENV)
def doctor(target: Target = "local") -> None:
    """Check an environment's file and secrets. Works today, except reaching the hosts."""
    config = Config()
    env = config.environment(target)
    heading(env, "doctor")
    out.print("  [green]ok[/] deploy/environments.yaml")
    values = env_files.load(target, env.parts.values(), config.secrets)
    out.print(f"  [green]ok[/] {env_files.show(env_files.path_for(target))}")
    for part in env.parts.values():
        count = len(env_files.variables(part, values))
        out.print(f"  [green]ok[/] {part.name} would start with {count} variables")
    would(dict.fromkeys(step for p in env.parts.values() for step in HOSTS[p.host].check(p)))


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


# ------------------------------------------------------------------ change the code, then deploy


@app.command(rich_help_panel=CHANGE)
def check(
    names: Annotated[
        list[str] | None, typer.Argument(metavar="[FOLDER]...", help="Check only these.")
    ] = None,
    everything: Annotated[bool, typer.Option("--all", help="Check every folder.")] = False,
    pr: Annotated[
        str, typer.Option("--pr", metavar="NUMBER", help="Check a pull request too.")
    ] = "",
) -> None:
    """Lint and test what this branch changed and whatever uses it. GitHub runs the same command."""
    if unknown := [name for name in names or [] if name not in repo.FOLDERS]:
        raise ConfigError(
            f'There is nothing called "{unknown[0]}".',
            hint=f"Choose from {', '.join(repo.FOLDERS)}.",
        )
    pull = github.pull_request(pr) if pr else None
    base = f"origin/{pull.base}" if pull else repo.MAIN
    repo.use_hooks()
    known = repo.comparable(base)
    if not known and not (everything or names):
        raise ConfigError(
            f"There is no {base} to compare with.", hint="Run git fetch, or use --all."
        )
    files = repo.changed(base) if known else []

    problems = checks.guides(_commands()) + checks.setting_names(Config())
    problems += checks.plans()
    problems += changelog.notes()[1] + checks.note(files)
    if known:
        problems += checks.credit(repo.run("git", "log", "--format=%B", f"{base}..HEAD"))
    if pull:
        problems += checks.pull_request(pull.title, pull.body)
    for text in problems:
        out.print(f"  [red]fix[/] {escape(text)}")
    if not problems:
        out.print("  [green]ok[/] guides, plans, setting names and changelog")

    everything = everything or "CHANGELOG.md" in files  # a release gets the full run
    chosen = names or (list(repo.FOLDERS) if everything else repo.affected(files))
    if not chosen:
        out.print("  nothing else to check: no code changed")
    if not checks.folders(chosen, _report) or problems:
        raise typer.Exit(1)


def _report(result: checks.Result) -> None:
    if result.failed:
        out.print(f"  [red]failed[/] {result.name}: {escape(result.failed)}")
        out.print(escape(result.output))
    elif not checks.steps(repo.ROOT / repo.FOLDERS[result.name].path):
        out.print(f"  [dim]empty[/] {result.name}")
    else:
        out.print(f"  [green]ok[/] {result.name} [dim]{result.seconds:.1f}s[/]")


def _commands() -> dict[str, set[str]]:
    """Every command and its options, for checking the guides."""
    group = typer.main.get_command(app)
    options = {
        name: {o for p in command.params for o in p.opts} | {"--help"}
        for name, command in group.commands.items()
    }
    for name in ("account", "world", "db"):
        for command in group.commands[name].commands.values():
            options[name] |= {o for p in command.params for o in p.opts}
    return options


@app.command(rich_help_panel=CHANGE)
def review(
    commit: Annotated[str, typer.Argument(help="A branch or commit.")] = "HEAD",
    skip: Annotated[bool, typer.Option("--skip", help="Let it through without one.")] = False,
    pushing: Annotated[bool, typer.Option("--pushing", help="Read the push from Git.")] = False,
) -> None:
    """Have a fresh agent review what a branch commits. Every push of code runs it."""
    if skip:
        reviews.remember(commit)
        out.print(f"  skipped {commit}: it won't be reviewed, but later changes will")
        return
    for end in reviews.pushed(sys.stdin) if pushing else [repo.run("git", "rev-parse", commit)]:
        try:
            _review(end)
        except ConfigError as error:
            skip_it = f"Only the user can decide to skip it: ./gb review --skip {end[:10]}"
            hint = f"{error.hint}\n{skip_it}" if error.hint else skip_it
            raise ConfigError(error.title, error.problems, hint) from None


def _review(end: str) -> None:
    start = reviews.waiting(end)
    if not start:
        out.print("  [green]ok[/] review: this already passed or was skipped")
        return
    files = reviews.files(start, end)
    if not files:
        out.print("  nothing to review: no code changed")
        return
    size = "1 file" if len(files) == 1 else f"{len(files)} files"
    out.print(f"  reviewing {size}, which can take a few minutes")
    found = reviews.ask(start, end)
    for item in sorted(found, key=lambda item: not item.blocks):
        mark = "[red]fix[/]" if item.blocks else "[dim]note[/]"
        out.print(f"  {mark} {escape(item.where)} {escape(item.problem)}")
    if any(item.blocks for item in found):
        raise ConfigError("The review found something to fix.")
    reviews.remember(end)
    out.print("  [green]ok[/] review")


@app.command(rich_help_panel=CHANGE)
def merge(
    pr: Annotated[str, typer.Argument(metavar="[NUMBER]", help="Default: this branch's.")] = "",
    fixes_main: Annotated[
        bool, typer.Option("--fixes-main", help="This is the fix for a failing main.")
    ] = False,
) -> None:
    """Merge a pull request, but only when it is green and main is too."""
    pull = github.pull_request(pr)
    if problems := github.why_not(pull, github.main_is_broken(), fixes_main):
        raise ConfigError(f"Pull request {pull.number} can't merge yet.", problems)
    github.merge(pull)
    out.print(f"  [green]merged[/] {escape(pull.title)}  {pull.url}")


@app.command(rich_help_panel=CHANGE)
def release(
    number: Annotated[
        str, typer.Option("--version", metavar="X.Y.Z", help="Choose the version yourself.")
    ] = "",
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show it without changing anything.")
    ] = False,
) -> None:
    """Turn the waiting changelog notes into a version, on a new release branch."""
    waiting, problems = changelog.notes()
    if problems:
        raise ConfigError("Some changelog notes need fixing first.", problems)
    kinds = {note.kind for note in waiting} - {changelog.INTERNAL}
    if not kinds:
        raise ConfigError("Nothing to release: no changelog notes are waiting.")
    file = repo.ROOT / "CHANGELOG.md"
    text = file.read_text()
    last = changelog.current(text)
    version = number or changelog.following(last, kinds)
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or _order(version) <= _order(last or "0.0.0"):
        raise ConfigError(
            f'"{version}" has to be a version after {last or "0.0.0"}, such as 2.0.0.'
        )

    tag = f"v{last}"  # before the first release there is no tag, so every part counts
    files = repo.changed(tag) if repo.comparable(tag) else []
    changed = repo.affected(files) if files else PARTS
    parts = [part for part in PARTS if part in changed]
    entry = changelog.entry(version, date.today(), waiting, parts)
    if dry_run:
        out.print(escape(entry), end="")
        return

    if repo.run("git", "status", "--porcelain"):
        raise ConfigError("There are uncommitted changes. A release starts from a clean main.")
    repo.run("git", "fetch", "--tags", "origin", "main")
    if repo.run("git", "rev-parse", "HEAD") != repo.run("git", "rev-parse", repo.MAIN):
        raise ConfigError(
            "A release starts from the latest main.", hint=f"Run git switch --detach {repo.MAIN}"
        )
    branch = f"release/{version}"
    repo.run("git", "switch", "--create", branch)
    file.write_text(changelog.insert(text, entry))
    repo.run("git", "rm", "--quiet", *(note.file for note in waiting))
    repo.run("git", "add", "CHANGELOG.md")
    repo.run("git", "commit", "--message", f"Release {version}")
    out.print(f"  [green]ready[/] {branch}. Its pull request makes {version} official")


def _order(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


@app.command(hidden=True)
def publish() -> None:
    """Tag the newest version if it has no tag yet. GitHub runs this once main is green."""
    newest = changelog.newest((repo.ROOT / "CHANGELOG.md").read_text())
    if not newest:
        out.print("  no version to publish yet")
        return
    version, notes = newest
    if github.released(version):
        out.print(f"  {version} is already published")
        return
    github.publish(version, notes, repo.run("git", "rev-parse", "HEAD"))
    out.print(f"  [green]published[/] {version}")


@app.command(hidden=True)
def message(file: Path) -> None:
    """Refuse a commit message that credits an AI. The commit-msg hook runs this."""
    if problems := checks.credit(file.read_text()):
        raise ConfigError("This commit message needs changing.", problems)


@app.command(rich_help_panel=CHANGE)
def lock_main() -> None:
    """Lock main on GitHub and set how pull requests merge. Once for each repository."""
    out.print(f'  [green]on[/] "{github.lock_main()}": only green pull requests can change it')


@app.command(rich_help_panel=CHANGE)
def gen() -> None:
    """Regenerate everything that comes from the protocol, such as the Python SDK."""
    out.print("[bold]gen[/]")
    would(["rebuild the schema from packages/protocol", "rebuild the models in packages/sdk"])
    stub()


@app.command(rich_help_panel=CHANGE)
def protocol() -> None:
    """Say whether the protocol changed since the last release, and whether it breaks anyone."""
    out.print("[bold]protocol[/]")
    would(
        [
            "compare packages/protocol with the last release",
            "answer unchanged, compatible or breaking",
            "fail if it is breaking and the version wasn't raised",
        ]
    )
    stub()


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
    chosen = ready(config, env, parts or [])
    names = ", ".join(part.name for part in chosen)
    confirm(env, f"deploy {names}", confirm_target)
    heading(env, f"deploy {names}")
    would(["check the versions fit together"])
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
    [chosen] = ready(config, env, [part])
    confirm(env, f"roll back {part}", confirm_target)
    heading(env, f"rollback {part}")
    would(["check the older version still fits the others", *HOSTS[chosen.host].rollback(chosen)])
    stub()


def _remote(env: Environment) -> None:
    if all(part.host == "docker" for part in env.parts.values()):
        raise ConfigError(
            f"{env.name} runs straight from this checkout, so there is nothing to deploy.",
            hint="Use ./gb up, or pick an environment with --target.",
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
    _operate(target, "db migrate", ["apply new migrations to both databases"], confirm_target)


@db.command("backup")
def db_backup(target: Target = "local") -> None:
    """Save a copy of both databases."""
    _operate(target, "db backup", ["save a copy of both databases"], reads=True)


@db.command("restore")
def db_restore(
    backup: str,
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Replace both databases with a backup. Always asks first."""
    steps = ["stop the world and API", f"replace both databases with {backup}", "start them again"]
    _operate(target, "db restore", steps, confirm_target, destructive=True)


@db.command("reset")
def db_reset(
    target: Target = "local",
    confirm_target: Confirm = None,
) -> None:
    """Delete all data and start again. Always asks first, and never runs on a protected one."""
    if Config().environment(target).protected:
        raise ConfigError(f"{target} is protected, so its data can't be reset.")
    steps = ["stop everything", "delete both databases", "migrate and create the first world"]
    _operate(target, "db reset", steps, confirm_target, destructive=True)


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
    try:
        app()
    except ConfigError as error:
        problem(error)
        sys.exit(1)
