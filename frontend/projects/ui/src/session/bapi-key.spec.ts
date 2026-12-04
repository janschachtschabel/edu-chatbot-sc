// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';

import { bapiKeyHeaders, forgetAllBapiKeysForTest, holdBapiKey } from './bapi-key';

const BAPI = 'https://b-api.example/api/v1/proxy/boerdi-chat';

afterEach(() => forgetAllBapiKeysForTest());

describe('holdBapiKey / bapiKeyHeaders (Paket BA-4, Frontend-Schlüssel der b-api)', () => {
  it('ohne Schlüssel keine Kopfzeile — Verhalten wie ohne b-api', () => {
    expect(bapiKeyHeaders(`${BAPI}/api/chat`)).toEqual({});
  });

  it('mit Schlüssel geht er als Bearer an Aufrufe unter seiner API-Basis', () => {
    holdBapiKey('  frontend-key_123  ', `${BAPI}/`);
    expect(bapiKeyHeaders(`${BAPI}/api/chat/stream`)).toEqual({ Authorization: 'Bearer frontend-key_123' });
    expect(bapiKeyHeaders(`${BAPI}/api/config/guide-mode`)).toEqual({ Authorization: 'Bearer frontend-key_123' });
  });

  it('nie an einen anderen Host oder einen Nachbarpfad (Review BA-4, MINOR 1)', () => {
    holdBapiKey('k1', BAPI);
    expect(bapiKeyHeaders('https://mcp.example/auth/ticket')).toEqual({});
    expect(bapiKeyHeaders('https://b-api.example/api/v1/proxy/boerdi-chat-anders/api/chat')).toEqual({});
    expect(bapiKeyHeaders('https://b-api.example.evil/api/v1/proxy/boerdi-chat/api/chat')).toEqual({});
  });

  it('zwei Widgets: jeder Schlüssel nur an seine Basis, ein Widget ohne Schlüssel bekommt keinen', () => {
    holdBapiKey('kA', BAPI);
    holdBapiKey('', 'https://direkt.example');
    expect(bapiKeyHeaders(`${BAPI}/api/chat`)).toEqual({ Authorization: 'Bearer kA' });
    expect(bapiKeyHeaders('https://direkt.example/api/chat')).toEqual({});
  });

  it('ohne api-url gilt der Schlüssel nur für relative Pfade derselben Herkunft', () => {
    holdBapiKey('k1', '');
    expect(bapiKeyHeaders('/api/chat')).toEqual({ Authorization: 'Bearer k1' });
    expect(bapiKeyHeaders('//fremd.example/api/chat')).toEqual({});
    expect(bapiKeyHeaders('https://fremd.example/api/chat')).toEqual({});
  });

  it('lehnt Werte mit Leer- oder Steuerzeichen ab (kein kaputter Kopf, kein Kopfzeilen-Schmuggel)', () => {
    expect(holdBapiKey('ein schlüssel', BAPI)).toBe(false);
    expect(holdBapiKey('a\r\nX-Evil: 1', BAPI)).toBe(false);
    expect(holdBapiKey('x'.repeat(513), BAPI)).toBe(false);
    expect(bapiKeyHeaders(`${BAPI}/api/chat`)).toEqual({});
  });

  it('ein leerer Wert nimmt den Schlüssel wieder weg', () => {
    holdBapiKey('k1', BAPI);
    holdBapiKey('', BAPI);
    expect(bapiKeyHeaders(`${BAPI}/api/chat`)).toEqual({});
  });

  it('legt nichts in den Web-Speicher', () => {
    sessionStorage.clear();
    localStorage.clear();
    holdBapiKey('k1', BAPI);
    expect(sessionStorage.length + localStorage.length).toBe(0);
  });
});
