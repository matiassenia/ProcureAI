// Material de presentación exclusivamente local. Ejecutar desde la raíz del repositorio.
import { createRequire } from 'node:module';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
const require = createRequire(resolve('frontend/package.json'));
const { chromium, expect } = require('@playwright/test');
const baseURL = 'http://127.0.0.1:5182';
const output = resolve('docs/presentation');
const privateOutput = resolve('.local/presentation');
mkdirSync(`${output}/screenshots`, { recursive: true });
mkdirSync(privateOutput, { recursive: true });
const accounts = JSON.parse(readFileSync('.demo/procureai-video/credentials.json', 'utf8')).users;
const browser = await chromium.launch();
const context = await browser.newContext({ baseURL, viewport: { width: 1600, height: 1000 }, recordVideo: { dir: privateOutput, size: { width: 1600, height: 1000 } }, locale: 'es-ES', reducedMotion: 'reduce' });
async function login(role) {
  const { username, password } = accounts.find(a => a.role === role);
  const response = await context.request.post('/api/v1/auth/login', { data: { username, password }, headers: { Origin: baseURL } });
  expect(response.status()).toBe(200);
  return (await response.json()).csrf_token;
}
let csrf = await login('PROCUREMENT');
const id = '07000000-0000-4000-8000-000000000002';
const processURL = '/#process/07000000-0000-4000-8000-000000000001';
const getRun = async () => (await context.request.get(`/api/v1/analyses/${id}`)).json();
expect((await getRun()).revision).toBe(0);
const page = await context.newPage();
const started = Date.now();
const scenes = [];
const errors = [];
page.on('pageerror', e => errors.push(e.message));
async function shot(name) { await page.screenshot({ path: `${output}/screenshots/${name}.png` }); }
async function stage(name) {
  await page.getByRole('navigation', { name: 'Etapas del proceso' }).getByRole('button', { name }).click();
  await page.getByRole('heading', { name, exact: true }).scrollIntoViewIfNeeded();
  await page.waitForTimeout(700);
}
async function scene(title, narration, action, seconds = 22) {
  const start = (Date.now() - started) / 1000;
  await action();
  const elapsed = (Date.now() - started) / 1000 - start;
  await page.waitForTimeout(Math.max(1000, seconds * 1000 - elapsed * 1000));
  scenes.push({ title, narration, start, end: (Date.now() - started) / 1000 });
  console.log(`Escena verificada: ${title}`);
}
try {
  await scene('Una compra, un proceso', 'ProcureAI organiza la evaluación de ofertas alrededor de un proceso de compra. Este recorrido utiliza el caso ficticio de Orinoco Energy Solutions. Compras prepara las cotizaciones; el evaluador comprueba la evidencia y registra la decisión. La demostración es local y usa extracción simulada, sin llamadas a OpenAI.', async () => {
    await page.goto('/');
    await expect(page.getByRole('link', { name: 'Recorrer el caso Orinoco paso a paso' })).toBeVisible();
    await shot('01-inicio');
  });
  await scene('Requisitos', 'Abrimos el proceso Orinoco por su nombre. El requisito exige al menos mil doscientos kilovatios en régimen COP. La moneda de comparación es el dólar. El sistema no supone equivalencias entre kilovatios y kilovoltamperios, ni entre COP y PRP. Las seis etapas indican lo disponible y la siguiente acción.', async () => {
    await page.getByRole('link', { name: 'Recorrer el caso Orinoco paso a paso' }).click();
    await expect(page.getByRole('heading', { name: '1. Requisitos', exact: true })).toBeVisible();
    await shot('02-requisitos');
  });
  await scene('Cotizaciones y originales', 'La compra reúne cuatro cotizaciones: A, B, C y A dos. Los originales PDF están conservados y se pueden descargar. Cada documento tiene identidad y huella digital propias. Los archivos son ficticios, pero su lectura PDF es real. El parser simulado reconoce campos del corpus; no equivale a una extracción mediante un modelo de inteligencia artificial.', async () => {
    await stage('2. Cotizaciones');
    await expect(page.getByRole('link', { name: 'A.pdf · Descargar original', exact: true })).toBeVisible();
    await shot('03-cotizaciones');
  });
  await scene('Análisis durable', 'Compras es responsable de iniciar el análisis. Esta instancia ya completó el procesamiento. La API encola el trabajo y un worker independiente ejecuta la orquestación LangGraph. El progreso, la calidad documental y los errores quedan disponibles para consulta. La publicación exige validación de evidencia. El análisis no aprueba ni adjudica la compra.', async () => {
    await stage('3. Análisis');
    if ((await getRun()).status === 'queued') await page.getByRole('button', { name: 'Iniciar análisis', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Comparar ofertas', exact: true })).toBeVisible({ timeout: 90000 });
    const run = await getRun();
    expect(run.result.evaluation.ranking).toEqual(['A', 'C']);
    expect(run.metrics.every(m => m.real_calls === 0)).toBeTruthy();
    await shot('04-analisis');
  });
  await scene('Comparación trazable', 'El ranking comparable es A, seguida de C. A cuesta ciento ochenta y cinco mil dólares y entrega en veintiún días. C equivale a ciento ochenta y siete mil dólares con la tasa ficticia explícita del caso. B requiere aclaración por unidad y régimen. A dos es duplicado de A y se excluye del ranking. B y C no indican garantía.', async () => {
    await stage('4. Comparación');
    await page.getByRole('region', { name: 'Comparador avanzado' }).scrollIntoViewIfNeeded();
    await expect(page.getByRole('region', { name: 'Comparador avanzado' })).toContainText('187000.00');
    await shot('05-comparacion');
  }, 28);
  await scene('Revisión humana y evidencia', 'Continuamos con el rol de evaluador en la misma compra. La revisión presenta el original, la página, la cita textual y los valores extraídos. Se distinguen los datos confirmados de los aportes manuales sin evidencia. Toda corrección necesita un motivo, conserva el historial y genera una nueva evaluación. Aquí inspeccionamos la oferta B sin inventar equivalencias.', async () => {
    const logout = await context.request.post('/api/v1/auth/logout', { headers: { 'X-CSRF-Token': csrf, Origin: baseURL } });
    expect(logout.ok()).toBeTruthy();
    csrf = await login('REVIEWER');
    await page.goto(processURL);
    await page.reload();
    await stage('5. Revisión humana');
    await page.getByRole('combobox', { name: 'Oferta', exact: true }).selectOption('B');
    await page.getByRole('heading', { name: 'Campos extraídos y corrección', exact: true }).scrollIntoViewIfNeeded();
    await shot('06-revision');
  }, 28);
  await scene('Registrar la revisión', 'Tras comprobar los originales y los hallazgos, registramos el estado Revisado con una justificación. La acción queda vinculada a la identidad autenticada. Compras no tiene permiso para guardar esta revisión. Revisar el expediente no significa que las ofertas ambiguas hayan pasado a cumplir ni que se hayan enviado consultas a los proveedores.', async () => {
    await page.getByLabel('Estado de decisión').selectOption('reviewed');
    await page.getByLabel('Justificación de decisión').fill('DEMOSTRACIÓN: originales y citas revisados. B requiere aclaración de unidad/régimen; B y C no indican garantía. Sin comunicaciones enviadas.');
    await page.getByRole('button', { name: 'Registrar decisión', exact: true }).click();
    await expect(page.getByText('Revisión guardada con su identidad autenticada.', { exact: true })).toBeVisible();
    expect((await getRun()).review_state).toBe('reviewed');
    await page.getByRole('heading', { name: 'Registrar revisión humana', exact: true }).scrollIntoViewIfNeeded();
    await shot('07-revisado');
  });
  await scene('Decisión y reportes', 'En Decisión y reportes aprobamos la recomendación A con justificación humana, después de registrar Revisado. Esta aprobación no crea una orden de compra. Los reportes PDF, Excel, JSON y texto corresponden a versiones persistidas. Las consultas para aclarar faltantes siguen siendo borradores no enviados. El historial conserva la revisión y la decisión.', async () => {
    await stage('6. Decisión y reportes');
    await page.getByLabel('Estado de decisión').selectOption('recommendation_approved');
    await page.getByLabel('Justificación de decisión').fill('DEMOSTRACIÓN: se aprueba la recomendación A por precio y plazo entre ofertas elegibles. Aprobación humana del análisis; no constituye adjudicación ni orden de compra.');
    await page.getByRole('button', { name: 'Registrar decisión', exact: true }).click();
    await expect(page.getByText('Revisión guardada con su identidad autenticada.', { exact: true })).toBeVisible();
    expect((await getRun()).review_state).toBe('recommendation_approved');
    await page.getByRole('link', { name: 'Descargar reporte PDF', exact: true }).scrollIntoViewIfNeeded();
    for (const format of ['pdf', 'xlsx', 'json', 'txt']) {
      const href = await page.getByRole('link', { name: `Descargar reporte ${format === 'xlsx' ? 'Excel' : format.toUpperCase()}`, exact: true }).first().getAttribute('href');
      const response = await context.request.get(href);
      expect(response.ok()).toBeTruthy();
      writeFileSync(`${output}/Orinoco-reporte.${format}`, await response.body());
    }
    await shot('08-decision-reportes');
  }, 28);
  await scene('Asistente contextual', 'El asistente recibe automáticamente el proceso y el análisis que estamos viendo. Preguntamos qué datos faltan. La respuesta identifica las garantías ausentes y permite consultar fuentes y versión. Es un asistente extractivo y determinístico, de solo lectura: no usa un modelo conversacional, no modifica datos y no aprueba compras.', async () => {
    await page.getByText('Preguntar al asistente sobre este proceso', { exact: true }).click();
    await page.getByLabel('Pregunta', { exact: true }).fill('¿Qué datos faltan en las ofertas?');
    await page.getByRole('button', { name: 'Consultar asistente', exact: true }).click();
    await expect(page.getByRole('log')).toContainText('Llamadas IA: 0');
    await page.getByRole('log').scrollIntoViewIfNeeded();
    await shot('09-asistente');
  }, 26);
  await scene('Simulado y OpenAI real', 'Esta grabación demuestra lectura de PDF con parser simulado y cero llamadas reales. OpenAI es un modo separado que requiere selección explícita, credenciales y presupuesto. No fue ejecutado en esta entrega. La recomendación siempre requiere revisión humana. ProcureAI conserva evidencia, decisiones y reportes para una evaluación de compra trazable.', async () => {
    await stage('4. Comparación');
    await page.evaluate(() => window.scrollTo(0, 0));
    await expect(page.getByText('Extracción simulada · Sin LLM', { exact: true })).toBeVisible();
    await shot('10-cierre');
  });
  const run = await getRun();
  const evaluated = Object.fromEntries(run.result.evaluation.results.map(r => [r.offer_id, r]));
  expect(evaluated.B.technical_status).toBe('clarification_required');
  expect(evaluated.A2.duplicate_of).toBe('A');
  expect(evaluated.C.normalized_price_usd).toBe('187000.00');
  for (const doc of run.result.documents) {
    const response = await context.request.get(`/api/v1/documents/${doc.id}/original`);
    expect(createHash('sha256').update(await response.body()).digest('hex')).toBe(doc.sha256);
  }
  expect(run.drafts.every(d => d.status === 'draft_not_sent')).toBeTruthy();
  expect(errors).toEqual([]);
  writeFileSync(`${output}/capture-verification.json`, JSON.stringify({ version: '0.8.0', verified_at: new Date().toISOString(), project: 'procureai-video', base_url: baseURL, provider: run.provider, real_calls: run.metrics.reduce((n, m) => n + m.real_calls, 0), ranking: run.result.evaluation.ranking, review_state: run.review_state, revision: run.revision, original_hashes_verified: 4, drafts_not_sent: true, page_errors: errors, scenes }, null, 2));
} finally {
  await context.close();
  const video = await page.video().path();
  writeFileSync(`${privateOutput}/raw-video-path.txt`, video);
  await browser.close();
}
