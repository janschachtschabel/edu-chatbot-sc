/**
 * Die Symbole des Strukturentwurfs (Paket BU-2, BU-g): `viewBox` und Pfad wie
 * `ICONS.edit_note` und `ICONS.chevron_right` aus `@boerdi/ui/icons/icons` — die Spec prüft das.
 * Eigene Konstanten, weil ein Import von `ICONS` alle Symbole ins nachgeladene Bündel zöge.
 *
 * Als Daten und mit `createElementNS` gebaut, nie über `innerHTML` (Querschnitts-Review Q-3): auf
 * einer Gastseite mit Trusted Types (`require-trusted-types-for 'script'`) wirft eine
 * String-Zuweisung an `innerHTML` — der Lader unterstützt solche Seiten ausdrücklich.
 */
export interface Zeichen {
  readonly viewBox: string;
  readonly d: string;
}

export const SYMBOL: Zeichen = {
  viewBox: '0 -960 960 960',
  d: 'M200-200h57l391-391-57-57-391 391v57Zm0 80q-17 0-28.5-11.5T160-160v-104q0-16 6-30.5t18-25.5l560-560q11-11 25.5-17t30.5-6q16 0 31 6t26 18l55 56q12 11 17.5 26t5.5 30q0 16-5.5 30.5T912-705L353-146q-11 12-25.5 18.5T297-120H200Zm200-320h160v-80H400v80Zm0 160h160v-80H400v80Z',
};

export const PFEIL: Zeichen = {
  viewBox: '0 -960 960 960',
  d: 'M504-480 320-664l56-56 240 240-240 240-56-56 184-184Z',
};

/** Gestaltung 2026-12-17: die Symbole der Umbau-Leiste — Material Symbols (Apache 2.0, wie `ICONS`), als
 *  eigene Konstanten aus demselben Grund wie oben. Ein-/Ausrücken und Rückgängig spiegelt das Stilblatt
 *  von rechts nach links. */
const RAHMEN = '0 -960 960 960';
export const UMBAU = {
  // eigene Zeichnung (24er Raster): ein Ast └ wie die Baumlinien, daran ein Plus — sonst sähen „Unterknoten“
  // und „Knoten danach“ als reine Symbole gleich aus
  kind: { viewBox: '0 0 24 24', d: 'M4 3h2v9h5v2H4ZM16 8h2v4h4v2h-4v4h-2v-4h-4v-2h4Z' },
  danach: { viewBox: RAHMEN, d: 'M440-440H200v-80h240v-240h80v240h240v80H520v240h-80v-240Z' },
  hoch: { viewBox: RAHMEN, d: 'M440-160v-487L216-423l-56-57 320-320 320 320-56 57-224-224v487h-80Z' },
  runter: { viewBox: RAHMEN, d: 'M440-800v487L216-537l-56 57 320 320 320-320-56-57-224 224v-487h-80Z' },
  ein: { viewBox: RAHMEN, d: 'M120-120v-80h720v80H120Zm320-160v-80h400v80H440Zm0-160v-80h400v80H440Zm0-160v-80h400v80H440ZM120-760v-80h720v80H120Zm0 440v-320l160 160-160 160Z' },
  aus: { viewBox: RAHMEN, d: 'M120-120v-80h720v80H120Zm320-160v-80h400v80H440Zm0-160v-80h400v80H440Zm0-160v-80h400v80H440ZM120-760v-80h720v80H120Zm160 440L120-480l160-160v320Z' },
  loeschen: { viewBox: RAHMEN, d: 'M280-120q-33 0-56.5-23.5T200-200v-520h-40v-80h200v-40h240v40h200v80h-40v520q0 33-23.5 56.5T680-120H280Zm400-600H280v520h400v-520ZM360-280h80v-360h-80v360Zm160 0h80v-360h-80v360ZM280-720v520-520Z' },
  rueckgaengig: { viewBox: RAHMEN, d: 'M280-200v-80h284q63 0 109.5-40T720-420q0-60-46.5-100T564-560H312l104 104-56 56-200-200 200-200 56 56-104 104h252q97 0 166.5 63T800-420q0 94-69.5 157T564-200H280Z' },
} as const satisfies Record<string, Zeichen>;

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
