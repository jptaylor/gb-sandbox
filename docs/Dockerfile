# Serves the docs while you work on them. deploy/compose/local.yaml mounts the pages at /site/docs.
FROM node:26-slim
WORKDIR /site
COPY package.json pnpm-lock.yaml ./
# package.json says which pnpm to use.
RUN npm install --global "$(node -p "require('./package.json').packageManager")"
RUN pnpm install --frozen-lockfile
