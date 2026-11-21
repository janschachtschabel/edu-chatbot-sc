import { describe, expect, it } from 'vitest';

import { STUDIO_DE as DE } from '../i18n/de';
import { STUDIO_EN as EN } from '../i18n/en';
import { AREA_SCHEMAS } from './area-schemas.fixture';
import type { JsonSchema } from './json-schema';
import { rootField, type SchemaField } from './schema-to-fields';
import { istSprachMap, sprachKuerzel, sprachZeilen } from './sprach-map';

/**
 * Paket E (Plan 2026-11-20): ein Text je Sprache (`dict[str, str]`) stand als Tabelle
 * Schlüssel │ Wert da, und „+ Eintrag“ legte den Schlüssel `neuer_eintrag` an. Erkannt wird eine
 * Sprach-Map an der Auszeichnung `x-sprachen` — und, solange das Modell sie nicht trägt, vorsichtig
 * an dem, was da ist: am Hilfetext („je Sprache“) oder an Schlüsseln, die nur `de`/`en` sind.
 */
const SCHEMA: JsonSchema = {
  type: 'object',
  properties: {
    text: { type: 'object', additionalProperties: { type: 'string', 'x-widget': 'textarea' } },
    markiert: { type: 'object', additionalProperties: { type: 'string' }, 'x-sprachen': true },
    aussen: { anyOf: [{ type: 'object', additionalProperties: { type: 'string' } }, { type: 'null' }], 'x-sprachen': true },
    zahlen: { type: 'object', additionalProperties: { type: 'integer' } },
    liste: { type: 'array', items: { type: 'string' } },
  },
};
const feld = (key: string) => rootField(SCHEMA).children!.find((c) => c.key === key)!;

describe('istSprachMap', () => {
  it('die Auszeichnung x-sprachen entscheidet — am Objekt oder an der Eigenschaft', () => {
    expect(feld('markiert').sprachen).toBe(true);
    expect(feld('aussen').sprachen).toBe(true);
    expect(feld('text').sprachen).toBeUndefined();
    expect(istSprachMap(feld('markiert'))).toBe(true);
    expect(istSprachMap(feld('aussen'))).toBe(true);
  });

  it('Review Studio, Befund 8: NUR die Auszeichnung — keine Vermutung aus Schlüsseln oder Hilfetext', () => {
    // eine Map Persona → Anrede mit den zufälligen Schlüsseln `de`/`en` wäre sonst zu Sprachzeilen geworden
    expect(istSprachMap(feld('text'))).toBe(false);
  });

  it('nie: eine Map anderer Werte, eine Liste — auch mit Auszeichnung', () => {
    expect(istSprachMap({ ...feld('zahlen'), sprachen: true })).toBe(false);
    expect(istSprachMap({ ...feld('liste'), sprachen: true })).toBe(false);
  });
});

/** Jedes Feld eines Baums, mit dem Namen seines Modells davor. */
function* alleFelder(field: SchemaField, pfad = ''): Generator<[string, SchemaField]> {
  yield [pfad, field];
  for (const child of field.children ?? []) yield* alleFelder(child, `${pfad}.${child.key}`);
  if (field.item) yield* alleFelder(field.item, `${pfad}[]`);
}

describe('Wächter (Befund 8): jede Map „je Sprache“ trägt x-sprachen', () => {
  const JE_SPRACHE = /\bje sprache\b|\bper language\b/i;

  it('über alle Bereichs-Schemas: spricht der Hilfetext einer Text-Map von Sprachen, ist sie ausgezeichnet', () => {
    const ohne: string[] = [];
    let sprachMaps = 0;
    for (const [bereich, schema] of Object.entries(AREA_SCHEMAS)) {
      for (const [pfad, f] of alleFelder(rootField(schema))) {
        if (f.kind !== 'map' || !['text', 'multiline'].includes(f.item?.kind ?? '')) continue;
        if (f.sprachen) sprachMaps += 1;
        const hinweise = [f.description ?? '',
          ...(f.textKey ? [DE[`${f.textKey}.hint`] ?? '', EN[`${f.textKey}.hint`] ?? ''] : [])];
        if (hinweise.some((h) => JE_SPRACHE.test(h)) && !f.sprachen) ohne.push(`${bereich}${pfad}`);
      }
    }
    expect(ohne).toEqual([]);
    // der Wächter greift: die Abläufe tragen Sprach-Maps
    expect(sprachMaps).toBeGreaterThan(5);
  });
});

describe('sprachZeilen', () => {
  it('feste Zeilen Deutsch und Englisch — auch wenn nichts gesetzt ist', () => {
    expect(sprachZeilen(undefined)).toEqual([
      { key: 'de', fest: true, wert: '' }, { key: 'en', fest: true, wert: '' }]);
    expect(sprachZeilen({ en: 'Hello' })).toEqual([
      { key: 'de', fest: true, wert: '' }, { key: 'en', fest: true, wert: 'Hello' }]);
  });

  it('weitere vorhandene Schlüssel bleiben als eigene Zeilen dahinter, in ihrer Reihenfolge', () => {
    expect(sprachZeilen({ fr: 'Bonjour', de: 'Hallo', neuer_eintrag: 'x' })).toEqual([
      { key: 'de', fest: true, wert: 'Hallo' }, { key: 'en', fest: true, wert: '' },
      { key: 'fr', fest: false, wert: 'Bonjour' }, { key: 'neuer_eintrag', fest: false, wert: 'x' }]);
  });
});

describe('sprachKuerzel', () => {
  it('nimmt ein Kürzel wie „fr“ oder „pt-BR“ (klein geschrieben, ohne Leerraum)', () => {
    expect(sprachKuerzel(' FR ', ['de'])).toEqual({ key: 'fr' });
    expect(sprachKuerzel('pt-BR', [])).toEqual({ key: 'pt-br' });
  });

  it('weist ab, was kein Kürzel ist, und was es schon gibt — auch die festen Sprachen', () => {
    expect(sprachKuerzel('', [])).toEqual({ fehler: 'form' });
    expect(sprachKuerzel('französisch', [])).toEqual({ fehler: 'form' });
    expect(sprachKuerzel('neuer_eintrag', [])).toEqual({ fehler: 'form' });
    expect(sprachKuerzel('fr', ['fr'])).toEqual({ fehler: 'vergeben' });
    expect(sprachKuerzel('de', [])).toEqual({ fehler: 'vergeben' });
  });
});
