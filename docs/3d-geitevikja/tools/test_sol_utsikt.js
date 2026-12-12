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
 * bevegelse, kildelag og kommentarer samtidig, og vekten.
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

async function apne(br, opt, sti = '/prosjekter/geitevikja/') {
  const ctx = await br.newContext(opt);
  const p = await ctx.newPage();
  const feil = [];
  const hentet = [];
  p.on('console', (m) => { if ((m.type() === 'error' || m.type() === 'warning') && !STOY.test(m.text())) feil.push(m.type() + ': ' + m.text()); });
  p.on('pageerror', (e) => feil.push('pageerror: ' + e.message + ' ' + String(e.stack).split('\n').slice(1, 4).join(' ')));
  p.on('response', async (r) => { try { hentet.push({ url: r.url(), gz: zlib.gzipSync(await r.body(), { level: 9 }).length }); } catch (e) { /* omdirigering */ } });
  await p.goto(B + sti, { waitUntil: 'load' });
  await p.waitForTimeout(300);
  const for3d = hentet.length;
  await p.click('.viser-start');
  await p.waitForSelector('.viser--aktiv', { timeout: 120000 });
  await p.evaluate(() => document.querySelector('[data-viser]').omgivelser);
  await p.waitForFunction(() => !!document.querySelector('[data-viser]').solstyring, null, { timeout: 30000 });
  await p.waitForTimeout(500);
  return { ctx, p, feil, hentet, for3d };
}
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
 * Skyggekartet mot stråler. For tilfeldige punkter sett rett ovenfra: er punktet i skygge
 * ifølge en stråle mot sola (three.js sin Raycaster, alle trekanter), og er bildepunktet
 * mørkere med skygger enn uten? Punkter som vender bort fra sola er like mørke uansett
 * og holdes utenfor.
 */
const kartMotStraler = (p) => p.evaluate(async () => {
  const rot = document.querySelector('[data-viser]'); const v = rot.viserTillegg; const T = v.T;
  const og = await rot.omgivelser; const masker = [];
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
  for (let i = 0; i < 900; i += 1) {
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
  return ut;
});

(async () => {
  const br = await chromium.launch({ args: ARGS });

  /* ---------- 1. Skrivebord: sol ---------- */
  let { ctx, p, feil, hentet, for3d } = await apne(br, { viewport: { width: 1280, height: 900 } });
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
    await p.selectOption('.viser-oye select', id);
    await p.waitForTimeout(1500);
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
  await p.selectOption('.viser-oye select', 'hus-nedre-a-terrasse'); await p.waitForTimeout(1500);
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
  await p.selectOption('.viser-oye select', 'hus-nedre-a-terrasse'); await p.waitForTimeout(1300);
  await p.locator('.viser-flate canvas').scrollIntoViewIfNeeded();
  const c = await p.locator('.viser-flate canvas').boundingBox();
  await p.mouse.move(c.x + c.width / 2, c.y + c.height / 2); await p.mouse.down(); await p.mouse.move(c.x + c.width / 2 + 150, c.y + c.height / 2, { steps: 5 }); await p.mouse.up();
  const b5 = await blikk();
  ok('dra mot høyre i øyehøyde dreier blikket mot venstre, bildet følger pekeren', ((b0.a - b5.a + 540) % 360) - 180 > 3 && await p.locator('.viser-oye select').inputValue() === 'hus-nedre-a-terrasse', b0.a.toFixed(0) + ' til ' + b5.a.toFixed(0));
  /* Ut igjen */
  await fugl(p); await p.waitForTimeout(1300);
  const ute = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { fov: v.kamera.fov, near: v.kamera.near, min: v.styring.minDistance, pan: v.styring.enablePan, polar: v.styring.maxPolarAngle, valgt: document.querySelector('.viser-oye select').value, inne: v.inne.filter((o) => o.visible).length, d: v.kamera.position.distanceTo(v.styring.target) }; });
  ok('ut av øyehøyde: fri bane, linse og grenser som før', ute.fov === 38 && ute.near === 0.5 && ute.min === 3 && ute.pan && ute.valgt === '' && ute.inne === 0 && ute.d > 50, JSON.stringify(ute));
  /* Etasjevalg fra øyehøyde */
  await p.selectOption('.viser-oye select', 'hus-ovre-b-stue'); await p.waitForTimeout(1300);
  await p.locator('[data-viser-etasjer] button', { hasText: '2. etasje' }).click(); await p.waitForTimeout(1500);
  const et = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; return { oye: !!v.oye(), d: v.kamera.position.distanceTo(v.styring.target), valgt: document.querySelector('.viser-oye select').value, rom: !document.querySelector('[data-viser-romgruppe]').hidden }; });
  ok('etasjevalg fra øyehøyde går til etasjevisningen', !et.oye && et.d > 20 && et.valgt === '' && et.rom, JSON.stringify(et));
  await p.selectOption('.viser-oye select', 'hus-ovre-b-stue'); await p.waitForTimeout(1300);
  const tilbake = await p.evaluate(() => ({ trykket: [...document.querySelectorAll('[data-viser-etasjer] button')].findIndex((b) => b.getAttribute('aria-pressed') === 'true'), tak: document.querySelector('[data-viser]').viserTillegg.deler.filter((o) => o.userData.gruppe === 'tak' && o.visible).length }));
  ok('øyehøyde fra etasjevisning: hele bygget med tak vises igjen', tilbake.trykket === 0 && tilbake.tak > 0, JSON.stringify(tilbake));
  ok('ingen feil eller advarsler i konsollen, skrivebord', feil.length === 0, feil.join(' | '));

  /* Vekt etter trykk: alt som er hentet siden startknappen, også interiøret som øyehøyde henter */
  /* Bildene er sidens egne, som nettleseren henter når de rulles inn. De er ikke en del av 3D-visningen. */
  const etterTrykk = hentet.slice(for3d).filter((h) => h.url.startsWith(B) && !/\.(jpg|png|webp|svg)$/.test(h.url));
  const sum = etterTrykk.reduce((a, h) => a + h.gz, 0);
  console.log('     hentet etter trykk: ' + etterTrykk.map((h) => h.url.split('/').pop() + ' ' + (h.gz / 1000).toFixed(1)).join(', '));
  ok('3D-vekt etter trykk under 600 kB gzippet', sum < 600000, (sum / 1000).toFixed(0) + ' kB, medregnet interiør, kildelag og sol');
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
  const mob = await sett(p, 6, 21, 1080);
  ok('mobil: skyggekartet er 2048', mob.kart === 2048, String(mob.kart));
  const tid = await p.evaluate(async () => {
    const r = document.querySelector('[data-viser]'); const v = r.viserTillegg; const gl = v.renderer.getContext(); const px = new Uint8Array(4);
    const t = [];
    for (let i = 0; i < 8; i += 1) { r.solstyring.sett({ ar: 2026, maned: 6, dag: 21 }, 600 + i * 30); const t0 = performance.now(); v.renderer.render(v.scene, v.kamera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); t.push(performance.now() - t0); }
    t.sort((a, b) => a - b);
    return { median: t[4], storst: t[7], trekanter: v.renderer.info.render.triangles };
  });
  console.log('     mobil, programvare-GL: ett bilde med nytt skyggekart tar ' + tid.median.toFixed(0) + ' ms (median), ' + tid.storst.toFixed(0) + ' ms på det meste, ' + tid.trekanter + ' trekanter i bildet');
  const glider = await p.locator('.viser-glider').boundingBox();
  ok('mobil: glidebryteren er minst 44 px høy og bred nok', glider.height >= 44 && glider.width > 200, JSON.stringify(glider));
  await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 120000 });
  const t0 = Date.now();
  await sett(p, 6, 21, 1080);
  await p.waitForFunction(() => [...document.querySelectorAll('.viser-solliste li')].every((l) => !/regner ut/.test(l.textContent)), null, { timeout: 120000 });
  console.log('     mobil: dagen for fire terrasser regnet på ' + (Date.now() - t0) + ' ms');
  await bilde(p, 'fase8-mobil-sol.jpg');
  await p.selectOption('.viser-oye select', 'hus-nedre-a-terrasse'); await p.waitForTimeout(1500);
  await bilde(p, 'fase8-mobil-utsikt.jpg');
  const bredde = await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  ok('mobil: siden ruller ikke sidelengs', bredde);
  ok('ingen feil i konsollen, mobil', feil.length === 0, feil.join(' | '));
  await ctx.close();

  /* ---------- 5. Boligsiden ---------- */
  ({ ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/bolig/'));
  ok('boligsiden har også sol og utsikt', await p.locator('.viser-sol > button').count() === 1 && await p.locator('.viser-oye option').count() === 9 && feil.length === 0, feil.join(' | '));
  await ctx.close();

  await br.close();
  console.log(antallFeil ? antallFeil + ' FEIL' : 'Alt stemmer.');
  process.exit(antallFeil ? 1 : 0);
})();
