import { describe, expect, it } from 'vitest';

import { assetBasis } from './asset-basis';

describe('assetBasis (BA-4, asset-url)', () => {
  it('ohne asset-url gilt api-url — wie bisher', () => {
    expect(assetBasis('', 'https://boerdi.example')).toBe('https://boerdi.example');
    expect(assetBasis('   ', 'https://boerdi.example')).toBe('https://boerdi.example');
  });

  it('mit asset-url gilt der direkte Host (OAuth-Rückkehrseite, Logo, Bündel)', () => {
    expect(assetBasis(' https://boerdi.example ', 'https://b-api.example/api/v1/proxy/boerdi-chat'))
      .toBe('https://boerdi.example');
  });
});
