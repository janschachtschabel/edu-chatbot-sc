import { describe, expect, it } from 'vitest';

import { STUDIO_DE } from '../i18n/de';
import { STUDIO_EN } from '../i18n/en';
import { AREA_SCHEMAS } from './area-schemas.fixture';
import { feldHinweis, feldTechnik } from './feld-hinweis';
import type { JsonSchema } from './json-schema';
import { rootField, type SchemaField } from './schema-to-fields';

/**
 * Bedienbarkeit U5 (Plan 2026-11-20): am Eintrag einer Schnellantwort stand als Hilfetext
 * „AS-3a (Plan 2026-11-09, D2): eine Schnellantwort — …“ — der Docstring des Modells, für
 * Entwickelnde geschrieben. Ein Docstring ist nie ein Hilfetext: der Hilfetext eines Felds kommt aus
 * dem Katalog (Feld, sonst Modell) oder aus der Beschreibung der EIGENSCHAFT.
 */
const katalog = (texte: Readonly<Record<string, string>>) => ({
  has: (key: string) => key in texte, t: (key: string) => texte[key] ?? key });
const DE = katalog(STUDIO_DE);
const EN = katalog(STUDIO_EN);

function* alle(field: SchemaField, pfad = ''): Generator<[string, SchemaField, boolean]> {
  yield [pfad, field, false];
  for (const child of field.children ?? []) yield* alle(child, `${pfad}.${child.key}`);
  if (field.item) {
    const [erster, ...rest] = [...alle(field.item, `${pfad}[]`)];
    yield [erster[0], erster[1], true];
    yield* rest;
  }
}

/** Ein Kürzel aus Plan oder Paket am Anfang: so beginnt ein Docstring, kein Hilfetext. */
const KUERZEL = /^(AS|TG|TW|WF|G2|P\d|Paket|Plan|Review)\b/;

describe('feldHinweis', () => {
  const SCHEMA: JsonSchema = {
    type: 'object', title: 'Wurzel', description: 'Paket 1: Docstring der Wurzel.',
    properties: {
      eintraege: { type: 'array', items: { $ref: '#/$defs/Eintrag' } },
      block: { anyOf: [{ $ref: '#/$defs/Eintrag' }, { type: 'null' }], default: null },
      mit: { $ref: '#/$defs/Eintrag', description: 'Beschreibung an der Eigenschaft.' },
      frei: { type: 'string', description: 'Ein Satz zum Feld.' },
    },
    $defs: {
      Eintrag: { type: 'object', title: 'Eintrag', description: 'AS-9 (Plan): Docstring des Modells.',
                 properties: { name: { type: 'string' } } },
    },
  };
  const wurzel = rootField(SCHEMA);
  const feld = (key: string) => wurzel.children!.find((c) => c.key === key)!;

  it('der Docstring eines Modells ist kein Hilfetext — weder am Element einer Liste noch am Block noch an der Wurzel', () => {
    expect(feldHinweis(feld('eintraege').item!, DE)).toBeNull();
    expect(feldHinweis(feld('block'), DE)).toBeNull();
    expect(feldHinweis(wurzel, DE)).toBeNull();
  });

  it('die Beschreibung der Eigenschaft bleibt der Rückfall', () => {
    expect(feldHinweis(feld('frei'), DE)).toBe('Ein Satz zum Feld.');
    expect(feldHinweis(feld('mit'), DE)).toBe('Beschreibung an der Eigenschaft.');
  });

  it('der Katalog geht vor: der Text des Felds, sonst der seines Modells', () => {
    const texte = katalog({
      'feld.Wurzel.frei.hint': 'Aus dem Katalog.', 'modell.Eintrag.hint': 'Ein Eintrag der Liste.',
      'feld.Wurzel.frei.technik': 'Für den Betrieb: VARIABLE.' });
    expect(feldHinweis(feld('frei'), texte)).toBe('Aus dem Katalog.');
    expect(feldHinweis(feld('eintraege').item!, texte)).toBe('Ein Eintrag der Liste.');
    expect(feldHinweis(feld('block'), texte)).toBe('Ein Eintrag der Liste.');
    expect(feldTechnik(feld('frei'), texte)).toBe('Für den Betrieb: VARIABLE.');
    expect(feldTechnik(feld('block'), texte)).toBeNull();
  });
});

describe('Wächter (U5): kein Hilfetext eines Ablaufs ist ein Docstring', () => {
  const felder = [...alle(rootField(AREA_SCHEMAS['06-ablaeufe']))];

  it('kein gezeigter Hilfetext beginnt mit einem Plan- oder Paket-Kürzel — in keiner Sprache', () => {
    const treffer: string[] = [];
    for (const [pfad, f] of felder) {
      for (const [sprache, lang] of [['de', DE], ['en', EN]] as const) {
        const hinweis = feldHinweis(f, lang);
        if (hinweis && KUERZEL.test(hinweis.trim())) treffer.push(`${sprache} ${pfad}: ${hinweis.slice(0, 40)}`);
      }
    }
    expect(treffer).toEqual([]);
    expect(felder.length).toBeGreaterThan(100);
  });

  it('jeder Eintrag einer Liste von Objekten sagt in beiden Sprachen, was er ist (`modell.<Modell>.hint`)', () => {
    const ohne: string[] = [];
    const modelle = new Set<string>();
    for (const [pfad, f, element] of felder) {
      if (!element || f.kind !== 'group') continue;
      modelle.add(f.modell ?? pfad);
      if (!feldHinweis(f, DE)) ohne.push(`de ${pfad} (${f.modell})`);
      if (!feldHinweis(f, EN)) ohne.push(`en ${pfad} (${f.modell})`);
    }
    expect(ohne).toEqual([]);
    // Schritt, Schnellantwort, Auslöser, Startfeld, Testfall, Eingabe …
    expect(modelle.size).toBeGreaterThanOrEqual(5);
  });
});
