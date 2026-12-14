/* Tegner MCTY-merket (favicon.svg fra nettsiden) som PNG til sluttbildet i filmen.
 *   node lag_logo.js <favicon.svg> <ut.png> [bredde i bildepunkter] */
const fs = require('fs');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { ({ chromium } = require('/opt/node-tools/node_modules/playwright')); }
(async () => {
  const [inn, ut, px = '960'] = process.argv.slice(2);
  const svg = fs.readFileSync(inn, 'utf8');
  const br = await chromium.launch();
  const p = await br.newPage({ viewport: { width: +px, height: +px }, deviceScaleFactor: 1 });
  await p.setContent(`<html><body style="margin:0;background:#0B0A09">${svg.replace('<svg', `<svg style="display:block;width:${px}px;height:${px}px"`)}</body></html>`);
  await p.screenshot({ path: ut });
  await br.close();
})().catch((e) => { console.error(e); process.exit(1); });
