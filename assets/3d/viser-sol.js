/*
 * Sol og skygge i MCTY 3D-viser.
 *
 * To deler:
 *  1. Ren regning uten avhengigheter: UTM til bredde og lengde, solas posisjon etter
 *     NOAAs solkalkulator (Meeus), og norsk tid med sommertid. Kan kjøres i Node, se
 *     docs/3d-geitevikja/tools/test_sol.mjs.
 *  2. koble(v): kontrollen i viseren. Den flytter retningslyset viser.js har laget,
 *     stiller skyggekartet og lar omgivelsene kaste skygge. Materialer, himmel og
 *     omgivelseslys røres ikke her.
 *
 * Ingen prosjekttall står her. Stedet leses fra modellorigo i modelldataene.
 */
const RAD = Math.PI / 180;
const sin = (g) => Math.sin(g * RAD);
const cos = (g) => Math.cos(g * RAD);
const tan = (g) => Math.tan(g * RAD);

/*
 * UTM (ETRS89, GRS80) til geografisk bredde og lengde med Krügers rekker. Konvergensen
 * er vinkelen fra sann nord til rutenettets nord, positiv mot øst. Den regnes ut ved å
 * gå 100 m rett nord i rutenettet og se hvor det bærer på ellipsoiden.
 */
export function utmTilGeo(ost, nord, sone = 32) {
  const a = 6378137;
  const f = 1 / 298.257222101;
  const k0 = 0.9996;
  const n = f / (2 - f);
  const A = (a / (1 + n)) * (1 + (n * n) / 4 + (n ** 4) / 64);
  const beta = [n / 2 - (2 * n * n) / 3 + (37 * n ** 3) / 96, (n * n) / 48 + (n ** 3) / 15, (17 * n ** 3) / 480];
  const delta = [2 * n - (2 * n * n) / 3 - 2 * n ** 3, (7 * n * n) / 3 - (8 * n ** 3) / 5, (56 * n ** 3) / 15];
  const en = (o, nn) => {
    const xi = nn / (k0 * A);
    const eta = (o - 500000) / (k0 * A);
    let xi1 = xi;
    let eta1 = eta;
    beta.forEach((b, i) => {
      const j = 2 * (i + 1);
      xi1 -= b * Math.sin(j * xi) * Math.cosh(j * eta);
      eta1 -= b * Math.cos(j * xi) * Math.sinh(j * eta);
    });
    const chi = Math.asin(Math.sin(xi1) / Math.cosh(eta1));
    let fi = chi;
    delta.forEach((d, i) => { fi += d * Math.sin(2 * (i + 1) * chi); });
    return [fi, Math.atan2(Math.sinh(eta1), Math.cos(xi1))];
  };
  const [fi, dl] = en(ost, nord);
  const [fi2, dl2] = en(ost, nord + 100);
  const e2 = f * (2 - f);
  const w = Math.sqrt(1 - e2 * Math.sin(fi) ** 2);
  const mot_nord = ((a * (1 - e2)) / w ** 3) * (fi2 - fi);
  const mot_ost = (a / w) * Math.cos(fi) * (dl2 - dl);
  return { bredde: fi / RAD, lengde: sone * 6 - 183 + dl / RAD, konvergens: Math.atan2(mot_ost, mot_nord) / RAD };
}

/*
 * Solas posisjon. Algoritmen er NOAAs solkalkulator (Global Monitoring Laboratory),
 * som bygger på Meeus, Astronomical Algorithms. Tid som millisekunder UTC.
 * Asimut i grader fra sann nord med klokka. hoyde er med lysbrytning i atmosfæren,
 * geometrisk er uten.
 */
export function solposisjon(msUtc, bredde, lengde) {
  const jd = msUtc / 86400000 + 2440587.5;
  const t = (jd - 2451545) / 36525;
  const l0 = (((280.46646 + t * (36000.76983 + t * 0.0003032)) % 360) + 360) % 360;
  const m = 357.52911 + t * (35999.05029 - 0.0001537 * t);
  const e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
  const c = sin(m) * (1.914602 - t * (0.004817 + 0.000014 * t)) + sin(2 * m) * (0.019993 - 0.000101 * t) + sin(3 * m) * 0.000289;
  const omega = 125.04 - 1934.136 * t;
  const lambda = l0 + c - 0.00569 - 0.00478 * sin(omega);
  const eps = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60 + 0.00256 * cos(omega);
  const dekl = Math.asin(sin(eps) * sin(lambda)) / RAD;
  const y = tan(eps / 2) ** 2;
  const tidsjevning = (4 / RAD) * (y * sin(2 * l0) - 2 * e * sin(m) + 4 * e * y * sin(m) * cos(2 * l0)
    - 0.5 * y * y * sin(4 * l0) - 1.25 * e * e * sin(2 * m));
  const minUtc = (((msUtc / 60000) % 1440) + 1440) % 1440;
  const soltid = (((minUtc + tidsjevning + 4 * lengde) % 1440) + 1440) % 1440;
  const timevinkel = soltid / 4 < 0 ? soltid / 4 + 180 : soltid / 4 - 180;
  const cosZ = Math.min(1, Math.max(-1, sin(bredde) * sin(dekl) + cos(bredde) * cos(dekl) * cos(timevinkel)));
  const zenit = Math.acos(cosZ) / RAD;
  const geometrisk = 90 - zenit;
  let bryt;
  if (geometrisk > 85) bryt = 0;
  else if (geometrisk > 5) bryt = 58.1 / tan(geometrisk) - 0.07 / tan(geometrisk) ** 3 + 0.000086 / tan(geometrisk) ** 5;
  else if (geometrisk > -0.575) bryt = 1735 + geometrisk * (-518.2 + geometrisk * (103.4 + geometrisk * (-12.79 + geometrisk * 0.711)));
  else bryt = -20.772 / tan(geometrisk);
  const k = Math.min(1, Math.max(-1, (sin(bredde) * cosZ - sin(dekl)) / (cos(bredde) * sin(zenit))));
  const v = Math.acos(k) / RAD;
  const asimut = timevinkel > 0 ? (v + 180) % 360 : (540 - v) % 360;
  return { asimut, hoyde: geometrisk + bryt / 3600, geometrisk, deklinasjon: dekl, tidsjevning, soltid };
}

/* Norsk tid: UTC+1, og UTC+2 fra siste søndag i mars kl. 01.00 UTC til siste søndag i oktober kl. 01.00 UTC. */
const sisteSondag = (ar, maned) => {
  const d = new Date(Date.UTC(ar, maned + 1, 0, 1));
  return d.getTime() - d.getUTCDay() * 86400000;
};
export function norskForskyvning(msUtc) {
  const ar = new Date(msUtc).getUTCFullYear();
  return msUtc >= sisteSondag(ar, 2) && msUtc < sisteSondag(ar, 9) ? 120 : 60;
}
/* Norsk dato og klokkeslett (minutter etter midnatt) til millisekunder UTC. */
export function norskTilUtc(ar, maned, dag, minutter) {
  const lokal = Date.UTC(ar, maned - 1, dag) + minutter * 60000;
  const ms = lokal - 60 * 60000;
  return lokal - norskForskyvning(ms) * 60000 === ms ? ms : lokal - norskForskyvning(lokal - 120 * 60000) * 60000;
}

/*
 * Soloppgang og solnedgang i norsk tid, i minutter etter midnatt. Regnet for flat
 * horisont i havnivå: solas sentrum 0,833 grader under horisonten, som er det vanlige
 * målet (solskivas radius pluss lysbrytning). null betyr at sola ikke krysser horisonten.
 */
export function soldag(ar, maned, dag, bredde, lengde) {
  const h = (min) => solposisjon(norskTilUtc(ar, maned, dag, min), bredde, lengde).geometrisk + 0.833;
  let opp = null;
  let ned = null;
  let hoyest = { min: 0, h: -99 };
  let forrige = h(0);
  for (let min = 1; min <= 1440; min += 1) {
    const na = h(min);
    if (forrige < 0 && na >= 0 && opp === null) opp = min;
    if (forrige >= 0 && na < 0) ned = min - 1;
    if (na > hoyest.h) hoyest = { min, h: na };
    forrige = na;
  }
  return { opp, ned, middag: hoyest.min, oppe: hoyest.h > 0 };
}

/* Retningen mot sola som enhetsvektor i GLB-aksene: x øst, y opp, z sør i rutenettet. */
export function solretning(asimut, hoyde, konvergens) {
  const a = asimut - konvergens;
  return [sin(a) * cos(hoyde), sin(hoyde), -cos(a) * cos(hoyde)];
}

/* ------------------------------------------------------------------ viseren */

const TEKST = {
  tittel: 'Sol og skygge',
  pa: 'Vis sol og skygge',
  dato: 'Dato',
  klokke: 'Klokkeslett',
  hurtig: [['21. mars', 3, 21], ['21. juni', 6, 21], ['21. september', 9, 21], ['21. desember', 12, 21]],
  maneder: ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'desember'],
  kompass: ['nord', 'nordøst', 'øst', 'sørøst', 'sør', 'sørvest', 'vest', 'nordvest'],
  under: 'Sola er under horisonten.',
  aldriOppe: 'Sola kommer ikke over horisonten denne dagen.',
  aldriNede: 'Sola går ikke ned denne dagen.',
  terrasser: 'Terrassene',
  bolig: 'bolig',
  hele: 'sol på hele terrassen',
  deler: 'sol på deler av terrassen',
  ingen: 'skygge på hele terrassen',
  natt: 'sola er nede',
  regner: 'regner ut dagen',
  ingenSol: 'ingen sol på minst halve terrassen denne dagen',
  dagen: 'Sol på minst halve terrassen',
  dokk: 'Dato og klokkeslett for sola',
  dokkNote: 'Dato og klokkeslett står rett under 3D-vinduet, så du ser skyggene mens du flytter glidebryteren.',
  tilDokk: 'Gå til klokkeslettet',
  om: 'Solbanen er regnet ut for tomta, med dato og klokkeslett i norsk tid. Skyggene kommer fra modellen av husene og fra '
    + 'Kartverkets laserdata for terreng, nabobygg og trær. Trærne i bildet er illustrasjoner med målt høyde og bredde. Tidene for '
    + 'terrassene er regnet mot det målte kronetaket, i steg på 10 minutter. Vegetasjon vokser og blir felt, og alt som er lavere enn '
    + '2 meter mangler i dataene. Dette er en beregning, ikke en garanti for solforholdene.',
};
const kl = (min) => 'kl. ' + String(Math.floor(min / 60) % 24).padStart(2, '0') + '.' + String(min % 60).padStart(2, '0');

function el(navn, attr, forelder) {
  const e = document.createElement(navn);
  Object.entries(attr || {}).forEach(([k, v]) => { if (k === 'text') e.textContent = v; else e.setAttribute(k, v); });
  if (forelder) forelder.appendChild(e);
  return e;
}

/*
 * Skyggeprøve med stråler, uavhengig av skyggekartet. Trekantene sorteres i et rutenett
 * i grunnplanet, og strålen følges rute for rute til den er høyere enn alt som finnes.
 */
function lagSkyggeprove(T, masker) {
  const RUTE = 16;
  const tri = [];
  let topp = -Infinity;
  const p = new T.Vector3();
  masker.forEach((o) => {
    o.updateWorldMatrix(true, false);
    const pos = o.geometry.attributes.position;
    const idx = o.geometry.index;
    const antall = idx ? idx.count : pos.count;
    for (let i = 0; i < antall; i += 1) {
      p.fromBufferAttribute(pos, idx ? idx.getX(i) : i).applyMatrix4(o.matrixWorld);
      tri.push(p.x, p.y, p.z);
      if (p.y > topp) topp = p.y;
    }
  });
  const t = new Float32Array(tri);
  const ruter = new Map();
  const store = [];
  for (let i = 0; i < t.length; i += 9) {
    const x0 = Math.floor(Math.min(t[i], t[i + 3], t[i + 6]) / RUTE);
    const x1 = Math.floor(Math.max(t[i], t[i + 3], t[i + 6]) / RUTE);
    const z0 = Math.floor(Math.min(t[i + 2], t[i + 5], t[i + 8]) / RUTE);
    const z1 = Math.floor(Math.max(t[i + 2], t[i + 5], t[i + 8]) / RUTE);
    if ((x1 - x0 + 1) * (z1 - z0 + 1) > 64) { store.push(i); continue; }
    for (let x = x0; x <= x1; x += 1) {
      for (let z = z0; z <= z1; z += 1) {
        const n = x + ',' + z;
        if (!ruter.has(n)) ruter.set(n, []);
        ruter.get(n).push(i);
      }
    }
  }
  /* Möller og Trumbore. Treff nærmere enn 5 cm regnes ikke, så flaten punktet står på ikke skygger for seg selv. */
  const treffer = (i, ox, oy, oz, dx, dy, dz) => {
    const e1x = t[i + 3] - t[i]; const e1y = t[i + 4] - t[i + 1]; const e1z = t[i + 5] - t[i + 2];
    const e2x = t[i + 6] - t[i]; const e2y = t[i + 7] - t[i + 1]; const e2z = t[i + 8] - t[i + 2];
    const px = dy * e2z - dz * e2y; const py = dz * e2x - dx * e2z; const pz = dx * e2y - dy * e2x;
    const det = e1x * px + e1y * py + e1z * pz;
    if (det > -1e-9 && det < 1e-9) return false;
    const inv = 1 / det;
    const tx = ox - t[i]; const ty = oy - t[i + 1]; const tz = oz - t[i + 2];
    const u = (tx * px + ty * py + tz * pz) * inv;
    if (u < 0 || u > 1) return false;
    const qx = ty * e1z - tz * e1y; const qy = tz * e1x - tx * e1z; const qz = tx * e1y - ty * e1x;
    const w = (dx * qx + dy * qy + dz * qz) * inv;
    if (w < 0 || u + w > 1) return false;
    return (e2x * qx + e2y * qy + e2z * qz) * inv > 0.05;
  };
  /* true hvis noe står mellom punktet og sola. */
  return (punkt, retning) => {
    const [dx, dy, dz] = retning;
    if (dy <= 0) return true;
    const vannrett = Math.hypot(dx, dz);
    const rekkevidde = vannrett < 1e-6 ? 0 : ((topp - punkt.y) / dy) * vannrett;
    for (let s = 0; s < store.length; s += 1) if (treffer(store[s], punkt.x, punkt.y, punkt.z, dx, dy, dz)) return true;
    const sett = new Set();
    const steg = RUTE / 2;
    for (let d = 0; d <= rekkevidde + steg; d += steg) {
      const x = Math.floor((punkt.x + (dx / (vannrett || 1)) * d) / RUTE);
      const z = Math.floor((punkt.z + (dz / (vannrett || 1)) * d) / RUTE);
      /* Naborutene tas med, så en stråle som skjærer et hjørne ikke hopper over en rute. */
      for (let ix = x - 1; ix <= x + 1; ix += 1) {
        for (let iz = z - 1; iz <= z + 1; iz += 1) {
          const n = ix + ',' + iz;
          if (sett.has(n)) continue;
          sett.add(n);
          const liste = ruter.get(n);
          if (!liste) continue;
          for (let i = 0; i < liste.length; i += 1) if (treffer(liste[i], punkt.x, punkt.y, punkt.z, dx, dy, dz)) return true;
        }
      }
    }
    return false;
  };
}

export function koble(v) {
  const { T, rot, modell, renderer, scene, sol, midt, radius, deler, tegn, fraBygg } = v;
  const kontroller = rot.querySelector('.viser-kontroller');
  if (!kontroller || !sol || !modell.modellorigo) return;
  const geo = utmTilGeo(modell.modellorigo.utm[0], modell.modellorigo.utm[1], modell.modellorigo.utm_sone || 32);
  const oppsett = (modell.viser && modell.viser.sol) || {};
  const idag = new Date();
  let dato = { ar: idag.getFullYear(), maned: 6, dag: 21 };
  let minutter = 15 * 60;
  let pa = false;

  /* Grensesnittet */
  const nr = Math.random().toString(36).slice(2, 7);
  const gruppe = el('div', { class: 'viser-gruppe viser-sol', role: 'group', 'aria-labelledby': 'sol-navn-' + nr });
  el('span', { class: 'viser-navn', id: 'sol-navn-' + nr, text: TEKST.tittel }, gruppe);
  const bryter = el('button', { type: 'button', class: 'viser-valg', 'aria-pressed': 'false', 'aria-controls': 'sol-felt-' + nr, text: TEKST.pa }, gruppe);
  const felt = el('div', { class: 'viser-solfelt', id: 'sol-felt-' + nr, hidden: '' }, gruppe);
  const hurtig = el('div', { class: 'viser-knapper', role: 'group', 'aria-label': TEKST.dato }, felt);
  const hurtigknapper = TEKST.hurtig.map(([navn, m, d]) => {
    const b = el('button', { type: 'button', class: 'viser-valg', 'aria-pressed': 'false', text: navn }, hurtig);
    b.addEventListener('click', () => { dato = { ar: dato.ar, maned: m, dag: d }; nyDato(); });
    return b;
  });
  const rad = el('div', { class: 'viser-solrad' }, felt);
  el('label', { class: 'viser-navn', for: 'sol-dato-' + nr, text: TEKST.dato }, rad);
  const datofelt = el('input', { type: 'date', class: 'viser-velger', id: 'sol-dato-' + nr }, rad);
  const rad2 = el('div', { class: 'viser-solrad' }, felt);
  el('label', { class: 'viser-navn', for: 'sol-kl-' + nr, text: TEKST.klokke }, rad2);
  const glider = el('input', { type: 'range', class: 'viser-glider', id: 'sol-kl-' + nr, min: '0', max: '1435', step: '5' }, rad2);
  const utskrift = el('output', { class: 'viser-solklokke', for: 'sol-kl-' + nr }, rad2);
  const status = el('p', { class: 'viser-rominfo viser-solstatus' }, felt);
  const tnavn = el('span', { class: 'viser-navn', id: 'sol-terr-' + nr, text: TEKST.terrasser }, felt);
  const tliste = el('ul', { class: 'viser-solliste', 'aria-labelledby': 'sol-terr-' + nr }, felt);
  el('p', { class: 'viser-note', text: TEKST.om }, felt);
  const hjelp = kontroller.querySelector(':scope > .viser-hjelp');
  kontroller.insertBefore(gruppe, hjelp);

  /*
   * Fase K: på smal skjerm ligger kontrollene langt under 3D-vinduet. Der flyttes dato og
   * klokkeslett til et kompakt felt rett under vinduet, så skyggene og glidebryteren synes
   * samtidig. Det er de samme elementene som flyttes, så id, label og fokus følger med.
   * På bred skjerm står de der de stod.
   */
  const flate = rot.querySelector('.viser-flate');
  const dokk = el('div', { class: 'viser-soldokk', role: 'group', 'aria-labelledby': 'sol-dokk-' + nr, hidden: '' });
  el('span', { class: 'viser-navn', id: 'sol-dokk-' + nr, text: TEKST.dokk }, dokk);
  if (flate) flate.insertAdjacentElement('afterend', dokk);
  const dokkinfo = el('div', { class: 'viser-soldokk-info' });
  el('p', { class: 'viser-note', text: TEKST.dokkNote }, dokkinfo);
  const tilDokk = el('button', { type: 'button', class: 'viser-valg', text: TEKST.tilDokk }, dokkinfo);
  felt.insertBefore(dokkinfo, status);
  const smal = window.matchMedia('(max-width: 700px)');
  const rolig = window.matchMedia('(prefers-reduced-motion: reduce)');
  const plasser = () => {
    const iDokk = smal.matches && !!flate;
    const mal = iDokk ? dokk : felt;
    if (rad.parentNode !== mal) { mal.insertBefore(rad2, iDokk ? null : dokkinfo); mal.insertBefore(rad, rad2); }
    dokk.hidden = !(iDokk && pa);
    dokkinfo.hidden = !iDokk;
  };
  /* Viser vinduet og feltet under, og setter fokus på glidebryteren. */
  const visDokk = () => {
    if (dokk.hidden) return;
    const f = flate.getBoundingClientRect();
    const d = dokk.getBoundingClientRect();
    if (f.top < 0 || d.bottom > window.innerHeight) flate.scrollIntoView({ block: 'start', behavior: rolig.matches ? 'auto' : 'smooth' });
    glider.focus({ preventScroll: true });
  };
  tilDokk.addEventListener('click', visDokk);
  (smal.addEventListener ? smal.addEventListener('change', plasser) : smal.addListener(plasser));

  /* Målepunkter på terrassene: tre langs og to i dybden, en gitt høyde over dekket. */
  const terrasser = [];
  const hoyde = oppsett.malehoyde_mm || 1000;
  const husnavn = (modell.viser && modell.viser.bygg_navn) || {};
  ((modell.interior && modell.interior.etasjer) || []).forEach((e) => {
    e.rom.filter((r) => r.type === 'ute' && /terrasse/i.test(r.navn)).forEach((r) => {
      const xs = r.polygon.map((q) => q[0]);
      const ys = r.polygon.map((q) => q[1]);
      const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
      modell.tomt.bygg.forEach((b) => {
        const punkter = [];
        [1 / 6, 3 / 6, 5 / 6].forEach((fx) => [1 / 4, 3 / 4].forEach((fy) => {
          punkter.push(fraBygg(b.id, [x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy, e.gulv + hoyde]));
        }));
        const li = el('li', {}, tliste);
        terrasser.push({ navn: (husnavn[b.id] || b.id) + ', ' + TEKST.bolig + ' ' + r.bolig, bygg: b.id, bolig: r.bolig, punkter, li, dag: null });
      });
    });
  });
  terrasser.sort((a, b) => a.navn.localeCompare(b.navn, 'nb'));
  terrasser.forEach((t) => tliste.appendChild(t.li));
  if (!terrasser.length) { tnavn.hidden = true; tliste.hidden = true; }

  /* Omgivelsene kaster ikke skygge i vanlig visning. Her slås det på, og av igjen. */
  let omgivelser = [];
  let topp = midt.y + radius;
  let ytterst = radius * 2;
  let skygget = null;
  /*
   * Det strålene regner mot. Trærne som tegnes (viser-traer.js) er illustrasjoner og er
   * merket utenStrale. Vegetasjonen i regnestykket er det målte kronetaket i
   * omgivelsesfilen, som ligger i scenen også når det er skjult.
   */
  const kastere = () => deler.filter((o) => !o.userData.eget.transparent && !o.userData.utenStrale).concat(omgivelser.filter((o) => o.userData.materiale !== 'sjo'));
  const fra = { intensitet: sol.intensity, pos: sol.position.clone(), kamera: Object.fromEntries(['left', 'right', 'top', 'bottom', 'near', 'far'].map((k) => [k, sol.shadow.camera[k]])), bias: sol.shadow.bias, normalBias: sol.shadow.normalBias, kart: sol.shadow.mapSize.x };
  (rot.omgivelser || Promise.resolve(null)).then((g) => {
    if (!g) return;
    g.traverse((o) => {
      if (!o.isMesh) return;
      o.userData.solFra = { kast: o.castShadow, ta: o.receiveShadow };
      omgivelser.push(o);
      o.geometry.computeBoundingBox();
      topp = Math.max(topp, o.geometry.boundingBox.max.y);
      ytterst = Math.max(ytterst, o.geometry.boundingSphere.center.length() + o.geometry.boundingSphere.radius);
    });
    skygget = null;
    if (pa) { omgiv(); oppdater(); nyDag(); }
  });
  /*
   * Hvilken side av flatene som tegnes i skyggekartet. Vanligvis tegnes begge, og da får
   * flater som ligger mot sola striper av egen skygge når sola står lavt. Her tegnes bare
   * sidene som vender bort fra sola. Skyggen blir den samme, for både lukkede volumer og
   * terreng har en bakside bak hver forside. Hvilken vei trekantene er snudd, måles per nett.
   */
  const bakside = (o) => {
    if (o.userData.solSide !== undefined) return o.userData.solSide;
    const pos = o.geometry.attributes.position;
    const idx = o.geometry.index;
    const n = idx ? idx.count : pos.count;
    const [a, b, c, ab, ac, x] = [0, 0, 0, 0, 0, 0].map(() => new T.Vector3());
    let opp = 0; let areal = 0; let volum = 0;
    for (let i = 0; i < n; i += 3) {
      a.fromBufferAttribute(pos, idx ? idx.getX(i) : i);
      b.fromBufferAttribute(pos, idx ? idx.getX(i + 1) : i + 1);
      c.fromBufferAttribute(pos, idx ? idx.getX(i + 2) : i + 2);
      x.crossVectors(ab.subVectors(b, a), ac.subVectors(c, a));
      opp += x.y / 2; areal += x.length() / 2; volum += a.dot(x) / 6;
    }
    const andel = areal ? opp / areal : 0;
    /* 1 er baksiden, 0 er forsiden (BackSide og FrontSide i three.js). */
    o.userData.solSide = andel > 0.5 ? 1 : andel < -0.5 ? 0 : volum >= 0 ? 1 : 0;
    return o.userData.solSide;
  };
  const omgiv = () => {
    omgivelser.forEach((o) => {
      o.castShadow = pa ? o.userData.materiale !== 'sjo' : o.userData.solFra.kast;
      o.receiveShadow = pa ? true : o.userData.solFra.ta;
    });
    if (!pa) deler.concat(omgivelser).forEach((o) => { o.material.shadowSide = null; if (o.userData.eget) o.userData.eget.shadowSide = null; });
  };
  /* Kildelaget bytter materialer underveis. Siden settes derfor rett før hvert bilde tegnes. */
  const forBilde = scene.onBeforeRender;
  scene.onBeforeRender = function settSide(...a) {
    if (pa) deler.concat(omgivelser).forEach((o) => { if (o.castShadow) o.material.shadowSide = bakside(o); });
    forBilde.apply(this, a);
  };

  /*
   * Skyggekartet. Kartet dekker et kvadrat på tvers av solretningen, med sidekant 2 * R,
   * rundt midten av bebyggelsen. Alt som står mellom dette området og sola er med, også
   * fjernt terreng, fordi kartet rekker langs solretningen til det er høyere enn alt i modellen.
   */
  const R = oppsett.skygge_radius_m || 110;
  const grov = window.matchMedia('(pointer: coarse)').matches || Math.min(window.innerWidth, window.innerHeight) < 700;
  const KART = Math.min(renderer.capabilities.maxTextureSize, grov ? 2048 : 4096);
  const settKart = (n) => {
    if (sol.shadow.mapSize.x === n) return;
    sol.shadow.mapSize.set(n, n);
    if (sol.shadow.map) { sol.shadow.map.dispose(); sol.shadow.map = null; }
  };
  const retning = new T.Vector3();
  const na = () => solposisjon(norskTilUtc(dato.ar, dato.maned, dato.dag, minutter), geo.bredde, geo.lengde);

  const stillLys = (p) => {
    const oppe = p.hoyde > 0;
    retning.fromArray(solretning(p.asimut, Math.max(p.hoyde, 0.1), geo.konvergens));
    /* Så langt mot sola som noe i modellen kan rekke opp i strålen. */
    const lengde = Math.min(ytterst + R, (topp - (midt.y - radius)) / Math.max(retning.y, 0.002) + R) + 50;
    sol.position.copy(midt).addScaledVector(retning, lengde);
    sol.target.position.copy(midt);
    const k = sol.shadow.camera;
    Object.assign(k, { left: -R, right: R, top: R, bottom: -R, near: 1, far: lengde + R * 3 });
    k.updateProjectionMatrix();
    /* bias er i andel av dybden i kartet. 2 cm, uansett hvor langt kartet rekker. */
    sol.shadow.bias = -0.02 / (k.far - k.near);
    sol.shadow.normalBias = (2 * R) / KART;
    /*
     * Styrken. Lav sol gir lite lys på vannrette flater, og da er det vanskelig å se hvor
     * skyggen går. Lyset økes derfor med inntil 60 prosent når sola står lavt, tones ut
     * de siste to gradene over horisonten og er av når sola er nede. Fargen røres ikke.
     */
    const lavt = Math.min(1.6, Math.max(1, 0.6 / Math.max(Math.sin(p.hoyde * RAD), 0.01)));
    const s = Math.min(Math.max(p.hoyde / 2, 0), 1);
    sol.intensity = oppe ? fra.intensitet * lavt * s * s * (3 - 2 * s) : 0;
  };

  const retningsord = (a) => TEKST.kompass[Math.round(a / 45) % 8];
  const datotekst = () => dato.dag + '. ' + TEKST.maneder[dato.maned - 1];
  let dag = soldag(dato.ar, dato.maned, dato.dag, geo.bredde, geo.lengde);

  const skrivTerrasser = (p) => {
    if (!skygget) skygget = lagSkyggeprove(T, kastere());
    const r = solretning(p.asimut, p.hoyde, geo.konvergens);
    terrasser.forEach((t) => {
      const lyst = p.hoyde > 0 ? t.punkter.filter((q) => !skygget(q, r)).length : 0;
      const na_ = p.hoyde <= 0 ? TEKST.natt : lyst === t.punkter.length ? TEKST.hele : lyst === 0 ? TEKST.ingen : TEKST.deler;
      const d = t.dag === null ? TEKST.regner : !t.dag.length ? TEKST.ingenSol
        : TEKST.dagen.toLowerCase() + ' ' + t.dag.map(([a, b]) => (a === b ? 'rundt ' + kl(a) : kl(a) + ' til ' + kl(b))).join(' og ');
      t.li.textContent = t.navn + ': ' + na_ + ' ' + kl(minutter) + '. ' + datotekst().replace(/^./, (c) => c.toUpperCase()) + ': ' + d + '.';
      t.lyst = lyst;
    });
  };

  const oppdater = () => {
    const p = na();
    glider.value = String(minutter);
    utskrift.textContent = kl(minutter);
    const hoy = Math.round(p.hoyde);
    const linje = p.hoyde > 0
      ? 'sola står ' + hoy + '° over horisonten i ' + retningsord(p.asimut) + ' (kompassretning ' + Math.round(p.asimut) + '°).'
      : TEKST.under.toLowerCase();
    const dagtekst = !dag.oppe ? TEKST.aldriOppe : dag.opp === null || dag.ned === null ? TEKST.aldriNede
      : 'Sol opp ' + kl(dag.opp) + ' og ned ' + kl(dag.ned) + ' ved flat horisont. Terreng og bygg kan skjule sola før det.';
    status.textContent = datotekst() + ' ' + kl(minutter) + ': ' + linje + ' ' + dagtekst;
    glider.setAttribute('aria-valuetext', kl(minutter) + ', ' + linje);
    rot.sol = { ...p, pa, dato: { ...dato }, minutter, konvergens: geo.konvergens, bredde: geo.bredde, lengde: geo.lengde, dag, R, kart: sol.shadow.mapSize.x, terrasser };
    if (!pa) return;
    stillLys(p);
    skrivTerrasser(p);
    tegn();
  };

  /* Dagen for hver terrasse, i steg på 10 minutter, regnet i små porsjoner så siden ikke henger. */
  let jobb = 0;
  const nyDag = () => {
    jobb += 1;
    const denne = jobb;
    terrasser.forEach((t) => { t.dag = null; });
    if (!pa || !terrasser.length) return;
    if (!skygget) skygget = lagSkyggeprove(T, kastere());
    const STEG = 10;
    const lys = terrasser.map(() => []);
    let min = dag.oppe ? Math.floor((dag.opp === null ? 0 : dag.opp) / STEG) * STEG : 1440;
    const slutt = dag.ned === null ? 1435 : dag.ned;
    const porsjon = () => {
      if (denne !== jobb) return;
      const t0 = performance.now();
      while (min <= slutt && performance.now() - t0 < 12) {
        const p = solposisjon(norskTilUtc(dato.ar, dato.maned, dato.dag, min), geo.bredde, geo.lengde);
        const r = solretning(p.asimut, p.hoyde, geo.konvergens);
        terrasser.forEach((t, i) => {
          const antall = p.hoyde > 0 ? t.punkter.filter((q) => !skygget(q, r)).length : 0;
          lys[i].push([min, antall * 2 >= t.punkter.length]);
        });
        min += STEG;
      }
      if (min <= slutt) { setTimeout(porsjon, 0); return; }
      terrasser.forEach((t, i) => {
        t.dag = [];
        let start = null;
        lys[i].forEach(([m, sol_], j) => {
          if (sol_ && start === null) start = m;
          if (start !== null && (!sol_ || j === lys[i].length - 1)) { t.dag.push([start, sol_ ? m : m - STEG]); start = null; }
        });
      });
      rot.dispatchEvent(new CustomEvent('viser:soldag'));
      oppdater();
    };
    setTimeout(porsjon, 0);
  };

  function nyDato() {
    const iso = dato.ar + '-' + String(dato.maned).padStart(2, '0') + '-' + String(dato.dag).padStart(2, '0');
    datofelt.value = iso;
    hurtigknapper.forEach((b, i) => b.setAttribute('aria-pressed', String(pa && TEKST.hurtig[i][1] === dato.maned && TEKST.hurtig[i][2] === dato.dag)));
    dag = soldag(dato.ar, dato.maned, dato.dag, geo.bredde, geo.lengde);
    terrasser.forEach((t) => { t.dag = null; }); /* gårsdagens tider skal ikke stå under ny dato */
    oppdater();
    nyDag();
  }

  const sla = (til) => {
    pa = til;
    bryter.setAttribute('aria-pressed', String(pa));
    felt.hidden = !pa;
    plasser();
    omgiv();
    if (!pa) hurtigknapper.forEach((b) => b.setAttribute('aria-pressed', 'false')); /* kommentarskjemaet leser trykte knapper */
    if (pa) {
      settKart(KART);
      skygget = null;
      nyDato();
    } else {
      jobb += 1;
      settKart(fra.kart);
      sol.intensity = fra.intensitet;
      sol.position.copy(fra.pos);
      sol.target.position.copy(midt);
      Object.assign(sol.shadow.camera, fra.kamera);
      sol.shadow.camera.updateProjectionMatrix();
      sol.shadow.bias = fra.bias;
      sol.shadow.normalBias = fra.normalBias;
      rot.sol = { ...rot.sol, pa };
      tegn();
    }
  };
  bryter.addEventListener('click', () => { sla(!pa); if (pa) visDokk(); });
  datofelt.addEventListener('change', () => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(datofelt.value);
    if (!m) return;
    dato = { ar: +m[1], maned: +m[2], dag: +m[3] };
    nyDato();
  });
  glider.addEventListener('input', () => { minutter = +glider.value; oppdater(); });
  /* Etasjevelgeren endrer hva som kaster skygge. Strålene bruker alltid hele bygget. */
  plasser();
  nyDato();
  rot.solstyring = { sla, sett: (d, min) => { dato = d; minutter = min; nyDato(); }, skygget: () => skygget || (skygget = lagSkyggeprove(T, kastere())) };
}
