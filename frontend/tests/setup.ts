import { execFileSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";

export default function setup() {
  if (process.env.E2E_PROVISION_LOCAL !== "true") {
    if (!process.env.E2E_USERNAME || !process.env.E2E_PASSWORD) throw new Error("Defina credenciales E2E explícitas o E2E_PROVISION_LOCAL=true para Compose local.");
    return;
  }
  const host = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173").hostname;
  if (!["127.0.0.1", "localhost"].includes(host)) throw new Error("Provisionamiento limitado a loopback");
  process.env.E2E_USERNAME = `e2e-${randomUUID()}`;
  process.env.E2E_PASSWORD = randomBytes(32).toString("base64url");
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.e2e_setup"], {
    input: JSON.stringify({ username: process.env.E2E_USERNAME, password: process.env.E2E_PASSWORD }), stdio: ["pipe", "pipe", "pipe"],
  });
}
