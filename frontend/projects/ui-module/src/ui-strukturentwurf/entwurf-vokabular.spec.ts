import { describe, expect, it } from 'vitest';

import { kennt, nurBekannte } from './entwurf-vokabular';

const POLYTECHNIK = 'http://w3id.org/openeduhub/vocabs/discipline/020';

describe('Review TE, MINOR 7: wie das Backend', () => {
  it('Hochschulfächer gelten als bekannt, fremde URIs nicht', () => {
    expect(kennt('fach', 'https://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0/')).toBe(true);
    expect(kennt('stufe', 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0')).toBe(false);
    expect(kennt('fach', 'http://example.org/fremd')).toBe(false);
  });

  it('Nutzer 15.12. (TV-5): nur Werte aus der Vokabular-Kopie — nie Freitext oder fremde URIs', () => {
    expect(nurBekannte('fach', ['Polytechnik', 'http://example.org/fremd', `${POLYTECHNIK}/`, POLYTECHNIK, 3]))
      .toEqual([POLYTECHNIK]);
    expect(nurBekannte('rolle', ['Lehrer'])).toEqual([]);
  });
});
