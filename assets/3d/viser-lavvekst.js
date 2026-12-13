/*
 * Lav vegetasjon nær kameraet i MCTY 3D-viser: lyngtuer og gresstuer som små kort.
 *
 * Illustrasjon. Tuene er ikke målt. De står der terrengkartet i biblioteket viser lyng,
 * gress eller mose, og ikke på berg, i fjæra, på planert terreng eller der det står bygg.
 * Hensikten er at bakken nær kameraet får høyde og en ujevn kant, så den ikke ser malt ut.
 *
 * Fargen på hver tue regnes fra bakken under den, med samme toner og samme flekker som
 * terrengkoden i viser-lys.js. Tuene skal leses som en del av bakken, ikke som løse ting.
 *
 * Billig med vilje: tre skråstilte kort per tue, alle tuer av samme slag i ett tegnekall.
 * Bare tuer nær kameraet og i synsfeltet tegnes. Hvor mange og hvor langt ut bestemmes av
 * kvalitetsprofilen (BUDSJETT). I laveste profil tegnes ingen. Fra utsiktspunktene langt
 * unna tegnes ingen, fordi ingen tuer er nær nok.
 *
 * Høyden på bakken leses av terrengnettene som alt er lastet: de rastreres én gang til et
 * rutenett rundt bebyggelsen. Bildene (assets/3d/geitevikja-lavvekst.webp) lages av
 * docs/3d-geitevikja/tools/bygg_web_traer.py og er oppført i trefila (data-traer).
 */

/* Trekanter per tue: tre kort. */
const TREKANTER = 6;
/* Per kvalitetsprofil: største antall tuer i bildet, og hvor langt fra kameraet de tegnes, i meter. */
const BUDSJETT = [
  { tuer: 0, rekkevidde: 0 },
  { tuer: 2600, rekkevidde: 28 },
  { tuer: 5000, rekkevidde: 40 },
];
const OMRADE = 80;        /* meter fra midten av bebyggelsen. Utenfor står det ingen tuer */
const RUTE = 0.5;         /* meter per rute i høydekartet */
const AVSTAND = 0.62;     /* meter mellom tuene før de flyttes litt hver for seg */
const FLIS = 8;           /* meter per rute i oppslaget som finner tuene nær kameraet */
const SPERRE_KANT = 1;    /* ruter rundt bygg, murer og planert terreng som holdes fri */
const MIN_KOTE = 1.6;     /* ingen tuer i fjæra */
const MAKS_HELNING = 36;  /* grader. Brattere enn dette er bart berg */
const MIN_VEKST = 0.62;   /* så mye av bakken må være lyng, gress eller mose */
/* Høyde i meter, hvor dypt tua står i bakken (andel av høyden), og hvor mye lysere enn bakken den er. */
const SLAG = {
  gress: { hoyde: [0.16, 0.5], ned: 0.14, loft: 1.05, helling: 0.16, ut: 0.12 },
  lyng: { hoyde: [0.14, 0.38], ned: 0.1, loft: 0.98, helling: 0.1, ut: 0.14 },
};
/*
 * Tuene står i felt, ikke som et jevnt teppe: terskler i støyen, minste andel som beholdes mellom
 * feltene, og hvor lave tuene er der. Enkelttuer på åpen bakke leses som løse ting, så mellom
 * feltene er de lave og går i ett med bakken.
 */
const FELT = { fra: 0.34, til: 0.56, minst: 0.08, lavest: 0.5 };
/* Kortene er mørkere nederst, der tua skygger for seg selv. */
const TONE_NEDE = 0.7;
const TONE_OPPE = 1.1;
const ALFATEST = 0.42;
/*
 * Retting av fargen, målt i skjermbilder med og uten tuer: uten den ble tuene mørkere og gulere enn
 * bakken de står på, fordi bakken også får lys og farge fra teksturene. Rødt, grønt, blått.
 */
const FARGERETTING = [1.24, 1.26, 1.5];

const glatt = (a, b, x) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t); };

export async function koble(v) {
  const { T, rot, modell, renderer, scene, kamera, deler, tegn, lys, midt, kvalitet } = v;
  const oppsett = rot.viserTraer && rot.viserTraer.data && rot.viserTraer.data.lavvekst;
  if (!oppsett || !lys || !lys.stoy) return null;
  const budsjett = () => BUDSJETT[kvalitet ? kvalitet().trinn : 2];
  const u = lys.uniformer;

  /* Lik tilfeldig variasjon hver gang: tallet avhenger bare av tuas nummer. */
  const slump = (i, salt) => {
    let t = (i * 2654435761 + salt * 40503) >>> 0;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const tall = { tuer: 0, trekanter: 0, kandidater: 0, bygget: false };
  let felt = null;            /* tuene, fylles av bygg() */
  let nett = [];
  let synlig = true;
  let forrige = '';

  /* Bildepunktene i et bilde eller lerret, som RGBA. */
  const piksler = (bilde) => {
    const c = document.createElement('canvas');
    c.width = bilde.width; c.height = bilde.height;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(bilde, 0, 0);
    return { b: c.width, h: c.height, d: x.getImageData(0, 0, c.width, c.height).data };
  };

  /*
   * Høydekart og sperrekart rundt bebyggelsen. Terrengnettene rastreres: hver rute får
   * høyden der midten av ruta treffer en trekant. Bygg, murer og planert terreng sperrer.
   */
  const lagKart = () => {
    const N = Math.ceil(2 * OMRADE / RUTE);
    const x0 = midt.x - OMRADE; const z0 = midt.z - OMRADE;
    const hoyde = new Float32Array(N * N).fill(-1e9);
    const sperre = new Uint8Array(N * N);
    const a = new T.Vector3(); const b = new T.Vector3(); const c = new T.Vector3();
    const rastrer = (o, skriv) => {
      const g = o.geometry;
      const pos = g.attributes.position;
      const ind = g.index;
      const n = ind ? ind.count : pos.count;
      o.updateWorldMatrix(true, false);
      const m = o.matrixWorld;
      for (let i = 0; i < n; i += 3) {
        a.fromBufferAttribute(pos, ind ? ind.getX(i) : i).applyMatrix4(m);
        b.fromBufferAttribute(pos, ind ? ind.getX(i + 1) : i + 1).applyMatrix4(m);
        c.fromBufferAttribute(pos, ind ? ind.getX(i + 2) : i + 2).applyMatrix4(m);
        const i0 = Math.max(0, Math.floor((Math.min(a.x, b.x, c.x) - x0) / RUTE));
        const i1 = Math.min(N - 1, Math.floor((Math.max(a.x, b.x, c.x) - x0) / RUTE));
        const j0 = Math.max(0, Math.floor((Math.min(a.z, b.z, c.z) - z0) / RUTE));
        const j1 = Math.min(N - 1, Math.floor((Math.max(a.z, b.z, c.z) - z0) / RUTE));
        if (i0 > i1 || j0 > j1) continue;
        const d = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z);
        if (Math.abs(d) < 1e-9) continue;
        for (let j = j0; j <= j1; j += 1) {
          const z = z0 + (j + 0.5) * RUTE;
          for (let k = i0; k <= i1; k += 1) {
            const x = x0 + (k + 0.5) * RUTE;
            const la = ((b.z - c.z) * (x - c.x) + (c.x - b.x) * (z - c.z)) / d;
            const lb = ((c.z - a.z) * (x - c.x) + (a.x - c.x) * (z - c.z)) / d;
            const lc = 1 - la - lb;
            if (la < -1e-4 || lb < -1e-4 || lc < -1e-4) continue;
            skriv(j * N + k, la * a.y + lb * b.y + lc * c.y);
          }
        }
      }
    };
    scene.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || !o.geometry || !o.geometry.attributes.position) return;
      const d = o.userData || {};
      if (d.materiale === 'terreng') rastrer(o, (i, y) => { if (y > hoyde[i]) hoyde[i] = y; });
      else if (d.materiale === 'nabobygg' || (d.objekt && d.objekt !== 'omgivelser' && d.objekt !== 'vegetasjon')) rastrer(o, (i) => { sperre[i] = 1; });
    });
    /* Litt luft rundt det som sperrer, så tuene ikke stikker gjennom murer og vegger. */
    const vid = new Uint8Array(sperre);
    for (let j = 0; j < N; j += 1) {
      for (let k = 0; k < N; k += 1) {
        if (!sperre[j * N + k]) continue;
        for (let dj = -SPERRE_KANT; dj <= SPERRE_KANT; dj += 1) {
          for (let dk = -SPERRE_KANT; dk <= SPERRE_KANT; dk += 1) {
            const jj = j + dj; const kk = k + dk;
            if (jj >= 0 && jj < N && kk >= 0 && kk < N) vid[jj * N + kk] = 1;
          }
        }
      }
    }
    /* Høyden mellom rutemidtene. Gir null der en av de fire rutene mangler terreng. */
    const les = (x, z) => {
      const fx = (x - x0) / RUTE - 0.5; const fz = (z - z0) / RUTE - 0.5;
      const k = Math.floor(fx); const j = Math.floor(fz);
      if (k < 0 || j < 0 || k >= N - 1 || j >= N - 1) return null;
      const h00 = hoyde[j * N + k]; const h10 = hoyde[j * N + k + 1]; const h01 = hoyde[(j + 1) * N + k]; const h11 = hoyde[(j + 1) * N + k + 1];
      if (h00 < -1e8 || h10 < -1e8 || h01 < -1e8 || h11 < -1e8) return null;
      const tx = fx - k; const tz = fz - j;
      return { y: (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz,
        dx: ((h10 - h00) * (1 - tz) + (h11 - h01) * tz) / RUTE, dz: ((h01 - h00) * (1 - tx) + (h11 - h10) * tx) / RUTE };
    };
    const sperret = (x, z) => {
      const k = Math.floor((x - x0) / RUTE); const j = Math.floor((z - z0) / RUTE);
      return k < 0 || j < 0 || k >= N || j >= N || vid[j * N + k] === 1;
    };
    return { les, sperret };
  };

  /*
   * Tuene. Hver plass i et rutenett prøves: står den på bakke som gror, får den en tue. Vektene
   * (berg, lyng, gress, mose) regnes som i terrengkoden i viser-lys.js, fra samme kart og samme støy.
   */
  const lagTuer = () => {
    const kart = lagKart();
    const splat = piksler(u.tSplat.value.image);
    const krone = u.tKrone.value && u.tKrone.value.image ? piksler(u.tKrone.value.image) : null;
    const ku = u.uKart.value;
    const hav = u.uHav.value;
    const { stoy, toner, hei } = lys;
    const kroneskygge = lys.innstilling.kroneskygge;
    const ruter = oppsett.ruter;
    const snitt = { gress: [0, 0, 0], lyng: [0, 0, 0] };
    Object.keys(snitt).forEach((slag) => {
      const mine = ruter.filter((r) => r.navn === slag);
      mine.forEach((r) => r.snitt_lin.forEach((t, i) => { snitt[slag][i] += t / mine.length; }));
    });
    const bredde = { gress: ruter.filter((r) => r.navn === 'gress').map((r) => r.bredde_per_hoyde), lyng: ruter.filter((r) => r.navn === 'lyng').map((r) => r.bredde_per_hoyde) };
    const M = Math.ceil(2 * OMRADE / AVSTAND);
    const liste = [];
    for (let j = 0; j < M; j += 1) {
      for (let k = 0; k < M; k += 1) {
        const nr = j * M + k;
        const x = midt.x - OMRADE + (k + 0.15 + 0.7 * slump(nr, 1)) * AVSTAND;
        const z = midt.z - OMRADE + (j + 0.15 + 0.7 * slump(nr, 2)) * AVSTAND;
        if (Math.hypot(x - midt.x, z - midt.z) > OMRADE - 1 || kart.sperret(x, z)) continue;
        const bakke = kart.les(x, z);
        if (!bakke || bakke.y - hav < MIN_KOTE) continue;
        const helning = Math.atan(Math.hypot(bakke.dx, bakke.dz)) * 180 / Math.PI;
        if (helning > MAKS_HELNING) continue;
        /* Kartet har nord øverst: samme oppslag som kuv i terrengkoden. */
        const sx = Math.floor((x - ku.x) * ku.z * splat.b); const sz = Math.floor((z - ku.y) * ku.z * splat.h);
        if (sx < 0 || sz < 0 || sx >= splat.b || sz >= splat.h) continue;
        const o = (sz * splat.b + sx) * 4;
        const sr = splat.d[o] / 255; const sg = splat.d[o + 1] / 255; const sb = splat.d[o + 2] / 255;
        const grov = stoy(x * 0.045, z * 0.045);
        const middels = stoy(x * 0.21 + 17, z * 0.21 + 17);
        const st = middels * 0.6 + stoy(x * 1.3, z * 1.3) * 0.4 - 0.5;
        const flekk = stoy(x * 0.085 + 31, z * 0.085 + 31);
        const sig = stoy(x * 0.028 + 71, z * 0.028 + 71);
        const heiflekk = glatt(hei.flekk[0], hei.flekk[1], flekk * 0.65 + middels * 0.35);
        const vissen = glatt(0.3, 0.7, 1 - sig + st * 0.4);
        let wB = Math.max(sr, glatt(22, 38, helning + 10 * st)) + st * 0.5;
        let wG = sg * (0.45 + 0.5 * grov) * (1 - heiflekk * hei.utGress);
        let wM = sb + sg * heiflekk * hei.tilMose;
        let wL = Math.max(0, 1 - sr - wG - wM) + 0.15;
        wB = Math.max(wB, 0) ** 2.5; wL **= 2.5; wG = Math.max(wG, 0) ** 2.5; wM = Math.max(wM, 0) ** 2.5;
        const sum = wB + wL + wG + wM + 1e-4;
        wB /= sum; wL /= sum; wG /= sum; wM /= sum;
        const vekst = wL + wG + wM;
        if (vekst < MIN_VEKST + 0.2 * (slump(nr, 3) - 0.5)) continue;
        /* Felt og åpen bakke: to målestokker av støyen bestemmer hvor tett tuene står. */
        const tett = glatt(FELT.fra, FELT.til, stoy(x * 0.37 + 91, z * 0.37 + 91) * 0.55 + stoy(x * 0.11 + 53, z * 0.11 + 53) * 0.45);
        if (slump(nr, 11) > FELT.minst + (1 - FELT.minst) * tett) continue;
        const slag = slump(nr, 4) < 1.25 * wG / vekst ? 'gress' : 'lyng';
        const def = SLAG[slag];
        /* På mose står bare lave tuer. Høyden følger flekkene, så tuene står i felt og ikke jevnt. */
        const lav = slag === 'lyng' ? 1 - 0.45 * wM / vekst : 1;
        const hoyde = (def.hoyde[0] + (def.hoyde[1] - def.hoyde[0]) * slump(nr, 5) ** 1.6) * (0.65 + 0.7 * flekk) * (FELT.lavest + (1.25 - FELT.lavest) * tett) * lav;
        const variant = slump(nr, 6) < 0.5 ? 0 : 1;
        const b = hoyde * bredde[slag][variant] * (0.85 + 0.3 * slump(nr, 7)) * (slag === 'lyng' ? 0.8 : 1);
        /* Bakkens farge her: samme toner og samme flekker som i terrengkoden. */
        const tL = glatt(0.4, 0.75, flekk);
        const lys_ = toner.gress[0] * 0.3 + toner.gress[1] * 0.6 + toner.gress[2] * 0.1;
        const kv = 0.3 + 0.45 * vissen;
        const farge = [0, 1, 2].map((i) => {
          const cL = toner.lyng[i] * ([0.94, 1.0, 1.02][i] * (1 - tL) + [1.2, 0.95, 0.84][i] * tL);
          const cG = toner.gress[i] * (1 - kv) + lys_ * hei.vissen[i] * kv;
          const blandet = (cL * wL + cG * wG * 0.8 + toner.mose[i] * wM) / (wL + wG * 0.8 + wM);
          return slag === 'gress' ? blandet * 0.7 + cG * 0.3 : blandet;
        });
        const fukt = glatt(0.6, 0.8, sig * 0.75 + (1 - middels) * 0.25) * vekst;
        let tone = (0.74 + 0.52 * grov) * (1 - hei.fukt * fukt) * def.loft * (0.84 + 0.32 * slump(nr, 8));
        if (krone) {
          const kx = Math.floor((x - ku.x) * ku.z * krone.b); const kz = Math.floor((z - ku.y) * ku.z * krone.h);
          if (kx >= 0 && kz >= 0 && kx < krone.b && kz < krone.h) tone *= 1 - kroneskygge * krone.d[(kz * krone.b + kx) * 4] / 255;
        }
        liste.push({ x, z, y: bakke.y - def.ned * hoyde - 0.02, hoyde, bredde: b, rot: slump(nr, 9) * 2 * Math.PI, slag, variant,
          farge: farge.map((f, i) => Math.min(f * tone * FARGERETTING[i] / snitt[slag][i], 8)), tilfeldig: slump(nr, 10) });
      }
    }
    /* Sortert på ruter i oppslaget, så tuene nær kameraet finnes uten å gå gjennom alle. */
    const F = Math.ceil(2 * OMRADE / FLIS);
    const flis = (t) => Math.min(F - 1, Math.max(0, Math.floor((t.z - (midt.z - OMRADE)) / FLIS))) * F + Math.min(F - 1, Math.max(0, Math.floor((t.x - (midt.x - OMRADE)) / FLIS)));
    liste.sort((p, q) => flis(p) - flis(q));
    const n = liste.length;
    const ut = { n, F, x: new Float32Array(n), y: new Float32Array(n), z: new Float32Array(n), h: new Float32Array(n), b: new Float32Array(n),
      c: new Float32Array(n), s: new Float32Array(n), t: new Float32Array(n), farge: new Float32Array(n * 3), slag: new Uint8Array(n), start: new Int32Array(F * F + 1) };
    liste.forEach((t, i) => {
      ut.x[i] = t.x; ut.y[i] = t.y; ut.z[i] = t.z; ut.h[i] = t.hoyde; ut.b[i] = t.bredde;
      /* Annenhver tue speilvendes, så de to bildene gir fire utseender. */
      ut.c[i] = Math.cos(t.rot) * (t.variant ? -1 : 1); ut.s[i] = Math.sin(t.rot);
      ut.farge.set(t.farge, i * 3);
      ut.t[i] = t.tilfeldig;
      ut.slag[i] = t.slag === 'gress' ? 0 : 1;
      ut.start[flis(t) + 1] += 1;
    });
    for (let i = 0; i < F * F; i += 1) ut.start[i + 1] += ut.start[i];
    return ut;
  };

  /*
   * Ett nett per slag: tre kort i en trekant rundt midten, som heller utover, så tua har form
   * også sett ovenfra. Normalen peker mest opp, så tua lyses som bakken den står på. Kortene er
   * mørkere nederst. Bildene ligger side om side i fila, kortene bytter på de to bildene til slaget.
   */
  const lagNett = (slag, bilde, maks) => {
    const def = SLAG[slag];
    const mine = oppsett.ruter.map((r, i) => (r.navn === slag ? i : -1)).filter((i) => i >= 0);
    const antall = oppsett.ruter.length;
    const pos = []; const nor = []; const uv = []; const col = []; const ind = [];
    for (let k = 0; k < 3; k += 1) {
      const vinkel = k * Math.PI / 3;
      const dx = Math.cos(vinkel); const dz = Math.sin(vinkel);
      const side = k === 1 ? -1 : 1;
      const nx = -dz * side; const nz = dx * side;
      const rute = mine[k % mine.length];
      /* Litt inn fra kanten av bildet, så nabobildet ikke blør inn i de små utgavene. */
      const u0 = (rute + 0.02) / antall; const u1 = (rute + 0.98) / antall;
      [[-0.5, 0], [0.5, 0], [0.5, 1], [-0.5, 1]].forEach(([langs, opp]) => {
        /* Kortene står i en trekant rundt midten og heller utover. Krysser de i midten, ser tua ut som en stjerne ovenfra. */
        pos.push(dx * langs + nx * (def.ut + def.helling * opp), opp, dz * langs + nz * (def.ut + def.helling * opp));
        const l = Math.hypot(nx * 0.35, 1, nz * 0.35);
        nor.push(nx * 0.35 / l, 1 / l, nz * 0.35 / l);
        uv.push(langs < 0 ? u0 : u1, opp ? 0.01 : 0.99);
        const tone = opp ? TONE_OPPE : TONE_NEDE;
        col.push(tone, tone, tone);
      });
      const b = k * 4;
      ind.push(b, b + 1, b + 2, b, b + 2, b + 3);
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(new Float32Array(pos), 3));
    g.setAttribute('normal', new T.BufferAttribute(new Float32Array(nor), 3));
    g.setAttribute('uv', new T.BufferAttribute(new Float32Array(uv), 2));
    g.setAttribute('color', new T.BufferAttribute(new Float32Array(col), 3));
    g.setIndex(ind);
    const m = new T.MeshStandardMaterial({ map: bilde, alphaTest: ALFATEST, vertexColors: true, roughness: 0.95, metalness: 0, side: T.DoubleSide });
    m.name = 'lavvekst-' + slag;
    m.alphaToCoverage = renderer.getContextAttributes().antialias;
    /* Tua skal lyses som bakken, ikke som flate kort: normalen snus ikke på baksiden. */
    m.onBeforeCompile = (s) => {
      s.fragmentShader = s.fragmentShader
        .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n#ifdef DOUBLE_SIDED\nnormal *= faceDirection;\n#endif');
    };
    m.customProgramCacheKey = () => 'lavvekst';
    const o = new T.InstancedMesh(g, m, maks);
    o.setColorAt(0, new T.Color(1, 1, 1));
    o.count = 0;
    o.visible = false;
    o.name = 'lavvekst-' + slag;
    o.userData = { objekt: 'vegetasjon', gruppe: 'ute', materiale: 'lavvekst', eget: m, kilde: 'lavvekst', utenStrale: true };
    o.frustumCulled = false;
    o.receiveShadow = true;
    o.castShadow = false;
    o.raycast = () => {};       /* trykk går gjennom tuene og treffer bakken */
    /* Kildelaget: tuene får klassefargen, men beholder formen sin. */
    const kildematerialer = new Map();
    o.userData.kildemateriale = (farge, id) => {
      if (!kildematerialer.has(id)) {
        const km = new T.MeshStandardMaterial({ map: bilde, alphaTest: ALFATEST, roughness: 1, metalness: 0, color: farge, side: T.DoubleSide });
        km.onBeforeCompile = (s) => {
          s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', 'diffuseColor.a *= texture2D( map, vMapUv ).a;');
        };
        km.customProgramCacheKey = () => 'lavvekst-kilde';
        kildematerialer.set(id, km);
      }
      return kildematerialer.get(id);
    };
    scene.add(o);
    deler.push(o);
    return o;
  };

  let bygger = null;
  const bygg = () => {
    if (bygger) return bygger;
    bygger = new Promise((ok, feil) => new T.TextureLoader().load(new URL(oppsett.fil, new URL(rot.dataset.traer, location.href)).href, ok, undefined,
      () => feil(new Error('Lav vegetasjon: bildet kunne ikke lastes')))).then((bilde) => {
      bilde.colorSpace = T.SRGBColorSpace;
      bilde.flipY = false;
      bilde.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
      if (!u.tSplat.value || !u.tSplat.value.image) throw new Error('Lav vegetasjon: terrengkartet er ikke lastet');
      felt = lagTuer();
      const maks = Math.max(...BUDSJETT.map((b) => b.tuer));
      nett = ['gress', 'lyng'].map((slag) => lagNett(slag, bilde, maks));
      tall.kandidater = felt.n;
      tall.bygget = true;
      rot.dispatchEvent(new CustomEvent('viser:omgivelser'));
      forrige = '';
      tegn();
    });
    return bygger;
  };

  /* Utvalget før hvert bilde: tuene nær kameraet og i synsfeltet, nærmeste først når budsjettet er brukt opp. */
  const frustum = new T.Frustum();
  const pv = new T.Matrix4();
  const kule = new T.Sphere();
  const valgt = new Int32Array(60000);
  const avstand = new Float32Array(60000);
  const SOYLER = 48;
  const soyler = new Int32Array(SOYLER);
  const oppdater = () => {
    if (!felt) return;
    const b = budsjett();
    const k = kamera.position;
    const e = kamera.matrixWorld.elements;
    const nokkel = [b.tuer, synlig, kamera.fov, kamera.aspect, e[0], e[1], e[2], e[8], e[9], e[10], e[12], e[13], e[14]].map((x) => (typeof x === 'number' ? x.toFixed(3) : x)).join(',');
    if (nokkel === forrige) return;
    forrige = nokkel;
    let n = 0;
    const R = b.rekkevidde;
    if (synlig && b.tuer > 0 && Math.hypot(k.x - midt.x, k.z - midt.z) < OMRADE + R) {
      pv.multiplyMatrices(kamera.projectionMatrix, kamera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(pv);
      const F = felt.F;
      const fx0 = Math.max(0, Math.floor((k.x - R - (midt.x - OMRADE)) / FLIS)); const fx1 = Math.min(F - 1, Math.floor((k.x + R - (midt.x - OMRADE)) / FLIS));
      const fz0 = Math.max(0, Math.floor((k.z - R - (midt.z - OMRADE)) / FLIS)); const fz1 = Math.min(F - 1, Math.floor((k.z + R - (midt.z - OMRADE)) / FLIS));
      soyler.fill(0);
      for (let fz = fz0; fz <= fz1; fz += 1) {
        for (let fx = fx0; fx <= fx1; fx += 1) {
          const i0 = felt.start[fz * F + fx]; const i1 = felt.start[fz * F + fx + 1];
          if (i0 === i1) continue;
          /* Hele ruta i oppslaget utenfor synsfeltet: hopp over alle tuene i den. */
          kule.center.set(midt.x - OMRADE + (fx + 0.5) * FLIS, felt.y[i0], midt.z - OMRADE + (fz + 0.5) * FLIS);
          kule.radius = FLIS * 0.75 + 8;
          if (!frustum.intersectsSphere(kule)) continue;
          for (let i = i0; i < i1 && n < valgt.length; i += 1) {
            const d = Math.hypot(felt.x[i] - k.x, felt.y[i] - k.y, felt.z[i] - k.z);
            if (d >= R) continue;
            kule.center.set(felt.x[i], felt.y[i], felt.z[i]);
            kule.radius = felt.b[i];
            if (!frustum.intersectsSphere(kule)) continue;
            valgt[n] = i; avstand[n] = d;
            soyler[Math.min(SOYLER - 1, Math.floor(d / R * SOYLER))] += 1;
            n += 1;
          }
        }
      }
    }
    /* For mange: rekkevidden kortes inn til budsjettet holder. */
    let grense = R;
    if (n > b.tuer) {
      let sum = 0;
      for (let i = 0; i < SOYLER; i += 1) {
        if (sum + soyler[i] > b.tuer) { grense = Math.max(i, 1) / SOYLER * R; break; }
        sum += soyler[i];
      }
    }
    const antall = [0, 0];
    for (let j = 0; j < n; j += 1) {
      const d = avstand[j];
      if (d >= grense) continue;
      const i = valgt[j];
      /* Tuene vokser opp av bakken mot kanten av rekkevidden, hver i sitt tempo, så kanten ikke synes. */
      const vekst = glatt(grense * (0.98 - 0.25 * felt.t[i]), grense * 0.62, d);
      if (vekst < 0.04) continue;
      const o = nett[felt.slag[i]];
      const nr = antall[felt.slag[i]];
      const w = felt.b[i] * (0.6 + 0.4 * vekst); const h = felt.h[i] * vekst;
      const c = felt.c[i]; const s = felt.s[i];
      const m = o.instanceMatrix.array;
      const til = nr * 16;
      m[til] = w * c; m[til + 1] = 0; m[til + 2] = -w * s; m[til + 3] = 0;
      m[til + 4] = 0; m[til + 5] = h; m[til + 6] = 0; m[til + 7] = 0;
      m[til + 8] = w * s; m[til + 9] = 0; m[til + 10] = w * c; m[til + 11] = 0;
      m[til + 12] = felt.x[i]; m[til + 13] = felt.y[i]; m[til + 14] = felt.z[i]; m[til + 15] = 1;
      const f = o.instanceColor.array;
      f[nr * 3] = felt.farge[i * 3]; f[nr * 3 + 1] = felt.farge[i * 3 + 1]; f[nr * 3 + 2] = felt.farge[i * 3 + 2];
      antall[felt.slag[i]] += 1;
    }
    nett.forEach((o, i) => {
      o.count = antall[i];
      o.visible = synlig && o.count > 0;
      o.instanceMatrix.needsUpdate = true;
      o.instanceColor.needsUpdate = true;
    });
    tall.tuer = antall[0] + antall[1];
    tall.trekanter = tall.tuer * TREKANTER;
  };

  const forBilde = scene.onBeforeRender;
  scene.onBeforeRender = function velgTuer(...a) {
    if (forBilde) forBilde.apply(this, a);
    oppdater();
  };

  /* Bygges først når en profil som tegner tuer er i bruk. Laveste profil laster ingenting. */
  const start = () => (budsjett().tuer > 0 ? bygg().catch((e) => console.warn('Lav vegetasjon kunne ikke lages. Bakken vises uten tuer.', e)) : Promise.resolve());
  rot.addEventListener('viser:kvalitet', () => { start(); forrige = ''; tegn(); });

  const vis = (pa) => { synlig = !!pa; forrige = ''; tegn(); };
  rot.viserLavvekst = { status: () => ({ ...tall, synlig, budsjett: budsjett() }), vis, oppdater: () => { forrige = ''; tegn(); } };
  await start();
  return rot.viserLavvekst;
}
