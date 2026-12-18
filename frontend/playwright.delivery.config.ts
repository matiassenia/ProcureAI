import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./delivery-tests",
  workers: 1,
  timeout: 120000,
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:5180", trace: "off", screenshot: "off", video: "off" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
