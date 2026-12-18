import { test, expect, type Page } from "@playwright/test";

const requisitionId = "07000000-0000-4000-8000-000000000001";
const analysisId = "07000000-0000-4000-8000-000000000002";
const requisition = { id: requisitionId, title: "Orinoco · Generador industrial", description: "Generador para Orinoco Energy Solutions. Revisar potencia, precio y plazo.", technical_requirement: { minimum_power: "1200", unit: "kW", rating: "COP" }, comparison_currency: "USD", status: "open", created_at: "2026-12-18T10:00:00Z" };
const documents = ["A", "B", "C", "A2"].map(name => ({ id: `document-${name}`, original_name: `${name}.pdf`, sha256: "a".repeat(64), size_bytes: 1000, storage_backend: "local", text_status: "extracted", pages: [] }));
const sourced = (value: string | number, id: string) => ({ value, origin: "extracted", source: { document_id: id, page: 1, quote: String(value) } });
const offers = ["A", "B", "C", "A2"].map((id, index) => ({ id, document_id: documents[index].id, document_sha256: documents[index].sha256, power: sourced(id === "B" ? "1500" : id === "C" ? "1250" : "1200", documents[index].id), unit: sourced(id === "B" ? "kVA" : "kW", documents[index].id), rating: sourced(id === "B" ? "PRP" : "COP", documents[index].id), currency: sourced("USD", documents[index].id), price: sourced(id === "B" ? "160000" : id === "C" ? "187000" : "185000", documents[index].id), delivery_days: sourced(id === "C" ? 35 : 21, documents[index].id), warranty_months: id === "B" || id === "C" ? null : sourced(12, documents[index].id) }));
const result = { mode: "simulated", documents, offers, requirement: requisition.technical_requirement, exchange_rates: [], evaluation: { recommended_offer_id: "A", ranking: ["A", "C"], results: offers.map(o => ({ offer_id: o.id, normalized_price_usd: o.price.value, technical_status: o.id === "B" ? "clarification_required" : "eligible", duplicate_of: o.id === "A2" ? "A" : null, missing_fields: o.warranty_months ? [] : ["warranty_months"], reasons: [] })) } };

async function mockApi(page: Page, role: string, status = "pending_human_review", provider = "simulated", reviewState = "pending_review") {
  let authenticated = true;
  const writes: { path: string; token?: string; data: any }[] = [];
  const run = { id: analysisId, requisition_id: requisitionId, created_at: "2026-12-18T10:00:00Z", status, provider, review_state: reviewState, revision: 0, result: status === "pending_human_review" ? result : null, events: [], metrics: [], drafts: [], error: status === "failed" ? { message: "No se pudo leer una cotización", code: "invalid_document" } : null };
  await page.route("**/api/v1/**", async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    const reply = (body: unknown, status = 200) => route.fulfill({ status, json: body });
    if (request.method() === "POST") writes.push({ path, token: request.headers()["x-csrf-token"], data: request.postDataJSON() });
    if (path === "/auth/me") return reply(authenticated ? { user: { username: `evaluacion.${role.toLowerCase()}`, role, id: "user-test" }, csrf_token: "csrf-ux-test" } : { detail: "Sesión vencida" }, authenticated ? 200 : 401);
    if (path === "/auth/logout") { authenticated = false; return reply({}); }
    if (path === "/dashboard") return reply({ requisitions: 1, pending_review: 1, processing: 0 });
    if (path === "/demo/case") return reply({ enabled: true, analysis_id: analysisId, requisition_id: requisitionId, status });
    if (path === "/requisitions") return reply(request.method() === "POST" ? requisition : { items: [requisition], total: 1 });
    if (path === `/requisitions/${requisitionId}`) return reply(requisition);
    if (path === "/analyses") return reply({ items: [run], total: 1 });
    if (path === `/analyses/${analysisId}`) return reply(run);
    if (path.endsWith("/quality")) return reply({ documents });
    if (path.endsWith("/execution")) return reply({ status: status === "queued" ? "not_queued" : status === "running" ? "claimed" : "completed", attempts: 1, max_attempts: 3, history: [] });
    if (path.endsWith("/versions")) return reply({ items: [{ version: 1, is_current: true }], total: 1 });
    if (path.endsWith("/versions/1")) return reply({ version: 1, is_current: true, result, report: {}, drafts: [] });
    if (path.endsWith("/reviews")) return reply({ items: [], total: 0 });
    if (path.endsWith("/comparison")) return reply({ differences: { A: "0", C: "2000" } });
    if (path.endsWith("/decisions")) { run.review_state = request.postDataJSON().state; run.revision++; return reply(run); }
    if (path.endsWith("/execute")) { run.status = "running"; return reply(run); }
    if (path === "/ai/status") return reply({ role, model: "test", openai_configured: false });
    if (path === "/ai/assistant") return reply({ status: "completed", mode: "deterministic", result: { answer: "Falta garantía en las ofertas B y C.", evaluation_version: 1, sources: [], data: null }, usage: { real_calls: 0, input_tokens: null, output_tokens: null, cost_usd: null } });
    if (path.includes("/original")) return route.fulfill({ contentType: "text/plain", body: "Documento ficticio de prueba visual" });
    return reply({ detail: `Ruta inesperada en prueba: ${path}` }, 404);
  });
  return writes;
}

async function openProcess(page: Page) {
  await page.goto("/");
  await page.getByRole("link", { name: "Recorrer el caso Orinoco paso a paso" }).click();
  await expect(page.getByRole("heading", { name: requisition.title, exact: true })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Etapas del proceso" })).toContainText("Completado");
}
async function stage(page: Page, name: string) {
  await page.getByRole("navigation", { name: "Etapas del proceso" }).getByRole("button", { name }).click();
}
async function noOverflow(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
}

test("evaluador: seis etapas, revisión explícita, decisión y asistente contextual sin UUID", async ({ page }, info) => {
  const writes = await mockApi(page, "REVIEWER");
  await openProcess(page);
  await expect(page.getByText("Siguiente paso: Comparación", { exact: true })).toBeVisible();
  await page.screenshot({ path: info.outputPath("proceso-desktop.png"), fullPage: true });
  await stage(page, "2. Cotizaciones");
  await expect(page.getByRole("link", { name: "A.pdf · Descargar original", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Cargar documentos", exact: true })).toHaveCount(0);
  await stage(page, "4. Comparación");
  await expect(page.getByText("Siguiente paso: Revisión humana", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Comparador avanzado" })).toContainText("187000");
  await expect(page.getByRole("heading", { name: "Campos extraídos y corrección" })).toBeHidden();
  await page.getByRole("button", { name: "Oferta B", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Oferta", exact: true })).toHaveValue("B");
  await expect(page.getByRole("heading", { name: "Registrar revisión humana" })).toBeVisible();
  await page.getByLabel("Estado de decisión").selectOption("reviewed");
  await page.getByLabel("Justificación de decisión").fill("Revisé las citas y la comparación del caso ficticio.");
  await page.getByRole("button", { name: "Registrar decisión", exact: true }).click();
  await expect(page.getByText("Siguiente paso: Decisión y reportes", { exact: true })).toBeVisible();
  expect(writes.find(w => w.path.endsWith("/decisions"))?.token).toBe("csrf-ux-test");
  await page.getByRole("button", { name: "Ver decisión y reportes", exact: true }).click();
  await expect(page.getByRole("link", { name: "Descargar reporte PDF", exact: true })).toBeVisible();
  await page.getByLabel("Estado de decisión").selectOption("recommendation_approved");
  await page.getByLabel("Justificación de decisión").fill("Recomendación aprobada tras revisión humana.");
  await page.getByRole("button", { name: "Registrar decisión", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Etapas del proceso" })).toContainText("Decisión registrada");
  await page.getByText("Preguntar al asistente sobre este proceso", { exact: true }).click();
  await page.getByLabel("Pregunta", { exact: true }).fill("¿Qué datos faltan?");
  await page.getByRole("button", { name: "Consultar asistente", exact: true }).click();
  await expect(page.getByRole("log")).toContainText("Falta garantía");
  const query = writes.find(w => w.path === "/ai/assistant")!;
  expect(query.data.analysis_id).toBe(analysisId);
  expect(query.data.requisition_id).toBe(requisitionId);
  await noOverflow(page);
  await page.screenshot({ path: info.outputPath("decision-desktop.png"), fullPage: true });
});

for (const role of ["PROCUREMENT", "REVIEWER", "AUDITOR", "ADMIN"]) {
  test(`${role}: recorrido móvil completo y permisos visibles`, async ({ page }, info) => {
    const writes = await mockApi(page, role);
    await page.setViewportSize({ width: 390, height: 844 });
    await openProcess(page);
    for (const name of ["1. Requisitos", "2. Cotizaciones", "3. Análisis", "4. Comparación", "5. Revisión humana", "6. Decisión y reportes"]) {
      await stage(page, name);
      if (name.startsWith("4.")) await expect(page.getByRole("heading", { name: "Comparador de proveedores", exact: true })).toBeVisible();
      if (name.startsWith("5.")) await expect(page.getByRole("heading", { name: "Campos extraídos y corrección", exact: true })).toBeVisible();
      if (name.startsWith("6.")) await expect(page.getByRole("heading", { name: "Reportes y consultas · v1", exact: true })).toBeVisible();
      if (name.startsWith("5.") || name.startsWith("6.")) {
        const action = page.getByRole("button", { name: "Registrar decisión", exact: true });
        if (["PROCUREMENT", "AUDITOR"].includes(role)) await expect(action).toBeDisabled();
        else await expect(action).toBeEnabled();
      }
      await noOverflow(page);
      await page.screenshot({ path: info.outputPath(`${name[0]}-mobile.png`), fullPage: true });
    }
    expect(writes).toEqual([]);
    await page.getByRole("button", { name: "Abrir navegación" }).click();
    await page.getByRole("link", { name: "Asistente", exact: true }).click();
    await page.getByRole("combobox", { name: "Proceso de compra", exact: true }).selectOption({ label: requisition.title });
    await page.getByRole("combobox", { name: "Análisis a consultar", exact: true }).selectOption(analysisId);
    await expect(page.getByRole("textbox", { name: /UUID/ })).toHaveCount(0);
    await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Iniciar sesión · ProcureAI" })).toBeVisible();
  });
}

for (const status of ["queued", "running", "failed", "cancelled"]) {
  test(`estado real ${status}: sin comparación prematura ni acciones automáticas`, async ({ page }) => {
    const writes = await mockApi(page, "PROCUREMENT", status);
    await page.goto(`/#process/${requisitionId}/2`);
    await expect(page.getByRole("heading", { name: "3. Análisis", exact: true })).toBeVisible();
    if (status === "queued") await expect(page.getByRole("button", { name: "Iniciar análisis", exact: true })).toBeVisible();
    else await expect(page.getByRole("button", { name: "Iniciar análisis", exact: true })).toHaveCount(0);
    if (status === "failed") await expect(page.getByRole("alert")).toContainText("No se pudo leer");
    await stage(page, "2. Cotizaciones");
    await expect(page.getByRole("link", { name: "A.pdf · Descargar original", exact: true })).toBeVisible();
    await stage(page, "4. Comparación");
    await expect(page.getByText("Esta etapa estará disponible", { exact: false })).toBeVisible();
    expect(writes).toEqual([]);
  });
}

test("modo real y aclaración no se presentan como simulación ni como revisión completada", async ({ page }) => {
  await mockApi(page, "REVIEWER", "pending_human_review", "openai", "clarification_required");
  await page.goto(`/#process/${requisitionId}`);
  await expect(page.getByText("Extracción real · OpenAI", { exact: true })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Etapas del proceso" })).toContainText("Requiere aclaración");
  await expect(page.getByText("Siguiente paso: Comparación", { exact: true })).toBeVisible();
});

test("una sesión vencida vuelve al login sin acceso automático", async ({ page }) => {
  await page.route("**/api/v1/**", route => route.fulfill({ status: 401, json: { detail: "Sesión requerida" } }));
  await page.goto(`/#process/${requisitionId}`);
  await expect(page.getByRole("heading", { name: "Iniciar sesión · ProcureAI" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Etapas del proceso" })).toHaveCount(0);
});

test("Compras crea requisitos y continúa al proceso, sin lanzar el análisis automáticamente", async ({ page }) => {
  const writes = await mockApi(page, "PROCUREMENT");
  await page.goto("/#requisitions");
  await page.getByText("Crear un proceso de compra", { exact: true }).click();
  await page.getByLabel("Título", { exact: true }).fill("Orinoco · Generador industrial");
  await page.getByLabel("Descripción", { exact: true }).fill("Requisito manual de prueba UX");
  await page.getByLabel("Potencia mínima", { exact: true }).fill("1200");
  await page.getByRole("button", { name: "Crear requisición", exact: true }).click();
  await expect(page.getByRole("heading", { name: "1. Requisitos", exact: true })).toBeVisible();
  expect(writes.map(w => w.path)).toEqual(["/requisitions"]);
  expect(writes[0].data.minimum_power).toBe("1200");
});

test("proceso sin cotizaciones: próximo paso y responsabilidad sin resultados inventados", async ({ page }) => {
  await mockApi(page, "REVIEWER");
  await page.route("**/api/v1/analyses?**", route => route.fulfill({ json: { items: [], total: 0 } }));
  await page.goto(`/#process/${requisitionId}`);
  await expect(page.getByText("Siguiente paso: Cotizaciones", { exact: true })).toBeVisible();
  await expect(page.getByText("Compras debe cargar las cotizaciones para continuar.", { exact: true })).toBeVisible();
  await stage(page, "4. Comparación");
  await expect(page.getByText("Esta etapa estará disponible", { exact: false })).toBeVisible();
});

test("archivo conserva comparación, correcciones, decisiones, versiones, reportes y trazabilidad", async ({ page }) => {
  await mockApi(page, "ADMIN");
  await page.goto(`/#review/${analysisId}`);
  for (const name of ["Comparador de proveedores", "Documento original y evidencia", "Campos extraídos y corrección", "Decisión humana", "Versiones anteriores de evaluación y reportes", "Historial de decisiones y correcciones"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
  await expect(page.getByRole("button", { name: "Guardar corrección y reevaluar", exact: true })).toBeEnabled();
  for (const format of ["PDF", "Excel", "JSON", "TXT"]) {
    await expect(page.getByRole("link", { name: `Descargar reporte ${format}`, exact: true })).toBeVisible();
  }
  await expect(page.getByRole("button", { name: "Ver versión 1 · Actual", exact: true })).toBeVisible();
});

test("responsive: móvil estrecho, tablet y escritorio sin desbordamiento global", async ({ page }, info) => {
  await mockApi(page, "PROCUREMENT");
  await openProcess(page);
  for (const width of [320, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await stage(page, "4. Comparación");
    await expect(page.getByRole("heading", { name: "Comparador de proveedores", exact: true })).toBeVisible();
    await noOverflow(page);
    await page.screenshot({ path: info.outputPath(`comparacion-${width}.png`), fullPage: true });
  }
});
