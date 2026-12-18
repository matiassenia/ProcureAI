import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { mkdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const require = createRequire(resolve('frontend/package.json'));
const { chromium, expect } = require('@playwright/test');
const browser = await chromium.launch();
mkdirSync('docs/pdf', { recursive: true });
try {
  const page = await browser.newPage();
  for (const name of ['EVALUATOR', 'USER_MANUAL', 'TECHNICAL_MANUAL']) {
    await page.goto(pathToFileURL(resolve(`.local/presentation/${name}.html`)).href);
    await page.evaluate(() => document.fonts.ready);
    expect(await page.locator('img').evaluateAll(images => images.every(i => i.complete && i.naturalWidth > 0))).toBeTruthy();
    await page.pdf({ path: `docs/pdf/${name}-v0.8.0.pdf`, format: 'A4', printBackground: true,
      displayHeaderFooter: true, preferCSSPageSize: true,
      headerTemplate: '<div style="font-family:Arial;font-size:8px;color:#607584;width:100%;margin:0 17mm">PROCUREAI / v0.8.0 · Documentación de entrega</div>',
      footerTemplate: '<div style="font-family:Arial;font-size:8px;color:#607584;width:100%;margin:0 17mm;display:flex;justify-content:space-between"><span>Orinoco · Caso ficticio · Revisión humana obligatoria</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>' });
    console.log(`PDF impreso: ${name}`);
  }
} finally { await browser.close(); }
