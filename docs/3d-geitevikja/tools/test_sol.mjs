/*
 * Kontrollregning for assets/3d/viser-sol.js. Kjøres fra repo-roten:
 *
 *   node docs/3d-geitevikja/tools/test_sol.mjs
 *
 * Tre slags kontroller:
 *  1. Mot kjente sammenhenger: solhøyden ved sann middag ved solvervene, soloppgang rett
 *     øst kl. 06 soltid ved jevndøgn, sann middag rett sør.
 *  2. Mot en uavhengig fasit: PROJ for bredde, lengde og konvergens, og PyEphem for solas
 *     posisjon. Fasiten er laget med kontroll_sol.py og ligger innlimt under.
 *  3. Norsk tid mot nettleserens egen tidssonetabell for Europe/Oslo.
 */
import { readFileSync } from 'node:fs';
import { utmTilGeo, solposisjon, norskForskyvning, norskTilUtc, soldag, solretning } from '../../../assets/3d/viser-sol.js';

const modell = JSON.parse(readFileSync(new URL('../../../data/geitevikja.modell.json', import.meta.url), 'utf8'));
const FASIT = {
  bredde: 60.3497806, lengde: 5.1241767, konvergens_proj: -3.36959, konvergens_geodet: -3.36974,
  sol: [
    {"utc": "2026/3/20 06:00:00", "ms": 1773986400000, "asimut": 92.8936, "hoyde": 1.4776},
    {"utc": "2026/3/20 11:40:00", "ms": 1774006800000, "asimut": 178.0036, "hoyde": 29.5822},
    {"utc": "2026/3/20 17:00:00", "ms": 1774026000000, "asimut": 259.7983, "hoyde": 5.797},
    {"utc": "2026/6/21 03:00:00", "ms": 1782010800000, "asimut": 44.4745, "hoyde": 2.9809},
    {"utc": "2026/6/21 05:00:00", "ms": 1782018000000, "asimut": 69.3864, "hoyde": 15.3294},
    {"utc": "2026/6/21 11:40:00", "ms": 1782042000000, "asimut": 179.4969, "hoyde": 53.0859},
    {"utc": "2026/6/21 13:00:00", "ms": 1782046800000, "asimut": 209.1318, "hoyde": 50.6297},
    {"utc": "2026/6/21 18:00:00", "ms": 1782064800000, "asimut": 285.958, "hoyde": 17.9859},
    {"utc": "2026/6/21 20:30:00", "ms": 1782073800000, "asimut": 317.0944, "hoyde": 2.3511},
    {"utc": "2026/9/21 07:00:00", "ms": 1789974000000, "asimut": 108.8827, "hoyde": 11.1891},
    {"utc": "2026/9/21 15:30:00", "ms": 1790004600000, "asimut": 243.0088, "hoyde": 15.0716},
    {"utc": "2026/12/21 09:00:00", "ms": 1797843600000, "asimut": 144.4026, "hoyde": 0.2955},
    {"utc": "2026/12/21 11:40:00", "ms": 1797853200000, "asimut": 180.5626, "hoyde": 6.2094},
    {"utc": "2026/12/21 14:00:00", "ms": 1797861600000, "asimut": 212.2904, "hoyde": 1.3387},
    {"utc": "2031/7/10 16:00:00", "ms": 1941465600000, "asimut": 258.5139, "hoyde": 32.0525},
  ],
  opp_ned: [
    {"dag": "2026/3/21", "opp_utc": "05:38:16", "ned_utc": "17:56:26"},
    {"dag": "2026/6/21", "opp_utc": "02:11:13", "ned_utc": "21:11:23"},
    {"dag": "2026/9/21", "opp_utc": "05:21:06", "ned_utc": "17:42:40"},
    {"dag": "2026/12/21", "opp_utc": "08:44:51", "ned_utc": "14:30:15"},
  ],
};

let feil = 0;
const d = (v, n = 2) => v.toFixed(n);
const sjekk = (navn, verdi, fasit, toleranse, enhet = '°') => {
  const avvik = Math.abs(verdi - fasit);
  const ok = avvik <= toleranse;
  if (!ok) feil += 1;
  console.log((ok ? 'OK   ' : 'FEIL ') + navn + ': regnet ' + d(verdi, 3) + enhet + ', fasit ' + d(fasit, 3) + enhet + ', avvik ' + d(avvik, 3) + ' (tillatt ' + toleranse + ')');
};
const klokke = (min) => String(Math.floor(min / 60)).padStart(2, '0') + '.' + String(Math.round(min % 60)).padStart(2, '0');

const [ost, nord] = modell.modellorigo.utm;
const geo = utmTilGeo(ost, nord);
console.log('Sted: UTM32 ' + ost + ', ' + nord + ' gir bredde ' + d(geo.bredde, 5) + ', lengde ' + d(geo.lengde, 5) + ', konvergens ' + d(geo.konvergens, 3) + '°\n');

console.log('1. Sted og nordretning, mot PROJ');
sjekk('bredde', geo.bredde, FASIT.bredde, 1e-6);
sjekk('lengde', geo.lengde, FASIT.lengde, 1e-6);
sjekk('konvergens mot PROJ sin faktor', geo.konvergens, FASIT.konvergens_proj, 0.001);
sjekk('konvergens mot retning på ellipsoiden', geo.konvergens, FASIT.konvergens_geodet, 0.001);
sjekk('konvergens mot kuleformelen atan(tan(dl) sin(b))', geo.konvergens,
  Math.atan(Math.tan((geo.lengde - 9) * Math.PI / 180) * Math.sin(geo.bredde * Math.PI / 180)) * 180 / Math.PI, 0.01);
/* Rutenettets nord peker vest for sann nord her. Sola rett i sann nord skal derfor ligge litt øst for modellens nord. */
const n = solretning(0, 0, geo.konvergens);
sjekk('sann nord i modellen, x mot øst', n[0], Math.sin(-geo.konvergens * Math.PI / 180), 1e-9, '');
if (!(n[0] > 0 && n[2] < 0)) { feil += 1; console.log('FEIL sann nord peker feil vei i modellen'); }
const s = solretning(180, 30, geo.konvergens);
if (!(s[2] > 0 && s[1] > 0)) { feil += 1; console.log('FEIL sola i sør gir ikke positiv z (sør) i modellen'); }
else console.log('OK   sola i sør ligger på +z (sør) i modellen, så skyggen faller mot -z (nord)');

console.log('\n2. Sann middag ved solvervene: geometrisk høyde skal være 90 - bredde +/- 23,44');
for (const [navn, mnd, fortegn] of [['21. juni 2026', 6, 1], ['21. desember 2026', 12, -1]]) {
  let best = { h: -99 };
  for (let min = 0; min < 1440; min += 1) {
    const p = solposisjon(norskTilUtc(2026, mnd, 21, min), geo.bredde, geo.lengde);
    if (p.geometrisk > best.h) best = { h: p.geometrisk, min, p };
  }
  sjekk(navn + ', høyde ved sann middag (kl. ' + klokke(best.min) + ')', best.h, 90 - geo.bredde + fortegn * 23.44, 0.02);
  sjekk(navn + ', retning ved sann middag', best.p.asimut, 180, 0.3);
  sjekk(navn + ', soltid ved sann middag', best.p.soltid / 60, 12, 0.02, ' t');
}

console.log('\n3. Jevndøgn 20. mars 2026: sola skal stå opp rett i øst kl. 06 soltid og gå ned rett i vest kl. 18');
{
  let forrige = null;
  for (let min = 0; min <= 1440; min += 0.25) {
    const p = solposisjon(norskTilUtc(2026, 3, 20, min), geo.bredde, geo.lengde);
    if (forrige && forrige.geometrisk < 0 && p.geometrisk >= 0) {
      sjekk('retning når sentrum krysser horisonten, opp (kl. ' + klokke(min) + ' norsk tid)', p.asimut, 90, 0.6);
      sjekk('soltid, opp', p.soltid / 60, 6, 0.05, ' t');
    }
    if (forrige && forrige.geometrisk >= 0 && p.geometrisk < 0) {
      sjekk('retning når sentrum krysser horisonten, ned (kl. ' + klokke(min) + ' norsk tid)', p.asimut, 270, 0.6);
      sjekk('soltid, ned', p.soltid / 60, 18, 0.05, ' t');
    }
    forrige = p;
  }
  const sd = soldag(2026, 3, 20, geo.bredde, geo.lengde);
  const p = solposisjon(norskTilUtc(2026, 3, 20, sd.middag), geo.bredde, geo.lengde);
  sjekk('høyde ved sann middag ved jevndøgn', p.geometrisk, 90 - geo.bredde, 0.15);
}

console.log('\n4. Mot PyEphem, geometrisk posisjon uten lysbrytning');
let storstA = 0; let storstH = 0;
for (const r of FASIT.sol) {
  const p = solposisjon(r.ms, geo.bredde, geo.lengde);
  const dA = Math.abs(((p.asimut - r.asimut + 540) % 360) - 180);
  const dH = Math.abs(p.geometrisk - r.hoyde);
  storstA = Math.max(storstA, dA); storstH = Math.max(storstH, dH);
  const ok = dA <= 0.05 && dH <= 0.05;
  if (!ok) feil += 1;
  console.log((ok ? 'OK   ' : 'FEIL ') + r.utc + ' UTC: retning ' + d(p.asimut) + ' mot ' + d(r.asimut) + ', høyde ' + d(p.geometrisk) + ' mot ' + d(r.hoyde));
}
console.log('     største avvik: retning ' + d(storstA, 3) + '°, høyde ' + d(storstH, 3) + '° (tillatt 0,05)');

console.log('\n5. Soloppgang og solnedgang i norsk tid, mot PyEphem (øvre rand, 34 bueminutter lysbrytning)');
for (const r of FASIT.opp_ned) {
  const [ar, mnd, dag] = r.dag.split('/').map(Number);
  const sd = soldag(ar, mnd, dag, geo.bredde, geo.lengde);
  const lokal = (hms) => {
    const [t, m, sek] = hms.split(':').map(Number);
    return t * 60 + m + sek / 60 + norskForskyvning(Date.UTC(ar, mnd - 1, dag, t, m));
  };
  sjekk(r.dag + ' opp, kl. ' + klokke(sd.opp), sd.opp, lokal(r.opp_utc), 1.5, ' min');
  sjekk(r.dag + ' ned, kl. ' + klokke(sd.ned), sd.ned, lokal(r.ned_utc), 1.5, ' min');
}

console.log('\n6. Norsk tid med sommertid, mot tidssonetabellen for Europe/Oslo, hver time 2024 til 2031');
{
  const fmt = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Oslo', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' });
  let avvik = 0; let antall = 0;
  for (let ms = Date.UTC(2024, 0, 1); ms < Date.UTC(2032, 0, 1); ms += 3600000) {
    const del = Object.fromEntries(fmt.formatToParts(ms).map((x) => [x.type, +x.value]));
    const forskyvning = (Date.UTC(del.year, del.month - 1, del.day, del.hour, del.minute) - ms) / 60000;
    antall += 1;
    if (forskyvning !== norskForskyvning(ms)) avvik += 1;
    if (norskTilUtc(del.year, del.month, del.day, del.hour * 60 + del.minute) !== ms && forskyvning === norskForskyvning(ms + 3600000)) avvik += 1;
  }
  if (avvik) feil += 1;
  console.log((avvik ? 'FEIL ' : 'OK   ') + antall + ' timer kontrollert, ' + avvik + ' avvik');
}

console.log(feil ? '\n' + feil + ' FEIL' : '\nAlt stemmer.');
process.exit(feil ? 1 : 0);
