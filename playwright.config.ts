import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
  },
  projects: [
    {
      name: "desktop-chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: "sh scripts/run-e2e-backend.sh",
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "pnpm --filter @b2b/admin-web dev --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173/admin/",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command:
        "pnpm --filter @b2b/supplier-web dev --host 127.0.0.1 --port 5174",
      url: "http://127.0.0.1:5174/supplier/",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command:
        "pnpm --filter @b2b/customer-web dev --host 127.0.0.1 --port 5175",
      url: "http://127.0.0.1:5175/customer/",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
