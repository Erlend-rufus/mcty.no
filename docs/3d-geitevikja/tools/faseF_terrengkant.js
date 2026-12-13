/*
 * Kontrollbilder av terrengkanten mot støttemurene i 3D-viseren (fase F).
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8791 &
 *   node docs/3d-geitevikja/tools/faseF_terrengkant.js http://localhost:8791 <utmappe> <for|etter>
 *
 * Kameraene står fast i modellkoordinater (x øst, y kote, z sør, meter fra modellorigo), så
 * bildene før og etter kan legges ved siden av hverandre. Trær og lav vekst skjules, for de
 * dekker ellers kanten. Krever Playwright med Chromium.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const B = (process.argv[2] || 'http://localhost:8791').replace(/\/$/, '');
const UT = process.argv[3] || '.';
const PRE = process.argv[4] || 'etter';
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
fs.mkdirSync(UT, { recursive: true });

/* [navn, kamera, sikte, bildevinkel] */
const VISNINGER = [
  ['nedre-mur3', [-3.0, 25.2, 14.0], [3.5, 23.9, 8.0], 40],    /* fra nedre platå mot mur 3, som går på skrå i rutenettet */
  ['nedre-mur2', [-3.0, 25.3, -8.0], [3.2, 23.8, -11.8], 40],  /* fra nedre platå mot buen i mur 2 */
  ['ovre-mur3', [5.4, 26.5, 3.8], [7.4, 24.2, 9.9], 40],       /* fra øvre platå ned på mur 3 */
  ['ovre-mur2', [6.0, 26.4, -6.0], [2.6, 24.2, -11.5], 40],    /* fra øvre platå ned på buen i mur 2 */
  ['vest', [-26.0, 24.5, -12.0], [-18.5, 22.4, 2.0], 40],      /* utenfra mot muren langs nedre platå i vest */
  ['nord', [16.0, 28.0, -26.0], [10.0, 24.3, -15.5], 40],      /* utenfra mot muren langs øvre platå i nord */
];

(async () => {
  const br = await chromium.launch({ args: ARGS });
  const ctx = await br.newContext({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  const feil = [];
  p.on('console', (m) => { if (m.type() === 'error') feil.push(m.text()); });
  p.on('pageerror', (e) => feil.push('pageerror: ' + e.message));
  await p.goto(B + '/prosjekter/geitevikja/', { waitUntil: 'load' });
  await p.evaluate(() => { document.querySelector('[data-viser]').dataset.kvalitet = 'hoy'; });
  await p.click('.viser-start');
  await p.waitForSelector('.viser--aktiv', { timeout: 120000 });
  await p.evaluate(() => { const r = document.querySelector('[data-viser]'); return r.viserAlt || r.omgivelser || null; });
  await p.waitForTimeout(1500);
  for (const [navn, pos, mal, fov] of VISNINGER) {
    const bilde = await p.evaluate(async ([pos, mal, fov]) => {
      const rot = document.querySelector('[data-viser]');
      const vis = rot.viser;
      /* Alt som ikke er hus, mur eller terreng fra bygg_modell.py skjules: trær, kratt og lav vekst. */
      vis.scene.traverse((o) => {
        if ((o.isInstancedMesh || o.isPoints) && !o.userData.faseF) { o.userData.faseF = 1; o.visible = false; }
      });
      vis.kamera.position.set(...pos);
      vis.styring.target.set(...mal);
      vis.kamera.fov = fov;
      vis.kamera.near = 0.15;
      vis.kamera.updateProjectionMatrix();
      vis.kamera.lookAt(...mal);
      vis.kamera.updateMatrixWorld(true);
      const r = vis.renderer;
      for (let i = 0; i < 3; i++) { r.render(vis.scene, vis.kamera); await new Promise((f) => requestAnimationFrame(f)); }
      vis.kamera.position.set(...pos);
      vis.kamera.lookAt(...mal);
      vis.kamera.updateMatrixWorld(true);
      r.render(vis.scene, vis.kamera);
      return r.domElement.toDataURL('image/jpeg', 0.84);
    }, [pos, mal, fov]);
    const fil = path.join(UT, `faseF-terrengkant-${PRE}-${navn}.jpg`);
    fs.writeFileSync(fil, Buffer.from(bilde.split(',')[1], 'base64'));
    console.log(fil, fs.statSync(fil).size, 'byte');
  }
  if (feil.length) console.log('KONSOLL:', [...new Set(feil)].slice(0, 8).join('\n  '));
  await br.close();
})();
