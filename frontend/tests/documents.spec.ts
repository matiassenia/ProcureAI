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
  const terminalStatus = page.getByRole("status").filter({ hasText: "Pendiente de revisión humana" });
  await expect(terminalStatus).toBeVisible();
  const result = await page.getByRole("table").innerText();
  const savedDrafts = await drafts.innerText();
  const report = page.locator("details").filter({ has: page.getByText("Reporte JSON con evidencias", { exact: true }) }).locator("pre");
  const savedReport = JSON.parse(await report.innerText());
  // La fecha de generación se calcula en cada consulta; el contenido versionado debe persistir.
  savedReport.generation.generated_at = expect.stringMatching(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}.*\+00:00$/);
  const reportLink = page.getByRole("link", { name: "Descargar reporte TXT" });
  const reportUrl = await reportLink.getAttribute("href");
  const analysisId = reportUrl!.match(/\/analyses\/([^/]+)\/report/)![1];
  const download = page.waitForEvent("download");
  await reportLink.click();
  expect((await download).suggestedFilename()).toMatch(/^procureai-.*\.txt$/);

  // El sondeo ya publicó el resultado. La consulta manual recupera una ejecución seleccionada.
  await expect(page.getByRole("button", { name: "Consultar estado", exact: true })).toBeDisabled();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Resultado documental: A", exact: true })).toHaveCount(0);
  const previousAnalysis = page.getByLabel("Consultar un análisis anterior");
  await expect(previousAnalysis.locator(`option[value="${analysisId}"]`)).toHaveCount(1);
  await previousAnalysis.selectOption(analysisId);
  await expect(page.getByRole("button", { name: "Consultar estado", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Consultar estado", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Resultado documental: A", exact: true })).toBeVisible();
  await expect(terminalStatus).toContainText(analysisId);
  await expect.poll(() => page.getByRole("table").innerText()).toBe(result);
  await expect.poll(() => drafts.innerText()).toBe(savedDrafts);
  await expect(reportLink).toHaveAttribute("href", reportUrl!);
  await page.getByRole("button", { name: "Consultar reporte" }).click();
  await expect(report).toBeVisible();
  expect(JSON.parse(await report.innerText())).toEqual(savedReport);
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
