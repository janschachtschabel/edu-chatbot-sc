/**
 * Ein Symbol als Daten und sein `<svg>` (Paket BU-2; seit Plan 2026-12-24, UK-3 hier, weil auch das
 * Upload-Modul den Pfeil des Baums zeichnet). `PFEIL` ist `ICONS.chevron_right` aus
 * `@boerdi/ui/icons/icons` — die Spec des Strukturentwurfs prüft das.
 *
 * Mit `createElementNS` gebaut, nie über `innerHTML` (Querschnitts-Review Q-3): auf einer Gastseite mit
 * Trusted Types (`require-trusted-types-for 'script'`) wirft eine String-Zuweisung an `innerHTML`.
 */
export interface Zeichen {
  readonly viewBox: string;
  readonly d: string;
}

export const PFEIL: Zeichen = {
  viewBox: '0 -960 960 960',
  d: 'M504-480 320-664l56-56 240 240-240 240-56-56 184-184Z',
};

const SVG = 'http://www.w3.org/2000/svg';

/** Das Symbol als `<svg>` (1em groß, `currentColor` — wie die Symbole des Widgets). */
export function svgSymbol(symbol: Zeichen, dok: Document = document): SVGSVGElement {
  const svg = dok.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', symbol.viewBox);
  svg.setAttribute('height', '1em');
  svg.setAttribute('width', '1em');
  svg.setAttribute('fill', 'currentColor');
  const pfad = dok.createElementNS(SVG, 'path');
  pfad.setAttribute('d', symbol.d);
  svg.append(pfad);
  return svg;
}
