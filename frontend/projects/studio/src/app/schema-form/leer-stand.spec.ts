import { describe, expect, it } from 'vitest';

import type { JsonSchema } from './json-schema';
import { sammlungsStand } from './leer-stand';
import { rootField } from './schema-to-fields';

/**
 * Paket E (Plan 2026-11-20): „Startdaten start (0)“ las sich wie gesetzt. Eine Liste, eine Map oder
 * ein Block sagt jetzt, wie es um sie steht — leer und freiwillig, leer und Pflicht, Vorgabe, oder
 * wie viele Einträge. Aus dem Schema gelesen (Pflichtfelder, `x-vorgabe`), für jeden Bereich gleich.
 */
const SCHEMA: JsonSchema = {
  type: 'object',
  required: ['schritte'],
  properties: {
    voraussetzungen: { type: 'array', items: { type: 'string' }, default: [] },
    schritte: { type: 'array', items: { type: 'string' } },
    bereiche: { anyOf: [{ type: 'array', items: { type: 'string' } }, { type: 'null' }], 'x-vorgabe': true },
    regeln: { type: 'array', items: { type: 'string' }, default: ['R-05', 'R-08'] },
    titel: { type: 'object', additionalProperties: { type: 'string' } },
    ausloeser: { $ref: '#/$defs/Ausloeser' },
    grenzen: { $ref: '#/$defs/Grenzen' },
    name: { type: 'string' },
  },
  $defs: {
    Ausloeser: { type: 'object', title: 'Ausloeser', properties: {
      wendungen: { type: 'array', items: { type: 'string' }, default: [] },
      chip: { type: 'string', default: '' } } },
    Grenzen: { type: 'object', title: 'Grenzen', properties: { max: { type: 'integer', default: 5 } } },
  },
};
const feld = (key: string) => rootField(SCHEMA).children!.find((c) => c.key === key)!;

describe('sammlungsStand', () => {
  it('eine freiwillige Liste: leer, nicht gesetzt oder null → „optional, nichts eingetragen“', () => {
    for (const wert of [[], undefined, null]) {
      expect(sammlungsStand(feld('voraussetzungen'), wert)).toEqual({ art: 'optional-leer' });
    }
  });

  it('mit Einträgen: die Anzahl', () => {
    expect(sammlungsStand(feld('voraussetzungen'), ['a', 'b', 'c'])).toEqual({ art: 'anzahl', anzahl: 3 });
    expect(sammlungsStand(feld('titel'), { de: 'Hallo', en: 'Hello' })).toEqual({ art: 'anzahl', anzahl: 2 });
  });

  it('eine Pflichtliste heißt nie „optional“', () => {
    expect(sammlungsStand(feld('schritte'), [])).toEqual({ art: 'pflicht-leer' });
    expect(sammlungsStand(feld('schritte'), undefined)).toEqual({ art: 'pflicht-leer' });
  });

  it('eine Liste mit Vorgabe (x-vorgabe): nicht gesetzt heißt „Vorgabe“, leer heißt „keine“', () => {
    expect(sammlungsStand(feld('bereiche'), undefined)).toEqual({ art: 'vorgabe' });
    expect(sammlungsStand(feld('bereiche'), null)).toEqual({ art: 'vorgabe' });
    expect(sammlungsStand(feld('bereiche'), [])).toEqual({ art: 'leer' });
    expect(sammlungsStand(feld('bereiche'), ['x'])).toEqual({ art: 'anzahl', anzahl: 1 });
  });

  it('fehlt der Schlüssel, zählt die Vorgabe des Schemas — das Formular zeigt sie ja', () => {
    expect(sammlungsStand(feld('regeln'), undefined)).toEqual({ art: 'anzahl', anzahl: 2 });
    expect(sammlungsStand(feld('regeln'), [])).toEqual({ art: 'optional-leer' });
  });

  it('eine leere Map', () => {
    expect(sammlungsStand(feld('titel'), {})).toEqual({ art: 'optional-leer' });
    expect(sammlungsStand(feld('titel'), undefined)).toEqual({ art: 'optional-leer' });
  });

  it('ein Block: leer, wenn nichts eingetragen ist und keine Vorgabe etwas sagt — sonst ohne Auskunft', () => {
    expect(sammlungsStand(feld('ausloeser'), undefined)).toEqual({ art: 'optional-leer' });
    expect(sammlungsStand(feld('ausloeser'), { wendungen: [], chip: '' })).toEqual({ art: 'optional-leer' });
    expect(sammlungsStand(feld('ausloeser'), { wendungen: ['hallo'] })).toBeNull();
    // die Vorgabe „5“ gilt, auch wenn nichts gespeichert ist — das ist nicht „nichts“
    expect(sammlungsStand(feld('grenzen'), undefined)).toBeNull();
  });

  it('ein einzelnes Feld hat keinen Stand; ein Wert falscher Form auch nicht', () => {
    expect(sammlungsStand(feld('name'), '')).toBeNull();
    expect(sammlungsStand(feld('voraussetzungen'), 'kaputt')).toBeNull();
    expect(sammlungsStand(feld('titel'), ['kaputt'])).toBeNull();
  });
});
