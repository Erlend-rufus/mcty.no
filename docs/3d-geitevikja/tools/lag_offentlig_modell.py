#!/usr/bin/env python3
"""Lager den offentlige kopien av modelldataene, den 3D-viseren laster på nettsiden.

Kildefilen data/geitevikja.modell.json er kilde til sannhet for byggeskriptene og
inneholder mer enn det som skal ut: romarealer lest av tegningene, interne notater
(_merknad), kildehenvisninger per felt, avvikslisten og oppsettet for film og stillbilder.
Kildefilen serveres ikke (404-regel for /data/* i netlify.toml). Viseren laster i stedet
kopien dette skriptet skriver:

    assets/3d/geitevikja-modell.json

Bruk, fra repo-roten:

    python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py           # skriv kopien
    python3 docs/3d-geitevikja/tools/lag_offentlig_modell.py --sjekk   # feiler hvis kopien er utdatert

Kjør skriptet hver gang kildefilen er endret, og sjekk inn begge filene.

Arealer: romarealene (areal_tegning, areal_polygon) tas ut så lenge viser.vis_areal er
false i kildefilen. Når arealene er kontrollert etter NS 3940, settes viser.vis_areal til
true i kildefilen og skriptet kjøres på nytt. Da følger areal_tegning med i kopien, og
viseren viser arealet i romopplysningene. areal_polygon er et kontrolltall og publiseres
aldri.
"""
import json
import pathlib
import sys

ROT = pathlib.Path(__file__).resolve().parents[3]
KILDE = ROT / 'data/geitevikja.modell.json'
UT = ROT / 'assets/3d/geitevikja-modell.json'

# Delene viseren og tilleggene leser (assets/3d/viser*.js). Alt annet på toppnivå tas ut:
# film (oppsett for render), avvik, murer, terreng og merknader brukes bare av byggeskriptene.
BEHOLD_TOPP = ('modellorigo', 'bygg', 'typologi', 'materialer', 'interior', 'mobler', 'viser', 'kilder', 'tomt')
# Under disse delene trenger viseren bare de nevnte feltene.
BEHOLD_UNDER = {
    'typologi': ('hoyder',),
    'tomt': ('bygg',),
    'materialer': ('kledning',),
}
# Felt som er interne notater og kildehenvisninger. De vises ikke i viseren.
# Unntak: delen «kilder» er selve kildelaget i viseren og beholdes som den er.
INTERNE = ('kilde', 'antakelse', 'historikk')
AREAL = ('areal_tegning', 'areal_polygon')


def intern(nokkel):
    return nokkel.startswith('_merknad') or nokkel in INTERNE or nokkel.endswith('_kilde')


def rens(verdi, vis_areal):
    if isinstance(verdi, dict):
        ut = {}
        for k, v in verdi.items():
            if intern(k):
                continue
            if k in AREAL and not (vis_areal and k == 'areal_tegning'):
                continue
            ut[k] = rens(v, vis_areal)
        return ut
    if isinstance(verdi, list):
        return [rens(v, vis_areal) for v in verdi]
    return verdi


def uten_merknader(verdi):
    if isinstance(verdi, dict):
        return {k: uten_merknader(v) for k, v in verdi.items() if not k.startswith('_merknad')}
    if isinstance(verdi, list):
        return [uten_merknader(v) for v in verdi]
    return verdi


def lag(modell):
    vis_areal = modell.get('viser', {}).get('vis_areal') is True
    ut = {}
    for del_ in BEHOLD_TOPP:
        if del_ not in modell:
            continue
        v = modell[del_]
        if del_ in BEHOLD_UNDER:
            v = {k: v[k] for k in BEHOLD_UNDER[del_] if k in v}
        ut[del_] = uten_merknader(v) if del_ == 'kilder' else rens(v, vis_areal)
    return ut


def finn(verdi, nokler, sti=''):
    """Stier til alle forekomster av nøklene, for kontrollen."""
    funn = []
    if isinstance(verdi, dict):
        for k, v in verdi.items():
            if k in nokler:
                funn.append(sti + '.' + k)
            funn += finn(v, nokler, sti + '.' + k)
    elif isinstance(verdi, list):
        for i, v in enumerate(verdi):
            funn += finn(v, nokler, sti + '[%d]' % i)
    return funn


def main():
    modell = json.loads(KILDE.read_text(encoding='utf-8'))
    ut = lag(modell)
    vis_areal = ut.get('viser', {}).get('vis_areal') is True
    lekket = finn(ut, AREAL if not vis_areal else ('areal_polygon',))
    if lekket:
        sys.exit('Arealfelt i den offentlige kopien: ' + ', '.join(lekket[:5]))
    tekst = json.dumps(ut, ensure_ascii=False, separators=(',', ':')) + '\n'
    if '--sjekk' in sys.argv:
        if not UT.exists() or UT.read_text(encoding='utf-8') != tekst:
            sys.exit('%s er utdatert. Kjør lag_offentlig_modell.py og sjekk inn filen.' % UT.relative_to(ROT))
        print('OK  %s er i samsvar med kildefilen (vis_areal=%s)' % (UT.relative_to(ROT), str(vis_areal).lower()))
        return
    UT.write_text(tekst, encoding='utf-8')
    print('%s: %d byte (kildefilen %d byte), vis_areal=%s' % (UT.relative_to(ROT), len(tekst.encode()), KILDE.stat().st_size, str(vis_areal).lower()))


if __name__ == '__main__':
    main()
