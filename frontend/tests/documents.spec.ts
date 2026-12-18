import { resolve } from "node:path";
import { expect, test } from "./fixtures";

test("M3: cargar cuatro PDF, ejecutar simulado, revisar reporte y consultas", async ({ page }) => {
  await page.goto("/#documents");
  await page.getByLabel("Documentos PDF o TXT").setInputFiles(
    ["A", "A2", "B", "C"].map(name => resolve(`../backend/fixtures/pdf/${name}.pdf`)),
  );
  await page.getByRole("button", { name: "Cargar documentos", exact: true }).click();
  await expect(page.getByRole("list", { name: "Documentos cargados" }).getByRole("listitem")).toHaveCount(4);
  await page.getByRole("button", { name: "Analizar documentos cargados" }).click();
  await expect(page.getByRole("heading", { name: "Resultado documental: A", exact: true })).toBeVisible({ timeout: 30000 });
  await expect(page.getByTestId("document-offer-C")).toContainText("187000.00");
  await expect(page.getByTestId("document-offer-B")).toContainText("Requiere aclaración");
  await expect(page.getByTestId("document-offer-C")).toContainText("No indicada");
  await expect(page.getByTestId("document-offer-A2")).toContainText("Duplicado de A");
  const evidence = page.getByRole("article").filter({ has: page.getByRole("heading", { name: "Documento A · Evidencias", exact: true }) });
  await evidence.getByText("Ver evidencia original").click();
  await expect(evidence.getByText("Cajas PDF:", { exact: false }).first()).toBeVisible();
  await expect(evidence.getByRole("link", { name: "Descargar documento original" })).toBeVisible();
  const drafts = page.getByRole("region", { name: "Borradores de consultas" });
  await expect(drafts).toContainText("Solicitud de aclaración — oferta B");
  await expect(drafts).toContainText("COP");
  await expect(drafts).toContainText("Solicitud de aclaración — oferta C");
  await expect(drafts).toContainText("Este borrador no ha sido enviado.");
  await page.getByRole("button", { name: "Consultar reporte" }).click();
  await expect(page.getByText("Reporte JSON con evidencias", { exact: true })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Descargar reporte TXT" }).click();
  expect((await download).suggestedFilename()).toMatch(/^procureai-.*\.txt$/);
  await page.getByRole("button", { name: "Consultar estado", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Resultado documental: A", exact: true })).toBeVisible();
});

test("M3: PDF corrupto preservado y error visible sin recomendación", async ({ page }) => {
  await page.goto("/#documents");
  await page.getByLabel("Documentos PDF o TXT").setInputFiles({ name: "corrupt.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.7\nCORRUPT") });
  await page.getByRole("button", { name: "Cargar documentos", exact: true }).click();
  await expect(page.getByRole("list", { name: "Documentos cargados" }).getByRole("listitem")).toHaveCount(1);
  await page.getByRole("button", { name: "Analizar documentos cargados" }).click();
  await expect(page.getByRole("alert")).toContainText("corrupt_pdf");
  await expect(page.getByRole("heading", { name: "Resultado documental:", exact: false })).toHaveCount(0);
});
