/*
 * 360-bilder i MCTY 3D-viser.
 *
 * Tillegg til viser.js. Besøkende velger et ståsted og ser seg rundt i et 360-bilde som
 * er rendret på forhånd fra samme modell som 3D-visningen. Bildet ligger på et eget
 * lerret over 3D-lerretet. 3D-kameraet følger blikket hele tiden, så overgangen inn og
 * ut skjer i samme retning, og kommentarmarkørene (viser-kommentar.js) havner riktig.
 *
 * Prosjektuavhengig, som viseren. Ståstedene leses fra modelldataene:
 *  - utsiktspunktene i øyehøyde (viser.utsiktspunkt med oyehoyde),
 *  - viser.panorama.ute: punkter ute, med UTM, kote og startretning,
 *  - viser.panorama.manifest: adressen til manifestet med bildefilene,
 *  - viser.panorama.inne og viser.panorama.omvisning: omvisningen inne (fase H), med
 *    punktliste og klikkbare markører mot naborommene. Se docs/3d-geitevikja/FASE-H.md.
 *
 * Ingenting under manifestet lastes før besøkende velger et ståsted. Da hentes
 * manifestet, så en liten forhåndsvisning, og til slutt bildet i full oppløsning.
 * Tegningen er ren WebGL på en kule sett innenfra, uten avhengighet til three-pakken.
 *
 * Kobles til fra viser.js med ett kall. Se docs/3d-geitevikja/FASE-D-360.md.
 */
import { utmTilGeo } from './viser-sol.js';

const STILARK = new URL('./viser-360.css', import.meta.url).href;

const SYNSFELT = 65;        /* loddrett synsfelt når bildet åpnes, grader */
const SYNSFELT_MIN = 35;    /* mest zoom inn */
const SYNSFELT_MAKS = 90;   /* mest zoom ut */
const HELNING_MAKS = 85;    /* hvor langt opp og ned en kan se */
const TASTESTEG = 7.5;      /* grader per tastetrykk, som i viseren */
const OVERGANG = 450;       /* millisekunder for overgangen mellom 3D og 360 */
const NAER = 0.25;          /* meter: så nær ståstedet regnes 3D-kameraet som framme */
const LITEN_SKJERM = 600;   /* korteste skjermkant i CSS-piksler som regnes som mobil */
const DETALJ_TERSKEL = 1.15; /* detaljnivået hentes når skjermen viser så mange ganger flere piksler enn bildet har */

const TEKST = {
  gruppe: '360-bilder',
  velg: 'Velg ståsted',
  ute: 'Ute',
  tilbake: 'Tilbake til 3D-modellen',
  om: 'Illustrasjon. 360-bildene er rendret fra målte data og tegninger, med samme modell som 3D-visningen. '
    + 'Vegetasjon, materialer, møbler og lys er illustrert og kan avvike fra det ferdige prosjektet. Utsikten kan være en annen i dag. '
    + 'Dra i bildet for å se deg rundt. Med tastatur: piltastene dreier blikket, pluss og minus zoomer, '
    + 'Home gir startretningen, og Esc går tilbake til 3D-modellen.',
  merke: 'Illustrasjon. Rendret fra målte data og tegninger.',
  testmerke: 'Illustrasjon. Foreløpig testbilde i lav kvalitet.',
  laster: 'Laster 360-bildet.',
  klar: (navn, retning) => '360-bilde: ' + navn + '. ' + retning + '. Dra i bildet, eller bruk piltastene, for å se deg rundt.',
  lukket: 'Du er tilbake i 3D-modellen.',
  feil: '360-bildet kunne ikke lastes. 3D-modellen vises i stedet.',
  mangler: '360-bildet fra dette ståstedet er ikke laget ennå.',
  utenWebgl: 'Nettleseren din kan ikke vise 360-bildet. 3D-modellen vises i stedet.',
  tapt: '360-bildet måtte lukkes fordi grafikkminnet ble frigitt. Velg ståstedet på nytt for å åpne det igjen.',
  tilbud: 'Se 360-bilde herfra',
  omvisning: 'Omvisning i 360-bilder',
  omvisningOm: 'Illustrasjon. Gå gjennom boligene i bilder rendret fra tegningene. '
    + 'Velg et punkt i listen, eller trykk på markørene i bildet for å gå videre til neste rom. '
    + 'Med tastatur: Tab går til markørene, Enter går dit.',
  punkter: (n) => n + (n === 1 ? ' punkt' : ' punkter'),
  omvisningStart: 'Start omvisningen',
  tilNabo: (navn) => 'Gå til ' + navn,
  naboer: 'Gå videre',
  zoomInn: 'Zoom inn',
  zoomUt: 'Zoom ut',
  gyro: 'Styr med bevegelse',
  gyroPa: 'Bildet følger nå bevegelsene til telefonen eller nettbrettet.',
  gyroAv: 'Bevegelsesstyring er av.',
  gyroNei: 'Bevegelsesstyring ble ikke tillatt. Dra i bildet i stedet.',
  gyroIngen: 'Enheten sender ikke bevegelsesdata. Dra i bildet i stedet.',
  serMot: 'Ser mot',
  himmelretning: ['nord', 'nordøst', 'øst', 'sørøst', 'sør', 'sørvest', 'vest', 'nordvest'],
  skarpere: 'Laster full oppløsning',
  bilde: 'Bilde',
  lerret: (navn) => '360-bilde, illustrasjon: ' + navn + '. Piltastene dreier blikket, pluss og minus zoomer, '
    + 'Home gir startretningen, Esc går tilbake til 3D-modellen.',
};

const RAD = Math.PI / 180;
const klem = (v, a, b) => Math.min(Math.max(v, a), b);
const mykt = (t) => t * t * (3 - 2 * t);
/* Korteste vei fra a til b i grader, mellom -180 og 180. */
const vinkel = (a, b) => ((((b - a) % 360) + 540) % 360) - 180;

function el(navn, attributter, forelder) {
  const e = document.createElement(navn);
  Object.entries(attributter || {}).forEach(([k, v]) => {
    if (k === 'text') e.textContent = v;
    else e.setAttribute(k, v);
  });
  if (forelder) forelder.appendChild(e);
  return e;
}

/*
 * Tegneren: en kule sett innenfra, med 360-bildet som tekstur. Bildet er ekvirektangulært:
 * kolonnen midt i bildet er kompassretningen «midt», retningen øker mot høyre, øverste rad
 * er rett opp. To lag kan tegnes oppå hverandre, så byttet fra forhåndsvisning til full
 * oppløsning, og fra ett ståsted til et annet, skjer som en myk overgang.
 */
function lagTegner(lerret) {
  const gl = lerret.getContext('webgl', { alpha: false, antialias: false, depth: false, stencil: false });
  if (!gl) return null;
  const skygge = (type, kode) => {
    const s = gl.createShader(type);
    gl.shaderSource(s, kode);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const program = gl.createProgram();
  /* w er avstanden framover. Punkter bak kameraet klippes bort av seg selv. */
  gl.attachShader(program, skygge(gl.VERTEX_SHADER,
    'attribute vec3 p; attribute vec2 t; uniform mat3 m; uniform vec2 s; varying vec2 uv;'
    + 'void main() { vec3 q = m * p; uv = t; gl_Position = vec4(q.x * s.x, q.y * s.y, 0.0, q.z); }'));
  /* Teksturkoordinatene må ha full presisjon, ellers blir et 4096 piksler bredt bilde kornete på mobil. */
  gl.attachShader(program, skygge(gl.FRAGMENT_SHADER,
    '#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n'
    + 'varying vec2 uv; uniform sampler2D bilde; uniform float alfa;'
    + 'void main() { gl_FragColor = vec4(texture2D(bilde, uv).rgb, alfa); }'));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);

  /* Kula. Radene nærmest polene er lagt tett inntil, så sammentrekningen der ikke synes. */
  const KOL = 128;
  const rader = [0, 0.001];
  for (let j = 1; j < 64; j += 1) rader.push(j / 64);
  rader.push(0.999, 1);
  const punkter = [];
  const flater = [];
  rader.forEach((v) => {
    for (let i = 0; i <= KOL; i += 1) {
      const u = i / KOL;
      const l = (u - 0.5) * 2 * Math.PI;
      const f = (0.5 - v) * Math.PI;
      punkter.push(Math.sin(l) * Math.cos(f), Math.sin(f), -Math.cos(l) * Math.cos(f), u, v);
    }
  });
  for (let j = 0; j < rader.length - 1; j += 1) {
    for (let i = 0; i < KOL; i += 1) {
      const a = j * (KOL + 1) + i;
      const b = a + KOL + 1;
      flater.push(a, b, a + 1, a + 1, b, b + 1);
    }
  }
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(punkter), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(flater), gl.STATIC_DRAW);
  const ap = gl.getAttribLocation(program, 'p');
  const at = gl.getAttribLocation(program, 't');
  gl.enableVertexAttribArray(ap);
  gl.enableVertexAttribArray(at);
  gl.vertexAttribPointer(ap, 3, gl.FLOAT, false, 20, 0);
  gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 20, 12);
  const um = gl.getUniformLocation(program, 'm');
  const us = gl.getUniformLocation(program, 's');
  const ua = gl.getUniformLocation(program, 'alfa');
  gl.disable(gl.DEPTH_TEST);
  gl.disable(gl.CULL_FACE);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.clearColor(0.043, 0.039, 0.035, 1);
  const skarp = gl.getExtension('EXT_texture_filter_anisotropic');
  const m = new Float32Array(9);
  /* Gjentakelse og filtrering for teksturen som er bundet. */
  const innstill = (b, h) => {
    /* Bildene er 2:1 med sider i toerpotenser, så de kan gjentas vannrett også i WebGL 1. */
    const toer = (n) => (n & (n - 1)) === 0;
    const hel = toer(b) && toer(h);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, hel ? gl.REPEAT : gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    if (hel) {
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      if (skarp) gl.texParameterf(gl.TEXTURE_2D, skarp.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(skarp.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
    } else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  };

  return {
    gl,
    storst: gl.getParameter(gl.MAX_TEXTURE_SIZE),
    tekstur(bilde) {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, bilde);
      innstill(bilde.naturalWidth || bilde.width, bilde.naturalHeight || bilde.height);
      return t;
    },
    /* Et bilde som kommer i fliser: teksturen lages tom, flisene legges inn én og én, og ferdig() gjør den klar. */
    tomTekstur(b, h) {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, b, h, 0, gl.RGB, gl.UNSIGNED_BYTE, null);
      return t;
    },
    flis(t, bilde, x, y) {
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, x, y, gl.RGB, gl.UNSIGNED_BYTE, bilde);
    },
    ferdig(t, b, h) {
      gl.bindTexture(gl.TEXTURE_2D, t);
      innstill(b, h);
    },
    slett(t) { if (t) gl.deleteTexture(t); },
    storrelse(b, h) {
      if (lerret.width !== b || lerret.height !== h) { lerret.width = b; lerret.height = h; }
      gl.viewport(0, 0, b, h);
    },
    /*
     * lag: [{ tekstur, midt, alfa, dreining, vipp }], tegnet i rekkefølge. Retning og helning
     * i grader. Dreining og vipp legges til for det ene laget, så et bilde som tones ut kan
     * bli stående i den retningen det ble sett i.
     */
    tegn(lag, retning, helning, synsfelt) {
      gl.clear(gl.COLOR_BUFFER_BIT);
      const f = 1 / Math.tan((synsfelt * RAD) / 2);
      gl.uniform2f(us, f * (lerret.height / lerret.width), f);
      lag.forEach((l, i) => {
        if (!l.tekstur || l.alfa <= 0) return;
        const sp = Math.sin((helning + (l.vipp || 0)) * RAD);
        const cp = Math.cos((helning + (l.vipp || 0)) * RAD);
        const y = (retning + (l.dreining || 0) - l.midt) * RAD;
        const sy = Math.sin(y);
        const cy = Math.cos(y);
        /* Radene er høyre, opp og fram for kameraet. Matrisen sendes kolonnevis. */
        m[0] = cy; m[1] = -sy * sp; m[2] = sy * cp;
        m[3] = 0; m[4] = cp; m[5] = sp;
        m[6] = sy; m[7] = cy * sp; m[8] = -cy * cp;
        gl.uniformMatrix3fv(um, false, m);
        if (i === 0 || l.alfa >= 1) gl.disable(gl.BLEND); else gl.enable(gl.BLEND);
        gl.uniform1f(ua, i === 0 ? 1 : l.alfa);
        gl.bindTexture(gl.TEXTURE_2D, l.tekstur);
        gl.drawElements(gl.TRIANGLES, flater.length, gl.UNSIGNED_SHORT, 0);
      });
    },
  };
}

function hentBilde(adresse) {
  const bilde = new Image();
  bilde.decoding = 'async';
  const lofte = new Promise((ok, feil) => {
    bilde.onload = () => ok(bilde);
    bilde.onerror = () => feil(new Error('Bildet kunne ikke lastes: ' + adresse));
  });
  bilde.src = adresse;
  return { bilde, lofte, avbryt: () => { bilde.onload = null; bilde.onerror = null; bilde.src = ''; } };
}

export function koble(v) {
  const { T, rot, modell, kamera, styring, renderer, scene, lerret } = v;
  const oppsett = modell.viser && modell.viser.panorama;
  const kontroller = rot.querySelector('.viser-kontroller');
  const flate = rot.querySelector('.viser-flate');
  const status = rot.querySelector('.viser-status');
  if (!oppsett || !oppsett.manifest || !kontroller || !flate || rot.viser360) return null;
  const si = (t) => { if (status) status.textContent = t; };
  const roligSpor = window.matchMedia('(prefers-reduced-motion: reduce)');
  const rolig = () => roligSpor.matches;
  const origo = modell.modellorigo;
  const husnavn = modell.viser.bygg_navn || {};
  let konvergens = 0;
  try { konvergens = utmTilGeo(origo.utm[0], origo.utm[1], origo.utm_sone || 32).konvergens; } catch (e) { /* kompasset viser da rutenettets nord */ }

  if (!document.querySelector('link[data-v360-stil]')) {
    el('link', { rel: 'stylesheet', href: STILARK, 'data-v360-stil': '' }, document.head);
  }

  /* ---------- Ståstedene ---------- */
  const steder = [];
  modell.viser.utsiktspunkt.filter((u) => u.oyehoyde && u.type === 'bygg').forEach((u) => {
    const hus = husnavn[u.bygg] || u.bygg;
    steder.push({ id: u.id, valg: u.navn, navn: hus + ', ' + u.navn.charAt(0).toLowerCase() + u.navn.slice(1), gruppe: hus, punkt: u, oye: true });
  });
  /* Omvisningen inne: punkter uten eget utsiktspunkt i 3D-visningen. De står ikke i listen
     over 360-bilder, bare i omvisningen, men 3D-kameraet går til dem i øyehøyde som ellers. */
  (oppsett.inne || []).forEach((u) => {
    const hus = husnavn[u.bygg] || u.bygg;
    const punkt = { id: u.id, navn: u.navn, type: 'bygg', bygg: u.bygg, oyehoyde: true, synsfelt_grader: SYNSFELT,
      interior: [u.etasje, 'trapp'], lokal_mm: u.lokal_mm, ser_mot_lokal_mm: u.ser_mot_lokal_mm };
    steder.push({ id: u.id, valg: u.navn, navn: hus + ', ' + u.navn.charAt(0).toLowerCase() + u.navn.slice(1), gruppe: hus, punkt, oye: true, bareOmvisning: true });
  });
  (oppsett.ute || []).forEach((u) => {
    const punkt = u.utsiktspunkt ? modell.viser.utsiktspunkt.find((q) => q.id === u.utsiktspunkt) : null;
    steder.push({ id: u.id, valg: u.navn, navn: u.navn, gruppe: TEKST.ute, punkt: punkt || null, oye: false, ute: u });
  });
  if (!steder.length) return null;

  /* ---------- Grensesnittet ---------- */
  const nr = Math.random().toString(36).slice(2, 7);
  const gruppe = el('div', { class: 'viser-gruppe viser-360' });
  el('label', { class: 'viser-navn', for: 'v360-valg-' + nr, text: TEKST.gruppe }, gruppe);
  const rad = el('div', { class: 'viser-knapper' }, gruppe);
  const velger = el('select', { class: 'viser-velger', id: 'v360-valg-' + nr, 'aria-describedby': 'v360-om-' + nr }, rad);
  velger.add(new Option(TEKST.velg, ''));
  [...new Set(steder.map((s) => s.gruppe))].forEach((g) => {
    const og = el('optgroup', { label: g }, velger);
    steder.filter((s) => s.gruppe === g).forEach((s) => { s.valgEl = new Option(s.valg, s.id); if (!s.bareOmvisning) og.appendChild(s.valgEl); });
  });
  const utknapp = el('button', { type: 'button', class: 'viser-valg', text: TEKST.tilbake, hidden: '' }, rad);
  el('p', { class: 'viser-note', id: 'v360-om-' + nr, text: TEKST.om }, gruppe);
  /* Gruppen står sist blant valgene, foran «Mål og planløsning» og hjelpeteksten, uansett hvilken fil
     som ble ferdig lastet først. Omvisningen står først. */
  const sist = () => {
    const etter = kontroller.querySelector(':scope > .viser-inne') || kontroller.querySelector(':scope > .viser-hjelp');
    if (gruppe.parentNode !== kontroller || gruppe.nextElementSibling !== etter) kontroller.insertBefore(gruppe, etter);
    if (omv && kontroller.firstElementChild !== omv) kontroller.insertBefore(omv, kontroller.firstElementChild);
  };
  /* Omvisningen: punktliste per bolig, øverst blant valgene. */
  const tur = oppsett.omvisning || null;
  const naboerAv = (id) => ((tur && tur.naboer && tur.naboer[id]) || []).filter((n) => steder.some((s) => s.id === n));
  let omv = null;
  const turknapper = new Map();
  let omvdeler = [];
  let sistMerket = null;
  const omvSmal = window.matchMedia('(max-width: 700px)');
  if (tur && Array.isArray(tur.deler)) {
    omv = el('div', { class: 'viser-gruppe v360-omvisning', role: 'group', 'aria-labelledby': 'v360-omv-' + nr });
    el('h3', { class: 'viser-navn', id: 'v360-omv-' + nr, text: TEKST.omvisning }, omv);
    const forstePunkt = tur.deler[0] && tur.deler[0].punkter[0];
    const startknapp = el('button', { type: 'button', class: 'viser-valg v360-omv-start', text: TEKST.omvisningStart }, omv);
    startknapp.addEventListener('click', () => { if (forstePunkt) apne(forstePunkt).then((ok) => { if (ok) lerret.focus({ preventScroll: true }); }); });
    const deler = el('div', { class: 'v360-omv-deler' }, omv);
    omvdeler = [];
    tur.deler.forEach((d, i) => {
      /* Fase K: hver bolig kan legges sammen, så listen ikke blir over 1000 px høy på mobil. */
      const del = el('details', { class: 'v360-omv-del' }, deler);
      const tittel = el('summary', { class: 'v360-omv-tittel', id: 'v360-omv-' + nr + '-' + i }, del);
      el('span', { text: d.navn }, tittel);
      el('span', { class: 'v360-omv-antall', text: TEKST.punkter(d.punkter.filter((id) => steder.some((q) => q.id === id)).length) }, tittel);
      omvdeler.push(del);
      const liste = el('ol', { class: 'v360-omv-liste', 'aria-labelledby': 'v360-omv-' + nr + '-' + i }, del);
      d.punkter.forEach((id) => {
        const s = steder.find((q) => q.id === id);
        if (!s) return;
        const li = el('li', {}, liste);
        const k = el('button', { type: 'button', class: 'viser-valg', text: s.valg.replace(/^Bolig [A-Z], /, '').replace(/^fra /, ''), 'data-sted': id }, li);
        k.setAttribute('aria-label', s.navn);
        k.addEventListener('click', () => apne(id).then((ok) => { if (ok) lerret.focus({ preventScroll: true }); }));
        turknapper.set(id, k);
      });
    });
    el('p', { class: 'viser-note', text: TEKST.omvisningOm }, omv);
    /* På bred skjerm er alle boligene åpne. På smal skjerm bare den første, til et punkt åpnes. */
    omvdeler.forEach((d, i) => { d.open = !omvSmal.matches || i === 0; });
  }
  sist();
  new MutationObserver(sist).observe(kontroller, { childList: true });

  /* I bildet: eget lerret rett over 3D-lerretet, under markører og knapper. Lerretet står bare
     i siden mens et 360-bilde vises, så viseren ellers har ett lerret som før. */
  let pano = el('canvas', { class: 'v360-lerret', 'aria-hidden': 'true', hidden: '' });
  const topp = el('div', { class: 'v360-topp', hidden: '' }, flate);
  const stedboks = el('div', { class: 'v360-boks' }, topp);
  const stedtekst = el('p', { class: 'v360-sted' }, stedboks);
  const retningstekst = el('p', { class: 'v360-retning', 'aria-hidden': 'true' }, stedboks);
  const lukkeknapp = el('button', { type: 'button', class: 'viser-valg', text: TEKST.tilbake }, topp);
  const fot = el('div', { class: 'v360-fot', hidden: '' }, flate);
  const tekster = el('div', { class: 'v360-tekst' }, fot);
  const nivatekst = el('p', { class: 'v360-niva', 'aria-hidden': 'true', text: TEKST.skarpere, hidden: '' }, tekster);
  const merke = el('p', { class: 'v360-merke', text: TEKST.merke }, tekster);
  const verktoy = el('div', { class: 'v360-verktoy', role: 'group', 'aria-label': TEKST.bilde }, fot);
  const harGyro = 'DeviceOrientationEvent' in window && window.matchMedia('(pointer: coarse)').matches;
  const gyroknapp = harGyro ? el('button', { type: 'button', class: 'viser-valg v360-gyro', 'aria-pressed': 'false', text: TEKST.gyro }, verktoy) : null;
  const utzoom = el('button', { type: 'button', class: 'viser-valg v360-zoom', 'aria-label': TEKST.zoomUt, text: '−' }, verktoy);
  const innzoom = el('button', { type: 'button', class: 'viser-valg v360-zoom', 'aria-label': TEKST.zoomInn, text: '+' }, verktoy);
  const tilbud = el('button', { type: 'button', class: 'viser-valg v360-tilbud', text: TEKST.tilbud, hidden: '' }, flate);
  const lastetekst = el('p', { class: 'v360-laster', text: TEKST.laster, 'aria-hidden': 'true', hidden: '' }, flate);
  const naboflate = el('div', { class: 'v360-naboer', role: 'group', 'aria-label': TEKST.naboer, hidden: '' }, flate);
  let naboer = [];          /* { s, knapp, mal: Vector3 } for markørene i bildet som vises */

  /* ---------- Tilstand ---------- */
  let tilstand = 'av';       /* av, inn (laster og går over), pa, ut (går tilbake) */
  let aktiv = null;          /* ståstedet som vises */
  let post = null;           /* manifestets opplysninger om bildet som vises */
  let forsok = 0;            /* teller som gjør gamle, avbrutte forsøk ugyldige */
  let venter = false;        /* et bilde er valgt, men vises ikke ennå */
  let tegner = null;
  let manifest = null;
  let lag = [];              /* teksturlagene som tegnes: det gamle nederst, det nye over */
  let nedlasting = null;     /* bildet som lastes nå */
  let nivaNa = 0;            /* bredden på bildet som vises */
  let ventOppgradering = false;
  const blikk = { retning: 0, helning: 0, synsfelt: SYNSFELT };   /* det som tegnes */
  const mal = { retning: 0, helning: 0, synsfelt: SYNSFELT };     /* dit blikket er på vei */
  const fart = { retning: 0, helning: 0 };                         /* grader per sekund etter et drag */
  let overgang = null;       /* { type, t0, varighet, fra, til, ferdig } */
  let ramme = 0;
  let forrige = 0;
  let sektor = -1;           /* himmelretningen som står i bildet */
  let meldt = -1;            /* himmelretningen som sist ble lest opp */
  let lagret = null;         /* det som settes tilbake når bildet lukkes */
  let dekker = false;        /* 360-bildet dekker 3D-bildet, som da ikke trenger å tegnes */
  let ekteTegning = null;    /* viserens egen tegnefunksjon mens 360-bildet er åpent */
  let egenTegning = null;
  const p3 = new T.Vector3();      /* ståstedet i viserens koordinater */
  const d3 = new T.Vector3();
  const sikte = new T.Vector3();
  const prove3 = new T.Vector3();  /* et ståsted som vurderes, før bildet derfra vises */
  const boks = new T.Box3();
  v.deler.forEach((o) => { if (o.userData.objekt !== 'omgivelser') boks.expandByObject(o); });
  boks.expandByScalar(3.5);
  const fri = ['minDistance', 'maxDistance', 'minPolarAngle', 'maxPolarAngle', 'enablePan', 'enableZoom', 'rotateSpeed']
    .reduce((o, k) => { o[k] = styring[k]; return o; }, {});

  const retningsvektor = (retning, helning, ut) => {
    const c = Math.cos(helning * RAD);
    return ut.set(Math.sin(retning * RAD) * c, Math.sin(helning * RAD), -Math.cos(retning * RAD) * c);
  };
  const kamerablikk = () => {
    kamera.getWorldDirection(d3);
    return { retning: Math.atan2(d3.x, -d3.z) / RAD, helning: Math.asin(klem(d3.y, -1, 1)) / RAD };
  };
  /* Ståstedet i viserens koordinater: x øst, y opp, z sør, fra modellorigo. */
  const sted3 = (b, ut) => ut.set(b.pos[0], b.pos[2] - origo.kote, -b.pos[1]);

  /* 3D-kameraet følger blikket, så markører, kommentarpunkt og overgangen stemmer. */
  const synk = () => {
    retningsvektor(blikk.retning, blikk.helning, d3);
    kamera.position.copy(p3);
    kamera.up.set(0, 1, 0);
    kamera.lookAt(p3.x + d3.x, p3.y + d3.y, p3.z + d3.z);
    kamera.fov = blikk.synsfelt;
    kamera.updateProjectionMatrix();
    kamera.updateMatrixWorld();
    sikte.copy(p3).addScaledVector(d3, 0.1);
    styring.target.copy(sikte);
    styring.dispatchEvent({ type: 'change' });
    styring.target.copy(sikte); /* viseren holder siktepunktet innenfor modellen, det skal det ikke her */
  };

  /* Himmelretningen regnes fra sann nord. Rutenettets nord ligger noen grader til siden. */
  const sektorAv = (retning) => Math.round(((((retning + konvergens) % 360) + 360) % 360) / 45) % 8;
  const serMot = (s) => TEKST.serMot + ' ' + TEKST.himmelretning[s];
  const visRetning = () => {
    const s = sektorAv(blikk.retning);
    if (s === sektor) return;
    sektor = s;
    retningstekst.textContent = serMot(s);
  };

  const tilpass = () => {
    if (!tegner) return;
    const tetthet = Math.min(window.devicePixelRatio || 1, 2);
    tegner.storrelse(Math.max(1, Math.round(flate.clientWidth * tetthet)), Math.max(1, Math.round(flate.clientHeight * tetthet)));
  };

  /* ---------- Markørene mot naborommene ---------- */
  const markerTur = () => {
    turknapper.forEach((k, id) => {
      if (aktiv && aktiv.id === id && tilstand !== 'av') k.setAttribute('aria-current', 'true');
      else k.removeAttribute('aria-current');
    });
    /* Boligen med punktet som vises, er åpen. På smal skjerm lukkes de andre. */
    const k = aktiv && tilstand !== 'av' ? turknapper.get(aktiv.id) : null;
    const her = k && k.closest('details');
    if (her && k !== sistMerket) {
      if (omvSmal.matches) omvdeler.forEach((d) => { if (d !== her && !d.contains(document.activeElement)) d.open = false; });
      her.open = true;
    }
    if (k) sistMerket = k;
  };
  const plasserNaboer = () => {
    if (!naboer.length || naboflate.hidden) return;
    const b = flate.clientWidth;
    const h = flate.clientHeight;
    naboer.forEach((n) => {
      prove3.copy(n.mal).project(kamera);
      const synlig = prove3.z < 1 && Math.abs(prove3.x) < 1.05 && Math.abs(prove3.y) < 1.05;
      n.knapp.classList.toggle('v360-nabo--ute', !synlig);
      if (synlig) n.knapp.style.transform = 'translate(' + Math.round(((prove3.x + 1) / 2) * b) + 'px,' + Math.round(((1 - prove3.y) / 2) * h) + 'px) translate(-50%, -50%)';
    });
  };
  const ryddNaboer = () => {
    naboer = [];
    naboflate.replaceChildren();
    naboflate.hidden = true;
  };
  const retningMot = (mal3) => Math.atan2(mal3.x - p3.x, -(mal3.z - p3.z)) / RAD;
  const gaVidere = (id, mal3) => {
    apne(id, { retning: retningMot(mal3) }).then((ok) => { if (ok) lerret.focus({ preventScroll: true }); });
  };
  /* Veifinneren hentes første gang et bilde har markører. */
  let vei = null;
  const byggNaboer = (s, bilder) => {
    ryddNaboer();
    if (!vei && naboerAv(s.id).length) {
      import('./viser-360-vei.js').then((m) => { vei = m; }, () => { vei = { passasje: () => null, navn: (a, b) => b.valg }; })
        .then(() => { if (aktiv === s && tilstand !== 'av') byggNaboer(s, bilder); });
      return;
    }
    naboerAv(s.id).forEach((id) => {
      const b2 = bilder.get(id);
      const s2 = steder.find((q) => q.id === id);
      if (!b2 || !s2) return;
      /* Markøren står i åpningen en går gjennom (viser-360-vei.js), ellers litt under øyehøyde i
         naboens ståsted. To naboer gjennom samme åpning står over hverandre. */
      const via = v.fraBygg && s.punkt && s2.punkt ? vei.passasje(modell, s.punkt, s2.punkt, naboer.map((n) => n.via)) : null;
      const mal3 = via ? v.fraBygg(s.punkt.bygg, via.mm) : sted3(b2, new T.Vector3());
      if (!via) mal3.y -= 0.7;
      const knapp = el('button', { type: 'button', class: 'v360-nabo', 'aria-label': TEKST.tilNabo(s2.navn) }, naboflate);
      el('span', { class: 'v360-nabo-ring', 'aria-hidden': 'true' }, knapp);
      el('span', { class: 'v360-nabo-navn', text: vei.navn(s, s2) }, knapp);
      knapp.addEventListener('click', () => gaVidere(id, mal3));
      /* En markør som får fokus fra tastaturet utenfor bildet, dreier blikket dit. */
      knapp.addEventListener('focus', () => {
        if (!knapp.classList.contains('v360-nabo--ute') || tilstand !== 'pa') return;
        mal.retning = blikk.retning + vinkel(blikk.retning, retningMot(mal3));
        mal.helning = 0;
        be();
      });
      naboer.push({ id, knapp, mal: mal3, via });
    });
    naboflate.hidden = !naboer.length;
    plasserNaboer();
  };

  const tegnNa = () => {
    if (!tegner || tilstand === 'av') return;
    plasserNaboer();
    tilpass();
    tegner.tegn(lag, blikk.retning, blikk.helning, blikk.synsfelt);
  };

  /* ---------- Bildeløkka: overganger, glidning etter drag, og lag som tones inn ---------- */
  const be = () => { if (!ramme) ramme = requestAnimationFrame(steg); };
  function steg(na) {
    ramme = 0;
    if (tilstand === 'av') return;
    const ms = na - (forrige || na);
    const dt = Math.min(ms / 1000, 0.1);
    forrige = na;
    let mer = false;

    if (overgang) {
      /* Overgangen følger tiden, men går høyst en firedel per bilde, så den synes også når maskinen tegner tregt. */
      const t = overgang.varighet ? Math.min(1, (overgang.t || 0) + Math.min(ms, overgang.varighet / 4) / overgang.varighet) : 1;
      overgang.t = t;
      const k = mykt(t);
      ['helning', 'synsfelt'].forEach((n) => {
        blikk[n] = overgang.fra[n] + (overgang.til[n] - overgang.fra[n]) * k;
        mal[n] = blikk[n];
      });
      pano.style.opacity = String(overgang.type === 'inn' ? k : 1 - k);
      synk();
      ekteTegning(scene, kamera);
      if (t >= 1) {
        const ferdig = overgang.ferdig;
        overgang = null;
        ferdig();
        if (tilstand === 'av') return;
      }
      mer = true;
    } else {
      /* Glidning etter et drag. */
      if (!pekere.size && (Math.abs(fart.retning) > 1 || Math.abs(fart.helning) > 1)) {
        mal.retning += fart.retning * dt;
        mal.helning = klem(mal.helning + fart.helning * dt, -HELNING_MAKS, HELNING_MAKS);
        const brems = Math.exp(-dt * 4.5);
        fart.retning *= brems;
        fart.helning *= brems;
        mer = true;
      } else if (!pekere.size) { fart.retning = 0; fart.helning = 0; }
      /* Blikket går mykt mot målet, eller rett dit ved redusert bevegelse og under drag. */
      const f = (rolig() || pekere.size) ? 1 : 1 - Math.exp(-dt / 0.07);
      ['retning', 'helning', 'synsfelt'].forEach((n) => {
        const rest = mal[n] - blikk[n];
        if (Math.abs(rest) < 0.01 || f === 1) blikk[n] = mal[n];
        else { blikk[n] += rest * f; mer = true; }
      });
      synk();
    }

    /* Lag som tones inn: forhåndsvisning til full oppløsning, eller neste ståsted. */
    if (lag.length > 1) {
      const ny = lag[lag.length - 1];
      ny.alfa = rolig() ? 1 : Math.min(1, ny.alfa + dt / 0.35);
      if (ny.alfa >= 1) {
        lag.slice(0, -1).forEach((l) => tegner.slett(l.tekstur));
        lag = [ny];
      } else mer = true;
    }
    visRetning();
    tegnNa();
    if (mer) be(); else { forrige = 0; vurderDetalj(); }
  }

  /* ---------- Lasting ---------- */
  const hentManifest = () => {
    if (!manifest) {
      manifest = fetch(oppsett.manifest).then((r) => {
        if (!r.ok) throw new Error('Manifest for 360-bilder: ' + r.status);
        return r.json();
      }).then((m) => {
        const base = new URL(oppsett.manifest, window.location.href);
        const bilder = new Map();
        (m.bilder || []).forEach((b) => {
          b.nivaer = (b.nivaer || []).slice().sort((x, y) => x.bredde - y.bredde);
          b.nivaer.forEach((n) => {
            if (n.fliser) n.adresser = n.fliser.filer.map((f) => new URL(f, base).href);
            else n.adresse = new URL(n.fil, base).href;
          });
          if (b.nivaer.length && Array.isArray(b.pos)) bilder.set(b.id, b);
        });
        return bilder;
      });
      manifest.catch(() => { manifest = null; });
    }
    return manifest;
  };

  const litenSkjerm = () => Math.min(window.screen.width, window.screen.height) <= LITEN_SKJERM;
  const sparData = () => !!(navigator.connection && navigator.connection.saveData);
  /*
   * Nivået som skal vises: 2048 på mobil og ved datasparing, ellers det største hele bildet
   * grafikkortet tar. Nivåer som kommer i fliser er detaljnivåer, se vurderDetalj().
   */
  const malniva = (b, fullt) => {
    const mulige = b.nivaer.filter((n) => !n.fliser && n.bredde <= tegner.storst);
    if (!mulige.length) return null;
    const tak = sparData() || (litenSkjerm() && !fullt) ? 2048 : Infinity;
    return mulige.filter((n) => n.bredde <= tak).pop() || mulige[0];
  };

  const leggTekstur = (tekstur, bredde, midt, straks) => {
    const nytt = { tekstur, midt, alfa: straks || !lag.length ? 1 : 0 };
    if (nytt.alfa >= 1) { lag.forEach((l) => tegner.slett(l.tekstur)); lag = [nytt]; } else lag.push(nytt);
    nivaNa = bredde;
    be();
  };
  const leggLag = (bilde, midt, straks) => leggTekstur(tegner.tekstur(bilde), bilde.naturalWidth, midt, straks);

  const lastNiva = (b, niva, nr) => {
    if (!niva || niva.bredde <= nivaNa) { nivatekst.hidden = true; return; }
    if (nedlasting) nedlasting.avbryt();
    nivatekst.hidden = false;
    const n = hentBilde(niva.adresse);
    nedlasting = n;
    n.lofte.then((bilde) => (bilde.decode ? bilde.decode().catch(() => {}) : null)).then(() => {
      if (nedlasting === n) nedlasting = null;
      if (nr !== forsok || tilstand === 'av' || post !== b) return;
      leggLag(n.bilde, b.midt_retning, false);
      nivatekst.hidden = true;
    }).catch((e) => {
      if (nedlasting === n) nedlasting = null;
      if (nr === forsok) nivatekst.hidden = true;
      console.warn(e);
    });
  };
  /*
   * Detaljnivået: et større bilde delt i fliser. Det hentes først når skjermen viser flere
   * piksler enn bildet har, altså på store eller tette skjermer og når besøkende zoomer inn,
   * og bare på maskiner med mus, uten datasparing og med nok minne.
   */
  const finPeker = window.matchMedia('(pointer: fine)').matches;
  const utenDetalj = new Set();   /* bilder der detaljnivået ikke lot seg laste */
  const detaljniva = (b) => {
    if (!finPeker || sparData() || litenSkjerm() || (navigator.deviceMemory && navigator.deviceMemory < 4)) return null;
    if (utenDetalj.has(b.id)) return null;
    return b.nivaer.filter((n) => n.fliser && n.bredde > nivaNa && n.bredde <= tegner.storst)[0] || null;
  };
  const lastFliser = (b, niva, nr) => {
    const deler = niva.adresser.map(hentBilde);
    const denne = { avbryt: () => deler.forEach((d) => d.avbryt()) };
    nedlasting = denne;
    nivatekst.hidden = false;
    const gyldig = () => nr === forsok && tilstand === 'pa' && post === b && nedlasting === denne;
    const slutt = () => { if (nedlasting === denne) { nedlasting = null; nivatekst.hidden = true; } };
    Promise.all(deler.map((d) => d.lofte.then((bilde) => (bilde.decode ? bilde.decode().catch(() => {}) : null)))).then(() => {
      if (!gyldig()) return slutt();
      const fb = niva.bredde / niva.fliser.kolonner;
      const fh = niva.hoyde / niva.fliser.rader;
      const t = tegner.tomTekstur(niva.bredde, niva.hoyde);
      let i = 0;
      /* Én flis per bilde på skjermen, så bildet ikke hakker mens flisene legges inn. */
      const neste = () => {
        if (!gyldig()) { tegner.slett(t); return slutt(); }
        if (i < deler.length) {
          tegner.flis(t, deler[i].bilde, (i % niva.fliser.kolonner) * fb, Math.floor(i / niva.fliser.kolonner) * fh);
          i += 1;
          return requestAnimationFrame(neste);
        }
        tegner.ferdig(t, niva.bredde, niva.hoyde);
        slutt();
        return leggTekstur(t, niva.bredde, b.midt_retning, false);
      };
      return neste();
    }).catch((e) => {
      utenDetalj.add(b.id);
      slutt();
      console.warn(e);
    });
  };
  const vurderDetalj = () => {
    if (tilstand !== 'pa' || !post || nedlasting || overgang || lag.length !== 1 || ventOppgradering) return;
    const grunn = malniva(post, true);
    if (!grunn || nivaNa < grunn.bredde) return;      /* det hele bildet er ikke inne ennå */
    const niva = detaljniva(post);
    if (!niva) return;
    /* Skjermpiksler per grad midt i bildet, mot bildets piksler per grad. */
    const trengs = (pano.height / 2 / Math.tan((mal.synsfelt * RAD) / 2)) * RAD;
    if (trengs > (DETALJ_TERSKEL * nivaNa) / 360) lastFliser(post, niva, forsok);
  };

  /* På mobil hentes full oppløsning først når besøkende har tatt i bildet. */
  const oppgrader = () => {
    if (!ventOppgradering || tilstand !== 'pa' || !post) return;
    ventOppgradering = false;
    lastNiva(post, malniva(post, true), forsok);
  };

  /* ---------- Inn og ut ---------- */
  const ventTil = (vilkar, grense) => new Promise((ok) => {
    const t0 = performance.now();
    const se = () => { if (vilkar() || performance.now() - t0 > grense) ok(vilkar()); else requestAnimationFrame(se); };
    se();
  });

  /* Punkter ute som ligger innenfor modellen, får et eget ståsted i øyehøyde i 3D-visningen. */
  const oyepunkt = (s, b) => {
    if (s.oye) return s.punkt;
    if (!boks.containsPoint(sted3(b, prove3))) return null;
    if (!s.eget) {
      const tb = modell.tomt.bygg[0];
      const hb = modell.bygg.find((q) => q.id === tb.id);
      const det = tb.x_retning[0] * tb.y_retning[1] - tb.y_retning[0] * tb.x_retning[1];
      const lokal = (e, n, kote) => {
        const de = e - tb.origo_utm[0];
        const dn = n - tb.origo_utm[1];
        return [((de * tb.y_retning[1] - tb.y_retning[0] * dn) / det) * 1000, ((tb.x_retning[0] * dn - de * tb.x_retning[1]) / det) * 1000, (kote - hb.gulv_kote) * 1000];
      };
      const e = origo.utm[0] + b.pos[0];
      const n = origo.utm[1] + b.pos[1];
      const r = (b.start_retning || 0) * RAD;
      s.eget = { id: s.id, navn: s.navn, type: 'bygg', bygg: tb.id, oyehoyde: true, synsfelt_grader: SYNSFELT, interior: [],
        lokal_mm: lokal(e, n, b.pos[2]), ser_mot_lokal_mm: lokal(e + 30 * Math.sin(r), n + 30 * Math.cos(r), b.pos[2]) };
    }
    return s.eget;
  };

  /* Sender 3D-kameraet til et utsiktspunkt, og merker knappene slik viseren selv gjør. */
  const sendKamera = (punkt, straks) => {
    v.gaTil(punkt, straks);
    rot.querySelectorAll('[data-viser-utsikt] button').forEach((k) => {
      k.setAttribute('aria-pressed', String(!punkt.oyehoyde && k.dataset.id === punkt.id));
    });
  };

  const settVisning = (pa) => {
    pano.hidden = !pa;
    if (!pa) pano.remove();
    else if (!pano.isConnected) lerret.after(pano);
    topp.hidden = !pa;
    fot.hidden = !pa;
    utknapp.hidden = !pa;
    rot.classList.toggle('viser--360', pa);
    if (pa) { tilbud.hidden = true; }
  };

  const ryddLag = () => {
    if (nedlasting) { nedlasting.avbryt(); nedlasting = null; }
    if (tegner) lag.forEach((l) => tegner.slett(l.tekstur));
    lag = [];
    nivaNa = 0;
    nivatekst.hidden = true;
  };

  /* Setter 3D-visningen i stand igjen. Kalles når bildet lukkes, uansett hvordan. */
  const gjenopprett = (straks) => {
    const s = aktiv;
    const b = post;
    cancelAnimationFrame(ramme);
    ramme = 0;
    forrige = 0;
    overgang = null;
    pekere.clear();
    fart.retning = 0;
    fart.helning = 0;
    stansGyro(true);
    ryddLag();
    settVisning(false);
    ryddNaboer();
    pano.style.opacity = '';
    lastetekst.hidden = true;
    dekker = false;
    if (egenTegning) { renderer.render = egenTegning; egenTegning = null; ekteTegning = null; }
    tilstand = 'av';
    aktiv = null;
    post = null;
    velger.value = '';
    markerTur();
    if (lagret) {
      lerret.style.touchAction = lagret.beroring;
      lerret.setAttribute('aria-label', lagret.etikett);
      styring.enabled = lagret.styring;
      const oye = v.oye && v.oye();
      if (oye) {
        /* Øyehøyde: samme punkt og retning, innenfor det viseren lar en se opp og ned. */
        const helning = klem(blikk.helning, -35, 35);
        retningsvektor(blikk.retning, helning, d3);
        kamera.position.copy(p3);
        styring.target.copy(p3).addScaledVector(d3, 0.1);
        kamera.fov = oye.synsfelt_grader || SYNSFELT;
        kamera.updateProjectionMatrix();
        Object.assign(styring, lagret.grenser);
        styring.update();
      } else {
        /* Fri bane: behold retningen hvis blikket går gjennom modellen, ellers tilbake til utsiktspunktet. */
        retningsvektor(blikk.retning, blikk.helning, d3);
        const t = klem(sikte.copy(v.midt).sub(p3).dot(d3), 3, 400);
        sikte.copy(p3).addScaledVector(d3, t);
        kamera.fov = lagret.synsfelt;
        kamera.updateProjectionMatrix();
        Object.assign(styring, fri);
        if (blikk.helning < -2 && boks.containsPoint(sikte)) {
          kamera.position.copy(p3);
          styring.target.copy(sikte);
          styring.update();
        } else sendKamera((s && s.punkt) || modell.viser.utsiktspunkt.find((q) => q.id === modell.viser.standard) || modell.viser.utsiktspunkt[0], straks);
      }
      lagret = null;
    }
    v.tegn();
    oppdaterTilbud();
    return b;
  };

  /* Avbryter et bilde som er valgt, men ikke vist ennå. */
  const avbrytVenting = () => {
    if (!venter) return false;
    forsok += 1;
    venter = false;
    lastetekst.hidden = true;
    if (tilstand === 'av') velger.value = '';
    return true;
  };

  const lukk = (valg = {}) => {
    const ventet = avbrytVenting();
    if (tilstand === 'av') { if (ventet && !valg.stille) si(TEKST.lukket); return; }
    forsok += 1;
    const ferdig = () => {
      gjenopprett(!!valg.straks);
      if (!valg.stille) si(TEKST.lukket);
    };
    if (tilstand !== 'pa' || valg.straks || rolig()) { ferdig(); return; }
    tilstand = 'ut';
    ryddNaboer();
    const oye = v.oye && v.oye();
    fart.retning = 0;
    fart.helning = 0;
    mal.retning = blikk.retning;
    overgang = {
      type: 'ut', t0: performance.now(), varighet: OVERGANG,
      fra: { helning: blikk.helning, synsfelt: blikk.synsfelt },
      til: { helning: oye ? klem(blikk.helning, -35, 35) : blikk.helning, synsfelt: oye ? (oye.synsfelt_grader || SYNSFELT) : lagret.synsfelt },
      ferdig,
    };
    be();
  };

  /* Bildet kunne ikke åpnes. Det som eventuelt vistes fra før, blir stående. */
  const oppgi = (melding) => {
    venter = false;
    lastetekst.hidden = true;
    velger.value = aktiv && tilstand !== 'av' ? aktiv.id : '';
    si(melding);
  };

  const apne = async (id, valg = {}) => {
    const s = steder.find((q) => q.id === id);
    if (!s) return false;
    if (aktiv === s && (tilstand === 'pa' || tilstand === 'inn')) {
      /* Et annet ståsted kan være valgt uten å være vist ennå. Det avbrytes, og bildet som står, lastes ferdig. */
      if (avbrytVenting()) {
        velger.value = s.id;
        if (tilstand === 'pa' && post) {
          si(TEKST.klar(s.navn, serMot(meldt)));
          lastNiva(post, malniva(post, !ventOppgradering), forsok);
        }
      }
      return true;
    }
    forsok += 1;
    const nr = forsok;
    const gyldig = () => nr === forsok;
    if (tilstand === 'inn' || tilstand === 'ut') gjenopprett(true);
    const bytte = tilstand === 'pa';
    venter = true;
    velger.value = s.id;
    si(TEKST.laster);
    lastetekst.hidden = bytte;
    /* «Gå inn» er en egen modus med egne grenser. Den avsluttes før bildet åpnes. */
    if (rot.classList.contains('viser--inne') && rot.viser && rot.viser.inneModus) rot.viser.inneModus.ut();

    let bilder;
    try { bilder = await hentManifest(); } catch (e) {
      console.error(e);
      if (gyldig()) oppgi(TEKST.feil);
      return false;
    }
    if (!gyldig()) return false;
    const b = bilder.get(s.id);
    if (!b) {
      s.valgEl.disabled = true;
      oppgi(TEKST.mangler);
      oppdaterTilbud();
      return false;
    }
    if (!tegner) {
      try { tegner = lagTegner(pano); } catch (e) { console.error(e); tegner = null; }
      if (!tegner) { oppgi(TEKST.utenWebgl); return false; }
      pano.addEventListener('webglcontextlost', (e) => {
        e.preventDefault();
        tegner = null;
        lag = [];
        if (tilstand !== 'av') { forsok += 1; gjenopprett(true); si(TEKST.tapt); }
        /* Et lerret som har mistet grafikkminnet, byttes ut før neste forsøk. */
        pano.remove();
        pano = pano.cloneNode(false);
      }, { once: true });
    }
    const forhand = b.nivaer.filter((n) => n.bredde <= tegner.storst)[0];
    if (!forhand) { oppgi(TEKST.feil); return false; }
    const forste = hentBilde(forhand.adresse);

    /* Mens forhåndsvisningen lastes, går 3D-kameraet til ståstedet. */
    const punkt = oyepunkt(s, b) || s.punkt;
    const nytt3 = sted3(b, new T.Vector3());
    const framme = () => {
      const oye = v.oye && v.oye();
      if (punkt && punkt.oyehoyde) return !!oye && oye.id === punkt.id && kamera.position.distanceTo(nytt3) < NAER;
      return !oye && kamera.position.distanceTo(nytt3) < 1.5;
    };
    let start = null;
    if (!bytte) {
      if (framme()) start = kamerablikk();
      else if (punkt) {
        /* Flygingen er ferdig når kameraet er framme og står stille. Til slutt settes det nøyaktig i
           ståstedet, så bildet åpner i ståstedets retning også når flygingen går tregt. */
        let sist = '';
        const stille = () => {
          const na = [...kamera.position.toArray(), ...kamera.quaternion.toArray()].map((x) => x.toFixed(4)).join();
          const lik = na === sist;
          sist = na;
          return lik;
        };
        sendKamera(punkt, !!valg.straks);
        await ventTil(() => framme() && stille(), 1500);
      }
      if (!gyldig()) { forste.avbryt(); return false; }
      if (!start && punkt) sendKamera(punkt, true);
    }
    let bilde;
    try {
      bilde = await forste.lofte;
      if (bilde.decode) await bilde.decode().catch(() => {});
    } catch (e) {
      console.error(e);
      if (gyldig()) oppgi(TEKST.feil);
      return false;
    }
    if (!gyldig()) return false;
    if (!tegner) { oppgi(TEKST.feil); return false; }
    venter = false;

    /* Fra her vises bildet. */
    const forrigeBlikk = { retning: blikk.retning, helning: blikk.helning };
    if (!punkt && v.friKamera) v.friKamera(); /* ståstedet finnes ikke i 3D-visningen: ut av øyehøyde */
    if (bytte) {
      if (punkt) sendKamera(punkt, true);
      lagret.synsfelt = kamera.fov;
    } else {
      if (!start && framme()) start = kamerablikk();
      lagret = {
        styring: styring.enabled,
        beroring: lerret.style.touchAction,
        etikett: lerret.getAttribute('aria-label') || '',
        synsfelt: kamera.fov,
        grenser: Object.keys(fri).reduce((o, k) => { o[k] = styring[k]; return o; }, {}),
      };
      styring.enabled = false;
      /* Viseren tegner 3D-bildet på egne signaler. Under 360-bildet er det bortkastet arbeid. */
      egenTegning = renderer.render;
      ekteTegning = egenTegning.bind(renderer);
      renderer.render = (...a) => {
        if (dekker && a[0] === scene && !renderer.getRenderTarget()) return;
        ekteTegning(...a);
      };
      dekker = true;
    }
    if (bytte && lagret) lagret.grenser = Object.keys(fri).reduce((o, k) => { o[k] = styring[k]; return o; }, {});
    Object.assign(styring, { minDistance: 0.01, maxDistance: Infinity, minPolarAngle: 0, maxPolarAngle: Math.PI });
    p3.copy(nytt3);
    aktiv = s;
    post = b;
    const fraSynsfelt = bytte ? blikk.synsfelt : kamera.fov;
    /* Fra en markør: blikket fortsetter i retningen en gikk. */
    if (valg.retning !== undefined) blikk.retning = valg.retning;
    else blikk.retning = start ? start.retning : (b.start_retning !== undefined ? b.start_retning : b.midt_retning);
    blikk.helning = start ? start.helning : (b.start_helning || 0);
    blikk.synsfelt = fraSynsfelt;
    Object.assign(mal, blikk, { synsfelt: SYNSFELT });
    fart.retning = 0;
    fart.helning = 0;
    sektor = -1;
    nivaNa = 0;
    if (bytte) lag.forEach((l) => { l.dreining = (l.dreining || 0) + forrigeBlikk.retning - blikk.retning; l.vipp = (l.vipp || 0) + forrigeBlikk.helning - blikk.helning; });
    leggLag(bilde, b.midt_retning, !bytte);
    stedtekst.textContent = s.navn;
    merke.textContent = b.test ? TEKST.testmerke : TEKST.merke;
    lerret.setAttribute('aria-label', TEKST.lerret(s.navn));
    lerret.style.touchAction = 'none';
    lastetekst.hidden = true;
    settVisning(true);
    ryddNaboer();
    markerTur();
    const vist = () => {
      tilstand = 'pa';
      pano.style.opacity = '';
      meldt = sektorAv(blikk.retning);
      si(TEKST.klar(s.navn, serMot(meldt)));
      byggNaboer(s, bilder);
      markerTur();
      const niva = malniva(b, false);
      ventOppgradering = !sparData() && !!malniva(b, true) && malniva(b, true).bredde > (niva ? niva.bredde : 0);
      /* Litt ventetid, så den som blar gjennom listen ikke laster alle bildene i full oppløsning. */
      setTimeout(() => { if (gyldig() && tilstand === 'pa') lastNiva(b, niva, nr); }, 350);
      be();
    };
    if (bytte || valg.straks || rolig()) {
      blikk.synsfelt = SYNSFELT;
      tilstand = 'inn';
      pano.style.opacity = '';
      synk();
      vist();
    } else {
      tilstand = 'inn';
      pano.style.opacity = '0';
      overgang = {
        type: 'inn', t0: performance.now(), varighet: OVERGANG,
        fra: { helning: blikk.helning, synsfelt: fraSynsfelt },
        til: { helning: blikk.helning, synsfelt: SYNSFELT },
        ferdig: vist,
      };
    }
    be();
    return true;
  };
  /* ---------- Tilbudet i 3D-visningen: «Se 360-bilde herfra» ---------- */
  function oppdaterTilbud() {
    const oye = tilstand === 'av' && v.oye && v.oye();
    const s = oye && steder.find((q) => q.id === oye.id && !q.valgEl.disabled);
    tilbud.hidden = !s || rot.classList.contains('viser--inne');
    tilbud.dataset.sted = s ? s.id : '';
  }
  styring.addEventListener('change', () => { if (tilstand === 'av') oppdaterTilbud(); });
  tilbud.addEventListener('click', () => {
    const id = tilbud.dataset.sted;
    if (id) apne(id).then((ok) => { if (ok) lerret.focus({ preventScroll: true }); });
  });

  /* ---------- Betjening ---------- */
  velger.addEventListener('change', () => {
    if (velger.value) apne(velger.value);
    else lukk();
  });
  utknapp.addEventListener('click', () => { lukk(); velger.focus({ preventScroll: true }); });
  lukkeknapp.addEventListener('click', () => { lukk(); lerret.focus({ preventScroll: true }); });

  /* Andre valg i viseren gjelder 3D-modellen. Da lukkes bildet først, uten overgang. */
  ['click', 'change', 'input'].forEach((type) => {
    rot.addEventListener(type, (e) => {
      if ((tilstand === 'av' && !venter) || !(e.target instanceof Element)) return;
      const felt = e.target.closest('button, a[href], input, select, textarea');
      if (!felt || (type === 'click' && felt.matches('select'))) return;
      const andre = (felt.closest('.viser-kontroller') && !felt.closest('.viser-360, .v360-omvisning')) || felt.closest('[data-vk-egne], .viser-soldokk');
      if (!andre) return;
      avbrytVenting();
      if (tilstand !== 'av') { forsok += 1; gjenopprett(true); si(TEKST.lukket); }
    }, true);
  });
  /* Esc lukker bildet også når fokus står på knappene i bildet eller i listen. */
  rot.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || e.defaultPrevented || (tilstand === 'av' && !venter) || !(e.target instanceof Element)) return;
    if (!e.target.closest('.viser-360, .v360-topp, .v360-fot, .v360-naboer, .v360-omvisning')) return;
    e.preventDefault();
    const fra = e.target.closest('.v360-omvisning') ? (turknapper.get(aktiv && aktiv.id) || e.target) : null;
    lukk();
    if (fra && fra.closest('details') && !fra.closest('details').open) fra.closest('details').open = true;
    (fra || (e.target.closest('.viser-360') ? velger : lerret)).focus({ preventScroll: true });
  });

  const zoom = (faktor) => {
    mal.synsfelt = klem(mal.synsfelt * faktor, SYNSFELT_MIN, SYNSFELT_MAKS);
    oppgrader();
    be();
  };
  utzoom.addEventListener('click', () => zoom(1 / 0.85));
  innzoom.addEventListener('click', () => zoom(0.85));

  /* Peker: dra for å se seg rundt, to fingre for å zoome. Lytterne står på flaten og fanger
     hendelsene før viserens egne. Når kommentering er på, slipper de videre til lerretet. */
  const pekere = new Map();
  let knip = null;
  let spor = [];
  const kommenterer = () => rot.classList.contains('viser--kommenterer');
  const iBildet = (e) => tilstand === 'pa' && e.target === lerret;
  flate.addEventListener('pointerdown', (e) => {
    if (tilstand !== 'av' && e.target === lerret && !kommenterer()) e.stopPropagation();
    if (!iBildet(e) || e.button) return;
    pekere.set(e.pointerId, { x: e.clientX, y: e.clientY });
    fart.retning = 0;
    fart.helning = 0;
    spor = [];
    knip = null;
    try { lerret.setPointerCapture(e.pointerId); } catch (f) { /* pekeren kan være borte */ }
  }, true);
  flate.addEventListener('pointermove', (e) => {
    const p = pekere.get(e.pointerId);
    if (!p || tilstand !== 'pa') return;
    if (!kommenterer()) e.stopPropagation();
    const dx = e.clientX - p.x;
    const dy = e.clientY - p.y;
    p.x = e.clientX;
    p.y = e.clientY;
    if (pekere.size >= 2) {
      const [a, b] = [...pekere.values()];
      const avstand = Math.hypot(a.x - b.x, a.y - b.y);
      if (!knip) knip = { avstand, synsfelt: mal.synsfelt };
      else if (avstand > 10) { mal.synsfelt = klem(knip.synsfelt * (knip.avstand / avstand), SYNSFELT_MIN, SYNSFELT_MAKS); oppgrader(); }
    } else {
      /* Bildet følger pekeren: like mange grader som pekeren flytter seg over bildet. */
      const grader = blikk.synsfelt / flate.clientHeight;
      mal.retning -= dx * grader;
      if (!gyro.pa) mal.helning = klem(mal.helning + dy * grader, -HELNING_MAKS, HELNING_MAKS);
      else gyro.forskyvning -= dx * grader;
      const na = performance.now();
      spor.push({ t: na, x: e.clientX, y: e.clientY });
      while (spor.length > 2 && na - spor[0].t > 120) spor.shift();
    }
    be();
  }, true);
  const slipp = (e) => {
    if (tilstand !== 'av' && e.target === lerret && !kommenterer()) e.stopPropagation();
    if (!pekere.delete(e.pointerId)) return;
    knip = null;
    if (!pekere.size) {
      const na = performance.now();
      if (!rolig() && e.type === 'pointerup' && spor.length > 1 && na - spor[spor.length - 1].t < 80) {
        const a = spor[0];
        const b = spor[spor.length - 1];
        const dt = Math.max((b.t - a.t) / 1000, 0.016);
        const grader = blikk.synsfelt / flate.clientHeight;
        fart.retning = klem((-(b.x - a.x) * grader) / dt, -400, 400);
        fart.helning = gyro.pa ? 0 : klem(((b.y - a.y) * grader) / dt, -400, 400);
      }
      if (spor.length > 1) oppgrader();
      spor = [];
    }
    be();
  };
  flate.addEventListener('pointerup', slipp, true);
  flate.addEventListener('pointercancel', slipp, true);

  /* Musehjul: som i viseren ruller siden, med mindre Ctrl eller Cmd holdes. */
  flate.addEventListener('wheel', (e) => {
    if (tilstand !== 'pa' || !(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    e.stopPropagation();
    zoom(Math.exp(klem(e.deltaY, -200, 200) * 0.002));
  }, { capture: true, passive: false });

  /* Tastatur på lerretet. Kommenteringen bruker Shift med piltaster, Enter og mellomrom. */
  flate.addEventListener('keydown', (e) => {
    if (tilstand === 'av' || e.target !== lerret || e.defaultPrevented) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (kommenterer() && (e.shiftKey || e.key === 'Enter' || e.key === ' ' || e.key === 'Escape')) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); lukk(); return; }
    if (tilstand !== 'pa') { if (/^Arrow|^[-+=]$|^Home$/.test(e.key)) { e.preventDefault(); e.stopPropagation(); } return; }
    if (e.key === 'ArrowLeft') mal.retning -= TASTESTEG;
    else if (e.key === 'ArrowRight') mal.retning += TASTESTEG;
    else if (e.key === 'ArrowUp') mal.helning = klem(mal.helning + TASTESTEG, -HELNING_MAKS, HELNING_MAKS);
    else if (e.key === 'ArrowDown') mal.helning = klem(mal.helning - TASTESTEG, -HELNING_MAKS, HELNING_MAKS);
    else if (e.key === '+' || e.key === '=') mal.synsfelt = klem(mal.synsfelt * 0.85, SYNSFELT_MIN, SYNSFELT_MAKS);
    else if (e.key === '-') mal.synsfelt = klem(mal.synsfelt / 0.85, SYNSFELT_MIN, SYNSFELT_MAKS);
    else if (e.key === 'Home') {
      mal.retning = blikk.retning + vinkel(blikk.retning, post.start_retning !== undefined ? post.start_retning : post.midt_retning);
      mal.helning = post.start_helning || 0;
      mal.synsfelt = SYNSFELT;
    } else return;
    e.preventDefault();
    e.stopPropagation();
    fart.retning = 0;
    fart.helning = 0;
    if (gyro.pa && e.key.startsWith('Arrow')) stansGyro(false);
    oppgrader();
    if (rolig()) Object.assign(blikk, mal);
    /* Skjermlesere får himmelretningen når den skifter. */
    const s = sektorAv(mal.retning);
    if (s !== meldt) { meldt = s; si(serMot(s) + '.'); }
    be();
  }, true);

  /* ---------- Bevegelsesstyring (valgfritt, etter tillatelse) ---------- */
  const gyro = { pa: false, forskyvning: 0, sist: 0, vakt: 0 };
  const vedBevegelse = (e) => {
    if (!gyro.pa || tilstand !== 'pa' || e.alpha === null || e.beta === null || e.gamma === null) return;
    const a = e.alpha * RAD;
    const b = e.beta * RAD;
    const g = e.gamma * RAD;
    /* Retningen baksiden av enheten peker, i enhetens eget øst, nord og opp. */
    const ost = -Math.sin(g) * Math.cos(a) - Math.cos(g) * Math.sin(b) * Math.sin(a);
    const nord = -Math.sin(g) * Math.sin(a) + Math.cos(g) * Math.sin(b) * Math.cos(a);
    const opp = -Math.cos(g) * Math.cos(b);
    const peiling = Math.atan2(ost, nord) / RAD;
    const hoyde = Math.asin(klem(opp, -1, 1)) / RAD;
    if (!gyro.sist) { gyro.forskyvning = mal.retning - peiling; gyro.sist = 1; clearTimeout(gyro.vakt); }
    /* Nær rett opp og rett ned er peilingen ubestemt. Da holdes retningen. */
    if (Math.abs(hoyde) < 80) mal.retning = mal.retning + vinkel(mal.retning, peiling + gyro.forskyvning);
    mal.helning = klem(hoyde, -HELNING_MAKS, HELNING_MAKS);
    be();
  };
  function stansGyro(stille) {
    if (!gyro.pa) return;
    gyro.pa = false;
    gyro.sist = 0;
    clearTimeout(gyro.vakt);
    window.removeEventListener('deviceorientation', vedBevegelse);
    if (gyroknapp) gyroknapp.setAttribute('aria-pressed', 'false');
    if (!stille) si(TEKST.gyroAv);
  }
  const startGyro = () => {
    gyro.pa = true;
    gyro.sist = 0;
    gyroknapp.setAttribute('aria-pressed', 'true');
    window.addEventListener('deviceorientation', vedBevegelse);
    si(TEKST.gyroPa);
    oppgrader();
    gyro.vakt = setTimeout(() => { if (gyro.pa && !gyro.sist) { stansGyro(true); si(TEKST.gyroIngen); } }, 2000);
  };
  if (gyroknapp) {
    gyroknapp.addEventListener('click', () => {
      if (gyro.pa) { stansGyro(false); return; }
      const spor2 = window.DeviceOrientationEvent && window.DeviceOrientationEvent.requestPermission;
      if (typeof spor2 === 'function') {
        spor2.call(window.DeviceOrientationEvent).then((svar) => {
          if (svar === 'granted') startGyro(); else si(TEKST.gyroNei);
        }).catch(() => si(TEKST.gyroNei));
      } else startGyro();
    });
  }

  new ResizeObserver(() => { if (tilstand !== 'av') be(); }).observe(flate);
  oppdaterTilbud();

  /* Brukes av kommentarene (hvilket bilde som vises) og av testene. */
  const api = {
    apne,
    lukk,
    steder: steder.map((s) => ({ id: s.id, navn: s.navn, gruppe: s.gruppe })),
    omvisning: () => ({ punkter: [...turknapper.keys()], naboer: naboer.map((n) => ({ id: n.id, synlig: !n.knapp.classList.contains('v360-nabo--ute'), via: n.via ? n.via.via : 'fri', mm: n.via ? n.via.mm : null })) }),
    aktiv: () => (aktiv && tilstand !== 'av' ? { id: aktiv.id, navn: aktiv.navn } : null),
    tilstand: () => ({
      tilstand, sted: aktiv ? aktiv.id : null, retning: blikk.retning, helning: blikk.helning, synsfelt: blikk.synsfelt,
      niva: nivaNa, lag: lag.length, gyro: gyro.pa, venter: !!nedlasting,
      pos: tilstand === 'av' ? null : [p3.x, p3.y, p3.z],
    }),
    settBlikk: (retning, helning, synsfelt) => {
      if (tilstand !== 'pa') return;
      if (retning !== undefined) { mal.retning = retning; blikk.retning = retning; }
      if (helning !== undefined) { mal.helning = helning; blikk.helning = helning; }
      if (synsfelt !== undefined) { mal.synsfelt = synsfelt; blikk.synsfelt = synsfelt; }
      fart.retning = 0;
      fart.helning = 0;
      synk();
      visRetning();
      tegnNa();
    },
    fullOpplosning: () => { ventOppgradering = true; oppgrader(); },
    lerret: () => pano,
  };
  rot.viser360 = api;
  rot.dispatchEvent(new CustomEvent('viser:360', { detail: api }));
  return api;
}
