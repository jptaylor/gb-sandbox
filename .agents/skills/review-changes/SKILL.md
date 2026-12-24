---
name: review-changes
description: Reviews work in this repository against REVIEW.md. Use when the user asks for a review of their work, a branch, a commit or a pull request, however they word it ("review this", "check my work", "is this ready?"), and before every push.
---

# Review changes

Works with any coding agent. `REVIEW.md` says what to look for and what counts as important. This says how to
run it.

1. **Get fresh eyes.** If you wrote the change and can start another agent, give the review to a new one. Tell
   it to follow this skill and what to review, and nothing about why the code is right. Otherwise do it
   yourself, reading the code again instead of trusting what you remember.
2. **Pick what to review.** Use what the user named. Otherwise take everything since the branch left
   `origin/main`: commits, uncommitted edits and new files. Say which you reviewed.
3. **Read first.** `REVIEW.md`, `RULES.md`, the `AGENTS.md` of every folder in the change, and any plan in
   `plans/` that covers it.
4. **Review.** Read the whole diff, then the code around it and whatever uses it. Open the code behind each
   finding before you report it.
5. **Report.** Important findings first, then nits. For each: the file and line, what goes wrong and when, the
   fix, and the rule it breaks if there is one. If you found nothing, say so.

A review changes nothing. Fix findings only when the user asks, or when you are getting a branch ready to push.
