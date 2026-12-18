import { describe, expect, it } from 'vitest';

import { ausserhalbVonCode } from './code-bereiche';

const MARK = (s: string): string => s.replace(/X/g, 'Y');

describe('ausserhalbVonCode (Plan 2026-12-17, Teil B, Nach-Review MINOR-A)', () => {
  it('paart Rückstriche nicht über eine Absatzgrenze', () => {
    expect(ausserhalbVonCode('Ein ` Zeichen.\n\nX\n\nNoch ` eins.', MARK))
      .toBe('Ein ` Zeichen.\n\nY\n\nNoch ` eins.');
  });

  it('zählt einen maskierten Rückstrich nicht als Öffner', () => {
    expect(ausserhalbVonCode('\\`a X `b`', MARK)).toBe('\\`a Y `b`');
  });

  it('schließt einen Zaun auch mit CRLF', () => {
    expect(ausserhalbVonCode('```\r\nX\r\n```\r\nX', MARK)).toBe('```\nX\n```\nY');
  });

  it('lässt echten Code weiter unberührt', () => {
    expect(ausserhalbVonCode('a `X` b\n\n````\n```X\n````\nX', MARK))
      .toBe('a `X` b\n\n````\n```X\n````\nY');
  });
});
