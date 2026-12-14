/*
 * Kontroll av «Mål og planløsning» i 3D-viseren (assets/3d/viser-inne.js) i nettleseren.
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8765 &
 *   node docs/3d-geitevikja/tools/test_inne.js http://localhost:8765 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Testen går inn i boligen, besøker hvert rom i romlisten på
 * skrivebord og mobil, og kontrollerer at kameraet står i rommet og på fritt gulv, at romnavnet
 * (med mål for rektangulære rom) vises, at målmerkene bare gjelder rom en ser inn i, at de ikke
 * ligger oppå hverandre, knappene eller kanten, at bildet er merket «Illustrasjon», at arealer
 * ikke vises, og at Escape fører ut igjen. Hvordan det ser ut må vurderes med øynene.
 */
const { chromium, devices } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8765').replace(/\/$/, '');
const UT = process.argv[3] || '.';
fs.mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
let antallFeil = 0;
const ok = (navn, c, x = '') => { if (!c) antallFeil += 1; console.log(c ? 'OK  ' : 'FEIL', navn, x); };

async function prov(br, navn, opt) {
  const ctx = await br.newContext(opt);
  const p = await ctx.newPage();
  const feil = [];
  p.on('console', (m) => { if (m.type() === 'error') feil.push(m.text()); });
  p.on('pageerror', (e) => feil.push('pageerror: ' + e.message));
  await p.goto(B + '/prosjekter/geitevikja/bolig/');
  await p.locator('.viser-start').click();
  await p.waitForSelector('.viser-inne button', { timeout: 240000 });
  await p.waitForTimeout(2000);
  await p.locator('.viser-inne > .viser-knapper > button').first().click();
  const inne = await p.waitForFunction(() => document.querySelector('[data-viser]').classList.contains('viser--inne'), null, { timeout: 120000 }).then(() => true, () => false);
  ok(`${navn}: går inn i boligen`, inne, feil.join(' | '));
  if (!inne) { await ctx.close(); return; }
  await p.locator('.viser-flate').scrollIntoViewIfNeeded();
  const rom = await p.locator('.viser-inne select option').evaluateAll((o) => o.map((x) => x.value).filter(Boolean));
  ok(`${navn}: romlisten har rom fra begge etasjer`, rom.length >= 12, String(rom.length));
  const svake = [];
  let medMaal = 0;
  let merker = 0;
  for (const id of rom) {
    await p.locator('.viser-inne select').selectOption(id);
    await p.waitForFunction((i) => { const t = document.querySelector('[data-viser]').viser.inneModus.tilstand(); return t.rom === i && !t.gar; }, id, { timeout: 30000 }).catch(() => {});
    await p.waitForTimeout(400);
    const r = await p.evaluate(() => {
      const rot = document.querySelector('[data-viser]');
      const api = rot.viser.inneModus;
      const t = api.tilstand();
      const plan = api.planer.find((q) => q.etasje.id === t.etasje);
      const denne = plan.rom.find((q) => q.id === t.rom);
      const flate = rot.querySelector('.viser-flate').getBoundingClientRect();
      const boks = (e) => { const b = e.getBoundingClientRect(); return [b.left - flate.left, b.top - flate.top, b.right - flate.left, b.bottom - flate.top]; };
      const synlige = [...rot.querySelectorAll('.viser-inne-maalmerke')].filter((e) => !e.hidden);
      return {
        t,
        iRom: !!denne && plan.romVed(t.x, t.y) === denne,
        fritt: plan.fri(t.x, t.y),
        maal: denne && denne.maal ? [denne.maal.b, denne.maal.d] : null,
        navn: denne && denne.navn,
        tekst: rot.querySelector('.viser-inne-topp').textContent,
        merker: synlige.map((e) => ({ tekst: e.textContent, b: boks(e) })),
        hinder: [...rot.querySelectorAll('.viser-inne-topp, .viser-inne-styr')].map(boks),
        flate: [flate.width, flate.height],
        sikt: synlige.length,
      };
    });
    const f = [];
    if (r.t.rom !== id) f.push('står i ' + r.t.rom);
    if (!r.iRom) f.push('kameraet er utenfor rommet');
    if (!r.fritt) f.push('kameraet står ikke på fritt gulv');
    if (!r.tekst.includes(r.navn)) f.push('romnavnet mangler: ' + r.tekst);
    if (r.maal) { medMaal += 1; if (!/\d,\d\s*[x×]\s*\d,\d\s*m/.test(r.tekst)) f.push('målene mangler: ' + r.tekst); }
    if (/m²|m2|kvm/i.test(r.tekst + r.merker.map((m) => m.tekst).join(' '))) f.push('areal vises');
    const overlapp = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
    r.merker.forEach((m, i) => {
      merker += 1;
      if (m.b[0] < -1 || m.b[1] < -1 || m.b[2] > r.flate[0] + 1 || m.b[3] > r.flate[1] + 1) f.push('merke utenfor bildet: ' + m.tekst);
      if (r.hinder.some((h) => overlapp(m.b, h))) f.push('merke oppå knapper: ' + m.tekst);
      if (r.merker.slice(i + 1).some((n) => overlapp(m.b, n.b))) f.push('merker oppå hverandre: ' + m.tekst);
    });
    if (f.length) svake.push(id + ': ' + f.join(', '));
  }
  ok(`${navn}: kamera, romnavn og målmerker i alle ${rom.length} rom`, svake.length === 0, svake.join(' | '));
  ok(`${navn}: rektangulære rom viser mål, og merker vises i naborom`, medMaal >= 8 && merker >= 2, `${medMaal} rom med mål, ${merker} merker`);
  const merket = await p.evaluate(() => [...document.querySelectorAll('[data-viser] *')].some((e) => e.children.length === 0 && /^illustrasjon$/i.test(e.textContent.trim()) && e.getBoundingClientRect().width > 0));
  ok(`${navn}: bildet er merket «Illustrasjon»`, merket);
  await p.locator('.viser-flate').screenshot({ path: path.join(UT, `inne-${navn}.png`) });
  await p.keyboard.press('Escape');
  const ute = await p.waitForFunction(() => !document.querySelector('[data-viser]').classList.contains('viser--inne'), null, { timeout: 20000 }).then(() => true, () => false);
  ok(`${navn}: Escape fører ut til oversikten`, ute);
  ok(`${navn}: ingen feil i konsollen`, feil.length === 0, feil.join(' | ').slice(0, 400));
  await ctx.close();
}

(async () => {
  const br = await chromium.launch({ args: ARGS });
  await prov(br, 'skrivebord', { viewport: { width: 1280, height: 900 } });
  await prov(br, 'mobil', { ...devices['iPhone 13'] });
  await br.close();
  console.log(antallFeil ? `${antallFeil} feil` : 'Alt bestått');
  process.exit(antallFeil ? 1 : 0);
})();
