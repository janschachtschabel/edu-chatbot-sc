// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import { forgetAllBapiKeysForTest, holdBapiKey } from '../session/bapi-key';
import { clearAccessBlock, writeAccessBlock } from '../session/mcp-access';
import { GuideBoot } from '../widget/guide-boot';
import { ChatApiClient } from './chat-api';
import { postChat, streamChat } from './stream-client';
import { xhrSenden } from './xhr-senden';

/**
 * Paket BA-4: der Frontend-Schlüssel der b-api reist an JEDEM Aufruf an die API-Basis mit
 * (`Authorization: Bearer …`) — und nur, wenn `api-key` gesetzt ist. Gepinnt wird, was auf dem Draht
 * landet; der Zugangsblock der Person bleibt daneben unverändert.
 */

const KEY = 'fk_test_123';
const BEARER = `Bearer ${KEY}`;

function aufzeichnendesFetch(gesehen: Record<string, string>[], antwort: () => Response): typeof fetch {
  return (async (_url: string, init?: RequestInit) => {
    gesehen.push({ ...((init?.headers ?? {}) as Record<string, string>) });
    return antwort();
  }) as unknown as typeof fetch;
}

const json = (wert: unknown) => () => new Response(JSON.stringify(wert), { status: 200 });

function sseFetch(gesehen: Record<string, string>[]): typeof fetch {
  return aufzeichnendesFetch(gesehen, () => {
    const body = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(new TextEncoder().encode('event: result\ndata: {"content":"ok"}\n\n'));
        c.close();
      },
    });
    return { ok: true, status: 200, body } as unknown as Response;
  });
}

class Xhr {
  static letzte: Xhr;
  kopf: Record<string, string> = {};
  status = 0;
  responseText = '';
  timeout = 0;
  upload = { onprogress: null as unknown };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  ontimeout: (() => void) | null = null;
  onabort: (() => void) | null = null;
  constructor() { Xhr.letzte = this; }
  open(): void { /* Adresse egal */ }
  setRequestHeader(name: string, wert: string): void { this.kopf[name] = wert; }
  send(): void { this.status = 200; this.responseText = '{}'; this.onload?.(); }
  abort(): void { this.onabort?.(); }
}

const BAPI_BASIS = 'https://b-api.example/api/v1/proxy/boerdi-chat';

/** Schlüssel für die gleiche Herkunft (relative Pfade der Tests) und die b-api-Basis. */
function halteSchluessel(): void {
  holdBapiKey(KEY, '');
  holdBapiKey(KEY, BAPI_BASIS);
}

afterEach(() => {
  forgetAllBapiKeysForTest();
  clearAccessBlock();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

describe('Frontend-Schlüssel der b-api auf dem Draht', () => {
  it('Strom: mit Schlüssel Bearer, Zugangsblock bleibt daneben', async () => {
    halteSchluessel();
    writeAccessBlock('wlo2.QUJD-_x=.aXY.Y3Q');
    const gesehen: Record<string, string>[] = [];
    await streamChat({ url: '/api/chat/stream', body: {}, onEvent: () => undefined, fetchImpl: sseFetch(gesehen) });
    expect(gesehen[0]['Authorization']).toBe(BEARER);
    expect(gesehen[0]['WLO-Access-Block']).toBe('wlo2.QUJD-_x=.aXY.Y3Q');
  });

  it('Strom: ohne Schlüssel keine Authorization (Verhalten wie heute)', async () => {
    const gesehen: Record<string, string>[] = [];
    await streamChat({ url: '/api/chat/stream', body: {}, onEvent: () => undefined, fetchImpl: sseFetch(gesehen) });
    expect(gesehen[0]).not.toHaveProperty('Authorization');
  });

  it('Rückfall-POST trägt den Schlüssel', async () => {
    halteSchluessel();
    const gesehen: Record<string, string>[] = [];
    await postChat({ url: '/api/chat', body: {}, fetchImpl: aufzeichnendesFetch(gesehen, json({ content: 'ok' })) });
    expect(gesehen[0]['Authorization']).toBe(BEARER);
  });

  it('XHR (Upload/Ablage) trägt den Schlüssel', async () => {
    halteSchluessel();
    await xhrSenden({
      url: 'https://b-api.example/api/v1/proxy/boerdi-chat/api/ui/dokumente',
      rumpf: { a: 1 }, fristMs: 1000,
      xhrFabrik: () => new Xhr() as unknown as XMLHttpRequest,
    });
    expect(Xhr.letzte.kopf['Authorization']).toBe(BEARER);
  });

  it('Verlauf und Sprache tragen den Schlüssel', async () => {
    halteSchluessel();
    const gesehen: Record<string, string>[] = [];
    const client = new ChatApiClient({ fetchImpl: aufzeichnendesFetch(gesehen, json([])) });
    await client.fetchHistory('bb-1', 10);
    await client.getSpeechEnabled();
    expect(gesehen.map((k) => k['Authorization'])).toEqual([BEARER, BEARER]);
  });

  it('Lotsen-Config (guide-mode) trägt den Schlüssel', async () => {
    halteSchluessel();
    const fetchStub = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) });
    vi.stubGlobal('fetch', fetchStub);
    await new GuideBoot({ apiUrl: () => 'https://b-api.example/api/v1/proxy/boerdi-chat', attrTrustedDomains: () => '' }).load();
    const init = fetchStub.mock.calls[0][1] as RequestInit;
    expect((init.headers as Record<string, string>)['Authorization']).toBe(BEARER);
  });

  it('Schlüssel einer anderen Basis geht nicht mit (zwei Widgets, Review BA-4)', async () => {
    holdBapiKey(KEY, 'https://anderes-widget.example');
    const gesehen: Record<string, string>[] = [];
    await postChat({ url: `${BAPI_BASIS}/api/chat`, body: {}, fetchImpl: aufzeichnendesFetch(gesehen, json({ content: 'ok' })) });
    expect(gesehen[0]).not.toHaveProperty('Authorization');
  });
});
