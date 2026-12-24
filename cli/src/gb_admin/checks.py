"""What `./gb check` runs. GitHub runs the same command, so both give the same answer."""

import json
import os
import re
import subprocess
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from gb_admin.environments import Config, parts_in
from gb_admin.repo import FOLDERS, GUIDES, ROOT

TITLE = 72
ANSWERS = ("Docs", "AGENTS.md", "Glossary", "Review")
CREDIT = re.compile(
    r"co-authored-by:.*(claude|anthropic|codex|openai|copilot|cursor|gemini)|generated (with|by) "
    r"\W*(claude|codex|copilot|cursor|gemini)",
    re.I,
)


# ------------------------------------------------------------------ the whole repository


def guides(commands: dict[str, set[str]], root: Path = ROOT) -> list[str]:
    """Guides may only name files, commands and options that exist."""
    problems: list[str] = []
    skills = [str(p.relative_to(root)) for p in (root / ".agents/skills").glob("*/SKILL.md")]
    for name in (*GUIDES, "GLOSSARY.md", "RULES.md", "REVIEW.md", *skills):
        text = (root / name).read_text()
        for path in re.findall(r"\]\(([^)#:]+)\)", text):
            if not (root / name).parent.joinpath(path).exists():
                problems.append(f"{name} links to {path}, which doesn't exist")
        for path in re.findall(r"`([\w.-]+/[\w./-]*|[\w-]+\.(?:md|yaml|yml|json|toml))`", text):
            # A name such as origin/main isn't a path here, so only judge what starts like one.
            top = path.split("/")[0]
            if (root / top).exists() and not (root / path).exists():
                problems.append(f"{name} mentions {path}, which doesn't exist")
        blocks = re.findall(r"```bash\n(.*?)```", text, re.S)
        code = re.findall(r"`([^`\n]+)`", text) + "\n".join(blocks).split("\n")
        for line in code:
            used = re.match(r"(?:\./)?gb(?:-admin)? ([a-z-]+)([^#]*)", line.strip())
            if used and used[1] not in commands:
                problems.append(f"{name} uses the command {used[1]}, which doesn't exist")
            elif used:
                for option in set(re.findall(r"--[a-z-]+", used[2])) - commands[used[1]]:
                    problems.append(f"{name} uses {used[1]} {option}, which doesn't exist")
    return problems + table(root)


def table(root: Path = ROOT) -> list[str]:
    """The table in AGENTS.md must match the one the checks use."""
    row = re.compile(r"^\| `([^`]+)` \|.*\|([^|]*)\|$", re.M)
    shown = {
        path: set(re.findall(r"`(\w+)`", uses))
        for path, uses in row.findall((root / "AGENTS.md").read_text())
    }
    return [
        f"AGENTS.md and cli/src/gb_admin/repo.py disagree about what {folder.path} uses"
        for folder in FOLDERS.values()
        if shown.get(folder.path) != set(folder.uses)
    ]


def plans(root: Path = ROOT) -> list[str]:
    """A plan says where it stands, and moves to done/ once every step is ticked."""
    problems: list[str] = []
    for path in sorted((root / "plans").glob("*.md")):
        text = path.read_text()
        if not re.search(r"^Status: (draft|agreed|building)$", text, re.M):
            problems.append(f'plans/{path.name} needs "Status: draft", "agreed" or "building"')
        if "- [x]" in text and "- [ ]" not in text:
            problems.append(f"plans/{path.name} is finished, so move it to plans/done/")
    return problems


def setting_names(config: Config) -> list[str]:
    """A setting starts with its reader's name, or GB_ for the world server and shared ones."""
    problems: list[str] = []
    for group, settings in (config.data.get("defaults") or {}).items():
        readers = parts_in(group)
        alone = len(readers) == 1 and readers[0] != "world"
        start = f"{readers[0].upper()}_" if alone else "GB_"
        for name in settings or {}:
            if not name.startswith(start):
                problems.append(f"{name} is read by {', '.join(readers)}, so start it with {start}")
    return problems


def note(files: Iterable[str], root: Path = ROOT) -> list[str]:
    """Code needs a changelog note, and only a release writes to CHANGELOG.md."""
    files = list(files)
    notes = [root / f for f in files if f.startswith("changelog/") and f.endswith(".md")]
    if "CHANGELOG.md" in files:
        released = any(not path.exists() for path in notes)
        return [] if released else ["Put a note in changelog/ instead of editing CHANGELOG.md"]
    if any(needs_note(file) for file in files) and not any(path.exists() for path in notes):
        return ["This change needs a note in changelog/, named <branch>.<type>.md"]
    return []


def needs_note(file: str) -> bool:
    inside = file.startswith((*(f.path + "/" for f in FOLDERS.values()), "deploy/"))
    return inside and Path(file).name not in (*GUIDES, ".gitkeep")


def credit(text: str) -> list[str]:
    """Commits and pull requests never credit an AI."""
    return [f'Remove the AI credit: "{found[0]}"' for found in CREDIT.finditer(text)]


def pull_request(title: str, body: str) -> list[str]:
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    problems = credit(body)
    if len(title) > TITLE:
        problems.append(f"The title is {len(title)} characters. Keep it to {TITLE}")
    for name in ANSWERS:
        if not re.search(rf"^\*\*{re.escape(name)}:\*\* *\S", body, re.M):
            problems.append(f'The description needs a "**{name}:**" line that says what you did')
    return problems


# ------------------------------------------------------------------ one folder


@dataclass(frozen=True)
class Result:
    name: str
    seconds: float
    failed: str | None = None  # the command that failed
    output: str = ""


def steps(path: Path) -> list[list[str]]:
    """A folder's own checks, found from the files in it."""
    if (path / "pyproject.toml").exists():
        ruff = ["uv", "run", "--locked", "ruff"]
        found = [[*ruff, "check", "."], [*ruff, "format", "--check", "."]]
        if (path / "tests").is_dir():
            found.append(["uv", "run", "--locked", "pytest", "-q"])
        return found
    if (path / "package.json").exists():
        scripts = json.loads((path / "package.json").read_text()).get("scripts", {})
        wanted = [name for name in ("lint", "typecheck", "test") if name in scripts]
        return [["pnpm", "install", "--frozen-lockfile"], *(["pnpm", "run", s] for s in wanted)]
    return []


def one(name: str, root: Path = ROOT) -> Result:
    path = root / FOLDERS[name].path
    began = time.monotonic()
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    for command in steps(path):
        done = subprocess.run(
            command, cwd=path, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        if done.returncode:
            return Result(name, time.monotonic() - began, " ".join(command), done.stdout)
    return Result(name, time.monotonic() - began)


def folders(names: list[str], report: Callable[[Result], None]) -> bool:
    """Check folders side by side. True when all of them pass."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = []
        for result in pool.map(one, names):
            report(result)
            results.append(result)
    return not any(result.failed for result in results)
