import { expect, test } from "@playwright/test";

test("demo real: comparación, datos ausentes y evidencia", async ({ page }) => {
  await page.goto("/#demo");
  await expect(page.getByText("Demostración · Fixtures · Sin IA")).toBeVisible();
  await page.getByRole("button", { name: "Ejecutar demo con fixtures" }).click();
  await expect(page.getByRole("heading", { name: "Recomendación para revisión: A", exact: true })).toBeVisible();
  await expect(page.getByTestId("offer-A")).toContainText("USD 185.000,00");
  await expect(page.getByTestId("offer-B")).toContainText("Requiere aclaración");
  await expect(page.getByTestId("offer-B")).toContainText("No indicada");
  await expect(page.getByTestId("offer-C")).toContainText("USD 187.000,00");
  await expect(page.getByTestId("offer-C")).toContainText("No indicada");
  await expect(page.getByTestId("offer-A2")).toContainText("Duplicado de A");
  const evidence = page.getByRole("article").filter({ has: page.getByRole("heading", { name: "Oferta A · Motivos y trazabilidad", exact: true }) });
  await evidence.getByText("Ver evidencia original").click();
  await expect(evidence.getByText("«Precio: USD 185000»").first()).toBeVisible();
  await expect(page.getByText("Evaluación persistida:", { exact: false })).toBeVisible();
});

test("errores de API visibles y botón disponible para reintento", async ({ page }) => {
  await page.route("**/api/v1/demo/evaluations", route => route.fulfill({ status: 503, body: "{}" }));
  await page.goto("/#demo");
  await page.getByRole("button", { name: "Ejecutar demo con fixtures" }).click();
  await expect(page.getByRole("alert")).toContainText("HTTP 503");
  await expect(page.getByRole("button", { name: "Ejecutar demo con fixtures" })).toBeEnabled();
});
