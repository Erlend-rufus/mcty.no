/*
 * MCTY: «Se i AR» ved 3D-visningen.
 *
 * Egen fil, uavhengig av viser.js. Koblingspunktet er markeringen på siden:
 *
 *   <div data-viser-ar data-ar-fil="/assets/3d/ar/<navn>" data-ar-tittel="..." hidden>
 *     <a data-ar-variant="bord">...</a>
 *     <a data-ar-variant="full" data-ar-last-storrelse>...</a>
 *   </div>
 *   <p data-viser-ar-merknad hidden>...</p>
 *
 * Filene heter <data-ar-fil>-<variant>.usdz og .glb og lages av
 * docs/3d-geitevikja/tools/lag_ar.py.
 *
 * iPhone og iPad: AR Quick Look, en lenke med rel="ar" til en USDZ-fil.
 * Android: Scene Viewer, en intent-lenke til en GLB-fil.
 * Andre enheter: lenkene blir aldri synlige, merknaden vises i stedet.
 *
 * Skriptet setter bare adresser på lenker. Ingen AR-fil hentes før besøkende trykker.
 */
const STILARK = new URL('./viser-ar.css', import.meta.url).href;
const FALLBACK = 'ar-utilgjengelig';

function plattform() {
  const a = document.createElement('a');
  if (a.relList && a.relList.supports && a.relList.supports('ar')) return 'ios';
  if (/Android/i.test(navigator.userAgent)) return 'android';
  return null;
}

function stilark() {
  if (document.querySelector('link[data-viser-ar-stil]')) return;
  const l = document.createElement('link');
  l.rel = 'stylesheet';
  l.href = STILARK;
  l.dataset.viserArStil = '';
  document.head.appendChild(l);
}

function sceneViewer(glb, tittel, laas) {
  const side = location.href.split('#')[0];
  const p = new URLSearchParams({ file: glb, mode: 'ar_preferred', title: tittel, link: side });
  if (laas) p.set('resizable', 'false');
  return 'intent://arvr.google.com/scene-viewer/1.0?' + p.toString() +
    '#Intent;scheme=https;package=com.google.android.googlequicksearchbox;action=android.intent.action.VIEW;' +
    'S.browser_fallback_url=' + encodeURIComponent(side + '#' + FALLBACK) + ';end;';
}

function koble(blokk) {
  const rot = blokk.closest('[data-viser]') || document;
  const merknad = rot.querySelector('[data-viser-ar-merknad]');
  const type = plattform();
  stilark();
  if (!type) {
    if (merknad) merknad.hidden = false;
    return;
  }
  const base = new URL(blokk.dataset.arFil, location.href).href;
  const tittel = blokk.dataset.arTittel || document.title;
  const poster = rot.querySelector('.viser-poster');
  blokk.querySelectorAll('a[data-ar-variant]').forEach((a) => {
    const fil = base + '-' + a.dataset.arVariant;
    const laas = a.hasAttribute('data-ar-last-storrelse');
    if (type === 'ios') {
      /*
       * Safari åpner AR Quick Look bare når lenken har rel="ar" og nøyaktig ett
       * barneelement, et bilde. Bildet er posteren som alt er lastet på siden.
       */
      const bilde = document.createElement('img');
      bilde.src = poster ? (poster.currentSrc || poster.src) : '';
      bilde.alt = '';
      bilde.width = 40;
      bilde.height = 40;
      a.insertBefore(bilde, a.firstChild);
      a.rel = 'ar';
      a.href = fil + '.usdz' + (laas ? '#allowsContentScaling=0' : '');
    } else {
      a.href = sceneViewer(fil + '.glb', tittel, laas);
    }
  });
  blokk.hidden = false;

  /* Scene Viewer sender nettleseren hit når AR ikke kan åpnes på enheten. */
  const status = blokk.querySelector('[data-ar-status]');
  if (status && location.hash === '#' + FALLBACK) {
    status.textContent = status.dataset.arStatus;
    history.replaceState(null, '', location.href.split('#')[0]);
  }
}

document.querySelectorAll('[data-viser-ar]').forEach(koble);
