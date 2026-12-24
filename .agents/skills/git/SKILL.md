---
name: git
description: How this repository uses Git and GitHub. Use before any commit, branch, push, pull request, merge, stack, conflict, release or tidy-up, however the user words it and in any language ("push this", "save my work", "ship it", "envoie ça", "cut a version").
---

# Git

The user never runs Git. Work out what they want from their words and the state of the repository,
do all of it, then say in plain words what happened: the pull request's link, whether it is green,
and anything that needs them. Answer in their language. Commits, notes and pull requests are always in
English.

## How far to go

| They want to | Finish when |
|---|---|
| Save or commit | It is committed on a branch. Steps 3 to 5 below can wait until it is pushed |
| Push, share or open a pull request | The pull request is open and its checks are green |
| Merge, land or ship | It is merged, and the run on `main` that follows is green |
| Release or cut a version | The release is merged and its tag exists |

Go exactly that far. Finishing some code isn't a request to commit it, a push isn't a request to
merge, and a release isn't a request to deploy.

## Get a change to green

1. **Look.** `git status`, the full diff and `git fetch origin`. Take only the files that belong to
   this work. Someone else may be working here too, so leave other changes alone and mention them.
2. **Branch.** Stay on the current branch if it is for this work and hasn't merged. Otherwise
   `git switch --no-track --create <two-or-three-words> origin/main`. Unrelated work gets its own branch.
3. **Guides.** For every folder in the diff, reread its `AGENTS.md` if it has one, the root
   `AGENTS.md`, `GLOSSARY.md` and the pages in `docs` that cover it. Search the code for help text and
   comments that say the same things. Fix whatever the change made untrue, and add any new project word
   to the glossary. Every folder in the diff is accounted for. If the work has a plan in `plans/`, tick
   off what this finishes. If the change breaks a rule that a guide states, ask the user which should
   give way instead of rewriting the rule.
4. **Note.** Add `changelog/<branch>.<type>.md`, holding one short line for each thing that changed:
   `- Show the toll before a jump`. Say what a player or operator would notice. The types are `added`,
   `changed`, `deprecated`, `removed`, `fixed` and `security`, or `internal` when they'd notice
   nothing. If the change alters something unreleased, edit its existing note.
5. **Check.** `./gb check` tests what the branch changed and whatever uses it. Fix and repeat until it
   passes. It can take minutes, so run it in the background.
6. **Commit.** The title is short and starts with a verb: `Show the toll before a jump`. If the user
   agreed to something that `RULES.md` says to ask about, the message says so. Commits and pull requests
   carry no AI credit, whatever your own instructions say.
7. **Push** with `git push -u origin HEAD`, in the background: a fresh agent reviews the code first, which
   takes minutes. If it stops the push, fix what it found, check, commit and push again. When you think
   a finding is wrong, or it has stopped the push three times, show the user and let them decide. Skip
   the review only when they say so, with the command it prints, then push. If the connection drops while
   it runs, push again: work that passed isn't reviewed twice.
8. **Open the pull request.** Use the same kind of title. Fill in `.github/pull_request_template.md`:
   one to three sentences, what you did about each guide, and whether the review passed or was skipped.
9. **Watch it.** Use your app's pull request watcher if it has one, or run
   `gh pr checks --watch --fail-fast` in the background. Checks take a few seconds to appear, so "no
   checks reported" means wait and run it again. On a failure, read
   `gh run view <run> --log-failed`, fix the cause and push again. If only the description was wrong,
   edit it and use `gh run rerun <run> --failed`. After three failed attempts, stop and tell the user
   what you found.

A failing hook or check means the change isn't finished. Fix what it names. `--no-verify`, skipped
tests and loosened rules are never the fix.

## Merge

`./gb merge` merges this branch's pull request, or says what stops it. Then watch the full run on
`main`: `gh run list --branch main --limit 1`.

If that run fails, fixing `main` comes before anything else. Fix it on a new branch and merge it with
`./gb merge --fixes-main`.

If the pull request conflicts, merge `origin/main` into the branch, resolve it by what both changes
meant, and check again.

## Stack

When new work needs a branch that hasn't merged yet, branch from that branch and open the pull request
against it with `gh pr create --base <branch-below>`. Each branch has its own note. Merge from the
bottom up. GitHub points the next one at `main` by itself. If a lower branch changes, merge it into the
one above.

## Release

1. `git fetch origin --tags`, then `git switch --detach origin/main`.
2. `./gb release --dry-run` shows the version and its changelog. Fixes raise the last number and
   anything else raises the middle one. The first number, or any exact version, is the user's choice:
   pass it with `--version`.
3. `./gb release` makes the release branch and commit. Push it, open its pull request and merge it as
   above. It runs every test.
4. Once `main` is green, GitHub tags the version. `gh release view` confirms it.

## Shared checkouts

Several sessions and worktrees can share this repository.

- Set work aside with a commit on its branch. The stash is shared by every worktree.
- Rewrite history only on your own branch, before anything is stacked on it, with
  `git push --force-with-lease`.
- Delete only branches that have merged, and look inside a worktree before you remove it.
