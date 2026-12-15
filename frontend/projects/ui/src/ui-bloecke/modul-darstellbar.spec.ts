import { describe, expect, it } from 'vitest';

import type { UiBlock } from '@boerdi/ui-module';
import { MODUL_REGISTER } from '@boerdi/ui-module/register.generated';

import { blockDarstellbar } from './modul-darstellbar';

/**
 * Plan 2026-12-15, TV-5 (Nutzer 15.12.): alte Strukturentwürfe (`wlo.sammlungsstruktur@1`, Version 1)
 * verarbeitet das Modul nicht. Ein solcher Block aus einem alten Verlauf bringt das Widget nicht zum
 * Absturz: das Modul trägt Version 2, der Block zeigt nur seine Textfassung.
 */
describe('modul-darstellbar — alter Strukturentwurf im Verlauf', () => {
  const alt = {
    block_id: 'e0000001', modul: 'ui_strukturentwurf', version: 1, art: 'abfragen', status: 'beantwortet',
    daten: { titel: 'Optik', quelle: 'ki', knoten: [{ id: 'k1', titel: 'Licht' }] }, text: 'Entwurf „Optik“',
  } as unknown as UiBlock;

  it('ein Block der Version 1 zeigt die Textfassung, einer der Version 2 das Modul', () => {
    expect(MODUL_REGISTER['ui_strukturentwurf'].manifest.version).toBe(2);
    expect(blockDarstellbar(alt, MODUL_REGISTER)).toBe(false);
    const neu = { ...alt, version: 2, daten: { metadata: { title: 'Optik' }, collection: [{ key: 'k1', title: 'Licht' }] } };
    expect(blockDarstellbar(neu as UiBlock, MODUL_REGISTER)).toBe(true);
  });
});
