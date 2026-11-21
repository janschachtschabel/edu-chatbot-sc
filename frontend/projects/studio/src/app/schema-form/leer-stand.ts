/**
 * Paket E (Plan 2026-11-20): wie es um eine Liste, eine Map oder einen Block steht.
 *
 * „Voraussetzungen voraussetzungen (0)“ und „Startdaten start (0)“ lasen sich wie gesetzt. Statt
 * eines Zählers steht jetzt ein Wort da — am Kopf des Abschnitts und in der leeren Liste selbst:
 * freiwillig und leer, Pflicht und leer, „es gilt die Vorgabe“, oder die Zahl der Einträge.
 *
 * Für jeden Bereich gleich, aus dem Schema gelesen: was Pflicht ist, sagt `required`; wo „nicht
 * gesetzt“ die Vorgabe heißt, sagt `x-vorgabe` — eine Pflichtliste heißt nie „optional“.
 * Rein, ohne Angular.
 */
import { gesetzt } from './field-hints';
import type { SchemaField } from './schema-to-fields';

export type SammlungsStand =
  /** Freiwillig und leer (oder nicht gesetzt). */
  | { readonly art: 'optional-leer' }
  /** Pflicht, aber noch leer. */
  | { readonly art: 'pflicht-leer' }
  /** Nicht gesetzt — es gilt die Vorgabe (`x-vorgabe`). */
  | { readonly art: 'vorgabe' }
  /** Eine Liste mit Vorgabe, ausdrücklich leer: „keine“. */
  | { readonly art: 'leer' }
  | { readonly art: 'anzahl'; readonly anzahl: number };

/**
 * Der Stand eines Felds — `null`, wo es nichts zu sagen gibt: an einem einzelnen Wert, an einem
 * Wert falscher Form (das Formular zeigt ihn als JSON) und an einem Block, in dem etwas steht.
 * `wert` ist der gespeicherte Wert; fehlt er, zählt die Vorgabe des Schemas — das Formular zeigt sie.
 */
export function sammlungsStand(field: SchemaField, wert: unknown): SammlungsStand | null {
  const gezeigt = wert === undefined ? field.defaultValue : wert;
  const leer: SammlungsStand = { art: field.required ? 'pflicht-leer' : 'optional-leer' };
  switch (field.kind) {
    case 'list':
      if (gezeigt === undefined || gezeigt === null) return field.vorgabe ? { art: 'vorgabe' } : leer;
      if (!Array.isArray(gezeigt)) return null;
      if (gezeigt.length > 0) return { art: 'anzahl', anzahl: gezeigt.length };
      return field.vorgabe ? { art: 'leer' } : leer;
    case 'map': {
      if (gezeigt === undefined || gezeigt === null) return leer;
      if (typeof gezeigt !== 'object' || Array.isArray(gezeigt)) return null;
      const anzahl = Object.keys(gezeigt).length;
      return anzahl > 0 ? { art: 'anzahl', anzahl } : leer;
    }
    case 'group': {
      if (gezeigt !== undefined && gezeigt !== null && (typeof gezeigt !== 'object' || Array.isArray(gezeigt))) {
        return null;
      }
      // Eine Vorgabe, die etwas sagt, gilt auch ungespeichert — dann ist der Block nicht „leer“.
      const werte = { ...field.kinderVorgaben, ...(gezeigt as Record<string, unknown> | null | undefined) };
      return Object.values(werte).some(gesetzt) ? null : leer;
    }
    default:
      return null;
  }
}

/** Der Stand als Text — die Anzahl über die Mehrzahl-Regel der Sprache. */
export function standText(
  stand: SammlungsStand,
  lang: { t: (key: string) => string; plural: (key: string, count: number) => string },
): string {
  switch (stand.art) {
    case 'anzahl': return lang.plural('objectList.count', stand.anzahl);
    case 'optional-leer': return lang.t('schemaField.stand.optionalLeer');
    case 'pflicht-leer': return lang.t('schemaField.stand.pflichtLeer');
    case 'vorgabe': return lang.t('schemaField.stand.vorgabe');
    case 'leer': return lang.t('schemaField.stand.leer');
  }
}
