import { describe, expect, it } from 'vitest';

import { einfuegeStelle, eingefuegt, verschoben } from './list-ops';

/** Review Studio, Befund 15: die Listen-Operationen der Objektliste — rein, ohne Angular. */
describe('list-ops', () => {
  it('verschoben tauscht mit dem Nachbarn, ohne die Eingabe zu ändern; über den Rand: unverändert', () => {
    const items = ['a', 'b', 'c'];
    expect(verschoben(items, 0, 1)).toEqual(['b', 'a', 'c']);
    expect(verschoben(items, 2, -1)).toEqual(['a', 'c', 'b']);
    expect(verschoben(items, 0, -1)).toBe(items);
    expect(verschoben(items, 2, 1)).toBe(items);
    expect(items).toEqual(['a', 'b', 'c']);
  });

  it('eingefuegt setzt an die Stelle, ohne die Eingabe zu ändern', () => {
    const items = ['a', 'b'];
    expect(eingefuegt(items, 1, 'x')).toEqual(['a', 'x', 'b']);
    expect(eingefuegt(items, 2, 'x')).toEqual(['a', 'b', 'x']);
    expect(items).toEqual(['a', 'b']);
  });

  it('einfuegeStelle: hinter dem offenen Eintrag, ohne einen (oder wenn nicht gewünscht) am Ende', () => {
    expect(einfuegeStelle(true, 1, 5)).toBe(2);
    expect(einfuegeStelle(true, -1, 5)).toBe(5);
    expect(einfuegeStelle(false, 1, 5)).toBe(5);
  });
});
