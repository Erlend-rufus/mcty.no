/*
 * MCTY 3D-viser.
 *
 * Prosjektuavhengig. Alt om prosjektet leses fra modelldataene (data-modell) og
 * GLB-filen (data-glb) på elementet med data-viser. Ingen prosjekttall står her.
 *
 * Ingenting tungt lastes før besøkende trykker på startknappen. Uten WebGL blir
 * posterbildet stående, med en setning som forklarer hvorfor.
 */
const VENDOR = new URL('./vendor/three-viser.min.js', import.meta.url).href;
const DRACO = new URL('./vendor/draco/', import.meta.url).href;

/* Etasjevelgeren. Gruppene e1, e2 og tak står i nodenavnene i GLB-filen. */
const ETASJER = [
  { id: 'alt', navn: 'Hele bygget', vis: ['e1', 'e2', 'tak'], dus: [] },
  { id: 'e1', navn: '1. etasje', vis: ['e1'], dus: [] },
  { id: 'e2', navn: '2. etasje', vis: ['e2'], dus: ['e1'] },
  { id: 'dukkehus', navn: 'Uten tak', vis: ['e1', 'e2'], dus: [] },
];

const TEKST = {
  laster: 'Laster 3D-modellen.',
  klar: 'Modellen er lastet. Dra for å rotere, eller bruk piltastene.',
  utenWebgl: 'Nettleseren din kan ikke vise 3D-modellen. Bildet viser prosjektet fra samme modell.',
  feil: 'Modellen kunne ikke lastes. Bildet viser prosjektet fra samme modell.',
};

function harWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
  } catch (e) {
    return false;
  }
}

function knapp(tekst, gruppe) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'viser-valg';
  b.textContent = tekst;
  b.setAttribute('aria-pressed', 'false');
  gruppe.appendChild(b);
  return b;
}

function velg(gruppe, aktiv) {
  gruppe.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b === aktiv)));
}

function init(rot) {
  const flate = rot.querySelector('.viser-flate');
  const start = rot.querySelector('.viser-start');
  const status = rot.querySelector('.viser-status');
  const si = (t) => { status.textContent = t; };

  if (!harWebGL()) {
    start.hidden = true;
    si(TEKST.utenWebgl);
    return;
  }
  start.hidden = false;
  start.addEventListener('click', () => {
    start.disabled = true;
    rot.classList.add('viser--laster');
    si(TEKST.laster);
    last(rot, flate).then(() => {
      rot.classList.remove('viser--laster');
      rot.classList.add('viser--aktiv');
      start.hidden = true;
      si(TEKST.klar);
    }).catch((e) => {
      console.error(e);
      rot.classList.remove('viser--laster');
      start.hidden = true;
      si(TEKST.feil);
    });
  }, { once: true });
}

async function last(rot, flate) {
  const [T, modell] = await Promise.all([
    import(VENDOR),
    fetch(rot.dataset.modell).then((r) => {
      if (!r.ok) throw new Error('Modelldata: ' + r.status);
      return r.json();
    }),
  ]);
  const rolig = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const stil = getComputedStyle(rot);
  const farge = (navn, reserve) => (stil.getPropertyValue(navn).trim() || reserve);

  const lerret = rot.querySelector('canvas');
  const renderer = new T.WebGLRenderer({ canvas: lerret, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;

  const scene = new T.Scene();
  scene.background = new T.Color(farge('--flate', '#131110'));
  const kamera = new T.PerspectiveCamera(38, 16 / 9, 0.5, 800);

  const draco = new T.DRACOLoader();
  draco.setDecoderPath(DRACO);
  const laster = new T.GLTFLoader();
  laster.setDRACOLoader(draco);
  const gltf = await laster.loadAsync(rot.dataset.glb);
  draco.dispose();
  scene.add(gltf.scene);

  /* Nodenavnene er <objekt>__<gruppe>__<materiale>. */
  const deler = [];
  const husboks = new T.Box3();
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const [objekt, gruppe, materiale] = o.name.split('__');
    o.userData = { objekt, gruppe: gruppe || 'ute', materiale };
    const gjennomsiktig = o.material.transparent;
    o.material.side = T.DoubleSide;
    o.material.depthWrite = !gjennomsiktig;
    o.castShadow = !gjennomsiktig;
    o.receiveShadow = !gjennomsiktig;
    o.userData.eget = o.material;
    deler.push(o);
    if (o.userData.gruppe !== 'ute') husboks.expandByObject(o);
  });
  const helboks = new T.Box3().setFromObject(gltf.scene);
  const midt = husboks.getCenter(new T.Vector3());
  const radius = helboks.getSize(new T.Vector3()).length() / 2;
  const dust = new T.MeshBasicMaterial({
    color: farge('--dus', '#CBC5B8'), transparent: true, opacity: 0.16, depthWrite: false, side: T.DoubleSide,
  });

  /* Lys. Solretningen er valgt for lesbarhet. Solstudien kommer i en senere fase. */
  scene.add(new T.HemisphereLight(0xffffff, 0x8a8372, 1.0));
  const sol = new T.DirectionalLight(0xffffff, 1.9);
  sol.position.copy(midt).add(new T.Vector3(-0.55, 0.75, 0.45).multiplyScalar(radius * 1.6));
  sol.target.position.copy(midt);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  Object.assign(sol.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: 1, far: radius * 4 });
  sol.shadow.camera.updateProjectionMatrix();
  sol.shadow.bias = -0.0006;
  sol.shadow.normalBias = 0.05;
  scene.add(sol, sol.target);

  const styring = new T.OrbitControls(kamera, lerret);
  styring.enableDamping = false;
  styring.maxPolarAngle = Math.PI * 0.485; /* aldri under terrenget */
  styring.minDistance = 3;
  styring.maxDistance = radius * 3;
  styring.zoomSpeed = 0.8;
  /* Loddrett sveip skal rulle siden. Vannrett sveip roterer, to fingre zoomer. */
  lerret.style.touchAction = 'pan-y';

  let ventende = 0;
  const tegn = () => {
    if (ventende) return;
    ventende = requestAnimationFrame(() => { ventende = 0; renderer.render(scene, kamera); });
  };
  const grense = helboks.clone().expandByScalar(4);
  styring.addEventListener('change', () => {
    styring.target.clamp(grense.min, grense.max);
    tegn();
  });

  /* Musehjulet skal rulle siden, ikke zoome, med mindre Ctrl eller Cmd holdes. */
  flate.addEventListener('wheel', (e) => {
    if (!e.ctrlKey && !e.metaKey) e.stopPropagation();
  }, { capture: true, passive: true });

  /* Koordinater: UTM og kote til GLB, x øst, y opp, z sør. */
  const origo = modell.modellorigo;
  const fraUtm = (e, n, kote) => new T.Vector3(e - origo.utm[0], kote - origo.kote, -(n - origo.utm[1]));
  const fraBygg = (id, mm) => {
    const tb = modell.tomt.bygg.find((b) => b.id === id);
    const hb = modell.bygg.find((b) => b.id === id);
    const [x, y, z] = mm.map((v) => v / 1000);
    return fraUtm(tb.origo_utm[0] + x * tb.x_retning[0] + y * tb.y_retning[0],
      tb.origo_utm[1] + x * tb.x_retning[1] + y * tb.y_retning[1], hb.gulv_kote + z);
  };
  const oppstilling = (u) => {
    if (u.type === 'bygg') return { pos: fraBygg(u.bygg, u.lokal_mm), mal: fraBygg(u.bygg, u.ser_mot_lokal_mm) };
    const v = (u.retning_grader * Math.PI) / 180;
    const pos = new T.Vector3(midt.x + u.avstand_m * Math.sin(v), u.kote - origo.kote, midt.z - u.avstand_m * Math.cos(v));
    return { pos, mal: midt.clone() };
  };

  let animasjon = 0;
  const gaTil = (u, straks) => {
    cancelAnimationFrame(animasjon);
    const til = oppstilling(u);
    if (straks || rolig) {
      kamera.position.copy(til.pos);
      styring.target.copy(til.mal);
      styring.update();
      tegn();
      return;
    }
    const fra = { pos: kamera.position.clone(), mal: styring.target.clone() };
    const t0 = performance.now();
    const steg = (na) => {
      const t = Math.min((na - t0) / 900, 1);
      const k = t * t * (3 - 2 * t);
      kamera.position.lerpVectors(fra.pos, til.pos, k);
      styring.target.lerpVectors(fra.mal, til.mal, k);
      styring.update();
      renderer.render(scene, kamera);
      if (t < 1) animasjon = requestAnimationFrame(steg);
    };
    animasjon = requestAnimationFrame(steg);
  };

  const visEtasje = (valg) => {
    deler.forEach((o) => {
      const g = o.userData.gruppe;
      if (g === 'ute') return;
      const dus = valg.dus.includes(g);
      o.visible = dus || valg.vis.includes(g);
      o.material = dus ? dust : o.userData.eget;
      o.castShadow = !dus && !o.userData.eget.transparent;
    });
    tegn();
  };

  /* Knappene */
  const punktgruppe = rot.querySelector('[data-viser-utsikt]');
  const etasjegruppe = rot.querySelector('[data-viser-etasjer]');
  const punkter = modell.viser.utsiktspunkt;
  punkter.forEach((u) => {
    const b = knapp(u.navn, punktgruppe);
    b.dataset.id = u.id;
    b.addEventListener('click', () => { velg(punktgruppe, b); gaTil(u); });
  });
  ETASJER.forEach((valg, i) => {
    const b = knapp(valg.navn, etasjegruppe);
    b.addEventListener('click', () => { velg(etasjegruppe, b); visEtasje(valg); });
    if (i === 0) b.setAttribute('aria-pressed', 'true');
  });
  /* Når besøkende selv flytter kameraet, står ingen utsiktspunkt lenger valgt. */
  styring.addEventListener('start', () => { cancelAnimationFrame(animasjon); velg(punktgruppe, null); });

  /* Tastatur: piltaster roterer, pluss og minus zoomer. */
  const kule = new T.Spherical();
  const forskyvning = new T.Vector3();
  lerret.addEventListener('keydown', (e) => {
    const steg = Math.PI / 24;
    forskyvning.copy(kamera.position).sub(styring.target);
    kule.setFromVector3(forskyvning);
    if (e.key === 'ArrowLeft') kule.theta -= steg;
    else if (e.key === 'ArrowRight') kule.theta += steg;
    else if (e.key === 'ArrowUp') kule.phi -= steg;
    else if (e.key === 'ArrowDown') kule.phi += steg;
    else if (e.key === '+' || e.key === '=') kule.radius *= 0.85;
    else if (e.key === '-') kule.radius /= 0.85;
    else return;
    e.preventDefault();
    cancelAnimationFrame(animasjon);
    velg(punktgruppe, null);
    kule.phi = Math.min(Math.max(kule.phi, 0.05), styring.maxPolarAngle);
    kule.radius = Math.min(Math.max(kule.radius, styring.minDistance), styring.maxDistance);
    kamera.position.copy(styring.target).add(forskyvning.setFromSpherical(kule));
    styring.update();
    tegn();
  });

  const tilpass = () => {
    const b = flate.clientWidth;
    const h = flate.clientHeight;
    if (!b || !h) return;
    renderer.setSize(b, h, false);
    kamera.aspect = b / h;
    kamera.updateProjectionMatrix();
    tegn();
  };
  new ResizeObserver(tilpass).observe(flate);

  const forst = punkter.find((u) => u.id === modell.viser.standard) || punkter[0];
  velg(punktgruppe, punktgruppe.querySelector('[data-id="' + forst.id + '"]'));
  tilpass();
  gaTil(forst, true);
  renderer.render(scene, kamera);
  lerret.hidden = false;
  rot.querySelector('.viser-kontroller').hidden = false;

  /* Brukes av tools/poster.mjs for å ta posterbildet fra samme modell. */
  rot.viser = { renderer, scene, kamera, styring, gaTil, punkter };
}

document.querySelectorAll('[data-viser]').forEach(init);
