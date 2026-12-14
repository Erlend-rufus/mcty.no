/*
 * Kontroll av 360-bildene i 3D-viseren (assets/3d/viser-360.js) i nettleseren.
 *
 * Bruk, fra repo-roten:
 *   python3 -m http.server 8765 &
 *   node docs/3d-geitevikja/tools/test_360.js http://localhost:8765 /tmp/skjermbilder
 *
 * Krever Playwright med Chromium. Testen kontrollerer det som skjer i viseren: at ingen
 * bildefiler hentes før et ståsted er valgt, at bildet tegnes i riktig retning og uten søm,
 * at 3D-kameraet står i samme punkt og ser samme vei inn og ut, tastatur, mus, berøring,
 * bevegelsesstyring, redusert bevegelse, kommentarer i 360-bildet, og vekten.
 * Bildene selv (motiv, lys, kvalitet) må vurderes med øynene, se FASE-D-360.md.
 *
 * Med PANO_MAPPE=<mappe> i miljøet hentes manifestet og bildene fra den mappen i stedet for
 * assets/3d/360/ på nettstedet, så nye bilder kan prøves i visningen før de legges inn.
 */
const { chromium, devices } = require('playwright');
const zlib = require('node:zlib');
const fs = require('node:fs');
const path = require('node:path');
const B = (process.argv[2] || 'http://localhost:8765').replace(/\/$/, '');
const UT = process.argv[3] || '.';
const MAPPE = process.env.PANO_MAPPE || '';
fs.mkdirSync(UT, { recursive: true });
const ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
let antallFeil = 0;
const ok = (navn, c, x = '') => { if (!c) antallFeil += 1; console.log(c ? 'OK  ' : 'FEIL', navn, x); };
const STOY = /ReadPixels/; /* advarsel fra testens egen avlesning av bildet */
const naer = (a, b, t) => Math.abs(a - b) <= t;
const vinkel = (a, b) => ((((b - a) % 360) + 540) % 360) - 180;

async function apne(br, opt, sti = '/prosjekter/geitevikja/') {
  const ctx = await br.newContext(opt);
  if (MAPPE) await ctx.route('**/assets/3d/360/**', (r) => r.fulfill({ path: path.join(MAPPE, path.basename(new URL(r.request().url()).pathname)) }));
  const p = await ctx.newPage();
  const feil = [];
  const hentet = [];
  p.on('console', (m) => { if ((m.type() === 'error' || m.type() === 'warning') && !STOY.test(m.text())) feil.push(m.type() + ': ' + m.text()); });
  p.on('pageerror', (e) => feil.push('pageerror: ' + e.message + ' ' + String(e.stack).split('\n').slice(1, 4).join(' ')));
  p.on('request', (r) => hentet.push(r.url().replace(B, '')));
  await p.goto(B + sti, { waitUntil: 'load' });
  await p.waitForTimeout(300);
  const forStart = hentet.slice();
  await p.click('.viser-start');
  await p.waitForSelector('.viser--aktiv', { timeout: 120000 });
  await p.evaluate(() => document.querySelector('[data-viser]').omgivelser);
  await p.waitForFunction(() => !!document.querySelector('[data-viser]').viser360, null, { timeout: 30000 });
  await p.waitForTimeout(500);
  return { ctx, p, feil, hentet, forStart };
}
const tilstand = (p) => p.evaluate(() => document.querySelector('[data-viser]').viser360.tilstand());
const kamera = (p) => p.evaluate(() => {
  const v = document.querySelector('[data-viser]').viserTillegg;
  const d = v.styring.target.clone().sub(v.kamera.position).normalize();
  return {
    pos: v.kamera.position.toArray(), retning: Math.atan2(d.x, -d.z) * 180 / Math.PI, helning: Math.asin(d.y) * 180 / Math.PI,
    synsfelt: v.kamera.fov, oye: v.oye() ? v.oye().id : null, styring: v.styring.enabled, minste: v.styring.minDistance,
  };
});
const ventPa = (p, t = 'pa', grense = 30000) => p.waitForFunction((t) => document.querySelector('[data-viser]').viser360.tilstand().tilstand === t, t, { timeout: grense });
const ventNiva = (p, bredde, grense = 30000) => p.waitForFunction((b) => { const t = document.querySelector('[data-viser]').viser360.tilstand(); return t.niva >= b && t.lag === 1; }, bredde, { timeout: grense });
/* Venter til 3D-kameraet står stille. En fast ventetid holder ikke når maskinen er opptatt med annet. */
const ventStille = async (p, grense = 10000) => {
  const t0 = Date.now();
  let sist = '';
  await p.waitForTimeout(600);
  while (Date.now() - t0 < grense) {
    const k = await kamera(p);
    const na = [...k.pos, k.retning, k.helning, k.synsfelt].map((x) => x.toFixed(3)).join();
    if (na === sist) return;
    sist = na;
    await p.waitForTimeout(300);
  }
};
const bilde = async (p, navn) => { await p.waitForTimeout(500); await p.locator('.viser-flate').screenshot({ path: path.join(UT, navn), type: 'jpeg', quality: 86 }); };
const hentManifest = async () => (MAPPE ? JSON.parse(fs.readFileSync(path.join(MAPPE, '360.json'), 'utf8')) : (await fetch(B + '/assets/3d/360/360.json')).json());

/*
 * Tegner viseren det bildefilen sier? For et rutenett av punkter i bildet regnes retningen
 * ut for hånd, og fargen leses både fra 360-lerretet og fra bildefilen i samme retning.
 */
const tegnetMotFil = (p, retning, helning, synsfelt) => p.evaluate(async ([retning, helning, synsfelt]) => {
  const rot = document.querySelector('[data-viser]');
  const api = rot.viser360;
  const t = api.tilstand();
  const m = await (await fetch('/assets/3d/360/360.json')).json();
  const b = m.bilder.find((x) => x.id === t.sted);
  const niva = b.nivaer.find((n) => n.bredde === t.niva);
  const c = document.createElement('canvas');
  const g = c.getContext('2d', { willReadFrequently: true });
  const last = async (fil) => { const img = new Image(); img.src = '/assets/3d/360/' + fil; await img.decode(); return img; };
  if (niva.fliser) {
    /* Flisene settes sammen i halv størrelse. Det holder for sammenligningen, og sparer minne. */
    const { kolonner, rader, filer } = niva.fliser;
    c.width = niva.bredde / 2; c.height = niva.hoyde / 2;
    const fb = c.width / kolonner; const fh = c.height / rader;
    for (let i = 0; i < filer.length; i += 1) g.drawImage(await last(filer[i]), (i % kolonner) * fb, Math.floor(i / kolonner) * fh, fb, fh);
  } else {
    const img = await last(niva.fil);
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    g.drawImage(img, 0, 0);
  }
  const kilde = g.getImageData(0, 0, c.width, c.height).data;
  api.settBlikk(retning, helning, synsfelt);
  const lerret = api.lerret();
  const gl = lerret.getContext('webgl');
  const w = lerret.width; const h = lerret.height;
  const px = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  const R = Math.PI / 180;
  const f = (h / 2) / Math.tan(synsfelt * R / 2);
  const avvik = [];
  for (let iy = 1; iy < 12; iy += 1) {
    for (let ix = 1; ix < 20; ix += 1) {
      const x = Math.round(w * ix / 20); const y = Math.round(h * iy / 12);
      /* stråle gjennom bildepunktet, kamerabasis øst, nord, opp */
      const sx = x + 0.5 - w / 2; const sy = h / 2 - (y + 0.5);
      const fr = [Math.sin(retning * R) * Math.cos(helning * R), Math.cos(retning * R) * Math.cos(helning * R), Math.sin(helning * R)];
      const ho = [Math.cos(retning * R), -Math.sin(retning * R), 0];
      const op = [ho[1] * fr[2] - ho[2] * fr[1], ho[2] * fr[0] - ho[0] * fr[2], ho[0] * fr[1] - ho[1] * fr[0]];
      const d = [0, 1, 2].map((i) => sx * ho[i] + sy * op[i] + f * fr[i]);
      const l = Math.hypot(...d);
      const peiling = Math.atan2(d[0], d[1]) / R; const hoyde = Math.asin(d[2] / l) / R;
      const u = (((0.5 + (peiling - b.midt_retning) / 360) % 1) + 1) % 1;
      const vv = 0.5 - hoyde / 180;
      /* middel over 3 x 3 piksler i fila, for filtreringen i tegningen */
      const farge = [0, 0, 0];
      for (let dy = -1; dy <= 1; dy += 1) for (let dx = -1; dx <= 1; dx += 1) {
        const kx = ((Math.floor(u * c.width) + dx) % c.width + c.width) % c.width;
        const ky = Math.min(c.height - 1, Math.max(0, Math.floor(vv * c.height) + dy));
        for (let k = 0; k < 3; k += 1) farge[k] += kilde[(ky * c.width + kx) * 4 + k] / 9;
      }
      const i = ((h - 1 - y) * w + x) * 4;
      avvik.push((Math.abs(px[i] - farge[0]) + Math.abs(px[i + 1] - farge[1]) + Math.abs(px[i + 2] - farge[2])) / 3);
    }
  }
  avvik.sort((a, b2) => a - b2);
  return { median: avvik[Math.floor(avvik.length / 2)], p90: avvik[Math.floor(avvik.length * 0.9)], storst: avvik[avvik.length - 1], n: avvik.length, niva: t.niva };
}, [retning, helning, synsfelt]);

/* Sømmen: ser rett mot kolonnen der bildet møter seg selv, og måler spranget over den. */
const somITegningen = (p) => p.evaluate(async () => {
  const api = document.querySelector('[data-viser]').viser360;
  const m = await (await fetch('/assets/3d/360/360.json')).json();
  const b = m.bilder.find((x) => x.id === api.tilstand().sted);
  api.settBlikk(b.midt_retning + 180, 0, 50);
  const lerret = api.lerret();
  const gl = lerret.getContext('webgl');
  const w = lerret.width; const h = lerret.height;
  const px = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  const sprang = (x) => { let s = 0; for (let y = 0; y < h; y += 1) for (let k = 0; k < 3; k += 1) s += Math.abs(px[(y * w + x) * 4 + k] - px[(y * w + x + 1) * 4 + k]); return s / (h * 3); };
  const midt = Math.floor(w / 2) - 1;
  const naboer = [];
  for (let x = midt - 40; x <= midt + 40; x += 1) if (Math.abs(x - midt) > 2) naboer.push(sprang(x));
  naboer.sort((a, b2) => a - b2);
  return { ved: Math.max(sprang(midt - 1), sprang(midt), sprang(midt + 1)), median: naboer[Math.floor(naboer.length / 2)], storst: naboer[naboer.length - 1] };
});

(async () => {
  const br = await chromium.launch({ args: ARGS });
  const manifest = await hentManifest();
  const bilder = manifest.bilder;
  const forste = bilder[0];
  const hele = (b) => b.nivaer.filter((n) => !n.fliser);          /* nivåene som er ett bilde */
  const storste = (b) => hele(b)[hele(b).length - 1];
  const detalj = (b) => b.nivaer.find((n) => n.fliser);           /* detaljnivået i fliser, hvis bildet har det */
  console.log('manifest:', bilder.length, 'bilder:', bilder.map((b) => b.id + (b.test ? ' (test)' : '')).join(', '));

  /* ---------------- Skrivebord ---------------- */
  {
    console.log('\nSkrivebord 1280 x 900');
    const { ctx, p, feil, hentet, forStart } = await apne(br, { viewport: { width: 1280, height: 900 } });
    ok('før 3D-modellen åpnes er verken 360-koden eller bildene hentet', !forStart.some((u) => /360/.test(u)), forStart.filter((u) => /360/.test(u)).join(' '));
    ok('etter at 3D-modellen er åpnet er ingenting under assets/3d/360/ hentet', !hentet.some((u) => u.includes('/assets/3d/360/')), hentet.filter((u) => u.includes('/360/')).join(' '));
    const ui = await p.evaluate(() => {
      const g = document.querySelector('.viser-360');
      const s = g.querySelector('select');
      return {
        merke: g.querySelector('label').textContent, forMerke: g.querySelector('label').htmlFor === s.id,
        grupper: [...s.querySelectorAll('optgroup')].map((o) => o.label + ':' + o.children.length), note: g.querySelector('.viser-note').textContent,
        beskrevet: s.getAttribute('aria-describedby') === g.querySelector('.viser-note').id,
        skjult: ['.v360-topp', '.v360-fot', '.v360-tilbud'].map((q) => getComputedStyle(document.querySelector(q)).display),
        lerreter: document.querySelectorAll('.viser-flate canvas').length,
      };
    });
    ok('listen har merkelapp og grupper', ui.merke === '360-bilder' && ui.forMerke && ui.beskrevet && ui.grupper.length === 3, ui.grupper.join(', '));
    ok('teksten sier Illustrasjon og at bildene er rendret fra målte data og tegninger', /^Illustrasjon\./.test(ui.note) && /rendret fra målte data og tegninger/.test(ui.note));
    ok('ingenting av 360-visningen synes før et ståsted er valgt, og viseren har ett lerret som før', ui.skjult.every((d) => d === 'none') && ui.lerreter === 1, ui.skjult.join(' '));
    ok('teksten har ikke utropstegn eller lang tankestrek', !/[!—]/.test(ui.note));

    /* Åpne et bilde fra oversikten. Kameraet flyr til ståstedet, og bildet tones inn. */
    const etikettFor = await p.getAttribute('.viser-flate canvas', 'aria-label');
    /* Tilstanden leses i siden, én gang per bilderamme, så ingen ramme i overtoningen går tapt når maskinen er treg. */
    await p.evaluate(() => {
      window.v360inn = [];
      const se = () => {
        const l = document.querySelector('.v360-lerret');
        const t = document.querySelector('[data-viser]').viser360.tilstand().tilstand;
        window.v360inn.push({ t, o: l ? getComputedStyle(l).opacity : '0', vis: l ? getComputedStyle(l).display : 'none' });
        if (t !== 'pa' && window.v360inn.length < 5000) requestAnimationFrame(se);
      };
      requestAnimationFrame(se);
    });
    const t0 = Date.now();
    await p.selectOption('.viser-360 select', forste.id);
    await ventPa(p);
    const apnet = Date.now() - t0;
    const underveis = await p.evaluate(() => window.v360inn);
    ok('bildet tones inn over 3D-bildet', underveis.some((s) => s.t === 'inn' && s.vis !== 'none' && Number(s.o) > 0 && Number(s.o) < 1), underveis.filter((s) => s.t === 'inn').map((s) => Number(s.o).toFixed(2)).join(' '));
    const rekke = hentet.filter((u) => u.includes('/assets/3d/360/'));
    ok('først manifestet, så forhåndsvisningen', rekke[0] === '/assets/3d/360/360.json' && rekke[1] === '/assets/3d/360/' + forste.nivaer[0].fil, rekke.join(' '));
    await ventNiva(p, storste(forste).bredde);
    const rekke2 = hentet.filter((u) => u.includes('/assets/3d/360/'));
    ok('så full oppløsning, og ingenting annet', rekke2.length === (hele(forste).length > 1 ? 3 : 2) && rekke2[rekke2.length - 1].endsWith(storste(forste).fil), rekke2.join(' '));
    let t = await tilstand(p);
    let k = await kamera(p);
    console.log('     åpnet på', apnet, 'ms (med programvaregrafikk), nivå', t.niva);
    ok('bildet åpner i ståstedets blikkretning', naer(vinkel(t.retning, forste.start_retning), 0, 0.01) && naer(t.helning, forste.start_helning || 0, 0.01) && t.synsfelt === 65, `${t.retning.toFixed(2)} mot ${forste.start_retning}`);
    const fasit = [forste.pos[0], forste.pos[2], -forste.pos[1]];
    ok('3D-kameraet står i ståstedet og ser samme vei', k.pos.every((v, i) => naer(v, fasit[i], 0.002)) && naer(vinkel(k.retning, t.retning), 0, 0.05) && naer(k.helning, t.helning, 0.05) && k.synsfelt === 65, k.pos.map((v) => v.toFixed(3)).join(' '));
    const punkt = await p.evaluate((id) => {
      const v = document.querySelector('[data-viser]').viserTillegg;
      const u = v.modell.viser.utsiktspunkt.find((q) => q.id === id);
      return u ? v.fraBygg(u.bygg, u.lokal_mm).toArray() : null;
    }, forste.utsiktspunkt);
    if (punkt) ok('ståstedet i bildet er utsiktspunktet i modelldataene (2 cm)', punkt.every((v, i) => naer(v, fasit[i], 0.02)), punkt.map((v) => v.toFixed(3)).join(' '));
    const vist = await p.evaluate(() => ({
      merke: getComputedStyle(document.querySelector('.viser-merke')).display !== 'none' && document.querySelector('.viser-merke').textContent,
      fot: document.querySelector('.v360-merke').textContent, sted: document.querySelector('.v360-sted').textContent,
      etikett: document.querySelector('.viser-flate canvas').getAttribute('aria-label'), status: document.querySelector('.viser-status').textContent,
      retning: document.querySelector('.v360-retning').textContent, beroring: document.querySelector('.viser-flate canvas').style.touchAction,
      knapper: [...document.querySelectorAll('.v360-topp button, .v360-fot button')].map((b) => (b.getAttribute('aria-label') || b.textContent) + ':' + Math.round(b.getBoundingClientRect().height)),
    }));
    ok('merket Illustrasjon står i bildet, og bildeteksten sier hva bildet er', vist.merke === 'Illustrasjon' && /^Illustrasjon\./.test(vist.fot), vist.fot);
    ok('lerretet og statuslinjen forteller hva som vises', /^360-bilde, illustrasjon: /.test(vist.etikett) && /^360-bilde: .*Ser mot /.test(vist.status), vist.status);
    ok('knappene i bildet har navn og er minst 44 piksler høye', vist.knapper.length >= 3 && vist.knapper.every((s) => Number(s.split(':')[1]) >= 44 && s.split(':')[0].length > 3), vist.knapper.join(', '));
    await bilde(p, 'faseD-skrivebord-360.jpg');

    /* Tegningen mot bildefilen, i flere retninger. */
    for (const [r, h, s] of [[forste.midt_retning, 0, 65], [forste.midt_retning + 90, 10, 65], [forste.midt_retning - 135, -20, 50], [forste.midt_retning + 180, 0, 80], [forste.midt_retning + 40, 60, 65], [forste.midt_retning, -70, 65]]) {
      const a = await tegnetMotFil(p, r, h, s);
      ok(`tegningen stemmer med bildefilen i retning ${Math.round(r)}, helning ${h}`, a.median < 3 && a.p90 < 16, `median ${a.median.toFixed(1)}, 90 % under ${a.p90.toFixed(1)}, størst ${a.storst.toFixed(0)} av 255`);
    }
    const som = await somITegningen(p);
    ok('ingen søm der bildet møter seg selv', som.ved <= Math.max(som.storst, som.median * 3), `sprang ${som.ved.toFixed(2)} mot ${som.median.toFixed(2)} mellom vanlige nabokolonner, størst ${som.storst.toFixed(2)}`);
    await bilde(p, 'faseD-skrivebord-som.jpg');
    await p.evaluate((b) => document.querySelector('[data-viser]').viser360.settBlikk(b.start_retning, 0, 65), forste);

    /* Tastatur */
    await p.focus('.viser-flate canvas');
    await p.keyboard.press('ArrowRight');
    await p.keyboard.press('ArrowRight');
    await p.keyboard.press('ArrowUp');
    await p.keyboard.press('+');
    await p.waitForTimeout(900);
    t = await tilstand(p);
    k = await kamera(p);
    ok('piltaster dreier blikket, pluss zoomer inn', naer(vinkel(forste.start_retning + 15, t.retning), 0, 0.02) && naer(t.helning, 7.5, 0.02) && naer(t.synsfelt, 55.25, 0.02), `${t.retning.toFixed(2)} ${t.helning.toFixed(2)} ${t.synsfelt.toFixed(2)}`);
    ok('3D-kameraet følger med og blir stående i ståstedet', k.pos.every((v, i) => naer(v, fasit[i], 0.002)) && naer(vinkel(k.retning, t.retning), 0, 0.05) && naer(k.synsfelt, t.synsfelt, 0.01));
    for (let i = 0; i < 12; i += 1) await p.keyboard.press('-');
    await p.waitForTimeout(700);
    ok('zoom ut stopper ved 90 grader', naer((await tilstand(p)).synsfelt, 90, 0.01));
    for (let i = 0; i < 12; i += 1) await p.keyboard.press('+');
    await p.waitForTimeout(700);
    ok('zoom inn stopper ved 35 grader', naer((await tilstand(p)).synsfelt, 35, 0.01));
    for (let i = 0; i < 20; i += 1) await p.keyboard.press('ArrowUp');
    await p.waitForTimeout(700);
    ok('blikket stopper før rett opp', naer((await tilstand(p)).helning, 85, 0.01));
    for (let i = 0; i < 6; i += 1) await p.keyboard.press('ArrowRight');
    await p.waitForTimeout(500);
    ok('himmelretningen leses opp når den skifter', /^Ser mot (nord|nordøst|øst|sørøst|sør|sørvest|vest|nordvest)\.$/.test(await p.textContent('.viser-status')), await p.textContent('.viser-status'));
    await p.keyboard.press('Home');
    await p.waitForTimeout(900);
    t = await tilstand(p);
    ok('Home gir startretningen', naer(vinkel(t.retning, forste.start_retning), 0, 0.02) && naer(t.helning, forste.start_helning || 0, 0.02) && naer(t.synsfelt, 65, 0.02));

    /* Mus: bildet følger pekeren. */
    const flate = await p.locator('.viser-flate').boundingBox();
    await p.mouse.move(flate.x + 700, flate.y + 300);
    await p.mouse.down();
    await p.mouse.move(flate.x + 500, flate.y + 360, { steps: 6 });
    await p.waitForTimeout(250);
    await p.mouse.up();
    await p.waitForTimeout(400);
    t = await tilstand(p);
    const grader = 65 / flate.height;
    ok('drag flytter bildet med pekeren', naer(vinkel(forste.start_retning + 200 * grader, t.retning), 0, 0.3) && naer(t.helning, 60 * grader, 0.3), `${vinkel(forste.start_retning, t.retning).toFixed(2)} og ${t.helning.toFixed(2)}, ventet ${(200 * grader).toFixed(2)} og ${(60 * grader).toFixed(2)}`);
    await p.evaluate(() => window.scrollTo(0, 0));
    const fl1 = await p.locator('.viser-flate').boundingBox();
    await p.mouse.move(fl1.x + 600, fl1.y + 300);
    await p.mouse.wheel(0, 300);
    await p.waitForTimeout(300);
    ok('musehjulet zoomer ikke uten Ctrl', naer((await tilstand(p)).synsfelt, 65, 0.01));
    const rullet = await p.evaluate(() => window.scrollY);
    await p.evaluate(() => document.querySelector('.viser-flate').scrollIntoView({ block: 'center', behavior: 'instant' }));
    await p.waitForTimeout(300);
    const fl2 = await p.locator('.viser-flate').boundingBox();
    await p.mouse.move(fl2.x + 600, fl2.y + 300);
    const rulletFor = await p.evaluate(() => window.scrollY);
    await p.keyboard.down('Control');
    await p.mouse.wheel(0, -200);
    await p.keyboard.up('Control');
    await p.waitForTimeout(600);
    ok('uten Ctrl ruller musehjulet siden som ellers', rullet > 0, `${rullet} piksler`);
    ok('Ctrl og musehjul zoomer, og siden står stille', (await tilstand(p)).synsfelt < 60 && (await p.evaluate(() => window.scrollY)) === rulletFor, (await tilstand(p)).synsfelt.toFixed(1));
    await p.click('.v360-fot button[aria-label="Zoom ut"]');
    await p.waitForTimeout(500);
    ok('zoomknappene virker', (await tilstand(p)).synsfelt > 50);

    /* Kommentar i 360-bildet */
    await p.evaluate(() => document.querySelector('.viser-kommentar [data-vk-modus]').scrollIntoView({ block: 'center', behavior: 'instant' }));
    await p.click('[data-vk-modus]');
    await p.evaluate(() => document.querySelector('.viser-flate').scrollIntoView({ block: 'start', behavior: 'instant' }));
    await p.evaluate((b) => document.querySelector('[data-viser]').viser360.settBlikk(b.start_retning, -15, 65), forste);
    const fl = await p.locator('.viser-flate').boundingBox();
    await p.mouse.click(fl.x + fl.width * 0.5, fl.y + fl.height * 0.7);
    await p.waitForTimeout(400);
    const kom = await p.evaluate(() => {
      const s = document.querySelector('.vk-skjema');
      const m = document.querySelector('.vk-markor--utkast');
      const r = m && m.getBoundingClientRect();
      const f = document.querySelector('.viser-flate').getBoundingClientRect();
      return { skjult: s.hidden, visning: s.elements.visning.value, punkt: s.elements.punkt.value, kamera: s.elements.kamera.value, retning: s.elements.kamera_retning.value, markor: r ? [(r.left + r.width / 2 - f.left) / f.width, (r.top + r.height / 2 - f.top) / f.height] : null };
    });
    ok('kommentar kan settes i 360-bildet', !kom.skjult && /360-bilde: /.test(kom.visning) && /x=/.test(kom.punkt), kom.visning.slice(0, 90));
    ok('kommentaren får ståstedet som kamera og blikkretningen', kom.kamera.includes('x=' + fasit[0].toFixed(2)) && /kompass \d+ grader/.test(kom.retning), kom.kamera + ' | ' + kom.retning);
    ok('markøren står der det ble trykket', kom.markor && naer(kom.markor[0], 0.5, 0.01) && naer(kom.markor[1], 0.7, 0.012), kom.markor && kom.markor.map((v) => v.toFixed(3)).join(' '));
    await p.evaluate((b) => document.querySelector('[data-viser]').viser360.settBlikk(b.start_retning + 10, -15, 65), forste);
    const flyttet = await p.evaluate(() => { const m = document.querySelector('.vk-markor--utkast').getBoundingClientRect(); const f = document.querySelector('.viser-flate').getBoundingClientRect(); return (m.left + m.width / 2 - f.left) / f.width; });
    ok('markøren følger bildet når blikket dreies', flyttet < 0.46 && flyttet > 0.3, flyttet.toFixed(3));
    await bilde(p, 'faseD-skrivebord-kommentar.jpg');
    await p.focus('.viser-flate canvas');
    await p.keyboard.press('Escape');
    ok('Esc slår først av kommenteringen, bildet blir stående', (await tilstand(p)).tilstand === 'pa' && (await p.getAttribute('[data-vk-modus]', 'aria-pressed')) === 'false');
    await p.click('[data-vk-avbryt]');

    /* Ut igjen: samme retning i 3D. */
    await p.evaluate((b) => document.querySelector('[data-viser]').viser360.settBlikk(b.start_retning + 33, 12, 48), forste);
    await p.focus('.viser-flate canvas');
    await p.keyboard.press('Escape');
    const ut = [];
    for (let i = 0; i < 30; i += 1) {
      const s = await p.evaluate(() => { const l = document.querySelector('.v360-lerret'); return { t: document.querySelector('[data-viser]').viser360.tilstand().tilstand, o: l ? getComputedStyle(l).opacity : '0' }; });
      ut.push(s);
      if (s.t === 'av') break;
      await p.waitForTimeout(60);
    }
    await ventPa(p, 'av');
    await p.waitForTimeout(200);
    k = await kamera(p);
    ok('bildet tones ut', ut.some((s) => s.t === 'ut' && Number(s.o) < 1));
    ok('tilbake i 3D i samme punkt og retning', k.pos.every((v, i) => naer(v, fasit[i], 0.002)) && naer(vinkel(k.retning, forste.start_retning + 33), 0, 0.05) && naer(k.helning, 12, 0.05) && k.synsfelt === 65 && k.styring === true, `${k.retning.toFixed(2)} ${k.helning.toFixed(2)}`);
    const etter = await p.evaluate(() => ({
      etikett: document.querySelector('.viser-flate canvas').getAttribute('aria-label'), beroring: document.querySelector('.viser-flate canvas').style.touchAction,
      velger: document.querySelector('.viser-360 select').value, skjult: ['.v360-topp', '.v360-fot'].every((q) => getComputedStyle(document.querySelector(q)).display === 'none') && document.querySelectorAll('.viser-flate canvas').length === 1,
      tilbud: getComputedStyle(document.querySelector('.v360-tilbud')).display !== 'none', status: document.querySelector('.viser-status').textContent,
      klasse: document.querySelector('[data-viser]').classList.contains('viser--360'),
    }));
    ok('viseren er satt tilbake', etter.etikett === etikettFor && etter.beroring === 'pan-y' && etter.velger === '' && etter.skjult && !etter.klasse && etter.status === 'Du er tilbake i 3D-modellen.', JSON.stringify(etter));
    ok('3D-visningen tilbyr 360-bildet fra samme sted', etter.tilbud);
    /* 3D-visningen virker etterpå: tegningen endrer seg når kameraet dreies. */
    const piksler = () => p.evaluate(() => {
      const v = document.querySelector('[data-viser]').viserTillegg;
      v.renderer.render(v.scene, v.kamera);
      const gl = v.renderer.getContext();
      const b = new Uint8Array(4 * 64);
      let sum = 0;
      for (let i = 0; i < 8; i += 1) { gl.readPixels(Math.floor(gl.drawingBufferWidth * (i + 0.5) / 8), Math.floor(gl.drawingBufferHeight / 2), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, b, i * 4); }
      for (let i = 0; i < 32; i += 1) sum += b[i] * (i + 1);
      return sum;
    });
    const for3d = await piksler();
    await p.focus('.viser-flate canvas');
    for (let i = 0; i < 4; i += 1) await p.keyboard.press('ArrowLeft');
    await p.waitForTimeout(300);
    const k2 = await kamera(p);
    ok('3D-visningen virker etterpå: piltast dreier og bildet tegnes på nytt', naer(vinkel(k.retning, k2.retning), -30, 0.1) && (await piksler()) !== for3d, vinkel(k.retning, k2.retning).toFixed(1));
    await bilde(p, 'faseD-skrivebord-3d-etter.jpg');

    /* Inn fra øyehøyde: samme retning inn. */
    const inn = await kamera(p);
    await p.click('.v360-tilbud');
    await ventPa(p);
    t = await tilstand(p);
    ok('«Se 360-bilde herfra» åpner bildet i retningen 3D-kameraet hadde', naer(vinkel(t.retning, inn.retning), 0, 0.05) && naer(t.helning, inn.helning, 0.05), `${t.retning.toFixed(2)} mot ${inn.retning.toFixed(2)}`);
    ok('fokus står på lerretet etter knappen i bildet', await p.evaluate(() => document.activeElement === document.querySelector('.viser-flate canvas')));

    /* Et annet valg i viseren lukker bildet og gjør det valget sier. */
    await p.click('[data-viser-utsikt] [data-id="fugl"]');
    await ventStille(p);
    k = await kamera(p);
    ok('et utsiktspunkt i viseren lukker bildet og flytter 3D-kameraet dit', (await tilstand(p)).tilstand === 'av' && k.oye === null && k.styring === true && k.synsfelt === 38 && Math.hypot(k.pos[0] - fasit[0], k.pos[2] - fasit[2]) > 30, k.pos.map((v) => v.toFixed(1)).join(' '));
    await bilde(p, 'faseD-skrivebord-fugl-etter.jpg');

    /* Flere ståsteder: bytte mellom bilder, og punkter ute. */
    if (bilder.length > 1) {
      const andre = bilder.find((b) => b.id !== forste.id && b.gruppe !== 'Ute') || bilder[1];
      await p.selectOption('.viser-360 select', forste.id);
      await ventPa(p);
      await p.selectOption('.viser-360 select', andre.id);
      await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, andre.id, { timeout: 30000 });
      await ventNiva(p, storste(andre).bredde);
      t = await tilstand(p);
      k = await kamera(p);
      const f2 = [andre.pos[0], andre.pos[2], -andre.pos[1]];
      ok('bytte til et annet ståsted flytter bildet og 3D-kameraet', t.tilstand === 'pa' && k.pos.every((v, i) => naer(v, f2[i], 0.002)) && naer(vinkel(t.retning, andre.start_retning), 0, 0.05), andre.id);
      const a = await tegnetMotFil(p, andre.midt_retning + 20, 5, 65);
      ok('det nye bildet tegnes riktig', a.median < 3 && a.p90 < 16, `median ${a.median.toFixed(1)}`);
      await p.click('.v360-topp button');
      await ventPa(p, 'av');
    }
    for (const b of bilder.filter((x) => x.gruppe === 'Ute')) {
      await p.selectOption('.viser-360 select', b.id);
      await ventPa(p);
      await ventNiva(p, storste(b).bredde);
      t = await tilstand(p);
      k = await kamera(p);
      const f2 = [b.pos[0], b.pos[2], -b.pos[1]];
      ok(`${b.id}: 3D-kameraet står i ståstedet`, k.pos.every((v, i) => naer(v, f2[i], 0.002)), `retning ${t.retning.toFixed(1)}, helning ${t.helning.toFixed(1)}`);
      const a = await tegnetMotFil(p, b.start_retning, b.start_helning || 0, 65);
      ok(`${b.id}: tegningen stemmer med bildefilen`, a.median < 3 && a.p90 < 16, `median ${a.median.toFixed(1)}`);
      await bilde(p, `faseD-skrivebord-${b.id}.jpg`);
      await p.click('.v360-topp button');
      await ventPa(p, 'av');
      await p.waitForTimeout(1300);
      k = await kamera(p);
      ok(`${b.id}: 3D-visningen er brukbar etterpå`, k.styring === true && Number.isFinite(k.pos[0]) && k.minste >= 0.1, `øye ${k.oye}, synsfelt ${k.synsfelt}`);
    }

    /* Et ståsted uten bilde. */
    const mangler = await p.evaluate((ids) => document.querySelector('[data-viser]').viser360.steder.map((s) => s.id).find((id) => !ids.includes(id)), bilder.map((b) => b.id));
    if (mangler) {
      await p.selectOption('.viser-360 select', mangler);
      await p.waitForTimeout(600);
      ok('et ståsted uten bilde gir beskjed og blir stående i 3D', (await tilstand(p)).tilstand === 'av' && /ikke laget ennå/.test(await p.textContent('.viser-status')) && await p.evaluate((id) => document.querySelector(`.viser-360 option[value="${id}"]`).disabled, mangler));
    }
    ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- Redusert bevegelse ---------------- */
  {
    console.log('\nRedusert bevegelse');
    const { ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
    await p.selectOption('.viser-360 select', forste.id);
    const sett = [];
    for (let i = 0; i < 25; i += 1) {
      const s = await p.evaluate(() => { const l = document.querySelector('.v360-lerret'); return { t: document.querySelector('[data-viser]').viser360.tilstand().tilstand, o: l ? getComputedStyle(l).opacity : '0', vis: l ? getComputedStyle(l).display : 'none' }; });
      sett.push(s);
      if (s.t === 'pa') break;
      await p.waitForTimeout(40);
    }
    await ventPa(p);
    ok('bildet vises uten overtoning', !sett.some((s) => s.vis !== 'none' && Number(s.o) < 1));
    await p.focus('.viser-flate canvas');
    await p.keyboard.press('ArrowRight');
    const t = await tilstand(p);
    ok('tastetrykk flytter blikket i ett steg', naer(vinkel(forste.start_retning + 7.5, t.retning), 0, 0.001), t.retning.toFixed(3));
    const fl = await p.locator('.viser-flate').boundingBox();
    await p.mouse.move(fl.x + 600, fl.y + 300);
    await p.mouse.down();
    await p.mouse.move(fl.x + 400, fl.y + 300, { steps: 3 });
    await p.mouse.up();
    const a = (await tilstand(p)).retning;
    await p.waitForTimeout(400);
    ok('bildet glir ikke videre etter et drag', naer((await tilstand(p)).retning, a, 0.001));
    await p.keyboard.press('Escape');
    const rett = await p.evaluate(() => document.querySelector('[data-viser]').viser360.tilstand().tilstand);
    ok('Esc lukker bildet straks', rett === 'av');
    ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- iPhone ---------------- */
  {
    console.log('\niPhone 13 (emulert)');
    const { ctx, p, feil, hentet } = await apne(br, { ...devices['iPhone 13'] });
    ok('ingenting under assets/3d/360/ er hentet før valg', !hentet.some((u) => u.includes('/assets/3d/360/')));
    await p.selectOption('.viser-360 select', forste.id);
    await ventPa(p);
    const mobilniva = hele(forste).filter((n) => n.bredde <= 2048).pop();
    await ventNiva(p, mobilniva.bredde);
    await p.waitForTimeout(600);
    let rekke = hentet.filter((u) => u.includes('/assets/3d/360/') && /\.webp$/.test(u));
    ok('mobil får forhåndsvisningen og så 2048-bildet', rekke.length === (forste.nivaer[0] === mobilniva ? 1 : 2) && rekke[rekke.length - 1].endsWith(mobilniva.fil), rekke.join(' '));
    const m = await p.evaluate(() => {
      const f = document.querySelector('.viser-flate').getBoundingClientRect();
      const inni = (q) => [...document.querySelectorAll(q)].every((e) => { const r = e.getBoundingClientRect(); return r.width === 0 || (r.left >= f.left - 1 && r.right <= f.right + 1 && r.top >= f.top - 1 && r.bottom <= f.bottom + 1); });
      const kryss = (a, b) => { const x = document.querySelector(a).getBoundingClientRect(); const y = document.querySelector(b).getBoundingClientRect(); return !(x.right <= y.left || y.right <= x.left || x.bottom <= y.top || y.bottom <= x.top); };
      return {
        inni: inni('.v360-boks, .v360-topp button, .v360-fot button, .v360-fot p'), gyro: !!document.querySelector('.v360-gyro'),
        overlapp: ['.v360-boks', '.v360-topp button'].some((q) => kryss(q, '.viser-merke') || kryss(q, '.v360-fot')) || kryss('.v360-boks', '.v360-topp button') || kryss('.v360-tekst', '.v360-verktoy'),
        beroring: document.querySelector('.viser-flate canvas').style.touchAction,
        bredde: document.documentElement.scrollWidth <= window.innerWidth, lerret: [document.querySelector('.v360-lerret').width, document.querySelector('.v360-lerret').height],
        ventet: Math.round(document.querySelector('.viser-flate').clientWidth * Math.min(window.devicePixelRatio, 2)), fri: 1 - (document.querySelector('.v360-topp').getBoundingClientRect().height + document.querySelector('.v360-fot').getBoundingClientRect().height) / f.height,
      };
    });
    ok('knapper og tekst i bildet ligger innenfor bildet og dekker ikke hverandre eller merket Illustrasjon', m.inni && !m.overlapp);
    ok('siden får ikke vannrett rulling', m.bredde);
    ok('lerretet tegnes med dobbel pikseltetthet', Math.abs(m.lerret[0] - m.ventet) <= 1, m.lerret.join(' x '));
    ok('minst halve bildehøyden er fri for knapper og tekst', m.fri >= 0.5, Math.round(m.fri * 100) + ' %');
    await bilde(p, 'faseD-mobil-360.jpg');

    /* Sveip: en finger dreier blikket, også opp og ned. */
    const cdp = await ctx.newCDPSession(p);
    const fl = await p.locator('.viser-flate').boundingBox();
    const finger = async (type, punkter) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: punkter.map(([x, y], i) => ({ x: fl.x + x, y: fl.y + y, id: i })) });
    let t = await tilstand(p);
    await finger('touchStart', [[300, 200]]);
    for (let i = 1; i <= 6; i += 1) { await finger('touchMove', [[300 - i * 20, 200 + i * 10]]); await p.waitForTimeout(30); }
    await p.waitForTimeout(250);
    await finger('touchEnd', []);
    await p.waitForTimeout(500);
    const t2 = await tilstand(p);
    const grader = 65 / fl.height;
    ok('sveip med en finger dreier blikket vannrett og loddrett', naer(vinkel(t.retning, t2.retning), 120 * grader, 0.5) && naer(t2.helning - t.helning, 60 * grader, 0.5) && m.beroring === 'none', `${vinkel(t.retning, t2.retning).toFixed(2)} og ${(t2.helning - t.helning).toFixed(2)}`);
    if (storste(forste).bredde > mobilniva.bredde) {
      await ventNiva(p, storste(forste).bredde);
      rekke = hentet.filter((u) => u.includes('/assets/3d/360/') && /\.webp$/.test(u));
      ok('full oppløsning hentes på mobil først etter at besøkende har tatt i bildet', rekke[rekke.length - 1].endsWith(storste(forste).fil), rekke.join(' '));
    }
    /* To fingre zoomer. */
    await finger('touchStart', [[150, 250], [250, 250]]);
    for (let i = 1; i <= 5; i += 1) { await finger('touchMove', [[150 - i * 10, 250], [250 + i * 10, 250]]); await p.waitForTimeout(30); }
    await finger('touchEnd', []);
    await p.waitForTimeout(600);
    ok('to fingre zoomer inn', (await tilstand(p)).synsfelt < 45, (await tilstand(p)).synsfelt.toFixed(1));
    if (detalj(forste)) {
      await p.waitForTimeout(1500);
      ok('detaljnivået i fliser hentes ikke på mobil, heller ikke etter zoom', !hentet.some((u) => detalj(forste).fliser.filer.some((f) => u.endsWith(f))) && (await tilstand(p)).niva <= storste(forste).bredde);
    }

    /* Bevegelsesstyring: valgfri, slås på med knapp. */
    ok('bevegelsesstyring er av til knappen trykkes', m.gyro && (await tilstand(p)).gyro === false);
    await p.evaluate((b) => document.querySelector('[data-viser]').viser360.settBlikk(b.start_retning, 0, 65), forste);
    /* Nettleseren spør om tillatelse. Uten tillatelse skal bildet fortsatt styres med fingeren. */
    const spor = await p.evaluate(() => typeof DeviceOrientationEvent.requestPermission === 'function');
    if (spor) {
      await p.tap('.v360-gyro');
      await p.waitForTimeout(400);
      ok('uten tillatelse blir bevegelsesstyringen stående av, med beskjed', (await tilstand(p)).gyro === false && /ikke tillatt/.test(await p.textContent('.viser-status')), await p.textContent('.viser-status'));
      await ctx.grantPermissions(['accelerometer', 'gyroscope', 'magnetometer']);
    }
    await p.tap('.v360-gyro');
    await p.waitForTimeout(300);
    const send = (alpha, beta, gamma) => p.evaluate(([alpha, beta, gamma]) => window.dispatchEvent(new DeviceOrientationEvent('deviceorientation', { alpha, beta, gamma })), [alpha, beta, gamma]);
    await send(10, 90, 0);
    await p.waitForTimeout(400);
    t = await tilstand(p);
    ok('første måling flytter ikke blikket vannrett', t.gyro && naer(vinkel(t.retning, forste.start_retning), 0, 0.2) && naer(t.helning, 0, 0.5), `${t.retning.toFixed(1)} ${t.helning.toFixed(1)}`);
    await send(40, 110, 0);
    await p.waitForTimeout(500);
    t = await tilstand(p);
    ok('enheten dreid 30 grader mot venstre og vippet 20 grader opp gir samme bevegelse i bildet', naer(vinkel(forste.start_retning, t.retning), -30, 0.5) && naer(t.helning, 20, 0.5), `${vinkel(forste.start_retning, t.retning).toFixed(1)} ${t.helning.toFixed(1)}`);
    await p.tap('.v360-gyro');
    await send(90, 90, 0);
    await p.waitForTimeout(300);
    const t3 = await tilstand(p);
    ok('knappen slår bevegelsesstyringen av igjen', !t3.gyro && naer(t3.retning, t.retning, 0.1), `${t3.gyro} ${t3.retning.toFixed(3)} ${t.retning.toFixed(3)}`);
    await p.tap('.v360-topp button');
    await ventPa(p, 'av');
    const k = await kamera(p);
    ok('tilbake i 3D på mobil', k.styring === true && (await p.evaluate(() => document.querySelector('.viser-flate canvas').style.touchAction)) === 'pan-y');
    await bilde(p, 'faseD-mobil-3d-etter.jpg');
    ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- Detaljnivået i fliser ---------------- */
  {
    const b = bilder.find((x) => detalj(x));
    if (!b) console.log('\nDetaljnivå i fliser: ingen bilder har det, hoppes over');
    else {
      const d = detalj(b);
      const erFlis = (u) => d.fliser.filer.some((f) => u.endsWith(f));
      console.log(`\nDetaljnivå i fliser (${b.id}, ${d.bredde} piksler i ${d.fliser.filer.length} fliser)`);
      {
        const { ctx, p, feil, hentet } = await apne(br, { viewport: { width: 1280, height: 900 } });
        const storst = await p.evaluate(() => { const g = document.createElement('canvas').getContext('webgl'); return g ? g.getParameter(g.MAX_TEXTURE_SIZE) : 0; });
        await p.selectOption('.viser-360 select', b.id);
        await ventPa(p);
        await ventNiva(p, storste(b).bredde);
        await p.waitForTimeout(1200);
        ok('uten zoom på en vanlig skjerm hentes ikke detaljnivået', !hentet.some(erFlis) && (await tilstand(p)).niva === storste(b).bredde);
        if (storst < d.bredde) console.log(`     grafikken i testen tar bare teksturer på ${storst} piksler, resten av delen hoppes over`);
        else {
          await p.focus('.viser-flate canvas');
          for (let i = 0; i < 4; i += 1) await p.keyboard.press('+');
          await ventNiva(p, d.bredde, 60000);
          const fliser = hentet.filter(erFlis);
          ok('zoom inn henter detaljnivået, hver flis én gang', fliser.length === d.fliser.filer.length && new Set(fliser).size === fliser.length, `${fliser.length} hentet`);
          ok('teksten om lasting er borte igjen', await p.evaluate(() => document.querySelector('.v360-niva').hidden));
          /* Midt i bildet møtes fire fliser. Sjekk der, i skjøtene til siden, og mot sømmen. */
          for (const [r, h, sf] of [[b.midt_retning, 0, 35], [b.midt_retning + 90, 0, 35], [b.midt_retning - 90, 20, 50], [b.midt_retning + 180, -10, 35], [b.midt_retning + 45, 60, 65]]) {
            const a = await tegnetMotFil(p, r, h, sf);
            ok(`detaljnivået tegnes riktig i retning ${Math.round(r)}, helning ${h}`, a.niva === d.bredde && a.median < 3 && a.p90 < 16, `median ${a.median.toFixed(1)}, 90 % under ${a.p90.toFixed(1)}`);
          }
          const som = await somITegningen(p);
          ok('ingen søm i detaljnivået', som.ved <= Math.max(som.storst, som.median * 3), `sprang ${som.ved.toFixed(2)} mot ${som.median.toFixed(2)}`);
          await p.evaluate((x) => document.querySelector('[data-viser]').viser360.settBlikk(x.start_retning, 0, 35), b);
          await bilde(p, 'faseD-skrivebord-detalj.jpg');
          /* Ut og inn igjen: detaljnivået hentes ikke før det trengs på nytt, og 3D-visningen står urørt. */
          await p.keyboard.press('Escape');
          await ventPa(p, 'av');
          ok('ut igjen etter detaljnivået', (await kamera(p)).styring === true);
        }
        ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
        await ctx.close();
      }
      {
        /* Tett skjerm (to piksler per CSS-piksel): bildet er for lite allerede uten zoom. */
        const { ctx, p, feil, hentet } = await apne(br, { viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2 });
        const storst = await p.evaluate(() => { const g = document.createElement('canvas').getContext('webgl'); return g ? g.getParameter(g.MAX_TEXTURE_SIZE) : 0; });
        await p.selectOption('.viser-360 select', b.id);
        await ventPa(p);
        if (storst >= d.bredde) {
          await ventNiva(p, d.bredde, 90000);
          const rekke = hentet.filter((u) => u.includes('/assets/3d/360/') && /\.webp$/.test(u));
          ok('på en tett skjerm hentes detaljnivået av seg selv, etter det hele bildet', rekke.filter(erFlis).length === d.fliser.filer.length && rekke.findIndex(erFlis) > rekke.findIndex((u) => u.endsWith(storste(b).fil)), `${rekke.length} bilder hentet`);
          /* Bytte ståsted mens fliser lastes skal ikke etterlate noe. */
          const annet = bilder.find((x) => x.id !== b.id);
          if (annet) {
            await p.selectOption('.viser-360 select', annet.id);
            await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, annet.id, { timeout: 30000 });
            await p.selectOption('.viser-360 select', b.id);
            await p.selectOption('.viser-360 select', annet.id);
            await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, annet.id, { timeout: 30000 });
            await ventNiva(p, storste(annet).bredde, 60000);
            await p.waitForTimeout(1500);
            const t = await tilstand(p);
            ok('bytte av ståsted mens fliser lastes gir riktig bilde til slutt', t.sted === annet.id && t.tilstand === 'pa' && t.niva >= storste(annet).bredde, `${t.sted} nivå ${t.niva}`);
          }
        }
        await p.keyboard.press('Escape');
        ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
        await ctx.close();
      }
    }
  }

  /* ---------------- Raskt bytte ---------------- */
  if (bilder.length > 1) {
    console.log('\nRaskt bytte av ståsted');
    const { ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 } });
    const [a, c] = bilder;
    /* Velger et annet ståsted og det første igjen i samme øyeblikk, før det andre er vist. */
    const fremOgTilbake = () => p.evaluate(([en, to]) => {
      const v = document.querySelector('.viser-360 select');
      for (const id of [to, en]) { v.value = id; v.dispatchEvent(new Event('change', { bubbles: true })); }
    }, [a.id, c.id]);
    const etter = async () => ({ ...(await tilstand(p)), valgt: await p.evaluate(() => document.querySelector('.viser-360 select').value), status: await p.evaluate(() => document.querySelector('.viser-status').textContent) });
    await p.selectOption('.viser-360 select', a.id);
    await ventPa(p);
    /* Rett etter at bildet er vist, mens bare forhåndsvisningen er inne. */
    await fremOgTilbake();
    await ventNiva(p, storste(a).bredde, 60000).catch(() => {});
    await p.waitForTimeout(1500);
    let t = await etter();
    ok('et ståsted som velges bort før det er vist, blir ikke vist', t.sted === a.id && t.valgt === a.id && t.tilstand === 'pa', `${t.sted}, listen ${t.valgt}`);
    ok('bildet som står, lastes ferdig etter det avbrutte byttet', t.niva >= storste(a).bredde, `nivå ${t.niva}`);
    ok('statuslinjen sier hvilket bilde som vises', t.status.includes(a.navn.split(', ').pop()) && !/Laster/.test(t.status), t.status.slice(0, 70));
    /* Og en gang til når bildet er ferdig lastet. */
    await fremOgTilbake();
    await p.waitForTimeout(2500);
    t = await etter();
    ok('det samme når bildet er ferdig lastet', t.sted === a.id && t.valgt === a.id && t.tilstand === 'pa' && t.niva >= storste(a).bredde, `${t.sted}, listen ${t.valgt}, nivå ${t.niva}`);
    await p.keyboard.press('Escape');
    ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- Omvisning inne (fase H) ---------------- */
  {
    console.log('\nOmvisning inne');
    const { ctx, p, feil } = await apne(br, { viewport: { width: 1280, height: 900 } });
    const omv = p.locator('.v360-omvisning');
    ok('omvisningen har egen gruppe med overskrift', await omv.count() === 1 && /Omvisning/.test(await omv.locator('h3').textContent()));
    const punkter = await omv.locator('ol button[data-sted]').evaluateAll((l) => l.map((b) => b.dataset.sted));
    /* Fase J: alle fire boligene har full omvisning, 8 punkter i bolig A og 6 i bolig B. */
    ok('omvisningen har 28 punkter i fire deler', punkter.length === 28 && await omv.locator('ol').count() === 4, punkter.length + ' punkter');
    const iManifest = punkter.filter((id) => bilder.some((b) => b.id === id));
    ok('alle punktene har bilde i manifestet', iManifest.length === punkter.length, `${iManifest.length} av ${punkter.length}`);
    /* Fase K: hver bolig er en details med summary. På bred skjerm er alle åpne. */
    const delerB = await omv.locator('details.v360-omv-del').evaluateAll((l) => l.map((d) => ({ open: d.open, sum: d.querySelector('summary').textContent, ol: d.querySelector('ol').getAttribute('aria-labelledby') === d.querySelector('summary').id })));
    ok('bred skjerm: fire boliger som kan legges sammen, alle åpne, listene har navn', delerB.length === 4 && delerB.every((d) => d.open && d.ol && /\d+ punkter/.test(d.sum)), JSON.stringify(delerB));
    ok('rekkefølgen i listen er som i dataene', JSON.stringify(punkter) === JSON.stringify(await p.evaluate(async () => (await (await fetch(document.querySelector('[data-viser]').dataset.modell)).json()).viser.panorama.omvisning.deler.flatMap((d) => d.punkter))));
    await omv.locator('.v360-omv-start').click();
    await ventPa(p);
    let t = await tilstand(p);
    ok('start åpner første punkt', t.sted === punkter[0], t.sted);
    ok('første punkt er merket i listen', await omv.locator(`button[data-sted="${punkter[0]}"]`).getAttribute('aria-current') === 'true');
    const naboer = p.locator('.v360-naboer .v360-nabo');
    ok('panoramaet har markører mot naborommene', await naboer.count() > 0, (await naboer.count()) + ' markører');
    ok('markørene har tilgjengelig navn', (await naboer.evaluateAll((l) => l.every((b) => /^Gå til /.test(b.getAttribute('aria-label') || '')))));
    /* Fase J: markørene står i døråpningen, trappa eller fasadeåpningen, ikke rett mot naborommets ståsted. */
    const veier = await p.evaluate(async () => {
      const { passasje } = await import('/assets/3d/viser-360-vei.js');
      const m = await (await fetch(document.querySelector('[data-viser]').dataset.modell)).json();
      const pkt = new Map();
      m.viser.utsiktspunkt.filter((u) => u.type === 'bygg').forEach((u) => pkt.set(u.id, u));
      m.viser.panorama.inne.forEach((u) => pkt.set(u.id, { ...u, interior: [u.etasje] }));
      const ut = [];
      Object.entries(m.viser.panorama.omvisning.naboer).forEach(([fra, liste]) => liste.forEach((til) => {
        const r = passasje(m, pkt.get(fra), pkt.get(til));
        ut.push({ fra, til, via: r ? r.via : 'fri', mm: r && r.mm, dor: r && r.via === 'dor' && m.interior.etasjer.some((e) => e.dorer.some((d) => {
          const xs = d.map((q) => q[0]); const ys = d.map((q) => q[1]);
          return r.mm[0] >= Math.min(...xs) && r.mm[0] <= Math.max(...xs) && r.mm[1] >= Math.min(...ys) && r.mm[1] <= Math.max(...ys);
        })) });
      }));
      return ut;
    });
    const fri = veier.filter((w) => w.via === 'fri');
    ok('markører med fri sikt gjelder bare stue og kjøkken i samme rom, og terrasse mot terrasse',
      fri.every((w) => (/-(stue|kjokken)$/.test(w.fra) && /-(stue|kjokken)$/.test(w.til)) || (/-terrasse$/.test(w.fra) && /-terrasse$/.test(w.til) && w.fra.slice(0, 9) !== w.til.slice(0, 9))), JSON.stringify(fri.map((w) => w.fra + ' > ' + w.til)));
    ok('markører gjennom en dør står i døråpningen', veier.filter((w) => w.via === 'dor').length >= 20 && veier.filter((w) => w.via === 'dor').every((w) => w.dor), JSON.stringify(veier.filter((w) => w.via === 'dor' && !w.dor)));
    ok('mellom etasjene står markøren i trappa, og mot terrassen i fasaden', veier.filter((w) => w.via === 'trapp').length === 8 && veier.filter((w) => w.via === 'fasade').length === 12
      && veier.every((w) => (/-terrasse$/.test(w.fra) !== /-terrasse$/.test(w.til) || (/-terrasse$/.test(w.fra) && w.fra.slice(0, 9) === w.til.slice(0, 9) && w.fra !== w.til)) === (w.via === 'fasade')), veier.map((w) => w.via).join(' '));
    const a0 = await p.evaluate(() => document.querySelector('[data-viser]').viser360.omvisning().naboer);
    ok('markørene i bildet oppgir hvilken åpning de står i', a0.every((n) => ['dor', 'trapp', 'fasade', 'fri'].includes(n.via)), JSON.stringify(a0));
    /* Klikk på en synlig markør. */
    const api = () => p.evaluate(() => document.querySelector('[data-viser]').viser360.omvisning());
    let a = await api();
    let synlig = a.naboer.find((n) => n.synlig);
    if (!synlig) { await naboer.first().focus(); await p.waitForTimeout(1200); a = await api(); synlig = a.naboer.find((n) => n.synlig); }
    ok('minst én markør er synlig i bildet', !!synlig, JSON.stringify(a.naboer));
    if (synlig) {
      await p.locator('.v360-nabo:not(.v360-nabo--ute)').first().click();
      await ventPa(p);
      await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, synlig.id, { timeout: 30000 }).catch(() => {});
      t = await tilstand(p);
      ok('klikk på markøren hopper til naborommet', t.sted === synlig.id, `${t.sted}, ventet ${synlig.id}`);
    }
    await bilde(p, 'omvisning-1.jpg');
    /* Tastatur: punktlisten med Enter. */
    const maal = punkter[punkter.length - 1];
    await omv.locator(`button[data-sted="${maal}"]`).focus();
    await p.keyboard.press('Enter');
    await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, maal, { timeout: 30000 }).catch(() => {});
    await ventPa(p);
    t = await tilstand(p);
    ok('Enter i punktlisten åpner punktet', t.sted === maal, t.sted);
    /* Tastatur: markør med Tab og Enter. */
    a = await api();
    await p.locator('.v360-nabo').first().focus();
    const fokusert = await p.evaluate(() => document.activeElement && document.activeElement.classList.contains('v360-nabo'));
    ok('markøren kan få fokus med tastaturet', fokusert);
    await p.keyboard.press('Enter');
    await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, a.naboer[0].id, { timeout: 30000 }).catch(() => {});
    await ventPa(p);
    t = await tilstand(p);
    ok('Enter på markøren hopper til naborommet', t.sted === a.naboer[0].id, `${t.sted}, ventet ${a.naboer[0].id}`);
    await bilde(p, 'omvisning-2.jpg');
    await p.keyboard.press('Escape');
    await p.waitForTimeout(800);
    t = await tilstand(p);
    ok('Escape lukker 360-visningen', t.tilstand !== 'pa', t.tilstand);
    ok('ingen markører igjen etter lukking', await p.locator('.v360-naboer .v360-nabo').count() === 0);
    ok('ingen feil eller advarsler i konsollen', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- Sammenleggbar omvisning på mobil (fase K) ---------------- */
  {
    console.log('\nOmvisning på mobil');
    const { ctx, p, feil } = await apne(br, { ...devices['iPhone 13'] });
    const omv = p.locator('.v360-omvisning');
    const apen = () => omv.locator('details.v360-omv-del').evaluateAll((l) => l.map((d) => d.open));
    ok('mobil: bare første bolig er åpen fra start', JSON.stringify(await apen()) === '[true,false,false,false]', JSON.stringify(await apen()));
    const h = (await omv.boundingBox()).height;
    ok('mobil: listen er under 700 px høy (var 1080)', h < 700, Math.round(h) + ' px');
    ok('mobil: alle 28 punktene er fortsatt i listen, i samme rekkefølge', await omv.locator('ol button[data-sted]').count() === 28);
    const sum = omv.locator('summary').nth(2);
    await sum.focus(); await p.keyboard.press('Enter');
    ok('mobil: Enter på boligens navn åpner den', (await apen())[2] === true && await sum.evaluate((e) => e.parentElement.open));
    await p.keyboard.press('Space');
    ok('mobil: mellomrom legger den sammen igjen', (await apen())[2] === false);
    await p.keyboard.press('Enter');
    await p.keyboard.press('Tab');
    const fokus = await p.evaluate(() => document.activeElement && document.activeElement.dataset.sted);
    ok('mobil: Tab går fra boligens navn til første punkt i boligen', !!fokus, String(fokus));
    await p.keyboard.press('Enter');
    await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, fokus, { timeout: 30000 }).catch(() => {});
    await ventPa(p);
    ok('mobil: den aktive boligen er åpen, de andre lagt sammen', JSON.stringify(await apen()) === '[false,false,true,false]', JSON.stringify(await apen()));
    /* Start omvisningen: første bolig åpnes igjen, og Escape gir fokus til punktet i listen. */
    const forste = await omv.locator('ol button[data-sted]').first().getAttribute('data-sted');
    await omv.locator('.v360-omv-start').click();
    await p.waitForFunction((id) => document.querySelector('[data-viser]').viser360.tilstand().sted === id, forste, { timeout: 30000 }).catch(() => {});
    await ventPa(p);
    ok('mobil: start åpner første bolig og legger sammen de andre', JSON.stringify(await apen()) === '[true,false,false,false]', JSON.stringify(await apen()));
    await omv.locator(`button[data-sted="${forste}"]`).focus();
    await p.keyboard.press('Escape');
    await p.waitForTimeout(600);
    ok('mobil: Escape lukker bildet og fokus står på punktet i listen', (await tilstand(p)).tilstand !== 'pa' && await p.evaluate((id) => document.activeElement && document.activeElement.dataset.sted === id, forste));
    /* Bolig lukket for hånd, så Escape fra boligens navn: fokus til et synlig punkt. */
    await omv.locator(`button[data-sted="${forste}"]`).click();
    await ventPa(p);
    const s0 = omv.locator('summary').first();
    await s0.focus(); await p.keyboard.press('Enter');
    await p.keyboard.press('Escape');
    await p.waitForTimeout(600);
    ok('mobil: Escape fra en sammenlagt bolig åpner den og gir fokus til punktet', await p.evaluate((id) => document.activeElement && document.activeElement.dataset.sted === id && document.activeElement.closest('details').open, forste));
    ok('mobil: siden ruller ikke sidelengs', await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    ok('ingen feil eller advarsler i konsollen, mobil', feil.length === 0, feil.slice(0, 4).join(' | '));
    await ctx.close();
  }

  /* ---------------- Vekt ---------------- */
  {
    console.log('\nVekt');
    const gz = (sti) => zlib.gzipSync(fs.readFileSync(sti), { level: 9 }).length;
    const rot = path.resolve(__dirname, '..', '..', '..');
    const js = gz(path.join(rot, 'assets/3d/viser-360.js'));
    const css = gz(path.join(rot, 'assets/3d/viser-360.css'));
    /* Fase K: sammenleggbar omvisning la til rundt 0,6 kB. */
    ok('koden for 360-visningen er under 21 kB komprimert', js + css < 21000, `${js} + ${css} byte`);
    const vei = gz(path.join(rot, 'assets/3d/viser-360-vei.js'));
    ok('veifinneren for omvisningen, som hentes først når et bilde har markører, er under 2,5 kB komprimert', vei < 2500, `${vei} byte`);
    const mappe = MAPPE || path.join(rot, 'assets/3d/360');
    for (const b of bilder) {
      const s = Object.fromEntries(hele(b).map((n) => [n.bredde, fs.statSync(path.join(mappe, n.fil)).size]));
      const greit = (s[4096] === undefined || s[4096] <= 1000000) && (s[2048] === undefined || s[2048] <= 400000) && (s[1024] === undefined || s[1024] <= 80000);
      ok(`${b.id}: bildene holder vektgrensene`, greit, Object.entries(s).map(([k, v]) => `${k}: ${Math.round(v / 1000)} kB`).join(', '));
      if (detalj(b)) {
        const f = detalj(b).fliser.filer.map((n) => fs.statSync(path.join(mappe, n)).size);
        ok(`${b.id}: ingen flis i detaljnivået er over 1 MB`, Math.max(...f) < 1000000, `${f.length} fliser, ${Math.round(f.reduce((x, y) => x + y, 0) / 1000)} kB til sammen, største ${Math.round(Math.max(...f) / 1000)} kB`);
      }
    }
  }

  await br.close();
  console.log(antallFeil ? `\n${antallFeil} FEIL` : '\nAlt i orden');
  process.exit(antallFeil ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
