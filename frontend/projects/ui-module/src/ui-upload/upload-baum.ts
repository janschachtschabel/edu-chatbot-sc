/**
 * Der Ordnerbaum von `<boerdi-ui-upload>` (Paket U3-1a) als DOM — Disclosure-Muster: Ordner sind Knöpfe
 * mit `aria-expanded`, darunter verschachtelte Listen; jede Datei hat ein beschriftetes Auswahlfeld für
 * ihre Rolle, jeder Ordner ein Kästchen „verwenden“ (UK-E2: an, teils, aus). Bewusst kein ARIA-„tree“: dessen Einträge dürfen keine Bedienelemente enthalten, hier
 * braucht jede Datei eins; so geht alles mit Tab, Enter und Leertaste. Fremdtext (Namen) nur als
 * `textContent`. Systemdateien stehen nicht im Baum (sie zählen bei „ignoriert“).
 *
 * `data-fokus` trägt einen stabilen Schlüssel je Bedienelement: das Element zeichnet bei jeder
 * Änderung neu und setzt den Fokus danach wieder auf denselben Schlüssel.
 *
 * Plan 2026-12-24, UK-3: eine kleine Auswahl beginnt ganz offen ({@link offenAmAnfang}), der Baum rollt ab
 * einer Höhe in sich; hinter der Größe steht das Merkmal der Datei (`upload-merkmale.ts`); die Linien
 * zeichnet das Stilblatt (`_baum/_linien.scss`).
 */
import { PFEIL, svgSymbol } from '../_baum/pfeil';
import type { Erfassung, OrdnerKnoten } from './upload-erfassen';
import type { Merkmal } from './upload-merkmale';
import { istGliederung, strukturWaehlbar } from './upload-rollen';
import { groesse, type Sprache, type UploadTexte } from './upload-texte';

export interface BaumSicht<T> {
  readonly erfassung: Erfassung<T>;
  readonly offen: ReadonlySet<string>;
  readonly t: UploadTexte;
  readonly sprache: Sprache;
  /** Nummer der Datei → „nur der Name“, „nicht in WLO“, „leer“, „zu groß“. */
  readonly merkmale: ReadonlyMap<number, Merkmal>;
  /** Rollen und Kästchen gesperrt — solange das Strukturdokument gelesen wird (Review U3-2, 3). */
  readonly gesperrt?: boolean;
}

function el<K extends keyof HTMLElementTagNameMap>(
  dok: Document, tag: K, klasse?: string, text?: string,
): HTMLElementTagNameMap[K] {
  const e = dok.createElement(tag);
  if (klasse) e.className = klasse;
  if (text !== undefined) e.textContent = text;
  return e;
}

/** Ein Name aus dem Dateisystem: `bdi`, sonst stünde von rechts nach links die Größe vor ihm. */
function name(dok: Document, text: string): HTMLSpanElement {
  const e = el(dok, 'span', 'u__name');
  e.append(el(dok, 'bdi', undefined, text));
  return e;
}

/** Wie viele Dateien im Ordner und darunter dabei sind — und wie viele es sein könnten (nicht leer, nicht zu groß). */
function zaehle<T>(e: Erfassung<T>, k: OrdnerKnoten): { dabei: number; nutzbar: number } {
  const eigene = k.dateien.map((i) => e.dateien[i]).filter((d) => !d.grund);
  return k.ordner.map((o) => zaehle(e, o)).reduce((s, z) => ({ dabei: s.dabei + z.dabei, nutzbar: s.nutzbar + z.nutzbar }),
    { dabei: eigene.filter((d) => d.rolle !== 'ignorieren').length, nutzbar: eigene.length });
}

const ALLES_OFFEN_BIS = 8;

/** UK-E3: welche Ordner am Anfang offen sind — bis {@link ALLES_OFFEN_BIS} Zeilen (Ordner und Dateien) alle, sonst nur die Wurzel. */
export function offenAmAnfang(e: Erfassung<unknown>): Set<string> {
  const alle: string[] = [];
  const besuche = (k: OrdnerKnoten): void => { alle.push(k.pfad); k.ordner.forEach(besuche); };
  besuche(e.wurzel);
  const zeilen = alle.length - (e.wurzel.name ? 0 : 1) + e.dateien.filter((d) => d.grund !== 'system').length;
  return new Set(zeilen <= ALLES_OFFEN_BIS ? alle : [e.wurzel.pfad]);
}

function dateiZeile<T>(dok: Document, sicht: BaumSicht<T>, index: number): HTMLLIElement | null {
  const d = sicht.erfassung.dateien[index];
  if (d.grund === 'system') return null;
  const li = el(dok, 'li', 'u__knoten');
  const zeile = el(dok, 'div', `u__zeile u__datei${d.rolle === 'ignorieren' ? ' u__datei--ignoriert' : ''}`);
  const merkmal = sicht.merkmale.get(index);
  // eine leere Datei hat keine Größe — „1 kB · leer“ widerspräche sich
  const angaben = el(dok, 'span', 'u__zahl', merkmal === 'leer' ? '' : groesse(sicht.sprache, d.groesse));
  if (merkmal) {
    const m = el(dok, 'span', undefined, sicht.t.merkmal[merkmal]);
    m.id = `u-merkmal-${index}`;
    angaben.append(merkmal === 'leer' ? '' : ' · ', m);
  }
  const text = el(dok, 'div', 'u__text');
  text.append(name(dok, d.name), ' ', angaben);
  const auswahl = el(dok, 'select');
  auswahl.setAttribute('aria-label', sicht.t.rolleVon(d.name));
  auswahl.dataset['datei'] = String(index);
  auswahl.dataset['fokus'] = `d:${index}`;
  auswahl.setAttribute('aria-describedby', merkmal ? `u-merkmal-${index} ${LEGENDE}` : LEGENDE);
  // Plan 2026-11-20, P1 (UO-4): Gliederung / Material / beides / nicht verwenden
  for (const rolle of ['struktur', 'inhalt', 'beides', 'ignorieren'] as const) {
    const o = el(dok, 'option', undefined, sicht.t.rolle[rolle]);
    o.value = rolle;
    // TG-3e: auch gesperrt, wenn schon fünf andere Strukturdokumente markiert sind (P1: mit beides)
    o.disabled = istGliederung(rolle) && !strukturWaehlbar(sicht.erfassung, index);
    o.selected = d.rolle === rolle;
    auswahl.append(o);
  }
  // Leere und zu große Dateien bleiben ignoriert — das Feld sagt es, statt still nichts zu tun.
  auswahl.disabled = !!d.grund || !!sicht.gesperrt;
  zeile.append(text, auswahl);
  li.append(zeile);
  return li;
}

/** UK-E2: das Kästchen „verwenden“ — an: alle dabei, teils: ein Klick nimmt alle, aus: keine. Gerufen wird `alleIgnorieren`. */
function kaestchen<T>(dok: Document, sicht: BaumSicht<T>, k: OrdnerKnoten, dabei: number, nutzbar: number): HTMLLabelElement {
  const label = el(dok, 'label', 'u__verwenden');
  const feld = el(dok, 'input');
  feld.type = 'checkbox';
  feld.checked = nutzbar > 0 && dabei === nutzbar;
  feld.indeterminate = dabei > 0 && dabei < nutzbar;
  feld.disabled = !nutzbar || !!sicht.gesperrt;
  feld.dataset['verwenden'] = k.pfad;
  feld.dataset['fokus'] = `i:${k.pfad}`;
  // Sichtbar kurz, für Vorleser mit Ordner — sonst hießen alle Kästchen gleich.
  feld.setAttribute('aria-label', sicht.t.verwendenIn(k.name));
  label.append(feld, el(dok, 'span', 'u__wort', sicht.t.verwenden));
  return label;
}

function ordnerZeile<T>(dok: Document, sicht: BaumSicht<T>, k: OrdnerKnoten): HTMLLIElement {
  const offen = sicht.offen.has(k.pfad);
  const li = el(dok, 'li', `u__knoten u__knoten--${offen ? 'offen' : 'zu'}`);
  const kopf = el(dok, 'div', 'u__zeile u__ordner');
  const auf = el(dok, 'button', 'u__auf');
  auf.type = 'button';
  auf.setAttribute('aria-expanded', String(offen));
  auf.dataset['ordner'] = k.pfad;
  auf.dataset['fokus'] = `o:${k.pfad}`;
  const pfeil = el(dok, 'span', 'u__pfeil');
  pfeil.setAttribute('aria-hidden', 'true');
  pfeil.append(svgSymbol(PFEIL, dok));
  auf.append(pfeil, name(dok, k.name));
  const { dabei, nutzbar } = zaehle(sicht.erfassung, k);
  kopf.append(auf, el(dok, 'span', 'u__zahl', dabei === nutzbar ? sicht.t.dateien(dabei) : sicht.t.vonDateien(dabei, nutzbar)),
    kaestchen(dok, sicht, k, dabei, nutzbar));
  li.append(kopf);
  if (offen) {
    const gruppe = el(dok, 'ul', 'u__gruppe');
    gruppe.append(...eintraege(dok, sicht, k));
    li.append(gruppe);
  }
  return li;
}

/** P1: die Kennung der Legende (unter der Rollenzeile) — jedes Auswahlfeld verweist darauf (`aria-describedby`). */
export const LEGENDE = 'u-legende';

/** Was direkt in einem Ordner liegt: erst die Ordner, dann die Dateien (ohne Systemdateien). */
function eintraege<T>(dok: Document, sicht: BaumSicht<T>, k: OrdnerKnoten): HTMLLIElement[] {
  return [...k.ordner.map((o) => ordnerZeile(dok, sicht, o)),
    ...k.dateien.map((i) => dateiZeile(dok, sicht, i)).filter((z) => z !== null)];
}

export function baueBaum<T>(dok: Document, sicht: BaumSicht<T>): HTMLUListElement {
  const { wurzel } = sicht.erfassung;
  const ul = el(dok, 'ul', wurzel.name || wurzel.ordner.length ? 'u__baum' : 'u__baum u__baum--flach');
  ul.dataset['rollt'] = 'baum';
  // UK-E13: ohne gemeinsamen Ordner (lose Dateien, mehrere Ordner) stehen die Einträge direkt oben
  ul.append(...(wurzel.name ? [ordnerZeile(dok, sicht, wurzel)] : eintraege(dok, sicht, wurzel)));
  // Ist alles darin gesperrt (nur lose Dateien), rollte ihn die Tastatur nicht: dann ist er selbst ein Halt
  if (!ul.querySelector('button, select:enabled')) {
    ul.tabIndex = 0;
    ul.dataset['fokus'] = 's:baum';
    ul.setAttribute('aria-label', sicht.t.auswahlUndRollen);
  }
  return ul;
}
