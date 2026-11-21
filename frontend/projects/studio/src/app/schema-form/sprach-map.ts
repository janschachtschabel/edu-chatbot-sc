/**
 * Paket E (Plan 2026-11-20): ein Text je Sprache (`dict[str, str]` — Text, Label, Titel, Hinweis).
 *
 * Bisher eine Tabelle Schlüssel │ Wert: „+ Eintrag“ legte `neuer_eintrag` an, von Hand in `de` oder
 * `en` umzubenennen. Jetzt stehen feste Zeilen Deutsch und Englisch da; eine leere Zeile ist nicht
 * gesetzt (der Schlüssel fehlt im Dokument). Was sonst an Schlüsseln da ist, bleibt als eigene
 * Zeile — nichts geht verloren.
 *
 * Woran eine Sprach-Map zu erkennen ist: NUR an der Auszeichnung `x-sprachen` des Modells — seit
 * Paket C tragen die Modelle sie (`Sprachen()`, Wächter `backend/tests/test_config_sprachen_hint.py`).
 * Die Vermutung aus dem Hilfetext („je Sprache“) und aus Schlüsseln, die zufällig `de`/`en` heißen,
 * ist weg (Review Studio, Befund 8): sie machte auch eine Map Persona → Text zu Sprachzeilen. Dass
 * keine Sprach-Map ohne Auszeichnung bleibt, hält der Wächter in `sprach-map.spec.ts` fest.
 * Rein, ohne Angular.
 */
import { gesetzt } from './field-hints';
import type { SchemaField } from './schema-to-fields';

/** Die Sprachen, die immer eine Zeile haben — die des Chatbots. */
export const FESTE_SPRACHEN: readonly string[] = ['de', 'en'];

/** Ein Sprachkürzel: zwei oder drei Buchstaben, auf Wunsch mit Region (`pt-br`). */
const KUERZEL = /^[a-z]{2,3}(-[a-z0-9]{2,8})?$/;

export function istSprachMap(field: SchemaField): boolean {
  return field.kind === 'map' && ['text', 'multiline'].includes(field.item?.kind ?? '') && field.sprachen === true;
}

export interface SprachZeile {
  readonly key: string;
  /** Eine der festen Sprachen: die Zeile steht immer da, leer heißt „nicht gesetzt“. */
  readonly fest: boolean;
  readonly wert: unknown;
}

/**
 * Die Zeilen: Deutsch, Englisch, dann jeder weitere vorhandene Schlüssel in seiner Reihenfolge —
 * und `offene`: weitere Sprachen, die eine Zeile haben, aber (noch) keinen Text (Befund 2: eine
 * leere Sprache steht nie im Dokument).
 */
export function sprachZeilen(wert: unknown, offene: readonly string[] = []): SprachZeile[] {
  const map = wert && typeof wert === 'object' && !Array.isArray(wert) ? (wert as Record<string, unknown>) : {};
  const weitere = Object.keys(map).filter((key) => !FESTE_SPRACHEN.includes(key));
  return [
    ...FESTE_SPRACHEN.map((key) => ({ key, fest: true, wert: map[key] ?? '' })),
    ...weitere.map((key) => ({ key, fest: false, wert: map[key] })),
    ...offene.filter((key) => !FESTE_SPRACHEN.includes(key) && !weitere.includes(key))
      .map((key) => ({ key, fest: false, wert: '' })),
  ];
}

/**
 * Befund 2: was das Leeren einer Zeile schreibt. Geht damit der LETZTE Schlüssel, geht die Map
 * selbst aus dem Dokument — `{}` statt „nicht gesetzt“ änderte die Fassung eines Ablaufs, und
 * wartende Läufe endeten. Nur eine Pflicht-Map bleibt leer stehen (fehlen dürfte sie nicht), ebenso
 * eine, die Element einer Liste ist (ihr Pfad endet auf eine Stelle — sie zu entfernen risse den
 * Eintrag heraus), und eine mit sprechender Vorgabe (entfernt gälte wieder die Vorgabe).
 */
export function leerenZiel(
  field: Pick<SchemaField, 'required' | 'defaultValue'>, pfad: readonly (string | number)[], wert: unknown,
  key: string,
): 'schluessel' | 'map' | 'nichts' {
  const map = wert && typeof wert === 'object' && !Array.isArray(wert) ? (wert as Record<string, unknown>) : {};
  if (!(key in map)) return 'nichts';
  const letzter = Object.keys(map).length === 1;
  const entbehrlich = !field.required && !gesetzt(field.defaultValue) && typeof pfad.at(-1) === 'string';
  return letzter && entbehrlich ? 'map' : 'schluessel';
}

/** Der Name einer Sprache in der Sprache des Studios („Französisch“) — `null`, wo die Plattform
 *  keinen kennt oder der Schlüssel kein Sprachkürzel ist (`neuer_eintrag`). */
export function sprachName(key: string, locale: string): string | null {
  try {
    const name = new Intl.DisplayNames([locale], { type: 'language' }).of(key);
    return name && name !== key ? name : null;
  } catch {
    return null;   // kein gültiges Kürzel: `Intl` wirft — die Zeile zeigt dann den Schlüssel selbst
  }
}

/** Das Kürzel einer weiteren Sprache aus der Eingabe — oder warum es keines ist. */
export function sprachKuerzel(
  eingabe: string, vorhandene: readonly string[],
): { readonly key: string } | { readonly fehler: 'form' | 'vergeben' } {
  const key = eingabe.trim().toLowerCase();
  if (!KUERZEL.test(key)) return { fehler: 'form' };
  if (FESTE_SPRACHEN.includes(key) || vorhandene.includes(key)) return { fehler: 'vergeben' };
  return { key };
}
