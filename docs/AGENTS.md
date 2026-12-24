# Docs

A VitePress site for people and agents. `gb up docs` serves it at `localhost:5180`.

- One page for each subject, with a line in the sidebar in `.vitepress/config.mjs`. This file isn't published.
- Keep pages short: what it is, how to use it, then links. Say what isn't built yet.
- Don't copy what a file already says. Show it with a VitePress include, or link to it.
- The container sees only this folder. To include a file from elsewhere, mount that one file in
  `deploy/compose/local.yaml`, never a folder that holds secrets.
