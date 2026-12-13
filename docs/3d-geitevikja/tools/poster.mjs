#!/usr/bin/env node
/*
 * Tar posterbildet til 3D-viseren fra viseren selv, slik at bildet og modellen
 * alltid kommer fra samme geometri.
 *
 * Bruk (fra repo-roten, med en lokal webserver på port 8765):
 *   python3 -m http.server 8765 &
 *   node docs/3d-geitevikja/tools/poster.mjs http://localhost:8765/prosjekter/geitevikja/ assets/3d/geitevikja-poster.jpg
 *
 * Krever Playwright med Chromium. Bildet blir 1600 x 900 i standard utsiktspunkt.
 */
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const [url, ut, kvalitet = '0.82'] = process.argv.slice(2);
if (!url || !ut) {
  console.error('Bruk: poster.mjs <url til prosjektsiden> <ut.jpg> [kvalitet 0 til 1]');
  process.exit(2);
}
const nettleser = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const side = await nettleser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
await side.goto(url, { waitUntil: 'load' });
/* Posteren tas med høyeste kvalitetsprofil. Med programvare-GL ville viseren ellers valgt den laveste. */
await side.evaluate(() => { document.querySelector('[data-viser]').dataset.kvalitet = 'hoy'; });
await side.click('.viser-start');
await side.waitForSelector('.viser--aktiv', { timeout: 120000 });
/* Omgivelser, trær, teksturer og himmel lastes etter hovedmodellen. Posteren skal ha alt med. */
await side.evaluate(() => document.querySelector('[data-viser]').omgivelser);
await side.evaluate(() => document.querySelector('[data-viser]').viserAlt);
await side.evaluate(() => {
  document.querySelector('.viser-flate').style.cssText =
    'position:fixed;inset:0;width:1600px;height:900px;max-height:none;aspect-ratio:auto;z-index:99;border:0';
});
await side.waitForTimeout(2500);
const data = await side.evaluate((q) => {
  const v = document.querySelector('[data-viser]').viser;
  v.renderer.render(v.scene, v.kamera);
  return v.renderer.domElement.toDataURL('image/jpeg', q);
}, Number(kvalitet));
const bytes = Buffer.from(data.split(',')[1], 'base64');
writeFileSync(ut, bytes);
console.log(`Skrev ${ut} (${Math.round(bytes.length / 1024)} kB)`);
await nettleser.close();
