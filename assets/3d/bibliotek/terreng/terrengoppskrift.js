// Terrengoppskriften for nettleseren: hvilket materiale terrenget får ut fra helning,
// høyde over sjø og kurvatur. Samme regel som i
// docs/3d-geitevikja/tools/bibliotek/terrengoppskrift.py (numpy og Blender-nodegruppe).
// Geometrien røres ikke. Summen av vektene er alltid 1.
//
//   hoyde     meter over sjø (kote)
//   helning   grader fra vannrett
//   kurvatur  meter: snittet av terrenget rundt punktet minus punktet selv.
//             Positiv i søkk, negativ på rygger. 0 hvis ukjent.
//   stoy      -1 til 1, valgfri. Gjør overgangene ujevne.
//   trehoyde  meter vegetasjon over bakken, valgfri.

export const TERRENGMATERIALER = ['berg', 'lyng', 'gress', 'mose', 'fjaere'];

function ss(a, b, x) {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

export function terrengvekter({ hoyde, helning, kurvatur = 0, stoy = 0, trehoyde = 0 }) {
  const fjaere = 1 - ss(0.4, 1.4, hoyde + 0.3 * stoy);
  const strand = 1 - ss(2.0, 4.5, hoyde + 0.8 * stoy);
  const bratt = ss(18, 34, helning + 5 * stoy);
  const rygg = ss(0.02, 0.07, -kurvatur);
  const skrinn = ss(0.45, 0.90, stoy);
  const skog = ss(2, 6, trehoyde);
  const berg = Math.max(Math.max(bratt, 0.9 * rygg, 0.6 * skrinn) * (1 - 0.7 * skog), strand);
  const sokk = ss(0.02, 0.08, kurvatur);
  const jord = 1 - berg;
  const gress = jord * (1 - ss(6, 16, helning)) * (0.35 + 0.65 * sokk);
  const mose = (jord - gress) * Math.max(sokk * ss(10, 22, helning), 0.6 * skog);
  const lyng = jord - gress - mose;
  const t = 1 - fjaere;
  return { berg: berg * t, lyng: lyng * t, gress: gress * t, mose: mose * t, fjaere };
}

// Vekter per hjørne i et terrengnett, til bruk som vertexfarger eller egne attributter.
// posisjoner og normaler er flate tabeller (x, y, z) med y opp, slik glTF og three.js har dem.
// kote0 er y-verdien som tilsvarer kote 0. Gir Float32Array med fem tall per hjørne i
// rekkefølgen TERRENGMATERIALER. Kurvaturen anslås ikke her: bruk terreng-splat.png når
// søkk og rygger skal med.
export function vekterForNett(posisjoner, normaler, { kote0 = 0, stoy = null } = {}) {
  const n = posisjoner.length / 3;
  const ut = new Float32Array(n * 5);
  for (let i = 0; i < n; i++) {
    const ny = Math.min(1, Math.abs(normaler[i * 3 + 1]));
    const v = terrengvekter({
      hoyde: posisjoner[i * 3 + 1] - kote0,
      helning: (Math.acos(ny) * 180) / Math.PI,
      stoy: stoy ? stoy(posisjoner[i * 3], posisjoner[i * 3 + 2]) : 0,
    });
    TERRENGMATERIALER.forEach((m, j) => { ut[i * 5 + j] = v[m]; });
  }
  return ut;
}

// Leser vekter fra terreng-splat.png (R berg, G gress, B mose, resten lyng). rgb er 0 til 255.
export function vekterFraSplat(r, g, b, hoyde) {
  const fjaere = 1 - ss(0.4, 1.4, hoyde);
  const t = (1 - fjaere) / 255;
  return { berg: r * t, gress: g * t, mose: b * t, lyng: Math.max(0, 255 - r - g - b) * t, fjaere };
}
