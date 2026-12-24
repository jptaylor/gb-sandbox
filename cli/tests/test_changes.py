"""The rules the Git workflow relies on."""

from datetime import date
from pathlib import Path

import pytest

from gb_admin import changelog, checks, github, repo
from gb_admin.main import _commands


def write(root: Path, name: str, text: str = "- Something\n") -> str:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return name


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        ("clients/tui/src/app.py", ["tui"]),
        ("agents/shared/tools.py", ["voice", "text", "task", "shared"]),
        ("agents/voice/prompts/greeting.md", ["voice"]),
        ("agents/voice/AGENTS.md", []),
        ("GLOSSARY.md", []),
        ("deploy/environments.yaml", ["cli"]),
        (".github/workflows/checks.yml", list(repo.FOLDERS)),
    ],
)
def test_a_change_reaches_whatever_uses_it(file: str, expected: list[str]) -> None:
    assert repo.affected([file]) == expected


def test_the_protocol_reaches_everything_but_the_api() -> None:
    assert set(repo.FOLDERS) - set(repo.affected(["packages/protocol/ids.ts"])) == {"api"}


def test_every_folder_is_real_and_uses_real_ones() -> None:
    for folder in repo.FOLDERS.values():
        assert (repo.ROOT / folder.path).is_dir()
        assert set(folder.uses) <= set(repo.FOLDERS)


def test_guides_match_the_repository() -> None:
    assert checks.guides(_commands()) == []


def test_plans_say_where_they_stand(tmp_path: Path) -> None:
    write(tmp_path, "plans/tolls.md", "# Tolls\n\nStatus: building\n\n- [x] One\n- [ ] Two\n")
    write(tmp_path, "plans/done/old.md", "# Old\n")
    assert checks.plans(tmp_path) == []
    write(tmp_path, "plans/vague.md", "# Vague\n")
    write(tmp_path, "plans/finished.md", "# Finished\n\nStatus: building\n\n- [x] One\n")
    assert len(checks.plans(tmp_path)) == 2


def test_notes_must_be_named_and_short(tmp_path: Path) -> None:
    write(tmp_path, "changelog/toll.added.md", "- Show the toll\n- Show who set it\n")
    write(tmp_path, "changelog/toll.feature.md")
    write(tmp_path, "changelog/plain.fixed.md", "No bullet\n")
    write(tmp_path, "changelog/long.fixed.md", "- " + "x" * changelog.LONGEST)
    found, problems = changelog.notes(tmp_path)
    assert [note.lines for note in found] == [("- Show the toll", "- Show who set it")]
    assert len(problems) == 3


def test_code_needs_a_note(tmp_path: Path) -> None:
    code = "server/world/src/a.ts"
    assert checks.note([code], tmp_path)
    assert not checks.note(["GLOSSARY.md", "server/world/AGENTS.md"], tmp_path)
    assert not checks.note([code, write(tmp_path, "changelog/a.internal.md")], tmp_path)


def test_only_a_release_edits_the_changelog(tmp_path: Path) -> None:
    kept = write(tmp_path, "changelog/a.added.md")
    assert checks.note(["CHANGELOG.md", kept], tmp_path)
    assert not checks.note(["CHANGELOG.md", "changelog/gone.added.md"], tmp_path)


@pytest.mark.parametrize(
    ("kinds", "expected"),
    [({"fixed", "security"}, "0.1.8"), ({"fixed", "added"}, "0.2.0"), ({"removed"}, "0.2.0")],
)
def test_the_notes_pick_the_version(kinds: set[str], expected: str) -> None:
    assert changelog.following("0.1.7", kinds) == expected


def test_the_first_version_is_one() -> None:
    text = (repo.ROOT / "CHANGELOG.md").read_text()
    empty = text[: match.start()] if (match := changelog.VERSION.search(text)) else text
    assert changelog.newest(empty) is None
    assert changelog.following(changelog.current(empty), {"fixed"}) == "1.0.0"
    first = changelog.insert(empty, changelog.entry("1.0.0", date(2027, 1, 2), [], []))
    assert changelog.current(first) == "1.0.0"
    assert changelog.following("1.0.0", {"fixed"}) == "1.0.1"
    assert changelog.following("1.0.1", {"added"}) == "1.1.0"


def test_a_release_goes_above_the_last_one() -> None:
    old = "# Changelog\n\n## Unreleased\n\nWaiting.\n\n## [0.1.7] - 2026-12-23\n\nOld.\n"
    notes = [
        changelog.Note("a", "fixed", ("- One",)),
        changelog.Note("b", "added", ("- Two",)),
        changelog.Note("c", "internal", ("- Hidden",)),
    ]
    new = changelog.insert(old, changelog.entry("0.2.0", date(2027, 1, 2), notes, ["world"]))
    assert changelog.newest(new) == (
        "0.2.0",
        "Parts: world\n\n### Added\n\n- Two\n\n### Fixed\n\n- One",
    )
    assert new.index("Unreleased") < new.index("0.2.0") < new.index("0.1.7")
    assert new.endswith("Old.\n")


@pytest.mark.parametrize(
    "text",
    [
        "Co-Authored-By: Claude Opus <noreply@anthropic.com>",
        "🤖 Generated with [Claude Code](https://claude.com/claude-code)",
    ],
)
def test_ai_credit_is_refused(text: str) -> None:
    assert checks.credit(f"Show the toll\n\n{text}")


def test_people_can_share_credit() -> None:
    assert not checks.credit("Generate the map\n\nCo-Authored-By: Sam <sam@example.com>")


def test_a_pull_request_answers_for_the_guides() -> None:
    template = (repo.ROOT / ".github/pull_request_template.md").read_text()
    assert len(checks.pull_request("Show the toll", template)) == len(checks.ANSWERS)
    done = "Why.\n\n" + "".join(f"**{name}:** Done\n" for name in checks.ANSWERS)
    assert not checks.pull_request("Show the toll", done)
    assert checks.pull_request("x" * 73, done)


def pull(**changes: object) -> github.PullRequest:
    values = dict(number=1, title="", body="", base="main", head="a", url="", state="OPEN")
    values |= dict(draft=False, conflicts=False, checks="passed")
    return github.PullRequest(**(values | changes))  # type: ignore[arg-type]


def test_only_green_pull_requests_merge() -> None:
    assert github.why_not(pull(), broken=False, fixes_main=False) == []
    for change in (
        {"checks": "failed"},
        {"checks": "running"},
        {"checks": "missing"},
        {"base": "toll"},
        {"draft": True},
        {"conflicts": True},
        {"state": "MERGED"},
    ):
        assert len(github.why_not(pull(**change), broken=False, fixes_main=False)) == 1


def test_a_failing_main_only_takes_its_fix() -> None:
    assert github.why_not(pull(), broken=True, fixes_main=False)
    assert not github.why_not(pull(), broken=True, fixes_main=True)
    assert github.why_not(pull(checks="failed"), broken=True, fixes_main=True)
