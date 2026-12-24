# Docs

A VitePress site for people and agents. `gb up docs` serves it at `localhost:5180`.

- One page for each subject, with a line in the sidebar in `.vitepress/config.mjs`. This file isn't published.
- Keep pages short: what it is, how to use it, then links. Say what isn't built yet.
- Don't copy what a file already says. Show it with a VitePress include, or link to it. A missing file or region gives
  no error, so look at the page.
- `generated/` is written from the code when you commit. Never edit it.
- Mark what can't be written yet with TODO.
- Clients are standalone. Show them only as a way in, such as in a diagram, and never document one here.
- The container sees only this folder and what the pages include. To include something else, mount just that in
  `deploy/compose/local.yaml`, and never a folder that holds secrets.
- Pages here reload as you edit. For changes to external includes, run `pnpm --dir docs build` and check
  the rendered page in `docs/.vitepress/dist/`.
