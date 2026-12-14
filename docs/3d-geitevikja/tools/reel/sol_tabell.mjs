/*
 * Solas plass for hvert bilde i sol-opptaket til Instagram-filmen (FASE-I2).
 *
 *   node docs/3d-geitevikja/tools/reel/sol_tabell.mjs [--dato 2027-06-21] [--fra 420] [--til 1320] [--antall 451]
 *
 * Regnestykket er nettsidens eget: solposisjon(), norskTilUtc(), utmTilGeo() og solretning() hentes
 * rett fra assets/3d/viser-sol.js, og stedet fra modellorigo i data/geitevikja.modell.json. Tabellen
 * skrives til soltabell.json ved siden av denne filen. Der leser tidslinje_sol.py den, så Blender
 * slipper å regne noe selv og sola i filmen står der den står i 3D-modellen på nettsiden.
 *
 * asimut er fra sann nord. asimut_rutenett er dreid med meridiankonvergensen og er den som gjelder
 * i scenen, der y peker mot rutenettets nord. hoyde er med lysbrytning, som på nettsiden.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { utmTilGeo, solposisjon, norskTilUtc, norskForskyvning, soldag, solretning } from '../../../../assets/3d/viser-sol.js';

const valg = { dato: '2027-06-21', fra: '420', til: '1320', antall: '451' };
for (let i = 2; i < process.argv.length; i += 2) valg[process.argv[i].replace(/^--/, '')] = process.argv[i + 1];
const [ar, maned, dag] = valg.dato.split('-').map(Number);
const fra = Number(valg.fra);
const til = Number(valg.til);
const antall = Number(valg.antall);

const modell = JSON.parse(readFileSync(new URL('../../../../data/geitevikja.modell.json', import.meta.url), 'utf8'));
const [ost, nord] = modell.modellorigo.utm;
const geo = utmTilGeo(ost, nord, modell.modellorigo.utm_sone || 32);
const to = (n) => String(n).padStart(2, '0');
const klokke = (min) => to(Math.floor(min / 60) % 24) + '.' + to(Math.round(min) % 60);
const r = (v, n) => Number(v.toFixed(n));

const bilder = [];
for (let k = 0; k < antall; k += 1) {
  const minutter = fra + ((til - fra) * k) / (antall - 1);
  const ms = norskTilUtc(ar, maned, dag, minutter);
  const p = solposisjon(ms, geo.bredde, geo.lengde);
  const v = solretning(p.asimut, p.hoyde, geo.konvergens);              /* GLB: x øst, y opp, z sør */
  bilder.push({
    k, minutter: r(minutter, 3), klokke: klokke(minutter), utc: new Date(ms).toISOString(),
    asimut: r(p.asimut, 4), hoyde: r(p.hoyde, 4), geometrisk: r(p.geometrisk, 4),
    asimut_rutenett: r((((p.asimut - geo.konvergens) % 360) + 360) % 360, 4),
    retning_scene: [r(v[0], 6), r(-v[2], 6), r(v[1], 6)],                 /* scenen: x øst, y nord, z opp */
  });
}
const d = soldag(ar, maned, dag, geo.bredde, geo.lengde);
const ut = {
  _merknad: 'Laget av sol_tabell.mjs med regnestykket i assets/3d/viser-sol.js. Ikke rett for hånd.',
  dato: valg.dato, fra_minutter: fra, til_minutter: til, antall,
  sted: { utm32: [ost, nord], bredde: r(geo.bredde, 5), lengde: r(geo.lengde, 5), konvergens: r(geo.konvergens, 4) },
  utc_forskyvning_minutter: norskForskyvning(norskTilUtc(ar, maned, dag, fra)),
  sol_opp: klokke(d.opp), sol_ned: klokke(d.ned), sann_middag: klokke(d.middag),
  bilder,
};
const fil = new URL('./soltabell.json', import.meta.url);
writeFileSync(fil, JSON.stringify(ut, null, 1) + '\n');
console.log(`${valg.dato}: ${antall} tidspunkter fra kl. ${klokke(fra)} til kl. ${klokke(til)}, sol opp ${ut.sol_opp}, ned ${ut.sol_ned}, sann middag ${ut.sann_middag}`);
for (const b of bilder.filter((x) => x.minutter % 180 === 0)) console.log(`  kl. ${b.klokke}: asimut ${b.asimut.toFixed(1)}° (rutenett ${b.asimut_rutenett.toFixed(1)}°), høyde ${b.hoyde.toFixed(1)}°`);
