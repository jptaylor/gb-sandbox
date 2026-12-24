import { defineConfig } from "drizzle-kit";

export default defineConfig({
  dialect: "postgresql",
  schema: "./src/schema.ts",
  out: "./migrations",
  breakpoints: false, // markers for Drizzle's own runner, which we don't use
});
