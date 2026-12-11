import { describe, expect, it } from 'vitest';

import { AREA_EDITOR } from './area-editor';

/**
 * Review Tour-Rückbau (Plan 2026-12-11): der Katalog `ablaeufe` (Backend
 * `config_choices._ablaeufe`) listet nur Abläufe mit einem Knopf-Auslöser
 * (`pruefung.KNOPF_ARTEN`: Knopf, KI schlägt vor, Seite) — auch ausgeschaltete. Ist er leer,
 * kann es also Abläufe geben; der Hinweis darf nicht „noch keiner angelegt“ behaupten.
 */
describe('katalog.leer.ablaeufe', () => {
  const de = AREA_EDITOR.de as Record<string, string>;
  const en = AREA_EDITOR.en as Record<string, string>;

  it('nennt die Knopf-Auslöser mit den Klartexten der Auswahl', () => {
    for (const teil of ['Knopf-Auslöser', 'Knopf', 'KI schlägt vor', 'Seite', 'Abläufe']) {
      expect(de['katalog.leer.ablaeufe']).toContain(teil);
    }
    for (const teil of ['button trigger', 'Button', 'AI suggests', 'Page', 'Workflows']) {
      expect(en['katalog.leer.ablaeufe']).toContain(teil);
    }
    expect(de['katalog.leer.ablaeufe']).not.toContain('Noch kein Ablauf angelegt');
    expect(en['katalog.leer.ablaeufe']).not.toContain('No workflow created yet');
  });
});
