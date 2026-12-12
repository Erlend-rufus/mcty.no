/*
 * Kontroll av «Se i AR» (assets/3d/viser-ar.js) og AR-filene fra tools/lag_ar.py.
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8791 &
 *   node docs/3d-geitevikja/tools/test_ar.js http://localhost:8791 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Selve AR-visningen kan ikke testes her: AR Quick Look
 * og Scene Viewer finnes bare på telefon. Chromium svarer nei på
 * relList.supports('ar'), så iPhone-grenen testes med en overstyring av det svaret.
 */
const { chromium, devices } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8791').replace(/\/$/, '');
const UT = process.argv[3] || '.';
fs.mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
const SIDER = ['/prosjekter/geitevikja/', '/prosjekter/geitevikja/bolig/'];
let antallFeil = 0;
const ok = (n, c, x = '') => { if (!c) antallFeil++; console.log(c ? 'OK  ' : 'FEIL', n, x); };
const SOM_IOS = () => {
  const ekte = DOMTokenList.prototype.supports;
  DOMTokenList.prototype.supports = function (t) { return t === 'ar' ? true : ekte.call(this, t); };
};

async function ny(br, opt, sti, logg, init) {
  const ctx = await br.newContext(opt);
  if (init) await ctx.addInitScript(init);
  const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error') logg.feil.push(sti + ': ' + m.text()); });
  p.on('pageerror', (e) => logg.feil.push(sti + ': ' + e.message));
  p.on('request', (r) => { if (/\/assets\/3d\/ar\//.test(r.url())) logg.ar.push(r.url()); });
  await p.goto(B + sti, { waitUntil: 'networkidle' });
  return p;
}
const tilstand = (p) => p.evaluate(() => {
  const b = document.querySelector('[data-viser-ar]');
  const m = document.querySelector('[data-viser-ar-merknad]');
  const synlig = (e) => !!e && e.getClientRects().length > 0;
  return {
    blokk: synlig(b), merknad: synlig(m), status: b.querySelector('[data-ar-status]').textContent,
    lenker: [...b.querySelectorAll('a[data-ar-variant]')].map((a) => ({
      variant: a.dataset.arVariant, href: a.getAttribute('href'), rel: a.getAttribute('rel'), tekst: a.textContent.trim(),
      barn: a.childElementCount, forste: a.firstElementChild ? a.firstElementChild.tagName : null,
      hoyde: Math.round(a.getBoundingClientRect().height), fokus: a.tabIndex,
    })),
  };
});

(async () => {
  const br = await chromium.launch({ args: ARGS });
  const logg = { feil: [], ar: [] };

  for (const sti of SIDER) {
    console.log('\n' + sti);
    // --- skrivebord ---
    let p = await ny(br, { viewport: { width: 1280, height: 900 } }, sti, logg);
    let t = await tilstand(p);
    ok('skrivebord: knappene er skjult, merknaden vises', !t.blokk && t.merknad && t.lenker.every((l) => l.href === null));
    await p.screenshot({ path: path.join(UT, 'ar-skrivebord' + sti.replace(/\//g, '_') + '.png') });
    await p.context().close();

    // --- iPhone-emulering uten overstyring: Chromium kan ikke rel="ar" ---
    p = await ny(br, devices['iPhone 13'], sti, logg);
    t = await tilstand(p);
    ok('iPhone-emulering uten støtte for rel="ar": knappene er skjult', !t.blokk && t.merknad);
    await p.context().close();

    // --- iPhone med støtte for rel="ar" ---
    p = await ny(br, devices['iPhone 13'], sti, logg, SOM_IOS);
    t = await tilstand(p);
    ok('iPhone: knappene vises, merknaden er skjult', t.blokk && !t.merknad);
    ok('iPhone: rel="ar", ett barneelement som er et bilde', t.lenker.length === 2 && t.lenker.every((l) => l.rel === 'ar' && l.barn === 1 && l.forste === 'IMG'));
    ok('iPhone: lenkene peker på USDZ', /\/assets\/3d\/ar\/geitevikja-bord\.usdz$/.test(t.lenker[0].href) && /\/assets\/3d\/ar\/geitevikja-full\.usdz#allowsContentScaling=0$/.test(t.lenker[1].href), t.lenker.map((l) => l.href).join(' '));
    ok('iPhone: trykkflate minst 44 px, lenkene kan nås med tastatur', t.lenker.every((l) => l.hoyde >= 44 && l.fokus === 0), t.lenker.map((l) => l.hoyde).join(', '));
    const bilde = await p.evaluate(() => { const i = document.querySelector('[data-viser-ar] a img'); return { src: i.src, poster: document.querySelector('.viser-poster').currentSrc, alt: i.getAttribute('alt') }; });
    ok('iPhone: bildet i lenken er posteren som alt er lastet', bilde.src === bilde.poster && bilde.alt === '');
    await p.locator('[data-viser-ar]').scrollIntoViewIfNeeded();
    await p.screenshot({ path: path.join(UT, 'ar-iphone' + sti.replace(/\//g, '_') + '.png') });
    await p.context().close();

    // --- Android ---
    p = await ny(br, devices['Pixel 7'], sti, logg);
    t = await tilstand(p);
    ok('Android: knappene vises, merknaden er skjult', t.blokk && !t.merknad);
    const fil = (h) => new URLSearchParams(h.slice(h.indexOf('?') + 1, h.indexOf('#Intent'))).get('file');
    ok('Android: intent-lenke til Scene Viewer med full adresse til GLB',
      t.lenker.every((l) => l.href.startsWith('intent://arvr.google.com/scene-viewer/1.0?') && l.href.endsWith(';end;') && l.rel === null && l.barn === 0) &&
      fil(t.lenker[0].href) === B + '/assets/3d/ar/geitevikja-bord.glb' && fil(t.lenker[1].href) === B + '/assets/3d/ar/geitevikja-full.glb',
      fil(t.lenker[0].href));
    ok('Android: full størrelse er låst, bordmodellen kan skaleres', /resizable=false/.test(t.lenker[1].href) && !/resizable/.test(t.lenker[0].href));
    ok('Android: reserveadresse tilbake til siden', t.lenker[0].href.includes('S.browser_fallback_url=' + encodeURIComponent(B + sti + '#ar-utilgjengelig')));
    await p.locator('[data-viser-ar]').scrollIntoViewIfNeeded();
    await p.screenshot({ path: path.join(UT, 'ar-android' + sti.replace(/\//g, '_') + '.png') });
    await p.context().close();

    // --- Android, sendt tilbake fra Scene Viewer ---
    p = await ny(br, devices['Pixel 7'], sti + '#ar-utilgjengelig', logg);
    t = await tilstand(p);
    ok('Android: melding når AR ikke kunne åpnes', t.status.startsWith('AR kunne ikke åpnes') && !(await p.evaluate(() => location.hash)), t.status);
    await p.context().close();
  }

  ok('ingen AR-fil ble hentet før trykk', logg.ar.length === 0, logg.ar.join(' '));
  ok('ingen feil i konsollen', logg.feil.length === 0, logg.feil.join(' | '));

  // --- AR-filene: GLB åpnes i three.js, begge formater finnes på serveren ---
  console.log('\nAR-filene');
  const p = await ny(br, { viewport: { width: 1200, height: 800 }, deviceScaleFactor: 1 }, SIDER[0], { feil: logg.feil, ar: [] });
  for (const variant of ['bord', 'full']) {
    const r = await p.evaluate(async (variant) => {
      const T = await import('/assets/3d/vendor/three-viser.min.js');
      const g = await new T.GLTFLoader().loadAsync('/assets/3d/ar/geitevikja-' + variant + '.glb');
      const boks = new T.Box3().setFromObject(g.scene);
      const s = boks.getSize(new T.Vector3());
      let nett = 0, trekanter = 0, normaler = true;
      const mat = new Set();
      g.scene.traverse((o) => { if (o.isMesh) { nett++; trekanter += o.geometry.index.count / 3; normaler = normaler && !!o.geometry.attributes.normal; mat.add(o.material.name); } });
      const c = document.createElement('canvas'); c.width = 1200; c.height = 800;
      const rn = new T.WebGLRenderer({ canvas: c, antialias: true });
      const scene = new T.Scene(); scene.background = new T.Color(0x9aa3a8);
      scene.add(new T.HemisphereLight(0xffffff, 0x666655, 1.6));
      const sol = new T.DirectionalLight(0xffffff, 2); sol.position.set(-1, 2, 1.5); scene.add(sol);
      scene.add(g.scene);
      const k = new T.PerspectiveCamera(35, 1.5, s.x / 100, s.x * 10);
      k.position.set(-s.x * 0.75, s.x * 0.55, s.x * 0.8); k.lookAt(0, s.y / 3, 0);
      rn.render(scene, k);
      const usdz = await fetch('/assets/3d/ar/geitevikja-' + variant + '.usdz', { method: 'HEAD' });
      return { s: [s.x, s.y, s.z], min: boks.min.y, nett, trekanter, normaler, mat: [...mat], png: c.toDataURL('image/png'), usdz: usdz.status };
    }, variant);
    fs.writeFileSync(path.join(UT, 'ar-glb-' + variant + '.png'), Buffer.from(r.png.split(',')[1], 'base64'));
    const f = variant === 'bord' ? 100 : 1;
    ok(variant + ': GLB åpnes i three.js uten Draco-dekoder', r.nett > 0 && r.normaler, r.nett + ' nett, ' + r.trekanter + ' trekanter, materialer: ' + r.mat.join(' '));
    ok(variant + ': y opp, laveste punkt på y = 0, målestokk 1:' + f, Math.abs(r.min) < 1e-4 && r.s[1] < r.s[2] && r.s[0] * f > 50 && r.s[0] * f < 60, r.s.map((v) => v.toFixed(3)).join(' x ') + ' m');
    ok(variant + ': USDZ finnes på serveren', r.usdz === 200);
  }
  await br.close();
  console.log(antallFeil ? '\n' + antallFeil + ' FEIL' : '\nAlt OK');
  process.exit(antallFeil ? 1 : 0);
})();
