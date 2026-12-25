import { describe, expect, it } from 'vitest';

import { ChatApiClient } from '../stream/chat-api';
import { ChatMessage } from '../grouping/message-types';
import { ShellHost, buildControllerContexts } from './shell-contexts';

/**
 * Charakterisierung des Controller-Context-Factory (8-4S-d1). Pinnt, dass die
 * 4 Contexts ihre deferred Arrows an den `ShellHost` durchreichen — vor allem
 * die LIVE-Bindung von `sessionId`/`api` in beide `sendMessage`-Varianten
 * (das Kern-Contract der Seams: der Turn liest sessionId frisch, nicht beim
 * Bau eingefroren). Kein TestBed nötig — reiner Fake-Host.
 */

interface Rec { post: any[][]; transcribe: any[][]; synthesize: any[][]; [k: string]: any[][]; }

function fakeHost(): {
  host: ShellHost; calls: Rec; setSid: (s: string) => void; setSprache: (s: string) => void;
} {
  const calls: Rec = { post: [], transcribe: [], synthesize: [] };
  const rec = (k: string) => (...args: any[]) => { (calls[k] ??= []).push(args); return undefined; };
  const api = {
    post: (...a: any[]) => { calls.post.push(a); return Promise.resolve({ content: 'ok' }); },
    transcribe: (...a: any[]) => { calls.transcribe.push(a); return Promise.resolve('txt'); },
    synthesize: (...a: any[]) => { calls.synthesize.push(a); return Promise.resolve(new Blob()); },
    themenbaumZweig: (...a: any[]) => { (calls['zweig'] ??= []).push(a); return Promise.resolve({ collection: [] }); },
  } as unknown as ChatApiClient;
  let sid = 'sess-1';
  let sprache = 'de';
  const msgs: ChatMessage[] = [{ id: 'm', sender: 'bot', content: 'x', timestamp: new Date() }];
  const host: ShellHost = {
    api: () => api,
    sessionId: () => sid,
    pageContext: () => ({ node_id: 'n1' }),
    isLoading: () => false,
    setLoading: rec('setLoading'),
    ungefragt: rec('ungefragt'),
    messages: () => msgs,
    updateMessages: rec('updateMessages'),
    fragenSchliessen: () => () => undefined,
    anmeldungAuswerten: rec('anmeldungAuswerten'),
    addBotMessage: (...a: any[]) => { calls['addBotMessage'] = (calls['addBotMessage'] || []); calls['addBotMessage'].push(a); return 'bot-id'; },
    removeMessage: rec('removeMessage'),
    setScrollTarget: rec('setScrollTarget'),
    setLatestDebug: rec('setLatestDebug'),
    dispatchPageAction: rec('dispatchPageAction'),
    messagesContainer: () => undefined,
    emitGuideSuggestion: () => 'true',
    emitRoutingDebug: () => false,
    emitGuideSuggestionOutput: rec('emitGuideSuggestionOutput'),
    emitRoutingDebugOutput: rec('emitRoutingDebugOutput'),
    runInZone: (fn: any) => fn(),
    onTranscript: rec('onTranscript'),
    t: (key: string) => `${sprache}:${key}`,
  };
  return {
    host, calls,
    setSid: (s) => { sid = s; },
    setSprache: (s) => { sprache = s; },
  };
}

describe('buildControllerContexts', () => {
  it('contextGreeting.sendMessage bindet LIVE sessionId+api (post), pageContext liest host', () => {
    const { host, calls, setSid } = fakeHost();
    const { contextGreeting } = buildControllerContexts(host);

    contextGreeting.sendMessage('hallo', { page_event: 'context_open' });
    expect(calls.post[0]).toEqual(['sess-1', 'hallo', { page_event: 'context_open' }]);

    // deferred: nach sessionId-Wechsel nutzt derselbe Context die neue ID.
    setSid('sess-2');
    contextGreeting.sendMessage('zwei', undefined);
    expect(calls.post[1]).toEqual(['sess-2', 'zwei', undefined]);

    expect(contextGreeting.pageContext()).toEqual({ node_id: 'n1' });
  });

  it('contextGreeting Reducer/Setter delegieren an host', () => {
    const { host, calls } = fakeHost();
    const { contextGreeting } = buildControllerContexts(host);
    contextGreeting.setLoading(true);
    contextGreeting.setScrollTarget('sid');
    contextGreeting.removeMessage('r');
    expect(calls['setLoading'][0]).toEqual([true, undefined]);
    expect(calls['setScrollTarget'][0]).toEqual(['sid']);
    expect(calls['removeMessage'][0]).toEqual(['r']);
  });

  it('Tour-Rückbau (Plan 2026-12-11): es gibt keinen Tour-Kontext mehr', () => {
    const { host } = fakeHost();
    expect(Object.keys(buildControllerContexts(host)).sort())
      .toEqual(['collectionActions', 'contextGreeting', 'hostEvents', 'speech']);
  });

  it('drittes Review, Regel A/B: die Angabe „Chip“ reicht NUR der Kontext-Gruß durch', () => {
    // Karten-Aktionen laden wie ein Zug der Person: selbst wer die Angabe am Typ
    // vorbei mitgäbe, käme damit nicht bei der Shell an. (Der Seiten-Ping teilt den Kontext des
    // Grußes; ihm verbietet sie der Typ `SeitenPingContext` — `seiten-ping.spec.ts`.)
    const { host, calls } = fakeHost();
    const { contextGreeting, collectionActions } = buildControllerContexts(host);
    const mitAngabe = (c: { setLoading: (v: boolean) => void }) =>
      (c.setLoading as (v: boolean, chip?: boolean) => void)(true, true);
    contextGreeting.setLoading(true, true);
    contextGreeting.setLoading(false, true);
    mitAngabe(collectionActions);
    expect(calls['setLoading']).toEqual([[true, true], [false, true], [true]]);
  });

  it('drittes Review, Regel C: „ungefragt“ melden Gruß (samt Seiten-Ping) und Karten-Aktionen an die Shell', () => {
    const { host, calls } = fakeHost();
    const { contextGreeting, collectionActions } = buildControllerContexts(host);
    for (const c of [contextGreeting, collectionActions]) c.ungefragt();
    expect(calls['ungefragt']).toHaveLength(2);
  });

  it('contextGreeting nutzt dieselbe sendMessage-Seam (post) + keine addUserMessage', () => {
    const { host, calls } = fakeHost();
    const { contextGreeting } = buildControllerContexts(host);
    contextGreeting.sendMessage('[context-open]', { page_event: 'context_open' });
    expect(calls.post[0]).toEqual(['sess-1', '[context-open]', { page_event: 'context_open' }]);
    expect((contextGreeting as any).addUserMessage).toBeUndefined();
  });

  it('collectionActions.sendMessage reicht action+actionParams durch (5-arg post)', () => {
    const { host, calls } = fakeHost();
    const { collectionActions } = buildControllerContexts(host);
    collectionActions.sendMessage('Inhalte', undefined, 'browse_collection', { collection_id: 'c1' });
    expect(calls.post[0]).toEqual(['sess-1', 'Inhalte', undefined, 'browse_collection', { collection_id: 'c1' }]);
  });

  it('collectionActions.ladeZweig geht mit der LIVE-Sitzung an die API (U1-h)', async () => {
    const { host, calls, setSid } = fakeHost();
    const { collectionActions } = buildControllerContexts(host);
    setSid('sess-2');
    await expect(collectionActions.ladeZweig('bbbb-2222')).resolves.toEqual({ collection: [] });
    expect(calls['zweig']).toEqual([['sess-2', 'bbbb-2222', undefined]]);
  });

  it('collectionActions.messages/updateMessages/messagesContainer/dispatchPageAction delegieren', () => {
    const { host, calls } = fakeHost();
    const { collectionActions } = buildControllerContexts(host);
    expect(collectionActions.messages()[0].id).toBe('m');
    const updater = (m: ChatMessage[]) => m;
    collectionActions.updateMessages(updater);
    expect(calls['updateMessages'][0]).toEqual([updater]);
    expect(collectionActions.messagesContainer()).toBeUndefined();
    collectionActions.dispatchPageAction({ action: 'canvas', payload: 1 });
    expect(calls['dispatchPageAction'][0]).toEqual([{ action: 'canvas', payload: 1 }]);
  });

  it('speech.transcribe/synthesize gehen an host.api(); addBotMessage(single) + runInZone delegieren', () => {
    const { host, calls } = fakeHost();
    const { speech } = buildControllerContexts(host);
    const blob = new Blob(['a']);
    speech.transcribe(blob);
    expect(calls.transcribe[0]).toEqual([blob]);
    const sig = new AbortController().signal;
    speech.synthesize('text', sig);
    expect(calls.synthesize[0]).toEqual(['text', sig]);
    speech.addBotMessage('err');
    expect(calls['addBotMessage'][0]).toEqual(['err']);
    expect(speech.runInZone(() => 42)).toBe(42);
  });

  it('hostEvents liest LIVE emit-Flags + emittet über host-Outputs', () => {
    const { host, calls } = fakeHost();
    const { hostEvents } = buildControllerContexts(host);
    expect(hostEvents.emitGuideSuggestion()).toBe('true');
    expect(hostEvents.emitRoutingDebug()).toBe(false);
    const gp = { url: 'u', title: 't', node_id: '', node_type: '', query: 'q', alternatives: [] };
    hostEvents.emitGuideSuggestionOutput(gp);
    expect(calls['emitGuideSuggestionOutput'][0]).toEqual([gp]);
  });

  it('speech/collectionActions bekommen `t` LIVE vom Host (C1-b4)', () => {
    const { host, setSprache } = fakeHost();
    const { speech, collectionActions } = buildControllerContexts(host);
    expect(speech.t('error.transcription')).toBe('de:error.transcription');

    // Deferred wie `sessionId`: nach einem Sprachwechsel liefern DIESELBEN
    // Contexts den neuen Text — sie halten keine eingefrorene Funktion.
    setSprache('en');
    expect(speech.t('error.transcription')).toBe('en:error.transcription');
    expect(collectionActions.t('error.browseCollection')).toBe('en:error.browseCollection');
  });
});
