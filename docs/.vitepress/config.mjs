export default {
  title: "Gradient Bang",
  description: "How to develop Gradient Bang and its agents",
  srcExclude: ["AGENTS.md"],
  cacheDir: "node_modules/.vitepress",
  themeConfig: {
    search: { provider: "local" },
    outline: [2, 3],
    sidebar: [
      {
        text: "Development",
        items: [
          { text: "Getting started", link: "/" },
          { text: "Databases", link: "/databases" },
        ],
      },
    ],
  },
}
