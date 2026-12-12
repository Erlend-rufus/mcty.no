/*
 * Lys og materialer i MCTY 3D-viser.
 *
 * Eier: overflatene (materialene), det bakte omgivelseslyset, himmelen, lyset fra
 * himmelen, tonemapping og sjøen. Eier ikke sola: retningslyset settes opp i viser.js
 * og kan flyttes av andre. Denne filen leser retningen fra scenen før hver tegning
 * (se synk), så himmel, dis og sjø følger sola uten at noen trenger å si fra.
 *
 * Alt her er illustrasjon. Fargene på huset er arbeidsfargene fra GLB-filen og endres
 * ikke. Bordstrukturen i kledningen, speilingen i glasset, fargespillet i terrenget og
 * krusningene på sjøen er lagt på i nettleseren for at modellen skal leses som et sted.
 * Ingen av dem er materialvalg, og ingen av dem ligger i GLB-filene.
 *
 * Det bakte omgivelseslyset ligger i GLB-filene som hjørneattributtet _AO, laget av
 * docs/3d-geitevikja/tools/bak_ao.py. Det demper bare lyset fra himmelen, aldri sola.
 *
 * Kobles til fra viser.js med koble(). Vendor-pakken har ikke ShaderMaterial, Mesh
 * eller teksturer, så overflatene er standardmaterialene fra GLB-filen med tillegg i
 * onBeforeCompile, og himmelen er et nett bygget med klassene til et lastet nett.
 */

/* NeutralToneMapping i three r187. Konstanten er ikke med i vendor-pakken. */
const NOYTRAL_TONEMAPPING = 7;

/*
 * Farger utenom huset, i sRGB. Terrengfargen gjelder både tomtas terreng og terrenget
 * rundt, så de møtes uten skille. Ingen av dem har kilde, se FASE8-lys-materialer.md.
 */
const PALETT = {
  lyng: '#77754d',
  gress: '#8b8c5f',
  berg: '#a09c94',
  grus: '#918d84',
  bunn: '#3f4a45',
  vegetasjon: '#5f6d50',
  vegetasjonLys: '#75815d',
  nabovegg: '#c2beb6',
  nabotak: '#7b7a78',
  sjo: '#1f4254',
  senit: '#6f9ccb',
  horisont: '#d3dde4',
  horisontLav: '#ecd2b4',
  bakkedis: '#9aa39c',
  solskinn: '#fff1d6',
  himmellys: '#e6eef8',
  bakkelys: '#8a8372',
};

const INNSTILLING = {
  eksponering: 1.0,
  himmellys: 1.35,      /* styrken på lyset fra himmelen ved høy sol */
  aoMin: 0.22,          /* så mye av himmellyset som er igjen der hjørnet er helt inneklemt */
  bordbredde: 0.148,    /* meter. Illustrasjon: tegningene oppgir ikke bordbredde */
  sjoAlfa: 0.86,
};

/* Felles for alle overflatene: himmelen som funksjon av retning, og støy. */
const FELLES = /* glsl */`
uniform vec3 uSol;
uniform vec3 uSenit;
uniform vec3 uHorisont;
uniform vec3 uBakkedis;
uniform vec3 uSolskinn;
uniform float uHav;
varying vec3 vVerden;
float lysHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float lysStoy(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(lysHash(i), lysHash(i + vec2(1.0, 0.0)), f.x), mix(lysHash(i + vec2(0.0, 1.0)), lysHash(i + vec2(1.0, 1.0)), f.x), f.y);
}
vec3 lysHimmel(vec3 d) {
  vec3 c = mix(uHorisont, uSenit, pow(clamp(d.y, 0.0, 1.0), 0.6));
  c = mix(c, uBakkedis, smoothstep(0.0, -0.22, d.y));
  float s = max(dot(d, uSol), 0.0);
  return c + uSolskinn * (pow(s, 12.0) * 0.18 + pow(s, 160.0) * 0.5) * step(-0.05, d.y);
}
`;

const VERTEX_PARS = /* glsl */`
#ifdef LYS_AO
attribute float _ao;
varying float vAo;
#endif
varying vec3 vVerden;
`;
const VERTEX = /* glsl */`
#ifdef LYS_AO
vAo = _ao;
#endif
vVerden = (modelMatrix * vec4(transformed, 1.0)).xyz;
`;

/* Det bakte omgivelseslyset demper lyset fra himmelen. Sola (directDiffuse) røres ikke. */
const AO = /* glsl */`
#ifdef LYS_AO
{
  float lysAo = mix(uAoMin, 1.0, vAo);
  reflectedLight.indirectDiffuse *= lysAo;
  reflectedLight.indirectSpecular *= lysAo;
}
#endif
`;

/* Farge per overflate. Settes inn etter at normalen er kjent, før lyset regnes. */
const FARGE = {
  /* Terreng: lyng og gress etter støy, berg der høydemodellen er bratt, mørkere mot sjøen. */
  terreng: /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  float kote = vVerden.y - uHav;
  float grov = lysStoy(vVerden.xz * 0.045);
  float middels = lysStoy(vVerden.xz * 0.21 + 17.0);
  float fin = lysStoy(vVerden.xz * 1.7 + 5.0);
  float naer = 1.0 - smoothstep(0.15, 0.6, fwidth(vVerden.x) + fwidth(vVerden.z));
  vec3 c = mix(uLyng, uGress, smoothstep(0.3, 0.75, grov * 0.65 + middels * 0.35));
  c *= 1.0 + (fin - 0.5) * 0.16 * naer;
  float berg = smoothstep(0.10, 0.27, 1.0 - nV.y + (middels - 0.5) * 0.07);
  berg = max(berg, 0.8 * smoothstep(0.58, 0.72, lysStoy(vVerden.xz * 0.07 + 41.0) * 0.7 + middels * 0.3));
  c = mix(c, uBerg * (0.9 + 0.2 * middels), berg);
  c = mix(c, uBerg * 0.72, 1.0 - smoothstep(0.3, 1.5, kote + (middels - 0.5) * 0.6));
  c = mix(c, uBunn, smoothstep(0.0, -1.2, kote));
  diffuseColor.rgb = c;
}
`,
  /* Planert flate på tomta: grus i samme gråtone som berget rundt, med svak kornstruktur. */
  plata: /* glsl */`
{
  float naer = 1.0 - smoothstep(0.15, 0.6, fwidth(vVerden.x) + fwidth(vVerden.z));
  diffuseColor.rgb = uGrus * (1.0 + (lysStoy(vVerden.xz * 2.3) - 0.5) * 0.12 * naer + (lysStoy(vVerden.xz * 0.2) - 0.5) * 0.06);
}
`,
  vegetasjon: /* glsl */`
{
  float t = lysStoy(vVerden.xz * 0.16 + 3.0) * 0.6 + lysStoy(vVerden.xz * 0.7) * 0.4;
  diffuseColor.rgb = mix(uVeg, uVegLys, smoothstep(0.25, 0.8, t));
}
`,
  /* Bygg utenfor tomta: lys vegg og mørkere tak, så volumene kan skilles fra hverandre. */
  nabobygg: /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  diffuseColor.rgb = mix(uNabovegg, uNabotak, smoothstep(0.5, 0.7, nV.y));
}
`,
  /*
   * Stående kledning: en mørk fuge mellom bordene og litt ulik tone fra bord til bord.
   * Tonen svinger likt opp og ned, så snittet er arbeidsfargen. Mønsteret tones ut når
   * bordene blir smalere enn et par piksler.
   */
  kledning: /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  if (abs(nV.y) < 0.5) {
    vec2 langs = normalize(vec2(-nV.z, nV.x));
    float u = dot(vVerden.xz, langs) / uBord;
    float px = fwidth(u);
    float vis = 1.0 - smoothstep(0.22, 0.65, px);
    float f = fract(u);
    float fuge = 1.0 - smoothstep(0.0, 0.05 + px, min(f, 1.0 - f));
    float tone = (lysHash(vec2(floor(u), floor(langs.x * 3.0 + langs.y * 7.0))) - 0.5) * 0.11;
    float aare = (lysStoy(vec2(u * 7.0, vVerden.y * 0.8)) - 0.5) * 0.05;
    diffuseColor.rgb *= 1.0 + vis * (tone + aare - fuge * 0.24);
  }
}
`,
  /* Sjøen: krusninger som små utslag i normalen. Står stille, viseren tegner bare ved endring. */
  sjo: /* glsl */`
{
  vec2 p = vVerden.xz;
  float avstand = length(vVerden - cameraPosition);
  float demp = 1.0 / (1.0 + avstand * 0.015);
  vec2 e = vec2(0.35, 0.0);
  vec2 q = p * 0.42 + 9.0;
  vec2 r = p * 0.085;
  vec2 g = vec2(lysStoy(q + e.xy) - lysStoy(q - e.xy), lysStoy(q + e.yx) - lysStoy(q - e.yx)) * 0.55
         + vec2(lysStoy(r + e.xy) - lysStoy(r - e.xy), lysStoy(r + e.yx) - lysStoy(r - e.yx)) * 0.9;
  vec3 nB = normalize(vec3(-g.x * demp, 1.0, -g.y * demp));
  normal = normalize((viewMatrix * vec4(nB, 0.0)).xyz);
}
`,
};

/* Speiling av himmelen i glass og sjø. Settes inn rett før fargen skrives ut. */
const speil = (f0, potens, styrke) => /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  vec3 inn = normalize(vVerden - cameraPosition);
  if (dot(inn, nV) > 0.0) nV = -nV;
  float fres = ${f0.toFixed(3)} + ${(1 - f0).toFixed(3)} * pow(1.0 - clamp(dot(-inn, nV), 0.0, 1.0), ${potens.toFixed(1)});
  outgoingLight = outgoingLight * (1.0 - fres) + lysHimmel(reflect(inn, nV)) * fres * ${styrke.toFixed(2)};
  diffuseColor.a = mix(diffuseColor.a, 1.0, fres);
}
`;
const SPEIL = {
  glass: speil(0.16, 4.0, 1.0),
  rekkverk: speil(0.08, 4.0, 1.0),
  sjo: speil(0.03, 5.0, 1.0),
};

/* Materialnavn i GLB-filene (tredje ledd i nodenavnet) til overflatetype her. */
const TYPE = { terreng: 'terreng', fjernterreng: 'terreng', plata: 'plata', vegetasjon: 'vegetasjon', nabobygg: 'nabobygg',
  kledning: 'kledning', glass: 'glass', rekkverk: 'rekkverk', sjo: 'sjo' };
const MYKE = ['terreng', 'plata'];   /* i husfilen: delte hjørner, skal ha myke normaler */

export function koble({ T, rot, modell, renderer, scene, kamera, deler }) {
  const farge = (navn) => new T.Color(PALETT[navn]);
  const u = {
    uSol: { value: new T.Vector3(0, 1, 0) },
    uSenit: { value: farge('senit') },
    uHorisont: { value: farge('horisont') },
    uBakkedis: { value: farge('bakkedis') },
    uSolskinn: { value: farge('solskinn') },
    uHav: { value: -modell.modellorigo.kote },
    uAoMin: { value: INNSTILLING.aoMin },
    uBord: { value: INNSTILLING.bordbredde },
    uLyng: { value: farge('lyng') },
    uGress: { value: farge('gress') },
    uBerg: { value: farge('berg') },
    uGrus: { value: farge('grus') },
    uBunn: { value: farge('bunn') },
    uVeg: { value: farge('vegetasjon') },
    uVegLys: { value: farge('vegetasjonLys') },
    uNabovegg: { value: farge('nabovegg') },
    uNabotak: { value: farge('nabotak') },
  };
  const dag = { senit: farge('senit'), horisont: farge('horisont'), lav: farge('horisontLav'), bakkedis: farge('bakkedis') };

  renderer.toneMapping = NOYTRAL_TONEMAPPING;
  renderer.toneMappingExposure = INNSTILLING.eksponering;

  /* Lyset fra himmelen. Hemisfærelyset fra viser.js gjenbrukes, sola røres ikke. */
  let himmellys = null;
  scene.traverse((o) => { if (o.isHemisphereLight) himmellys = o; });
  if (himmellys) {
    himmellys.color.set(PALETT.himmellys);
    himmellys.groundColor.set(PALETT.bakkelys);
  }

  /* Ett materiale kan deles av flere nett. Tillegget legges på én gang per materiale. */
  const utstyrMateriale = (m, type, medAo) => {
    if (m.userData.lys) return;
    m.userData.lys = type || 'ao';
    const nokkel = 'lys-' + (type || '') + (medAo ? '-ao' : '');
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, u);
      const def = medAo ? '#define LYS_AO\n' : '';
      s.vertexShader = def + s.vertexShader
        .replace('#include <common>', '#include <common>\n' + VERTEX_PARS)
        .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERTEX);
      let f = def + s.fragmentShader
        .replace('#include <common>', '#include <common>\n' + FELLES + PARS_FRAGMENT)
        .replace('#include <aomap_fragment>', '#include <aomap_fragment>\n' + AO);
      if (FARGE[type]) f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + FARGE[type]);
      if (SPEIL[type]) f = f.replace('#include <opaque_fragment>', SPEIL[type] + '\n#include <opaque_fragment>');
      s.fragmentShader = f;
    };
    m.customProgramCacheKey = () => nokkel;
    if (type === 'kledning') m.roughness = 0.82;
    if (type === 'glass' || type === 'rekkverk') m.roughness = 0.08;
    if (type === 'sjo') {
      m.color.set(PALETT.sjo);
      m.roughness = 0.22;
      m.transparent = true;
      m.opacity = INNSTILLING.sjoAlfa;
      m.depthWrite = false;
    }
    m.needsUpdate = true;
  };

  /* Gjør et sett nett klare. Kalles for husfilen her, og fra viser.js for omgivelser og interiør. */
  const utstyr = (nett) => {
    nett.forEach((o) => {
      const m = o.userData.eget || o.material;
      if (!m || !m.isMeshStandardMaterial) return;
      const navn = o.userData.materiale || '';
      const medAo = !!o.geometry.attributes._ao;
      if (MYKE.includes(navn) && o.userData.objekt !== 'omgivelser') {
        o.geometry.computeVertexNormals();
        m.flatShading = false;
      }
      utstyrMateriale(m, TYPE[navn], medAo);
    });
  };
  utstyr(deler);

  /* Himmelen: en boks rundt kameraet som tegnes bakerst. Klassene lånes av et lastet nett. */
  let himmel = null;
  const mal = deler.find((o) => o.isMesh);
  if (mal) {
    const Nett = mal.constructor;
    const Geometri = mal.geometry.constructor;
    const Attributt = mal.geometry.attributes.position.constructor;
    const g = new Geometri();
    const p = [];
    for (let i = 0; i < 8; i += 1) p.push(i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1);
    g.setAttribute('position', new Attributt(new Float32Array(p), 3));
    g.setIndex([0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3]);
    const m = new T.MeshBasicMaterial({ side: T.DoubleSide, depthWrite: false, fog: false });
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, u);
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vVerden;')
        .replace('#include <project_vertex>', 'vVerden = position;\nvec4 mvPosition = vec4(mat3(viewMatrix) * position, 1.0);\ngl_Position = projectionMatrix * mvPosition;\ngl_Position.z = gl_Position.w;');
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', '#include <common>\n' + FELLES)
        .replace('#include <color_fragment>', 'diffuseColor.rgb = lysHimmel(normalize(vVerden));');
    };
    m.customProgramCacheKey = () => 'lys-himmel';
    himmel = new Nett(g, m);
    himmel.name = 'himmel';
    himmel.frustumCulled = false;
    himmel.renderOrder = -1000;
    himmel.raycast = () => {};          /* trykk på himmelen skal ikke treffe noe */
    scene.add(himmel);
  }

  /*
   * Følger sola. Leser retningslyset i scenen, og lar himmel, dis og himmellys følge
   * solhøyden: lav sol gir varmere horisont, sol under horisonten gir skumring.
   * Kjøres før hver tegning. Kan også kalles direkte: rot.viserLys.synk().
   */
  const retning = new T.Vector3();
  const synk = () => {
    let sol = null;
    scene.traverse((o) => { if (o.isDirectionalLight && !sol) sol = o; });
    if (sol) retning.copy(sol.position).sub(sol.target.position).normalize();
    else retning.set(0, 1, 0);
    u.uSol.value.copy(retning);
    const h = retning.y;
    const lys = Math.min(Math.max((h + 0.12) / 0.3, 0), 1);
    const dagslys = 0.1 + 0.9 * lys * lys * (3 - 2 * lys);
    const lav = (1 - Math.min(Math.max(h / 0.4, 0), 1)) * lys;
    u.uSenit.value.copy(dag.senit).multiplyScalar(dagslys);
    u.uHorisont.value.copy(dag.horisont).lerp(dag.lav, lav * 0.8).multiplyScalar(dagslys);
    u.uBakkedis.value.copy(dag.bakkedis).multiplyScalar(dagslys);
    u.uSolskinn.value.set(PALETT.solskinn).multiplyScalar(sol && sol.visible ? Math.min(sol.intensity, 2) / 2 * lys : 0);
    if (himmellys) himmellys.intensity = INNSTILLING.himmellys * dagslys;
    scene.background.copy(u.uHorisont.value);
    if (scene.fog) scene.fog.color.copy(u.uHorisont.value);
  };
  const forrige = scene.onBeforeRender;
  scene.onBeforeRender = function lysFoerTegning(...a) {
    if (forrige) forrige.apply(this, a);
    synk();
  };

  /* Dis: terrenget tones mot horisontfargen med avstanden. Fog-klassen er ikke med i vendor-pakken. */
  const dis = (ytterst) => {
    scene.fog = { isFog: true, color: new T.Color(), near: Math.min(250, ytterst * 0.1), far: ytterst * 0.95 };
    synk();
  };
  synk();

  /* Koblingspunkt for andre tillegg, og for kontroll i nettleseren. */
  rot.viserLys = { synk, utstyr, dis, himmel, himmellys, uniformer: u, innstilling: INNSTILLING, palett: PALETT };
  return rot.viserLys;
}

const PARS_FRAGMENT = /* glsl */`
#ifdef LYS_AO
varying float vAo;
#endif
uniform float uAoMin;
uniform float uBord;
uniform vec3 uLyng;
uniform vec3 uGress;
uniform vec3 uBerg;
uniform vec3 uGrus;
uniform vec3 uBunn;
uniform vec3 uVeg;
uniform vec3 uVegLys;
uniform vec3 uNabovegg;
uniform vec3 uNabotak;
`;
