export default {
  title: "Gradient Bang",
  description: "How to develop Gradient Bang and its agents",
  srcExclude: ["AGENTS.md", "generated/**"], // other pages include what is in generated
  cacheDir: "node_modules/.vitepress",
  vite: { optimizeDeps: { include: ["mermaid"] } }, // otherwise the first diagram reloads the page
  markdown: {
    config(md) {
      const fence = md.renderer.rules.fence;
      md.renderer.rules.fence = (tokens, index, ...rest) =>
        tokens[index].info.trim() === "mermaid"
          ? `<Mermaid code="${encodeURIComponent(tokens[index].content)}" />`
          : fence(tokens, index, ...rest);
    },
  },
  themeConfig: {
    search: { provider: "local" },
    outline: [2, 3],
    sidebar: [
      {
        text: "Development",
        items: [
          { text: "Getting started", link: "/" },
          { text: "Skills", link: "/skills" },
          {
            text: "Codebase overview",
            items: [
              { text: "Architecture", link: "/architecture" },
              { text: "Codebase structure", link: "/structure" },
            ],
          },
          { text: "Environments", link: "/environments" },
          { text: "Databases", link: "/databases" },
          { text: "Backups and recovery", link: "/recovery" },
          {
            text: "Deployment (TODO)",
            link: "/deployment",
            items: [
              { text: "Checklist", link: "/deployment/checklist" },
              { text: "Migrations", link: "/deployment/migrations" },
            ],
          },
          { text: "CLI reference", link: "/cli" },
        ],
      },
      {
        text: "Agents",
        items: [
          { text: "Voice", link: "/agents/voice" },
          { text: "Text", link: "/agents/text" },
          { text: "Tasks", link: "/agents/tasks" },
          { text: "Tools", link: "/agents/tools" },
        ],
      },
    ],
  },
}
