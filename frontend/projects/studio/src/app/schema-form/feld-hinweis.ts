/**
 * Bedienbarkeit U5 (Plan 2026-11-20): woher der Hilfetext eines Felds kommt.
 *
 * 1. der Katalog am Feld (`feld.<Modell>.<feld>.hint`, ST-1),
 * 2. der Katalog am MODELL (`modell.<Modell>.hint`) — für das Element einer Liste oder Map, das
 *    keinen eigenen Schlüssel hat (eine Schnellantwort, ein Auslöser, ein Testfall), und für einen
 *    Block ohne eigenen Text,
 * 3. die Beschreibung der EIGENSCHAFT im Schema (`Field(description=…)`).
 *
 * Nie der Docstring eines Modells: der ist für Entwickelnde geschrieben („AS-3a (Plan 2026-11-09,
 * D2): …“) und stand bis zum Review als Hilfetext am Eintrag. `schema-to-fields.ts` reicht ihn
 * darum gar nicht erst durch.
 *
 * Dazu der „Technische Hinweis“ (U3, `feld.<Modell>.<feld>.technik`): Umgebungsvariablen und
 * Interna des Betriebs stehen nicht im Hauptsatz, sondern hinter einem Aufklapper.
 * Rein, ohne Angular.
 */
import type { SchemaField } from './schema-to-fields';

/** Was die Auflösung vom Katalog braucht — `StudioLanguageService` erfüllt es. */
export interface HinweisKatalog {
  has(key: string): boolean;
  t(key: string): string;
}

type Feld = Pick<SchemaField, 'textKey' | 'modell' | 'description'>;

/** Der Hilfetext eines Felds, oder `null`. */
export function feldHinweis(field: Feld, lang: HinweisKatalog): string | null {
  const amFeld = field.textKey ? `${field.textKey}.hint` : null;
  if (amFeld && lang.has(amFeld)) return lang.t(amFeld);
  const amModell = field.modell ? `modell.${field.modell}.hint` : null;
  if (amModell && lang.has(amModell)) return lang.t(amModell);
  return field.description ?? null;
}

/** Der technische Hinweis eines Felds (Umgebungsvariablen, Interna), oder `null`. */
export function feldTechnik(field: Pick<SchemaField, 'textKey'>, lang: HinweisKatalog): string | null {
  const key = field.textKey ? `${field.textKey}.technik` : null;
  return key && lang.has(key) ? lang.t(key) : null;
}
