import { test as base, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
export { expect };
export type { Page } from "@playwright/test";
export const test = base.extend({
  page: async ({ page }, use) => {
    const local = process.env.E2E_PROVISION_LOCAL === "true";
    const username = local ? `e2e-${randomUUID()}` : process.env.E2E_USERNAME!;
    const password = local ? randomBytes(32).toString("base64url") : process.env.E2E_PASSWORD!;
    const provision = (data: object) => execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.e2e_setup"], {
      input: JSON.stringify(data), stdio: ["pipe", "pipe", "pipe"],
    });
    if (local) provision({ username, password });
    try {
      const response = await page.request.post("/api/v1/auth/login", { data: { username, password } });
      expect(response.ok()).toBeTruthy();
      const { csrf_token } = await response.json();
      await page.context().setExtraHTTPHeaders({ "X-CSRF-Token": csrf_token });
      await use(page);
    } finally {
      if (local) provision({ username, cleanup: true });
    }
  },
});
