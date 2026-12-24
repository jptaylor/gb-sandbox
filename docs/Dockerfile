# Serves the docs while you work on them. deploy/compose/local.yaml mounts the pages at /site/docs.
FROM node:26-slim
RUN npm install --global pnpm@10.14.0
WORKDIR /site
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
CMD ["node_modules/.bin/vitepress", "dev", "docs", "--host", "0.0.0.0", "--port", "5180"]
