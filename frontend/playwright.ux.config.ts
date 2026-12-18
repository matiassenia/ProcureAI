import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./ux-tests",
  workers: 1,
  use: { baseURL: "http://127.0.0.1:5190", trace: "off" },
  webServer: {
    command: "npm run dev -- --port 5190 --strictPort",
    url: "http://127.0.0.1:5190",
    reuseExistingServer: false,
    env: { API_PROXY_TARGET: process.env.UX_API_TARGET ?? "http://127.0.0.1:5181" },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
