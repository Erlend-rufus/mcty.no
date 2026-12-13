/*
 * Kontroll av kommentarfunksjonen i 3D-viseren (assets/3d/viser-kommentar.js).
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8765 &
 *   node docs/3d-geitevikja/tools/test_kommentar.js http://localhost:8765 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Mottaket hos Netlify kan ikke testes lokalt:
 * POST-forespørselen fanges opp og sammenlignes med det statiske skjemaet i HTML-en.
 */
const { chromium, devices } = require('playwright');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8765').replace(/\/$/, '');
const UT = process.argv[3] || '.';
require('node:fs').mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
const res = []; const ok = (n, c, x='') => { res.push([c ? 'OK  ' : 'FEIL', n, x]); console.log(c ? 'OK  ' : 'FEIL', n, x); };
async function ny(br, opt, sti, feil) {
  const ctx = await br.newContext(opt);
  const p = await ctx.newPage();
  p.on('console', m => { if (m.type() === 'error') feil.push(sti + ': ' + m.text()); });
  p.on('pageerror', e => feil.push(sti + ': ' + e.message));
  await p.goto(B + sti, { waitUntil: 'load' });
  return p;
}
const start = async (p) => { await p.click('.viser-start'); await p.waitForSelector('.viser--aktiv', { timeout: 60000 }); await p.waitForTimeout(400); };
const midt = async (p, fx = 0.5, fy = 0.5) => { const b = await p.locator('.viser-flate canvas').boundingBox(); return { x: b.x + b.width * fx, y: b.y + b.height * fy }; };
(async () => {
  const br = await chromium.launch({ args: ARGS });
  const feil = [];
  // --- 1. statisk skjema ---
  let p = await ny(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/bolig/', feil);
  const statisk = await p.evaluate(async () => {
    const html = await (await fetch(location.pathname)).text();
    const d = new DOMParser().parseFromString(html, 'text/html');
    const f = d.querySelector('form[name="kommentar-geitevikja"]');
    return { netlify: f.getAttribute('data-netlify'), hp: f.getAttribute('netlify-honeypot'), navn: [...f.elements].filter(e => e.name).map(e => e.name),
      fn: f.querySelector('[name=form-name]').value, labels: [...f.querySelectorAll('textarea, input:not([type=hidden])')].filter(e => e.name !== 'bot-field').every(e => d.querySelector('label[for="' + e.id + '"]')) };
  });
  ok('statisk skjema i HTML', statisk.netlify === 'true' && statisk.hp === 'bot-field' && statisk.fn === 'kommentar-geitevikja' && statisk.labels, JSON.stringify(statisk.navn));
  ok('kommentarblokk skjult før start', await p.locator('[data-viser-kommentar]').isHidden());
  await start(p);
  ok('kommentarblokk synlig, modus av', await p.locator('[data-vk-modus]').getAttribute('aria-pressed') === 'false');
  // modus av: klikk setter ikke markør
  let m = await midt(p); await p.mouse.click(m.x, m.y);
  ok('modus av: klikk gir ikke skjema', await p.locator('.vk-skjema').isHidden());
  await p.click('[data-vk-modus]');
  // dra uten å sette markør
  const kam0 = await p.evaluate(() => document.querySelector('[data-viser]').viser.kamera.position.toArray());
  await p.mouse.move(m.x, m.y); await p.mouse.down(); await p.mouse.move(m.x + 120, m.y + 20, { steps: 6 }); await p.mouse.up();
  const kam1 = await p.evaluate(() => document.querySelector('[data-viser]').viser.kamera.position.toArray());
  ok('dra roterer og setter ikke markør', await p.locator('.vk-skjema').isHidden() && Math.hypot(kam0[0]-kam1[0], kam0[2]-kam1[2]) > 1);
  // klikk setter markør
  await p.mouse.click(m.x, m.y); await p.waitForTimeout(200);
  ok('klikk setter markør og åpner skjema', await p.locator('.vk-skjema').isVisible() && await p.locator('.vk-markor--utkast').isVisible());
  ok('fokus i tekstfeltet', await p.evaluate(() => document.activeElement.id === 'vk-kommentar'));
  const mb = await p.locator('.vk-markor--utkast').boundingBox(); m = await midt(p);
  ok('markør står ved klikkpunktet', Math.abs(mb.x + mb.width/2 - m.x) < 3 && Math.abs(mb.y + mb.height/2 - m.y) < 3, `${(mb.x+mb.width/2-m.x).toFixed(1)},${(mb.y+mb.height/2-m.y).toFixed(1)}`);
  await p.screenshot({ path: path.join(UT, '1-markor-skjema.png') });
  // tom innsending stoppes
  await p.fill('#vk-kommentar', 'Vinduet her ser ut til å stå for lavt & mangler karm? æøå');
  await p.fill('#vk-navn', 'Test Tester');
  // --- feilsituasjon ---
  let poster = [];
  await p.route('**/prosjekter/geitevikja/bolig/', (r) => { if (r.request().method() === 'POST') { poster.push(r.request()); return r.abort('failed'); } return r.continue(); });
  await p.click('.vk-skjema [type=submit]'); await p.waitForTimeout(500);
  ok('nettverksfeil: tekst beholdt, feilmelding', (await p.inputValue('#vk-kommentar')).startsWith('Vinduet') && /ikke sendt/.test(await p.textContent('[data-vk-status]')) && await p.locator('.vk-skjema').isVisible() && await p.locator('.vk-markor--utkast').isVisible());
  await p.screenshot({ path: path.join(UT, '2-feil.png') });
  await p.unroute('**/prosjekter/geitevikja/bolig/');
  // HTTP 500
  await p.route('**/prosjekter/geitevikja/bolig/', (r) => r.request().method() === 'POST' ? r.fulfill({ status: 500, body: 'x' }) : r.continue());
  await p.click('.vk-skjema [type=submit]'); await p.waitForTimeout(500);
  ok('HTTP 500: tekst beholdt', (await p.inputValue('#vk-kommentar')).startsWith('Vinduet') && /ikke sendt/.test(await p.textContent('[data-vk-status]')));
  await p.unroute('**/prosjekter/geitevikja/bolig/');
  // --- vellykket ---
  poster = [];
  await p.route('**/prosjekter/geitevikja/bolig/', (r) => { if (r.request().method() === 'POST') { poster.push({ url: r.request().url(), h: r.request().headers(), b: r.request().postData() }); return r.fulfill({ status: 200, contentType: 'text/html', body: '<html></html>' }); } return r.continue(); });
  await p.click('.vk-skjema [type=submit]'); await p.waitForTimeout(500);
  const q = new URLSearchParams(poster[0].b); const felt = Object.fromEntries(q);
  console.log(JSON.stringify(felt, null, 1));
  ok('POST til sidens adresse, urlencoded', poster.length === 1 && poster[0].url === B + '/prosjekter/geitevikja/bolig/' && poster[0].h['content-type'].startsWith('application/x-www-form-urlencoded'));
  ok('form-name stemmer', felt['form-name'] === 'kommentar-geitevikja');
  ok('feltnavn i POST = feltnavn i statisk HTML', JSON.stringify([...q.keys()].sort()) === JSON.stringify([...statisk.navn].sort()), [...q.keys()].join(','));
  ok('automatiske felt utfylt', ['punkt','punkt_utm','del','kamera','kamera_mal','kamera_retning','side','visning','skjerm','lenke'].every(k => felt[k] && felt[k].length > 3) && felt['bot-field'] === '');
  ok('bekreftelse uten å forlate siden', /er sendt/.test(await p.textContent('[data-vk-status]')) && p.url() === B + '/prosjekter/geitevikja/bolig/' && await p.locator('.vk-skjema').isHidden() && await p.locator('.vk-markor--sendt').count() === 1);
  await p.screenshot({ path: path.join(UT, '3-sendt.png') });
  await p.locator('[data-viser-kommentar]').screenshot({ path: path.join(UT, '3b-liste.png') });
  // --- etasje + rom ---
  await p.locator('[data-viser-etasjer] button').nth(2).click();
  /* Interiøret hentes ved første etasjevalg. Det ventes på at rommene vises, ikke bare på klokka. */
  await p.waitForFunction(() => document.querySelector('[data-viser]').viserTillegg.inne.some(x => x.userData.rom && x.visible && x.userData.gruppe === 'e2'), null, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(2000);
  const fr = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viserTillegg; const o = v.inne.find(x => x.userData.rom && x.visible && x.userData.gruppe === 'e2');
    o.geometry.computeBoundingBox(); const c = o.geometry.boundingBox.getCenter(new v.T.Vector3()); o.localToWorld(c); c.project(v.kamera); return { fx: (c.x + 1) / 2, fy: (1 - c.y) / 2, rom: o.userData.rom }; });
  await p.locator('.viser-flate canvas').scrollIntoViewIfNeeded();
  m = await midt(p, fr.fx, fr.fy); await p.mouse.click(m.x, m.y); await p.waitForTimeout(200);
  await p.fill('#vk-kommentar', 'Rommet virker trangt');
  await p.click('.vk-skjema [type=submit]'); await p.waitForTimeout(500);
  const f2 = Object.fromEntries(new URLSearchParams(poster[1].b)); console.log(JSON.stringify(f2, null, 1));
  ok('innendørs: rom og etasje med', /e2/.test(f2.visning) && /etasje=e2/.test(f2.lenke) && f2.rom.startsWith('e2-'), 'rom=' + f2.rom + ' del=' + f2.del);
  await p.screenshot({ path: path.join(UT, '4-etasje.png') });
  const lenke2 = f2.lenke, lenke1 = felt.lenke;
  const kamFor = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viser; return [...v.kamera.position.toArray(), ...v.styring.target.toArray()]; });
  // --- gjenbesøk: markører fra localStorage, også på den andre siden ---
  const ctx = p.context();
  const p2 = await ctx.newPage(); p2.on('console', mm => { if (mm.type() === 'error') feil.push('p2: ' + mm.text()); }); p2.on('pageerror', e => feil.push('p2: ' + e.message));
  await p2.goto(B + '/prosjekter/geitevikja/'); await start(p2);
  ok('egne kommentarer vises ved gjenbesøk (annen side)', await p2.locator('.vk-markor--sendt').count() === 2 && await p2.locator('[data-vk-liste] li').count() === 2);
  await p2.locator('[data-vk-liste] li button').nth(0).click(); await p2.waitForTimeout(1500); // siden ruller mykt til modellen
  { const b = await p2.locator('.vk-markor--sendt').first().boundingBox(); const c = await p2.locator('.viser-flate canvas').boundingBox();
    ok('Vis i modellen: kamera gjenskapt og markør synlig på samme sted', !!b && Math.abs((b.x + 22 - c.x) / c.width - 0.5) < 0.01 && Math.abs((b.y + 22 - c.y) / c.height - 0.5) < 0.01, b ? `${((b.x+22-c.x)/c.width).toFixed(3)},${((b.y+22-c.y)/c.height).toFixed(3)}` : 'skjult'); }
  await p2.screenshot({ path: path.join(UT, '5-gjenbesok.png'), fullPage: false });
  await p2.close(); await ctx.close();
  // --- lenkeparameter i ny kontekst (ingen lagring) ---
  p = await ny(br, { viewport: { width: 1280, height: 900 } }, lenke2.replace(B, ''), feil);
  await p.waitForSelector('.viser--aktiv', { timeout: 60000 }); await p.waitForTimeout(2500);
  const kamEtter = await p.evaluate(() => { const v = document.querySelector('[data-viser]').viser; return [...v.kamera.position.toArray(), ...v.styring.target.toArray()]; });
  const avvik = Math.max(...kamFor.map((v, i) => Math.abs(v - kamEtter[i])));
  ok('lenke: åpner uten trykk, samme kamera', avvik < 0.02, 'maks avvik ' + avvik.toFixed(4));
  ok('lenke: etasje valgt og markør vist', await p.locator('[data-viser-etasjer] button').nth(2).getAttribute('aria-pressed') === 'true' && await p.locator('.vk-markor--lenke').isVisible() && await p.locator('.vk-markor--sendt').count() === 0);
  const lb = await p.locator('.vk-markor--lenke').boundingBox(); const cb = await p.locator('.viser-flate canvas').boundingBox();
  ok('lenke: markøren står der testeren trykket', Math.abs(lb.x + 22 - (cb.x + cb.width * fr.fx)) < 4 && Math.abs(lb.y + 22 - (cb.y + cb.height * fr.fy)) < 4, `${(lb.x+22-cb.x-cb.width*fr.fx).toFixed(1)},${(lb.y+22-cb.y-cb.height*fr.fy).toFixed(1)}`);
  await p.screenshot({ path: path.join(UT, '6-lenke.png') });
  await p.context().close();
  p = await ny(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/?punkt=tull', feil);
  await p.waitForTimeout(500);
  ok('ugyldig lenke starter ikke modellen', !(await p.locator('.viser--aktiv').count()) && !(await p.locator('.viser--laster').count()));
  await p.context().close();
  p = await ny(br, { viewport: { width: 1280, height: 900 } }, lenke1.replace(B, ''), feil);
  await p.waitForSelector('.viser--aktiv', { timeout: 60000 }); await p.waitForTimeout(800);
  ok('lenke 1 (hele bygget) viser markør', await p.locator('.vk-markor--lenke').isVisible());
  await p.context().close();
  // --- tastatur alene ---
  p = await ny(br, { viewport: { width: 1280, height: 900 } }, '/prosjekter/geitevikja/bolig/', feil);
  poster = [];
  await p.route('**/prosjekter/geitevikja/bolig/', (r) => { if (r.request().method() === 'POST') { poster.push({ b: r.request().postData() }); return r.fulfill({ status: 200, body: '' }); } return r.continue(); });
  await p.locator('.viser-start').focus(); await p.keyboard.press('Enter');
  await p.waitForSelector('.viser--aktiv', { timeout: 60000 }); await p.waitForTimeout(400);
  await p.locator('[data-vk-modus]').focus(); await p.keyboard.press('Space');
  ok('tastatur: modus på', await p.locator('[data-vk-modus]').getAttribute('aria-pressed') === 'true');
  await p.keyboard.press('Shift+Tab'); // tilbake mot lerretet
  for (let i = 0; i < 6 && !(await p.evaluate(() => document.activeElement.tagName === 'CANVAS')); i++) await p.keyboard.press('Shift+Tab');
  ok('tastatur: lerretet nås med Tab', await p.evaluate(() => document.activeElement.tagName === 'CANVAS'));
  const k0 = await p.evaluate(() => document.querySelector('[data-viser]').viser.kamera.position.toArray());
  await p.keyboard.press('Shift+ArrowLeft'); await p.keyboard.press('Shift+ArrowDown');
  const k1 = await p.evaluate(() => document.querySelector('[data-viser]').viser.kamera.position.toArray());
  ok('tastatur: Shift+pil flytter siktet, ikke kameraet', JSON.stringify(k0) === JSON.stringify(k1) && await p.locator('.vk-sikte').isVisible() && await p.evaluate(() => document.querySelector('.vk-sikte').style.left === '46%'));
  await p.keyboard.press('ArrowLeft');
  const k2 = await p.evaluate(() => document.querySelector('[data-viser]').viser.kamera.position.toArray());
  ok('tastatur: pil alene roterer fortsatt', JSON.stringify(k1) !== JSON.stringify(k2));
  await p.screenshot({ path: path.join(UT, '7-sikte.png') });
  await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok('tastatur: Enter setter markør, fokus i tekstfelt', await p.evaluate(() => document.activeElement.id === 'vk-kommentar') && await p.locator('.vk-markor--utkast').isVisible());
  await p.keyboard.type('Sendt med tastatur'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); 
  ok('tastatur: Tab går til Send', await p.evaluate(() => document.activeElement.type === 'submit'));
  await p.keyboard.press('Enter'); await p.waitForTimeout(500);
  ok('tastatur: sendt', poster.length === 1 && /Sendt med tastatur/.test(decodeURIComponent(poster[0].b.replace(/\+/g, ' '))) && await p.evaluate(() => document.activeElement.tagName === 'CANVAS'));
  // avbryt
  await p.keyboard.press('Enter'); await p.waitForTimeout(200); await p.keyboard.type('skal bort');
  await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok('tastatur: Avbryt lukker og fjerner utkast', await p.locator('.vk-skjema').isHidden() && await p.locator('.vk-markor--utkast').count() === 0 && poster.length === 1);
  // markørknapp
  await p.locator('.vk-markor--sendt').first().focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok('markørknapp leser opp kommentaren', /Sendt med tastatur/.test(await p.textContent('[data-vk-status]')));
  // fjern
  await p.locator('[data-vk-liste] li button').nth(1).click();
  ok('fjern markør', await p.locator('.vk-markor--sendt').count() === 0 && await p.locator('[data-vk-egne]').isHidden());
  await p.context().close();
  // --- iPhone ---
  p = await ny(br, { ...devices['iPhone 13'] }, '/prosjekter/geitevikja/bolig/', feil);
  poster = [];
  await p.route('**/prosjekter/geitevikja/bolig/', (r) => { if (r.request().method() === 'POST') { poster.push({ b: r.request().postData() }); return r.fulfill({ status: 200, body: '' }); } return r.continue(); });
  await p.locator('.viser-start').tap(); await p.waitForSelector('.viser--aktiv', { timeout: 60000 }); await p.waitForTimeout(400);
  await p.locator('[data-vk-modus]').tap();
  await p.locator('.viser-flate canvas').scrollIntoViewIfNeeded();
  m = await midt(p); await p.touchscreen.tap(m.x, m.y); await p.waitForTimeout(300);
  ok('iPhone: trykk setter markør og åpner skjema', await p.locator('.vk-skjema').isVisible() && await p.locator('.vk-markor--utkast').count() === 1);
  await p.screenshot({ path: path.join(UT, '8-iphone-skjema.png') });
  await p.fill('#vk-kommentar', 'Fra mobil'); await p.locator('.vk-skjema [type=submit]').tap(); await p.waitForTimeout(500);
  const f3 = poster[0] ? Object.fromEntries(new URLSearchParams(poster[0].b)) : {};
  ok('iPhone: sendt med skjermstørrelse', /berøring ja/.test(f3.skjerm || '') && /390x/.test(f3.skjerm || ''), f3.skjerm);
  ok('iPhone: ingen vannrett rulling', await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await p.locator('.viser-flate').scrollIntoViewIfNeeded();
  await p.screenshot({ path: path.join(UT, '9-iphone-sendt.png') });
  // sveip (drag) på mobil setter ikke markør
  const cdp = await p.context().newCDPSession(p);
  m = await midt(p);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: m.x, y: m.y }] });
  for (let i = 1; i <= 5; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: m.x + i * 20, y: m.y }] });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await p.waitForTimeout(300);
  ok('iPhone: sveip setter ikke markør', await p.locator('.vk-skjema').isHidden());
  await p.context().close();
  const uventet = feil.filter((f, i) => !(i < 2 && /Failed to load resource/.test(f)));
  ok('ingen konsollfeil utenom de to framprovoserte sendefeilene', uventet.length === 0 && feil.length === 2, feil.join(' | '));
  await br.close();
  console.log('\n' + res.filter(r => r[0] === 'FEIL').length + ' feil av ' + res.length);
  process.exit(res.some(r => r[0] === 'FEIL') ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
