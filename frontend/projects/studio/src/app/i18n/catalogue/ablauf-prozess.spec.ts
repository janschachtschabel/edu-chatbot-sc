import { describe, expect, it } from 'vitest';

import { AREA_SCHEMAS } from '../../schema-form/area-schemas.fixture';
import { artFeld } from '../../schema-form/entry-art';
import { rootField } from '../../schema-form/schema-to-fields';
import { ABLAUF_PROZESS } from './ablauf-prozess';

/**
 * Paket D (Plan 2026-11-20): „Neu“ fragt bei Schritten zuerst die Art — je Art ein Satz dazu, in
 * beiden Sprachen. Kommt eine Art im Modell dazu, scheitert dieser Wächter, statt dass sie in der
 * Auswahl ohne Erklärung stünde.
 */
describe('ablauf-prozess — ein Satz je Art eines Schritts', () => {
  const art = artFeld(rootField(AREA_SCHEMAS['06-ablaeufe']).children!.find((c) => c.key === 'schritte')!.item)!;

  it('jede Art des Modells hat ihren Satz, Deutsch und Englisch', () => {
    expect(art.choiceKey).toBe('feld.Schritt.typ');
    const fehlend: string[] = [];
    for (const wert of art.choices ?? []) {
      for (const sprache of ['de', 'en'] as const) {
        if (!ABLAUF_PROZESS[sprache][`artWahl.${art.choiceKey}.${wert}`]?.trim()) fehlend.push(`${sprache} ${wert}`);
      }
    }
    expect(fehlend).toEqual([]);
  });

  it('kein Satz für eine Art, die es nicht mehr gibt', () => {
    const bekannt = new Set((art.choices ?? []).map((wert) => `artWahl.${art.choiceKey}.${wert}`));
    const verwaist = Object.keys(ABLAUF_PROZESS.de).filter((k) => k.startsWith('artWahl.') && !bekannt.has(k));
    expect(verwaist).toEqual([]);
  });
});
