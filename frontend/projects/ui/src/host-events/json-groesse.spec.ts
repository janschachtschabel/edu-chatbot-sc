import { describe, expect, it } from 'vitest';

import { jsonBytes, STRUKTUR_HOECHSTENS_BYTES, strukturFristMs } from './json-groesse';

describe('json-groesse (TV-8, Review 2, MINOR 5)', () => {
  it('misst wie Python json.dumps(ensure_ascii=False) in UTF-8-Bytes', () => {
    // python -c "import json;print(len(json.dumps({'a':[1,'ä',{'b':None}],'c':'x','leer':{},'l':[]},ensure_ascii=False).encode()))" → 60
    expect(jsonBytes({ a: [1, 'ä', { b: null }], c: 'x', leer: {}, l: [], weg: undefined })).toBe(60);
    expect(jsonBytes('😀')).toBe(6);
  });

  it('die Frist wächst mit der Größe und ist gedeckelt', () => {
    expect(strukturFristMs(0)).toBe(20_000);
    expect(strukturFristMs(1)).toBe(30_000);
    expect(strukturFristMs(250_000)).toBe(30_000);
    expect(strukturFristMs(250_001)).toBe(40_000);
    expect(strukturFristMs(STRUKTUR_HOECHSTENS_BYTES)).toBe(60_000);
    expect(strukturFristMs(10 * STRUKTUR_HOECHSTENS_BYTES)).toBe(60_000);
  });
});
