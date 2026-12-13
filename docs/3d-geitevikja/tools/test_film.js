/*
 * Kontroll av filmen på inngangssiden (prosjekter/geitevikja/): hvilken fil som hentes, og når.
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8791 &
 *   node docs/3d-geitevikja/tools/test_film.js http://localhost:8791 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Prøver:
 *   - ingen filmfil hentes før filmflaten er i synsfeltet
 *   - på mobilbredde hentes den lette filmen (1280 x 720), på skrivebordsbredde den i 1920 x 1080,
 *     og aldri begge
 *   - med redusert bevegelse starter ikke filmen av seg selv, og ingenting hentes før knappen brukes
 *   - nedlastingslenken til filmen i full kvalitet finnes, og fila hentes ikke av seg selv
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8791').replace(/\/$/, '');
const UT = process.argv[3] || '.';
fs.mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'];
const SIDE = '/prosjekter/geitevikja/';
const LETT = ['/assets/3d/film/geitevikja-av1.mp4', '/assets/3d/film/geitevikja.mp4'];
const STOR = ['/assets/3d/film/geitevikja-1080-av1.mp4', '/assets/3d/film/geitevikja-1080.mp4'];
const HD = '/assets/3d/geitevikja-hd.mp4';
let antallFeil = 0;
const ok = (n, c, x = '') => { if (!c) antallFeil++; console.log(c ? 'OK  ' : 'FEIL', n, x); };

async function prov(br, navn, opt, venter) {
  const ctx = await br.newContext(opt);
  const p = await ctx.newPage();
  const hentet = [];
  p.on('request', (r) => { const u = new URL(r.url()); if (u.pathname.endsWith('.mp4')) hentet.push(u.pathname); });
  await p.goto(B + SIDE, { waitUntil: 'load' });
  await p.waitForTimeout(1500);
  ok(`${navn}: ingen filmfil hentes før filmen er i synsfeltet`, hentet.length === 0, hentet.join(' '));
  const lenke = p.locator('a.film-lenke');
  ok(`${navn}: lenke til filmen i full kvalitet`, (await lenke.count()) === 1 && (await lenke.getAttribute('href')) === HD,
    (await lenke.count()) ? await lenke.first().textContent() : '');
  if (await lenke.count()) {
    ok(`${navn}: lenken er en nedlasting`, (await lenke.getAttribute('download')) !== null);
    const svar = await p.request.head(B + HD);
    const mb = Number(svar.headers()['content-length'] || 0) / 1e6;
    const tekst = (await lenke.textContent()) || '';
    const m = tekst.match(/(\d+)\s*MB/);
    ok(`${navn}: størrelsen i lenketeksten stemmer med fila`, svar.ok() && m && Math.abs(Number(m[1]) - mb) <= 1, `${tekst.trim()} mot ${mb.toFixed(1)} MB`);
  }
  await p.locator('.film-flate').scrollIntoViewIfNeeded();
  await p.waitForTimeout(600);
  if (venter.rolig) {
    ok(`${navn}: filmen starter ikke av seg selv`, hentet.length === 0 && await p.evaluate(() => document.querySelector('.film-flate video').paused), hentet.join(' '));
    await p.locator('.film-flate .video-knapp').click();
  }
  await p.waitForFunction(() => { const v = document.querySelector('.film-flate video'); return v.readyState >= 2 && !v.paused; }, null, { timeout: 20000 }).catch(() => {});
  await p.waitForTimeout(800);
  const tilstand = await p.evaluate(() => { const v = document.querySelector('.film-flate video');
    return { src: new URL(v.currentSrc || 'http://x/').pathname, b: v.videoWidth, h: v.videoHeight, pause: v.paused, t: v.currentTime, preload: v.preload }; });
  const riktig = venter.stor ? STOR : LETT, feil = venter.stor ? LETT : STOR;
  ok(`${navn}: riktig film spiller`, riktig.includes(tilstand.src) && !tilstand.pause && tilstand.t > 0, JSON.stringify(tilstand));
  ok(`${navn}: bildestørrelsen er som ventet`, tilstand.b === (venter.stor ? 1920 : (tilstand.src === LETT[0] ? 1280 : 960)), `${tilstand.b} x ${tilstand.h}`);
  ok(`${navn}: den andre versjonen hentes ikke`, !hentet.some((u) => feil.includes(u)), hentet.join(' '));
  ok(`${navn}: filmen i full kvalitet hentes ikke av seg selv`, !hentet.includes(HD), hentet.join(' '));
  ok(`${navn}: bare én filmfil hentes`, new Set(hentet).size === 1, [...new Set(hentet)].join(' '));
  await p.screenshot({ path: path.join(UT, `film-${navn}.png`) });
  await ctx.close();
}

(async () => {
  const br = await chromium.launch({ args: ARGS });
  await prov(br, 'mobil', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, { stor: false });
  await prov(br, 'smal', { viewport: { width: 880, height: 800 } }, { stor: false });
  await prov(br, 'skrivebord', { viewport: { width: 1440, height: 900 } }, { stor: true });
  await prov(br, 'skrivebord-rolig', { viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }, { stor: true, rolig: true });
  await prov(br, 'mobil-rolig', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce' }, { stor: false, rolig: true });
  await br.close();
  console.log(antallFeil ? `${antallFeil} feil` : 'Alt bestått');
  process.exit(antallFeil ? 1 : 0);
})();
