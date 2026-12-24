"""Reviews a change before it is pushed. `REVIEW.md` says what the reviewer looks for."""

import json
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gb_admin.environments import ConfigError
from gb_admin.repo import MAIN, ROOT, affected, run

DEPTH = "high"
MINUTES = 9  # agents often stop a command after ten
OLDEST = (2, 1, 333)  # the first Claude Code whose reviews follow REVIEW.md

# Claude's own --json-schema option makes the review stop before it reports, so this asks in words.
PROMPT = """Run the code-review skill with these arguments: DEPTH START..END

Then reply with every finding it gave, as JSON and nothing else:
{"finished": true, "findings": [{"file": "a/b.py", "line": 12, "problem": "...", "blocks": true}]}

- finished: false if the review didn't run to its end.
- line: null if it has none.
- problem: what goes wrong, when, and the fix, in a few plain sentences. Name any broken rule.
- blocks: false only if the review calls it a nit or pre-existing."""


@dataclass(frozen=True)
class Finding:
    file: str
    line: int | None
    problem: str
    blocks: bool

    @property
    def where(self) -> str:
        return f"{self.file}:{self.line}" if self.line else self.file


def ask(start: str, end: str, root: Path = ROOT) -> list[Finding]:
    """Have Claude review these commits. To use another reviewer, change this function."""
    version = re.findall(r"\d+", run("claude", "--version"))
    if tuple(map(int, version[:3])) < OLDEST:
        title = "This Claude Code is too old to review by our rules."
        raise ConfigError(title, hint="Run: claude update")
    prompt = PROMPT.replace("DEPTH START..END", f"{DEPTH} {start}..{end}")
    command = ["claude", "-p", prompt, "--output-format", "json"]
    # Anything that would need permission is refused, so it can only read the copy it is given.
    command += ["--permission-mode", "dontAsk", "--allowedTools", "Skill"]
    # No settings are loaded, so neither the branch under review nor someone's own Claude can change
    # the reviewer. The sign-in comes from `claude auth login` or the environment.
    command += ["--setting-sources", "", "--strict-mcp-config", "--no-session-persistence"]
    # Git points a hook at this checkout. Claude's desktop app asks for findings in another form.
    ours = ("GIT_", "CLAUDE_CODE_REPORT_FINDINGS")
    env = {name: value for name, value in os.environ.items() if not name.startswith(ours)}
    with _copy(end, root) as folder:
        try:
            done = subprocess.run(
                command,
                cwd=folder,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=MINUTES * 60,
            )
        except subprocess.TimeoutExpired:
            raise ConfigError(f"The review took over {MINUTES} minutes.") from None
    return read(done.stdout, done.stderr)


@contextmanager
def _copy(commit: str, root: Path) -> Iterator[Path]:
    """The commit in a folder of its own, without secrets files or unfinished work."""
    with tempfile.TemporaryDirectory() as parent:
        folder = Path(parent) / "review"
        run("git", "worktree", "add", "--quiet", "--detach", str(folder), commit, cwd=root)
        try:
            yield folder
        finally:
            run("git", "worktree", "remove", "--force", str(folder), cwd=root)


def read(output: str, errors: str = "") -> list[Finding]:
    """The reviewer's findings. Anything but a clear answer counts as no review."""
    said = errors or output
    try:
        said = json.loads(output)["result"]
        answer = json.loads(said[said.index("{") : said.rindex("}") + 1])
        listed = answer["findings"]
        if answer["finished"] is not True or not isinstance(listed, list):
            raise ValueError
        return [_finding(found) for found in listed]
    except (ValueError, KeyError, TypeError, AttributeError):
        lines = str(said).strip().splitlines()[-5:]
        raise ConfigError("The review didn't finish.", lines) from None


def _finding(found: dict[str, Any]) -> Finding:
    finding = Finding(found["file"], found.get("line"), found["problem"], found["blocks"])
    if not (type(finding.blocks) is bool and finding.file and type(finding.problem) is str):
        raise ValueError
    return finding


def pushed(lines: Iterable[str]) -> list[str]:
    """The commits a push puts on branches, from what Git tells its hook."""
    found = []
    for line in lines:
        _, commit, target, _ = line.rsplit(maxsplit=3)
        if commit.strip("0") and target.startswith("refs/heads/"):  # zeros delete a branch
            found.append(commit)
    return list(dict.fromkeys(found))


def waiting(commit: str, root: Path = ROOT) -> str | None:
    """Where the work nobody has reviewed starts, or None when all of it has passed."""
    passed = set(_record(root).read_text().splitlines()) if _record(root).exists() else set()
    base = _base(commit, root)
    if f"{base} {_tree(commit, root)}" in passed:
        return None
    if not run("git", "branch", "--remotes", "--list", MAIN, cwd=root):
        raise ConfigError(f"There is no {MAIN} to compare with.", hint="Run: git fetch origin main")
    if not base:
        raise ConfigError(f"This shares no history with {MAIN}, so there is no change to review.")
    history = ["git", "log", "--first-parent", "--format=%H %T %P", f"{base}..{commit}"]
    for line in run(*history, cwd=root).splitlines():
        sha, tree, *parents = line.split()
        if f"{base} {tree}" in passed:
            return sha
        if len(parents) > 1:
            break  # a merge can break what passed before it, so look at the whole branch again
    return base


def files(start: str, end: str, root: Path = ROOT) -> list[str]:
    """What changed, or nothing when it was only guides."""
    names = run("git", "diff", "--name-only", "--no-renames", "-z", start, end, cwd=root)
    found = [name for name in names.split("\0") if name]
    return found if affected(found) else []


def remember(commit: str, root: Path = ROOT) -> None:
    """Record what passed by its content and where it left main. Rewording a commit doesn't have it
    reviewed again, but going back to old code on top of newer work does."""
    with _record(root).open("a") as file:
        file.write(f"{_base(commit, root)} {_tree(commit, root)}\n")


def _base(commit: str, root: Path) -> str:
    try:
        return run("git", "merge-base", MAIN, commit, cwd=root)
    except ConfigError:
        return ""


def _tree(commit: str, root: Path) -> str:
    return run("git", "rev-parse", f"{commit}^{{tree}}", cwd=root)


def _record(root: Path) -> Path:
    folder = run("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)
    return Path(folder) / "gb-reviewed"
