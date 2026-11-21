import { describe, expect, it } from 'vitest';

import { FEST_ALS_AUSWAHL_BIS, festArt, istFremd } from './katalog-auswahl';

const eintrag = (value: string) => ({ value, label: value, area: '' });

/**
 * Review Studio, Befund 3 (Plan 2026-11-20): „nicht geladen“ und „geladen, aber leer“ sahen gleich
 * aus — ohne freigegebenen Kestra-Flow war das Feld „Flow“ still ein Freitextfeld.
 */
describe('festArt', () => {
  it('nicht geladen (`null`): das Feld bleibt Freitext — ein gescheiterter Abruf weist nichts als fremd aus', () => {
    expect(festArt({ catalogFest: true }, null)).toBeNull();
    expect(istFremd(null, [], 'x')).toBe(false);
  });

  it('geladen, aber leer: `leer` — keine Auswahl möglich, und ein gespeicherter Wert ist fremd', () => {
    expect(festArt({ catalogFest: true }, [])).toBe('leer');
    expect(istFremd('leer', [], 'wlo/alt')).toBe(true);
    expect(istFremd('leer', [], '')).toBe(false);
  });

  it('mit Einträgen: Auswahl, über der Schwelle das Filterfeld; ein offener Katalog nie', () => {
    expect(festArt({ catalogFest: true }, [eintrag('a')])).toBe('auswahl');
    const viele = Array.from({ length: FEST_ALS_AUSWAHL_BIS + 1 }, (_, i) => eintrag(`e${i}`));
    expect(festArt({ catalogFest: true }, viele)).toBe('vorschlag');
    expect(festArt({}, [])).toBeNull();
    expect(festArt({}, [eintrag('a')])).toBeNull();
    expect(festArt(undefined, [eintrag('a')])).toBeNull();
  });
});
