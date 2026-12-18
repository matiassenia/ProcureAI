import { test, expect } from "./fixtures";
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";

test("M6: PDF mixto, OCR local, progreso durable y cuatro descargas", async ({ page }) => {
  test.setTimeout(60000);
  await page.goto("/#documents");
  await page.getByLabel("Documentos PDF o TXT").setInputFiles(resolve("../backend/fixtures/pdf/mixed.pdf"));
  await page.getByRole("button", { name: "Cargar documentos", exact: true }).click();
  await expect(page.getByRole("list", { name: "Documentos cargados" }).getByRole("listitem")).toHaveCount(1);
  await page.getByRole("button", { name: "Analizar documentos cargados" }).click();
  await expect(page.getByRole("progressbar")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Resultado documental: mixed", exact: true })).toBeVisible({ timeout: 45000 });
  const quality = page.getByLabel("Estado del OCR");
  await expect(quality).toContainText("Texto nativo");
  await expect(quality).toContainText("OCR local");
  await expect(quality).toContainText("Revisión humana requerida");
  for (const [label, extension] of [["PDF", "pdf"], ["Excel", "xlsx"], ["JSON", "json"], ["TXT", "txt"]]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("link", { name: `Descargar reporte ${label}`, exact: true }).click();
    const download = await pending;
    expect(download.suggestedFilename()).toMatch(new RegExp(`-v1\\.${extension}$`));
    const bytes = await readFile((await download.path())!);
    expect(bytes.byteLength).toBeGreaterThan(100);
    if (extension === "pdf") expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
    if (extension === "xlsx") expect(bytes.subarray(0, 2).toString()).toBe("PK");
    if (extension === "json") expect(JSON.parse(bytes.toString()).comparison.evaluation.ranking).toEqual(["mixed"]);
  }
  await page.getByText("Historial de ejecuciones y errores", { exact: true }).click();
  await expect(page.getByLabel("Operación y calidad documental")).toContainText("Completado");
});

test("M6: fallo visible y reintento autorizado conservan historial", async ({ page }) => {
  await page.goto("/#documents");
  await page.getByLabel("Documentos PDF o TXT").setInputFiles({ name: "failed.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.7\nCORRUPT") });
  await page.getByRole("button", { name: "Cargar documentos", exact: true }).click();
  await expect(page.getByRole("list", { name: "Documentos cargados" }).getByRole("listitem")).toHaveCount(1);
  await page.getByRole("button", { name: "Analizar documentos cargados" }).click();
  await expect(page.getByRole("button", { name: "Autorizar reintento" })).toBeVisible({ timeout: 30000 });
  await page.getByRole("button", { name: "Autorizar reintento" }).click();
  await expect(page.getByLabel("Operación y calidad documental")).toContainText("2/3", { timeout: 30000 });
  await page.getByText("Historial de ejecuciones y errores", { exact: true }).click();
  await expect(page.getByLabel("Operación y calidad documental")).toContainText("Reintento autorizado");
  await expect(page.getByRole("heading", { name: "Resultado documental:", exact: false })).toHaveCount(0);
});

test("M6: cancelar trabajo pendiente impide publicar resultados", async ({ page }) => {
  const uploaded = await page.request.post("/api/v1/documents/upload", { multipart: { file: {
    name: "A.pdf", mimeType: "application/pdf", buffer: await readFile(resolve("../backend/fixtures/pdf/A.pdf")),
  } } });
  const created = await page.request.post("/api/v1/analyses", { data: { request_id: randomUUID(), provider: "simulated", scenario: "generator_demo_v1", documents: [{ document_id: (await uploaded.json()).id, offer_id: "A" }] } });
  const id = (await created.json()).id;
  // Una solicitud sin encolar todavía también puede cancelarse desde la API.
  const cancelled = await page.request.post(`/api/v1/analyses/${id}/cancel`);
  expect(cancelled.ok()).toBeTruthy();
  expect((await cancelled.json()).status).toBe("cancelled");
  expect((await page.request.get(`/api/v1/analyses/${id}/report?format=pdf`)).status()).toBe(409);
});
