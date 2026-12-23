"""Pull requests, releases and repository rules. Uses the gh command and its sign-in."""

import json
from dataclasses import dataclass
from typing import Any

from gb_admin.environments import ConfigError
from gb_admin.repo import ROOT, run

CHECK = "checks"  # the job in .github/workflows/checks.yml that has to pass
FIELDS = "number,title,body,state,isDraft,baseRefName,headRefOid,mergeable,statusCheckRollup,url"


@dataclass(frozen=True)
class PullRequest:
    number: int
    title: str
    body: str
    base: str
    head: str
    url: str
    state: str
    draft: bool
    conflicts: bool
    checks: str  # passed, failed, running or missing


def _checks(rollup: list[dict[str, Any]]) -> str:
    runs = [run for run in rollup if run.get("name") == CHECK]
    if not runs:
        return "missing"
    latest = max(runs, key=lambda run: run.get("startedAt") or "")
    if latest["status"] != "COMPLETED":
        return "running"
    return "passed" if latest["conclusion"] == "SUCCESS" else "failed"


def pull_request(which: str = "") -> PullRequest:
    """One pull request, or this branch's own when no number is given."""
    found = json.loads(run("gh", "pr", "view", *([which] if which else []), "--json", FIELDS))
    return PullRequest(
        number=found["number"],
        title=found["title"],
        body=found["body"],
        base=found["baseRefName"],
        head=found["headRefOid"],
        url=found["url"],
        state=found["state"],
        draft=found["isDraft"],
        conflicts=found["mergeable"] == "CONFLICTING",
        checks=_checks(found["statusCheckRollup"]),
    )


def main_is_broken() -> bool:
    """Whether the last finished full run on main failed."""
    latest = ["--workflow", "checks.yml", "--branch", "main", "--status", "completed", "-L", "1"]
    runs = json.loads(run("gh", "run", "list", *latest, "--json", "conclusion"))
    return bool(runs) and runs[0]["conclusion"] == "failure"


def why_not(pull: PullRequest, broken: bool, fixes_main: bool) -> list[str]:
    """Everything that stops this pull request from merging."""
    problems = []
    if pull.state != "OPEN":
        problems.append(f"It is already {pull.state.lower()}")
    if pull.draft:
        problems.append("It is still a draft")
    if pull.base != "main":
        problems.append(f"It is stacked on {pull.base}. Merge that one first")
    if pull.conflicts:
        problems.append("It conflicts with main")
    if pull.checks != "passed":
        problems.append(
            {
                "failed": "Its checks failed",
                "running": "Its checks are still running",
                "missing": "Its checks haven't started",
            }[pull.checks]
        )
    if broken and not fixes_main:
        problems.append("main is failing. Only the fix can merge: add --fixes-main if this is it")
    return problems


def merge(pull: PullRequest) -> None:
    """An ordinary merge commit, so branches stacked on this one stay valid."""
    number = str(pull.number)
    run("gh", "pr", "merge", number, "--merge", "--match-head-commit", pull.head)


def released(version: str) -> bool:
    tags = run("git", "ls-remote", "--tags", "origin", f"refs/tags/v{version}")
    return bool(tags)


def publish(version: str, notes: str, commit: str) -> None:
    title = ["--title", version, "--notes", notes]
    run("gh", "release", "create", f"v{version}", "--target", commit, *title)


def lock_main() -> str:
    """Apply the merge settings and the lock on main. Safe to run again."""
    settings = {
        "allow_merge_commit": True,
        "allow_squash_merge": False,
        "allow_rebase_merge": False,
        "delete_branch_on_merge": True,
        "merge_commit_title": "PR_TITLE",
        "merge_commit_message": "BLANK",
    }
    values = {key: str(v).lower() if isinstance(v, bool) else v for key, v in settings.items()}
    fields = [part for key, value in values.items() for part in ("-F", f"{key}={value}")]
    run("gh", "api", "-X", "PATCH", "repos/{owner}/{repo}", *fields)
    file = ROOT / ".github" / "ruleset.json"
    name = json.loads(file.read_text())["name"]
    try:
        rules = json.loads(run("gh", "api", "repos/{owner}/{repo}/rulesets"))
    except ConfigError as error:
        raise ConfigError(
            "GitHub can't lock main on this repository.",
            error.problems,
            "A private repository needs GitHub Pro. A public one can do it for free.",
        ) from None
    old = next((rule["id"] for rule in rules if rule["name"] == name), None)
    where = f"repos/{{owner}}/{{repo}}/rulesets{f'/{old}' if old else ''}"
    run("gh", "api", "-X", "PUT" if old else "POST", where, "--input", str(file))
    return name
