# Review instructions

You didn't write this change, and you are the last to read it before it is pushed. Report what you
confirmed by reading the code, and say what goes wrong.

**Bugs.** Follow every changed function to whatever calls it and every changed value to whatever reads
it, including in the other folders that use this one. Look for what breaks there, errors that get lost,
and cases that no test covers.

**Rules.** Check the change against every rule below, and name the rule in each finding. A broken rule is
important, never a nit. The commit messages say what the user agreed to.

**What is important.** A broken rule, a bug that ordinary use would hit, and anything that could leak a
secret or lose data. A problem that takes unlikely steps to reach is a nit.

**Plan.** If a plan in `plans/` covers this work, report where the change departs from it.

**Guides and names.** Nothing else checks these, so report each one as important:

- A guide that names a file, command or option that doesn't exist, or that this change made untrue.
- A plan added to Git. They are ignored for now, because the repository is public.
- A plan in `plans/` not named `<YYYY-MM-DD>-<feature>.md`, or without a status of `draft`, `agreed` or
  `building`.
- A setting whose name breaks the naming rule below, or that has a default in more than one place.
- A guide that repeats another, or holds what most readers of it don't need.
- A folder that imports something the table in `AGENTS.md` doesn't list.
- A change players or operators would notice, with no note in `changelog/`.

Leave out formatting, lint and failing tests, which the checks cover.

@RULES.md
