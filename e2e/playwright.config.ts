/**
 * ST-01, ST-02 across the four supported browsers (NFR-15; specs/NUTRI-15.md AC-8, AC-9).
 *
 * Two servers are started for the run: the real API with only Gemini and USDA stubbed
 * (`server.py`), and the real production build of the SPA served statically. Edge ships the
 * Chromium engine and is covered by the chromium project (spec Scope, Out).
 */
import { defineConfig, devices } from "@playwright/test";

const API_PORT = process.env.E2E_API_PORT ?? "8011";
const WEB_PORT = process.env.E2E_WEB_PORT ?? "4174";
const DATABASE_URL =
  process.env.E2E_DATABASE_URL ??
  "postgresql+psycopg://test:test@localhost:5439/nutriai_e2e";

export default defineConfig({
  // SCREENSHOTS=before|after runs the screen recorder instead (specs/NUTRI-18.md AC-9).
  testDir: process.env.SCREENSHOTS ? "./screenshots" : "./tests",
  // The journeys share one database, so they run one at a time.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  reporter: [["list"]],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
  ],
  webServer: [
    {
      command: "uv run --project ../backend python server.py",
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: {
        DATABASE_URL,
        JWT_SECRET: "e2e-secret-e2e-secret-e2e-secret-0123",
        E2E_API_PORT: API_PORT,
        UPLOAD_DIR: "./.uploads",
        CORS_ORIGINS: `["http://127.0.0.1:${WEB_PORT}","http://localhost:${WEB_PORT}"]`,
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // VITE_API_URL is baked in at build time, so the SPA is built for this run.
      command: `npm --prefix ../frontend run build && npx --yes serve -s ../frontend/dist -l ${WEB_PORT}`,
      url: `http://127.0.0.1:${WEB_PORT}`,
      env: { VITE_API_URL: `http://127.0.0.1:${API_PORT}` },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
