import { describe, expect, it } from 'vitest';

import { kennt, uriFuer } from './entwurf-vokabular';

describe('Review TE, MINOR 7: wie das Backend', () => {
  it('Alternativlabels finden die URI, Hochschulfächer gelten als bekannt', () => {
    expect(uriFuer('fach', 'Polytechnik')).toBe('http://w3id.org/openeduhub/vocabs/discipline/020');
    expect(kennt('fach', 'https://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0/')).toBe(true);
    expect(kennt('stufe', 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0')).toBe(false);
    expect(kennt('fach', 'http://example.org/fremd')).toBe(false);
    expect(uriFuer('fach', 'ZEITGEMÄSSE BILDUNG')).toBe(uriFuer('fach', 'Zeitgemäße Bildung'));
  });
});
