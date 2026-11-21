/**
 * Paket B (Plan 2026-11-20): die Zeichen des Ablaufbilds — je Art eines Schritts eine eigene Form.
 *
 * Die Form unterscheidet, nicht die Farbe (SC 1.4.1): alle Zeichen sind Umrisse in der Textfarbe,
 * und daneben steht die Art immer als Wort. Pfade in einem Feld von 16 × 16, als Linie gezeichnet.
 * Die Marke eines Anhangs (Werkzeug, UI-Modul, Kestra-Flow, Seite) ist das Zeichen der Art von
 * Schritt, die ihn trägt — so erkennt man am KI-Abschnitt die Werkzeuge an derselben Form.
 */
import type { AnhangArt } from './ablauf-schritt';

const ZEICHEN: Readonly<Record<string, string>> = {
  // Sprechblase
  nachricht: 'M2 3h12v8H7l-3 3v-3H2z',
  // Fenster mit Kopfzeile
  modul: 'M2 2.5h12v11H2z M2 6h12',
  // Sechseck (Schraubenmutter)
  werkzeug: 'M8 1.5l5.6 3.25v6.5L8 14.5l-5.6-3.25v-6.5z',
  // Raute, wie die Entscheidung im Flussdiagramm
  verzweigung: 'M8 1.5L14.5 8 8 14.5 1.5 8z',
  // vierzackiger Stern
  agent: 'M8 1.5l1.8 4.7 4.7 1.8-4.7 1.8L8 14.5l-1.8-4.7L1.5 8l4.7-1.8z',
  // Dreieck „starten“
  auftrag: 'M3.5 2l10 6-10 6z',
  // Blatt mit Eselsohr
  seite: 'M3.5 1.5h6l3 3v10h-9z M9.5 1.5v3h3',
  // Doppelkreis, wie das Ende im Flussdiagramm
  ende: 'M8 1.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13z M8 5a3 3 0 1 0 0 6a3 3 0 1 0 0-6z',
};

/** Ohne Art (ein frischer Schritt) oder mit einer, die das Studio nicht kennt: ein schlichter Kreis. */
const OHNE_ART = 'M8 2.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 1 0 0-11z';

const MARKE: Readonly<Record<AnhangArt, string>> = {
  werkzeug: 'werkzeug', ki: 'werkzeug', modul: 'modul', flow: 'auftrag', seite: 'seite',
};

/** Der Pfad des Zeichens einer Schritt-Art. */
export function symbolPfad(typ: string): string {
  return Object.hasOwn(ZEICHEN, typ) ? ZEICHEN[typ] : OHNE_ART;
}

/** Der Pfad der Marke eines Anhangs. */
export function markePfad(art: AnhangArt): string {
  return ZEICHEN[MARKE[art]];
}
