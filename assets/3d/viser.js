/*
 * MCTY 3D-viser.
 *
 * Prosjektuavhengig. Alt om prosjektet leses fra modelldataene (data-modell) og
 * GLB-filen (data-glb) på elementet med data-viser. Ingen prosjekttall står her.
 *
 * Ingenting tungt lastes før besøkende trykker på startknappen. Uten WebGL blir
 * posterbildet stående, med en setning som forklarer hvorfor.
 *
 * Lastingen går i steg. Først husene, og da kan modellen brukes. Så omgivelsene, og
 * til slutt det som gjør stedet troverdig: teksturer, himmel og trær (viser-lys.js og
 * viser-traer.js). Faller et steg ut, står det forrige.
 */
const VENDOR = new URL('./vendor/three-viser.min.js', import.meta.url).href;
const DRACO = new URL('./vendor/draco/', import.meta.url).href;

/*
 * Etasjevelgeren. Gruppene e1, e2 og tak står i nodenavnene i GLB-filen. "inne" er
 * gruppene i interiørfilen (data-glb-interior), som først lastes når en etasje velges.
 */
const ETASJER = [
  { id: 'alt', navn: 'Hele bygget', vis: ['e1', 'e2', 'tak'], dus: [], inne: [] },
  { id: 'e1', navn: '1. etasje', vis: ['e1'], dus: [], inne: ['e1', 'trapp'] },
  { id: 'e2', navn: '2. etasje', vis: ['e2'], dus: ['e1'], inne: ['e2', 'trapp'] },
  { id: 'dukkehus', navn: 'Uten tak', vis: ['e1', 'e2'], dus: [], inne: ['e2', 'trapp'] },
];

const TEKST = {
  laster: 'Laster 3D-modellen.',
  klar: 'Modellen er lastet. Dra for å rotere, eller bruk piltastene.',
  utenWebgl: 'Nettleseren din kan ikke vise 3D-modellen. Bildet viser prosjektet fra samme modell.',
  feil: 'Modellen kunne ikke lastes. Bildet viser prosjektet fra samme modell.',
  lasterRom: 'Laster rommene.',
  romKlar: 'Trykk på et rom, eller velg det i listen, for å se mer om rommet.',
  romFeil: 'Rommene kunne ikke lastes. Bygget vises uten innvendige vegger.',
  velgRom: 'Velg rom',
  bolig: 'Bolig',
  areal: 'Areal',
  arealKilde: 'ifølge arkitektens tegning',
  takhoyde: 'Takhøyde',
  utsikt: 'Utsikt fra boligen',
  velgUtsikt: 'Velg bolig og sted',
  utsiktHjelp: 'Utsikten vises fra øyehøyde, 1,6 meter over gulvet. Dra, eller bruk piltastene, for å se deg rundt. '
    + 'Velg et utsiktspunkt over for å komme ut igjen. Terreng, sjø, bygg og trær utenfor tomta vises slik de sto da '
    + 'området ble laserskannet, og alt som er lavere enn 2 meter mangler. Trærne står der laserdataene viser trær, men '
    + 'treslaget er tolket. Utsikten kan være en annen i dag.',
};

/*
 * Kvalitetsprofiler. Profilen velges etter enheten når viseren starter, og senkes ett
 * trinn hvis målt bildetid viser at maskinen ikke henger med. Den heves aldri igjen i
 * samme besøk. data-kvalitet="hoy|middels|lav" på elementet låser profilen.
 *   hoy      alle teksturer og normalkart, hele tremodeller nær kameraet
 *   middels  normalkart på de viktigste flatene, enklere trær. Valgt for mobil og nettbrett
 *   lav      bare fargeteksturer, halvkulelys i stedet for HDR-himmel, trær som kryssplan,
 *            lavere oppløsning. Også valgt når nettleseren tegner uten skjermkort
 * piksler er taket for skjermens pikseltetthet. Hva trærne får bruke, står i viser-traer.js.
 */
const PROFILER = [
  { navn: 'lav', trinn: 0, piksler: 1.5 },
  { navn: 'middels', trinn: 1, piksler: 2 },
  { navn: 'hoy', trinn: 2, piksler: 2 },
];
/*
 * Uten skjermkort koster hvert bildepunkt mye. Da tegnes bildet i to tredels oppløsning og
 * strekkes ut: litt mykere bilde, men omtrent dobbelt så mange bilder i sekundet.
 */
const PROGRAMVARE_PIKSLER = 0.67;
/* Tregere enn dette (millisekunder mellom bildene, median av 20) senker profilen. */
const TREG_BILDETID = 45;

function velgProfil(rot, gl) {
  const fast = PROFILER.find((p) => p.navn === rot.dataset.kvalitet);
  if (fast) return { profil: fast, last: true };
  /* Uten skjermkort tegnes alt av prosessoren. Da er laveste profil den eneste som flyter. */
  const utvidelse = gl.getExtension('WEBGL_debug_renderer_info');
  const kort = String((utvidelse && gl.getParameter(utvidelse.UNMASKED_RENDERER_WEBGL)) || gl.getParameter(gl.RENDERER) || '');
  if (/swiftshader|llvmpipe|softpipe|software|basic render/i.test(kort)) return { profil: { ...PROFILER[0], piksler: PROGRAMVARE_PIKSLER, programvare: true }, last: false };
  const n = navigator;
  const mobil = window.matchMedia('(pointer: coarse)').matches || Math.min(window.screen.width, window.screen.height) < 700;
  const minne = n.deviceMemory || 8;
  const kjerner = n.hardwareConcurrency || 8;
  const spar = !!(n.connection && n.connection.saveData);
  let trinn = mobil ? 1 : 2;
  if (spar || minne <= 2 || kjerner <= 2 || (mobil && (minne <= 4 || kjerner <= 4))) trinn = 0;
  return { profil: PROFILER[trinn], last: false };
}

const tall = (v, desimaler) => v.toLocaleString('nb-NO', { minimumFractionDigits: desimaler, maximumFractionDigits: desimaler });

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

/*
 * Omgivelsene: terrenget rundt tomta, sjøen på kote 0, og bygg og vegetasjon som enkle
 * volumer. Egen fil (data-glb-omgivelser), bygget av Kartverkets høydedata med
 * tools/bygg_omgivelser.py. Lastes ved siden av hovedmodellen og er ikke nødvendig for
 * at viseren skal virke. Nodenavnene slutter på terreng, fjernterreng, sjo, vegetasjon
 * eller nabobygg.
 *
 * Kronetaket (vegetasjon) skjules av viser-traer.js når trærne er på plass. Finnes
 * data-glb-nabobygg, erstatter byggene i den filen volumene i omgivelsesfilen.
 */
function lastOmgivelser(T, laster, rot, scene, kamera, tegn, deler, lys) {
  const url = rot.dataset.glbOmgivelser;
  if (!url) return Promise.resolve(null);
  const nabofil = !rot.dataset.glbNabobygg ? Promise.resolve(null) : laster.loadAsync(rot.dataset.glbNabobygg).catch((e) => {
    console.warn('Nabobyggene kunne ikke lastes. De vises som enkle volumer.', e);
    return null;
  });
  return Promise.all([laster.loadAsync(url), nabofil]).then(([g, nabo]) => {
    let ytterst = 0;
    const nett = [];
    if (nabo) {
      const gamle = [];
      g.scene.traverse((o) => { if (o.isMesh && o.name.split('__')[2] === 'nabobygg') gamle.push(o); });
      gamle.forEach((o) => o.parent.remove(o));
      /* Nodenavnene i nabofilen er nabobygg__ute__<vegg, tak eller vindu>__nabobygg. */
      nabo.scene.traverse((o) => { if (o.isMesh) o.userData.nabofil = o.name.split('__')[2] || 'bygg'; });
      g.scene.add(nabo.scene);
    }
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      /* Nodenavnene er omgivelser__ute__<materiale>__<del i kildelaget>. */
      const naboflate = o.userData.nabofil || null;
      const del = naboflate ? 'nabobygg' : o.name.split('__')[2];
      o.userData = { objekt: 'omgivelser', gruppe: 'ute', materiale: del, eget: o.material };
      if (naboflate) {
        /* Vegger og tak er målt i laserdataene. Vinduene er ikke målt, og har sin egen oppføring i kildelaget. */
        o.userData.naboflate = naboflate;
        o.userData.kilde = naboflate === 'vindu' ? 'nabovindu' : 'nabobygg';
        o.userData.egenFarge = !!(o.geometry.attributes.color || o.material.map);
      }
      nett.push(o);
      o.material.side = T.DoubleSide;
      o.castShadow = false;
      o.receiveShadow = del === 'terreng';
      /* Filen har ikke normaler. Terreng og kronetak skal være myke, byggene kantete. */
      if (del !== 'nabobygg' && del !== 'sjo') {
        o.geometry.computeVertexNormals();
        o.material.flatShading = false;
      }
      o.geometry.computeBoundingSphere();
      ytterst = Math.max(ytterst, o.geometry.boundingSphere.center.length() + o.geometry.boundingSphere.radius);
    });
    scene.add(g.scene);
    /*
     * Kameraet må se ut til kanten av terrenget, og kanten skal gå i ett med bakgrunnen.
     * Fog-klassen er ikke med i vendor-pakken. Rendereren leser bare disse fire feltene.
     */
    kamera.far = Math.max(kamera.far, ytterst * 1.5);
    kamera.updateProjectionMatrix();
    if (lys) { lys.utstyr(nett); lys.dis(ytterst); } else scene.fog = { isFog: true, color: scene.background, near: ytterst * 0.25, far: ytterst * 0.7 };
    /* Kildelaget skal kjenne omgivelsene, se viser-kilder.js. */
    deler.push(...nett);
    rot.dispatchEvent(new CustomEvent('viser:omgivelser'));
    tegn();
    return g.scene;
  }).catch((e) => {
    console.warn('Omgivelsene kunne ikke lastes. Modellen vises uten.', e);
    return null;
  });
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
  /* Lys og materialer ligger i egen fil. Uten den vises modellen i arbeidsfarger som før. */
  const lysmodul = import('./viser-lys.js').catch((e) => { console.warn('Lys og materialer kunne ikke lastes.', e); return null; });
  const [T, modell] = await Promise.all([
    import(VENDOR),
    fetch(rot.dataset.modell).then((r) => {
      if (!r.ok) throw new Error('Modelldata: ' + r.status);
      return r.json();
    }),
  ]);
  const rolig = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const si = (t) => { rot.querySelector('.viser-status').textContent = t; };
  const stil = getComputedStyle(rot);
  const farge = (navn, reserve) => (stil.getPropertyValue(navn).trim() || reserve);

  const lerret = rot.querySelector('canvas');
  const renderer = new T.WebGLRenderer({ canvas: lerret, antialias: true });
  const kvalitet = { ...velgProfil(rot, renderer.getContext()), bildetid: null, senket: 0 };
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, kvalitet.profil.piksler));
  renderer.shadowMap.enabled = true;
  /*
   * Skyggekartet tegnes bare på nytt når noe som kaster skygge er endret, se skyggesjekk
   * under. Da koster det ingenting å dreie modellen.
   */
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  const scene = new T.Scene();
  scene.background = new T.Color(farge('--flate', '#131110'));
  const kamera = new T.PerspectiveCamera(38, 16 / 9, 0.5, 800);

  const draco = new T.DRACOLoader();
  draco.setDecoderPath(DRACO);
  const laster = new T.GLTFLoader();
  laster.setDRACOLoader(draco);
  const gltf = await laster.loadAsync(rot.dataset.glb);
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
  /*
   * Koblingspunkt mot viser-lys.js, som eier materialer, bakt omgivelseslys, himmel, lyset
   * fra himmelen, tonemapping og sjø. Retningslyset "sol" over eies ikke av den filen. Den
   * leser solretningen fra scenen før hver tegning, så himmel og sjø følger sola når den flyttes.
   */
  const lys = await lysmodul.then((m) => m && m.koble({ T, rot, modell, renderer, scene, kamera, deler, kvalitet: () => kvalitet.profil }));

  /*
   * Hva som kaster skygge akkurat nå, som ett tall: lyset, kartet og hvert synlige nett
   * som kaster. Endres tallet, tegnes skyggekartet på nytt. Sjekken går gjennom scenen
   * slik rendereren gjør, og hopper over det som er skjult.
   */
  let skyggetall = 0;
  const skyggesjekk = () => {
    let h = 17;
    const med = (x) => { h = (Math.imul(h, 31) + (x | 0)) | 0; };
    const ga = (o) => {
      if (!o.visible) return;
      if (o.isLight && o.castShadow) {
        const c = o.shadow.camera;
        [o.position.x, o.position.y, o.position.z, o.target.position.x, o.target.position.y, o.target.position.z,
          c.left, c.right, c.top, c.bottom, c.near, c.far, o.shadow.bias * 1e7, o.shadow.normalBias * 1e3].forEach((x) => med(x * 100));
        med(o.shadow.mapSize.x); med(o.intensity > 0 ? 1 : 0);
      } else if (o.isMesh && o.castShadow) {
        med(o.id);
        med(o.userData.skyggeantall || 0);
        med(o.material.shadowSide === null ? 3 : o.material.shadowSide);
        med(o.material.id);
      }
      for (let i = 0; i < o.children.length; i += 1) ga(o.children[i]);
    };
    ga(scene);
    if (h !== skyggetall) { skyggetall = h; renderer.shadowMap.needsUpdate = true; }
  };

  const styring = new T.OrbitControls(kamera, lerret);
  styring.enableDamping = false;
  styring.maxPolarAngle = Math.PI * 0.485; /* aldri under terrenget */
  styring.minDistance = 3;
  styring.maxDistance = radius * 3;
  styring.zoomSpeed = 0.8;
  /*
   * To måter å styre kameraet på. Fritt: kameraet går i bane rundt et punkt. Øyehøyde:
   * kameraet står stille i et punkt i boligen, og besøkende ser seg rundt. Banepunktet
   * ligger da 10 cm foran kameraet, og dreieretningen er snudd så bildet følger fingeren.
   */
  const FRITT = { minDistance: 3, maxDistance: radius * 3, minPolarAngle: 0, maxPolarAngle: Math.PI * 0.485, enablePan: true, enableZoom: true, rotateSpeed: 1 };
  const OYE = { minDistance: 0.1, maxDistance: 0.1, minPolarAngle: Math.PI * 0.3, maxPolarAngle: Math.PI * 0.7, enablePan: false, enableZoom: false, rotateSpeed: -0.4 };
  const LOST = { minDistance: 0.01, maxDistance: Infinity, minPolarAngle: 0, maxPolarAngle: Math.PI };
  const linse = { fov: kamera.fov, near: kamera.near };
  let oye = null; /* utsiktspunktet i øyehøyde som er valgt, ellers null */
  /* Loddrett sveip skal rulle siden. Vannrett sveip roterer, to fingre zoomer. */
  lerret.style.touchAction = 'pan-y';

  let ventende = 0;
  const tegn = () => {
    if (ventende) return;
    ventende = requestAnimationFrame((na) => { ventende = 0; renderer.render(scene, kamera); maal(na); });
  };
  /*
   * Bildetid. Kommer to bilder rett etter hverandre, er avstanden mellom dem tiden ett
   * bilde tar. Lengre opphold er pauser, ikke treghet. Median av 20 bilder avgjør.
   */
  let forrigeBilde = 0;
  let maaler = false;
  const bildetider = [];
  const settKvalitet = (trinn) => {
    kvalitet.profil = PROFILER[Math.max(0, Math.min(trinn, PROFILER.length - 1))];
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, kvalitet.profil.piksler));
    rot.dispatchEvent(new CustomEvent('viser:kvalitet', { detail: { ...kvalitet.profil } }));
    tegn();
  };
  const maal = (na) => {
    const d = na - forrigeBilde;
    forrigeBilde = na;
    if (!maaler || d > 400) { bildetider.length = 0; return; }
    bildetider.push(d);
    if (bildetider.length < 20) return;
    kvalitet.bildetid = bildetider.slice().sort((a, b) => a - b)[10];
    bildetider.length = 0;
    if (!kvalitet.last && kvalitet.bildetid > TREG_BILDETID && kvalitet.profil.trinn > 0) {
      kvalitet.senket += 1;
      settKvalitet(kvalitet.profil.trinn - 1);
    }
  };
  rot.viserKvalitet = () => ({ ...kvalitet.profil, laast: kvalitet.last, bildetid: kvalitet.bildetid, senket: kvalitet.senket });
  /* Sist i rekken av det som skjer før hvert bilde: da er lys og sider satt. */
  const forBilde = scene.onBeforeRender;
  scene.onBeforeRender = function skyggerFoerTegning(...a) {
    if (forBilde) forBilde.apply(this, a);
    skyggesjekk();
  };
  rot.omgivelser = lastOmgivelser(T, laster, rot, scene, kamera, tegn, deler, lys);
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
    if (u.type === 'bygg' && u.oyehoyde) {
      const pos = fraBygg(u.bygg, u.lokal_mm);
      const mal = fraBygg(u.bygg, u.ser_mot_lokal_mm).sub(pos).setLength(OYE.minDistance).add(pos);
      return { pos, mal };
    }
    if (u.type === 'bygg') return { pos: fraBygg(u.bygg, u.lokal_mm), mal: fraBygg(u.bygg, u.ser_mot_lokal_mm) };
    const v = (u.retning_grader * Math.PI) / 180;
    const pos = new T.Vector3(midt.x + u.avstand_m * Math.sin(v), u.kote - origo.kote, midt.z - u.avstand_m * Math.cos(v));
    return { pos, mal: midt.clone() };
  };

  let animasjon = 0;
  let etterGaTil = () => {};
  const gaTil = (u, straks) => {
    cancelAnimationFrame(animasjon);
    const til = oppstilling(u);
    oye = u.oyehoyde ? u : null;
    const modus = oye ? OYE : FRITT;
    const fov = oye ? (u.synsfelt_grader || 65) : linse.fov;
    /* Nært nok til å stå inntil en vegg i øyehøyde, uten å miste dybdeoppløsning ellers. */
    kamera.near = oye ? 0.15 : linse.near;
    etterGaTil(u);
    const ferdig = () => {
      kamera.position.copy(til.pos);
      styring.target.copy(til.mal);
      kamera.fov = fov;
      kamera.updateProjectionMatrix();
      Object.assign(styring, modus);
      styring.update();
      tegn();
    };
    if (straks || rolig) { Object.assign(styring, LOST); ferdig(); return; }
    /* Grensene løses opp mens kameraet flytter seg, ellers skyver styringen det tilbake. */
    Object.assign(styring, LOST, { enablePan: false, enableZoom: false });
    const fra = { pos: kamera.position.clone(), mal: styring.target.clone(), fov: kamera.fov };
    const t0 = performance.now();
    const steg = (na) => {
      const t = Math.min((na - t0) / 900, 1);
      const k = t * t * (3 - 2 * t);
      kamera.position.lerpVectors(fra.pos, til.pos, k);
      styring.target.lerpVectors(fra.mal, til.mal, k);
      kamera.fov = fra.fov + (fov - fra.fov) * k;
      kamera.updateProjectionMatrix();
      styring.update();
      renderer.render(scene, kamera);
      maal(na);
      if (t < 1) animasjon = requestAnimationFrame(steg);
      else ferdig();
    };
    animasjon = requestAnimationFrame(steg);
  };
  /* Avbryter en kamerabevegelse og setter grensene som hører til visningen. */
  const stans = () => {
    cancelAnimationFrame(animasjon);
    Object.assign(styring, oye ? OYE : FRITT);
  };
  /* Brukes av tillegg som setter kameraet selv: ut av øyehøyde, tilbake til fri bane. */
  const friKamera = () => {
    cancelAnimationFrame(animasjon);
    oye = null;
    kamera.near = linse.near;
    kamera.fov = linse.fov;
    kamera.updateProjectionMatrix();
    Object.assign(styring, FRITT);
    etterGaTil(null);
  };

  /* Interiør: innervegger, romgulv og trapp. Lastes første gang en etasje velges. */
  const inne = [];
  const romdata = new Map();
  ((modell.interior && modell.interior.etasjer) || []).forEach((e) => {
    e.rom.forEach((r) => romdata.set(r.id, { rom: r, etasje: e }));
  });
  const romgruppe = rot.querySelector('[data-viser-romgruppe]');
  const romvelger = rot.querySelector('[data-viser-rom]');
  const rominfo = rot.querySelector('[data-viser-rominfo]');
  const harRom = !!(rot.dataset.glbInterior && romdata.size && romgruppe && romvelger && rominfo);
  let interior = null;
  const lastInterior = () => {
    if (!interior) {
      interior = laster.loadAsync(rot.dataset.glbInterior).then((g) => {
        scene.add(g.scene);
        g.scene.traverse((o) => {
          if (!o.isMesh) return;
          const [objekt, gruppe, materiale] = o.name.split('__');
          o.userData = { objekt, gruppe, materiale, eget: o.material };
          if (materiale.startsWith('rom-')) o.userData.rom = materiale.slice(4);
          /* Romgulvet på terrassen ligger i samme høyde som dekket under. Uten dette flimrer flaten. */
          if (o.userData.rom) Object.assign(o.material, { polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
          o.material.side = T.DoubleSide;
          o.castShadow = !o.userData.rom;
          o.receiveShadow = true;
          o.visible = false;
          inne.push(o);
        });
        if (lys) lys.utstyr(inne);
        rot.dispatchEvent(new CustomEvent('viser:interior')); /* kildelaget, se viser-kilder.js */
      });
    }
    return interior;
  };

  let aktivEtasje = ETASJER[0];
  let valgtRom = '';
  const markert = new T.MeshBasicMaterial({ color: farge('--sand', '#C7B287'), side: T.DoubleSide });
  const velgRom = (id) => {
    valgtRom = romdata.has(id) ? id : '';
    inne.forEach((o) => { if (o.userData.rom) o.material = o.userData.rom === valgtRom ? markert : o.userData.eget; });
    if (romvelger) romvelger.value = valgtRom;
    if (rominfo) {
      const d = romdata.get(valgtRom);
      rominfo.textContent = !d ? '' : [
        d.rom.navn + ', ' + TEKST.bolig.toLowerCase() + ' ' + d.rom.bolig + ', ' + d.etasje.navn.toLowerCase() + '.',
        modell.viser && modell.viser.vis_areal === true ? TEKST.areal + ' ' + tall(d.rom.areal_tegning, 1) + ' m² ' + TEKST.arealKilde + '.' : '',
        d.rom.takhoyde ? TEKST.takhoyde + ' ' + tall(d.rom.takhoyde / 1000, 2) + ' m.' : '',
      ].filter(Boolean).join(' ');
    }
    tegn();
  };
  const fyllRomliste = (valg) => {
    romvelger.textContent = '';
    romvelger.add(new Option(TEKST.velgRom, ''));
    modell.interior.etasjer.filter((e) => valg.inne.includes(e.id)).forEach((e) => {
      [...new Set(e.rom.map((r) => r.bolig))].forEach((bolig) => {
        const og = document.createElement('optgroup');
        og.label = TEKST.bolig + ' ' + bolig + ', ' + e.navn.toLowerCase();
        e.rom.filter((r) => r.bolig === bolig).forEach((r) => og.appendChild(new Option(r.navn, r.id)));
        romvelger.appendChild(og);
      });
    });
  };

  /* Interiøret som skal vises: etasjevalgets, eller det utsiktspunktet i øyehøyde ber om. */
  const visInne = () => {
    const grupper = oye ? (oye.interior || []) : aktivEtasje.inne;
    inne.forEach((o) => { o.visible = grupper.includes(o.userData.gruppe); });
  };
  const visEtasje = (valg) => {
    aktivEtasje = valg;
    deler.forEach((o) => {
      const g = o.userData.gruppe;
      if (g === 'ute') return;
      const dus = valg.dus.includes(g);
      o.visible = dus || valg.vis.includes(g);
      o.material = dus ? dust : o.userData.eget;
      o.castShadow = !dus && !o.userData.eget.transparent;
    });
    visInne();
    tegn();
    if (!harRom) return;
    const medRom = valg.inne.length > 0;
    romgruppe.hidden = !medRom;
    if (!medRom) { velgRom(''); return; }
    fyllRomliste(valg);
    const d = romdata.get(valgtRom);
    velgRom(d && valg.inne.includes(d.etasje.id) ? valgtRom : '');
    if (modell.viser.etasjevisning) { velg(punktgruppe, null); gaTil(modell.viser.etasjevisning); }
    if (inne.length) return;
    si(TEKST.lasterRom);
    lastInterior().then(() => {
      visInne();
      velgRom(valgtRom);
      si(TEKST.romKlar);
    }).catch((e) => { console.error(e); si(TEKST.romFeil); });
  };

  /* «Gå inn»: førstepersonsvisning inne i boligen. Ligger i egen fil, se viser-inne.js. */
  if (rot.dataset.glbInterior && romdata.size) {
    import('./viser-inne.js').then((m) => m.default({
      T, rot, flate, lerret, modell, scene, kamera, renderer, styring, deler, inne, lastInterior, fraBygg, tegn, rolig, si, velgRom,
      stans: () => cancelAnimationFrame(animasjon),
    })).catch((e) => console.error(e));
  }

  /* Knappene */
  const punktgruppe = rot.querySelector('[data-viser-utsikt]');
  const etasjegruppe = rot.querySelector('[data-viser-etasjer]');
  const punkter = modell.viser.utsiktspunkt;
  punkter.filter((u) => !u.oyehoyde).forEach((u) => {
    const b = knapp(u.navn, punktgruppe);
    b.dataset.id = u.id;
    b.addEventListener('click', () => { velg(punktgruppe, b); gaTil(u); });
  });
  /* Utsikt fra boligen: faste punkter i øyehøyde, valgt i en liste. */
  const oyepunkter = punkter.filter((u) => u.oyehoyde && u.type === 'bygg');
  let oyevelger = null;
  if (oyepunkter.length) {
    const g = document.createElement('div');
    g.className = 'viser-gruppe viser-oye';
    const l = document.createElement('label');
    l.className = 'viser-navn';
    l.htmlFor = 'viser-oyevalg-' + Math.random().toString(36).slice(2, 7);
    l.textContent = TEKST.utsikt;
    oyevelger = document.createElement('select');
    oyevelger.className = 'viser-velger';
    oyevelger.id = l.htmlFor;
    oyevelger.add(new Option(TEKST.velgUtsikt, ''));
    const navn = modell.viser.bygg_navn || {};
    [...new Set(oyepunkter.map((u) => u.bygg))].forEach((id) => {
      const og = document.createElement('optgroup');
      og.label = navn[id] || id;
      oyepunkter.filter((u) => u.bygg === id).forEach((u) => og.appendChild(new Option(u.navn, u.id)));
      oyevelger.appendChild(og);
    });
    const h = document.createElement('p');
    h.className = 'viser-note';
    h.id = oyevelger.id + '-hjelp';
    h.textContent = TEKST.utsiktHjelp;
    oyevelger.setAttribute('aria-describedby', h.id);
    g.append(l, oyevelger, h);
    punktgruppe.closest('.viser-gruppe').after(g);
    oyevelger.addEventListener('change', () => {
      const u = oyepunkter.find((q) => q.id === oyevelger.value);
      if (!u) { gaTil(punkter.find((q) => q.id === modell.viser.standard) || punkter[0]); return; }
      velg(punktgruppe, null);
      gaTil(u);
    });
  }
  /*
   * Kalles hver gang kameraet sendes til et punkt. I øyehøyde vises hele bygget med tak,
   * og interiøret punktet ber om. Glasset gjøres klarere så en ser ut gjennom det.
   */
  etterGaTil = (u) => {
    if (oyevelger) oyevelger.value = u && u.oyehoyde ? u.id : '';
    if (oye && aktivEtasje !== ETASJER[0]) {
      velg(etasjegruppe, etasjegruppe.querySelector('button'));
      const p = oye;
      visEtasje(ETASJER[0]); /* kan ikke sende kameraet et annet sted: valget har ikke interiør */
      oye = p;
    }
    deler.forEach((o) => {
      const m = o.userData.eget;
      if (!m.transparent) return;
      if (m.userData.alfa === undefined) m.userData.alfa = m.opacity;
      m.opacity = oye ? Math.min(m.userData.alfa, 0.12) : m.userData.alfa;
    });
    if (oye && (oye.interior || []).length && harRom && !inne.length) {
      lastInterior().then(() => { visInne(); tegn(); }).catch((e) => console.error(e));
    }
    visInne();
  };
  ETASJER.forEach((valg, i) => {
    const b = knapp(valg.navn, etasjegruppe);
    b.addEventListener('click', () => { velg(etasjegruppe, b); visEtasje(valg); });
    if (i === 0) b.setAttribute('aria-pressed', 'true');
  });
  if (harRom) {
    romvelger.addEventListener('change', () => velgRom(romvelger.value));
    /* Et trykk uten drag velger rommet under pekeren. */
    const stråle = new T.Raycaster();
    const peker = new T.Vector2();
    let ned = null;
    lerret.addEventListener('pointerdown', (e) => { ned = { x: e.clientX, y: e.clientY }; });
    lerret.addEventListener('pointerup', (e) => {
      if (!ned || Math.hypot(e.clientX - ned.x, e.clientY - ned.y) > 6) return;
      const r = lerret.getBoundingClientRect();
      peker.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      stråle.setFromCamera(peker, kamera);
      const treff = stråle.intersectObjects(inne.filter((o) => o.userData.rom && o.visible), false)[0];
      if (treff) velgRom(treff.object.userData.rom);
    });
  }
  /* Når besøkende selv flytter kameraet, står ingen utsiktspunkt lenger valgt. */
  styring.addEventListener('start', () => { stans(); if (!oye) velg(punktgruppe, null); });

  /* Tastatur: piltaster roterer, pluss og minus zoomer. */
  const kule = new T.Spherical();
  const forskyvning = new T.Vector3();
  lerret.addEventListener('keydown', (e) => {
    const steg = (Math.PI / 24) * (oye ? -1 : 1); /* i øyehøyde dreier pilene blikket, ikke banen */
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
    stans();
    if (!oye) velg(punktgruppe, null);
    kule.phi = Math.min(Math.max(kule.phi, 0.05, styring.minPolarAngle), styring.maxPolarAngle);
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
  rot.viser = { renderer, scene, kamera, styring, gaTil, punkter, inne, velgRom };

  /* Koblingspunkt for tillegg, i dag assets/3d/viser-kommentar.js. */
  rot.viserTillegg = { ...rot.viser, T, rot, modell, lerret, tegn, etasjer: ETASJER, etasje: () => aktivEtasje, rom: () => valgtRom,
    sol, midt, radius, deler, fraBygg, friKamera, oye: () => oye, kvalitet: () => kvalitet.profil, settKvalitet };
  rot.dispatchEvent(new CustomEvent('viser:klar', { detail: rot.viserTillegg }));
  /* 360-bilder ligger i egen fil. Bildene lastes først når besøkende velger et ståsted. */
  if (modell.viser.panorama) import('./viser-360.js').then((m) => m.koble(rot.viserTillegg)).catch((e) => console.error(e));
  /* Kildelaget ligger i egen fil og kobles på her. */
  /* Sol og skygge ligger i egen fil. Den styrer retningslyset og skyggekartet. */
  import('./viser-sol.js').then((m) => m.koble(rot.viserTillegg)).catch((e) => console.error(e));
  import('./viser-kilder.js').then((m) => m.koble({ T, rot, modell, kamera, lerret, deler, inne, tegn })).catch((e) => console.error(e));

  /*
   * Steg to og tre. Modellen kan brukes nå. Teksturer og himmel hentes ved siden av
   * omgivelsene, og trærne når omgivelsene er på plass. rot.viserAlt er ferdig når alt er
   * lastet, eller har falt ut. Bildetiden måles først da, så lasting ikke regnes som treghet.
   */
  const detaljer = lys ? lys.detaljer(tegn).catch((e) => console.warn('Teksturene kunne ikke lastes.', e)) : Promise.resolve();
  const traer = !rot.dataset.traer ? Promise.resolve() : rot.omgivelser
    .then(() => import('./viser-traer.js'))
    .then((m) => m.koble({ T, rot, modell, renderer, scene, kamera, deler, tegn, laster, lys, midt, sol, kvalitet: () => kvalitet.profil }))
    .then((t) => t.modeller)
    .catch((e) => console.warn('Trærne kunne ikke lastes. Vegetasjonen vises som kronetak.', e));
  /* Lav vegetasjon nær kameraet: lyngtuer og gresstuer. Trenger terrengkartet og trefila, og er ikke nødvendig for resten. */
  const lavvekst = !rot.dataset.traer || !lys ? Promise.resolve() : Promise.all([traer, detaljer])
    .then(() => import('./viser-lavvekst.js'))
    .then((m) => m.koble({ T, rot, modell, renderer, scene, kamera, deler, tegn, lys, midt, kvalitet: () => kvalitet.profil }))
    .catch((e) => console.warn('Lav vegetasjon kunne ikke lastes. Bakken vises uten tuer.', e));
  rot.viserAlt = Promise.all([rot.omgivelser, detaljer, traer, lavvekst]).then(() => {
    tegn();
    setTimeout(() => { maaler = true; }, 1500);
  });
}

document.querySelectorAll('[data-viser]').forEach(init);
