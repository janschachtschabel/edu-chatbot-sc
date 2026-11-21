import { describe, expect, it } from 'vitest';

import { durchfallAenderungen } from './ablauf-durchfall';

/**
 * Review Studio, Befund 13 (Plan 2026-11-20): ein Schritt ohne „weiter“ fällt zum folgenden durch.
 * Verschieben, Einfügen und Entfernen ändern damit still, wohin ein Schritt führt — hier steht,
 * bei welchen.
 */
describe('durchfallAenderungen', () => {
  const a = { id: 'a', typ: 'nachricht' };
  const b = { id: 'b', typ: 'nachricht' };
  const c = { id: 'c', typ: 'nachricht', weiter: 'a' };
  const e = { id: 'e', typ: 'ende' };

  it('nach dem Tausch zweier Schritte: jeder, dessen durchfallender Weg sich ändert', () => {
    // a → b → c(→a) │ e   wird   b → a → c(→a) │ e
    expect(durchfallAenderungen([a, b, c, e], [b, a, c, e])).toEqual([
      { id: 'b', ziel: 'a' }, { id: 'a', ziel: 'c' }]);
  });

  it('ein Schritt mit ausdrücklichem „weiter“ ändert sich nie; ein neuer Schritt ist keine Änderung', () => {
    const neu = { id: '', typ: 'nachricht' };
    // hinter b eingefügt: b führt jetzt zum neuen (ohne Kennung), c bleibt bei a
    expect(durchfallAenderungen([a, b, c, e], [a, b, neu, c, e])).toEqual([{ id: 'b', ziel: '', neu: true }]);
  });

  it('wer ans Ende rückt, läuft aus (`endet`)', () => {
    expect(durchfallAenderungen([a, b, e], [a, e, b])).toEqual([
      { id: 'a', ziel: 'e' }, { id: 'b', ziel: '', endet: true }]);
  });

  it('ohne Änderung, bei falscher Form und bei doppelten Kennungen: nichts bzw. kein Fehler', () => {
    expect(durchfallAenderungen([a, b, e], [a, b, e])).toEqual([]);
    expect(durchfallAenderungen([7, null], ['x'])).toEqual([]);
    expect(() => durchfallAenderungen([a, a, b], [a, b, a])).not.toThrow();
  });
});
