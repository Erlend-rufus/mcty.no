/*
 * Kildelaget i MCTY 3D-viser.
 *
 * Farger modellen etter hvor hver del kommer fra: målt på tegning, hentet fra
 * Kartverket, antatt eller tolket, eller ikke dokumentert. Klassene, fargene og
 * teksten per del står i seksjonen "kilder" i modelldataene. Delen leses av det
 * fjerde leddet i nodenavnet i GLB-filen: <objekt>__<gruppe>__<materiale>__<del>.
 * Geometri som lages i nettleseren kan i stedet sette userData.kilde på nettet.
 * En del uten oppføring vises som ikke dokumentert.
 *
 * Kobles til fra viser.js med koble(). Bygger sine egne kontroller, så sidene
 * trenger ingen egen HTML for kildelaget.
 */
const STIL = new URL('./viser-kilder.css', import.meta.url).href;
const UKJENT = 'udokumentert';

const TEKST = {
  gruppe: 'Kilder',
  bryter: 'Vis kilder',
  intro: 'Modellen er farget etter hvor hver del kommer fra. Trykk på en del i modellen, eller velg den i listen, for å se kilden. Den valgte delen vises lys i modellen.',
  velg: 'Del av modellen',
  velgIngen: 'Velg del',
  kontroller: 'Bør kontrolleres:',
  skjult: 'Delen er ikke synlig nå. Velg en etasje for å se den i modellen.',
  ingen: 'Klasser uten deler i denne modellen:',
  antall: (n) => (n === 1 ? '1 del' : n + ' deler'),
  generelt: 'Gjelder hele modellen',
  utenOppforing: { navn: 'Del uten oppføring', tekst: 'Ikke dokumentert: delen har ingen oppføring i kildelisten.' },
};

let teller = 0;
const litenForbokstav = (s) => s.charAt(0).toLowerCase() + s.slice(1);

function el(navn, klasse, tekst) {
  const e = document.createElement(navn);
  if (klasse) e.className = klasse;
  if (tekst) e.textContent = tekst;
  return e;
}

export function koble({ T, rot, modell, kamera, lerret, deler, inne, tegn }) {
  const k = modell.kilder;
  const kontroller = rot.querySelector('.viser-kontroller');
  if (!k || !k.klasser || !k.deler || !kontroller) return;
  if (!document.querySelector('link[href="' + STIL + '"]')) {
    const lenke = document.createElement('link');
    lenke.rel = 'stylesheet';
    lenke.href = STIL;
    document.head.appendChild(lenke);
  }
  const nr = ++teller;
  const alle = () => deler.concat(inne);

  /* Hvilken del et nett hører til. Ukjente deler får klassen "ikke dokumentert". */
  const delId = (o) => {
    const id = o.userData.kilde || o.name.split('__')[3] || '';
    return k.deler[id] ? id : id.replace(/_\d+$/, '');
  };
  const delAv = (id) => k.deler[id] || { ...TEKST.utenOppforing, klasse: UKJENT };
  const klasseAv = (id) => (k.klasser[delAv(id).klasse] ? delAv(id).klasse : UKJENT);

  /* Ett materiale per klasse, kopiert fra modellens egne, så lyset virker likt. */
  const mal = deler.map((o) => o.userData.eget).find((m) => m && !m.transparent) || deler[0].userData.eget;
  const materialer = {};
  Object.entries(k.klasser).forEach(([id, kl]) => {
    const m = mal.clone();
    m.name = 'kilde-' + id;
    m.color = new T.Color(kl.farge);
    m.map = null;
    m.transparent = false;
    m.opacity = 1;
    m.depthWrite = true;
    m.side = T.DoubleSide;
    materialer[id] = m;
  });
  const lys = new T.MeshBasicMaterial({
    color: getComputedStyle(rot).getPropertyValue('--lys').trim() || '#F2F0EA', side: T.DoubleSide,
  });

  /* Kontrollene */
  const gruppe = el('div', 'viser-gruppe viser-kilder');
  gruppe.setAttribute('role', 'group');
  const navn = el('span', 'viser-navn', TEKST.gruppe);
  navn.id = 'viser-kilder-navn-' + nr;
  gruppe.setAttribute('aria-labelledby', navn.id);
  const knapper = el('div', 'viser-knapper');
  const bryter = el('button', 'viser-valg', TEKST.bryter);
  bryter.type = 'button';
  bryter.setAttribute('aria-pressed', 'false');
  const panel = el('div', 'viser-kilder-panel');
  panel.id = 'viser-kilder-panel-' + nr;
  panel.hidden = true;
  bryter.setAttribute('aria-controls', panel.id);
  bryter.setAttribute('aria-expanded', 'false');
  knapper.appendChild(bryter);

  const forklaring = el('ul', 'viser-kilder-forklaring');
  const tomme = el('p', 'viser-kilder-tomme');
  const merkelapp = el('label', 'viser-navn', TEKST.velg);
  const velger = el('select', 'viser-velger');
  velger.id = 'viser-kilder-valg-' + nr;
  merkelapp.htmlFor = velger.id;
  const valg = el('div', 'viser-kilder-valg');
  valg.append(merkelapp, velger);
  const info = el('div', 'viser-kilder-info');
  info.setAttribute('role', 'status');
  info.setAttribute('aria-live', 'polite');
  panel.append(el('p', '', TEKST.intro), forklaring, tomme, valg, info);
  if (k.generelt && k.generelt.length) {
    const liste = el('ul', 'viser-kilder-generelt');
    liste.setAttribute('aria-label', TEKST.generelt);
    k.generelt.forEach((g) => {
      const li = el('li');
      const kl = k.klasser[g.klasse];
      li.append(el('strong', '', g.navn + (kl ? ', ' + litenForbokstav(kl.navn) : '') + '. '), g.tekst);
      liste.appendChild(li);
    });
    panel.appendChild(liste);
  }
  gruppe.append(navn, knapper, panel);
  kontroller.insertBefore(gruppe, kontroller.querySelector('.viser-hjelp'));

  /* Tegnforklaring og liste. Delene i modelldataene, pluss det som finnes i scenen uten oppføring. */
  const fyll = () => {
    const ider = new Set(Object.keys(k.deler));
    alle().forEach((o) => ider.add(delId(o)));
    const perKlasse = {};
    ider.forEach((id) => (perKlasse[klasseAv(id)] = perKlasse[klasseAv(id)] || []).push(id));
    forklaring.textContent = '';
    const uten = [];
    Object.entries(k.klasser).forEach(([id, kl]) => {
      if (!perKlasse[id]) { uten.push(kl.navn); return; }
      const li = el('li');
      const farge = el('span', 'viser-kilder-farge');
      farge.style.background = kl.farge;
      farge.setAttribute('aria-hidden', 'true');
      li.append(farge, el('span', 'viser-kilder-klasse', kl.navn + ' (' + TEKST.antall(perKlasse[id].length) + ')'), el('span', '', kl.forklaring));
      forklaring.appendChild(li);
    });
    tomme.textContent = uten.length ? TEKST.ingen + ' ' + uten.join(', ') + '.' : '';
    tomme.hidden = !uten.length;
    const valgt = velger.value;
    velger.textContent = '';
    velger.add(new Option(TEKST.velgIngen, ''));
    Object.entries(k.klasser).forEach(([id, kl]) => {
      if (!perKlasse[id]) return;
      const og = document.createElement('optgroup');
      og.label = kl.navn;
      perKlasse[id].forEach((d) => og.appendChild(new Option(delAv(d).navn, d)));
      velger.appendChild(og);
    });
    velger.value = valgt;
  };

  let pa = false;
  let valgt = '';
  /*
   * Viseren bytter mellom nettets eget materiale og et dust materiale når etasjer
   * velges. Kildelaget bytter derfor ut "eget", så etasjevelger og romvalg virker
   * som før i begge modi.
   */
  const bruk = () => {
    alle().forEach((o) => {
      if (!o.userData.kildeOpprinnelig) o.userData.kildeOpprinnelig = o.userData.eget;
      const id = delId(o);
      /* Nett med gjennomsiktig form, som trærne, lager sitt eget materiale i klassens farge (userData.kildemateriale). */
      const farget = id === valgt ? lys : materialer[klasseAv(id)];
      const ny = !pa ? o.userData.kildeOpprinnelig
        : (o.userData.kildemateriale ? o.userData.kildemateriale(farget.color, id === valgt ? 'valgt' : klasseAv(id)) : farget);
      if (o.material === o.userData.eget) o.material = ny;
      o.userData.eget = ny;
    });
    tegn();
  };
  const vis = (id) => {
    valgt = id;
    velger.value = id;
    info.textContent = '';
    if (id) {
      const d = delAv(id);
      const kl = k.klasser[klasseAv(id)];
      info.appendChild(el('p', 'viser-kilder-treff', d.navn + ': ' + litenForbokstav(kl.navn) + '. ' + d.tekst));
      if (d.merknad) info.appendChild(el('p', '', TEKST.kontroller + ' ' + d.merknad));
      if (!alle().some((o) => o.visible && delId(o) === id)) info.appendChild(el('p', '', TEKST.skjult));
    }
    bruk();
  };
  const sett = (ny) => {
    pa = ny;
    bryter.setAttribute('aria-pressed', String(pa));
    bryter.setAttribute('aria-expanded', String(pa));
    panel.hidden = !pa;
    rot.classList.toggle('viser--kilder', pa);
    if (pa) fyll();
    vis('');
  };
  bryter.addEventListener('click', () => sett(!pa));
  velger.addEventListener('change', () => vis(velger.value));
  /* Interiøret lastes først når en etasje velges. */
  rot.addEventListener('viser:interior', () => { if (pa) { fyll(); bruk(); } });
  /* Omgivelsene lastes ved siden av hovedmodellen og kan komme etter at bryteren er slått på. */
  rot.addEventListener('viser:omgivelser', () => { if (pa) { fyll(); bruk(); } });

  /* Et trykk uten drag i kildemodus viser kilden til delen under pekeren. */
  const strale = new T.Raycaster();
  const peker = new T.Vector2();
  let ned = null;
  lerret.addEventListener('pointerdown', (e) => { ned = { x: e.clientX, y: e.clientY }; });
  lerret.addEventListener('pointerup', (e) => {
    if (!pa || !ned || Math.hypot(e.clientX - ned.x, e.clientY - ned.y) > 6) return;
    const r = lerret.getBoundingClientRect();
    peker.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    strale.setFromCamera(peker, kamera);
    /* Dusede deler, som 1. etasje når 2. etasje er valgt, kan ikke velges. */
    const treff = strale.intersectObjects(alle().filter((o) => o.visible && o.material.opacity > 0.3), false)[0];
    if (treff) vis(delId(treff.object));
  });

  rot.kilder = { sett, vis, delId, er: () => pa };
}
