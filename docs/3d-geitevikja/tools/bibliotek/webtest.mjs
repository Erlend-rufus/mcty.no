// Tar testbilder av web-ressursene i three.js. Kjøres fra repo-roten:
//
//   THREE_DIR=/sti/til/node_modules/three node docs/3d-geitevikja/tools/bibliotek/webtest.mjs [utmappe]
//
// Trenger playwright (Chromium) og full three.js fra npm. Siden under webtest/ er et verktøy
// og bruker ikke den slanke three-utgaven i assets/3d/vendor/.
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

const rot = process.cwd();
const three = process.env.THREE_DIR;
const ut = process.argv[2] || 'docs/3d-geitevikja/kontroll';
const require = createRequire(process.env.PLAYWRIGHT_FRA || import.meta.url);
const { chromium } = require('playwright');
const TYPER = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.wasm': 'application/wasm', '.hdr': 'application/octet-stream' };
const server = http.createServer(async (req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const fil = u.startsWith('/three/') ? path.join(three, u.slice(7)) : path.join(rot, u.endsWith('/') ? u + 'index.html' : u);
  try {
    const d = await readFile(fil);
    res.writeHead(200, { 'content-type': TYPER[path.extname(fil)] || 'application/octet-stream' });
    res.end(d);
  } catch { res.writeHead(404); res.end(); }
}).listen(0);
const port = server.address().port;
const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const side = await b.newPage({ viewport: { width: 1600, height: 900 } });
side.on('console', (m) => { if (m.type() !== 'log') console.log('konsoll:', m.text().slice(0, 1500)); });
side.on('pageerror', (e) => console.log('feil:', e.message));
const ekstra = process.env.WEBTEST_PARAM || '';
for (const [vis, himmel] of [['fra-sjosiden', 'ettermiddag'], ['fugleperspektiv', 'ettermiddag']]) {
  const t0 = Date.now();
  await side.goto(`http://localhost:${port}/docs/3d-geitevikja/tools/bibliotek/webtest/?vis=${vis}&himmel=${himmel}${ekstra}`);
  await side.waitForFunction('window.__klar === true', null, { timeout: 180000 });
  console.log(vis, JSON.stringify(await side.evaluate('window.__info')), ((Date.now() - t0) / 1000).toFixed(1), 's');
  await side.screenshot({ path: `${ut}/faseB-web-${vis}.jpg`, quality: 88 });
}
await b.close();
server.close();
