import { expect, test, type Page } from "./fixtures";
import { resolve } from "node:path";
import { randomUUID } from "node:crypto";

async function createAnalysis(page: Page) {
  const documents = [];
  for (const name of ["A", "B", "C", "A2"]) {
    const upload = await page.request.post("/api/v1/documents/upload", { multipart: { file: { name: `${name}.pdf`, mimeType: "application/pdf", buffer: await import("node:fs/promises").then(fs => fs.readFile(resolve(`../backend/fixtures/pdf/${name}.pdf`))) } } });
    expect(upload.ok()).toBeTruthy();
    documents.push({ document_id: (await upload.json()).id, offer_id: name });
  }
  const created = await page.request.post("/api/v1/analyses", { data: { request_id: randomUUID(), provider: "simulated", scenario: "generator_demo_v1", documents } });
  expect(created.ok()).toBeTruthy();
  const id = (await created.json()).id;
  expect((await page.request.post(`/api/v1/analyses/${id}/execute`)).ok()).toBeTruthy();
  await expect.poll(async () => (await (await page.request.get(`/api/v1/analyses/${id}`)).json()).status,
    { timeout: 30000 }).toBe("pending_human_review");
  return id as string;
}

test("M4: requisición, carga vinculada, dashboard y navegación responsive", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Inicio", exact: true })).toBeVisible();
  const metrics = await (await page.request.get("/api/v1/dashboard")).json();
  await expect(page.getByRole("region", { name: "Indicadores reales" })).toContainText(String(metrics.requisitions));
  await page.getByRole("link", { name: "Procesos de compra", exact: true }).click();
  await page.getByText("Crear un proceso de compra", { exact: true }).click();
  const title = `Compra E2E ${randomUUID()}`;
  await page.getByLabel("Título", { exact: true }).fill(title);
  await page.getByLabel("Descripción", { exact: true }).fill("Generador para prueba local trazable");
  await page.getByLabel("Potencia mínima").fill("1200");
  await page.getByRole("button", { name: "Crear requisición" }).click();
  await expect(page.getByRole("heading", { name: title, exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Continuar a cotizaciones", exact: true }).click();
  await page.getByLabel("Documentos PDF o TXT").setInputFiles(resolve("../backend/fixtures/pdf/A.pdf"));
  await page.getByRole("button", { name: "Cargar documentos", exact: true }).click();
  await expect(page.getByRole("list", { name: "Documentos cargados" }).getByRole("listitem")).toHaveCount(1);
  await page.getByRole("button", { name: "Analizar documentos cargados" }).click();
  await page.getByRole("button", { name: "Abrir revisión persistida" }).click();
  await page.getByRole("button", { name: "Comparar ofertas", exact: true }).click();
  await expect(page.getByText("Requisito de requisición. Sin tasas de cambio ficticias.")).toBeVisible();
  for (const label of ["Análisis anteriores", "Historial de decisiones", "Reportes y consultas", "Inicio"]) {
    if (!await page.getByRole("link", { name: label, exact: true }).isVisible()) await page.getByText("Herramientas y archivo", { exact: true }).click();
    await page.getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { name: label, exact: true })).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Abrir navegación" }).click();
  await page.getByRole("link", { name: "Procesos de compra", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Procesos de compra", exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test("M4: corrección, originales, reevaluación, historial, reportes históricos y decisiones", async ({ page, context }) => {
  const id = await createAnalysis(page);
  const original = await (await page.request.get(`/api/v1/analyses/${id}/versions/1`)).json();
  const document = original.result.offers[0].document_id;
  const bytes = await (await page.request.get(`/api/v1/documents/${document}/original`)).body();
  await page.goto(`/#review/${id}`);
  await expect(page.getByRole("heading", { name: "Evaluación v1", exact: true })).toBeVisible();
  const compare = page.getByRole("region", { name: "Comparador avanzado" });
  await expect(compare).toContainText("187000.00");
  await expect(compare).toContainText("Requiere aclaración");
  await expect(page.getByTitle("Original oferta A, página 1")).toBeVisible();
  await page.getByLabel("Campo a revisar").selectOption("price");
  await page.getByRole("combobox", { name: "Procedencia", exact: true }).selectOption("manual");
  await page.getByLabel("Valor corregido", { exact: true }).fill("200000");
  await page.getByLabel("Motivo de corrección").fill("Precio actualizado manualmente para revisión local");
  await page.getByRole("button", { name: "Guardar corrección y reevaluar" }).click();
  await expect(page.getByRole("heading", { name: "Evaluación v2", exact: true })).toBeVisible();
  await expect(page.getByText("Recomendación para revisión:")).toContainText("C");
  const table = page.getByRole("table", { name: "Valores originales y actuales" });
  await expect(table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "Precio", exact: true }) })).toContainText("185000");
  await expect(table).toContainText("200000 · Manual");
  expect(await (await page.request.get(`/api/v1/documents/${document}/original`)).body()).toEqual(bytes);
  expect((await (await page.request.get(`/api/v1/analyses/${id}/versions/1`)).json()).result).toEqual(original.result);
  await page.getByRole("button", { name: "Ver versión 1 · Histórica", exact: true }).click();
  await expect(page.getByText("Histórica / obsoleta · Solo lectura", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Guardar corrección y reevaluar" })).toBeDisabled();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Descargar reporte TXT", exact: true }).click();
  expect((await download).suggestedFilename()).toContain(id);
  await page.getByRole("button", { name: "Ver versión 2 · Actual", exact: true }).click();
  const history = page.getByRole("region", { name: "Historial de revisión" });
  await expect(history).toContainText("Precio actualizado manualmente");
  await expect(history).toContainText("Usuario autenticado");
  // Dos pestañas abiertas sobre la misma revisión: la segunda debe recibir 409.
  const stale = await context.newPage();
  await stale.goto(`/#review/${id}`);
  await expect(stale.getByRole("heading", { name: "Evaluación v2", exact: true })).toBeVisible();
  await page.getByLabel("Estado de decisión").selectOption("reviewed");
  await page.getByLabel("Justificación de decisión").fill("Comparación revisada contra documentos");
  await page.getByRole("button", { name: "Registrar decisión" }).click();
  await expect(page.getByRole("status")).toContainText("Revisión guardada");
  await stale.getByLabel("Estado de decisión").selectOption("recommendation_rejected");
  await stale.getByLabel("Justificación de decisión").fill("Intento sobre una revisión anterior");
  await stale.getByRole("button", { name: "Registrar decisión" }).click();
  await expect(stale.getByRole("alert")).toContainText("HTTP 409");
  await stale.close();
  await page.getByLabel("Estado de decisión").selectOption("recommendation_approved");
  await page.getByLabel("Justificación de decisión").fill("Aprobación comercial justificada, sin orden de compra");
  await page.getByRole("button", { name: "Registrar decisión" }).click();
  await expect(history).toContainText("Recomendación aprobada");
  await page.getByLabel("Estado de decisión").selectOption("recommendation_rejected");
  await page.getByLabel("Justificación de decisión").fill("Rechazo posterior registrado con su motivo");
  await page.getByRole("button", { name: "Registrar decisión" }).click();
  await expect(history).toContainText("Recomendación rechazada");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copiar borrador B", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Borrador copiado");
  const draftsDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "Descargar consultas TXT", exact: true }).click();
  expect((await draftsDownload).suggestedFilename()).toContain("v2");
});

test("M4: confirmación documental, validación y recuperación de errores HTTP", async ({ page }) => {
  const id = await createAnalysis(page);
  await page.goto(`/#review/${id}`);
  await expect(page.getByRole("heading", { name: "Evaluación v1", exact: true })).toBeVisible();
  await page.getByLabel("Cita textual exacta").fill("Cita inexistente");
  await page.getByLabel("Motivo de corrección").fill("Intento inválido de confirmación");
  await page.getByRole("button", { name: "Guardar corrección y reevaluar" }).click();
  await expect(page.getByRole("alert")).toContainText("La evidencia citada no existe");
  await page.getByRole("button", { name: "Recargar versión actual" }).first().click();
  await expect(page.getByRole("heading", { name: "Evaluación v1", exact: true })).toBeVisible();
  await page.getByLabel("Motivo de corrección").fill("Confirmación textual válida");
  await page.getByRole("button", { name: "Guardar corrección y reevaluar" }).click();
  await expect(page.getByRole("heading", { name: "Evaluación v2", exact: true })).toBeVisible();
  await expect(page.getByRole("table", { name: "Valores originales y actuales" })).toContainText("Confirmado");
  await page.route("**/api/v1/dashboard", route => route.fulfill({ status: 503, json: { detail: "Base temporalmente no disponible" } }));
  await page.getByRole("link", { name: "Inicio", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("HTTP 503");
  await page.unroute("**/api/v1/dashboard");
  await page.getByRole("button", { name: "Reintentar", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Indicadores reales" })).toBeVisible();
});
