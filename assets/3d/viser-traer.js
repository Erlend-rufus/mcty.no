/*
 * Trær og kratt i MCTY 3D-viser.
 *
 * Plasseringen kommer fra Kartverkets laserdata: hvert tre og hver krattrute står der
 * laserdataene viser vegetasjon, med målt høyde og kronebredde. Treslaget er en tolkning,
 * og selve trærne er illustrasjoner fra biblioteket (assets/3d/bibliotek/traer/). Fila
 * som leses (data-traer på viserens element) lages av
 * docs/3d-geitevikja/tools/bygg_web_traer.py.
 *
 * Tre detaljnivåer, valgt per tre før hver tegning etter hvor stort treet er i bildet:
 *   nær     hele tremodellen (LOD0), som instanser per treslag
 *   middels forenklet modell (LOD1), som instanser per treslag
 *   fjern   to kryssende plan med bilde av treet. Alle treslag ligger i ett nett med ett
 *           felles bilde, så alt som står langt unna tegnes i ett tegnekall
 * Trær utenfor synsfeltet tegnes ikke i de to nærmeste nivåene. Hvor mange trekanter
 * hvert nivå får bruke, bestemmes av kvalitetsprofilen (se viser.js).
 *
 * Lastes i to steg: først plasseringene og det felles bildet, så alle trær vises som
 * kryssplan. Deretter tremodellene, og de nærmeste trærne byttes til modell.
 *
 * Skygger: trærne som tegnes, bytter detaljnivå når kameraet flytter seg. Skyggene
 * kastes derfor av egne, faste instanser (LOD1) som bare tegnes i skyggekartet. Bakken
 * mørknes dessuten litt under hver krone (kronekartet), også der skyggekartet ikke rekker.
 *
 * Kronetaket fra omgivelsesfilen (nettet «vegetasjon») skjules når trærne er på plass.
 * Det blir liggende i scenen: solstudien regner terrassenes soltider mot det målte
 * kronetaket, ikke mot de tegnede trærne, se viser-sol.js.
 */
const BIB = new URL('./bibliotek/traer/', import.meta.url).href;

/* Trekanter per tre i kryssplanet: to plan, tegnet fra begge sider. */
const FJERNTREKANTER = 4;

/*
 * Hva hver kvalitetsprofil får bruke. naer og middels er grensen for avstand delt på
 * trehøyde: et tre på 9 m får hel modell innen 9 * naer meter. Trekanttallene er tak.
 */
const BUDSJETT = [
  { naer: 0, naerTrekanter: 0, middels: 8, middelsTrekanter: 24000, skygge: [5, 70, 0] },
  { naer: 4, naerTrekanter: 36000, middels: 14, middelsTrekanter: 45000, skygge: [3, 100, 0] },
  { naer: 8, naerTrekanter: 90000, middels: 26, middelsTrekanter: 80000, skygge: [0, 130, 50] },
];
/* Bladverket i biblioteket er mørkt, som i virkeligheten. Uten lys som slipper gjennom bladene blir det for mørkt her, så fargen løftes. */
const LOFT = { furu: 1.7, gran: 1.9, bjork: 1.45, einer: 1.7, kratt: 1.5, lyng: 1.6 };
/* Atlasene heller mot blågrønt, og himmellyset er blått. Uten en varmere tone ser bartrærne rimfrosne ut. Rødt, grønt, blått. */
const FARGETONE = { furu: [0.94, 1.0, 0.62], gran: [0.9, 1.0, 0.7], bjork: [1.0, 1.02, 0.74], einer: [0.95, 1.0, 0.72], kratt: [0.98, 1.0, 0.72], lyng: [1.0, 1.0, 0.8] };

/*
 * Lyset fra himmelbildet er sterkt og blått (INNSTILLING.miljo i viser-lys.js), for at vegger i
 * skygge skal lyses opp. På bladverk gir det en blek, rimfrossen tone, så trærne tar bare halvparten.
 */
const MILJO = /* glsl */`
#if defined( RE_IndirectDiffuse )
  iblIrradiance *= 0.5;
#endif
`;

/* Høye busker tegnes som en klynge, se koble(). kroneradius er buskmodellenes radius ved 1 m bredde. */
const KLYNGE = { arter: ['kratt', 'einer'], fra: 2.2, fire: 3.2, hovedbredde: 0.62, kroneradius: 0.45 };

/*
 * Tynne kvister og nåler forsvinner i de små utgavene av bildet (mipmap), og treet blir
 * glissent på avstand. Dekningen økes derfor jo mindre utgave som brukes.
 */
const TETTHET = /* glsl */`
#ifdef USE_MAP
{
  vec2 tx = vMapUv * vec2(textureSize(map, 0));
  float niva = max(0.0, 0.5 * log2(max(dot(dFdx(tx), dFdx(tx)), dot(dFdy(tx), dFdy(tx)))));
  diffuseColor.a *= 1.0 + 0.4 * niva;
}
#endif
`;

export async function koble(v) {
  const { T, rot, renderer, scene, kamera, deler, tegn, laster, kvalitet, lys, midt, sol } = v;
  const kilde = new URL(rot.dataset.traer, location.href);
  const data = await fetch(kilde).then((r) => { if (!r.ok) throw new Error('Trær: ' + r.status); return r.json(); });
  const arter = data.arter;
  const bib = data.bibliotek;
  const budsjett = () => BUDSJETT[kvalitet ? kvalitet().trinn : 2];

  /* Lik tilfeldig variasjon hver gang: tallet avhenger bare av plantens nummer. */
  const slump = (i, salt) => {
    let t = (i * 2654435761 + salt * 40503) >>> 0;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  /*
   * Plantene: trær først, så kratt. En krattrute er 2 x 2 m med vegetasjon på 2 til 5 m.
   * Buskmodellene har få og store greiner, og ser ut som bregner når én modell skaleres
   * opp til tre eller fire meter. Høye busker tegnes derfor som en klynge i ruta: en
   * slankere hovedbusk med den målte høyden, og to eller tre lavere rundt den.
   */
  const kt = data.traer.kolonner.length;
  const kk = data.kratt.kolonner.length;
  const antTraer = data.traer.rader.length / kt;
  const planter = [];
  for (let o = 0; o < data.traer.rader.length; o += kt) planter.push(data.traer.rader.slice(o, o + 7));
  for (let o = 0, nr = 0; o < data.kratt.rader.length; o += kk, nr += 1) {
    const [x, z, y, h, b, art, rot] = data.kratt.rader.slice(o, o + 7);
    if (!KLYNGE.arter.includes(arter[art]) || h < KLYNGE.fra) { planter.push([x, z, y, h, b, art, rot]); continue; }
    planter.push([x, z, y, h, b * KLYNGE.hovedbredde, art, rot]);
    const rundt = h >= KLYNGE.fire ? 3 : 2;
    for (let j = 0; j < rundt; j += 1) {
      const vinkel = rot * Math.PI / 180 + (j + (slump(nr, 11 + j) - 0.5) * 0.7) * 2 * Math.PI / rundt;
      const ut = KLYNGE.kroneradius * b * (0.42 + 0.25 * slump(nr, 21 + j));
      planter.push([x + Math.cos(vinkel) * ut, z + Math.sin(vinkel) * ut, y - 0.12, h * (0.5 + 0.28 * slump(nr, 31 + j)),
        b * (0.48 + 0.16 * slump(nr, 41 + j)), art, (rot + 97 * (j + 1)) % 360]);
    }
  }
  const N = planter.length;
  const px = new Float32Array(N); const py = new Float32Array(N); const pz = new Float32Array(N);
  const ph = new Float32Array(N); const pb = new Float32Array(N); const pr = new Float32Array(N);
  const part = new Uint8Array(N);
  planter.forEach((r, i) => {
    px[i] = r[0]; pz[i] = r[1]; py[i] = r[2]; ph[i] = r[3]; pb[i] = r[4];
    part[i] = r[5]; pr[i] = r[6] * Math.PI / 180;
  });
  /* Litt ulik tone fra tre til tre, så en skog ikke ser stemplet ut. */
  const tone = new Float32Array(N * 3);
  for (let i = 0; i < N; i += 1) {
    const art = arter[part[i]];
    const lyshet = (0.82 + 0.3 * slump(i, 1)) * (LOFT[art] || 1.8);
    const varme = (slump(i, 2) - 0.5) * 0.12;
    const f = FARGETONE[art] || FARGETONE.kratt;
    tone[i * 3] = lyshet * (1 + varme) * f[0]; tone[i * 3 + 1] = lyshet * f[1]; tone[i * 3 + 2] = lyshet * (1 - varme) * f[2];
  }
  /* Plassering, dreining og størrelse som matrise per plante. Treet settes litt ned i bakken, så det ikke svever i skråninger. */
  const matriser = new Float32Array(N * 16);
  {
    const m = new T.Matrix4(); const q = new T.Quaternion(); const p = new T.Vector3(); const s = new T.Vector3(); const opp = new T.Vector3(0, 1, 0);
    for (let i = 0; i < N; i += 1) {
      p.set(px[i], py[i] - 0.04 * ph[i] - 0.05, pz[i]);
      q.setFromAxisAngle(opp, pr[i]);
      s.set(pb[i], ph[i], pb[i]);
      m.compose(p, q, s).toArray(matriser, i * 16);
    }
  }

  const farge = (t) => { t.colorSpace = T.SRGBColorSpace; t.flipY = false; t.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy()); return t; };
  const medKantutjevning = renderer.getContextAttributes().antialias;
  /* Bladene skal lyses som en krone, ikke som flate kort: normalen snus ikke på baksiden. */
  const somKrone = (m, nokkel) => {
    m.side = T.DoubleSide;
    m.alphaToCoverage = medKantutjevning;
    m.onBeforeCompile = (s) => {
      s.fragmentShader = s.fragmentShader
        .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n#ifdef DOUBLE_SIDED\nnormal *= faceDirection;\n#endif')
        .replace('#include <map_fragment>', '#include <map_fragment>\n' + TETTHET)
        .replace('#include <lights_fragment_maps>', '#include <lights_fragment_maps>\n' + MILJO);
    };
    m.customProgramCacheKey = () => nokkel;
    return m;
  };
  const merk = (o, navn) => {
    o.name = navn;
    o.userData = { objekt: 'vegetasjon', gruppe: 'ute', materiale: 'tre', eget: o.material, kilde: 'traer', utenStrale: true };
    o.frustumCulled = false;
    o.receiveShadow = true;
    o.castShadow = false;
    return o;
  };

  /*
   * Fjernnettet: to kryssende plan per plante, alle i ett nett. Indeksen skrives om når
   * utvalget endres, så bare plantene som ikke tegnes som modell er med.
   */
  const atlas = await new Promise((ok, feil) => new T.TextureLoader().load(new URL(data.fjernatlas, kilde).href, ok, undefined, () => feil(new Error('Trær: fjernbildet kunne ikke lastes'))));
  farge(atlas);
  const fjern = (() => {
    const pos = new Float32Array(N * 8 * 3); const nor = new Float32Array(N * 8 * 3);
    const uv = new Float32Array(N * 8 * 2); const col = new Float32Array(N * 8 * 3);
    for (let i = 0; i < N; i += 1) {
      const a = bib[arter[part[i]]];
      const w = a.fjern.halvbredde * pb[i];
      const h = a.fjern.hoyde * ph[i];
      const y0 = py[i] - 0.04 * ph[i] - 0.05;
      for (let k = 0; k < 2; k += 1) {
        const vinkel = pr[i] + k * Math.PI / 2;
        const dx = Math.cos(vinkel); const dz = Math.sin(vinkel);
        const r = a.fjern_uv[k];
        [[-1, 0], [1, 0], [1, 1], [-1, 1]].forEach(([side, topp], j) => {
          const n = (i * 8 + k * 4 + j);
          pos[n * 3] = px[i] + dx * w * side; pos[n * 3 + 1] = y0 + h * topp; pos[n * 3 + 2] = pz[i] + dz * w * side;
          /* Normalen peker ut fra stammen og opp, så kryssplanet lyses som en rund krone. */
          const nx = dx * side * 0.75; const ny = 0.35 + 0.65 * topp; const nz = dz * side * 0.75;
          const l = Math.hypot(nx, ny, nz);
          nor[n * 3] = nx / l; nor[n * 3 + 1] = ny / l; nor[n * 3 + 2] = nz / l;
          uv[n * 2] = side < 0 ? r[0] : r[2]; uv[n * 2 + 1] = topp ? r[1] : r[3];
          const skygge = topp ? 1 : 0.72;
          col[n * 3] = tone[i * 3] * skygge; col[n * 3 + 1] = tone[i * 3 + 1] * skygge; col[n * 3 + 2] = tone[i * 3 + 2] * skygge;
        });
      }
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(pos, 3));
    g.setAttribute('normal', new T.BufferAttribute(nor, 3));
    g.setAttribute('uv', new T.BufferAttribute(uv, 2));
    g.setAttribute('color', new T.BufferAttribute(col, 3));
    const indeks = new T.BufferAttribute(new Uint16Array(N * 12), 1);
    g.setIndex(indeks);
    g.computeBoundingSphere();
    const m = somKrone(new T.MeshStandardMaterial({ map: atlas, alphaTest: 0.35, vertexColors: true, roughness: 0.95, metalness: 0 }), 'traer-fjern');
    m.name = 'traer-fjern';
    const nett = merk(new T.Mesh(g, m), 'traer-fjern');
    nett.frustumCulled = true;
    return { nett, indeks };
  })();
  scene.add(fjern.nett);

  /* Bakken mørknes under kronene: ett lite kart over samme utsnitt som terrengkartet. */
  if (lys && lys.uniformer) {
    const K = 512;
    const c = document.createElement('canvas');
    c.width = K; c.height = K;
    const x = c.getContext('2d');
    x.fillStyle = '#000';
    x.fillRect(0, 0, K, K);
    x.globalCompositeOperation = 'lighter';
    const kart = lys.uniformer.uKart.value;
    for (let i = 0; i < N; i += 1) {
      const a = bib[arter[part[i]]];
      const r = Math.max(a.fjern.halvbredde * pb[i] * 1.15, 1.2) * kart.z * K;
      const cx = (px[i] - kart.x) * kart.z * K; const cy = (pz[i] - kart.y) * kart.z * K;
      const styrke = Math.round(255 * Math.min(0.75, 0.3 + ph[i] * 0.035));
      const gr = x.createRadialGradient(cx, cy, 0, cx, cy, r);
      gr.addColorStop(0, 'rgb(' + styrke + ',0,0)');
      gr.addColorStop(0.55, 'rgb(' + Math.round(styrke * 0.7) + ',0,0)');
      gr.addColorStop(1, 'rgb(0,0,0)');
      x.fillStyle = gr;
      x.fillRect(cx - r, cy - r, 2 * r, 2 * r);
    }
    const t = new T.CanvasTexture(c);
    t.flipY = false;
    t.colorSpace = T.NoColorSpace;
    lys.uniformer.tKrone.value = t;
    lys.uniformer.uKrone.value = lys.innstilling.kroneskygge;
  }

  /* Utvalget: 0 fjern, 1 middels, 2 nær, 3 nær kameraet, men utenfor synsfeltet. */
  const niva = new Uint8Array(N);
  const kandidater = [];
  const mal = new Float32Array(N);
  const frustum = new T.Frustum();
  const pv = new T.Matrix4();
  const kule = new T.Sphere();
  const lod = {};            /* per treslag: { nett: [LOD0, LOD1], trekanter: [n0, n1] } */
  const skyggesett = [];     /* per treslag: instansene som bare tegnes i skyggekartet */
  let synlig = true;
  let klareArter = false;
  let forrige = '';
  const tall = { naer: 0, middels: 0, fjern: N, trekanter: N * FJERNTREKANTER };

  const skrivFjern = () => {
    const a = fjern.indeks.array;
    let n = 0;
    for (let i = 0; i < N; i += 1) {
      if (niva[i]) continue;
      const b = i * 8;
      a[n] = b; a[n + 1] = b + 1; a[n + 2] = b + 2; a[n + 3] = b; a[n + 4] = b + 2; a[n + 5] = b + 3;
      a[n + 6] = b + 4; a[n + 7] = b + 5; a[n + 8] = b + 6; a[n + 9] = b + 4; a[n + 10] = b + 6; a[n + 11] = b + 7;
      n += 12;
    }
    fjern.nett.geometry.setDrawRange(0, n);
    fjern.indeks.needsUpdate = true;
    tall.fjern = n / 12;
  };
  skrivFjern();

  const oppdater = () => {
    if (!klareArter) return;
    const b = budsjett();
    const k = kamera.position;
    /* Samme kamera og samme budsjett gir samme utvalg. */
    const e = kamera.matrixWorld.elements;
    const nokkel = [b.naer, b.middels, kamera.fov, kamera.aspect, e[0], e[1], e[2], e[8], e[9], e[10], e[12], e[13], e[14]].map((x) => x.toFixed(3)).join(',');
    if (nokkel === forrige) return;
    forrige = nokkel;
    pv.multiplyMatrices(kamera.projectionMatrix, kamera.matrixWorldInverse);
    frustum.setFromProjectionMatrix(pv);
    kandidater.length = 0;
    for (let i = 0; i < N; i += 1) {
      const d = Math.hypot(px[i] - k.x, py[i] + ph[i] * 0.5 - k.y, pz[i] - k.z) / ph[i];
      niva[i] = 0;
      if (d < b.middels) { mal[i] = d; kandidater.push(i); }
    }
    kandidater.sort((p, q) => mal[p] - mal[q]);
    let brukt0 = 0; let brukt1 = 0;
    Object.values(lod).forEach((l) => { l.antall[0] = 0; l.antall[1] = 0; });
    for (let j = 0; j < kandidater.length; j += 1) {
      const i = kandidater[j];
      const l = lod[arter[part[i]]];
      if (!l) continue;
      kule.center.set(px[i], py[i] + ph[i] * 0.5, pz[i]);
      kule.radius = Math.max(ph[i] * 0.62, pb[i] * 0.75);
      if (!frustum.intersectsSphere(kule)) { niva[i] = 3; continue; }
      let n = -1;
      if (mal[i] < b.naer && brukt0 + l.trekanter[0] <= b.naerTrekanter) { n = 0; brukt0 += l.trekanter[0]; }
      else if (brukt1 + l.trekanter[1] <= b.middelsTrekanter) { n = 1; brukt1 += l.trekanter[1]; }
      if (n < 0) continue;
      niva[i] = 2 - n;
      const nett = l.nett[n];
      const til = l.antall[n] * 16;
      const m = nett.instanceMatrix.array;
      for (let c = 0; c < 16; c += 1) m[til + c] = matriser[i * 16 + c];
      const f = nett.instanceColor.array;
      f[l.antall[n] * 3] = tone[i * 3]; f[l.antall[n] * 3 + 1] = tone[i * 3 + 1]; f[l.antall[n] * 3 + 2] = tone[i * 3 + 2];
      l.antall[n] += 1;
    }
    tall.naer = 0; tall.middels = 0;
    Object.values(lod).forEach((l) => l.nett.forEach((nett, n) => {
      nett.count = l.antall[n];
      nett.visible = synlig && nett.count > 0;
      nett.instanceMatrix.needsUpdate = true;
      nett.instanceColor.needsUpdate = true;
      tall[n ? 'middels' : 'naer'] += nett.count;
    }));
    skrivFjern();
    tall.trekanter = brukt0 + brukt1 + tall.fjern * FJERNTREKANTER;
  };
  /*
   * Hvilke planter som kaster skygge: [minste høyde, rekkevidde for trær, rekkevidde for
   * kratt] fra midten av bebyggelsen, og aldri lenger ut enn skyggekartet rekker.
   */
  let skyggekart = -1;
  const fyllSkygger = () => {
    const [minst, rTre, rKratt] = budsjett().skygge;
    const kart = sol ? sol.shadow.camera.right + 18 : Infinity;
    skyggesett.forEach((s) => {
      let n = 0;
      const m = s.instanceMatrix.array;
      for (let i = 0; i < N; i += 1) {
        if (arter[part[i]] !== s.userData.art || ph[i] < minst) continue;
        if (Math.hypot(px[i] - midt.x, pz[i] - midt.z) > Math.min(i < antTraer ? rTre : rKratt, kart)) continue;
        for (let c = 0; c < 16; c += 1) m[n * 16 + c] = matriser[i * 16 + c];
        n += 1;
      }
      s.userData.skyggeantall = n;
      s.instanceMatrix.needsUpdate = true;
    });
  };
  /* Før alt annet som skjer før et bilde: da rekker skyggekartet å få med endringen. */
  const forBilde = scene.onBeforeRender;
  scene.onBeforeRender = function velgTraer(...a) {
    if (sol && sol.shadow.camera.right !== skyggekart) { skyggekart = sol.shadow.camera.right; fyllSkygger(); }
    if (forBilde) forBilde.apply(this, a);
    oppdater();
  };

  /* Kronetaket skjules. Feiler noe over, blir det stående som før. */
  const kronetak = [];
  const skjulKronetak = () => {
    scene.traverse((o) => {
      if (!o.isMesh || o.userData.objekt !== 'omgivelser' || o.userData.materiale !== 'vegetasjon') return;
      if (!kronetak.includes(o)) kronetak.push(o);
      o.visible = !synlig;
    });
  };
  skjulKronetak();
  rot.addEventListener('viser:omgivelser', skjulKronetak);

  /*
   * Trykk i kildelaget: hver plante er en ellipsoide, uansett detaljnivå. Ellers kan en
   * ikke trykke på trær, så «Gå inn» og kommentarene treffer bakken bak dem.
   */
  const lokal = new T.Vector3();
  const treff = new T.Vector3();
  fjern.nett.raycast = (stråle, funn) => {
    if (!synlig || !rot.classList.contains('viser--kilder')) return;
    const o = stråle.ray.origin; const d = stråle.ray.direction;
    let best = Infinity;
    for (let i = 0; i < N; i += 1) {
      const a = bib[arter[part[i]]].fjern;
      const rx = Math.max(a.halvbredde * pb[i] * 0.8, 0.3); const ry = Math.max(a.hoyde * ph[i] * 0.5, 0.3);
      lokal.set((o.x - px[i]) / rx, (o.y - py[i] - ry) / ry, (o.z - pz[i]) / rx);
      const dx = d.x / rx; const dy = d.y / ry; const dz = d.z / rx;
      const A = dx * dx + dy * dy + dz * dz;
      const B = lokal.x * dx + lokal.y * dy + lokal.z * dz;
      const C = lokal.lengthSq() - 1;
      const disk = B * B - A * C;
      if (disk < 0) continue;
      const t = (-B - Math.sqrt(disk)) / A;
      if (t > stråle.near && t < stråle.far && t < best) best = t;
    }
    if (best < Infinity) funn.push({ distance: best, point: treff.copy(d).multiplyScalar(best).add(o).clone(), object: fjern.nett });
  };

  /* Kildelaget: trærne får klassefargen, men beholder formen sin. */
  const kildematerialer = new Map();
  const kildemateriale = (grunn) => (farge_, id) => {
    const n = grunn.uuid + id;
    if (!kildematerialer.has(n)) {
      const m = somKrone(new T.MeshStandardMaterial({ map: grunn.map, alphaTest: grunn.alphaTest, roughness: 1, metalness: 0, color: farge_ }), 'traer-kilde');
      /* Bare formen hentes fra bildet. Fargen er klassens, uten toningen fra tre til tre. */
      m.onBeforeCompile = (s) => {
        s.fragmentShader = s.fragmentShader
          .replace('#include <map_fragment>', 'diffuseColor.a *= texture2D( map, vMapUv ).a;')
          .replace('#include <color_fragment>', '')
          .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n#ifdef DOUBLE_SIDED\nnormal *= faceDirection;\n#endif');
      };
      kildematerialer.set(n, m);
    }
    return kildematerialer.get(n);
  };
  fjern.nett.userData.kildemateriale = kildemateriale(fjern.nett.material);
  deler.push(fjern.nett);
  rot.dispatchEvent(new CustomEvent('viser:omgivelser'));

  /* Av og på. Av viser det målte kronetaket i stedet, slik viseren var før trærne. Brukes i kontroll. */
  const vis = (pa) => {
    synlig = !!pa;
    fjern.nett.visible = synlig;
    Object.values(lod).forEach((l) => l.nett.forEach((n) => { n.visible = synlig && n.count > 0; }));
    skyggesett.forEach((s) => { s.visible = synlig; });
    kronetak.forEach((o) => { o.visible = !synlig; });
    if (lys && lys.uniformer) lys.uniformer.uKrone.value = synlig ? lys.innstilling.kroneskygge : 0;
    forrige = '';
    tegn();
  };
  const status = () => ({ planter: N, traer: antTraer, krattruter: data.kratt.rader.length / kk, ...tall, modeller: klareArter, synlig, kronetakSkjult: kronetak.some((o) => !o.visible),
    skygger: skyggesett.reduce((sum, s) => sum + s.userData.skyggeantall, 0) });
  const klar = { resolve: null };
  const modeller = new Promise((ok) => { klar.resolve = ok; });
  rot.viserTraer = { status, vis, oppdater: () => { forrige = ''; tegn(); }, data, modeller };
  tegn();

  /* Steg to: tremodellene. Hvert treslag er en egen fil med LOD0, LOD1 og eget bilde. */
  const brukte = [...new Set(part)].map((i) => arter[i]);
  const antallAv = (art) => part.reduce((s, a) => s + (arter[a] === art ? 1 : 0), 0);
  Promise.all(brukte.map((art) => laster.loadAsync(BIB + bib[art].fil).then((g) => {
    const noder = [0, 1].map((n) => g.scene.getObjectByName(art + '_LOD' + n));
    if (!noder[0] || !noder[1]) throw new Error('Trær: ' + art + ' mangler LOD');
    const m = somKrone(noder[0].material, 'traer-' + art);
    m.name = 'tre-' + art;
    m.alphaTest = 0.3;
    const maks = antallAv(art);
    const nett = noder.map((node, n) => {
      const o = merk(new T.InstancedMesh(node.geometry, m, maks), 'traer-' + art + '-lod' + n);
      o.setColorAt(0, new T.Color(1, 1, 1));
      o.count = 0;
      o.visible = false;
      o.userData.kildemateriale = kildemateriale(m);
      o.raycast = () => {};       /* trykk treffer ellipsoidene i fjernnettet, se over */
      scene.add(o);
      deler.push(o);
      return o;
    });
    lod[art] = { nett, antall: [0, 0], trekanter: noder.map((node) => node.geometry.index.count / 3) };
    /*
     * Skyggekasteren: faste instanser som bare tegnes i skyggekartet. Antallet er null
     * i det vanlige bildet og settes rett før skyggekartet tegnes.
     */
    const s = new T.InstancedMesh(noder[1].geometry, m, maks);
    s.name = 'traer-' + art + '-skygge';
    s.frustumCulled = false;
    s.castShadow = true;
    s.receiveShadow = false;
    s.count = 0;
    s.userData = { skyggeantall: 0, art };
    s.visible = synlig;
    s.raycast = () => {};
    s.onBeforeShadow = () => { s.count = s.userData.skyggeantall; };
    s.onAfterShadow = () => { s.count = 0; };
    scene.add(s);
    skyggesett.push(s);
  }))).then(() => {
    klareArter = true;
    fyllSkygger();
    rot.dispatchEvent(new CustomEvent('viser:omgivelser'));
    forrige = '';
    tegn();
  }).catch((e) => console.warn('Tremodellene kunne ikke lastes. Trærne vises som kryssplan.', e)).then(() => klar.resolve());

  rot.addEventListener('viser:kvalitet', () => { fyllSkygger(); forrige = ''; tegn(); });

  return rot.viserTraer;
}
