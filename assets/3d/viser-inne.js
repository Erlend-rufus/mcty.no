/*
 * «Gå inn»: førstepersonsvisning i øyehøyde inne i boligen. Tillegg til viser.js.
 *
 * Prosjektuavhengig, som viseren. Rom, dører, trapp og møbler leses fra modelldataene.
 * Der en kan stå, regnes ut fra romflatene: romkantene er vegger, dørflatene er
 * åpninger, og trappehull og møbler er hindringer. Kameraet holder avstand til alt dette,
 * og kommer derfor ikke gjennom vegger. Etasjebytte skjer med knapp, ikke i trappa.
 *
 * Fra fase H er dette et mål-verktøy, «Mål og planløsning»: jevne farger uten teksturer og
 * mål på rektangulære rom. Opplevelsen av rommene er omvisningen i 360-bilder
 * (viser-360.js). Arealtall vises ikke.
 *
 * Kobles til fra viser.js med ett kall. Se docs/3d-geitevikja/FASE7-inne.md og FASE-H.md.
 */
const OYE = 1.6;      /* øyehøyde over gulv, meter */
const RADIUS = 0.2;   /* minste avstand til vegg og møbel. Større enn 0,22 stenger den trangeste døra. */
const RUTE = 0.1;     /* rutenett for veifinning */
const FART = 2.2;     /* meter per sekund */
const SVING = 1.9;    /* radianer per sekund */
const STEG = 0.4;     /* ett tastetrykk ved redusert bevegelse, meter */
const HIMMEL = '#C3CED6';

const TEKST = {
  gruppe: 'Mål og planløsning',
  om: 'Enkel modell med jevne farger og innvendige mål på rommene, lest av tegningene. Bildene av rommene finner du i omvisningen.',
  maal: (b, d) => b + ' x ' + d + ' m',
  inn: 'Gå inn',
  ut: 'Ut til oversikten',
  laster: 'Laster rommene.',
  feil: 'Rommene kunne ikke lastes.',
  inne: 'Du står inne i boligen. Dra for å se deg rundt, og trykk på gulvet for å gå dit.',
  ute: 'Du er tilbake i oversikten.',
  rom: 'Rom',
  bolig: 'Bolig',
  hus: 'Hus',
  styr: 'Flytt deg',
  fram: 'Gå fremover',
  bak: 'Gå bakover',
  venstre: 'Snu mot venstre',
  hoyre: 'Snu mot høyre',
  hjelp: 'Dra for å se deg rundt. Trykk på gulvet for å gå dit, eller bruk pilknappene i bildet. På tastatur: piltastene eller W, A, S og D. Velg rom i listen for å flytte deg direkte. Esc tar deg ut til oversikten.',
  lerret: '3D-modell sett innenfra. Pil opp og ned går fremover og bakover, pil venstre og høyre snur. Esc går ut til oversikten.',
};

const iPolygon = (p, x, y) => {
  let inne = false;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
    const [xi, yi] = p[i];
    const [xj, yj] = p[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inne = !inne;
  }
  return inne;
};

/*
 * Planen for én etasje, i byggets lokale akser og meter: veggsegmenter, rom, og et
 * rutenett som sier hvor en kan stå og hvilke ruter som henger sammen.
 */
export function lagPlan(modell, etasje) {
  const m = (p) => [p[0] / 1000, p[1] / 1000];
  const kanter = (p) => p.map((a, i) => [a, p[(i + 1) % p.length]]);
  const rom = etasje.rom.filter((r) => r.type !== 'ute').map((r) => ({ id: r.id, navn: r.navn, bolig: r.bolig, type: r.type, p: r.polygon.map(m) }));
  const seg = [];
  const leggTil = (a, b) => { if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-4) seg.push([a[0], a[1], b[0], b[1]]); };

  /* Romkantene er vegger, unntatt der en dørflate ligger inntil. */
  const dorkanter = (etasje.dorer || []).flatMap((d) => kanter(d.map(m)).map(([a, b]) => ({ a, b, apen: false })));
  rom.forEach((r) => kanter(r.p).forEach(([a, b]) => {
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (l < 1e-4) return;
    const ux = (b[0] - a[0]) / l;
    const uy = (b[1] - a[1]) / l;
    const hull = [];
    dorkanter.forEach((k) => {
      const kx = k.b[0] - k.a[0];
      const ky = k.b[1] - k.a[1];
      const kl = Math.hypot(kx, ky);
      if (kl < 0.3 || Math.abs(ux * ky - uy * kx) / kl > 0.05) return;
      const mx = (k.a[0] + k.b[0]) / 2 - a[0];
      const my = (k.a[1] + k.b[1]) / 2 - a[1];
      if (Math.abs(mx * uy - my * ux) > 0.04) return;
      const t = [(k.a[0] - a[0]) * ux + (k.a[1] - a[1]) * uy, (k.b[0] - a[0]) * ux + (k.b[1] - a[1]) * uy].sort((p, q) => p - q);
      const t0 = Math.max(t[0], 0);
      const t1 = Math.min(t[1], l);
      if (t1 - t0 < 0.3) return;
      k.apen = true;
      hull.push([t0, t1]);
    });
    hull.sort((p, q) => p[0] - q[0]);
    let t = 0;
    hull.forEach(([h0, h1]) => {
      if (h0 > t) leggTil([a[0] + ux * t, a[1] + uy * t], [a[0] + ux * h0, a[1] + uy * h0]);
      t = Math.max(t, h1);
    });
    if (t < l) leggTil([a[0] + ux * t, a[1] + uy * t], b);
  }));
  dorkanter.filter((k) => !k.apen).forEach((k) => leggTil(k.a, k.b));
  const vegger = seg.length; /* segmentene så langt er vegger. Trapp og møbler kommer etter. */

  /* Trappa: hullet i dekket, og i 1. etasje også trinnene. En går ikke i trappa. */
  const boks = (x0, y0, x1, y1) => kanter([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]).forEach(([a, b]) => leggTil(a, b));
  const forste = etasje.gulv === modell.typologi.hoyder.gulv1;
  Object.values((modell.interior.trapp && modell.interior.trapp.boliger) || {}).forEach((t) => {
    if (t.hull) boks(...t.hull.map((v) => v / 1000));
    if (forste) (t.trinn || []).forEach((p) => kanter(p.map(m)).forEach(([a, b]) => leggTil(a, b)));
  });

  /* Møbler og innredning. Bolig B er speilet, som i byggeskriptet. */
  const mob = modell.mobler;
  ((mob && mob[etasje.id]) || []).filter((o) => o.z[0] < 1800).forEach((o) => {
    const [x0, x1] = o.x.map((v) => v / 1000);
    const [y0, y1] = o.y.map((v) => v / 1000);
    boks(x0, y0, x1, y1);
    if (mob.speil_om_x != null) boks((2 * mob.speil_om_x) / 1000 - x0, y0, (2 * mob.speil_om_x) / 1000 - x1, y1);
  });

  const avstand = (x, y) => {
    let best = Infinity;
    for (let i = 0; i < seg.length; i++) {
      const s = seg[i];
      const dx = s[2] - s[0];
      const dy = s[3] - s[1];
      const t = Math.min(1, Math.max(0, ((x - s[0]) * dx + (y - s[1]) * dy) / (dx * dx + dy * dy)));
      const d = Math.hypot(x - s[0] - t * dx, y - s[1] - t * dy);
      if (d < best) best = d;
    }
    return best;
  };
  const fri = (x, y) => avstand(x, y) >= RADIUS;

  /* Rutenettet dekker rommene. Ruter utenfor alle rom er sperret. */
  const alle = rom.flatMap((r) => r.p);
  const x0 = Math.min(...alle.map((p) => p[0]));
  const y0 = Math.min(...alle.map((p) => p[1]));
  const nx = Math.ceil((Math.max(...alle.map((p) => p[0])) - x0) / RUTE) + 1;
  const ny = Math.ceil((Math.max(...alle.map((p) => p[1])) - y0) / RUTE) + 1;
  const klar = new Float32Array(nx * ny);
  const romAv = new Int16Array(nx * ny).fill(-1);
  const dorer = (etasje.dorer || []).map((d) => d.map(m));
  const midt = (c) => [x0 + (c % nx) * RUTE, y0 + Math.floor(c / nx) * RUTE];
  for (let c = 0; c < nx * ny; c++) {
    const [x, y] = midt(c);
    romAv[c] = rom.findIndex((r) => iPolygon(r.p, x, y));
    klar[c] = romAv[c] >= 0 || dorer.some((p) => iPolygon(p, x, y)) ? avstand(x, y) : 0;
  }
  const komp = new Int32Array(nx * ny).fill(-1);
  const naboer = (c) => {
    const ut = [];
    const i = c % nx;
    if (i > 0) ut.push(c - 1);
    if (i < nx - 1) ut.push(c + 1);
    if (c >= nx) ut.push(c - nx);
    if (c < nx * (ny - 1)) ut.push(c + nx);
    return ut;
  };
  let antall = 0;
  for (let s = 0; s < nx * ny; s++) {
    if (komp[s] >= 0 || klar[s] < RADIUS) continue;
    const ko = [s];
    komp[s] = antall;
    for (let i = 0; i < ko.length; i++) naboer(ko[i]).forEach((n) => { if (komp[n] < 0 && klar[n] >= RADIUS) { komp[n] = antall; ko.push(n); } });
    antall++;
  }
  /* Ståstedet i hvert rom er ruta med mest plass rundt seg. */
  rom.forEach((r, i) => {
    let best = -1;
    for (let c = 0; c < nx * ny; c++) if (romAv[c] === i && (best < 0 || klar[c] > klar[best])) best = c;
    r.sted = best >= 0 && klar[best] >= RADIUS ? midt(best) : null;
  });

  const celle = (x, y) => {
    const i = Math.round((x - x0) / RUTE);
    const j = Math.round((y - y0) / RUTE);
    return i < 0 || j < 0 || i >= nx || j >= ny ? -1 : j * nx + i;
  };
  /* Nærmeste rute en kan stå i. test(c) avgrenser søket, f.eks. til samme sammenhengende område. */
  const naermeste = (x, y, test, maks = Infinity) => {
    let best = -1;
    let bd = maks;
    for (let c = 0; c < nx * ny; c++) {
      if (klar[c] < RADIUS || !test(c)) continue;
      const [cx, cy] = midt(c);
      const d = Math.hypot(cx - x, cy - y);
      if (d < bd) { bd = d; best = c; }
    }
    return best;
  };
  const sikt = (a, b) => {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05);
    for (let i = 1; i <= n; i++) if (!fri(a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n)) return false;
    return true;
  };
  /* Korteste vei i rutenettet, rettet ut der det er fri sikt. null hvis det ikke finnes noen vei. */
  const vei = (fra, til) => {
    const s = naermeste(fra[0], fra[1], () => true, 0.5);
    const e = celle(til[0], til[1]);
    if (s < 0 || e < 0 || komp[s] < 0 || komp[s] !== komp[e]) return null;
    const forrige = new Int32Array(nx * ny).fill(-1);
    const ko = [s];
    forrige[s] = s;
    for (let i = 0; i < ko.length && forrige[e] < 0; i++) naboer(ko[i]).forEach((n) => { if (forrige[n] < 0 && klar[n] >= RADIUS) { forrige[n] = ko[i]; ko.push(n); } });
    if (forrige[e] < 0) return null;
    const ruter = [];
    for (let c = e; c !== s; c = forrige[c]) ruter.push(midt(c));
    ruter.push(fra);
    ruter.reverse();
    const ut = [ruter[0]];
    let i = 0;
    while (i < ruter.length - 1) {
      let j = ruter.length - 1;
      while (j > i + 1 && !sikt(ruter[i], ruter[j])) j--;
      ut.push(ruter[j]);
      i = j;
    }
    return ut;
  };
  const romVed = (x, y) => rom.find((r) => iPolygon(r.p, x, y)) || null;
  /* Fri sikt mellom to punkter i planen: sant når ingen vegg krysser linja. Døråpninger slipper gjennom. */
  const siktVegg = (a, b) => {
    const rx = b[0] - a[0];
    const ry = b[1] - a[1];
    for (let i = 0; i < vegger; i++) {
      const s = seg[i];
      const sx = s[2] - s[0];
      const sy = s[3] - s[1];
      const n = rx * sy - ry * sx;
      if (Math.abs(n) < 1e-9) continue;
      const t = ((s[0] - a[0]) * sy - (s[1] - a[1]) * sx) / n;
      const u = ((s[0] - a[0]) * ry - (s[1] - a[1]) * rx) / n;
      if (t > 0.001 && t < 0.999 && u >= 0 && u <= 1) return false;
    }
    return true;
  };
  /* Innvendig bredde og dybde for rom som er rektangler i planen, ellers null. Ikke areal. */
  rom.forEach((r) => {
    const rett = r.p.length === 4 && r.p.every((a, i) => {
      const b = r.p[(i + 1) % 4];
      return Math.abs(a[0] - b[0]) < 0.02 || Math.abs(a[1] - b[1]) < 0.02;
    });
    if (!rett) { r.maal = null; return; }
    const xs = r.p.map((q) => q[0]);
    const ys = r.p.map((q) => q[1]);
    r.maal = { b: Math.max(...xs) - Math.min(...xs), d: Math.max(...ys) - Math.min(...ys), midt: [(Math.max(...xs) + Math.min(...xs)) / 2, (Math.max(...ys) + Math.min(...ys)) / 2] };
  });
  return { etasje, rom, seg, vegger, fri, vei, celle, naermeste, komp, romAv, romVed, siktVegg, midt, nx, ny, x0, y0, klar };
}

export default function kobleInne(k) {
  const { T, rot, flate, lerret, modell, scene, kamera, renderer, styring, deler, inne } = k;
  const kontroller = rot.querySelector('.viser-kontroller');
  const hjelp = kontroller.querySelector('.viser-hjelp');
  if (!kontroller || !modell.interior) return null;

  const planer = modell.interior.etasjer.map((e) => lagPlan(modell, e));
  const alleRom = planer.flatMap((p) => p.rom.filter((r) => r.sted).map((r) => ({ rom: r, plan: p })));
  if (!alleRom.length) return null;
  const startrom = (alleRom.find((r) => r.rom.type === 'stue') || alleRom[0]).rom.id;

  /* Grensesnittet lages her, så sidene ikke trenger egen HTML for modusen. */
  const el = (navn, klasse, tekst) => {
    const e = document.createElement(navn);
    if (klasse) e.className = klasse;
    if (tekst) e.textContent = tekst;
    return e;
  };
  const knapp = (tekst, forelder, klasse) => {
    const b = el('button', 'viser-valg' + (klasse ? ' ' + klasse : ''), tekst);
    b.type = 'button';
    forelder.appendChild(b);
    return b;
  };
  const id = 'viser-inne-' + Math.random().toString(36).slice(2, 7);
  const gruppe = el('div', 'viser-gruppe viser-inne');
  gruppe.setAttribute('role', 'group');
  gruppe.setAttribute('aria-labelledby', id + '-navn');
  const navn = el('span', 'viser-navn', TEKST.gruppe);
  navn.id = id + '-navn';
  const rad = el('div', 'viser-knapper');
  gruppe.append(navn, rad);
  const startknapp = knapp(TEKST.inn, rad);
  const valg = el('div', 'viser-knapper viser-inne-valg');
  valg.hidden = true;
  rad.appendChild(valg);
  const husknapper = modell.bygg.length > 1 ? modell.bygg.map((b, i) => {
    const kn = knapp(b.navn || TEKST.hus + ' ' + (i + 1), valg);
    kn.addEventListener('click', () => settHus(b.id));
    return [b.id, kn];
  }) : [];
  const etasjeknapper = planer.map((p) => {
    const kn = knapp(p.etasje.navn, valg);
    kn.addEventListener('click', () => settEtasje(p));
    return [p, kn];
  });
  const merke = el('label', 'viser-navn viser-inne-merke', TEKST.rom);
  merke.htmlFor = id + '-rom';
  const velger = el('select', 'viser-velger');
  velger.id = id + '-rom';
  planer.forEach((p) => {
    [...new Set(p.rom.map((r) => r.bolig))].forEach((bolig) => {
      const og = document.createElement('optgroup');
      og.label = TEKST.bolig + ' ' + bolig + ', ' + p.etasje.navn.toLowerCase();
      p.rom.filter((r) => r.bolig === bolig && r.sted).forEach((r) => og.appendChild(new Option(r.navn, r.id)));
      velger.appendChild(og);
    });
  });
  velger.addEventListener('change', () => gaTilRom(velger.value));
  valg.append(merke, velger);
  const om = el('p', 'viser-note', TEKST.om);
  gruppe.appendChild(om);
  kontroller.insertBefore(gruppe, hjelp);

  const topp = el('div', 'viser-inne-topp');
  topp.hidden = true;
  const romnavn = el('p', 'viser-inne-rom');
  romnavn.setAttribute('role', 'status');
  romnavn.setAttribute('aria-live', 'polite');
  topp.appendChild(romnavn);
  const utknapp = knapp(TEKST.ut, topp, 'viser-inne-ut');
  const styr = el('div', 'viser-inne-styr');
  styr.hidden = true;
  styr.setAttribute('role', 'group');
  styr.setAttribute('aria-label', TEKST.styr);
  const styreknapper = [['venstre', '↶'], ['fram', '↑'], ['hoyre', '↷'], ['bak', '↓']].map(([hva, tegn]) => {
    const b = knapp(tegn, styr);
    b.setAttribute('aria-label', TEKST[hva]);
    return [hva, b];
  });
  const maalflate = el('div', 'viser-inne-maal');
  maalflate.setAttribute('aria-hidden', 'true');
  maalflate.hidden = true;
  flate.append(topp, styr, maalflate);

  /* Tilstand. Posisjonen er i husets lokale akser, retningen er kompassretning i modellen. */
  let aktiv = false;
  let venter = false;
  let hus = modell.bygg[0].id;
  let plan = planer[0];
  let x = 0;
  let y = 0;
  let retning = 0;
  let stig = -0.1;
  let rom = null;
  let lagret = null;
  let akse = null;
  const mal = new T.Vector3();

  const settAkser = () => {
    const o = k.fraBygg(hus, [0, 0, 0]);
    akse = { o, ex: k.fraBygg(hus, [1000, 0, 0]).sub(o), ey: k.fraBygg(hus, [0, 1000, 0]).sub(o) };
  };
  const tilLokal = (v) => [(v.x - akse.o.x) * akse.ex.x + (v.z - akse.o.z) * akse.ex.z, (v.x - akse.o.x) * akse.ey.x + (v.z - akse.o.z) * akse.ey.z];
  const tilRetning = (dx, dy) => Math.atan2(akse.ex.x * dx + akse.ey.x * dy, -(akse.ex.z * dx + akse.ey.z * dy));

  const tall = (m) => (Math.round(m * 10) / 10).toLocaleString('nb-NO', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const visRom = () => {
    const r = plan.romVed(x, y);
    if (!r || r === rom) return;
    rom = r;
    /* Merket på gulvet i rommet en står i ligger under kameraet, så målene står også her. */
    romnavn.textContent = r.navn + ', ' + TEKST.bolig.toLowerCase() + ' ' + r.bolig + ', ' + plan.etasje.navn.toLowerCase()
      + (r.maal ? '. ' + TEKST.maal(tall(r.maal.b), tall(r.maal.d)) : '');
    velger.value = r.id;
  };
  /* Mål på rommene: innvendig bredde og dybde for rom som er rektangler i planen. Står midt i rommet
     på gulvet, bare i etasjen og huset en står i. Ikke areal. */
  let maalNokkel = '';
  let maal = [];
  const p3 = new T.Vector3();
  const plasserMaal = () => {
    if (!aktiv) return;
    const nokkel = hus + '|' + plan.etasje.id;
    if (nokkel !== maalNokkel) {
      maalNokkel = nokkel;
      maalflate.replaceChildren();
      maal = plan.rom.filter((r) => r.maal).map((r) => {
        const e = el('p', 'viser-inne-maalmerke');
        e.append(el('span', '', r.navn), el('span', '', TEKST.maal(tall(r.maal.b), tall(r.maal.d))));
        maalflate.appendChild(e);
        return { e, rom: r, mm: [r.maal.midt[0] * 1000, r.maal.midt[1] * 1000, plan.etasje.gulv + 50] };
      });
    }
    const b = flate.clientWidth;
    const h = flate.clientHeight;
    /* Flater merkene ikke skal ligge oppå: romnavnet og knappene i bildet. */
    const f = flate.getBoundingClientRect();
    const opptatt = [topp, styr].map((e) => e.getBoundingClientRect()).filter((r) => r.width)
      .map((r) => [r.left - f.left, r.top - f.top, r.right - f.left, r.bottom - f.top]);
    const kandidater = [];
    maal.forEach((m) => {
      p3.copy(k.fraBygg(hus, m.mm));
      const avstand = p3.distanceTo(kamera.position);
      p3.project(kamera);
      m.e.hidden = true;
      if (!(p3.z < 1 && Math.abs(p3.x) < 1 && Math.abs(p3.y) < 1 && avstand < 9)) return;
      /* Et merke vises bare når en ser inn i rommet: rommet en står i, eller fri sikt gjennom en døråpning. */
      if (m.rom !== rom && !plan.siktVegg([x, y], m.rom.maal.midt)) return;
      kandidater.push({ m, avstand, px: ((p3.x + 1) / 2) * b, py: ((1 - p3.y) / 2) * h });
    });
    kandidater.sort((p, q) => p.avstand - q.avstand).forEach((c) => {
      /* Merket måles mens det er skjult for øyet, så hele merket får plass innenfor bildet. */
      c.m.e.hidden = false;
      const bw = c.m.e.offsetWidth / 2 + 4;
      const bh = c.m.e.offsetHeight / 2 + 4;
      const r = [c.px - bw, c.py - bh, c.px + bw, c.py + bh];
      const utenfor = r[0] < 0 || r[1] < 0 || r[2] > b || r[3] > h;
      const krasj = opptatt.some((o) => r[0] < o[2] && r[2] > o[0] && r[1] < o[3] && r[3] > o[1]);
      if (utenfor || krasj) { c.m.e.hidden = true; return; }
      opptatt.push(r);
      c.m.e.style.transform = 'translate(' + Math.round(c.px) + 'px,' + Math.round(c.py) + 'px) translate(-50%, -50%)';
    });
  };
  const oppdater = (straks) => {
    const p = k.fraBygg(hus, [x * 1000, y * 1000, plan.etasje.gulv + OYE * 1000]);
    const c = Math.cos(stig);
    kamera.position.copy(p);
    kamera.lookAt(mal.set(p.x + Math.sin(retning) * c, p.y + Math.sin(stig), p.z - Math.cos(retning) * c));
    kamera.updateMatrixWorld();
    plasserMaal();
    visRom();
    if (straks) renderer.render(scene, kamera); else k.tegn();
  };
  const settVinkel = () => {
    /* Minst 62 grader loddrett, og minst 75 grader vannrett på høye, smale skjermer. */
    const vannrett = (2 * Math.atan(Math.tan((75 * Math.PI) / 360) / kamera.aspect) * 180) / Math.PI;
    kamera.fov = Math.min(Math.max(62, vannrett), 88);
    kamera.updateProjectionMatrix();
  };

  /* Flytting med kollisjon: prøv hele steget, ellers gli langs veggen. */
  const prov = (dx, dy) => {
    if (plan.fri(x + dx, y + dy)) { x += dx; y += dy; return true; }
    if (dx && plan.fri(x + dx, y)) { x += dx; return true; }
    if (dy && plan.fri(x, y + dy)) { y += dy; return true; }
    return false;
  };
  const flytt = (fram, side) => {
    const wx = Math.sin(retning) * fram + Math.cos(retning) * side;
    const wz = -Math.cos(retning) * fram + Math.sin(retning) * side;
    let dx = wx * akse.ex.x + wz * akse.ex.z;
    let dy = wx * akse.ey.x + wz * akse.ey.z;
    /* Lange steg deles opp, så et steg aldri hopper over en vegg. */
    const n = Math.ceil(Math.hypot(dx, dy) / 0.1) || 1;
    dx /= n;
    dy /= n;
    for (let i = 0; i < n; i++) if (!prov(dx, dy)) break;
  };

  /* Én løkke for holdte taster og knapper og for gange langs en vei. Går bare mens noe skjer. */
  const holdt = new Set();
  let rute = null;
  let friRetning = false;
  let snu = null;
  let ramme = 0;
  let sist = 0;
  const lokke = (na) => {
    ramme = 0;
    const dt = Math.min((na - sist) / 1000, 0.12);
    sist = na;
    if (!aktiv) return;
    if (holdt.has('venstre')) retning -= SVING * dt;
    if (holdt.has('hoyre')) retning += SVING * dt;
    const fram = (holdt.has('fram') ? 1 : 0) - (holdt.has('bak') ? 1 : 0);
    const side = (holdt.has('sideh') ? 1 : 0) - (holdt.has('sidev') ? 1 : 0);
    if (fram || side) { rute = null; flytt(fram * FART * dt, side * FART * dt); }
    if (rute) {
      let igjen = FART * dt;
      while (rute && igjen > 0) {
        const [tx, ty] = rute[0];
        const d = Math.hypot(tx - x, ty - y);
        if (d > 0.02 && !friRetning) {
          let diff = tilRetning(tx - x, ty - y) - retning;
          diff = Math.atan2(Math.sin(diff), Math.cos(diff));
          retning += Math.max(-SVING * 1.6 * dt, Math.min(SVING * 1.6 * dt, diff));
        }
        if (d <= igjen) { x = tx; y = ty; igjen -= d; rute.shift(); if (!rute.length) rute = null; }
        else { x += ((tx - x) / d) * igjen; y += ((ty - y) / d) * igjen; igjen = 0; }
      }
      if (!rute && !friRetning) snu = motApent();
    }
    if (snu !== null) {
      const diff = Math.atan2(Math.sin(snu - retning), Math.cos(snu - retning));
      if (holdt.size || friRetning || Math.abs(diff) < 0.02) snu = null;
      else retning += Math.max(-SVING * dt, Math.min(SVING * dt, diff));
    }
    oppdater(true);
    if (holdt.size || rute || snu !== null) ramme = requestAnimationFrame(lokke);
  };
  const kjor = () => {
    if (ramme) return;
    sist = performance.now();
    ramme = requestAnimationFrame(lokke);
  };
  const stans = () => {
    holdt.clear();
    rute = null;
    snu = null;
    cancelAnimationFrame(ramme);
    ramme = 0;
  };
  const steg = (hva) => {
    rute = null;
    if (hva === 'venstre') retning -= Math.PI / 12;
    else if (hva === 'hoyre') retning += Math.PI / 12;
    else if (hva === 'fram') flytt(STEG, 0);
    else if (hva === 'bak') flytt(-STEG, 0);
    else if (hva === 'sidev') flytt(0, -STEG);
    else if (hva === 'sideh') flytt(0, STEG);
    oppdater();
  };

  const gaTil = (tx, ty) => {
    const samme = plan.komp[plan.naermeste(x, y, () => true, 0.5)];
    /* Målet er ruta nær trykket med best plass rundt seg, så en ikke ender med nesa i veggen. */
    let c = -1;
    let best = -Infinity;
    for (let n = 0; n < plan.komp.length; n++) {
      if (plan.komp[n] !== samme || plan.klar[n] < RADIUS) continue;
      const [cx, cy] = plan.midt(n);
      const d = Math.hypot(cx - tx, cy - ty);
      const poeng = Math.min(plan.klar[n], 0.7) - 0.6 * d;
      if (d < 0.8 && poeng > best) { best = poeng; c = n; }
    }
    const v = c >= 0 && plan.vei([x, y], plan.midt(c));
    if (!v || v.length < 2) return false;
    stans();
    if (k.rolig) {
      [x, y] = v[v.length - 1];
      const apent = motApent();
      if (apent !== null) retning = apent;
      oppdater();
    } else {
      rute = v.slice(1);
      friRetning = false;
      kjor();
    }
    return true;
  };

  /* Se dit det er lengst fri sikt, så en ikke havner med nesa i veggen. */
  const sikt = (cx, cy) => {
    let d = 0;
    while (d < 12 && plan.fri(x + cx * (d + 0.2), y + cy * (d + 0.2))) d += 0.2;
    return d;
  };
  const lengstSikt = () => {
    let best = 0;
    let lengst = -1;
    for (let i = 0; i < 16; i++) {
      const d = sikt(Math.cos((i * Math.PI) / 8), Math.sin((i * Math.PI) / 8));
      if (d > lengst) { lengst = d; best = (i * Math.PI) / 8; }
    }
    return tilRetning(Math.cos(best), Math.sin(best));
  };
  const seInn = () => {
    retning = lengstSikt();
    stig = -0.1;
  };
  /* Etter en gange: står en tett på en vegg, er dette retningen å snu seg mot. Ellers null. */
  function motApent() {
    const wx = Math.sin(retning);
    const wz = -Math.cos(retning);
    return sikt(wx * akse.ex.x + wz * akse.ex.z, wx * akse.ey.x + wz * akse.ey.z) < 1.2 ? lengstSikt() : null;
  }
  const merkEtasje = () => {
    etasjeknapper.forEach(([p, kn]) => kn.setAttribute('aria-pressed', String(p === plan)));
    husknapper.forEach(([h, kn]) => kn.setAttribute('aria-pressed', String(h === hus)));
  };
  const gaTilRom = (romId) => {
    const t = alleRom.find((r) => r.rom.id === romId);
    if (!t) return;
    stans();
    plan = t.plan;
    [x, y] = t.rom.sted;
    rom = null;
    seInn();
    merkEtasje();
    oppdater();
  };
  /* Etasjebytte: samme sted i planen, i samme bolig, så en kjenner seg igjen. */
  function settEtasje(p) {
    if (p === plan) return;
    stans();
    const bolig = rom && rom.bolig;
    const c = p.naermeste(x, y, (n) => p.romAv[n] >= 0 && (!bolig || p.rom[p.romAv[n]].bolig === bolig));
    if (c < 0) return;
    plan = p;
    [x, y] = p.midt(c);
    rom = null;
    seInn();
    merkEtasje();
    oppdater();
  }

  /* Det som må se riktig ut innenfra: lyse innsider på ytterveggene, himling, og lys med retning. */
  let innside = null;
  let himling = null;
  const fyll = [[0.8, 0.25, 0.55, 0.95], [-0.45, 0.2, -0.85, 0.4]].map(([lx, ly, lz, styrke]) => {
    const l = new T.DirectionalLight(0xffffff, styrke);
    l.position.set(lx, ly, lz);
    return l;
  });
  fyll.push(new T.HemisphereLight(0xffffff, 0xe6e0d4, 0.55));
  /* Jevne farger: hvert materiale byttes mot en flat utgave med samme grunnfarge, uten teksturer. */
  const flate_ = new Map();
  const jevn = (m) => {
    if (!m || m.transparent || !m.color) return m;
    if (!flate_.has(m)) flate_.set(m, new T.MeshLambertMaterial({ color: m.color.clone(), side: m.side }));
    return flate_.get(m);
  };
  const kle = () => {
    const vegg = inne.find((o) => o.userData.materiale === 'innervegg');
    if (!innside && vegg) {
      innside = vegg.userData.eget.clone();
      himling = new T.MeshBasicMaterial({ color: vegg.userData.eget.color.clone().multiplyScalar(1.04), side: T.DoubleSide });
    }
    deler.forEach((o) => {
      if (o.userData.gruppe === 'ute') return;
      o.visible = true;
      o.material = jevn(innside && o.userData.objekt === hus && o.userData.materiale === 'kledning' ? innside : o.userData.eget);
      o.castShadow = !o.userData.eget.transparent;
    });
    inne.forEach((o) => {
      const tak = String(o.userData.gruppe).startsWith('himling');
      o.visible = true;
      o.material = tak && himling ? himling : jevn(o.userData.eget);
      if (tak) { o.castShadow = false; o.receiveShadow = false; }
    });
  };
  function settHus(nytt) {
    hus = nytt;
    settAkser();
    kle();
    merkEtasje();
    oppdater();
  }

  const start = () => {
    if (aktiv || venter) return;
    venter = true;
    k.si(TEKST.laster);
    k.lastInterior().then(() => {
      venter = false;
      aktiv = true;
      k.stans();
      k.velgRom('');
      styring.enabled = false;
      lagret = { fov: kamera.fov, near: kamera.near, bakgrunn: scene.background, hjelp: hjelp && hjelp.textContent, etikett: lerret.getAttribute('aria-label') };
      scene.background = new T.Color(HIMMEL);
      scene.add(...fyll);
      kamera.near = 0.08;
      settVinkel();
      rot.classList.add('viser--inne');
      topp.hidden = false;
      styr.hidden = false;
      maalflate.hidden = false;
      maalNokkel = '';
      valg.hidden = false;
      startknapp.textContent = TEKST.ut;
      if (hjelp) hjelp.textContent = TEKST.hjelp;
      lerret.setAttribute('aria-label', TEKST.lerret);
      settAkser();
      kle();
      const s = modell.viser.inne && modell.viser.inne.start;
      const sp = s && planer.find((p) => p.etasje.id === s.etasje);
      if (sp && modell.bygg.some((b) => b.id === s.bygg)) {
        /* Ståsted og blikkretning fra modelldataene, så førsteinntrykket er valgt og ikke tilfeldig. */
        hus = s.bygg;
        settAkser();
        kle();
        plan = sp;
        [x, y] = sp.midt(sp.naermeste(s.lokal_mm[0] / 1000, s.lokal_mm[1] / 1000, (n) => sp.romAv[n] >= 0));
        retning = tilRetning(s.ser_mot_lokal_mm[0] / 1000 - x, s.ser_mot_lokal_mm[1] / 1000 - y);
        stig = -0.1;
        rom = null;
        merkEtasje();
        oppdater();
      } else gaTilRom(startrom);
      k.si(TEKST.inne);
      lerret.focus({ preventScroll: true });
    }).catch((e) => {
      venter = false;
      console.error(e);
      k.si(TEKST.feil);
    });
  };
  const ut = () => {
    if (!aktiv) return;
    aktiv = false;
    stans();
    scene.remove(...fyll);
    scene.background = lagret.bakgrunn;
    kamera.fov = lagret.fov;
    kamera.near = lagret.near;
    kamera.updateProjectionMatrix();
    inne.forEach((o) => { o.material = o.userData.eget; });
    styring.enabled = true;
    rot.classList.remove('viser--inne');
    topp.hidden = true;
    styr.hidden = true;
    maalflate.hidden = true;
    deler.forEach((o) => { if (o.userData.eget) o.material = o.userData.eget; });
    valg.hidden = true;
    startknapp.textContent = TEKST.inn;
    if (hjelp) hjelp.textContent = lagret.hjelp;
    lerret.setAttribute('aria-label', lagret.etikett);
    /* Viserens egne knapper setter synlighet, materialer og kamera tilbake. */
    const hele = rot.querySelector('[data-viser-etasjer] button');
    const punkt = rot.querySelector('[data-viser-utsikt] [data-id="' + modell.viser.standard + '"]') || rot.querySelector('[data-viser-utsikt] button');
    if (hele) hele.click();
    if (punkt) punkt.click();
    k.si(TEKST.ute);
    startknapp.focus({ preventScroll: true });
  };
  startknapp.addEventListener('click', () => (aktiv ? ut() : start()));
  utknapp.addEventListener('click', ut);

  /* Knappene i bildet: hold for å gå, eller ett steg per trykk fra tastatur og ved redusert bevegelse. */
  styreknapper.forEach(([hva, b]) => {
    let holder = false;
    const slipp = () => { holder = false; holdt.delete(hva); };
    b.addEventListener('pointerdown', (e) => {
      if (k.rolig || e.button) return;
      holder = true;
      holdt.add(hva);
      kjor();
    });
    ['pointerup', 'pointercancel', 'pointerleave', 'blur'].forEach((t) => b.addEventListener(t, slipp));
    b.addEventListener('click', (e) => { if (k.rolig || e.detail === 0) steg(hva); });
    b.addEventListener('contextmenu', (e) => e.preventDefault());
  });

  /*
   * Peker og tastatur på lerretet. Lytterne står på flaten rundt og fanger hendelsene
   * før viserens egne, så banestyringen og romvalget ikke også reagerer inne i boligen.
   */
  const TASTER = { ArrowUp: 'fram', w: 'fram', ArrowDown: 'bak', s: 'bak', ArrowLeft: 'venstre', ArrowRight: 'hoyre', a: 'sidev', d: 'sideh' };
  const tast = (e) => (e.ctrlKey || e.metaKey || e.altKey ? null : TASTER[e.key.length === 1 ? e.key.toLowerCase() : e.key]);
  flate.addEventListener('keydown', (e) => {
    if (!aktiv || e.target !== lerret) return;
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); ut(); return; }
    const hva = tast(e);
    if (!hva) return;
    e.preventDefault();
    if (k.rolig) { steg(hva); return; }
    holdt.add(hva);
    kjor();
  }, true);
  flate.addEventListener('keyup', (e) => {
    const hva = tast(e);
    if (hva) holdt.delete(hva);
  }, true);
  lerret.addEventListener('blur', () => holdt.clear());
  rot.addEventListener('keydown', (e) => {
    if (aktiv && e.key === 'Escape') { e.preventDefault(); ut(); }
  });

  const strale = new T.Raycaster();
  const peker = new T.Vector2();
  let ned = null;
  flate.addEventListener('pointerdown', (e) => {
    if (!aktiv || e.target !== lerret) return;
    e.stopPropagation();
    if (e.button) return;
    ned = { id: e.pointerId, x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, dratt: false };
    try { lerret.setPointerCapture(e.pointerId); } catch (f) { /* pekeren kan være borte */ }
  }, true);
  flate.addEventListener('pointermove', (e) => {
    if (!aktiv || !ned || e.pointerId !== ned.id) return;
    e.stopPropagation();
    if (!ned.dratt && Math.hypot(e.clientX - ned.sx, e.clientY - ned.sy) <= 6) return;
    ned.dratt = true;
    friRetning = true;
    const f = (kamera.fov * Math.PI) / 180 / flate.clientHeight;
    retning -= (e.clientX - ned.x) * f;
    stig = Math.max(-1.1, Math.min(1.1, stig + (e.clientY - ned.y) * f));
    ned.x = e.clientX;
    ned.y = e.clientY;
    if (!ramme) oppdater();
  }, true);
  flate.addEventListener('pointerup', (e) => {
    if (!aktiv || e.target !== lerret) return;
    e.stopPropagation();
    const n = ned;
    ned = null;
    if (!n || n.id !== e.pointerId || n.dratt) return;
    /* Et trykk uten drag: gå dit pekeren traff. */
    const r = lerret.getBoundingClientRect();
    peker.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    strale.setFromCamera(peker, kamera);
    const treff = strale.intersectObjects([...deler, ...inne].filter((o) => o.visible && !o.userData.eget.transparent), false)[0];
    if (!treff) return;
    const hoyde = treff.point.y - (kamera.position.y - OYE);
    if (hoyde < -0.3 || hoyde > 2) return;
    const [tx, ty] = tilLokal(treff.point);
    gaTil(tx, ty);
  }, true);
  flate.addEventListener('pointercancel', (e) => { if (ned && e.pointerId === ned.id) ned = null; }, true);

  new ResizeObserver(() => { if (aktiv) { settVinkel(); k.tegn(); } }).observe(flate);

  const api = {
    start, ut, gaTil, gaTilRom, settEtasje: (etasjeId) => settEtasje(planer.find((p) => p.etasje.id === etasjeId)), settHus, planer,
    tilstand: () => ({ aktiv, hus, etasje: plan.etasje.id, x, y, retning, stig, rom: rom && rom.id, gar: !!(rute || holdt.size) }),
  };
  if (rot.viser) rot.viser.inneModus = api;
  return api;
}
