import { describe, expect, it } from 'vitest';

import { AREA_SCHEMAS } from './area-schemas.fixture';
import { artFeld } from './entry-art';
import { rootField, type SchemaField } from './schema-to-fields';

/**
 * Paket D (Plan 2026-11-20): das Feld, das die Art eines Listeneintrags bestimmt — eine Auswahl, an
 * der Geschwister per `x-nur-bei` hängen. Erkannt an der Form des Modells, nicht am Namen der Liste.
 */
const kind = (feld: SchemaField, key: string): SchemaField => feld.children!.find((c) => c.key === key)!;

describe('artFeld', () => {
  it('die Schritte eines Ablaufs: „typ“ mit seinen acht Werten', () => {
    const schritte = kind(rootField(AREA_SCHEMAS['06-ablaeufe']), 'schritte');
    const art = artFeld(schritte.item);
    expect(art?.key).toBe('typ');
    expect(art?.choices).toEqual([
      'nachricht', 'modul', 'werkzeug', 'verzweigung', 'agent', 'auftrag', 'seite', 'ende']);
  });

  it('unabhängig vom Namen: jede Auswahl, an der ein Geschwister hängt', () => {
    const feld = rootField({
      type: 'object',
      properties: {
        sorte: { type: 'string', 'x-choices': ['a', 'b'] },
        nur_a: { anyOf: [{ type: 'string' }, { type: 'null' }], 'x-nur-bei': { feld: 'sorte', werte: ['a'] } },
      },
    });
    expect(artFeld(feld)?.key).toBe('sorte');
  });

  it('keine Art: eine Auswahl ohne abhängige Geschwister, ein Textfeld, keine Gruppe', () => {
    const ohne = rootField({
      type: 'object',
      properties: { sorte: { type: 'string', 'x-choices': ['a', 'b'] }, name: { type: 'string' } },
    });
    expect(artFeld(ohne)).toBeNull();
    const text = rootField({
      type: 'object',
      properties: {
        sorte: { type: 'string' },
        nur_a: { anyOf: [{ type: 'string' }, { type: 'null' }], 'x-nur-bei': { feld: 'sorte', werte: ['a'] } },
      },
    });
    expect(artFeld(text)).toBeNull();
    expect(artFeld(undefined)).toBeNull();
    expect(artFeld(rootField({ type: 'string' }))).toBeNull();
  });
});
