---
name: plans
description: How this repository writes, uses and finishes plans. Use whenever plan mode is on, when the user wants to plan, design, scope or think through a piece of work, when work will take more than one pull request, and when you pick up, change or finish work that has a plan.
---

# Plans

A plan is one short file in `plans/`. It lets the next agent carry on without this conversation. For now Git
ignores plans, because the repository is public, so never commit one. In another worktree, read and write
them in the main checkout. Work that fits in one pull request with nothing to decide doesn't need one.

## Write one

1. Read `plans/` for work that overlaps, and the code it touches. Update a plan that already covers this
   instead of starting another.
2. **Grill it.** Use the `grilling` skill to settle the open choices with the user. Without that skill, ask
   one question at a time, each with the answer you recommend. Look up anything the code can tell you.
3. Save it as `plans/<date>-<feature>.md`, in the shape below, in a page or less. The date is the day you
   write it, as `YYYY-MM-DD`, and the feature is two or three words: `2026-12-24-jump-tolls.md`.
4. Show the user. It becomes `agreed` when they say so, and building starts after that.

**In plan mode** you can't save to `plans/` yet. Grill first, then present the plan in the same shape. The
user approving it makes it `agreed`, so save it to `plans/`, named as above, before you write any code.

```markdown
# Show tolls before a jump

Status: draft

**Goal:** what will be true when this is done, and for whom.
**Not included:** what someone might expect but won't get.

## Decisions

- What was chosen, and why.

## Steps

- [ ] One pull request's worth of work, and how to tell it's done

## Open questions

- Anything still waiting on the user.
```

The status is `draft`, `agreed` or `building`.

## Work from one

Follow its decisions. When the work shows one was wrong, ask the user, then change the plan. Tick each
step when its pull request is open.

## Finish one

In the pull request for the last step, put anything people still need to know into the guides or `docs`.
Then move the plan to `plans/done/` under the same name. Plans in there are history: they say what
was intended then, and the code and guides say what is true now.
