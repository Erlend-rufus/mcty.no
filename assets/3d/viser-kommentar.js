/*
 * Kommentarer i 3D-viseren.
 *
 * Tillegg til viser.js. Testeren slår på «Kommenter», trykker på et punkt i modellen
 * og skriver hva som er feil eller uklart. Kommentaren sendes til Netlify Forms sammen
 * med punktet, delen som ble truffet, kameraet og visningen, og en lenke som åpner
 * viseren i samme visning.
 *
 * Skjemaet står i HTML-en (data-viser-kommentar), fordi Netlify finner skjemaer ved å
 * lese statisk HTML ved publisering. Denne filen fyller de skjulte feltene og sender.
 * Sendte kommentarer kan ikke leses tilbake fra Netlify. Egne kommentarer lagres derfor
 * i nettleseren (localStorage) og vises som markører. Ingen sporing.
 *
 * Koblingen til viseren er hendelsen «viser:klar» og objektet rot.viserTillegg.
 */
const STILARK = new URL('./viser-kommentar.css', import.meta.url).href;

const TEKST = {
  modusPa: 'Kommentering er på. Trykk på et punkt i modellen. Med tastatur: flytt siktet med Shift og piltastene, og trykk Enter.',
  modusAv: 'Kommentering er av.',
  ingenTreff: 'Trykket traff ikke modellen. Prøv et annet punkt.',
  markorSatt: 'Markøren er satt. Skriv kommentaren i feltet under modellen.',
  markorFlyttet: 'Markøren er flyttet. Teksten din står fortsatt i feltet.',
  sender: 'Sender kommentaren.',
  sendt: (n) => 'Kommentaren er sendt. Den vises ikke for andre. Markør ' + n + ' viser hvor du kommenterte.',
  feil: 'Kommentaren ble ikke sendt. Teksten står fortsatt i feltet. Kontroller nettforbindelsen og prøv igjen.',
  avbrutt: 'Kommentaren ble forkastet.',
  tom: 'Skriv hva som er feil eller uklart før du sender.',
  fraLenke: (sted) => 'Viser punktet fra lenken: ' + sted + '.',
  lenkeFeil: 'Lenken til punktet kunne ikke leses.',
  viser: (n) => 'Viser kommentar ' + n + '.',
  fjernet: (n) => 'Markør ' + n + ' er fjernet fra denne nettleseren. Kommentaren er allerede sendt.',
  sted: 'Punkt',
  utkast: 'Ny kommentar',
  lenkemarkor: 'Punktet fra lenken',
  vis: 'Vis i modellen',
  fjern: 'Fjern markøren',
  kommentar: 'Kommentar',
  nedtonet: 'vist nedtonet',
  inne: 'interiør',
  ute: 'eksteriør og terreng',
};

const d2 = (v) => (Math.round(v * 100) / 100).toFixed(2);
const xyz = (p) => 'x=' + d2(p.x) + ' y=' + d2(p.y) + ' z=' + d2(p.z);
const kort = (p) => [p.x, p.y, p.z].map(d2).join(',');
const liste = (p) => [p.x, p.y, p.z].map((v) => Math.round(v * 100) / 100);

function lesVektor(s) {
  if (!s) return null;
  const t = s.split(',').map(Number);
  return t.length === 3 && t.every((v) => Number.isFinite(v) && Math.abs(v) < 5000) ? t : null;
}

function lesLenke() {
  const q = new URLSearchParams(window.location.search);
  if (!q.has('punkt')) return null;
  const punkt = lesVektor(q.get('punkt'));
  if (!punkt) return { ugyldig: true };
  return {
    punkt,
    kamera: lesVektor(q.get('kamera')),
    sikte: lesVektor(q.get('sikte')),
    etasje: (q.get('etasje') || '').slice(0, 40),
    rom: (q.get('rom') || '').slice(0, 80),
  };
}

function lagLenke(k) {
  const deler = ['punkt=' + k.punkt.map(d2).join(','), 'kamera=' + k.kamera.map(d2).join(','), 'sikte=' + k.sikte.map(d2).join(',')];
  if (k.etasje) deler.push('etasje=' + encodeURIComponent(k.etasje));
  if (k.rom) deler.push('rom=' + encodeURIComponent(k.rom));
  return window.location.origin + window.location.pathname + '?' + deler.join('&');
}

function init(rot) {
  const blokk = rot.querySelector('[data-viser-kommentar]');
  const skjema = blokk && blokk.querySelector('form');
  if (!blokk || !skjema) return;

  const lenke = lesLenke();
  const koble = (v) => kobleTil(rot, blokk, skjema, v, lenke);
  if (rot.viserTillegg) koble(rot.viserTillegg);
  else rot.addEventListener('viser:klar', (e) => koble(e.detail), { once: true });

  /* En lenke til et punkt åpner modellen uten at besøkende må trykke på startknappen. */
  if (lenke && !lenke.ugyldig) {
    setTimeout(() => {
      const start = rot.querySelector('.viser-start');
      if (start && !start.hidden && !start.disabled && !rot.viserTillegg) start.click();
    }, 0);
  }
}

function kobleTil(rot, blokk, skjema, v, lenke) {
  const { T, kamera, styring, scene, lerret, modell } = v;
  const flate = rot.querySelector('.viser-flate');
  const modus = blokk.querySelector('[data-vk-modus]');
  const status = blokk.querySelector('[data-vk-status]');
  const stedtekst = blokk.querySelector('[data-vk-sted]');
  const avbryt = blokk.querySelector('[data-vk-avbryt]');
  const send = skjema.querySelector('[type="submit"]');
  const egne = blokk.querySelector('[data-vk-egne]');
  const egenliste = blokk.querySelector('[data-vk-liste]');
  const felt = (navn) => skjema.elements[navn];
  const si = (t) => { status.textContent = t; };
  const NOKKEL = 'mcty-kommentarer:' + skjema.getAttribute('name');

  if (!document.querySelector('link[data-vk-stil]')) {
    const l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = STILARK;
    l.dataset.vkStil = '';
    document.head.appendChild(l);
  }

  /* Rom fra modelldataene, til lesbare navn. */
  const romnavn = new Map();
  ((modell.interior && modell.interior.etasjer) || []).forEach((e) => {
    e.rom.forEach((r) => romnavn.set(r.id, r.navn + ', bolig ' + r.bolig + ', ' + e.navn.toLowerCase()));
  });
  const origo = modell.modellorigo;

  /* ---------- Markører: HTML-elementer lagt over lerretet ---------- */
  const lag = document.createElement('div');
  lag.className = 'vk-markorer';
  const sikte = document.createElement('div');
  sikte.className = 'vk-sikte';
  sikte.setAttribute('aria-hidden', 'true');
  flate.append(lag, sikte);

  let sendte = [];
  try { sendte = JSON.parse(window.localStorage.getItem(NOKKEL) || '[]'); } catch (e) { sendte = []; }
  if (!Array.isArray(sendte)) sendte = [];
  sendte = sendte.filter((k) => k && Array.isArray(k.punkt) && k.punkt.length === 3);
  /* Markørelementet (el) lagres ikke. Uten localStorage lever markørene til siden lukkes. */
  const lagre = () => {
    try { window.localStorage.setItem(NOKKEL, JSON.stringify(sendte.map(({ el, ...k }) => k))); } catch (e) { /* se over */ }
  };

  let utkast = null;        /* { punkt, kamera, sikte, etasje, rom, el } */
  let fraLenke = null;      /* { punkt, el } */
  const proj = new T.Vector3();
  const plasser = () => {
    const b = lerret.clientWidth;
    const h = lerret.clientHeight;
    kamera.updateMatrixWorld(); /* kameraet kan være flyttet uten at bildet er tegnet ennå */
    const sett = (m) => {
      if (!m || !m.el) return;
      proj.set(m.punkt[0], m.punkt[1], m.punkt[2]).project(kamera);
      const synlig = proj.z > -1 && proj.z < 1 && Math.abs(proj.x) <= 1 && Math.abs(proj.y) <= 1;
      m.el.hidden = !synlig;
      if (synlig) m.el.style.transform = 'translate(' + ((proj.x + 1) / 2 * b).toFixed(1) + 'px,' + ((1 - proj.y) / 2 * h).toFixed(1) + 'px)';
    };
    sendte.forEach(sett);
    sett(utkast);
    sett(fraLenke);
  };
  styring.addEventListener('change', plasser);
  new ResizeObserver(plasser).observe(flate);

  const markor = (klasse, tekst, navn, somKnapp) => {
    const el = document.createElement(somKnapp ? 'button' : 'div');
    if (somKnapp) el.type = 'button';
    el.className = 'vk-markor ' + klasse;
    const prikk = document.createElement('span');
    prikk.textContent = tekst;
    prikk.setAttribute('aria-hidden', 'true');
    el.appendChild(prikk);
    if (somKnapp) el.setAttribute('aria-label', navn);
    else { el.setAttribute('role', 'img'); el.setAttribute('aria-label', navn); }
    lag.appendChild(el);
    return el;
  };

  /* ---------- Gjenskap en visning (fra lenke eller fra en lagret kommentar) ---------- */
  const gjenskap = (k) => {
    const knapper = rot.querySelectorAll('[data-viser-etasjer] button');
    const i = v.etasjer.findIndex((e) => e.id === k.etasje);
    if (i >= 0 && knapper[i] && v.etasje().id !== k.etasje) knapper[i].click();
    if (k.rom && romnavn.has(k.rom) && v.etasje().inne.length) v.velgRom(k.rom);
    if (k.kamera && k.sikte) {
      styring.dispatchEvent({ type: 'start' }); /* stopper kamerabevegelsen etasjevalget startet */
      if (v.friKamera) v.friKamera(); /* ut av øyehøyde, der kameraet ellers er låst til ett punkt */
      kamera.position.set(k.kamera[0], k.kamera[1], k.kamera[2]);
      styring.target.set(k.sikte[0], k.sikte[1], k.sikte[2]);
      styring.update();
    }
    v.tegn();
    plasser();
  };

  /* ---------- Egne, sendte kommentarer ---------- */
  const visEgne = () => {
    lag.querySelectorAll('.vk-markor--sendt').forEach((el) => el.remove());
    egenliste.textContent = '';
    sendte.forEach((k, i) => {
      const n = i + 1;
      k.el = markor('vk-markor--sendt', String(n), TEKST.kommentar + ' ' + n + ': ' + k.tekst, true);
      const li = document.createElement('li');
      li.tabIndex = -1;
      const hode = document.createElement('p');
      hode.className = 'vk-liste-sted';
      hode.textContent = (k.sted || TEKST.sted) + (k.tid ? ' · ' + new Date(k.tid).toLocaleDateString('nb-NO') : '');
      const tekst = document.createElement('p');
      tekst.className = 'vk-liste-tekst';
      tekst.textContent = k.tekst;
      const knapper = document.createElement('div');
      knapper.className = 'vk-knapper';
      const vis = document.createElement('button');
      vis.type = 'button';
      vis.className = 'viser-valg';
      vis.textContent = TEKST.vis;
      vis.setAttribute('aria-label', TEKST.vis + ', ' + TEKST.kommentar.toLowerCase() + ' ' + n);
      vis.addEventListener('click', () => { gjenskap(k); si(TEKST.viser(n)); flate.scrollIntoView({ block: 'nearest' }); });
      const fjern = document.createElement('button');
      fjern.type = 'button';
      fjern.className = 'viser-valg';
      fjern.textContent = TEKST.fjern;
      fjern.setAttribute('aria-label', TEKST.fjern + ', ' + TEKST.kommentar.toLowerCase() + ' ' + n);
      fjern.addEventListener('click', () => {
        sendte.splice(i, 1);
        lagre();
        visEgne();
        si(TEKST.fjernet(n));
        modus.focus();
      });
      knapper.append(vis, fjern);
      li.append(hode, tekst, knapper);
      egenliste.appendChild(li);
      k.el.addEventListener('click', () => {
        egenliste.querySelectorAll('li').forEach((x) => x.classList.toggle('vk-valgt', x === li));
        si(TEKST.kommentar + ' ' + n + ': ' + k.tekst);
        li.focus({ preventScroll: true });
        li.scrollIntoView({ block: 'nearest' });
      });
    });
    egne.hidden = sendte.length === 0;
    plasser();
  };

  /* ---------- Treff i modellen ---------- */
  const stråle = new T.Raycaster();
  const ned = new T.Raycaster();
  const peker = new T.Vector2();
  const nedtonet = (o) => o.material !== o.userData.eget && o.material.transparent && o.material.opacity < 0.3;
  const treffVed = (cx, cy) => {
    const r = lerret.getBoundingClientRect();
    peker.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
    stråle.setFromCamera(peker, kamera);
    const synlige = [];
    scene.traverseVisible((o) => { if (o.isMesh) synlige.push(o); });
    const alle = stråle.intersectObjects(synlige, false);
    return alle.find((t) => !nedtonet(t.object)) || alle[0] || null;
  };
  const romVed = (treff) => {
    if (treff.object.userData.rom) return treff.object.userData.rom;
    if (!v.etasje().inne.length) return '';
    const gulv = v.inne.filter((o) => o.userData.rom && o.visible);
    if (!gulv.length) return '';
    /* Loddrett ned fra punktet. Under en vegg ligger det ikke noe romgulv, så det prøves
       også 0,25 m til siden, først mot kameraet. */
    const mot = new T.Vector3(-stråle.ray.direction.x, 0, -stråle.ray.direction.z);
    if (mot.lengthSq() < 1e-6) mot.set(1, 0, 0);
    mot.normalize().multiplyScalar(0.25);
    const sider = [[0, 0], [mot.x, mot.z], [-mot.z, mot.x], [mot.z, -mot.x], [-mot.x, -mot.z]];
    ned.far = 3.5;
    for (const [dx, dz] of sider) {
      ned.set(new T.Vector3(treff.point.x + dx, treff.point.y + 0.05, treff.point.z + dz), new T.Vector3(0, -1, 0));
      const t = ned.intersectObjects(gulv, false)[0];
      if (t) return t.object.userData.rom;
    }
    return '';
  };

  const visninger = () => {
    const ut = [];
    rot.querySelectorAll('.viser-kontroller .viser-gruppe').forEach((g) => {
      const navn = g.querySelector('.viser-navn');
      const valgt = [...g.querySelectorAll('button[aria-pressed="true"]')].map((b) => b.textContent.trim());
      if (navn && valgt.length) ut.push(navn.textContent.trim() + ': ' + valgt.join(', '));
    });
    if (rot.viser360 && rot.viser360.aktiv()) ut.push('360-bilde: ' + rot.viser360.aktiv().navn); /* se viser-360.js */
    ut.push('etasje-id: ' + v.etasje().id);
    if (v.rom()) ut.push('valgt rom: ' + v.rom());
    return ut.join('; ');
  };

  const fyllFelt = (treff) => {
    const p = treff.point;
    const o = treff.object;
    const romId = romVed(treff);
    const erInne = v.inne.includes(o);
    const retning = new T.Vector3().subVectors(styring.target, kamera.position).normalize();
    const kompass = (Math.atan2(retning.x, -retning.z) * 180 / Math.PI + 360) % 360;
    const helning = Math.asin(Math.max(-1, Math.min(1, -retning.y))) * 180 / Math.PI;
    const k = {
      punkt: liste(p),
      kamera: liste(kamera.position),
      sikte: liste(styring.target),
      etasje: v.etasje().id,
      rom: v.rom() || '',
    };
    felt('punkt').value = xyz(p);
    felt('punkt_utm').value = 'øst=' + d2(origo.utm[0] + p.x) + ' nord=' + d2(origo.utm[1] - p.z) + ' kote=' + d2(origo.kote + p.y);
    felt('del').value = (o.name || '(uten navn)') + ' [' + (erInne ? TEKST.inne : TEKST.ute) + (nedtonet(o) ? ', ' + TEKST.nedtonet : '') + ']';
    felt('rom').value = romId ? romId + ' (' + (romnavn.get(romId) || '') + ')' : '';
    felt('kamera').value = xyz(kamera.position);
    felt('kamera_mal').value = xyz(styring.target);
    felt('kamera_retning').value = 'kompass ' + Math.round(kompass) + ' grader, ' + Math.round(helning) + ' grader ned, '
      + d2(kamera.position.distanceTo(p)) + ' m til punktet, synsvinkel ' + kamera.fov + ' grader';
    felt('side').value = window.location.pathname;
    felt('visning').value = visninger();
    felt('skjerm').value = 'vindu ' + window.innerWidth + 'x' + window.innerHeight + ', modellflate ' + lerret.clientWidth + 'x' + lerret.clientHeight
      + ', pikseltetthet ' + (window.devicePixelRatio || 1) + ', berøring ' + (navigator.maxTouchPoints > 0 ? 'ja' : 'nei');
    felt('lenke').value = lagLenke(k);
    k.sted = (romId && romnavn.get(romId) ? romnavn.get(romId) + ' · ' : '') + (o.userData.objekt || o.name || TEKST.sted);
    return k;
  };

  const settUtkast = (treff, fokus) => {
    if (!treff) { si(TEKST.ingenTreff); return; }
    const hadde = !!utkast;
    const k = fyllFelt(treff);
    if (utkast) utkast.el.remove();
    utkast = k;
    utkast.el = markor('vk-markor--utkast', '', TEKST.utkast, false);
    stedtekst.textContent = TEKST.sted + ': ' + k.sted + '. ' + felt('punkt').value + ' m.';
    skjema.hidden = false;
    plasser();
    si(hadde ? TEKST.markorFlyttet : TEKST.markorSatt);
    if (fokus) {
      felt('kommentar').focus({ preventScroll: true });
      skjema.scrollIntoView({ block: 'nearest', behavior: 'auto' });
    }
  };
  const lukkUtkast = () => {
    if (utkast) utkast.el.remove();
    utkast = null;
    skjema.hidden = true;
  };

  /* ---------- Modus ---------- */
  let aktiv = false;
  const settModus = (pa) => {
    aktiv = pa;
    modus.setAttribute('aria-pressed', String(pa));
    rot.classList.toggle('viser--kommenterer', pa);
    si(pa ? TEKST.modusPa : TEKST.modusAv);
  };
  modus.addEventListener('click', () => settModus(!aktiv));

  /* Et trykk uten drag setter markøren. Drag, rotering og to fingre gjør det ikke. */
  let start = null;
  let pekere = 0;
  let flere = false;
  lerret.addEventListener('pointerdown', (e) => {
    pekere += 1;
    if (pekere > 1) { flere = true; return; }
    flere = false;
    start = { x: e.clientX, y: e.clientY, knapp: e.button };
  });
  const slipp = () => { pekere = Math.max(0, pekere - 1); };
  lerret.addEventListener('pointercancel', () => { slipp(); start = null; });
  lerret.addEventListener('pointerup', (e) => {
    slipp();
    const s = start;
    if (pekere === 0) start = null;
    if (!aktiv || !s || flere || s.knapp !== 0 || e.button !== 0) return;
    if (Math.hypot(e.clientX - s.x, e.clientY - s.y) > 6) return;
    settUtkast(treffVed(e.clientX, e.clientY), true);
  });

  /* Tastatur: Shift og piltaster flytter siktet, Enter eller mellomrom setter markøren. */
  const sted = { x: 50, y: 50 };
  const flyttSikte = () => { sikte.style.left = sted.x + '%'; sikte.style.top = sted.y + '%'; };
  flyttSikte();
  flate.addEventListener('keydown', (e) => {
    if (!aktiv || e.target !== lerret) return;
    const piler = { ArrowLeft: [-4, 0], ArrowRight: [4, 0], ArrowUp: [0, -4], ArrowDown: [0, 4] };
    if (e.shiftKey && piler[e.key]) {
      sted.x = Math.min(98, Math.max(2, sted.x + piler[e.key][0]));
      sted.y = Math.min(98, Math.max(2, sted.y + piler[e.key][1]));
      flyttSikte();
    } else if (e.key === 'Enter' || e.key === ' ') {
      const r = lerret.getBoundingClientRect();
      settUtkast(treffVed(r.left + r.width * sted.x / 100, r.top + r.height * sted.y / 100), true);
    } else if (e.key === 'Escape') {
      settModus(false);
    } else return;
    e.preventDefault();
    e.stopPropagation();
  }, true);

  /* ---------- Innsending ---------- */
  let opptatt = false;
  avbryt.addEventListener('click', () => {
    if (opptatt) return;
    felt('kommentar').value = '';
    lukkUtkast();
    si(TEKST.avbrutt);
    lerret.focus({ preventScroll: true });
  });
  skjema.addEventListener('submit', (e) => {
    e.preventDefault();
    if (opptatt || !utkast) return;
    const tekst = felt('kommentar').value.trim();
    if (!tekst) { si(TEKST.tom); felt('kommentar').focus(); return; }
    opptatt = true;
    send.disabled = true;
    si(TEKST.sender);
    const kropp = new URLSearchParams(new FormData(skjema)).toString();
    const stopp = new AbortController();
    const klokke = setTimeout(() => stopp.abort(), 20000);
    fetch(window.location.pathname, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: kropp,
      signal: stopp.signal,
    }).then((r) => {
      if (!r.ok) throw new Error('Svar ' + r.status);
      const { el, ...k } = utkast;
      el.remove();
      utkast = null;
      sendte.push({ ...k, tekst, tid: new Date().toISOString(), side: window.location.pathname, lenke: felt('lenke').value });
      lagre();
      felt('kommentar').value = '';
      skjema.hidden = true;
      visEgne();
      si(TEKST.sendt(sendte.length));
      lerret.focus({ preventScroll: true });
    }).catch(() => {
      si(TEKST.feil);
      felt('kommentar').focus({ preventScroll: true });
    }).finally(() => {
      clearTimeout(klokke);
      opptatt = false;
      send.disabled = false;
    });
  });

  /* ---------- Oppstart ---------- */
  blokk.hidden = false;
  visEgne();
  if (lenke && lenke.ugyldig) si(TEKST.lenkeFeil);
  else if (lenke) {
    fraLenke = { punkt: lenke.punkt, el: markor('vk-markor--lenke', '', TEKST.lenkemarkor, false) };
    gjenskap(lenke);
    si(TEKST.fraLenke(lenke.punkt.map(d2).join(', ')));
    rot.scrollIntoView({ block: 'start' });
  }
}

document.querySelectorAll('[data-viser]').forEach(init);
