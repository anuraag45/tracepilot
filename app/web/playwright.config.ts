import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 45_000,
  use: {
    baseURL: process.env.TRACEPILOT_WEB_URL ?? "http://localhost:3000",
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    viewport: { width: 1440, height: 1000 },
    deviceScaleFactor: 1,
  },
});
