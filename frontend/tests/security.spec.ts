import { expect, test } from "@playwright/test";

test("M5: login real, recarga, logout y rechazo directo de original", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Iniciar sesión · ProcureAI" })).toBeVisible();
  await page.getByLabel("Usuario", { exact: true }).fill(process.env.E2E_USERNAME!);
  await page.getByLabel("Contraseña", { exact: true }).fill("incorrect-password");
  await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Usuario o contraseña incorrectos");
  await page.getByLabel("Contraseña", { exact: true }).fill(process.env.E2E_PASSWORD!);
  await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page.getByRole("heading", { name: "Iniciar sesión · ProcureAI" })).toBeVisible();
  expect((await page.request.get("/api/v1/documents/A.txt")).status()).toBe(401);
});
