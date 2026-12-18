import { execFileSync } from "node:child_process";

export default function teardown() {
  if (process.env.E2E_PROVISION_LOCAL === "true" && process.env.E2E_USERNAME) {
    execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.e2e_setup"], {
      input: JSON.stringify({ username: process.env.E2E_USERNAME, cleanup: true }), stdio: ["pipe", "pipe", "pipe"],
    });
  }
}
