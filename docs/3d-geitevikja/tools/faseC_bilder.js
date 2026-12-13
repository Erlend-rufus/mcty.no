/*
 * Kontrollbilder og målinger av 3D-viseren i nettleser (Fase C, sanntid).
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8837 &
 *   node docs/3d-geitevikja/tools/faseC_bilder.js http://localhost:8837 <utmappe> <forstavelse> [bare=fugl,sjo] [enhet=skrivebord|mobil] [kvalitet=hoy|middels|lav]
 *
 * Tar bilder fra de tre utsiktspunktene, en terrasse i øyehøyde og «Gå inn», på skrivebord
 * og med iPhone-emulering. Skriver også ut trekanter, tegnekall og bildetid per visning.
 * Krever Playwright med Chromium. Tallene for bildetid gjelder programvaretegning
 * (SwiftShader) og er bare egnet til å sammenligne før og etter på samme maskin.
 */
const { chromium, devices } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const B = (process.argv[2] || 'http://localhost:8837').replace(/\/$/, '');
const UT = process.argv[3] || '.';
const PRE = process.argv[4] || 'faseC-web';
const valg = Object.fromEntries(process.argv.slice(5).map((a) => a.split('=')));
const BARE = valg.bare ? valg.bare.split(',') : null;
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
fs.mkdirSync(UT, { recursive: true });

const ENHETER = [
  ['skrivebord', { viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1 }],
  ['mobil', { ...devices['iPhone 13'] }],
].filter(([n]) => !valg.enhet || valg.enhet === n);

const VISNINGER = [
  ['fugl', { punkt: 'fugl' }],
  ['sjo', { punkt: 'sjo' }],
  ['parkering', { punkt: 'parkering' }],
  ['fugl-sol', { punkt: 'fugl', sol: true }],
  ['terrasse', { oye: 'hus-nedre-a-terrasse', sol: true }],
  ['terrasse-ovre', { oye: 'hus-ovre-b-terrasse' }],
  ['inne', { inne: true }],
].filter(([n]) => !BARE || BARE.includes(n));

(async () => {
  const br = await chromium.launch({ args: ARGS });
  const maalinger = [];
  for (const [enhet, opt] of ENHETER) {
    const ctx = await br.newContext(opt);
    const p = await ctx.newPage();
    const feil = [];
    p.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/ReadPixels/.test(m.text())) feil.push(m.type() + ': ' + m.text()); });
    p.on('pageerror', (e) => feil.push('pageerror: ' + e.message));
    await p.goto(B + '/prosjekter/geitevikja/', { waitUntil: 'load' });
    /* kvalitet=hoy|middels|lav låser profilen, ellers velger viseren selv. */
    if (valg.kvalitet) await p.evaluate((k) => { document.querySelector('[data-viser]').dataset.kvalitet = k; }, valg.kvalitet);
    const t0 = Date.now();
    await p.click('.viser-start');
    await p.waitForSelector('.viser--aktiv', { timeout: 120000 });
    const tBrukbar = Date.now() - t0;
    await p.evaluate(() => document.querySelector('[data-viser]').omgivelser);
    /* Fase C: alt av trær, teksturer og himmel er lastet når dette løftet er oppfylt. */
    await p.evaluate(() => { const r = document.querySelector('[data-viser]'); return r.viserAlt || null; });
    const tAlt = Date.now() - t0;
    await p.waitForTimeout(800);
    for (const [navn, v] of VISNINGER) {
      await p.evaluate(async (v) => {
        const rot = document.querySelector('[data-viser]');
        const vis = rot.viser;
        if (rot.solstyring) rot.solstyring.sla(!!v.sol);
        if (v.punkt) vis.gaTil(vis.punkter.find((u) => u.id === v.punkt), true);
        if (v.oye) {
          const s = rot.querySelector('.viser-oye select');
          s.value = v.oye;
          s.dispatchEvent(new Event('change'));
        }
        if (v.inne) rot.querySelector('.viser-inne .viser-valg').click();
      }, v);
      await p.waitForTimeout(v.inne ? 5000 : v.oye ? 3500 : 1200);
      const m = await p.evaluate(async () => {
        const rot = document.querySelector('[data-viser]');
        const vis = rot.viser;
        const r = vis.renderer;
        const tegn = () => r.render(vis.scene, vis.kamera);
        tegn();
        const gl = r.getContext();
        const tider = [];
        const px = new Uint8Array(4);
        for (let i = 0; i < 6; i++) {
          const a = performance.now();
          tegn();
          gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); /* tvinger tegningen ferdig */
          tider.push(performance.now() - a);
        }
        tider.sort((a, b) => a - b);
        tegn();
        const info = { trekanter: r.info.render.triangles, kall: r.info.render.calls, ms: Math.round(tider[2] * 10) / 10,
          b: r.domElement.width, h: r.domElement.height, profil: rot.viserKvalitet ? rot.viserKvalitet().navn : '' };
        return { info, bilde: r.domElement.toDataURL('image/jpeg', 0.86) };
      });
      const fil = path.join(UT, `${PRE}-${navn}-${enhet}.jpg`);
      fs.writeFileSync(fil, Buffer.from(m.bilde.split(',')[1], 'base64'));
      maalinger.push({ enhet, navn, ...m.info });
      console.log(enhet.padEnd(11), navn.padEnd(14), JSON.stringify(m.info));
      if (v.inne) await p.evaluate(() => document.querySelector('[data-viser] .viser-inne-ut').click());
    }
    console.log(enhet, 'brukbar etter', tBrukbar, 'ms, alt lastet etter', tAlt, 'ms');
    if (feil.length) console.log(enhet, 'KONSOLL:', [...new Set(feil)].slice(0, 12).join('\n  '));
    await ctx.close();
  }
  fs.writeFileSync(path.join(UT, `${PRE}-maalinger.json`), JSON.stringify(maalinger, null, 1));
  await br.close();
})();
