import { test, expect } from "./fixtures";
import { randomUUID } from "node:crypto";

// Reutiliza login M5 y CSRF de la suite sobre backend local aislado.
test("M7: conversación autorizada, citas, versión y consumo sin LLM", async ({ page }) => {
  const upload = await page.request.post("/api/v1/documents/upload", { multipart: { file: {
    name: "fictitious-m7.txt", mimeType: "text/plain", buffer: Buffer.from("Potencia: 640 kW COP\nPrecio: USD 73500\nEntrega: 32 días") } } });
  expect(upload.ok()).toBeTruthy();
  const created = await page.request.post("/api/v1/analyses", { data: { request_id: randomUUID(), provider: "simulated", scenario: "generator_demo_v1", documents: [{ document_id: (await upload.json()).id, offer_id: "Delta" }] } });
  const id = (await created.json()).id;
  expect((await page.request.post(`/api/v1/analyses/${id}/execute`)).ok()).toBeTruthy();
  await expect.poll(async () => (await (await page.request.get(`/api/v1/analyses/${id}`)).json()).status,
    { timeout: 45000 }).toBe("pending_human_review");
  await page.goto("/#assistant");
  await page.getByRole("button", { name: "Validar identidad" }).click();
  await expect(page.getByText(/Sesión verificada/)).toBeVisible();
  await page.getByRole("combobox", { name: "Análisis a consultar", exact: true }).selectOption(id);
  await page.getByLabel("Pregunta", { exact: true }).fill("¿Qué datos faltan en las ofertas?");
  await page.getByRole("button", { name: "Consultar asistente" }).click();
  await expect(page.getByRole("log")).toContainText("datos faltantes");
  await expect(page.getByRole("log")).toContainText("Llamadas IA: 0");
  await expect(page.getByRole("log")).toContainText("Versión: 1");
  await page.getByLabel("Pregunta", { exact: true }).fill("¿Qué evidencias documentales hay?");
  await page.getByRole("button", { name: "Consultar asistente" }).click();
  await expect(page.getByRole("log")).toContainText("Potencia: 640 kW COP");
  await page.getByRole("button", { name: "Evaluación citada · v1" }).last().click();
  await expect(page.getByRole("heading", { name: "Evaluación citada", exact: true })).toBeVisible();
  await page.route("**/api/v1/ai/assistant", route => route.fulfill({ status: 404, json: { detail: "Evaluación no encontrada" } }));
  await page.getByLabel("Pregunta", { exact: true }).fill("¿Qué ofertas hay?");
  await page.getByRole("button", { name: "Consultar asistente" }).click();
  await expect(page.getByRole("alert")).toContainText("no encontrada");
});
