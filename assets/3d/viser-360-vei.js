/*
 * MCTY – Geitevikja: veien mellom punktene i 360-omvisningen (fase J).
 *
 * Egen fil som viser-360.js henter første gang et bilde med markører åpnes, så koden for
 * 360-visningen ikke vokser for dem som ikke bruker omvisningen. Ingen avhengigheter.
 */

/*
 * Hvor markøren mot et naborom skal stå. En rett linje mot naborommets ståsted
 * kan gå gjennom en vegg, så markøren settes i passasjen en faktisk går gjennom:
 *  - døråpningen mellom rommene (interior.etasjer[].dorer), den første på veien når
 *    veien går gjennom flere rom,
 *  - trappa når rommene ligger i hver sin etasje (interior.trapp),
 *  - åpningen i fasaden når det ikke er noen innvendig dør, som mellom stue og terrasse.
 * Står begge punktene i samme rom, eller i hvert sitt hus, er det fri sikt og funksjonen
 * gir null. Da brukes naboens ståsted som før. a og b er utsiktspunkt med bygg, lokal_mm
 * og interior. Svaret er { mm: [x, y, z] i byggets lokale mål, via: 'dor' | 'trapp' | 'fasade' }.
 *
 * Markøren står 0,9 m over gulvet, men aldri mer enn rundt 15 grader under øyehøyde, så en
 * åpning tett ved ståstedet ikke havner under bildekanten. tidligere er svarene for markørene
 * som alt står i bildet: en ny markør i samme åpning settes over dem.
 */
const MARKOR_OVER_GULV = 900;
function iPolygon(p, x, y) {
  let inne = false;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
    if ((p[i][1] > y) !== (p[j][1] > y) && x < ((p[j][0] - p[i][0]) * (y - p[i][1])) / (p[j][1] - p[i][1]) + p[i][0]) inne = !inne;
  }
  return inne;
}
export function passasje(modell, a, b, tidligere) {
  const r = apning(modell, a, b);
  if (!r) return null;
  const like = (tidligere || []).filter((t) => t && Math.hypot(t.mm[0] - r.mm[0], t.mm[1] - r.mm[1]) < 50).length;
  const avstand = Math.hypot(r.mm[0] - a.lokal_mm[0], r.mm[1] - a.lokal_mm[1]);
  r.mm[2] = Math.max(r.mm[2], a.lokal_mm[2] - avstand * 0.27) + like * 480;
  return r;
}

/* Navnet på markøren: bare rommet innenfor samme bolig, med bolig eller hus foran ellers. */
export function navn(fra, til) {
  const kort = til.valg.replace(/^Bolig [A-Z], /, '').replace(/^fra /, '');
  if (fra.id.slice(0, -fra.id.split('-').slice(3).join('-').length) === til.id.slice(0, -til.id.split('-').slice(3).join('-').length)) return kort;
  return (fra.gruppe === til.gruppe ? til.valg.replace(/, .*/, '') : til.gruppe) + ', ' + kort;
}

function apning(modell, a, b) {
  const inter = modell.interior;
  if (!inter || !a || !b || !a.lokal_mm || !b.lokal_mm || a.bygg !== b.bygg) return null;
  const etasjeAv = (u) => inter.etasjer.find((e) => e.id === (u.interior || [])[0])
    || inter.etasjer.filter((e) => u.lokal_mm[2] >= e.gulv).pop() || inter.etasjer[0];
  const romVed = (e, x, y) => e.rom.find((r) => iPolygon(r.polygon, x, y)) || null;
  const ea = etasjeAv(a);
  const eb = etasjeAv(b);
  const ra = romVed(ea, a.lokal_mm[0], a.lokal_mm[1]);
  if (ea !== eb) {
    /* Trappa: nederste trinn sett fra etasjen under, øverste sett fra etasjen over. */
    const trapp = inter.trapp && inter.trapp.boliger && ra && inter.trapp.boliger[ra.bolig];
    if (!trapp || !trapp.trinn || trapp.trinn.length < 4) return null;
    const opp = eb.gulv > ea.gulv;
    const t = trapp.trinn[opp ? 0 : trapp.trinn.length - 1];
    const midt = t.reduce((m, q) => [m[0] + q[0] / t.length, m[1] + q[1] / t.length], [0, 0]);
    return { mm: [midt[0], midt[1], ea.gulv + (opp ? MARKOR_OVER_GULV : 500)], via: 'trapp' };
  }
  const rb = romVed(eb, b.lokal_mm[0], b.lokal_mm[1]);
  if (!ra || !rb || ra === rb) return null;
  /* Dørene som kanter mellom rommene: rommet rett innenfor på hver side av døra. */
  const dorer = (ea.dorer || []).map((d) => {
    const xs = d.map((q) => q[0]);
    const ys = d.map((q) => q[1]);
    const midt = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
    const bx = Math.max(...xs) - Math.min(...xs);
    const by = Math.max(...ys) - Math.min(...ys);
    const ut = bx < by ? [bx / 2 + 250, 0] : [0, by / 2 + 250];
    return { midt, rom: [romVed(ea, midt[0] - ut[0], midt[1] - ut[1]), romVed(ea, midt[0] + ut[0], midt[1] + ut[1])] };
  }).filter((d) => d.rom[0] && d.rom[1] && d.rom[0] !== d.rom[1]);
  /* Bredde først fra rommet en står i. Den første døra på den korteste veien er svaret. */
  const sett = new Set([ra]);
  let front = [{ rom: ra, forst: null }];
  while (front.length) {
    const neste = [];
    for (const f of front) {
      for (const d of dorer) {
        const i = d.rom.indexOf(f.rom);
        if (i < 0 || sett.has(d.rom[1 - i])) continue;
        const forst = f.forst || d;
        if (d.rom[1 - i] === rb) return { mm: [forst.midt[0], forst.midt[1], ea.gulv + MARKOR_OVER_GULV], via: 'dor' };
        sett.add(d.rom[1 - i]);
        neste.push({ rom: d.rom[1 - i], forst });
      }
    }
    front = neste;
  }
  /* Ingen innvendig dør, som mellom stue og terrasse: der linja mellom punktene går ut av rommet. */
  const dx = b.lokal_mm[0] - a.lokal_mm[0];
  const dy = b.lokal_mm[1] - a.lokal_mm[1];
  const n = Math.max(2, Math.ceil(Math.hypot(dx, dy) / 20));
  let ut = null;
  let inn = null;
  for (let i = 1; i < n; i++) {
    const r = romVed(ea, a.lokal_mm[0] + (dx * i) / n, a.lokal_mm[1] + (dy * i) / n);
    if (ut === null && r !== ra) ut = i;
    if (r === rb) { inn = i; break; }
  }
  if (ut === null || inn === null) return null;
  const k = (ut + inn) / 2 / n;
  return { mm: [a.lokal_mm[0] + dx * k, a.lokal_mm[1] + dy * k, ea.gulv + MARKOR_OVER_GULV], via: 'fasade' };
}
