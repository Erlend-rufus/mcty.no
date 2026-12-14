"""Bygger inngang, boligkjøperside og grunneierside for Geitevikja fra inngangssiden."""
import re, pathlib
rot = pathlib.Path(__file__).resolve().parents[3]
p = rot / 'prosjekter/geitevikja/index.html'
s = p.read_text()

hode = s[:s.index('<main class="side">')]
fot = s[s.index('<footer class="site">'):s.index('</footer>') + len('</footer>')]
viser = s[s.index('  <section class="viser"'):]
viser = viser[:viser.index('</section>') + len('</section>')]
viser_script = '<script type="module" src="/assets/3d/viser.js"></script>' + '\n<script type="module" src="/assets/3d/viser-kommentar.js"></script>' + '\n<script type="module" src="/assets/3d/viser-ar.js"></script>'

def side(tittel, beskrivelse, kropp, skript='', sti='/prosjekter/geitevikja/'):
    # Hodet kopieres fra inngangssiden. Tittel, beskrivelse, canonical og Open Graph
    # skrives om slik at hver underside peker på sin egen adresse.
    url = f'https://mcty.no{sti}'
    h = re.sub(r'<title>.*?</title>', f'<title>{tittel} | MCTY</title>', hode)
    h = re.sub(r'<meta name="description" content=".*?">', f'<meta name="description" content="{beskrivelse}">', h)
    h = re.sub(r'<link rel="canonical" href=".*?">', f'<link rel="canonical" href="{url}">', h)
    h = re.sub(r'<meta property="og:url" content=".*?">', f'<meta property="og:url" content="{url}">', h)
    h = re.sub(r'<meta property="og:title" content=".*?">', f'<meta property="og:title" content="{tittel} | MCTY">', h)
    h = re.sub(r'<meta property="og:description" content=".*?">', f'<meta property="og:description" content="{beskrivelse}">', h)
    return h + '<main class="side">\n<div class="wrap">\n' + kropp + '</div>\n</main>\n' + fot + '\n' + skript + '\n</body>\n</html>\n'

def skjema(navn, pre, felt, knapp, tittel_id):
    rader = []
    for fid, label, typ, attr in felt:
        if typ == 'textarea':
            rader.append(f'      <label for="{pre}-{fid}">{label}</label>\n      <textarea id="{pre}-{fid}" name="{fid}" rows="4"{attr}></textarea>')
        else:
            rader.append(f'      <label for="{pre}-{fid}">{label}</label>\n      <input id="{pre}-{fid}" name="{fid}" type="{typ}"{attr} />')
    return (f'    <form class="skjema skjema--lys-side" name="{navn}" method="POST" action="/takk/" data-netlify="true" netlify-honeypot="bot-field" aria-labelledby="{tittel_id}" style="max-width:480px; margin-top:1.4rem;">\n'
            f'      <input type="hidden" name="form-name" value="{navn}" />\n'
            '      <p hidden><label>Ikke fyll ut: <input name="bot-field" /></label></p>\n'
            + '\n'.join(rader) +
            f'\n      <button class="btn btn--primar" type="submit">{knapp}</button>\n'
            '      <p class="gdpr">Vi lagrer henvendelsen kun så lenge det er nødvendig. <a href="/personvern/">Personvern</a>.</p>\n'
            '    </form>\n')

andre_vei = lambda href, tekst: f'  <p class="andre-vei"><a class="lenke" href="{href}">{tekst}</a> &middot; <a class="lenke" href="/prosjekter/geitevikja/">Tilbake til prosjektet</a></p>\n'

# ---------- Inngang ----------
veivalg = '''
  <section class="veivalg" aria-labelledby="veivalg-tittel">
    <h2 class="serif" id="veivalg-tittel">Hva ser du etter</h2>
    <div class="veivalg-kort">
      <a class="veikort" href="/prosjekter/geitevikja/bolig/" data-vei="bolig">
        <span class="eyebrow">For boligkjøper</span>
        <span class="veikort-tittel">Jeg ser på bolig</span>
        <span class="veikort-tekst">Planløsning etasje for etasje, sol og beliggenhet, og skjema for å melde interesse.</span>
        <span class="veikort-sist" hidden>Sist besøkt</span>
      </a>
      <a class="veikort" href="/prosjekter/geitevikja/grunneier/" data-vei="grunneier">
        <span class="eyebrow">For grunneier</span>
        <span class="veikort-tittel">Jeg har en tomt eller bolig å selge</span>
        <span class="veikort-tekst">Hvordan tomta i Geitevikja er løst, og hvordan vi kan samarbeide om din eiendom.</span>
        <span class="veikort-sist" hidden>Sist besøkt</span>
      </a>
    </div>
  </section>

  <section class="nokkeltall" aria-labelledby="nokkeltall-tittel">
    <h2 class="serif" id="nokkeltall-tittel">Nøkkeltall fra tegningene</h2>
    <dl>
      <div><dt>Boliger</dt><dd>4</dd></div>
      <div><dt>Bygg</dt><dd>2 tomannsboliger</dd></div>
      <div><dt>Etasjer</dt><dd>2</dd></div>
      <div><dt>Fotavtrykk per bygg</dt><dd>14,4 × 8,4 m</dd></div>
      <div><dt>Gesims over planert terreng</dt><dd>6,49 m</dd></div>
      <div><dt>Takhøyde 1. og 2. etasje</dt><dd>2,41 og 2,70 m</dd></div>
    </dl>
    <p class="film-tekst">Tallene er lest fra arkitektens tegninger i byggemeldingsfasen. Arealer per bolig, pris og ferdigstillelse er ikke med.</p>
    <span class="ph-note">Pris, ferdigstillelse og arealer legges inn når de er bekreftet</span>
  </section>
'''
a = s.index('    <span class="ph-note">Pris, ferdigstillelse og arealer')
b = s.index('</div>', a) + len('</div>')
if 'class="veivalg"' not in s:
    s = s[:a].rstrip() + '\n  </div>\n' + veivalg + s[b:]
vei_script = '''<script>
(function () {
  var nokkel = 'geitevikja-vei', sist = null;
  try { sist = localStorage.getItem(nokkel); } catch (e) {}
  document.querySelectorAll('[data-vei]').forEach(function (kort) {
    if (kort.dataset.vei === sist) kort.querySelector('.veikort-sist').hidden = false;
    kort.addEventListener('click', function () {
      try { localStorage.setItem(nokkel, kort.dataset.vei); } catch (e) {}
    });
  });
})();
</script>
'''
if 'geitevikja-vei' not in s:
    s = s.replace('</body>', vei_script + '</body>')
p.write_text(s)

# ---------- Boligkjøper ----------
fig = lambda fn, alt, cap: f'      <figure><img src="/assets/3d/stills/{fn}.jpg" srcset="/assets/3d/stills/{fn}-800.jpg 800w, /assets/3d/stills/{fn}.jpg 1600w" sizes="(max-width: 700px) 100vw, 550px" width="1600" height="900" loading="lazy" alt="Illustrasjon: {alt}"><figcaption>{cap}</figcaption></figure>\n'
bolig = '''  <div class="side-hode">
    <p class="brodsmule"><a href="/prosjekter/">Prosjekter</a> / <a href="/prosjekter/geitevikja/">Geitevikja</a> / Bolig</p>
    <span class="eyebrow">For boligkjøper</span>
    <h1 class="serif">Bolig i Geitevikja</h1>
  </div>

''' + viser + '''

  <div class="smal" style="margin-top:3rem;">
    <p>Geitevikja er to tomannsboliger, altså fire boliger. Hver bolig går over to etasjer, med inngang, carport og soverom i 1. etasje og stue, kjøkken og terrasse i 2. etasje. Velg en etasje i 3D-visningen over for å se rommene.</p>
  </div>

  <section class="stillbilder" aria-labelledby="plan-tittel">
    <h2 class="serif" id="plan-tittel">Planløsning</h2>
    <div class="stillbilder-rutenett">
      <div>
''' + fig('plan-1-etasje', '1. etasje i det nedre huset uten etasjen over. To boliger med to soverom og sportsbod mot terrassesiden, gang, bad og trapp i midten, og carport på hver side. Rommene er vist med møbler.', '1. etasje, vist uten etasjen over. Sol som 15. juni klokka 18.30.') + '''        <h3 class="romliste-tittel">1. etasje</h3>
        <ul class="romliste"><li>Gang med trapp</li><li>To soverom</li><li>Bad</li><li>Sportsbod</li><li>Carport</li></ul>
      </div>
      <div>
''' + fig('plan-2-etasje', '2. etasje i det nedre huset uten tak. To boliger med stue og kjøkken mot terrassen, soverom og bad mot bakveggen, og trapp ved skilleveggen. Rommene er vist med møbler.', '2. etasje, vist uten tak. Sol som 15. juni klokka 18.30.') + '''        <h3 class="romliste-tittel">2. etasje</h3>
        <ul class="romliste"><li>Stue og kjøkken i ett rom</li><li>Soverom</li><li>Bad</li><li>Toalett</li><li>Terrasse</li></ul>
      </div>
    </div>
    <p class="film-tekst" style="margin-top:1.4rem;">Rominndelingen er lest fra arkitektens plantegninger. Møbler og kjøkkeninnredning i bildene er lagt inn for å vise størrelsen på rommene og er ikke hentet fra tegningene.</p>
    <span class="ph-note">Arealer legges inn når de er kontrollert mot NS 3940:2023</span>
  </section>

  <section class="stillbilder" aria-labelledby="ute-tittel">
    <h2 class="serif" id="ute-tittel">Husene på tomta</h2>
    <div class="stillbilder-rutenett">
''' + fig('fra-sjosiden', 'terrassesiden på begge tomannsboligene sett fra vest i lav kveldssol. Lys trekledning, terrasser med glassrekkverk i 2. etasje, gjerde langs platåkanten og støttemur i betong under. Gress i forgrunnen, bjørk på kollen bak og furu i bildekanten.', 'Terrassesiden sett fra vest. Sol som 15. juni klokka 21.00.') + fig('fra-plataet', 'det nedre huset sett i øyehøyde fra platået i sørvest. Terrassen i 2. etasje har glassrekkverk og står på søyler, kledningen er lys og vindusrammene mørke. Til høyre ses skjæringen i berget og muren mot det øvre platået.', 'Nedre hus i øyehøyde, fra platået i sørvest. Sol som 15. juni klokka 20.30.') + fig('fra-sor', 'de to husene sett fra sørvest, fra skråningen nedenfor. Det nedre huset står nærmest på et platå med støttemur og gjerde, det øvre huset ligger en meter høyere bak. Gress og berg i forgrunnen, furu og berg til høyre. Kanten av et hvitt nabobygg ses helt til venstre.', 'Begge husene sett fra sørvest. Sol som 15. juni klokka 20.30.') + fig('fra-parkeringen', 'husene sett fra nordøst i morgensol, med inngangssiden og carportene. Grått berg med rosa årer i forgrunnen og til venstre, gress til høyre og et rødt nabobygg i bildekanten. Bak husene ligger vika, med land på den andre siden.', 'Sett fra nordøst, med vika bak. Sol som 15. juni klokka 09.15.') + fig('fugleperspektiv', 'tomta sett ovenfra fra vest-nordvest i kveldssol, med begge husene, platåene, skjæringen i berget bak og støttemuren mot vest. Rundt tomta ligger berg, gress og trær.', 'Fugleperspektiv fra vest-nordvest. Nabobyggene ligger utenfor utsnittet. Sol som 15. juni klokka 20.30.') + fig('fra-vika', 'husene og vika sett fra vest, fra et punkt høyt over sjøen. Begge husene ligger midt i bildet på hvert sitt platå i skråningen, med gress, berg, bjørk, furu og gran rundt. Til venstre og nedenfor ligger nabobygg: et hvitt bygg med mørk grå ende, et hvitt bygg og et rødt. Nederst til høyre ses strandlinjen og sjøen, og bak ligger åser med spredt bebyggelse.', 'Husene og vika sett fra vest, 220 meter unna og 60 meter over sjøen. Sol som 15. juni klokka 21.00.') + '''    </div>
    <p class="film-tekst" style="margin-top:1.4rem;">Bildene er rendret direkte fra den målte scenen og er ikke bearbeidet med KI. Husene, platåene og støttemurene er bygget fra arkitektens tegninger. Terrenget, strandlinjen, trærnes plassering og høyde og nabobyggenes takomriss, høyde og takform er regnet ut fra Kartverkets høydedata. Antatt: materialer og farger på husene, treslaget til hvert enkelt tre, hvor gress og lyng står på bakken, og nabobyggenes vinduer. Hentet fra fotoreferanse: vegetasjonstypen (gress og eng, løvtrær blandet med furu og gran), bergtypen (grå gneis med rosa og lyse årer) og nabobyggenes farger er lagt etter det som er observert i Google Street View i mai 2026. Bildene derfra er ikke kopiert, tegnet av eller brukt som tekstur, og fargen på hvert enkelt nabobygg er ikke kontrollert. Utsnittene er valgt for å vise husene, så nabobyggene ligger for det meste i bildekanten eller utenfor. Bildet fra vest viser de nærmeste nabobyggene. Alle er med i 3D-visningen og i 360-bildene. Sola står der den står over tomta på tidspunktet under hvert bilde. Høydedata: © Kartverket.</p>
  </section>

  <section class="stillbilder" aria-labelledby="inne-tittel">
    <h2 class="serif" id="inne-tittel">Stue, kjøkken og soverom</h2>
    <div class="stillbilder-rutenett">
''' + fig('inne-stue', 'stue i 2. etasje med lys sofa, to lenestoler i tre med mørke puter, sidebord med lampe, gulvlampe og en plante i potte. Lav kveldssol faller inn gjennom glassdøra mot terrassen, og utenfor ses rekkverket og trær.', 'Stue mot terrassen, 2. etasje. Sol som 15. juni klokka 21.00.') + fig('inne-kjokken', 'kjøkken og spiseplass i 2. etasje. Spisebord i lyst tre med fire stoler og en plante i forgrunnen, kjøkkenøy med lys benkeplate og platetopp, og høyskap og innbygd stekeovn bak. Fire hvite pendler henger over bord og øy, og lav kveldssol tegner felt på vegger og gulv.', 'Kjøkken og spiseplass, 2. etasje. Sol som 15. juni klokka 21.00.') + fig('inne-soverom-2', 'soverom i 2. etasje med dobbeltseng, sengegavl i tre, to nattbord med lamper og et bilde på veggen. Lav kveldssol faller inn fra vinduet til venstre og legger et lyst felt over senga og veggen.', 'Soverom, 2. etasje. Sol som 15. juni klokka 21.30.') + '''    </div>
    <p class="film-tekst" style="margin-top:1.4rem;">Bildene er rendret direkte fra modellen, med sola der den står 15. juni på tidspunktet under hvert bilde, og er ikke bearbeidet med KI. Rommene, vinduene og dørene følger tegningene. Møbler, lamper, tekstiler, planter, kjøkkeninnredning og overflater er lagt inn som illustrasjon. De er ikke materialvalg og sier ikke hva som følger med boligen. Det du ser gjennom vinduene, er omgivelsene slik de er lagt inn i modellen fra Kartverkets høydedata. Det er en illustrasjon og ikke et fotografi av utsikten.</p>
  </section>

  <section class="tekstblokk" aria-labelledby="sol-tittel">
    <h2 class="serif" id="sol-tittel">Sol og utsikt</h2>
    <p>Det nedre huset har terrassen mot vest. Det øvre huset er dreid og har terrassen mot nordvest. Det øvre huset står omkring én meter høyere enn det nedre.</p>
    <p>Filmen og bildene er rendret med sola der den står over tomta 15. juni. Bildene fra vest, vest-nordvest og sørvest og filmen viser kveldssol mellom klokka 20.30 og 21.00. Da står sola i vest-nordvest, 11 til 14 grader over horisonten. Bildet fra nordøst viser morgensol klokka 09.15, med sola i øst og 32 grader over horisonten. Planbildene viser sola klokka 18.30, i vest og 29 grader over horisonten. Det er enkelttidspunkter, ikke en solstudie for hele året.</p>
    <p>Tegningene viser at terrenget faller mot sjøen i vest. Bildene over viser terrenget og strandlinjen fra Kartverkets høydedata, men ikke utsikten fra den enkelte boligen.</p>
    <span class="ph-note">Solforhold og utsikt beskrives nærmere når de er dokumentert på stedet</span>
  </section>

  <section class="tekstblokk" aria-labelledby="sted-tittel">
    <h2 class="serif" id="sted-tittel">Beliggenhet</h2>
    <p>Geitevikja ligger i Øygarden kommune, vest for Bergen.</p>
    <p><span class="ph">[Adresse, avstander og nærområde legges inn når MCTY har bekreftet dem]</span></p>
  </section>

  <section class="tekstblokk" aria-labelledby="videre-tittel">
    <h2 class="serif" id="videre-tittel">Hva som skjer videre</h2>
    <p>Prosjektet er i byggemeldingsfasen. Meld interesse under, så tar vi kontakt når det er nytt å fortelle om boligene.</p>
    <p><span class="ph">[Framdrift, salgsstart og pris legges inn når MCTY har bekreftet dem]</span></p>
  </section>

  <section class="tekstblokk" aria-labelledby="interesse-tittel">
    <h2 class="serif" id="interesse-tittel">Meld interesse</h2>
    <p>Skjemaet er uforpliktende. Vi bruker opplysningene bare til å kontakte deg om Geitevikja.</p>
''' + skjema('interesse-geitevikja', 'i', [
    ('navn', 'Navn', 'text', ' autocomplete="name" required'),
    ('epost', 'E-post', 'email', ' autocomplete="email" required'),
    ('telefon', 'Telefon (valgfritt)', 'tel', ' autocomplete="tel"'),
    ('melding', 'Melding (valgfritt)', 'textarea', ''),
], 'Meld interesse', 'interesse-tittel') + '''  </section>

''' + andre_vei('/prosjekter/geitevikja/grunneier/', 'Har du en tomt eller bolig å selge')
(rot / 'prosjekter/geitevikja/bolig').mkdir(exist_ok=True)
(rot / 'prosjekter/geitevikja/bolig/index.html').write_text(side('Bolig i Geitevikja', 'Bolig i Geitevikja i Øygarden: planløsning etasje for etasje i en målriktig 3D-modell, og skjema for å melde interesse.', bolig, viser_script, '/prosjekter/geitevikja/bolig/'))

# ---------- Grunneier ----------
grunn = '''  <div class="side-hode">
    <p class="brodsmule"><a href="/prosjekter/">Prosjekter</a> / <a href="/prosjekter/geitevikja/">Geitevikja</a> / Grunneier</p>
    <span class="eyebrow">For grunneier</span>
    <h1 class="serif">Slik er tomta i Geitevikja løst</h1>
  </div>

  <div class="smal">
    <p>Geitevikja er en skrå tomt ved sjøen i Øygarden. Den som eier en tomt lurer gjerne på det samme: hva skjer med terrenget, og hvor mye kan bygges. Her er det tegningene i byggemeldingen viser.</p>
  </div>

  <section class="stillbilder" aria-labelledby="terreng-tittel">
    <h2 class="serif" id="terreng-tittel">Terrenget før og etter</h2>
    <div class="stillbilder-rutenett">
''' + fig('fugleperspektiv', 'tomta sett ovenfra fra vest-nordvest i kveldssol, med begge husene, platåene, skjæringen i berget bak og støttemuren mot vest. Rundt tomta ligger berg, gress og trær.', 'Tomta med to platåer og støttemurer. Sol som 15. juni klokka 20.30.') + fig('fra-sor', 'de to husene sett fra sørvest, fra skråningen nedenfor. Det nedre huset står nærmest på et platå med støttemur og gjerde, det øvre huset ligger en meter høyere bak. Gress og berg i forgrunnen, furu og berg til høyre. Kanten av et hvitt nabobygg ses helt til venstre.', 'Husene på hvert sitt platå. Sol som 15. juni klokka 20.30.') + '''    </div>
    <ul class="punkter">
      <li>Det opprinnelige terrenget faller omkring ti meter over tomta, fra omkring kote 31 i øst til omkring kote 21 i vest.</li>
      <li>Husene står på to platåer. Det nedre er planert på kote 23,30 og det øvre på kote 24,30.</li>
      <li>Sju støttemurer holder platåene. De er fra 0,3 til 2,4 meter høye og har spilegjerde på toppen.</li>
      <li>To tomannsboliger gir fire boliger, hver med carport under 2. etasje og terrasse.</li>
      <li>Parkeringen ligger i nordøst, der terrenget er høyest.</li>
    </ul>
    <p class="film-tekst">Høydene er lest fra arkitektens situasjonsplan, terrengprofiler og murtegning. Bildene er rendret direkte fra den målte scenen og er ikke bearbeidet med KI. Terrenget rundt tomta, strandlinjen, trærnes plassering og høyde og nabobyggenes takomriss og høyde er regnet ut fra Kartverkets høydedata. Antatt: materialer, treslaget til hvert enkelt tre, hvor gress og lyng står på bakken, og nabobyggenes vinduer. Hentet fra fotoreferanse: vegetasjonstypen (gress og eng, løvtrær blandet med furu og gran), bergtypen (grå gneis med rosa og lyse årer) og nabobyggenes farger er lagt etter det som er observert i Google Street View i mai 2026. Bildene derfra er ikke kopiert, tegnet av eller brukt som tekstur, og fargen på hvert enkelt nabobygg er ikke kontrollert. Høydedata: © Kartverket. 3D-modellen på <a class="lenke" href="/prosjekter/geitevikja/">prosjektsiden</a> er bygget fra de samme tegningene.</p>
  </section>

  <section class="tekstblokk" aria-labelledby="modeller-tittel">
    <h2 class="serif" id="modeller-tittel">Tre måter å gjøre det på</h2>
    <p>Vi kjøper tomter og boliger i hele Norge. Det finnes tre måter å gjøre det på: direktekjøp, opsjonsavtale og samarbeidsprosjekt.</p>
    <p><a class="btn btn--primar" href="/vi-kjoper/">Les om de tre modellene</a></p>
  </section>

  <section class="tekstblokk" aria-labelledby="grunneier-tittel">
    <h2 class="serif" id="grunneier-tittel">Fortell oss om eiendommen</h2>
    <p>Skjemaet er uforpliktende. Vi tar kontakt for en prat om hva som er mulig.</p>
''' + skjema('grunneier-geitevikja', 'g', [
    ('navn', 'Navn', 'text', ' autocomplete="name" required'),
    ('kontakt', 'Telefon eller e-post', 'text', ' required'),
    ('eiendom', 'Adresse eller gårds- og bruksnummer (valgfritt)', 'text', ''),
    ('melding', 'Kort om eiendommen (valgfritt)', 'textarea', ''),
], 'Send', 'grunneier-tittel') + '''  </section>

''' + andre_vei('/prosjekter/geitevikja/bolig/', 'Ser du etter bolig')
(rot / 'prosjekter/geitevikja/grunneier').mkdir(exist_ok=True)
(rot / 'prosjekter/geitevikja/grunneier/index.html').write_text(side('Geitevikja for grunneier', 'Slik er den skrå tomta i Geitevikja løst med to platåer og støttemurer, og hvordan MCTY samarbeider med grunneiere.', grunn, sti='/prosjekter/geitevikja/grunneier/'))
print('ok')
