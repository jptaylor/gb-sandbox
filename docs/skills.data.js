// Reads each skill's name and what it does, so the Skills page never goes out of date.
import fs from "node:fs";
import path from "node:path";

export default {
  watch: ["../.agents/skills/*/SKILL.md"],
  load(files) {
    return files.sort().map((file) => {
      const text = fs.readFileSync(file, "utf-8");
      const description = text.match(/^description: (.*)$/m)[1];
      const split = description.indexOf(". ") + 1;
      return {
        name: path.basename(path.dirname(file)),
        does: description.slice(0, split),
        when: description.slice(split + 1),
      };
    });
  },
};
