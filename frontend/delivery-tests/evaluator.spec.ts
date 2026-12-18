import { test, expect, type Page } from "@playwright/test";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { createHash } from "node:crypto";

const runId = "07000000-0000-4000-8000-000000000002";
const output = resolve(process.env.DELIVERY_OUTPUT ?? "../docs/demo-artifacts");
const accounts = () => JSON.parse(readFileSync(resolve(process.env.DEMO_CREDENTIALS ?? "../.demo/procureai-demo/credentials.json"), "utf8")).users as { username: string; password: string; role: string }[];

async function login(page: Page, role: string) {
  const account = accounts().find(a => a.role === role)!;
  await page.goto("/");
  await page.getByLabel("Usuario", { exact: true }).fill(account.username);
  await page.getByLabel("Contraseña", { exact: true }).fill(account.password);
  await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
  await expect(page.getByRole("region", { name: "Guía del evaluador" })).toBeVisible();
  const me = await (await page.request.get("/api/v1/auth/me")).json();
  await page.context().setExtraHTTPHeaders({ "X-CSRF-Token": me.csrf_token });
}

test("Evaluador: caso limpio, cuatro roles, PDF reales, revisión, muestras y asistente", async ({ page, browser }) => {
  mkdirSync(output, { recursive: true });
  expect((await page.request.get(`/api/v1/analyses/${runId}`)).status()).toBe(401);
  await login(page, "PROCUREMENT");
  // Exigir entorno limpio: nunca presentar muestras provenientes de pruebas anteriores.
  const metrics = await (await page.request.get("/api/v1/dashboard")).json();
  expect(metrics.requisitions).toBe(1);
  expect(metrics.documents).toBe(4);
  expect(metrics.failed).toBe(0);
  expect((await (await page.request.get(`/api/v1/analyses/${runId}`)).json()).status).toBe("queued");
  await page.screenshot({ path: resolve(output, "dashboard.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: "Abrir navegación" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.screenshot({ path: resolve(output, "dashboard-mobile.png"), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 900 });
  expect((await page.request.post(`/api/v1/analyses/${runId}/execute`, { headers: { "X-CSRF-Token": "invalid" }, data: {} })).status()).toBe(403);
  await page.getByRole("button", { name: "Iniciar análisis de demostración", exact: true }).click();
  await page.getByRole("button", { name: "Comparar ofertas", exact: true }).click({ timeout: 60000 });
  await expect(page.getByRole("heading", { name: "Comparador de proveedores", exact: true })).toBeVisible({ timeout: 60000 });
  const run = await (await page.request.get(`/api/v1/analyses/${runId}`)).json();
  expect(run.status).toBe("pending_human_review");
  expect(run.review_state).toBe("pending_review");
  const evaluated = Object.fromEntries(run.result.evaluation.results.map((r: { offer_id: string }) => [r.offer_id, r]));
  expect(evaluated.A.technical_status).toBe("eligible");
  expect(evaluated.C.technical_status).toBe("eligible");
  expect(evaluated.B.technical_status).toBe("clarification_required");
  expect(evaluated.A2.duplicate_of).toBe("A");
  expect(evaluated.C.normalized_price_usd).toBe("187000.00");
  expect(evaluated.B.missing_fields).toContain("warranty_months");
  expect(evaluated.C.missing_fields).toContain("warranty_months");
  expect(run.result.evaluation.ranking).toEqual(["A", "C"]);
  expect(run.result.evaluation.recommended_offer_id).toBe("A");
  expect(run.drafts.map((d: { offer_id: string }) => d.offer_id).sort()).toEqual(["B", "C"]);
  expect(run.drafts.every((d: { status: string }) => d.status === "draft_not_sent")).toBeTruthy();
  expect(run.metrics.every((m: { real_calls: number }) => m.real_calls === 0)).toBeTruthy();
  for (const doc of run.result.documents) {
    const original = await page.request.get(`/api/v1/documents/${doc.id}/original`);
    expect(original.ok()).toBeTruthy();
    expect(createHash("sha256").update(await original.body()).digest("hex")).toBe(doc.sha256);
    expect(doc.pages.length).toBeGreaterThan(0);
  }
  const table = page.getByRole("region", { name: "Comparador avanzado" });
  await table.screenshot({ path: resolve(output, "comparison.png") });
  expect((await page.request.post(`/api/v1/analyses/${runId}/decisions`, { data: { expected_revision: 0, state: "reviewed", reason: "No permitido para PROCUREMENT" } })).status()).toBe(403);
  // Carga por API del original A en esta corrida de verificación (sin crear análisis fallidos).
  const upload = await page.request.post("/api/v1/documents/upload", { multipart: { file: { name: "A.pdf", mimeType: "application/pdf", buffer: readFileSync(resolve("../backend/fixtures/pdf/A.pdf")) } } });
  expect(upload.status()).toBe(201);
  await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
  await login(page, "REVIEWER");
  expect((await page.request.post("/api/v1/analyses", { data: {} })).status()).toBe(403);
  await page.getByRole("link", { name: "Recorrer el caso Orinoco paso a paso", exact: true }).click();
  await page.getByRole("navigation", { name: "Etapas del proceso" }).getByRole("button", { name: "5. Revisión humana" }).click();
  await page.getByLabel("Justificación de decisión", { exact: true }).fill("DEMO: evidencia y comparación revisadas; B y C pendientes de aclaración, sin envío.");
  await page.getByRole("button", { name: "Registrar decisión", exact: true }).click();
  await page.getByText("Versiones, historial y auditoría", { exact: true }).click();
  await expect(page.getByRole("region", { name: "Historial de revisión" })).toContainText("Revisado");
  const files: Record<string, string> = {};
  for (const format of ["pdf", "xlsx"]) {
    const response = await page.request.get(`/api/v1/analyses/${runId}/report?format=${format}`);
    expect(response.ok()).toBeTruthy();
    const bytes = await response.body();
    expect(bytes.subarray(0, format === "pdf" ? 5 : 2).toString()).toBe(format === "pdf" ? "%PDF-" : "PK");
    const name = `DEMO-procureai-v0.7.0.${format}`;
    writeFileSync(resolve(output, name), bytes);
    files[name] = createHash("sha256").update(bytes).digest("hex");
  }
  const report = await (await page.request.get(`/api/v1/analyses/${runId}/report`)).json();
  writeFileSync(resolve(output, "DEMO-report.json"), JSON.stringify(report, null, 2));
  await page.goto("/#assistant");
  await page.getByRole("button", { name: "Validar identidad", exact: true }).click();
  await page.getByRole("combobox", { name: "Proceso de compra", exact: true }).selectOption("07000000-0000-4000-8000-000000000001");
  await page.getByRole("combobox", { name: "Análisis a consultar", exact: true }).selectOption(runId);
  await page.getByLabel("Pregunta", { exact: true }).fill("¿Qué datos faltan en las ofertas?");
  await page.getByRole("button", { name: "Consultar asistente", exact: true }).click();
  await expect(page.getByRole("log")).toContainText("Llamadas IA: 0");
  await page.screenshot({ path: resolve(output, "assistant.png"), fullPage: true });
  await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
  await login(page, "AUDITOR");
  expect((await page.request.get("/api/v1/audit")).ok()).toBeTruthy();
  expect((await page.request.post(`/api/v1/analyses/${runId}/execute`)).status()).toBe(403);
  expect((await page.request.post(`/api/v1/analyses/${runId}/decisions`, { data: {} })).status()).toBe(403);
  await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
  await login(page, "ADMIN");
  expect((await page.request.get("/api/v1/admin/users")).ok()).toBeTruthy();
  const anonymous = await browser.newContext();
  expect((await anonymous.request.get(`${process.env.E2E_BASE_URL ?? "http://127.0.0.1:5180"}/api/v1/analyses/${runId}/report?format=pdf`)).status()).toBe(401);
  await anonymous.close();
  // Manifiesto solo tras completar todas las aserciones; sin cookies ni contraseñas.
  writeFileSync(resolve(output, "verification.json"), JSON.stringify({ version: "0.7.0", label: "DEMOSTRACIÓN FICTICIA", verified_at: new Date().toISOString(), run_id: runId, provider: "simulated", real_calls: 0, openai_executed: false, langfuse_executed: false, files }, null, 2));
});
