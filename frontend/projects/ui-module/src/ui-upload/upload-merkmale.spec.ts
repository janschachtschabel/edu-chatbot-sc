import { describe, expect, it } from 'vitest';

import { erfasse, type Quelle } from './upload-erfassen';
import { merkmale } from './upload-merkmale';
import { lokaleAuswahl } from './upload-orte';
import { alleIgnorieren } from './upload-rollen';
import { auswahl } from './upload-uebertragen';

const MB = 1024 * 1024;
const q = (relPfad: string, size = 100, type = ''): Quelle<string> => ({ relPfad, name: relPfad.split('/').pop()!, size, type, handle: relPfad });
const GRENZEN = { maxBytesDatei: MB, maxBytesAblage: 3 * MB };

/** 0 bild.png · 1 leer.pdf · 2 mittel.pdf (2 MB) · 3 programm.exe · 4 riesig.pdf (4 MB) · 5 text.pdf · 6 zu-gross.pdf (Erfassung) */
const e = erfasse([
  q('P/bild.png', 100, 'image/png'), q('P/leer.pdf', 0), q('P/mittel.pdf', 2 * MB), q('P/programm.exe'),
  q('P/riesig.pdf', 4 * MB), q('P/text.pdf'), q('P/zu-gross.pdf', 9 * MB),
], { maxDateien: 100, maxTiefe: 8, maxBytesDatei: 5 * MB });

describe('Merkmale je Datei (UK-E5)', () => {
  it('Chat: „nur der Name“ für nicht lesbare und zu große — so viele, wie der Sammelsatz nennt', () => {
    const m = merkmale(e, 'chat', GRENZEN);
    expect([...m]).toEqual([[0, 'nur_name'], [1, 'leer'], [2, 'nur_name'], [3, 'nur_name'], [4, 'nur_name'], [6, 'zu_gross']]);
    const l = lokaleAuswahl(e, GRENZEN);
    expect([...m.values()].filter((x) => x === 'nur_name')).toHaveLength(l.nichtLesbar + l.zuGross);
  });

  it('WLO: „nicht in WLO“ nach Art und Größe — so viele, wie der Sammelsatz nennt', () => {
    const m = merkmale(e, 'wlo', GRENZEN);
    const a = auswahl(e, GRENZEN.maxBytesAblage);
    expect(m.get(3)).toBe('nicht_in_wlo');
    expect(m.get(4)).toBe('nicht_in_wlo');
    expect(m.has(2)).toBe(false);
    expect([...m.values()].filter((x) => x === 'nicht_in_wlo')).toHaveLength(a.ohneArt + a.zuGross);
  });

  it('gehen nur die Namen, bleiben „leer“ und „zu groß“; nicht verwendete Dateien tragen keins', () => {
    expect([...merkmale(e, null, GRENZEN)]).toEqual([[1, 'leer'], [6, 'zu_gross']]);
    expect([...merkmale(alleIgnorieren(e, 'P', true), 'chat', GRENZEN)]).toEqual([[1, 'leer'], [6, 'zu_gross']]);
  });
});
