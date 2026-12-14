/*
 * Lys og materialer i MCTY 3D-viser.
 *
 * Eier: overflatene (materialene), det bakte omgivelseslyset, himmelen, lyset fra
 * himmelen, tonemapping og sjøen. Eier ikke sola: retningslyset settes opp i viser.js
 * og flyttes av viser-sol.js. Denne filen leser retningen fra scenen før hver tegning
 * (se synk), så himmel, dis og sjø følger sola uten at noen trenger å si fra. Fargen på
 * sollyset settes her, fordi den hører til himmelen: varmere når sola står lavt.
 *
 * Alt her er illustrasjon. Fargene på huset er arbeidsfargene fra modelldataene.
 * Teksturene fra assets/3d/bibliotek/ legger bare struktur oppå fargen: bord i
 * kledningen, korn i betong og grus. Terrenget utenfor huset får farge etter
 * terrengoppskriften i biblioteket (berg, lyng, gress, mose, fjære). Ingenting av dette
 * er materialvalg, og ingenting av det ligger i GLB-filene.
 *
 * Det lastes i to steg. Først vises modellen med regnede farger, uten bildefiler. Så
 * hentes teksturer og himmel (detaljer()), og overflatene bygges om når de er kommet.
 *
 * Det bakte omgivelseslyset ligger i GLB-filene som hjørneattributtet _AO, laget av
 * docs/3d-geitevikja/tools/bak_ao.py. Det demper bare lyset fra himmelen, aldri sola.
 *
 * GLB-filene har verken UV-koordinater eller normaler. Teksturene legges derfor ut i
 * meter i verden: langs veggen og opp på loddrette flater, rett ovenfra på vannrette.
 */
const BIB = new URL('./bibliotek/', import.meta.url).href;

/*
 * Farger utenom huset, i sRGB. Ingen av dem har kilde, se FASE-C-web.md.
 */
const PALETT = {
  vegetasjon: '#4f5c40',
  vegetasjonLys: '#667250',
  nabovegg: '#aaa69c',
  nabotak: '#5f5e5c',
  sjo: '#16323d',
  senit: '#6f9ccb',
  horisont: '#d3dde4',
  horisontLav: '#ecd2b4',
  bakkedis: '#9aa39c',
  solskinn: '#fff1d6',
  himmellys: '#e6eef8',
  bakkelys: '#8a8372',
  bunn: '#3f4a45',
};
/*
 * Terrengfargene er snittfargene til bibliotekets teksturer (tone_lin i materialer.json,
 * lineært lys), så bildet ikke skifter tone når teksturene kommer.
 */
const TONER = {
  berg: [0.189, 0.184, 0.164],
  lyng: [0.098, 0.088, 0.042],
  gress: [0.115, 0.15, 0.048],
  mose: [0.075, 0.11, 0.03],
  fjaere: [0.055, 0.047, 0.032],
  grus: [0.27, 0.262, 0.245],
};

/*
 * Fase G: bakkedekket følger det eieren har observert på stedet (Google Street View, mai 2026): mest
 * grønt gress og eng mellom berget, lite lyng, og grå gneis med rosa årer. Ingen bilder er brukt.
 * Gresset brytes fortsatt opp i flekker der lyng og mose tar over, litt av det
 * er vissent, og bakken er mørkere og litt blankere der den er fuktig. Samme grep som i
 * Blender-scenen (tools/scene/terreng.py). Mønsteret er regnet, ikke målt.
 */
const HEI = {
  flekk: [0.36, 0.6],          /* terskler for heiflekkene i støyen */
  utGress: 0.22,               /* så mye av gresset som går ut i flekkene (fase G: var 0,72) */
  eng: 0.72,                   /* fase G: så mye av lyngen i kartet som vises som gress og eng der det ikke er bratt */
  bergtone: [0.74, 0.75, 0.78], /* fase G: grå gneis, mørkere og kjøligere enn teksturens lyse svaberg */
  gresstone: [0.74, 0.92, 0.6], /* fase G: frodig grønt gress */
  tilMose: 0.3,                /* så mye av det som blir mose, resten blir lyng */
  vissen: [1.25, 1.02, 0.56],  /* fargen på vissent gress, ganget med gressets lyshet */
  fukt: 0.3,                   /* mørkning i fuktige flekker */
  blank: 0.3,                  /* hvor mye lavere ruhet der */
};

/* Trekledningen når modelldataene ikke oppgir en trefarge: ubehandlet, lyst bartre. Lineært lys. Illustrasjon. */
const TREFARGE = [0.66, 0.47, 0.29];

const INNSTILLING = {
  eksponering: 0.9,
  sol: 3.6,             /* styrken på retningslyset. Sola skal være klart sterkere enn himmelen, ellers blir bildet flatt */
  himmellys: 1.4,       /* hemisfærelyset, brukt til himmelens lys er lastet */
  miljo: 1.8,           /* styrken på lyset fra himmelbildet (HDR), ved høy sol. Løftet, så vegger i skygge ikke blir svarte */
  aoMin: 0.3,           /* så mye av himmellyset som er igjen der hjørnet er helt inneklemt */
  bordbredde: 0.148,    /* meter. Illustrasjon: tegningene oppgir ikke bordbredde */
  sjoAlfa: 0.9,
  miljoMetning: 0.75,   /* himmellyset er svært blått. Så mye av fargen beholdes */
  bakke: [0.13, 0.13, 0.09],   /* bakkens snittfarge. Lyset som kommer nedenfra, er sollys kastet tilbake fra bakken */
  kroneskygge: 0.42,    /* hvor mye bakken mørknes under trekronene */
};

/* Himlene fra biblioteket. Den første brukes når sola står høyt, den andre når den står lavt. */
const HIMMEL = { hoy: 'lettskyet', lav: 'ettermiddag', skifte: [22, 32] };

/* Flatene på og ved huset: materialnavnet i GLB-filen, og hvilket materiale i biblioteket det får. */
const FLATER = {
  kledning: { bib: 'kledning', normal: 1.0, ruhetkart: true, bord: true },
  mork: { bib: 'mork', normal: 0.6 },
  tak: { bib: 'tak', normal: 0.8 },
  sokkel: { bib: 'sokkel' },
  dekke: { bib: 'dekke', normal: 0.7 },
  mur: { bib: 'mur', normal: 0.9, tung: true },
  betong: { bib: 'betong' },
  plata: { bib: 'grus', normal: 0.9, tung: true, direkte: true },
  /*
   * Vegger på bygg utenfor tomta: malt kledning. Bordene vises, men veggfargen i filen beholdes.
   * Veggene får i tillegg ujevn tone, svake striper og litt gråning (nabo), så de ikke står som
   * rene flater. Farge og aldring er antatt, ikke målt.
   */
  nabovegg: { bib: 'kledning', normal: 0.5, ruhetkart: true, nabo: true },
};
/* Aldring på veggene utenfor tomta: ujevn tone, striper nedover veggen, gråning. Antatt, ikke målt. */
const NABOALDRING = { tone: 0.2, striper: 0.09, graning: 0.2 };
/* Vinduene utenfor tomta er antatte flater. De er matte, så de ikke står som blanke, mørke ruter. */
const NABOVINDU = { ruhet: 0.36 };
const TYPE = { terreng: 'terreng', fjernterreng: 'terreng', vegetasjon: 'vegetasjon', nabobygg: 'nabobygg',
  glass: 'glass', rekkverk: 'rekkverk', sjo: 'sjo' };
const MYKE = ['terreng', 'plata'];   /* i husfilen: delte hjørner, skal ha myke normaler */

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
/* Støy: et lite bilde med tilfeldige gråtoner, lest med myk overgang mellom rutene. Billigere enn å regne den ut. */
uniform sampler2D tStoy;
float lysStoy(vec2 p) { return texture2D(tStoy, (p + 0.5) * 0.00390625).r; }
#ifdef LYS_HIMMELBILDE
uniform sampler2D tHimmelA;
uniform sampler2D tHimmelB;
uniform vec4 uHimmel;        /* dreining av bilde A og B (0 til 1), blanding mot B, lysstyrke */
uniform vec3 uHimmelHoyde;   /* solhøyde nå, solhøyde i bilde A og i bilde B, i radianer */
/*
 * Himmelbildet dreies om loddlinja til sola i bildet står i solas kompassretning, og
 * strekkes i høyden så den også står i riktig høyde. Horisont og senit ligger fast.
 */
vec3 lysBilde(sampler2D t, vec3 d, float dreining, float iBilde) {
  float e = asin(clamp(d.y, -1.0, 1.0));
  float na = uHimmelHoyde.x;
  float eb = e <= na ? e * iBilde / na : iBilde + (e - na) * (1.5707963 - iBilde) / (1.5707963 - na);
  return texture2D(t, vec2(atan(d.z, d.x) * 0.15915494 + 0.5 + dreining, max(eb, 0.006) * 0.31830989 + 0.5)).rgb;
}
vec3 lysHimmel(vec3 d) {
  vec3 c = mix(lysBilde(tHimmelA, d, uHimmel.x, uHimmelHoyde.y), lysBilde(tHimmelB, d, uHimmel.y, uHimmelHoyde.z), uHimmel.z);
  /* Bildene er eksponert mørkt i biblioteket. De løftes, med myk avrunding mot hvitt i skyene. */
  c = 1.0 - exp(-c * 1.9);
  c *= uHimmel.w;
  return mix(c, uBakkedis, smoothstep(0.0, -0.2, d.y));
}
#else
vec3 lysHimmel(vec3 d) {
  vec3 c = mix(uHorisont, uSenit, pow(clamp(d.y, 0.0, 1.0), 0.6));
  c = mix(c, uBakkedis, smoothstep(0.0, -0.22, d.y));
  float s = max(dot(d, uSol), 0.0);
  return c + uSolskinn * (pow(s, 12.0) * 0.18 + pow(s, 160.0) * 0.5) * step(-0.05, d.y);
}
#endif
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

const PARS_FRAGMENT = /* glsl */`
#ifdef LYS_AO
varying float vAo;
#endif
uniform float uAoMin;
uniform float uBord;
uniform vec4 uGraning;       /* fargen treet gråner mot, og om gråningen er på (0 eller 1) */
uniform vec3 uBunn;
uniform vec3 uVeg;
uniform vec3 uVegLys;
uniform vec3 uNabovegg;
uniform vec3 uNabotak;
uniform vec3 uNaboaldring;   /* tone, striper, gråning på vegger utenfor tomta */
uniform vec3 uToneBerg;
uniform vec3 uToneLyng;
uniform vec3 uToneGress;
uniform vec3 uToneMose;
uniform vec3 uToneFjaere;
uniform vec3 uToneGrus;
uniform float uEng;           /* andelen av lyngen som vises som gress der det ikke er bratt */
uniform vec3 uBergtone;
uniform vec3 uGresstone;
uniform vec4 uHei;            /* terskler for heiflekkene, hvor mye gress som går ut, og hvor mye av det som blir mose */
uniform vec3 uVissen;         /* fargen på vissent gress, ganget med gressets lyshet */
uniform vec2 uFukt;           /* fuktige flekker: mørkning og hvor mye blankere */
uniform float uSpeilstyrke;
#ifdef LYS_TERRENG
uniform sampler2D tKrone;
uniform vec4 uKart;          /* kartutsnittet i modellen: x og z i nordvestre hjørne, 1 / sidelengde, kantsone i meter */
uniform float uKrone;
#ifdef LYS_TEKSTUR
uniform sampler2D tSplat;
uniform sampler2D tBerg;
uniform sampler2D tLyng;
uniform sampler2D tGress;
uniform sampler2D tMose;
uniform sampler2D tFjaere;
uniform vec4 uFlis;          /* meter per flis: berg, lyng, gress, mose */
uniform float uFlisFjaere;
#ifdef LYS_FIN
uniform sampler2D tBergN;
uniform sampler2D tLyngN;
#endif
#endif
#endif
#ifdef LYS_FLATE
#ifdef LYS_TEKSTUR
uniform sampler2D tFlate;
uniform vec3 uFlate;         /* meter per flis, styrke på normalkartet, ruhet (0 = behold) */
uniform vec3 uFlateSnitt;    /* teksturens snittfarge. Fargen deles på den, så arbeidsfargen blir snittet */
uniform float uFlateDirekte; /* 1 = fargen tas rett fra teksturen */
#ifdef LYS_NORMAL
uniform sampler2D tFlateN;
#endif
#ifdef LYS_RUHETKART
uniform sampler2D tFlateR;
#endif
#endif
#endif
#ifdef LYS_SJO
#ifdef LYS_TEKSTUR
uniform sampler2D tSjoN;
uniform vec3 uSjo;           /* meter per flis for de to lagene, styrke */
#endif
#endif
`;

/* Farge per overflate. Settes inn etter at normalen er kjent, før lyset regnes. */
const FARGE = {
  /*
   * Terreng. Inne i kartutsnittet (400 x 400 m) styres fordelingen av splat-kartet fra
   * biblioteket, regnet fra helning, høyde og kurvatur i Kartverkets terrengmodell.
   * Utenfor brukes samme regel på helningen i nettet. Bakken mørknes under trekronene.
   */
  terreng: /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  vec2 p = vVerden.xz;
  float kote = vVerden.y - uHav;
  float grov = lysStoy(p * 0.045);
  float middels = lysStoy(p * 0.21 + 17.0);
  float st = middels * 0.6 + lysStoy(p * 1.3) * 0.4 - 0.5;
  float helning = degrees(acos(clamp(nV.y, 0.0, 1.0)));
  /*
   * Kystlynghei: gresset står ikke som plen. Det brytes opp i flekker der lyng og mose tar over (hei),
   * noe av det er vissent, og bakken er mørkere der den er fuktig. Mønsteret er regnet, ikke målt.
   */
  float flekk = lysStoy(p * 0.085 + 31.0);
  float sig = lysStoy(p * 0.028 + 71.0);
  float hei = smoothstep(uHei.x, uHei.y, flekk * 0.65 + middels * 0.35);
  float vissen = smoothstep(0.3, 0.7, 1.0 - sig + st * 0.4);
  float fukt = smoothstep(0.6, 0.8, sig * 0.75 + (1.0 - middels) * 0.25);
  vec2 kuv = (p - uKart.xy) * uKart.z;
  vec2 kant = min(kuv, 1.0 - kuv) / (uKart.w * uKart.z);
  float inne = clamp(min(kant.x, kant.y), 0.0, 1.0);
  /* Vektene: berg, lyng, gress, mose. */
  vec4 w = vec4(0.0);
#ifdef LYS_TEKSTUR
  if (inne < 0.999)
#endif
  {
    float wB = smoothstep(20.0, 36.0, helning + 12.0 * st);
    wB = max(wB, 0.8 * smoothstep(0.58, 0.72, lysStoy(p * 0.07 + 41.0) * 0.7 + middels * 0.3));
    float wG = (1.0 - wB) * (1.0 - smoothstep(6.0, 16.0, helning)) * smoothstep(0.42, 0.8, grov * 0.65 + middels * 0.35);
    float wM = (1.0 - wB - wG) * 0.25 * smoothstep(0.5, 0.8, lysStoy(p * 0.11 + 9.0)) + wG * hei * uHei.w;
    wG *= 1.0 - hei * uHei.z;
    w = vec4(wB, 1.0 - wB - wG - wM, wG, wM);
  }
#ifdef LYS_TEKSTUR
  if (inne > 0.001) {
    vec3 sp = texture2D(tSplat, kuv).rgb;
    float sB = max(sp.r, smoothstep(22.0, 38.0, helning + 10.0 * st)) + st * 0.5;
    /* Gresset i kartet følger søkk som smale, skarpe striper. Det dempes og brytes opp, så det går over i lyngen. */
    float sG = sp.g * (0.45 + 0.5 * grov) * (1.0 - hei * uHei.z);
    float sM = sp.b + sp.g * hei * uHei.w;
    vec4 s = pow(max(vec4(sB, max(0.0, 1.0 - sp.r - sG - sM) + 0.15, sG, sM), 0.0), vec4(2.5));
    s /= s.x + s.y + s.z + s.w + 1e-4;
    w = mix(w, s, inne);
  }
#endif
  {
    float eng = uEng * w.y * (1.0 - smoothstep(16.0, 30.0, helning));
    w.z += eng;
    w.y -= eng;
  }
  float wF = 1.0 - smoothstep(0.4, 1.4, kote + 0.6 * st);
  w *= 1.0 - wF;
  /* Rosa årer i gneisen: smale bånd langs strøket. Regnet, ikke målt. */
  float are = lysStoy(vec2(p.x * 0.3 + middels * 2.0, p.y * 2.4) + 23.0);
  vec3 bergtone = uBergtone * mix(vec3(1.0), vec3(1.55, 1.06, 0.98), 0.55 * smoothstep(0.6, 0.68, are) * (1.0 - smoothstep(0.72, 0.8, are)));
  vec3 c = vec3(0.0);
#ifdef LYS_TEKSTUR
  vec3 cB = texture2D(tBerg, p / uFlis.x).rgb;
  vec3 cL = texture2D(tLyng, p / uFlis.y).rgb;
#ifdef LYS_FIN
  {
    /* Berget legges også inn fra sidene, så teksturen ikke strekkes i skjæringer og stup. */
    vec3 a = pow(abs(nV), vec3(6.0));
    a /= a.x + a.y + a.z;
    cB = cB * a.y + texture2D(tBerg, vVerden.zy / uFlis.x).rgb * a.x + texture2D(tBerg, vVerden.xy / uFlis.x).rgb * a.z;
  }
  /* Samme tekstur i stor målestokk bryter opp flismønsteret på avstand. */
  cB *= texture2D(tBerg, p / (uFlis.x * 5.1) + 0.61).rgb / uToneBerg * 0.5 + 0.5;
  cL *= texture2D(tLyng, p / (uFlis.y * 6.3) + 0.37).rgb / uToneLyng * 0.6 + 0.4;
#endif
  /* Lyngen skifter mellom brunt og rustrødt. Gresset er gulgrønt og vissent i flekker, ikke plengrønt. */
  cL *= mix(vec3(0.94, 1.0, 1.02), vec3(1.2, 0.95, 0.84), smoothstep(0.4, 0.75, flekk));
  vec3 cG = texture2D(tGress, p / uFlis.z).rgb;
  cG = mix(cG * uGresstone, dot(cG, vec3(0.3, 0.6, 0.1)) * uVissen, 0.06 + 0.2 * vissen);
  c = cB * bergtone * w.x + cL * w.y + cG * (w.z * 0.8) + texture2D(tMose, p / uFlis.w).rgb * w.w
    + texture2D(tFjaere, p / uFlisFjaere).rgb * wF;
#else
  float fin = lysStoy(p * 1.7 + 5.0);
  float naer = 1.0 - smoothstep(0.15, 0.6, fwidth(p.x) + fwidth(p.y));
  vec3 cG = mix(uToneGress * uGresstone, dot(uToneGress, vec3(0.3, 0.6, 0.1)) * uVissen, 0.06 + 0.2 * vissen);
  c = uToneBerg * bergtone * (0.9 + 0.2 * middels) * w.x + uToneLyng * w.y + cG * w.z + uToneMose * w.w + uToneFjaere * wF;
  c *= 1.0 + (fin - 0.5) * 0.3 * naer;
#endif
  c *= 0.74 + 0.52 * grov;
  /* Fuktige flekker: mørkere og litt blankere bakke der det gror. Ikke på bart berg og ikke i fjæra. */
  fukt *= w.y + w.z + w.w;
  c *= 1.0 - uFukt.x * fukt;
  c = mix(c, uBunn, smoothstep(0.0, -1.2, kote));
  c *= 1.0 - uKrone * inne * texture2D(tKrone, kuv).r;
  diffuseColor.rgb = c;
  roughnessFactor = mix(0.94 - uFukt.y * fukt, 0.55, wF);
#ifdef LYS_TEKSTUR
#ifdef LYS_FIN
  {
    vec3 dn = (texture2D(tBergN, p / uFlis.x).xyz * 2.0 - 1.0) * (w.x + wF) + (texture2D(tLyngN, p / uFlis.y).xyz * 2.0 - 1.0) * (w.y + w.z + w.w);
    normal = normalize((viewMatrix * vec4(normalize(nV + vec3(dn.x, 0.0, dn.y)), 0.0)).xyz);
  }
#endif
#endif
}
`,
  /*
   * Flater på og ved huset. Teksturen legges langs veggen og opp på loddrette flater og
   * rett ovenfra på vannrette. Fargen er arbeidsfargen ganger teksturen delt på teksturens
   * snitt, så snittet over flaten er arbeidsfargen. Uten tekstur får kledningen bord som
   * er regnet ut: en mørk fuge og litt ulik tone fra bord til bord.
   */
  flate: /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
#ifdef LYS_TEKSTUR
  vec3 tang = vec3(1.0, 0.0, 0.0);
  vec3 bit = vec3(0.0, 0.0, 1.0);
  vec2 uv = vVerden.xz;
  if (abs(nV.y) < 0.6) {
    vec2 langs = normalize(vec2(-nV.z, nV.x));
    tang = vec3(langs.x, 0.0, langs.y);
    bit = vec3(0.0, 1.0, 0.0);
    uv = vec2(dot(vVerden.xz, langs), vVerden.y);
  }
  uv /= uFlate.x;
  vec3 t = texture2D(tFlate, uv).rgb;
  vec3 struktur = t / uFlateSnitt;
  float graning = 0.0;
#ifdef LYS_BORD
  if (abs(nV.y) < 0.6) {
    /* Trekledning: årer og fuger fra teksturen forsterkes, og hvert bord får sin egen tone. */
    float bord = floor(uv.x * uFlate.x / uBord);
    float vegg = floor(tang.x * 3.0 + tang.z * 7.0);
    float tone = (lysHash(vec2(bord, vegg)) - 0.5) * 0.2 + (lysStoy(vec2(bord * 0.37, vVerden.y * 0.5)) - 0.5) * 0.1;
    struktur = pow(struktur, vec3(3.0)) * (1.0 + tone);
    /* Gråning: ujevn over veggen og litt ulik fra bord til bord, som i Blender-scenen (tools/scene/hus.py). */
    float vaer = lysStoy(vec2(uv.x * uFlate.x * 0.6 + vegg * 13.0, vVerden.y * 0.35));
    graning = uGraning.a * (smoothstep(0.3, 0.75, vaer) * 0.32 + lysHash(vec2(bord + 17.0, vegg)) * 0.18);
  }
#endif
  diffuseColor.rgb = mix(diffuseColor.rgb * struktur, t, uFlateDirekte);
  diffuseColor.rgb = mix(diffuseColor.rgb, uGraning.rgb * min(dot(struktur, vec3(0.3333)), 1.15), graning);
#ifdef LYS_RUHETKART
  roughnessFactor = texture2D(tFlateR, uv).g;
#else
  roughnessFactor = uFlate.z > 0.0 ? uFlate.z : roughnessFactor;
#endif
#ifdef LYS_NORMAL
  {
    vec3 nt = texture2D(tFlateN, uv).xyz * 2.0 - 1.0;
    normal = normalize((viewMatrix * vec4(normalize(nV + (tang * nt.x + bit * nt.y) * uFlate.y), 0.0)).xyz);
  }
#endif
#else
#ifdef LYS_BORD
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
#endif
#ifdef LYS_DIREKTE
  {
    float naer = 1.0 - smoothstep(0.15, 0.6, fwidth(vVerden.x) + fwidth(vVerden.z));
    diffuseColor.rgb = uToneGrus * (1.0 + (lysStoy(vVerden.xz * 2.3) - 0.5) * 0.12 * naer + (lysStoy(vVerden.xz * 0.2) - 0.5) * 0.06);
  }
#endif
#endif
#ifdef LYS_NABO
  if (abs(nV.y) < 0.6) {
    /* Bygg utenfor tomta: store flekker med ulik tone, striper nedover veggen og gråning. Antatt, ikke målt. */
    vec2 vp = vec2(dot(vVerden.xz, normalize(vec2(-nV.z, nV.x))), vVerden.y);
    float flekk = lysStoy(vp * 0.17 + 23.0) * 0.65 + lysStoy(vp * 0.61 + 7.0) * 0.35;
    float stripe = smoothstep(0.52, 0.9, lysStoy(vec2(vp.x * 1.7, vp.y * 0.08 + 3.0)));
    vec3 c = diffuseColor.rgb * (1.0 + (flekk - 0.5) * 2.0 * uNaboaldring.x - stripe * uNaboaldring.y);
    float gra = dot(c, vec3(0.2126, 0.7152, 0.0722));
    diffuseColor.rgb = mix(c, vec3(gra) * vec3(1.0, 0.99, 0.95), uNaboaldring.z * (0.4 + 0.6 * smoothstep(0.35, 0.8, flekk)));
  }
#endif
}
`,
  /* Kronetaket fra laserdataene. Vises bare hvis trærne ikke kan lastes. */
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
  diffuseColor.rgb = mix(uNabovegg, uNabotak, smoothstep(0.25, 0.45, nV.y));
}
`,
  /*
   * Sjøen: bølger som utslag i normalen, fra bibliotekets normalkart i to lag. Står
   * stille, viseren tegner bare ved endring. Uten tekstur regnes krusningene ut.
   */
  sjo: /* glsl */`
{
  vec2 p = vVerden.xz;
  float avstand = length(vVerden - cameraPosition);
#ifdef LYS_TEKSTUR
  vec2 g = (texture2D(tSjoN, p / uSjo.x).xy + texture2D(tSjoN, mat2(0.62, 0.78, -0.78, 0.62) * p / uSjo.y).xy - 1.0) * uSjo.z;
  float demp = 1.0 / (1.0 + avstand * 0.004);
  vec3 nB = normalize(vec3(g.x * demp, 1.0, g.y * demp));
#else
  float demp = 1.0 / (1.0 + avstand * 0.015);
  vec2 e = vec2(0.35, 0.0);
  vec2 q = p * 0.42 + 9.0;
  vec2 r = p * 0.085;
  vec2 g = vec2(lysStoy(q + e.xy) - lysStoy(q - e.xy), lysStoy(q + e.yx) - lysStoy(q - e.yx)) * 0.55
         + vec2(lysStoy(r + e.xy) - lysStoy(r - e.xy), lysStoy(r + e.yx) - lysStoy(r - e.yx)) * 0.9;
  vec3 nB = normalize(vec3(-g.x * demp, 1.0, -g.y * demp));
#endif
  normal = normalize((viewMatrix * vec4(nB, 0.0)).xyz);
}
`,
};

/* Speiling av himmelen i glass og sjø. Settes inn rett før fargen skrives ut. */
const speil = (f0, potens) => /* glsl */`
{
  vec3 nV = inverseTransformDirection(normal, viewMatrix);
  vec3 inn = normalize(vVerden - cameraPosition);
  if (dot(inn, nV) > 0.0) nV = -nV;
  float fres = ${f0.toFixed(3)} + ${(1 - f0).toFixed(3)} * pow(1.0 - clamp(dot(-inn, nV), 0.0, 1.0), ${potens.toFixed(1)});
  outgoingLight = outgoingLight * (1.0 - fres) + lysHimmel(reflect(inn, nV)) * fres * uSpeilstyrke;
  diffuseColor.a = mix(diffuseColor.a, 1.0, fres);
}
`;
const SPEIL = {
  glass: speil(0.16, 4.0),
  rekkverk: speil(0.08, 4.0),
  sjo: speil(0.03, 5.0),
};

export function koble({ T, rot, modell, renderer, scene, kamera, deler, kvalitet }) {
  const profil = () => (kvalitet ? kvalitet() : { navn: 'hoy', trinn: 2 });
  const farge = (navn) => new T.Color(PALETT[navn]);
  const tone = (navn) => new T.Color().setRGB(...TONER[navn]);
  const u = {
    uSol: { value: new T.Vector3(0, 1, 0) },
    uSenit: { value: farge('senit') },
    uHorisont: { value: farge('horisont') },
    uBakkedis: { value: farge('bakkedis') },
    uSolskinn: { value: farge('solskinn') },
    uHav: { value: -modell.modellorigo.kote },
    uAoMin: { value: INNSTILLING.aoMin },
    uBord: { value: INNSTILLING.bordbredde },
    uGraning: { value: new T.Vector4(0.35, 0.31, 0.26, 0) },
    uBunn: { value: farge('bunn') },
    uVeg: { value: farge('vegetasjon') },
    uVegLys: { value: farge('vegetasjonLys') },
    uNabovegg: { value: farge('nabovegg') },
    uNabotak: { value: farge('nabotak') },
    uNaboaldring: { value: new T.Vector3(NABOALDRING.tone, NABOALDRING.striper, NABOALDRING.graning) },
    uToneBerg: { value: tone('berg') },
    uToneLyng: { value: tone('lyng') },
    uToneGress: { value: tone('gress') },
    uToneMose: { value: tone('mose') },
    uToneFjaere: { value: tone('fjaere') },
    uToneGrus: { value: tone('grus') },
    uHei: { value: new T.Vector4(HEI.flekk[0], HEI.flekk[1], HEI.utGress, HEI.tilMose) },
    uVissen: { value: new T.Vector3(...HEI.vissen) },
    uEng: { value: HEI.eng },
    uBergtone: { value: new T.Vector3(...HEI.bergtone) },
    uGresstone: { value: new T.Vector3(...HEI.gresstone) },
    uFukt: { value: new T.Vector2(HEI.fukt, HEI.blank) },
    uSpeilstyrke: { value: 1 / INNSTILLING.eksponering },
    /* Himmelbildene. Fylles når detaljene er lastet. */
    tHimmelA: { value: null },
    tHimmelB: { value: null },
    uHimmel: { value: new T.Vector4(0, 0, 0, 1) },
    uHimmelHoyde: { value: new T.Vector3(0.8, 0.8, 0.3) },
    /* Terrengkartene. Kronekartet lages av viser-traer.js og kan brukes også uten teksturene. */
    tKrone: { value: null },
    uKrone: { value: 0 },
    uKart: { value: new T.Vector4(-200, -200, 1 / 400, 20) },
    tSplat: { value: null },
    tBerg: { value: null },
    tLyng: { value: null },
    tGress: { value: null },
    tMose: { value: null },
    tFjaere: { value: null },
    tBergN: { value: null },
    tLyngN: { value: null },
    uFlis: { value: new T.Vector4(4, 2.5, 2.5, 2) },
    uFlisFjaere: { value: 3 },
    tSjoN: { value: null },
    tStoy: { value: null },
    uSjo: { value: new T.Vector3(18, 5.5, 0.6) },
  };
  /* Støybildet: 256 x 256 tilfeldige gråtoner med fast frø, så bildet blir likt hver gang. */
  const stoyverdier = new Uint8Array(256 * 256);
  {
    const c = document.createElement('canvas');
    c.width = 256; c.height = 256;
    const x = c.getContext('2d');
    const d = x.createImageData(256, 256);
    let fro = 20260412;
    for (let i = 0; i < d.data.length; i += 4) {
      fro = (Math.imul(fro, 1664525) + 1013904223) >>> 0;
      const v = fro >>> 24;
      d.data[i] = v; d.data[i + 1] = v; d.data[i + 2] = v; d.data[i + 3] = 255;
      stoyverdier[i >> 2] = v;
    }
    x.putImageData(d, 0, 0);
    const t = new T.CanvasTexture(c);
    t.wrapS = T.RepeatWrapping; t.wrapT = T.RepeatWrapping;
    t.colorSpace = T.NoColorSpace;
    u.tStoy.value = t;
  }
  /*
   * Samme støy som lysStoy() i overflatekoden, regnet her i stedet for på skjermkortet. Brukes av
   * viser-lavvekst.js, så tuene kan følge de samme flekkene som bakken. Bildet er snudd i teksturen
   * (flipY), så rad null i teksturen er nederste rad i bildet.
   */
  const stoy = (px, py) => {
    const i0 = Math.floor(px); const j0 = Math.floor(py);
    const fx = px - i0; const fy = py - j0;
    const les = (i, j) => stoyverdier[(255 - (j & 255)) * 256 + (i & 255)];
    return ((les(i0, j0) * (1 - fx) + les(i0 + 1, j0) * fx) * (1 - fy) + (les(i0, j0 + 1) * (1 - fx) + les(i0 + 1, j0 + 1) * fx) * fy) / 255;
  };
  const dag = { senit: farge('senit'), horisont: farge('horisont'), lav: farge('horisontLav'), bakkedis: farge('bakkedis') };

  renderer.toneMapping = T.NeutralToneMapping;
  renderer.toneMappingExposure = INNSTILLING.eksponering;

  /* Lyset fra himmelen. Hemisfærelyset fra viser.js brukes til himmelbildet er lastet. */
  let himmellys = null;
  scene.traverse((o) => {
    if (o.isHemisphereLight) himmellys = o;
    /* Styrken på sola hører til lyssettingen her. viser-sol.js leser den herfra og skalerer den med solhøyden. */
    if (o.isDirectionalLight) o.intensity = INNSTILLING.sol;
  });
  if (himmellys) {
    himmellys.color.set(PALETT.himmellys);
    himmellys.groundColor.set(PALETT.bakkelys);
  }

  /*
   * Kledningen er tre. Fargen på treet leses fra modelldataene (materialer.kledning.tre:
   * farge er sRGB fra 0 til 1, farger_srgb.graning er fargen treet gråner mot, og
   * bordbredde_mm er dekkmålet), så viseren og rendringene i Blender bruker samme farge.
   * Feltet skrives av hovedscenen, se docs/3d-geitevikja/FASE-C-scene.md. Står det ikke
   * der, brukes TREFARGE over. Fyllfargen fra fasadetegningene (materialer.kledning.farge)
   * brukes ikke på treet: den er en arbeidsfarge, ikke en trefarge.
   */
  const tre = (modell.materialer && modell.materialer.kledning && modell.materialer.kledning.tre) || {};
  const trefarge = () => (Array.isArray(tre.farge)
    ? new T.Color().setRGB(tre.farge[0], tre.farge[1], tre.farge[2], 'srgb')
    : new T.Color().setRGB(...TREFARGE));
  if (tre.bordbredde_mm > 0) u.uBord.value = tre.bordbredde_mm / 1000;
  if (tre.farger_srgb && Array.isArray(tre.farger_srgb.graning)) {
    const g = new T.Color().setRGB(...tre.farger_srgb.graning.map((v) => v / 255), 'srgb');
    u.uGraning.value.set(g.r, g.g, g.b, 1);
  }

  /* Slår en kodebit i overflaten av eller på. Materialet bygges om ved neste tegning. */
  const sett = (m, navn, pa) => {
    if (pa && m.defines[navn] === undefined) { m.defines[navn] = ''; m.needsUpdate = true; }
    if (!pa && m.defines[navn] !== undefined) { delete m.defines[navn]; m.needsUpdate = true; }
  };

  /*
   * Teksturene. Hver overflatetype får sine når de er lastet (kle), og materialet bygges
   * om med teksturkoden slått på. Normalkart og de tyngste filene hentes bare i de
   * kvalitetsprofilene som har råd til dem.
   */
  const materialer = [];          /* alle som har fått tillegg her */
  const klare = new Set();        /* hva som er lastet: 'terreng', 'sjo', 'himmel', 'flate-<navn>' */
  const lager = {};
  const nokkel = (m) => (m.userData.lys === 'flate' ? 'flate-' + m.userData.lysFlate.bib : m.userData.lys);
  let tegnIgjen = () => {};
  const kle = (m) => {
    const type = m.userData.lys;
    if (type === 'flate') {
      const f = m.userData.lysFlate;
      const l = lager['flate-' + f.bib];
      Object.assign(m.userData.lysUniformer, {
        tFlate: { value: l.farge }, tFlateN: { value: l.normal || null }, tFlateR: { value: l.ruhet || null },
        uFlate: { value: new T.Vector3(l.flis, f.normal || 0, f.ruhetkart ? 0 : l.ruhetstall) },
        uFlateSnitt: { value: new T.Color().setRGB(...l.snitt) }, uFlateDirekte: { value: f.direkte ? 1 : 0 },
      });
      sett(m, 'LYS_NORMAL', !!l.normal);
      sett(m, 'LYS_RUHETKART', !!l.ruhet);
    }
    /* Normalkart, berg fra sidene og tekstur i to målestokker: bare i den høyeste profilen. */
    if (type === 'terreng') sett(m, 'LYS_FIN', !!u.tBergN.value && profil().trinn >= 2);
    sett(m, 'LYS_TEKSTUR', true);
  };
  const ferdig = (hva) => {
    klare.add(hva);
    materialer.forEach((m) => { if (nokkel(m) === hva) kle(m); });
    tegnIgjen();
  };

  /* Ett materiale kan deles av flere nett. Tillegget legges på én gang per materiale. */
  const utstyrMateriale = (m, type, medAo, flate) => {
    if (m.userData.lys) return;
    m.userData.lys = type || 'ao';
    m.userData.lysFlate = flate || null;
    const egne = {};
    /* Ikke tellbar: Material.clone() kopierer userData som JSON, og teksturer skal ikke med dit. */
    Object.defineProperty(m.userData, 'lysUniformer', { value: egne, enumerable: false });
    m.defines = m.defines || {};
    if (medAo) m.defines.LYS_AO = '';
    if (type === 'terreng') m.defines.LYS_TERRENG = '';
    if (type === 'sjo') m.defines.LYS_SJO = '';
    if (type === 'flate') {
      m.defines.LYS_FLATE = '';
      if (flate.bord) m.defines.LYS_BORD = '';
      if (flate.direkte) m.defines.LYS_DIREKTE = '';
      if (flate.nabo) m.defines.LYS_NABO = '';
    }
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, u, egne);
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\n' + VERTEX_PARS)
        .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERTEX);
      let f = s.fragmentShader
        .replace('#include <common>', '#include <common>\n' + FELLES + PARS_FRAGMENT)
        .replace('#include <aomap_fragment>', '#include <aomap_fragment>\n' + AO);
      if (FARGE[type]) f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + FARGE[type]);
      if (SPEIL[type]) f = f.replace('#include <opaque_fragment>', SPEIL[type] + '\n#include <opaque_fragment>');
      s.fragmentShader = f;
    };
    m.customProgramCacheKey = () => 'lys-' + (type || '');
    if (type === 'flate' && flate === FLATER.kledning) {
      m.color.copy(trefarge());
      m.roughness = 0.82;
    }
    if (type === 'flate' && flate.bib === 'mork') m.roughness = 0.6;
    if (type === 'glass' || type === 'rekkverk') m.roughness = 0.08;
    if (type === 'sjo') {
      m.color.set(PALETT.sjo);
      m.roughness = 0.12;
      m.transparent = true;
      m.opacity = INNSTILLING.sjoAlfa;
      m.depthWrite = false;
    }
    materialer.push(m);
    if (klare.has(nokkel(m))) kle(m);
    if (klare.has('himmel') && SPEIL[type]) sett(m, 'LYS_HIMMELBILDE', true);
    m.needsUpdate = true;
  };

  /* Gjør et sett nett klare. Kalles for husfilen her, og fra viser.js for omgivelser og interiør. */
  let takmateriale = null;
  const utstyr = (nett) => {
    nett.forEach((o) => {
      let m = o.userData.eget || o.material;
      if (!m || !m.isMeshStandardMaterial) return;
      const navn = o.userData.materiale || '';
      const medAo = !!o.geometry.attributes._ao;
      if (MYKE.includes(navn) && o.userData.objekt !== 'omgivelser') {
        o.geometry.computeVertexNormals();
        m.flatShading = false;
      }
      /* Takflaten deler materiale med de mørke båndene i GLB-filen. Den får sin egen kopi, med takbelegg. */
      let flatenavn = navn;
      if (navn === 'mork' && o.userData.gruppe === 'tak' && /__tak$/.test(o.name)) {
        if (!takmateriale) {
          takmateriale = m.clone();
          takmateriale.userData = {};
          takmateriale.name = 'tak';
        }
        if (o.material === m) o.material = takmateriale;
        o.userData.eget = takmateriale;
        m = takmateriale;
        flatenavn = 'tak';
      }
      /*
       * Nabobygg fra egen fil (data-glb-nabobygg): veggene har fargen sin i filen og får kledning
       * som struktur, takene får takbelegg, og vinduene er matte, grå flater. Farger og vinduer er
       * antatt, ikke målt.
       */
      const nabo = o.userData.naboflate;
      if (nabo === 'vegg') flatenavn = 'nabovegg';
      if (nabo === 'tak') flatenavn = 'tak';
      if (nabo === 'vindu') { flatenavn = ''; m.roughness = NABOVINDU.ruhet; }
      const flate = FLATER[flatenavn];
      const type = nabo === 'vindu' || o.userData.egenFarge ? null : TYPE[navn];
      utstyrMateriale(m, flate ? 'flate' : type, medAo, flate);
    });
  };
  utstyr(deler);

  /* Himmelen: en boks rundt kameraet som tegnes bakerst. */
  const g = new T.BufferGeometry();
  const hjorner = [];
  for (let i = 0; i < 8; i += 1) hjorner.push(i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1);
  g.setAttribute('position', new T.BufferAttribute(new Float32Array(hjorner), 3));
  g.setIndex([0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3]);
  const himmelmateriale = new T.MeshBasicMaterial({ side: T.DoubleSide, depthWrite: false, fog: false });
  himmelmateriale.defines = {};
  himmelmateriale.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vVerden;')
      .replace('#include <project_vertex>', 'vVerden = position;\nvec4 mvPosition = vec4(mat3(viewMatrix) * position, 1.0);\ngl_Position = projectionMatrix * mvPosition;\ngl_Position.z = gl_Position.w;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\n' + FELLES)
      .replace('#include <color_fragment>', 'diffuseColor.rgb = lysHimmel(normalize(vVerden));');
  };
  himmelmateriale.customProgramCacheKey = () => 'lys-himmel';
  const himmel = new T.Mesh(g, himmelmateriale);
  himmel.name = 'himmel';
  himmel.frustumCulled = false;
  himmel.renderOrder = -1000;
  himmel.raycast = () => {};          /* trykk på himmelen skal ikke treffe noe */
  scene.add(himmel);

  /*
   * Følger sola. Leser retningslyset i scenen, og lar himmel, dis og himmellys følge
   * solhøyden: lav sol gir varmere lys og en lavere himmel, sol under horisonten gir
   * skumring. Kjøres før hver tegning. Kan også kalles direkte: rot.viserLys.synk().
   */
  const himler = { a: null, b: null, miljoA: null, miljoB: null };
  const retning = new T.Vector3();
  const solfarge = { hoy: new T.Color(1, 1, 1), lav: new T.Color(1, 1, 1) };
  const hor = new T.Color();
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
    const grader = Math.asin(Math.min(Math.max(h, -1), 1)) * 180 / Math.PI;
    /* 0 når sola står høyt (den første himmelen), 1 når den står lavt (den andre). */
    const t = Math.min(Math.max((HIMMEL.skifte[1] - grader) / (HIMMEL.skifte[1] - HIMMEL.skifte[0]), 0), 1);
    const mot = t * t * (3 - 2 * t);
    if (himler.a) {
      const asimut = Math.atan2(retning.z, retning.x) / (2 * Math.PI);
      u.uHimmel.value.set(himler.a.u - 0.5 - asimut, himler.b.u - 0.5 - asimut, mot, dagslys);
      u.uHimmelHoyde.value.set(Math.min(Math.max(grader, 3), 80) * Math.PI / 180, himler.a.hoyde, himler.b.hoyde);
      hor.copy(himler.a.horisont).lerp(himler.b.horisont, mot).multiplyScalar(dagslys);
      u.uHorisont.value.copy(hor);
      u.uBakkedis.value.copy(hor).multiplyScalar(0.8);
      if (sol) sol.color.copy(solfarge.hoy).lerp(solfarge.lav, mot);
    } else {
      u.uSenit.value.copy(dag.senit).multiplyScalar(dagslys);
      u.uHorisont.value.copy(dag.horisont).lerp(dag.lav, lav * 0.8).multiplyScalar(dagslys);
      u.uBakkedis.value.copy(dag.bakkedis).multiplyScalar(dagslys);
    }
    u.uSolskinn.value.set(PALETT.solskinn).multiplyScalar(sol && sol.visible ? Math.min(sol.intensity, 2) / 2 * lys : 0);
    if (himler.miljoA) {
      /* Lyset fra himmelbildet. Bildet dreies så den lyse siden av himmelen ligger mot sola. */
      const valgt = mot > 0.5 ? himler.b : himler.a;
      scene.environment = mot > 0.5 ? himler.miljoB : himler.miljoA;
      scene.environmentRotation.y = -(Math.atan2(retning.x, -retning.z) - (valgt.u - 0.5) * 2 * Math.PI) + Math.PI / 2;
      scene.environmentIntensity = INNSTILLING.miljo * dagslys * valgt.styrke;
      if (himmellys) himmellys.intensity = 0;
    } else if (himmellys) himmellys.intensity = INNSTILLING.himmellys * dagslys;
    scene.background.copy(u.uHorisont.value);
    if (scene.fog) scene.fog.color.copy(u.uHorisont.value);
  };
  const forrige = scene.onBeforeRender;
  scene.onBeforeRender = function lysFoerTegning(...a) {
    if (forrige) forrige.apply(this, a);
    synk();
  };

  /* Dis: terrenget tones mot horisontfargen med avstanden. */
  const dis = (ytterst) => {
    scene.fog = { isFog: true, color: new T.Color(), near: Math.min(250, ytterst * 0.1), far: ytterst * 0.95 };
    synk();
  };
  synk();

  /*
   * Steg to: teksturer og himmel. Hver del står på egne ben. Feiler en fil, beholder den
   * overflaten de regnede fargene, og resten lastes som før.
   */
  const tl = new T.TextureLoader();
  /* Skarphet i teksturer sett på skrå. Koster mye på terrenget, som fyller bildet, og lite på husene. */
  const skarp = (pa) => Math.min(pa === 'terreng' ? [1, 2, 4][profil().trinn] : 4, renderer.capabilities.getMaxAnisotropy());
  const bilde = (fil, { srgb = false, gjenta = true, mip = true, snu = true, aniso = skarp('hus') } = {}) => new Promise((ok, feil) => {
    tl.load(BIB + fil, (t) => {
      if (gjenta) { t.wrapS = T.RepeatWrapping; t.wrapT = T.RepeatWrapping; }
      t.colorSpace = srgb ? T.SRGBColorSpace : T.NoColorSpace;
      t.flipY = snu;
      if (mip) t.anisotropy = aniso;
      else { t.generateMipmaps = false; t.minFilter = T.LinearFilter; }
      t.needsUpdate = true;
      ok(t);
    }, undefined, () => feil(new Error('kunne ikke laste ' + fil)));
  });
  /* Profilen kan bli senket underveis, se viser.js. Da slås det dyreste av på terrenget. */
  rot.addEventListener('viser:kvalitet', () => {
    materialer.forEach((m) => { if (m.userData.lys === 'terreng') sett(m, 'LYS_FIN', !!u.tBergN.value && profil().trinn >= 2); });
    ['tBerg', 'tLyng', 'tGress', 'tMose', 'tFjaere', 'tBergN', 'tLyngN', 'tSjoN'].forEach((k) => {
      const t = u[k].value;
      if (t && t.anisotropy !== skarp('terreng')) { t.anisotropy = skarp('terreng'); t.needsUpdate = true; }
    });
    tegnIgjen();
  });
  let detaljlofte = null;
  const detaljer = (tegn) => {
    if (detaljlofte) return detaljlofte;
    if (tegn) tegnIgjen = tegn;
    const trinn = profil().trinn;
    const fin = trinn >= 1;      /* normalkart */
    const full = trinn >= 2;     /* også de tyngste filene */
    const forsok = (navn, f) => f().catch((e) => { console.info('3D-viser: ' + navn + ' vises uten tekstur.', e.message); });
    const json = (fil) => fetch(BIB + fil).then((r) => { if (!r.ok) throw new Error(fil + ': ' + r.status); return r.json(); });
    const mat = json('materialer/materialer.json').then((d) => d.materialer);
    mat.catch(() => {});

    /* Én lasting per materiale i biblioteket, også når flere flater deler det (kledning og nabovegg). */
    const flater = Object.values(FLATER).filter((f, i, alle) => alle.findIndex((g) => g.bib === f.bib) === i
      && materialer.some((m) => m.userData.lys === 'flate' && m.userData.lysFlate.bib === f.bib));
    const hus = flater.map((f) => forsok(f.bib, async () => {
      const m = (await mat)[f.bib];
      const medNormal = f.normal && fin && (!f.tung || full);
      const [fargekart, normal, ruhet] = await Promise.all([
        bilde('materialer/' + m.filer.farge, { srgb: true }),
        medNormal ? bilde('materialer/' + m.filer.normal) : null,
        f.ruhetkart && fin ? bilde('materialer/' + m.filer.ruhet) : null,
      ]);
      lager['flate-' + f.bib] = { farge: fargekart, normal, ruhet, flis: m.flis_m, snitt: m.tone_lin, ruhetstall: m.ruhet };
      ferdig('flate-' + f.bib);
    }));

    const terreng = forsok('terrenget', async () => {
      const [m, kart] = await Promise.all([mat, json('terreng/terreng.json')]);
      const o = modell.modellorigo.utm;
      /* Kartet har nord øverst. I modellen er x øst og z sør, så nordvestre hjørne har minst x og minst z. */
      u.uKart.value.set(kart.vest - o[0], -(kart.sor + kart.side_m - o[1]), 1 / kart.side_m, 20);
      const navn = ['berg', 'lyng', 'gress', 'mose', 'fjaere'];
      const [splat, ...farger] = await Promise.all([
        bilde('terreng/' + kart.splat, { gjenta: false, snu: false }),
        ...navn.map((n) => bilde('materialer/' + m[n].filer.farge, { srgb: true, aniso: skarp('terreng') })),
      ]);
      const normaler = full ? await Promise.all(['berg', 'lyng'].map((n) => bilde('materialer/' + m[n].filer.normal, { aniso: skarp('terreng') }))) : [null, null];
      u.tSplat.value = splat;
      ['tBerg', 'tLyng', 'tGress', 'tMose', 'tFjaere'].forEach((k, i) => { u[k].value = farger[i]; });
      u.tBergN.value = normaler[0];
      u.tLyngN.value = normaler[1];
      u.uFlis.value.set(m.berg.flis_m, m.lyng.flis_m, m.gress.flis_m, m.mose.flis_m);
      u.uFlisFjaere.value = m.fjaere.flis_m;
      navn.forEach((n) => { u['uTone' + n[0].toUpperCase() + n.slice(1)].value.setRGB(...m[n].tone_lin); });
      ferdig('terreng');
    });

    const sjo = forsok('sjøen', async () => {
      const m = (await mat).sjo;
      u.tSjoN.value = await bilde('materialer/' + m.filer.normal, { aniso: skarp('terreng') });
      u.uSjo.value.set(m.flis_m, m.flis2_m, m.normalstyrke);
      ferdig('sjo');
    });

    const himmelen = forsok('himmelen', async () => {
      const d = (await json('himmel/himmel.json')).himler;
      const [a, b] = [d[HIMMEL.hoy], d[HIMMEL.lav]];
      const rad = Math.PI / 180;
      /* Horisontfargen leses av bildet, og brukes til dis og til bakken under horisonten. */
      const horisont = (t) => {
        const c = document.createElement('canvas');
        c.width = 64; c.height = 32;
        const x = c.getContext('2d', { willReadFrequently: true });
        x.drawImage(t.image, 0, 0, 64, 32);
        const px = x.getImageData(0, 14, 64, 2).data;
        const sum = [0, 0, 0];
        for (let i = 0; i < px.length; i += 4) { sum[0] += px[i]; sum[1] += px[i + 1]; sum[2] += px[i + 2]; }
        const n = px.length / 4 * 255;
        return new T.Color().setRGB(sum[0] / n, sum[1] / n, sum[2] / n, T.SRGBColorSpace);
      };
      const [ta, tb] = await Promise.all([a, b].map((h) => bilde('himmel/' + h.bakgrunn, { srgb: true, mip: false })));
      [ta, tb].forEach((t) => { t.wrapT = T.ClampToEdgeWrapping; });
      himler.a = { u: a.sol.u, hoyde: a.sol.hoyde_grader * rad, horisont: horisont(ta), styrke: 1 };
      himler.b = { u: b.sol.u, hoyde: b.sol.hoyde_grader * rad, horisont: horisont(tb), styrke: 1.15 };
      solfarge.hoy.setRGB(...a.sol.farge);
      solfarge.lav.setRGB(...b.sol.farge);
      u.tHimmelA.value = ta;
      u.tHimmelB.value = tb;
      himmelmateriale.toneMapped = false;
      sett(himmelmateriale, 'LYS_HIMMELBILDE', true);
      klare.add('himmel');
      materialer.forEach((m) => { if (SPEIL[m.userData.lys]) sett(m, 'LYS_HIMMELBILDE', true); });
      tegnIgjen();
      /*
       * Lyset fra himmelen: de små HDR-bildene gjøres om til omgivelseslys. Sola er klippet ut av dem.
       * Laveste profil beholder halvkulelyset: omgivelseslyset koster flere oppslag per bildepunkt
       * på alle flater, og det er den dyreste enkeltdelen på en svak maskin.
       */
      if (trinn < 1) return;
      const hdr = new T.HDRLoader();
      hdr.setDataType(1015);        /* FloatType: tallene skal regnes på under */
      const [la, lb] = await Promise.all([a, b].map((h) => hdr.loadAsync(BIB + 'himmel/' + h.lys)));
      /*
       * Himmelbildene er rene himler, speilet under horisonten. Brukt som de er, kommer det
       * blått lys også nedenfra, og alt i skygge blir blålilla. Under horisonten legges
       * derfor bakken inn: bakkens farge ganger lyset som treffer den. Over dempes fargen litt.
       */
      const jord = (t, h) => {
        const d = t.image.data;
        const [w, hoy] = [t.image.width, t.image.height];
        const k = d.length / (w * hoy);
        const sol = h.sol ? Math.sin(h.sol.hoyde_grader * rad) : 0;
        const bakke = INNSTILLING.bakke.map((f, i) => f * (h.himmellys_vannrett_rgb[i] + (h.sol ? h.sol.styrke_rgb[i] * sol : 0)) / Math.PI);
        const m = INNSTILLING.miljoMetning;
        for (let y = 0; y < hoy; y += 1) {
          /* 0 over horisonten, 1 et stykke under. Første rad i bildet er senit. */
          const under = Math.min(Math.max((y / hoy - 0.5) / 0.04, 0), 1);
          for (let x = 0; x < w; x += 1) {
            const i = (y * w + x) * k;
            const lum = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
            for (let c = 0; c < 3; c += 1) d[i + c] = (lum + (d[i + c] - lum) * m) * (1 - under) + bakke[c] * under;
          }
        }
        t.needsUpdate = true;
      };
      jord(la, a);
      jord(lb, b);
      const pm = new T.PMREMGenerator(renderer);
      la.mapping = T.EquirectangularReflectionMapping;
      lb.mapping = T.EquirectangularReflectionMapping;
      himler.miljoA = pm.fromEquirectangular(la).texture;
      himler.miljoB = pm.fromEquirectangular(lb).texture;
      la.dispose();
      lb.dispose();
      pm.dispose();
      tegnIgjen();
    });

    detaljlofte = Promise.all([...hus, terreng, sjo, himmelen]).then(() => { synk(); tegnIgjen(); });
    return detaljlofte;
  };

  /* Koblingspunkt for andre tillegg, og for kontroll i nettleseren. */
  rot.viserLys = { synk, utstyr, dis, detaljer, himmel, himmellys, uniformer: u, innstilling: INNSTILLING, palett: PALETT, klare,
    stoy, toner: TONER, hei: HEI };
  return rot.viserLys;
}
