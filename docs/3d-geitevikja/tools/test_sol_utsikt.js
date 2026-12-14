/*
 * Kontroll av sol og skygge (assets/3d/viser-sol.js) og utsiktspunktene i øyehøyde
 * (assets/3d/viser.js) i nettleseren.
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8765 &
 *   node docs/3d-geitevikja/tools/test_sol_utsikt.js http://localhost:8765 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Regnestykkene for solas posisjon testes for seg i
 * test_sol.mjs. Her testes det som skjer i viseren: at skyggekartet stemmer med stråler
 * regnet for hånd, at kameraene står der dataene sier, tastatur, mobil, redusert
 * bevegelse, kildelag og kommentarer samtidig, vekten, trærne, kvalitetsprofilene og
 * taket for trekanter og tegnekall (fase C, se FASE-C-web.md).
 */
const { chromium, devices } = require('playwright');
const zlib = require('node:zlib');
const fs = require('node:fs');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8765').replace(/\/$/, '');
const UT = process.argv[3] || '.';
fs.mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
let antallFeil = 0;
const ok = (navn, c, x = '') => { if (!c) antallFeil += 1; console.log(c ? 'OK  ' : 'FEIL', navn, x); };
const STOY = /ReadPixels/; /* advarsel fra testens egen avlesning av bildet */

async function apne(br, opt, sti = '/prosjekter/geitevikja/', kvalitet = '') {
  const ctx = await br.newContext(opt);
  const p = await ctx.newPage();
  const feil = [];
  const hentet = [];
  p.on('console', (m) => { if ((m.type() === 'error' || m.type() === 'warning') && !STOY.test(m.text())) feil.push(m.type() + ': ' + m.text()); });
  p.on('pageerror', (e) => feil.push('pageerror: ' + e.message + ' ' + String(e.stack).split('\n').slice(1, 4).join(' ')));
  p.on('response', async (r) => { const t = Date.now(); try { hentet.push({ url: r.url(), t, gz: zlib.gzipSync(await r.body(), { level: 9 }).length }); } catch (e) { /* omdirigering */ } });
  await p.goto(B + sti, { waitUntil: 'load' });
  await p.waitForTimeout(300);
  const for3d = hentet.length;
  /* Kvalitetsprofilen velges ellers automatisk. Med programvare-GL blir den lav. */
  if (kvalitet) await p.evaluate((k) => { document.querySelector('[data-viser]').dataset.kvalitet = k; }, kvalitet);
  await p.click('.viser-start');
  await p.waitForSelector('.viser--aktiv', { timeout: 120000 });
  const brukbar = Date.now(); /* modellen kan brukes. Trær, teksturer og himmel kommer etterpå */
  await p.evaluate(() => document.querySelector('[data-viser]').omgivelser);
  await p.waitForFunction(() => !!document.querySelector('[data-viser]').solstyring, null, { timeout: 30000 });
  /* Steg to: trær, teksturer og himmel. Testene under gjelder viseren med alt lastet. */
  await p.evaluate(() => document.querySelector('[data-viser]').viserAlt);
  await p.waitForTimeout(500);
  return { ctx, p, feil, hentet, for3d, brukbar };
}
/*
 * Vekt etter trykk: alt 3D-visningen har hentet siden startknappen, også teksturer, himmel,
 * trær og interiøret som øyehøyde henter. Sidens egne bilder (stillbilder, film, plakat),
 * som nettleseren henter når de rulles inn, er ikke en del av 3D-visningen.
 */
const vekt = (hentet, for3d, brukbar) => {
  const i3d = (h) => h.url.startsWith(B) && /\/assets\/3d\/|\/data\//.test(h.url) && !/\/assets\/3d\/(stills|film)\/|geitevikja-poster/.test(h.url);
  const alle = hentet.slice(for3d).filter(i3d);
  const liste = (l) => l.map((h) => h.url.split('/').pop() + ' ' + (h.gz / 1000).toFixed(1)).join(', ');
  const sum = (l) => l.reduce((a, h) => a + h.gz, 0);
  const forBruk = alle.filter((h) => h.t <= brukbar);
  return { sum: sum(alle), sumBruk: sum(forBruk), forBruk: liste(forBruk), etterpa: liste(alle.filter((h) => h.t > brukbar)) };
};
const bilde = async (p, navn) => { await p.waitForTimeout(600); await p.locator('.viser-flate').screenshot({ path: path.join(UT, navn), type: 'jpeg', quality: 86 }); };
const sett = (p, mnd, dag, min) => p.evaluate(([mnd, dag, min]) => {
  const r = document.querySelector('[data-viser]');
  r.solstyring.sett({ ar: 2026, maned: mnd, dag }, min);
  return { asimut: r.sol.asimut, hoyde: r.sol.hoyde, kart: r.sol.kart };
}, [mnd, dag, min]);
/* Kamera rett over bebyggelsen, nord opp i bildet. */
const ovenfra = (p, h) => p.evaluate((h) => {
  const v = document.querySelector('[data-viser]').viserTillegg;
  v.friKamera(); v.styring.maxDistance = 1e4;
  v.kamera.position.set(v.midt.x, v.midt.y + h, v.midt.z + 0.01); v.styring.target.copy(v.midt); v.styring.update(); v.tegn();
}, h);
const fugl = (p) => p.click('[data-viser-utsikt] [data-id="fugl"]');
/*
 * Til et utsiktspunkt i øyehøyde. Kameraet er framme når det er låst til punktet og
 * interiøret vises. Bildetiden varierer mye med programvare-GL, så det ventes på
 * tilstanden og ikke bare på klokka. Kommer kameraet aldri fram, feiler kontrollene etterpå.
 */
const tilOye = async (p, id, ms = 1300) => {
  await p.selectOption('.viser-oye select', id);
  await p.waitForFunction(() => {
    const v = document.querySelector('[data-viser]').viserTillegg;
    /* Under bevegelsen er grensene løst opp (maxDistance er uendelig). Framme er avstanden låst til 0,1 m. */
    return !!v.oye() && v.styring.maxDistance === 0.1 && Math.abs(v.kamera.position.distanceTo(v.styring.target) - 0.1) < 1e-6 && v.inne.some((o) => o.visible);
  }, null, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(ms);
};

/*
 * Skyggekartet mot stråler. For tilfeldige punkter sett rett ovenfra: er punktet i skygge
 * ifølge en stråle mot sola (three.js sin Raycaster, alle trekanter), og er bildepunktet
 * mørkere med skygger enn uten? Punkter som vender bort fra sola er like mørke uansett
 * og holdes utenfor.
 *
 * Kontrollen gjøres med det målte kronetaket vist og de tegnede trærne skjult
 * (viserTraer.vis(false)). Det er kronetaket solstudien regner terrassenes soltider mot,
 * og trærne er instanser uten trekanter en stråle kan treffe. At de tegnede trærne
 * kaster skygge, kontrolleres for seg i treskygger() under.
 */
const kartMotStraler = (p) => p.evaluate(async () => {
  const rot = document.querySelector('[data-viser]'); const v = rot.viserTillegg; const T = v.T;
  const og = await rot.omgivelser; const masker = [];
  const traer = rot.viserTraer; if (traer) traer.vis(false);
  v.scene.traverse((o) => { if (o.isMesh && o.visible && o.castShadow) masker.push(o); });
  const alle = []; v.scene.traverse((o) => { if (o.isMesh && o.visible) alle.push(o); });
  const [dx, dy, dz] = [0, 1, 2].map((i) => v.sol.position.clone().sub(v.sol.target.position).normalize().getComponent(i));
  const mot = new T.Vector3(dx, dy, dz);
  const gl = v.renderer.getContext(); const w = gl.drawingBufferWidth; const h = gl.drawingBufferHeight;
  const les = () => { v.renderer.render(v.scene, v.kamera); const b = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, b); return b; };
  const med = les();
  v.sol.castShadow = false; const uten = les(); v.sol.castShadow = true; v.renderer.render(v.scene, v.kamera);
  const ray = new T.Raycaster(); const ned = new T.Raycaster();
  const prove = rot.solstyring.skygget();
  let s = 12345; const rnd = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
  const ut = { punkter: 0, enige: 0, kartSkyggeStraleSol: 0, kartSolStraleSkygge: 0, iSkygge: 0, proveUlik: 0, uenige: [] };
  /* 1300 forsøk. Med sterkere sollys (fase C) regnes flere punkter som skyggekant og holdes utenfor, så det trengs flere forsøk for like mange punkter. */
  for (let i = 0; i < 1300; i += 1) {
    const px = Math.floor(rnd() * (w - 40)) + 20; const py = Math.floor(rnd() * (h - 40)) + 20;
    ned.setFromCamera(new T.Vector2((px + 0.5) / w * 2 - 1, (py + 0.5) / h * 2 - 1), v.kamera);
    const t = ned.intersectObjects(alle, false)[0];
    if (!t || !t.face || t.object.material.transparent) continue;
    if (t.point.distanceTo(v.midt) > rot.sol.R * 0.9) continue; /* bare innenfor skyggekartet */
    const nrm = t.face.normal.clone().transformDirection(t.object.matrixWorld);
    if (nrm.y < 0) nrm.negate();
    if (nrm.dot(mot) < 0.15) continue; /* vender bort fra sola, eller nesten */
    const pkt = t.point.clone().addScaledVector(nrm, 0.06);
    ray.set(pkt, mot);
    const straleSkygge = ray.intersectObjects(masker, false).length > 0;
    if (prove(pkt, [dx, dy, dz]) !== straleSkygge) ut.proveUlik += 1;
    /* Nabolaget 5 x 5: kanten av en skygge er uskarp, så punkter på kanten telles ikke. */
    let lavest = 9; let hoyest = 0;
    for (let ax = -2; ax <= 2; ax += 1) for (let ay = -2; ay <= 2; ay += 1) {
      const k = ((py + ay) * w + px + ax) * 4;
      const f = (med[k] + med[k + 1] + med[k + 2] + 1) / (uten[k] + uten[k + 1] + uten[k + 2] + 1);
      lavest = Math.min(lavest, f); hoyest = Math.max(hoyest, f);
    }
    if (hoyest - lavest > 0.04) continue;
    const kartSkygge = hoyest < 0.97;
    ut.punkter += 1;
    if (straleSkygge) ut.iSkygge += 1;
    if (kartSkygge === straleSkygge) ut.enige += 1;
    else { if (kartSkygge) ut.kartSkyggeStraleSol += 1; else ut.kartSolStraleSkygge += 1; if (ut.uenige.length < 4) ut.uenige.push(t.object.name + ' ' + t.point.toArray().map((x) => x.toFixed(1)).join(',')); }
  }
  if (traer) { traer.vis(true); v.renderer.render(v.scene, v.kamera); }
  return ut;
});
/*
 * De tegnede trærne i skyggekartet. Samme bilde med og uten trærnes skyggekastere: hvor
 * stor del av bildet blir mørkere? Sier også om kronetaket er skjult og trærne lastet.
 */
const treskygger = (p) => p.evaluate(async () => {
  const rot = document.querySelector('[data-viser]'); const v = rot.viserTillegg;
  const gl = v.renderer.getContext(); const w = gl.drawingBufferWidth; const h = gl.drawingBufferHeight;
  const les = () => { v.renderer.render(v.scene, v.kamera); const b = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, b); return b; };
  const kastere = []; v.scene.traverse((o) => { if (o.isInstancedMesh && o.castShadow && /-skygge$/.test(o.name)) kastere.push(o); });
  const med = les();
  kastere.forEach((o) => { o.visible = false; }); const uten = les();
  kastere.forEach((o) => { o.visible = true; }); v.renderer.render(v.scene, v.kamera);
  let morkere = 0;
  for (let i = 0; i < med.length; i += 4) if (med[i] + med[i + 1] + med[i + 2] < (uten[i] + uten[i + 1] + uten[i + 2]) * 0.92 - 3) morkere += 1;
  const st = rot.viserTraer.status();
  const kronetak = []; v.scene.traverse((o) => { if (o.isMesh && o.userData.objekt === 'omgivelser' && o.userData.materiale === 'vegetasjon') kronetak.push(o.visible); });
  return { andel: morkere / (med.length / 4), kastere: kastere.length, status: st, kronetakSynlig: kronetak.some(Boolean) };
});

(async () => {
  const br = await chromium.launch({ args: ARGS });

  /* ---------- 1. Skrivebord: sol ---------- */
  let { ctx, p, feil, hentet, for3d, brukbar } = await apne(br, { viewport: { width: 1280, height: 900 } });
  const tunge = hentet.slice(0, for3d).filter((h) => /\.glb|three-viser|draco|viser-sol/.test(h.url));
  ok('ingen 3D lastet før trykk', tunge.length === 0, tunge.map((h) => h.url).join(' '));
  const uten = await p.evaluate(async () => {
    const r = document.querySelector('[data-viser]'); const og = await r.omgivelser; let kaster = 0; og.traverse((o) => { if (o.isMesh && o.castShadow) kaster += 1; });
    const l = r.viserTillegg.sol; const c = l.shadow.camera;
    return { kaster, pos: l.position.toArray(), kart: l.shadow.mapSize.x, int: l.intensity, bias: l.shadow.bias, ramme: [c.left, c.right, c.top, c.bottom, c.near, c.far] };
  });
  ok('før sol er slått på: omgivelsene kaster ikke skygge, lyset står som før', uten.kaster === 0, JSON.stringify(uten));
  const bryter = p.locator('.viser-sol > button');
  await bryter.focus(); await p.keyboard.press('Enter');
  ok('bryteren virker med tastatur', await bryter.getAttribute('aria-pressed') === 'true' && await p.locator('.viser-solfelt').isVisible());
  const merket = await p.evaluate(() => [...document.querySelectorAll('.viser-solfelt input')].every((i) => document.querySelector('label[for="' + i.id + '"]')) && !!document.querySelector('.viser-oye select').labels.length);
  ok('dato, klokkeslett og utsiktsvelger har label', merket);
  /* Fase K: på bred skjerm står dato og klokkeslett i kontrollene som før. */
  ok('bred skjerm: feltet under 3D-vinduet er skjult, glidebryteren står i kontrollene', await p.locator('.viser-soldokk').isHidden() && await p.locator('.viser-solfelt .viser-glider').count() === 1 && await p.locator('.viser-soldokk-info').isHidden());
  const pa = await p.evaluate(async () => { const r = document.querySelector('[data-viser]'); const og = await r.omgivelser; const n = []; og.traverse((o) => { if (o.isMesh && o.castShadow) n.push(o.userData.materiale); }); return { n, kart: r.sol.kart, R: r.sol.R }; });
  ok('med sol: terreng, fjernterreng, vegetasjon og nabobygg kaster skygge', ['terreng', 'fjernterreng', 'vegetasjon', 'nabobygg'].every((x) => pa.n.includes(x)) && !pa.n.includes('sjo'), JSON.stringify(pa));

  /* Tastatur på glidebryteren og hurtigvalgene */
  await p.locator('.viser-glider').focus();
  const for_ = await p.locator('.viser-glider').inputValue();
  await p.keyboard.press('ArrowRight'); await p.keyboard.press('ArrowRight');
  const etter = await p.locator('.viser-glider').inputValue();
  ok('piltast flytter klokkeslettet 5 minutter per trykk', +etter - +for_ === 10, for_ + ' til ' + etter + ', ' + await p.locator('.viser-glider').getAttribute('aria-valuetext'));
  await p.locator('.viser-solfelt .viser-knapper button', { hasText: '21. desember' }).click();
  ok('hurtigvalg setter datoen', (await p.locator('.viser-solfelt input[type=date]').inputValue()).endsWith('-12-21'));
  await p.locator('.viser-solfelt input[type=date]').fill('2027-05-17');
  await p.locator('.viser-solfelt input[type=date]').dispatchEvent('change');
  ok('fritt valgt dato', /17\. mai/.test(await p.locator('.viser-solstatus').textContent()), await p.locator('.viser-solstatus').textContent());
  await sett(p, 12, 21, 60);
  const natt = await p.evaluate(() => ({ t: document.querySelector('.viser-solstatus').textContent, int: document.querySelector('[data-viser]').viserTillegg.sol.intensity }));
  ok('sola under horisonten: sagt i teksten, og retningslyset er av', /under horisonten/.test(natt.t) && natt.int === 0, natt.t);

  /* Skyggebilder, sett rett ovenfra med nord opp, og kartet mot stråler */
  const tider = [['vinter-middag', 12, 21, 750], ['sommer-morgen', 6, 21, 420], ['sommer-kveld', 6, 21, 1200], ['jevndogn-middag', 3, 21, 750], ['sommer-ettermiddag', 6, 21, 900]];
  for (const [navn, mnd, dag, min] of tider) {
    await ovenfra(p, 150);
    const s = await sett(p, mnd, dag, min);
    await bilde(p, 'fase8-sol-' + navn + '-ovenfra.jpg');
    const k = await kartMotStraler(p);
    const andel = k.punkter ? k.enige / k.punkter : 0;
    ok('skyggekart mot stråler, ' + navn + ' (sol ' + s.asimut.toFixed(0) + '°, ' + s.hoyde.toFixed(1) + '° høyt)', andel >= 0.97 && k.punkter > 150 && k.proveUlik <= k.punkter * 0.01,
      k.enige + ' av ' + k.punkter + ' punkter enige (' + (andel * 100).toFixed(1) + ' %), ' + k.iSkygge + ' i skygge, kart skygge/stråle sol ' + k.kartSkyggeStraleSol + ', kart sol/stråle skygge ' + k.kartSolStraleSkygge
      + ', egen skyggeprøve ulik Raycaster i ' + k.proveUlik + ' punkter' + (k.uenige.length ? ' | ' + k.uenige.join(' | ') : ''));
    if (navn === 'sommer-kveld') {
      const ts = await treskygger(p);
      ok('trærne er lastet, kronetaket er skjult, og trærne kaster skygge i skyggekartet', ts.status.modeller && ts.status.kronetakSkjult && !ts.kronetakSynlig && ts.status.skygger > 50 && ts.andel > 0.003,
        (ts.andel * 100).toFixed(1) + ' % av bildet er mørkere med trærnes skygger, ' + ts.status.skygger + ' trær og kratt kaster skygge, ' + ts.status.planter + ' planter i alt (' + ts.status.naer + ' nær, ' + ts.status.middels + ' middels, ' + ts.status.fjern + ' som kryssplan)');
    }
    await fugl(p); await p.waitForTimeout(1200);
    await bilde(p, 'fase8-sol-' + navn + '.jpg');
  }

  /* Skyggen av nedre hus ved jevndøgn: lengden på flat mark skal være høyden delt på tan(solhøyde), og retningen bort fra sola. */
  const s0 = await sett(p, 3, 21, 750);
  const skygge = await p.evaluate(() => {
    const rot = document.querySelector('[data-viser]'); const v = rot.viserTillegg;
    const dir = v.sol.position.clone().sub(v.sol.target.position).normalize();
    /* kompassretning skyggen faller i, i rutenettet og mot sann nord */
    const rutenett = (Math.atan2(-dir.x, dir.z) * 180 / Math.PI + 360) % 360;
    return { rutenett, sann: (rutenett + rot.sol.konvergens + 360) % 360, perMeter: 1 / Math.tan(Math.asin(dir.y)) };
  });
  ok('skyggeretning ved jevndøgn middag er bort fra sola, mot nord', Math.abs(skygge.sann - ((s0.asimut + 180) % 360)) < 0.01 && (skygge.sann < 20 || skygge.sann > 340),
    'sol i ' + s0.asimut.toFixed(1) + '°, skygge mot ' + skygge.sann.toFixed(1) + '° sann nord (' + skygge.rutenett.toFixed(1) + '° i rutenettet), ' + skygge.perMeter.toFixed(2) + ' m skygge per meter høyde');

  /* Terrassene: tekst, og dagens tider */
  await sett(p, 6, 21, 900);
  await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 60000 });
  const terr = await p.evaluate(() => [...document.querySelectorAll('.viser-solliste li')].map((l) => l.textContent));
  ok('terrassene har tekst for øyeblikket og for dagen', terr.length === 4 && terr.every((t) => /kl\. \d\d\.\d\d/.test(t)));
  terr.forEach((t) => console.log('     ' + t));
  for (const [mnd, dag] of [[3, 21], [9, 21], [12, 21]]) {
    await sett(p, mnd, dag, 750);
    await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 60000 });
    (await p.evaluate(() => [...document.querySelectorAll('.viser-solliste li')].map((l) => l.textContent))).forEach((t) => console.log('     ' + t));
  }

  /* Kildelag og kommentar-modus samtidig med sol */
  await sett(p, 6, 21, 1080);
  await fugl(p); await p.waitForTimeout(1200);
  const kildeknapp = p.locator('.viser-kilder button').first();
  if (await kildeknapp.count()) await kildeknapp.click();
  await p.locator('[data-vk-modus]').click();
  await p.waitForTimeout(600);
  await p.locator('.viser-flate canvas').scrollIntoViewIfNeeded();
  const b = await p.locator('.viser-flate canvas').boundingBox();
  await p.mouse.click(b.x + b.width * 0.5, b.y + b.height * 0.55);
  await p.waitForTimeout(500);
  ok('kildelag og kommentar-modus samtidig med sol: skjemaet åpner seg', await p.locator('.vk-skjema').isVisible());
  await bilde(p, 'fase8-sol-kilder-kommentar.jpg');
  await p.locator('[data-vk-avbryt]').click();
  await p.locator('[data-vk-modus]').click();
  if (await kildeknapp.count()) await kildeknapp.click();

  /* Av igjen */
  await bryter.click();
  const av = await p.evaluate(async () => {
    const r = document.querySelector('[data-viser]'); const og = await r.omgivelser; let kaster = 0; og.traverse((o) => { if (o.isMesh && o.castShadow) kaster += 1; });
    const l = r.viserTillegg.sol; const c = l.shadow.camera;
    return { kaster, pos: l.position.toArray(), kart: l.shadow.mapSize.x, int: l.intensity, bias: l.shadow.bias, ramme: [c.left, c.right, c.top, c.bottom, c.near, c.far] };
  });
  ok('sol slått av: lys og skygger er som før', JSON.stringify(av) === JSON.stringify(uten), JSON.stringify(av));
  await bryter.click();

  /* ---------- 2. Utsikt i øyehøyde ---------- */
  await sett(p, 6, 21, 1080);
  const ider = await p.evaluate(() => [...document.querySelectorAll('.viser-oye option')].map((o) => o.value).filter(Boolean));
  ok('åtte utsiktspunkter i øyehøyde, to hus, to boliger, terrasse og stue', ider.length === 8, ider.join(' '));
  for (const id of ider) {
    await tilOye(p, id);
    const r = await p.evaluate((id) => {
      const rot = document.querySelector('[data-viser]'); const v = rot.viserTillegg; const T = v.T; const m = v.modell;
      const u = m.viser.utsiktspunkt.find((q) => q.id === id);
      const k = v.kamera; const dir = new T.Vector3(); k.getWorldDirection(dir);
      const alle = []; v.scene.traverse((o) => { if (o.isMesh && o.visible) alle.push(o); });
      const tette = alle.filter((o) => !o.material.transparent);
      const ray = new T.Raycaster();
      const treff = (d, liste) => { ray.set(k.position, d); return ray.intersectObjects(liste, false)[0]; };
      const under = treff(new T.Vector3(0, -1, 0), tette);
      const over = treff(new T.Vector3(0, 1, 0), tette);
      let narmest = 99;
      for (let a = 0; a < 360; a += 15) { const t = treff(new T.Vector3(Math.sin(a * Math.PI / 180), 0, -Math.cos(a * Math.PI / 180)), tette); if (t) narmest = Math.min(narmest, t.distance); }
      const frem = treff(dir, tette);
      const glass = treff(dir, alle.filter((o) => o.material.transparent));
      /* Sjøen: nærmeste treff på havflaten innenfor 40 grader til hver side for blikket, 5 til 30 grader ned. */
      let sjo = null;
      for (let dv = -40; dv <= 40; dv += 4) for (let dh = -4; dh >= -30; dh -= 2) {
        const a = Math.atan2(dir.x, -dir.z) + dv * Math.PI / 180; const h = dh * Math.PI / 180;
        const t = treff(new T.Vector3(Math.sin(a) * Math.cos(h), Math.sin(h), -Math.cos(a) * Math.cos(h)), tette);
        if (t && t.object.userData.materiale === 'sjo') { const vannrett = Math.hypot(t.point.x - k.position.x, t.point.z - k.position.z); if (!sjo || vannrett < sjo) sjo = vannrett; }
      }
      const hb = m.bygg.find((q) => q.id === u.bygg);
      const rutenett = (Math.atan2(dir.x, -dir.z) * 180 / Math.PI + 360) % 360;
      return { kote: k.position.y, gulv2: hb.gulv_kote + m.typologi.hoyder.gulv2 / 1000, under: under && { navn: under.object.name, d: under.distance }, over: over && over.distance,
        narmest, frem: frem && { navn: frem.object.userData.materiale, d: frem.distance }, glass: glass && glass.distance, sjo, sann: (rutenett + rot.sol.konvergens + 360) % 360, helning: Math.asin(dir.y) * 180 / Math.PI,
        fov: k.fov, pan: v.styring.enablePan, zoom: v.styring.enableZoom, avstand: k.position.distanceTo(v.styring.target), synligInne: v.inne.filter((o) => o.visible).length };
    }, id);
    const terrasse = /terrasse/.test(id);
    const feilTekst = [];
    if (Math.abs(r.kote - r.gulv2 - 1.6) > 0.005) feilTekst.push('høyde over gulv 2. etasje ' + (r.kote - r.gulv2).toFixed(3));
    if (!r.under || Math.abs(r.under.d - 1.6) > 0.03 || !new RegExp(terrasse ? 'terrasse' : 'stuekjokken').test(r.under.navn)) feilTekst.push('står ikke 1,6 m over riktig gulv: ' + JSON.stringify(r.under));
    if (r.narmest < 0.4) feilTekst.push('nærmere enn 0,4 m fra en tett flate: ' + r.narmest.toFixed(2));
    if (!r.frem || r.frem.d < 10) feilTekst.push('blikket stopper i ' + JSON.stringify(r.frem));
    if (terrasse ? r.glass !== null && r.glass !== undefined : !(r.glass > 1.5 && r.glass < 3)) feilTekst.push('glass foran: ' + r.glass);
    if (!(r.sann > 240 && r.sann < 310)) feilTekst.push('ser ikke mot vest: ' + r.sann.toFixed(0));
    if (r.pan || r.zoom || Math.abs(r.avstand - 0.1) > 1e-6) feilTekst.push('kameraet er ikke låst til punktet');
    if (!r.synligInne) feilTekst.push('interiøret er ikke vist');
    ok('utsikt ' + id, feilTekst.length === 0, feilTekst.join('; ') || ('kote ' + r.kote.toFixed(2) + ', 1,60 over ' + r.under.navn.split('__')[2] + ', ' + (r.over ? r.over.toFixed(2) + ' m til tak, ' : 'åpent over, ')
      + 'nærmeste tette flate ' + r.narmest.toFixed(2) + ' m, ser mot ' + r.sann.toFixed(0) + '° sann nord, første tette flate rett frem ' + r.frem.navn + ' ' + r.frem.d.toFixed(0) + ', ' + (r.sjo ? 'nærmeste sjø i synsfeltet ' + r.sjo.toFixed(0) + ' m' : 'ingen sjø funnet mellom 4 og 30 grader ned, 40 grader til hver side')));
    await bilde(p, 'fase8-utsikt-' + id + '.jpg');
  }
  /* Se seg rundt med tastatur og mus */
  await tilOye(p, 'hus-nedre-a-terrasse');
  const blikk = () => p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; const d = new v.T.Vector3(); v.kamera.getWorldDirection(d); return { a: (Math.atan2(d.x, -d.z) * 180 / Math.PI + 360) % 360, h: Math.asin(d.y) * 180 / Math.PI, pos: v.kamera.position.toArray() }; });
  const b0 = await blikk();
  await p.locator('.viser-flate canvas').focus();
  for (let i = 0; i < 4; i += 1) await p.keyboard.press('ArrowLeft');
  const b1 = await blikk();
  for (let i = 0; i < 2; i += 1) await p.keyboard.press('ArrowDown');
  const b2 = await blikk();
  for (let i = 0; i < 30; i += 1) await p.keyboard.press('ArrowDown');
  const b3 = await blikk();
  await p.keyboard.press('+'); await p.keyboard.press('-');
  const b4 = await blikk();
  const flyttet = Math.hypot(...b4.pos.map((x, i) => x - b0.pos[i]));
  ok('piltaster i øyehøyde: venstre dreier blikket mot venstre, ned dreier ned, kameraet står på stedet',
    Math.abs(((b0.a - b1.a + 540) % 360) - 180 - 30) < 0.5 && b2.h < b1.h - 10 && b3.h > -40 && flyttet < 0.21,
    'retning ' + b0.a.toFixed(0) + ' til ' + b1.a.toFixed(0) + ', helning ' + b1.h.toFixed(0) + ' til ' + b2.h.toFixed(0) + ', lavest ' + b3.h.toFixed(0) + ', flyttet ' + flyttet.toFixed(2) + ' m');
  await tilOye(p, 'hus-nedre-a-terrasse');
  await p.locator('.viser-flate canvas').scrollIntoViewIfNeeded();
  const c = await p.locator('.viser-flate canvas').boundingBox();
  await p.mouse.move(c.x + c.width / 2, c.y + c.height / 2); await p.mouse.down(); await p.mouse.move(c.x + c.width / 2 + 150, c.y + c.height / 2, { steps: 5 }); await p.mouse.up();
  const b5 = await blikk();
  ok('dra mot høyre i øyehøyde dreier blikket mot venstre, bildet følger pekeren', ((b0.a - b5.a + 540) % 360) - 180 > 3 && await p.locator('.viser-oye select').inputValue() === 'hus-nedre-a-terrasse', b0.a.toFixed(0) + ' til ' + b5.a.toFixed(0));
  /*
   * Ut igjen. Flukten varer 0,9 s på klokka, men med programvare-GL kommer bildene omtrent hvert
   * halve sekund, og da er grensene ofte ikke satt tilbake etter 1,3 s. Som i tilOye ventes det
   * derfor på tilstanden og ikke bare på klokka. Kommer kameraet aldri ut, feiler kontrollen under.
   */
  await fugl(p);
  await p.waitForFunction(() => { const s = document.querySelector('[data-viser]').viserTillegg.styring; return s.enablePan && s.minDistance === 3; }, null, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(1300);
  const ute = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { fov: v.kamera.fov, near: v.kamera.near, min: v.styring.minDistance, pan: v.styring.enablePan, polar: v.styring.maxPolarAngle, valgt: document.querySelector('.viser-oye select').value, inne: v.inne.filter((o) => o.visible).length, d: v.kamera.position.distanceTo(v.styring.target) }; });
  ok('ut av øyehøyde: fri bane, linse og grenser som før', ute.fov === 38 && ute.near === 0.5 && ute.min === 3 && ute.pan && ute.valgt === '' && ute.inne === 0 && ute.d > 50, JSON.stringify(ute));
  /* Etasjevalg fra øyehøyde */
  await tilOye(p, 'hus-ovre-b-stue');
  await p.locator('[data-viser-etasjer] button', { hasText: '2. etasje' }).click(); await p.waitForTimeout(1500);
  const et = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { oye: !!v.oye(), d: v.kamera.position.distanceTo(v.styring.target), valgt: document.querySelector('.viser-oye select').value, rom: !document.querySelector('[data-viser-romgruppe]').hidden }; });
  ok('etasjevalg fra øyehøyde går til etasjevisningen', !et.oye && et.d > 20 && et.valgt === '' && et.rom, JSON.stringify(et));
  await tilOye(p, 'hus-ovre-b-stue');
  const tilbake = await p.evaluate(() => ({ trykket: [...document.querySelectorAll('[data-viser-etasjer] button')].findIndex((b) => b.getAttribute('aria-pressed') === 'true'), tak: document.querySelector('[data-viser]').viserTillegg.deler.filter((o) => o.userData.gruppe === 'tak' && o.visible).length }));
  ok('øyehøyde fra etasjevisning: hele bygget med tak vises igjen', tilbake.trykket === 0 && tilbake.tak > 0, JSON.stringify(tilbake));
  ok('ingen feil eller advarsler i konsollen, skrivebord', feil.length === 0, feil.join(' | '));

  /* Vekt. To tak (fase C): 1,5 MB før modellen kan brukes, 5 MB med alle detaljer. */
  const v1 = vekt(hentet, for3d, brukbar);
  v1.profil = await p.evaluate(() => document.querySelector('[data-viser]').viserKvalitet().navn);
  console.log('     hentet før modellen kan brukes: ' + v1.forBruk);
  console.log('     hentet etterpå: ' + v1.etterpa);
  ok('3D-vekt før modellen kan brukes under 1,5 MB gzippet', v1.sumBruk < 1500000, (v1.sumBruk / 1000).toFixed(0) + ' kB');
  ok('3D-vekt med alle detaljer under 5 MB gzippet, profilen viseren valgte selv (' + v1.profil + ')', v1.sum < 5000000, (v1.sum / 1000).toFixed(0) + ' kB, medregnet teksturer, himmel, trær, interiør, kildelag og sol');
  /* Trekanter og tegnekall i vanlig visning: et bilde uten nytt skyggekart, fra fugleperspektivet med sol på. */
  await fugl(p); await p.waitForTimeout(1500);
  const vanlig = await p.evaluate(() => {
    const r = document.querySelector('[data-viser]'); const v = r.viserTillegg;
    v.renderer.render(v.scene, v.kamera); v.renderer.render(v.scene, v.kamera);
    return { trekanter: v.renderer.info.render.triangles, kall: v.renderer.info.render.calls, profil: r.viserKvalitet().navn };
  });
  ok('skrivebord: under 300 000 trekanter og 100 tegnekall i vanlig visning', vanlig.trekanter < 300000 && vanlig.kall < 100, JSON.stringify(vanlig));
  /* Kvalitetsprofilene: lavere profil gir færre trekanter. Samme utsnitt, bilde uten nytt skyggekart. */
  const profiler = await p.evaluate(() => {
    const r = document.querySelector('[data-viser]'); const v = r.viserTillegg; const ut = [];
    for (const trinn of [2, 1, 0]) {
      v.settKvalitet(trinn); v.renderer.render(v.scene, v.kamera); v.renderer.render(v.scene, v.kamera);
      ut.push({ navn: r.viserKvalitet().navn, trekanter: v.renderer.info.render.triangles, kall: v.renderer.info.render.calls, piksler: v.renderer.getPixelRatio() });
    }
    return ut;
  });
  ok('kvalitetsprofilene: høy, middels og lav gir synkende antall trekanter, alle under taket',
    profiler[0].trekanter > profiler[1].trekanter && profiler[1].trekanter > profiler[2].trekanter && profiler.every((q) => q.trekanter < 300000 && q.kall < 100), JSON.stringify(profiler));
  await ctx.close();

  /* ---------- 2b. Vekt med høyeste profil, som henter mest ---------- */
  ({ ctx, p, feil, hentet, for3d, brukbar } = await apne(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/', 'hoy'));
  await p.locator('.viser-sol > button').click();
  if (await p.locator('.viser-kilder button').count()) await p.locator('.viser-kilder button').first().click();
  await tilOye(p, 'hus-nedre-a-stue');
  const v2 = vekt(hentet, for3d, brukbar);
  const hoy = await p.evaluate(() => {
    const q = document.querySelector('[data-viser]').viserKvalitet();
    return { navn: q.navn, laast: q.laast };
  });
  console.log('     høy profil, hentet før modellen kan brukes: ' + v2.forBruk);
  console.log('     høy profil, hentet etterpå: ' + v2.etterpa);
  ok('høy profil, låst med data-kvalitet: 3D-vekt før bruk under 1,5 MB og i alt under 5 MB gzippet', hoy.navn === 'hoy' && hoy.laast && v2.sumBruk < 1500000 && v2.sum < 5000000,
    (v2.sumBruk / 1000).toFixed(0) + ' kB før bruk, ' + (v2.sum / 1000).toFixed(0) + ' kB i alt');
  ok('ingen feil i konsollen, høy profil', feil.length === 0, feil.join(' | '));
  await ctx.close();

  /* ---------- 3. Redusert bevegelse ---------- */
  ({ ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' }));
  await p.selectOption('.viser-oye select', 'hus-nedre-b-stue');
  const straks = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { d: v.kamera.position.distanceTo(v.styring.target), fov: v.kamera.fov, pan: v.styring.enablePan }; });
  ok('redusert bevegelse: kameraet hopper rett til utsiktspunktet', Math.abs(straks.d - 0.1) < 1e-6 && straks.fov === 65 && !straks.pan, JSON.stringify(straks));
  await fugl(p);
  const straks2 = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { d: v.kamera.position.distanceTo(v.styring.target), fov: v.kamera.fov }; });
  ok('redusert bevegelse: og rett ut igjen', straks2.d > 50 && straks2.fov === 38, JSON.stringify(straks2));
  ok('ingen feil i konsollen, redusert bevegelse', feil.length === 0, feil.join(' | '));
  await ctx.close();

  /* ---------- 4. iPhone-emulering ---------- */
  ({ ctx, p, feil } = await apne(br, { ...devices['iPhone 13'] }));
  await p.locator('.viser-sol > button').tap();
  /* Fase K: dato og klokkeslett rett under 3D-vinduet, og begge synlige samtidig. */
  await p.waitForTimeout(1500);
  const dokk = await p.evaluate(() => {
    const f = document.querySelector('.viser-flate').getBoundingClientRect(); const d = document.querySelector('.viser-soldokk'); const r = d.getBoundingClientRect();
    const m = document.querySelector('.viser-merke').getBoundingClientRect(); const g = document.querySelector('.viser-glider');
    return { synlig: !d.hidden, rett: d.previousElementSibling === document.querySelector('.viser-flate'), iDokk: !!d.querySelector('.viser-glider') && !!d.querySelector('input[type=date]'),
      innenfor: f.top >= -1 && r.bottom <= innerHeight + 1, ftop: f.top, dbunn: r.bottom, hoyde: innerHeight, merkeFritt: m.bottom <= r.top || m.top >= r.bottom,
      fokus: document.activeElement === g, label: [...d.querySelectorAll('input')].every((i) => i.labels.length === 1), navn: !!document.getElementById(d.getAttribute('aria-labelledby')) };
  });
  ok('mobil: dato og klokkeslett står rett under 3D-vinduet', dokk.synlig && dokk.rett && dokk.iDokk, JSON.stringify(dokk));
  ok('mobil: 3D-vinduet og glidebryteren er synlige samtidig etter at sol slås på', dokk.innenfor, JSON.stringify(dokk));
  ok('mobil: feltet dekker ikke merket «Illustrasjon»', dokk.merkeFritt);
  ok('mobil: fokus står på glidebryteren, feltene har label og gruppen har navn', dokk.fokus && dokk.label && dokk.navn);
  const forM = await p.locator('.viser-glider').inputValue();
  await p.keyboard.press('ArrowLeft');
  ok('mobil: piltast virker på glidebryteren under vinduet', +forM - +(await p.locator('.viser-glider').inputValue()) === 5);
  await p.locator('.viser-sol > button').scrollIntoViewIfNeeded();
  await p.locator('.viser-soldokk-info button').tap();
  await p.waitForTimeout(1200);
  ok('mobil: knappen i kontrollene viser vinduet og glidebryteren igjen', await p.evaluate(() => { const f = document.querySelector('.viser-flate').getBoundingClientRect(); return f.top >= -1 && document.querySelector('.viser-soldokk').getBoundingClientRect().bottom <= innerHeight + 1 && document.activeElement.classList.contains('viser-glider'); }));
  const mob = await sett(p, 6, 21, 1080);
  ok('mobil: skyggekartet er 2048', mob.kart === 2048, String(mob.kart));
  const tid = await p.evaluate(async () => {
    const r = document.querySelector('[data-viser]'); const v = r.viserTillegg; const gl = v.renderer.getContext(); const px = new Uint8Array(4);
    const t = [];
    for (let i = 0; i < 8; i += 1) { r.solstyring.sett({ ar: 2026, maned: 6, dag: 21 }, 600 + i * 30); const t0 = performance.now(); v.renderer.render(v.scene, v.kamera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); t.push(performance.now() - t0); }
    t.sort((a, b) => a - b);
    return { median: t[4], storst: t[7], trekanter: v.renderer.info.render.triangles };
  });
  console.log('     mobil, programvare-GL: ett bilde med nytt skyggekart tar ' + tid.median.toFixed(0) + ' ms (median), ' + tid.storst.toFixed(0) + ' ms på det meste, ' + tid.trekanter + ' trekanter i bildet medregnet skyggekartet');
  const mobVanlig = await p.evaluate(() => {
    const r = document.querySelector('[data-viser]'); const v = r.viserTillegg;
    v.renderer.render(v.scene, v.kamera); v.renderer.render(v.scene, v.kamera);
    return { trekanter: v.renderer.info.render.triangles, kall: v.renderer.info.render.calls, profil: r.viserKvalitet().navn, piksler: v.renderer.getPixelRatio() };
  });
  ok('mobil: enklere profil enn høy, under 300 000 trekanter og 100 tegnekall i vanlig visning', mobVanlig.profil !== 'hoy' && mobVanlig.trekanter < 300000 && mobVanlig.kall < 100, JSON.stringify(mobVanlig));
  const glider = await p.locator('.viser-glider').boundingBox();
  ok('mobil: glidebryteren er minst 44 px høy og bred nok', glider.height >= 44 && glider.width > 200, JSON.stringify(glider));
  await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 120000 });
  const t0 = Date.now();
  await sett(p, 6, 21, 1080);
  await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 120000 });
  console.log('     mobil: dagen for fire terrasser regnet på ' + (Date.now() - t0) + ' ms');
  await bilde(p, 'fase8-mobil-sol.jpg');
  await tilOye(p, 'hus-nedre-a-terrasse');
  await bilde(p, 'fase8-mobil-utsikt.jpg');
  const bredde = await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  ok('mobil: siden ruller ikke sidelengs', bredde);
  ok('ingen feil i konsollen, mobil', feil.length === 0, feil.join(' | '));
  await p.locator('.viser-sol > button').scrollIntoViewIfNeeded();
  await p.locator('.viser-sol > button').tap();
  ok('mobil: feltet under vinduet skjules når sol slås av', await p.locator('.viser-soldokk').isHidden());
  await ctx.close();

  /* Fase K: redusert bevegelse på mobil hopper rett til vinduet, uten myk rulling. */
  ({ ctx, p, feil } = await apne(br, { ...devices['iPhone 13'], reducedMotion: 'reduce' }));
  await p.locator('.viser-sol > button').tap();
  await p.waitForTimeout(150);
  ok('mobil, redusert bevegelse: vinduet og glidebryteren vises straks', await p.evaluate(() => { const f = document.querySelector('.viser-flate').getBoundingClientRect(); return f.top >= -1 && document.querySelector('.viser-soldokk').getBoundingClientRect().bottom <= innerHeight + 1; }));
  ok('ingen feil i konsollen, mobil med redusert bevegelse', feil.length === 0, feil.join(' | '));
  await ctx.close();

  /* ---------- 5. Boligsiden ---------- */
  ({ ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/bolig/'));
  ok('boligsiden har også sol og utsikt', await p.locator('.viser-sol > button').count() === 1 && await p.locator('.viser-oye option').count() === 9 && feil.length === 0, feil.join(' | '));
  await ctx.close();

  await br.close();
  console.log(antallFeil ? antallFeil + ' FEIL' : 'Alt stemmer.');
  process.exit(antallFeil ? 1 : 0);
})();
