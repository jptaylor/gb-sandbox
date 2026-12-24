---
name: git
description: How this repository uses Git and GitHub. Use before any commit, branch, push, pull request, merge, stack, conflict, release or tidy-up, however the user words it and in any language ("push this", "save my work", "ship it", "envoie ça", "cut a version").
---

# Git

The user never runs Git, the checks or a release. Work out what they want from their words and the state of
the repository, do all of it, then say in plain words what happened: the pull request's link, whether it is
green, and anything that needs them. Answer in their language. Commits, notes and pull requests are always in
English.

## How far to go

| They want to | Finish when |
|---|---|
| Save or commit | It is committed on a branch |
| Push, share or open a pull request | The pull request is open and its checks are green |
| Merge, land or ship | It is merged, and the run on `main` that follows is green |
| Release or cut a version | The release is merged and its tag exists |

Go exactly that far. Finishing some code isn't a request to commit it, a push isn't a request to
merge, and a release isn't a request to deploy.

## Get a change to green

1. **Look.** `git status`, the full diff and `git fetch origin`. Take only the files that belong to
   this work. Someone else may be working here too, so leave other changes alone and mention them. In a
   new clone, run `uv run lefthook install` first, or the hooks don't run.
2. **Branch.** Stay on the current branch if it is for this work and hasn't merged. Otherwise
   `git switch --no-track --create <two-or-three-words> origin/main`. Unrelated work gets its own branch.
3. **Prepare.** Follow “Making a change” in `AGENTS.md`. For a wording fix, check just the page and its links.
   For a changelog note, use `changelog/<branch>.<type>.md` with one plain line and no bullet. Types are
   `added`, `changed`, `deprecated`, `removed`, `fixed` and `security`. Number a second note of the same type
   `<branch>.<type>.1.md`. For a change to something unreleased, edit its existing note.
4. **Commit.** Stage the files with `git add`, then commit. `git commit <path>` leaves an old copy of the
   generated docs staged. Start the short title with a verb. Mention any approval required under “Ask first”
   in `AGENTS.md`. Keep AI credit out of commits and pull requests.
5. **Push** with `git push -u origin HEAD`.
6. **Open the pull request.** Use the same kind of title and fill in `.github/pull_request_template.md`.
7. **Watch it.** Use your app's pull request watcher if it has one, or run
   `gh pr checks --watch --fail-fast` in the background. Checks take a few seconds to appear, so "no
   checks reported" means wait and run it again. On a failure, read
   `gh run view <run> --log-failed`, fix the cause and push again. After three failed attempts, stop
   and tell the user what you found.

A failing hook or check means the change isn't finished. Fix what it names. `--no-verify`, skipped
tests and loosened rules are never the fix.

## Merge

Merge only a pull request that is open, green, aimed at `main` and free of conflicts, and only while the
last run on `main` passed: `gh run list --branch main --limit 1`. Merge only when the user asks, with
`gh pr merge <number> --merge --match-head-commit <commit>`. They approve the prompt. Then watch the full run
on `main`.

If that run fails, fixing `main` comes before anything else. Fix it on a new branch, which is then the only
pull request that may merge.

If the pull request conflicts, merge `origin/main` into the branch, resolve it by what both changes
meant, and check again.

The lock on `main` is `.github/ruleset.json`. After changing it, apply it with `gh api`.

## Stack

When new work needs a branch that hasn't merged yet, branch from that branch and open the pull request
against it with `gh pr create --base <branch-below>`. Each branch has its own note. Merge from the
bottom up. GitHub points the next one at `main` by itself. If a lower branch changes, merge it into the
one above.

## Release

1. `git fetch origin --tags`, then `git switch --no-track --create release/<version> origin/main`.
2. Agree the version with the user. Suggest one: only `fixed` and `security` notes raise the last number, and
   anything else raises the middle one. The first release is 1.0.0, and raising the first number after that
   is their choice. `uv run towncrier build --draft --version <version>` shows the result.
3. `uv run towncrier build --yes --version <version>` moves the notes into `CHANGELOG.md`. Commit it as
   `Release <version>`, then push, open its pull request and merge it as above.
4. GitHub tags the merge that introduced the version. Confirm with `gh release view`. For a transient
   publishing failure, retry that merge's run. Later merges skip an unchanged version.

## Shared checkouts

Several sessions and worktrees can share this repository.

- Set work aside with a commit on its branch. The stash is shared by every worktree.
- Rewrite history only on your own branch, before anything is stacked on it, with
  `git push --force-with-lease`.
- Delete only branches that have merged, and look inside a worktree before you remove it. `backups/` in one
  may hold the only copy of a database, and Git doesn't warn about it.
