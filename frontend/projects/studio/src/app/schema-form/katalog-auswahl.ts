/**
 * Paket C (Plan 2026-11-20): die Regeln eines GESCHLOSSENEN Katalogs (`x-catalog-fest`) — rein, ohne
 * Angular. Einzelwert (`field-control`) und Chips (`list-items`) lesen sie gleich.
 *
 * Ein offener Katalog (`x-catalog` allein) schlägt nur vor: ein Muster entsteht durch Anlegen, ein
 * Teilname genau im Feld. Ein geschlossener bietet an, was es gibt — ein UI-Modul, ein freigegebener
 * Flow, ein Werkzeug:
 *
 * - bis {@link FEST_ALS_AUSWAHL_BIS} Einträge eine echte Auswahl (`auswahl`),
 * - darüber ein Feld mit Vorschlägen, das sich durch Tippen filtern lässt (`vorschlag`) — eine
 *   Auswahl mit hundert Zeilen ist ohne Suche nicht mehr zu überblicken,
 * - ohne geladenen Katalog nichts von beidem (`null`): das Feld bleibt Freitext wie ein offenes —
 *   ein fehlender Katalog (Abruf gescheitert) darf keinen Bestandswert als „fremd“ ausweisen;
 * - geladen, aber LEER (`leer`, Review Studio, Befund 3): es gibt nichts zu wählen, und das Feld
 *   sagt es — ohne freigegebenen Kestra-Flow war „Flow“ sonst still ein Freitextfeld, und was man
 *   hineinschrieb, wies erst die Prüfung ab.
 *
 * Ein gespeicherter Wert außerhalb des Katalogs wird nie verworfen: er bleibt stehen und ist
 * markiert ({@link istFremd}). Ob er noch gilt, entscheidet der Server (die Prüfung des Bereichs).
 */
import type { ChoiceEntry } from '../core/choices-api.service';
import type { SchemaField } from './schema-to-fields';

/**
 * Bis zu so vielen Einträgen ist ein geschlossener Katalog eine Auswahl, darüber ein Filterfeld.
 * 50 und nicht 30: der größte Katalog im Bestand — die Werkzeuge eines Schritts — hat 33 Einträge
 * (gemessen 2026-11-21) und soll eine echte Auswahl bleiben; eine native Auswahl rollt und springt
 * beim Tippen zum Anfangsbuchstaben.
 */
export const FEST_ALS_AUSWAHL_BIS = 50;

export type FestArt = 'auswahl' | 'vorschlag' | 'leer' | null;

/** `eintraege`: die Einträge des Katalogs — `null`, solange er nicht geladen ist. */
export function festArt(
  field: Pick<SchemaField, 'catalogFest'> | undefined, eintraege: readonly ChoiceEntry[] | null,
): FestArt {
  if (!field?.catalogFest || eintraege === null) return null;
  if (eintraege.length === 0) return 'leer';
  return eintraege.length <= FEST_ALS_AUSWAHL_BIS ? 'auswahl' : 'vorschlag';
}

/** Ein gesetzter Wert, den der geschlossene Katalog nicht (mehr) kennt. */
export function istFremd(art: FestArt, eintraege: readonly ChoiceEntry[], wert: unknown): boolean {
  return art !== null && typeof wert === 'string' && wert !== ''
    && !eintraege.some((eintrag) => eintrag.value === wert);
}

/** Die Einträge, die noch nicht gewählt sind — die Auswahl „hinzufügen“ einer Chip-Liste. */
export function nochFrei(
  eintraege: readonly ChoiceEntry[], gewaehlt: readonly unknown[],
): readonly ChoiceEntry[] {
  return eintraege.filter((eintrag) => !gewaehlt.includes(eintrag.value));
}
