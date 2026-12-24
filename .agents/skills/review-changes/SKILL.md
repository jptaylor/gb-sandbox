---
name: review-changes
description: Reviews work in this repository. Use when the user asks for a review of their work, a branch, a commit or a pull request, however they word it ("review this", "check my work", "is this ready?").
---

# Review changes

Review only when asked. Report findings without opening a pull request or making edits unless requested.

## Set up

1. **Get fresh eyes.** If you wrote the change and can start another agent, give it the review. Tell it to follow
   this skill, what to review and what the work was asked to do. Don't tell it why the code is right.
2. **Pin what to review.** Use what the user named. Otherwise take everything since the branch left
   `origin/main`: commits, uncommitted edits and new files. Check that the starting point exists and the diff
   isn't empty. Say what you reviewed.
3. **Read** the root and applicable folder guides. Find the request in the user's words, a plan, the pull
   request or the commits.

## Review in three passes

Keep them apart, so that doing well on one can't hide a problem on another. Read the whole diff, then the code
around it. Open the code behind each finding before you report it.

**1. Does it work?** Follow every changed function to whatever calls it, and every changed value to whatever reads
it, in other folders too. Look for what breaks there, errors that get lost, odd input, and cases no test covers.

**2. Is it what was asked for?** Look for anything missing or half done, anything nobody asked for, and anything
that looks done but works differently. Quote the line it departs from. Skip this if you can't find what was
asked, and say so.

**3. Does it follow our rules?** Check the applicable guides and required approvals. Look for mistakes
the checks miss, such as a game rule in a prompt, a deadline kept only in memory, a forbidden import,
an obsolete guide or a missing changelog note.

Flag needless duplication, pass-through layers and speculative flexibility as nits unless they break a rule.

Leave out formatting, lint and failing tests, which the checks cover.

## Report

One list for each pass, important findings first. For each finding: the file and line, what goes wrong and when,
the smallest fix, and the rule it breaks if there is one. If a pass found nothing, say so.

**Important** means a broken rule, a bug that ordinary use would hit, something asked for that is missing, or
anything that could leak a secret or lose data. Everything else is a nit.
