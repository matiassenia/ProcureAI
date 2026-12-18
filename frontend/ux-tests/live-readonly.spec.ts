import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Opt-in: solo sesión y consultas sobre la demo existente. Sin ejecutar ni decidir.
test.skip(process.env.UX_LIVE !== "true", "Requiere UX_LIVE=true y demo local explícita");
test.use({ baseURL: process.env.UX_LIVE_URL ?? "http://127.0.0.1:5181" });
test.beforeAll(() => {
  if (!["127.0.0.1", "localhost"].includes(new URL(process.env.UX_LIVE_URL ?? "http://127.0.0.1:5181").hostname)) throw new Error("La verificación UX con credenciales de demo requiere loopback.");
});
for (const role of ["PROCUREMENT", "REVIEWER", "AUDITOR", "ADMIN"]) {
  test(`backend real: ${role}, login y proceso Orinoco en solo lectura`, async ({ page }, info) => {
    const accounts = JSON.parse(readFileSync(resolve(process.env.DEMO_CREDENTIALS ?? "../.demo/procureai-entrega/credentials.json"), "utf8")).users;
    const account = accounts.find((a: { role: string }) => a.role === role);
    const businessWrites: string[] = [];
    page.on("request", request => {
      if (["POST", "PUT", "PATCH", "DELETE"].includes(request.method()) && !new URL(request.url()).pathname.startsWith("/api/v1/auth/")) businessWrites.push(request.url());
    });
    await page.goto("/");
    await page.getByLabel("Usuario", { exact: true }).fill(account.username);
    await page.getByLabel("Contraseña", { exact: true }).fill(account.password);
    await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Inicio", exact: true })).toBeVisible();
    const before = await (await page.request.get("/api/v1/analyses/07000000-0000-4000-8000-000000000002")).json();
    await page.screenshot({ path: info.outputPath("inicio-real-desktop.png"), fullPage: true });
    await page.getByRole("link", { name: "Recorrer el caso Orinoco paso a paso" }).click();
    const steps = page.getByRole("navigation", { name: "Etapas del proceso" });
    await expect(steps).toContainText("Requisitos");
    await steps.getByRole("button", { name: "2. Cotizaciones" }).click();
    await expect(page.getByRole("link", { name: /Descargar original/ })).toHaveCount(4);
    await page.setViewportSize({ width: 390, height: 844 });
    for (const name of ["1. Requisitos", "2. Cotizaciones", "3. Análisis", "4. Comparación", "5. Revisión humana", "6. Decisión y reportes"]) {
      await steps.getByRole("button", { name }).click();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
    }
    await page.screenshot({ path: info.outputPath("proceso-real-mobile.png"), fullPage: true });
    const after = await (await page.request.get(`/api/v1/analyses/${before.id}`)).json();
    expect(after).toEqual(before);
    expect(businessWrites).toEqual([]);
    await page.getByRole("button", { name: "Cerrar sesión", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Iniciar sesión · ProcureAI" })).toBeVisible();
  });
}
