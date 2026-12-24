"""What gets reviewed before a push, and what doesn't."""

import json
import subprocess
from pathlib import Path

import pytest

from gb_admin import reviews
from gb_admin.environments import ConfigError


class Repo:
    """A repository whose origin/main is its first commit."""

    def __init__(self, root: Path):
        self.root = root
        self.git("init", "-q", "-b", "topic")
        self.start = self.commit("first", "cli/a.py")
        self.git("update-ref", "refs/remotes/origin/main", self.start)

    def git(self, *command: str) -> str:
        who = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        who += ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
        done = subprocess.run(
            ["git", *who, *command], cwd=self.root, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def commit(self, text: str, name: str = "cli/a.py") -> str:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", text)
        return self.git("rev-parse", "HEAD")


@pytest.fixture
def here(tmp_path: Path) -> Repo:
    return Repo(tmp_path)


def test_only_branches_are_reviewed() -> None:
    gone, a, b, c = "0" * 40, "a" * 40, "b" * 40, "c" * 40
    push = [
        f"refs/heads/topic {a} refs/heads/topic {b}\n",
        f"(delete) {gone} refs/heads/old {b}\n",
        f"refs/heads/topic {b} refs/tags/v1.0.0 {gone}\n",
        f"HEAD@{{2 days ago}} {c} refs/heads/hotfix {gone}\n",
    ]
    assert reviews.pushed(push) == [a, c]


def test_what_passed_is_not_reviewed_again(here: Repo) -> None:
    second = here.commit("second")
    assert reviews.waiting(second, here.root) == here.start
    reviews.remember(second, here.root)
    assert reviews.waiting(second, here.root) is None
    here.git("commit", "-q", "--amend", "-m", "Reworded")
    reworded = here.git("rev-parse", "HEAD")
    assert reviews.waiting(reworded, here.root) is None
    assert reviews.waiting(here.commit("third"), here.root) == reworded


def test_nothing_passes_for_want_of_main(here: Repo) -> None:
    second = here.commit("second")
    here.git("update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(ConfigError, match="no origin/main"):
        reviews.waiting(second, here.root)
    here.git("update-ref", "refs/remotes/origin/main", second)
    here.git("switch", "-q", "--orphan", "unrelated")
    with pytest.raises(ConfigError, match="no history"):
        reviews.waiting(here.commit("alone"), here.root)


def test_a_merge_is_reviewed_with_the_whole_branch(here: Repo) -> None:
    reviews.remember(here.commit("second"), here.root)
    here.git("switch", "-qc", "main", here.start)
    main = here.commit("theirs", "cli/b.py")
    here.git("update-ref", "refs/remotes/origin/main", main)
    here.git("switch", "-q", "topic")
    here.git("merge", "-q", "--no-edit", "main")
    assert reviews.waiting(here.git("rev-parse", "HEAD"), here.root) == main


def test_undoing_merged_work_is_reviewed(here: Repo) -> None:
    second = here.commit("second")
    reviews.remember(second, here.root)
    third = here.commit("third")
    here.git("update-ref", "refs/remotes/origin/main", third)
    assert reviews.waiting(here.commit("second"), here.root) == third


def test_guides_alone_are_not_reviewed(here: Repo) -> None:
    guides = here.commit("words", "RULES.md")
    assert reviews.files(here.start, guides, here.root) == []
    code = here.commit("code", "cli/b.py")
    assert reviews.files(here.start, code, here.root) == ["RULES.md", "cli/b.py"]


def test_the_reviewer_sees_only_what_is_committed(here: Repo) -> None:
    second = here.commit("second")
    (here.root / "cli/a.py").write_text("unfinished")
    (here.root / "secret.env").write_text("KEY=1")
    with reviews._copy(second, here.root) as folder:
        assert (folder / "cli/a.py").read_text() == "second"
        assert not (folder / "secret.env").exists()
    assert not folder.exists()
    assert len(here.git("worktree", "list").splitlines()) == 1


def test_only_a_finished_review_counts() -> None:
    found = {"file": "a.py", "line": 3, "problem": "Breaks", "blocks": True}

    def reply(finished: bool, *findings: object) -> str:
        return json.dumps({"finished": finished, "findings": findings})

    def output(result: object) -> str:
        return json.dumps({"result": result})

    assert reviews.read(output(reply(True, found))) == [reviews.Finding(**found)]
    loose = {**found, "line": None, "severity": "high"}
    assert reviews.read(output(reply(True, loose)))[0].where == "a.py"
    assert reviews.read(output(f"```json\n{reply(True)}\n```")) == []
    unclear = ("", "[]", output(None), output("Not logged in"), output("No problems found."))
    wrong = (reply(False), reply(True, "looks fine"), reply(True, {**found, "blocks": None}))
    no_list = '{"finished": true, "findings": {}}'
    for text in (*unclear, *map(output, wrong), output(no_list)):
        with pytest.raises(ConfigError, match="didn't finish"):
            reviews.read(text)
