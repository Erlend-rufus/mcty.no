// Testbilde for web-ressursene i assets/3d/bibliotek/. Verktøy, ikke en del av nettsidene.
// Kjøres av webtest.mjs, som serverer repo-roten og three.js (full utgave) fra node_modules.
// Viser hvordan ressursene er ment brukt: verdensprojiserte materialer (GLB-filene har ingen UV),
// terreng etter splat-kartet, trær som instanser i tre LOD-nivåer, himmel som lys og bakgrunn.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';

const q = new URLSearchParams(location.search);
const BIB = '/assets/3d/bibliotek/';
const json = (u) => fetch(u).then((r) => r.json());
const tl = new THREE.TextureLoader();
function tekstur(u, farge) {
  const t = tl.load(u);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = farge ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 8;
  return t;
}

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = Number(q.get('eksponering') || 0.55);
renderer.shadowMap.enabled = q.get('skygge') !== '0';
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();

const [modell, mat, himmel, traer, terr, plassering] = await Promise.all([
  json('/data/geitevikja.modell.json'), json(BIB + 'materialer/materialer.json'), json(BIB + 'himmel/himmel.json'),
  json(BIB + 'traer/traer.json'), json(BIB + 'terreng/terreng.json'), json('./traer-test.json'),
]);
const M = mat.materialer;

// Verdensprojeksjon: tekstur lagt ut i meter fra tre kanter, blandet etter flatenormalen.
// Felles shaderkode for hus og terreng. vVerden og vVerdenN settes i vertexshaderen.
const VERTEX = (s) => s
  .replace('#include <common>', '#include <common>\nvarying vec3 vVerden;')
  .replace('#include <fog_vertex>', `#include <fog_vertex>
    vec4 vp = vec4(transformed, 1.0);
    #ifdef USE_INSTANCING
      vp = instanceMatrix * vp;
    #endif
    vVerden = (modelMatrix * vp).xyz;`);
const TRI = `
  varying vec3 vVerden;
  // GLB-filene har ikke normaler (flat skyggelegging), så flatenormalen regnes fra posisjonen.
  vec3 verdenN() { return normalize(cross(dFdx(vVerden), dFdy(vVerden))); }
  vec4 tri(sampler2D t, float flis) {
    vec3 w = pow(abs(verdenN()), vec3(6.0)); w /= (w.x + w.y + w.z);
    vec3 p = vVerden / flis;
    return texture2D(t, p.zy) * w.x + texture2D(t, vec2(p.x, -p.z)) * w.y + texture2D(t, p.xy) * w.z;
  }
  vec3 boy(vec3 n, vec3 d, float s) {   // bøyer normalen med et normalkart lagt ovenfra
    vec3 wn = normalize(inverseTransformDirection(n, viewMatrix) + vec3(d.x, 0.0, -d.y) * s);
    return normalize((viewMatrix * vec4(wn, 0.0)).xyz);
  }`;

function flate(navn, { ovenfra = false } = {}) {
  const m = M[navn];
  const u = {
    tFarge: { value: tekstur(BIB + 'materialer/' + m.filer.farge, true) },
    tNormal: { value: tekstur(BIB + 'materialer/' + m.filer.normal, false) },
    tRuhet: { value: tekstur(BIB + 'materialer/' + m.filer.ruhet, false) },
    flis: { value: m.flis_m },
  };
  const mt = new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0, side: THREE.DoubleSide });
  mt.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = VERTEX(sh.vertexShader);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D tFarge, tNormal, tRuhet; uniform float flis;' + TRI)
      .replace('#include <map_fragment>', 'diffuseColor.rgb = tri(tFarge, flis).rgb;')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = tri(tRuhet, flis).g;')
      .replace('#include <normal_fragment_maps>', ovenfra
        ? 'normal = boy(normal, texture2D(tNormal, vec2(vVerden.x, -vVerden.z) / flis).xyz * 2.0 - 1.0, 1.0);'
        : 'vec3 fl = tri(tFarge, flis * 1.0).rgb; normal = normalize(normal - 0.6 * vec3(dFdx(fl.g), dFdy(fl.g), 0.0) * 8.0);');
  };
  mt.customProgramCacheKey = () => navn + ovenfra;
  return mt;
}

function terreng() {
  const navn = ['berg', 'lyng', 'gress', 'mose', 'fjaere'];
  const u = { tSplat: { value: tl.load(BIB + 'terreng/' + terr.splat) },
    splatVS: { value: new THREE.Vector3(terr.vest - modell.modellorigo.utm[0], terr.sor - modell.modellorigo.utm[1], terr.side_m) },
    flis: { value: navn.map((n) => M[n].flis_m) } };
  u.tSplat.value.colorSpace = THREE.NoColorSpace;
  navn.forEach((n, i) => { u['tF' + i] = { value: tekstur(BIB + 'materialer/' + M[n].filer.farge, true) }; });
  u.tN0 = { value: tekstur(BIB + 'materialer/' + M.berg.filer.normal, false) };
  u.tN1 = { value: tekstur(BIB + 'materialer/' + M.lyng.filer.normal, false) };
  const mt = new THREE.MeshStandardMaterial({ roughness: 0.92, metalness: 0 });
  mt.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = VERTEX(sh.vertexShader);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform sampler2D tSplat, tF0, tF1, tF2, tF3, tF4, tN0, tN1; uniform vec3 splatVS; uniform float flis[5];${TRI}
        float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float stoy(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
          return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
        vec5vekt`)
      .replace('vec5vekt', 'float wB, wL, wG, wM, wF;')
      .replace('#include <map_fragment>', `
        // x øst, z sør i glTF. Kartet har nord øverst.
        vec2 kuv = vec2((vVerden.x - splatVS.x) / splatVS.z, 1.0 - (-vVerden.z - splatVS.y) / splatVS.z);
        vec3 sp = texture2D(tSplat, vec2(kuv.x, 1.0 - kuv.y)).rgb;
        float st = stoy(vVerden.xz * 0.35) * 0.6 + stoy(vVerden.xz * 1.3) * 0.4 - 0.5;
        float helning = degrees(acos(clamp(abs(verdenN().y), 0.0, 1.0)));
        wF = 1.0 - smoothstep(0.4, 1.4, vVerden.y + 0.3 * st);
        wB = max(sp.r, smoothstep(22.0, 38.0, helning + 10.0 * st)) + st * 0.5;
        wG = sp.g; wM = sp.b; wL = max(0.0, 1.0 - sp.r - sp.g - sp.b) + 0.15;
        wB = pow(max(wB, 0.0), 2.5); wL = pow(wL, 2.5); wG = pow(wG, 2.5); wM = pow(wM, 2.5);
        float tot = wB + wL + wG + wM + 1e-4; float t = (1.0 - wF) / tot; wB *= t; wL *= t; wG *= t; wM *= t;
        vec2 p = vec2(vVerden.x, -vVerden.z);
        vec3 c = tri(tF0, flis[0]).rgb * wB + texture2D(tF1, p / flis[1]).rgb * wL + texture2D(tF2, p / flis[2]).rgb * wG
               + texture2D(tF3, p / flis[3]).rgb * wM + tri(tF4, flis[4]).rgb * wF;
        diffuseColor.rgb = c * (0.72 + 0.56 * stoy(vVerden.xz * 0.045));`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(0.92, 0.5, wF);')
      .replace('#include <normal_fragment_maps>', `
        vec3 dn = (texture2D(tN0, p / flis[0]).xyz * 2.0 - 1.0) * (wB + wF) + (texture2D(tN1, p / flis[1]).xyz * 2.0 - 1.0) * (wL + wG + wM);
        normal = boy(normal, dn, 1.0);`);
  };
  return mt;
}

function sjo() {
  const m = M.sjo;
  const u = { tN: { value: tekstur(BIB + 'materialer/' + m.filer.normal, false) } };
  const mt = new THREE.MeshStandardMaterial({ color: new THREE.Color().setRGB(...m.tone_lin), roughness: m.ruhet, metalness: 0 });
  mt.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = VERTEX(sh.vertexShader);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D tN;' + TRI)
      .replace('#include <normal_fragment_maps>', `
        vec2 p = vec2(vVerden.x, -vVerden.z);
        vec3 dn = (texture2D(tN, p / ${m.flis_m.toFixed(1)}).xyz + texture2D(tN, mat2(0.62, 0.78, -0.78, 0.62) * p / ${m.flis2_m.toFixed(1)}).xyz) - 1.0;
        normal = boy(normal, dn, ${m.normalstyrke.toFixed(2)});`);
  };
  return mt;
}

// ---- himmel
const hnavn = q.get('himmel') || 'ettermiddag';
const hm = himmel.himler[hnavn];
const solAsimut = Number(q.get('sol') || 255);
const pm = new THREE.PMREMGenerator(renderer);
const [lys, bak] = await Promise.all([
  new RGBELoader().loadAsync(BIB + 'himmel/' + hm.lys), tl.loadAsync(BIB + 'himmel/' + hm.bakgrunn)]);
lys.mapping = bak.mapping = THREE.EquirectangularReflectionMapping;
bak.colorSpace = THREE.SRGBColorSpace;
scene.environment = pm.fromEquirectangular(lys).texture;
scene.background = bak;
if (hm.sol) {
  // three.js: u = 0,5 ligger mot -z etter en kvart omdreining, se equirect-oppslaget. Vi finner
  // dreiningen ved å sammenligne ønsket asimut med der sola står i bildet.
  const iBilde = (hm.sol.u - 0.5) * 2 * Math.PI;       // vinkel fra bildets midte
  const onsket = THREE.MathUtils.degToRad(solAsimut);   // fra nord (-z), med klokka
  const rot = -(onsket - iBilde) + Math.PI / 2;
  scene.environmentRotation.y = scene.backgroundRotation.y = rot;
  const h = THREE.MathUtils.degToRad(hm.sol.hoyde_grader);
  const sol = new THREE.DirectionalLight(new THREE.Color().setRGB(...hm.sol.farge), Math.max(...hm.sol.styrke_rgb));
  sol.position.set(Math.sin(onsket) * Math.cos(h), Math.sin(h), -Math.cos(onsket) * Math.cos(h)).multiplyScalar(300);
  sol.castShadow = true;
  sol.shadow.mapSize.set(4096, 4096);
  const c = sol.shadow.camera; c.left = c.bottom = -110; c.right = c.top = 110; c.near = 50; c.far = 600;
  sol.shadow.bias = -0.0006; sol.shadow.normalBias = 0.05;
  scene.add(sol);
}

// ---- modell
const draco = new DRACOLoader().setDecoderPath('/assets/3d/vendor/draco/');
const gl = new GLTFLoader().setDRACOLoader(draco);
const [hus, omg] = await Promise.all([gl.loadAsync('/assets/3d/geitevikja.glb'), gl.loadAsync('/assets/3d/geitevikja-omgivelser.glb')]);
const mats = { terreng: terreng(), fjernterreng: null, plata: flate('grus', { ovenfra: true }), sjo: sjo(),
  kledning: flate('kledning'), mork: flate('mork'), tak: flate('tak', { ovenfra: true }), betong: flate('betong'),
  mur: flate('mur'), dekke: flate('dekke', { ovenfra: true }), sokkel: flate('sokkel') };
mats.fjernterreng = mats.terreng;
const boks = new THREE.Box3();
for (const g of [hus.scene, omg.scene]) {
  scene.add(g);
  g.traverse((o) => {
    if (!o.isMesh) return;
    const d = o.name.split('__');
    let mn = (d[2] || '').split('.')[0];
    if (d[1] === 'tak' && (d[3] || '').startsWith('tak')) mn = 'tak';
    if (mn === 'vegetasjon') { o.visible = false; return; }
    if (mats[mn]) {
      // GLB-filene har ikke normaler. Terrenget får glatte normaler her, resten skyggelegges flatt.
      if (!o.geometry.attributes.normal) {
        if (mn === 'terreng' || mn === 'fjernterreng') o.geometry.computeVertexNormals();
        else if (!mats[mn].flatShading) { mats[mn].flatShading = true; mats[mn].needsUpdate = true; }
      }
      o.material = mats[mn];
    }
    if (mn === 'glass') o.material = new THREE.MeshStandardMaterial({ color: 0x0b0d10, roughness: M.glass.ruhet, metalness: 0, envMapIntensity: 1.6 });
    if (mn === 'rekkverk') { o.material.roughness = 0.04; o.material.opacity = 0.25; }
    o.castShadow = mn !== 'sjo' && mn !== 'rekkverk';
    o.receiveShadow = true;
    if (o.name.startsWith('hus-')) boks.expandByObject(o);
  });
}
const midt = boks.getCenter(new THREE.Vector3());

// ---- trær: tre LOD-nivåer som instanser, valgt etter avstand til kamera
const kam = new THREE.PerspectiveCamera(modell.film.bildevinkel_grader, innerWidth / innerHeight, 0.5, 30000);
function oppstilling(u) {
  const v = THREE.MathUtils.degToRad(u.retning_grader);
  kam.position.set(midt.x + u.avstand_m * Math.sin(v), u.kote, midt.z - u.avstand_m * Math.cos(v));
  kam.lookAt(midt.x, u.ser_mot_kote ?? midt.y, midt.z);
  kam.fov = u.bildevinkel_grader || modell.film.bildevinkel_grader;
  kam.updateProjectionMatrix();
}
const visning = q.get('vis') || 'fra-sjosiden';
oppstilling(visning === 'fugleperspektiv' ? modell.viser.utsiktspunkt.find((u) => u.id === 'fugl')
  : modell.film.stills.find((s) => s.id === 'fra-sjosiden'));
const GRENSER = [Number(q.get('lod0') || 110), Number(q.get('lod1') || 220)];   // meter: LOD0, LOD1, så LOD2
const treGrupper = {};
for (const art of Object.keys(traer)) {
  const g = await gl.loadAsync(BIB + 'traer/' + traer[art].fil);
  const lod = [0, 1, 2].map((i) => g.scene.getObjectByName(`${art}_LOD${i}`));
  const liste = art === 'lyng'
    ? (plassering.tuer || []).map(([x, y, z, h, b], i) => ({ x, y, z, h, b, rot: i * 2.4 }))
    : plassering.traer.filter((t) => t.art === art);
  const grenser = art === 'lyng' ? [45, 500] : GRENSER;   // tuene er små: LOD0 bare helt nært
  const bøtter = [[], [], []];
  for (const t of liste) {
    const d = Math.hypot(t.x - kam.position.x, -t.y - kam.position.z);
    bøtter[d < grenser[0] ? 0 : d < grenser[1] ? 1 : 2].push(t);
  }
  bøtter.forEach((b, i) => {
    if (!b.length) return;
    const mt = lod[i].material;
    mt.alphaTest = 0.4; mt.side = THREE.DoubleSide; mt.transparent = false; mt.envMapIntensity = 0.9;
    const im = new THREE.InstancedMesh(lod[i].geometry, mt, b.length);
    const o = new THREE.Object3D();
    b.forEach((t, j) => {
      o.position.set(t.x, t.z, -t.y); o.rotation.set(0, t.rot, 0); o.scale.set(t.b, t.h, t.b); o.updateMatrix();
      im.setMatrixAt(j, o.matrix);
    });
    im.castShadow = i < 2; im.receiveShadow = true;
    scene.add(im);
  });
  treGrupper[art] = bøtter.map((b) => b.length);
}

await new Promise((r) => setTimeout(r, 1500));   // teksturene
for (let i = 0; i < 3; i++) renderer.render(scene, kam);
window.__info = { trær: treGrupper, trekanter: renderer.info.render.triangles, kall: renderer.info.render.calls };
window.__klar = true;
