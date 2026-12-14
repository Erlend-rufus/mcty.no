/*
 * Skjermopptak av 360-omvisningen til Instagram-filmen (FASE-I).
 *
 * Opptaket er skriptet og tas bilde for bilde: klokka i nettleseren er falsk (page.clock), så
 * hvert bilde er nøyaktig 1/30 sekund etter det forrige uansett hvor lang tid maskinen bruker.
 * Fingeren tegnes ikke her. Posisjonen skrives til finger.json og legges på i sett_sammen.py.
 *
 * Bruk:  python3 -m http.server 8765   (fra repo-rota)
 *        node opptak_360.js <utmappe> [port]
 */
const fs = require('fs');
const path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { ({ chromium } = require('/opt/node-tools/node_modules/playwright')); }

const UT = process.argv[2] || 'opptak';
const PORT = process.argv[3] || '8765';
const FPS = 30;
const BREDDE = 390, HOYDE = 580, TETTHET = 3;
const FRA = 'hus-nedre-a-stue', TIL = 'hus-nedre-a-kjokken';
const START = { retning: 300, helning: 0 };

const glatt = (t) => t * t * (3 - 2 * t);
const lin = (a, b, t) => a + (b - a) * t;

(async () => {
  fs.mkdirSync(UT, { recursive: true });
  const br = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const ctx = await br.newContext({
    viewport: { width: BREDDE, height: HOYDE }, deviceScaleFactor: TETTHET, isMobile: true, hasTouch: true,
    userAgent: 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36',
  });
  const p = await ctx.newPage();
  await p.clock.install();
  await p.goto(`http://localhost:${PORT}/prosjekter/geitevikja/`, { waitUntil: 'load' });
  await p.click('.viser-start');
  await p.waitForSelector('.viser--aktiv', { timeout: 240000 });
  await p.waitForFunction(() => !!document.querySelector('[data-viser]').viser360, null, { timeout: 60000 });
  const v = (f, a) => p.evaluate(`(${f})(document.querySelector('[data-viser]').viser360, ${JSON.stringify(a === undefined ? null : a)})`);
  const apne = async (sted) => {
    await p.locator(`.v360-omvisning button[data-sted="${sted}"]`).click();
    await p.waitForFunction((s) => { const t = document.querySelector('[data-viser]').viser360.tilstand(); return t.tilstand === 'pa' && t.sted === s; }, sted, { timeout: 60000 });
    await v('(v) => v.fullOpplosning()');
    await p.waitForTimeout(6000);
  };
  /* Kjøkkenet åpnes én gang først, så bildene ligger i hurtiglageret når opptaket går. */
  await apne(TIL);
  await apne(FRA);
  await v('(v, s) => v.settBlikk(s.retning, s.helning, 65)', START);
  /* Bildet legges slik at overskriften står over og bildeteksten under. */
  await p.evaluate(() => { const f = document.querySelector('.viser-flate').getBoundingClientRect(); window.scrollTo(0, window.scrollY + f.top - 112); });
  await p.waitForTimeout(3000);
  const flate = await p.evaluate(() => { const f = document.querySelector('.viser-flate').getBoundingClientRect(); return { x: f.x, y: f.y, w: f.width, h: f.height }; });
  console.log('flate', JSON.stringify(flate));

  await p.clock.pauseAt(new Date(Date.now() + 1000));
  let nr = 0, tid = 0;
  const finger = [];
  const pos = { x: flate.x + flate.w * 0.74, y: flate.y + flate.h * 0.62 };
  let trykk = 0, synlig = 0;
  const bilde = async () => {
    const mal = Math.round(((nr + 1) * 1000) / FPS);
    await p.clock.runFor(mal - tid);
    tid = mal;
    await p.waitForTimeout(40);
    await p.screenshot({ path: path.join(UT, `s${String(nr).padStart(4, '0')}.png`) });
    const t = await v('(v) => v.tilstand()');
    finger.push({ nr, x: pos.x, y: pos.y, trykk, synlig, sted: t.sted, retning: +t.retning.toFixed(2), helning: +t.helning.toFixed(2) });
    nr += 1;
  };
  const flytt = async (tilx, tily, antall, { nede = false, form = glatt, synligTil = null } = {}) => {
    const fx = pos.x, fy = pos.y, s0 = synlig, t0 = trykk;
    for (let i = 1; i <= antall; i += 1) {
      const k = form(i / antall);
      pos.x = lin(fx, tilx, k); pos.y = lin(fy, tily, k);
      if (synligTil !== null) synlig = lin(s0, synligTil, i / antall);
      trykk = nede ? Math.min(1, t0 + i / 3) : Math.max(0, t0 - i / 3);
      await p.mouse.move(pos.x, pos.y);
      await bilde();
    }
  };
  const ned = async () => { await p.mouse.move(pos.x, pos.y); await p.mouse.down(); };
  const opp = async () => { await p.mouse.up(); };

  /* 1. Rolig start: fingeren kommer til syne. */
  await flytt(pos.x, pos.y, 6, { synligTil: 1 });
  /* 2. Første drag: rolig mot venstre og litt opp, så blikket dreier mot nord og senkes. */
  await ned();
  await flytt(pos.x - 200, pos.y - 62, 24, { nede: true });
  await flytt(pos.x, pos.y, 3, { nede: true });
  await opp();
  /* 3. Fingeren løftes tilbake til høyre. */
  await flytt(flate.x + flate.w * 0.88, flate.y + flate.h * 0.56, 7);
  /* 4. Et raskt sveip: bildet glir videre av seg selv mot kjøkkenet. */
  await ned();
  await flytt(pos.x - 235, pos.y + 4, 5, { nede: true, form: (t) => t });
  await opp();
  await flytt(pos.x - 20, pos.y - 6, 4);
  for (let i = 0; i < 13; i += 1) await bilde();
  /* 5. Markøren til kjøkkenet trykkes. */
  const merke = await p.evaluate(() => {
    const k = [...document.querySelectorAll('.v360-nabo')].filter((e) => /kjøkken/i.test(e.textContent || e.getAttribute('aria-label') || '') && e.offsetParent !== null);
    if (!k.length) return null;
    const r = (k[0].querySelector('.v360-nabo-ring') || k[0]).getBoundingClientRect();
    const h = k[0].getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + Math.min(r.height / 2, 22), hel: { x: h.x, y: h.y, w: h.width, h: h.height }, html: k[0].outerHTML.slice(0, 300) };
  });
  console.log('merke', JSON.stringify(merke));
  if (!merke) throw new Error('fant ikke markøren til kjøkkenet');
  await flytt(merke.x, merke.y, 10);
  await ned();
  await flytt(pos.x, pos.y, 3, { nede: true });
  await opp();
  /* 6. Kjøkkenet åpnes. Fingeren flytter seg til venstre mens rommet skifter. */
  await flytt(flate.x + flate.w * 0.10, flate.y + flate.h * 0.60, 14);
  for (let i = 0; i < 5; i += 1) await bilde();
  /* 7. Et sveip mot høyre i kjøkkenet: blikket dreier fra benken mot spisebordet og vinduene. */
  await ned();
  await flytt(pos.x + 296, pos.y - 6, 4, { nede: true, form: (t) => t });
  await opp();
  await flytt(pos.x + 8, pos.y - 4, 6, { synligTil: 0 });
  for (let i = 0; i < 26; i += 1) await bilde();

  fs.writeFileSync(path.join(UT, 'finger.json'), JSON.stringify({ fps: FPS, bredde: BREDDE, hoyde: HOYDE, tetthet: TETTHET, flate, bilder: finger }, null, 1));
  console.log('bilder', nr, 'slutt', JSON.stringify(finger[finger.length - 1]));
  await br.close();
})().catch((e) => { console.error(e); process.exit(1); });
