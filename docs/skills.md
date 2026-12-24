<script setup>
import { data as skills } from "./skills.data.js";
</script>

# Skills

A skill is a set of steps that a coding agent follows for one kind of work. You don't need to name one. Ask for what
you want, and the agent picks it.

<table>
  <thead><tr><th>Skill</th><th>What it does</th><th>When it's used</th></tr></thead>
  <tbody>
    <tr v-for="skill in skills" :key="skill.name">
      <td><code>{{ skill.name }}</code></td><td>{{ skill.does }}</td><td>{{ skill.when }}</td>
    </tr>
  </tbody>
</table>

## How they fit together

1. **Plan.** Work that needs decisions, or more than one pull request, starts with a plan you agree to.
2. **Build.** The agent follows the plan and `RULES.md`.
3. **Review.** Before every push, an agent that didn't write the change reviews it.
4. **Ship.** The agent opens the pull request and watches its checks. It merges only when you ask.

## Add or change one

Skills live in `.agents/skills/<name>/SKILL.md`. Start its `description` with one sentence on what it does, then say
when to use it. This page reads that line.
