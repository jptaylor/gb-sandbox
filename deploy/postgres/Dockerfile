# Applies one part's migrations, or looks at its database. The build is given their folder, as `migrations`.
FROM node:26-slim
WORKDIR /app
COPY --chown=node package.json pnpm-lock.yaml ./
# package.json says which pnpm to use.
RUN npm install --global "$(node -p "require('./package.json').packageManager")"
RUN pnpm install --prod --frozen-lockfile
COPY --chown=node main.ts migrations.ts query.ts ./
COPY --chown=node --from=migrations *.sql ./migrations/
USER node
CMD ["node", "main.ts"]
