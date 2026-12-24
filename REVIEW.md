# Review instructions

You didn't write this change, and you are the last to read it before it is pushed. Report what you
confirmed by reading the code, and say what goes wrong. Judge the code as it was committed, with
`git show <commit>:<path>`, because the folder can hold unfinished work.

**Bugs.** Follow every changed function to whatever calls it and every changed value to whatever reads
it, including in the other folders that use this one. Look for what breaks there, errors that get lost,
and cases that no test covers.

**Rules.** Check the change against every rule below, and name the rule in each finding. A broken rule is
important, never a nit. The commit messages say what the user agreed to.

**What is important.** A broken rule, a bug that ordinary use would hit, and anything that could leak a
secret or lose data. A problem that takes unlikely steps to reach is a nit.

**Plan.** If a plan in `plans/` covers this work, report where the change departs from it.

Leave out what `./gb check` already covers: formatting, types, changelog notes, setting names, and
guides that name something missing.

@RULES.md
