// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ContextGreetingController } from '../controllers/context-greeting.controller';
import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { LifecycleContext, ShellLifecycle, shouldSendContextPing } from './lifecycle';

/**
 * Shell-Lifecycle (8-4S-e4): die Orchestrierung aus ALT `ngOnInit`/`showGreeting`/
 * `restart`/`resetSession`/`updateContext`/`onSpaContextChange` (+ Resume-/
 * Kontext-Ping-Sequenzierung) hinter einem `LifecycleContext`. Die Bausteine
 * (session-boot/scroll-follow/history-restore/Controller) sind einzeln gepinnt;
 * hier zählt die Verdrahtung: Boot-Verzweigung (Resume vs. Begrüßung), Input-
 * Overrides, Storage-Seiteneffekte, Ping-Gates.
 */

const VALID_SID = 'bb-12345678-1234-4123-8123-123456789abc';
const KEY = 'boerdi_session_id';

interface Rec {
  speech: boolean[]; parsedPC: Record<string, any>[]; sessionIds: string[];
  viaBsid: boolean[]; messages: unknown[]; latestDebug: unknown[]; bots: unknown[][]; scroll: number;
  loading: boolean[]; hintergrund: number;
}

function makeCtx(overrides: Partial<LifecycleContext> = {}): {
  ctx: LifecycleContext; rec: Rec; cg: any; api: any;
} {
  const rec: Rec = {
    speech: [], parsedPC: [], sessionIds: [], viaBsid: [], messages: [], latestDebug: [], bots: [], scroll: 0,
    loading: [], hintergrund: 0,
  };
  let pc: Record<string, any> = {};
  let sid = '';
  const cg = { resetForNewPage: vi.fn(), sendContextPing: vi.fn(async () => {}) };
  const api = { setBaseUrl: vi.fn(), getSpeechEnabled: vi.fn(async () => true), loadHistory: vi.fn(async () => []) };
  const ctx: LifecycleContext = {
    api: () => api as never,
    apiUrl: () => '', pageContextInput: () => '', persistSession: () => false,
    sessionKey: () => KEY, sessionCookieDomain: () => '', sessionCookieMaxAge: () => 2592000,
    greeting: () => '', startReplies: () => [], showWelcome: () => true,
    sessionId: () => sid, setSessionId: (id) => { sid = id; rec.sessionIds.push(id); },
    resumedViaBsid: () => false, setResumedViaBsid: (v) => { rec.viaBsid.push(v); },
    parsedPageContext: () => pc, setParsedPageContext: (c) => { pc = c; rec.parsedPC.push(c); },
    hasUserMessages: () => false,
    setSpeechEnabled: (v) => { rec.speech.push(v); },
    setMessages: (m) => { rec.messages.push(m); },
    updateMessages: () => { /* Restore-QR-Strip separat gepinnt */ },
    addUserMessage: () => { /* nur im Restore relevant */ },
    addBotMessage: (...a: unknown[]) => { rec.bots.push(a); return 'id'; },
    setLatestDebug: (d) => { rec.latestDebug.push(d); },
    isLoading: () => false,
    setLoading: (...a: boolean[]) => { rec.loading.push(a[0]); if (a[1]) rec.hintergrund++; },
    contextGreeting: cg as unknown as ContextGreetingController,
    scrollToLatest: () => { rec.scroll++; },
    t: createTranslator(DE, DE),
    ...overrides,
  };
  return { ctx, rec, cg, api };
}

describe('ShellLifecycle (8-4S-e4)', () => {
  beforeEach(() => {
    localStorage.clear();
    history.replaceState({}, '', '/');
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('init: apiUrl→setBaseUrl, Speech-Probe, pageContext-Parse, frische Session, Nicht-Resume → Begrüßung', async () => {
    const { ctx, rec, api } = makeCtx({
      apiUrl: () => 'https://api.example',
      pageContextInput: () => '{"page_kind":"home"}',
    });
    new ShellLifecycle(ctx).init();
    await Promise.resolve(); await Promise.resolve();
    expect(api.setBaseUrl).toHaveBeenCalledWith('https://api.example');
    expect(rec.parsedPC[0]).toEqual({ page_kind: 'home' });
    expect(rec.sessionIds[0]).toMatch(/^bb-/);
    expect(api.loadHistory).not.toHaveBeenCalled();
    expect(rec.bots.length).toBe(1);
    expect(rec.speech).toEqual([true]);
  });

  it('init: kaputter pageContext-String → { raw }', () => {
    const { ctx, rec } = makeCtx({ pageContextInput: () => '{kaputt' });
    new ShellLifecycle(ctx).init();
    expect(rec.parsedPC[0]).toEqual({ raw: '{kaputt' });
  });

  it('init: persist + gespeicherte Session → Resume-Pfad (loadHistory statt direkter Begrüßung)', async () => {
    localStorage.setItem(KEY, VALID_SID);
    const { ctx, api } = makeCtx({ persistSession: () => true });
    new ShellLifecycle(ctx).init();
    await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
    expect(api.loadHistory).toHaveBeenCalledWith(VALID_SID, 20);
  });

  it('WF-5 (Review M1): ein neues Gespräch beim Laden nimmt den Merker sofort', () => {
    // persist-session=false: jede Seite beginnt neu, eine Serverantwort mit Stand kommt nie
    localStorage.setItem('boerdi_ablauf_seite', '1');
    const { ctx } = makeCtx({ persistSession: () => false });
    new ShellLifecycle(ctx).init();
    expect(localStorage.getItem('boerdi_ablauf_seite')).toBeNull();
  });

  it('WF-5 (Review M1): nach dem Verlauf ruft das Lifecycle `verlaufGeklaert` — vor dem Seiten-Ping', async () => {
    localStorage.setItem(KEY, VALID_SID);
    const reihe: string[] = [];
    const verlaufGeklaert = vi.fn(() => { reihe.push('geklaert'); });
    const seitenPing = vi.fn(async () => { reihe.push('ping'); return false; });
    const { ctx } = makeCtx({ persistSession: () => true, verlaufGeklaert, seitenPing });
    new ShellLifecycle(ctx).init();
    await vi.waitFor(() => expect(seitenPing).toHaveBeenCalled());
    expect(reihe).toEqual(['geklaert', 'ping']);
  });

  it('AS-7b: nach dem Verlauf zuerst der Seiten-Ping — erscheint seine Antwort, entfällt der Kontext-Gruß', async () => {
    const seite = JSON.stringify({ page_kind: 'collection', collection_id: '9e7ae956-e9df-430f-bace-f3db4b910013' });
    for (const [gezeigt, gruss] of [[true, 0], [false, 1]] as const) {
      localStorage.setItem(KEY, VALID_SID);
      const seitenPing = vi.fn(async () => gezeigt);
      const { ctx, api, cg } = makeCtx({ persistSession: () => true, pageContextInput: () => seite, seitenPing });
      api.loadHistory.mockResolvedValue([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
      new ShellLifecycle(ctx).init();
      await vi.waitFor(() => expect(seitenPing).toHaveBeenCalledTimes(1));
      await new Promise((r) => setTimeout(r, 0));
      expect(cg.sendContextPing).toHaveBeenCalledTimes(gruss);
    }
  });

  it('AS-7b, Review Befund 4: nach einer SPA-Navigation pingt eine wartende Führung neu — statt des Grußes', () => {
    const seitenPing = vi.fn(async () => false);
    const { ctx, cg } = makeCtx({ seitenPing, seitenPingWartet: () => true });
    new ShellLifecycle(ctx).onSpaContextChange({ page_kind: 'collection', collection_id: 'x' });
    expect(seitenPing).toHaveBeenCalledWith(true);
    expect(cg.sendContextPing).not.toHaveBeenCalled();
  });

  it('AS-7b, Review Befund 4: trifft der Ping auf einen laufenden Zug, holt das Ende des Ladens ihn nach', async () => {
    let laedt = true;
    const seitenPing = vi.fn(async () => false);
    const { ctx } = makeCtx({ seitenPing, seitenPingWartet: () => true, isLoading: () => laedt });
    const lc = new ShellLifecycle(ctx);
    lc.onSpaContextChange({});
    expect(seitenPing).not.toHaveBeenCalled();
    laedt = false;
    lc.loadingEnded();
    await Promise.resolve();
    expect(seitenPing).toHaveBeenCalledTimes(1);
    // Review PR #51 (Widget, Befund 3): der nachgeholte Ping meldet weiter die neue Seite
    expect(seitenPing).toHaveBeenCalledWith(true);
  });

  it('Browser-Abnahme AS-7, L-3: wartet eine Führung auf eine andere Seite, kommt kein Kontext-Gruß', async () => {
    const seite = JSON.stringify({ page_kind: 'collection', collection_id: '9e7ae956-e9df-430f-bace-f3db4b910013' });
    localStorage.setItem(KEY, VALID_SID);
    const seitenPing = vi.fn(async () => false);   // Seite passt nicht — leere Antwort
    const { ctx, api, cg } = makeCtx({ persistSession: () => true, pageContextInput: () => seite, seitenPing,
                                       seitenPingWartet: () => true });
    api.loadHistory.mockResolvedValue([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
    new ShellLifecycle(ctx).init();
    await vi.waitFor(() => expect(seitenPing).toHaveBeenCalledTimes(1));
    await new Promise((r) => setTimeout(r, 0));
    expect(cg.sendContextPing).not.toHaveBeenCalled();
  });

  it('showGreeting: greeting/startReplies-Inputs überschreiben die Defaults', () => {
    const { ctx, rec } = makeCtx({ greeting: () => 'Moin', startReplies: () => ['A'] });
    new ShellLifecycle(ctx).showGreeting();
    expect(rec.bots[0]).toEqual(['Moin', false, undefined, ['A']]);
  });

  it('showGreeting: leere Inputs → Default-Text (Boerdi) + 4 Default-Replies', () => {
    const { ctx, rec } = makeCtx();
    new ShellLifecycle(ctx).showGreeting();
    expect(String(rec.bots[0][0])).toContain('Boerdi');
    expect((rec.bots[0][3] as string[]).length).toBe(4);
  });

  // ── `show-welcome="false"` — der leere Chat (Nutzer-Entscheid 2026-08-14) ──
  // Eine Einbettung, die den Chat selbst anmoderiert (Browser-Plugin,
  // edu-sharing-Seite), will keine zweite Begrüßung obendrauf. Der Schalter
  // betrifft NUR diese statische Startnachricht — die Kontext-Begrüßung des
  // Backends hat ihren eigenen Weg und bleibt unberührt.

  it('showWelcome=false: showGreeting schweigt — kein leerer Platzhalter', () => {
    const { ctx, rec } = makeCtx({ showWelcome: () => false, greeting: () => 'Moin' });
    new ShellLifecycle(ctx).showGreeting();
    expect(rec.bots.length).toBe(0);
  });

  it('showWelcome=false: auch restart und resetSession bleiben stumm', () => {
    // Sonst wäre der Chat nur beim ERSTEN Laden leer und ab dem ersten
    // Neustart wieder begrüßt — ein Zustand, den niemand erklären kann.
    const { ctx, rec } = makeCtx({ showWelcome: () => false });
    const lc = new ShellLifecycle(ctx);
    lc.restart();
    lc.resetSession();
    expect(rec.bots.length).toBe(0);
    expect(rec.messages).toEqual([[], []]);   // geleert wird trotzdem
  });

  // Paket K2a: „Gespräch fortsetzen“ wechselt auf die Kennung eines anderen Gesprächs.
  it('wechseln: übernimmt die Kennung, leert und lädt deren Verlauf', async () => {
    const { ctx, rec, api } = makeCtx({ persistSession: () => true });
    const lc = new ShellLifecycle(ctx);
    expect(await lc.wechseln(VALID_SID)).toBe(true);
    expect(rec.sessionIds).toEqual([VALID_SID]);
    expect(rec.messages).toEqual([[]]);
    // Review K2a, Befund 4: das Laden hält, bis der Verlauf da ist.
    expect(rec.loading).toEqual([true, false]);
    // Zweites F0-Review 3: kein Hintergrund-Zug — der Verlauf, der kommt, ist ungesehen; ein Chip
    // wird währenddessen nicht vorgemerkt (die Shell sperrt die Chips).
    expect(rec.hintergrund).toBe(0);
    expect(api.loadHistory).toHaveBeenCalledWith(VALID_SID, 20);
    expect(localStorage.getItem(KEY)).toBe(VALID_SID);
  });

  it('wechseln: ohne persist-session bleibt die Kennung nur im Speicher', async () => {
    const { ctx, rec } = makeCtx({ persistSession: () => false });
    expect(await new ShellLifecycle(ctx).wechseln(VALID_SID)).toBe(true);
    expect(rec.sessionIds).toEqual([VALID_SID]);
    expect(localStorage.getItem(KEY)).toBeNull();
  });

  it('wechseln: eine unbrauchbare Kennung ändert nichts', async () => {
    const { ctx, rec, api } = makeCtx();
    expect(await new ShellLifecycle(ctx).wechseln('evil-tracking-id')).toBe(false);
    expect(rec.sessionIds).toEqual([]);
    expect(api.loadHistory).not.toHaveBeenCalled();
  });

  it('restart und resetSession geben das Laden frei (Befundliste §1.4)', () => {
    // Ein Neustart mitten im Zug: der alte Zug verwirft sein Ergebnis selbst
    // (`send-message.ts`). Ohne die Freigabe bliebe die Eingabe bis zu dessen
    // Ende gesperrt. Mit `showWelcome=false`, weil `resetSession` dann früh
    // zurückkehrt — die Freigabe muss davor stehen.
    const { ctx, rec } = makeCtx({ showWelcome: () => false });
    const lc = new ShellLifecycle(ctx);
    lc.restart();
    lc.resetSession();
    expect(rec.loading).toEqual([false, false]);
  });

  it('WF-5: ein neues Gespräch nimmt den Merker „Ablauf wartet auf eine Seite“', () => {
    // Sonst öffnete sich das Widget auf jeder Seite, bis eine Serverantwort kommt.
    const { ctx } = makeCtx({ showWelcome: () => false });
    const lc = new ShellLifecycle(ctx);
    localStorage.setItem('boerdi_ablauf_seite', '1');
    lc.restart();
    expect(localStorage.getItem('boerdi_ablauf_seite')).toBeNull();
    localStorage.setItem('boerdi_ablauf_seite', '1');
    lc.resetSession();
    expect(localStorage.getItem('boerdi_ablauf_seite')).toBeNull();
  });

  it('showWelcome=false hält den Erstaufruf leer, ohne den Kontext-Ping zu unterdrücken', async () => {
    const { ctx, rec, cg } = makeCtx({
      showWelcome: () => false,
      pageContextInput: () => ({ page_kind: 'collection', collection_id: 'abc' }),
    });
    cg.sendContextPing.mockResolvedValue(false);   // Ping antwortet leer
    new ShellLifecycle(ctx).init();
    await Promise.resolve(); await Promise.resolve();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
    expect(rec.bots.length).toBe(0);
  });

  it('restart: neue Session persistiert (persist), Messages/Debug geleert, Begrüßung', () => {
    const { ctx, rec } = makeCtx({ persistSession: () => true });
    new ShellLifecycle(ctx).restart();
    expect(rec.sessionIds[0]).toMatch(/^bb-/);
    expect(localStorage.getItem(KEY)).toBe(rec.sessionIds[0]);
    expect(rec.messages[0]).toEqual([]);
    expect(rec.latestDebug[0]).toBeNull();
    expect(rec.bots.length).toBe(1);
  });

  // Paket 19, Audit 2026-10-31 H-4: `persist-session="false"` (Schulrechner) heißt,
  // die Kennung bleibt nirgends liegen — auch nicht nach „Neues Gespräch“. Sonst las
  // die nächste Person sie aus dem localStorage und rief den Verlauf ab.
  it('restart ohne persist: neue ID, aber nichts im localStorage oder Cookie (H-4)', () => {
    const { ctx, rec } = makeCtx({ sessionCookieDomain: () => 'localhost' });
    const cookie = vi.spyOn(Document.prototype, 'cookie', 'set');
    new ShellLifecycle(ctx).restart();
    expect(rec.sessionIds[0]).toMatch(/^bb-/);
    expect(localStorage.getItem(KEY)).toBeNull();
    expect(cookie.mock.calls.some(([c]) => String(c).includes(rec.sessionIds[0]))).toBe(false);
  });

  it('resetSession ohne persist: alte Kennung und Eulen-Merker weg, neue nicht abgelegt (H-4)', () => {
    localStorage.setItem(KEY, VALID_SID);
    localStorage.setItem('boerdi_owl_hint_session', VALID_SID);
    const { ctx, rec } = makeCtx();
    new ShellLifecycle(ctx).resetSession();
    expect(rec.sessionIds[0]).toMatch(/^bb-/);
    expect(localStorage.getItem(KEY)).toBeNull();
    expect(localStorage.getItem('boerdi_owl_hint_session')).toBeNull();
  });

  it('resetSession: localStorage geräumt + neu geschrieben (persist), Reset-Begrüßung', () => {
    localStorage.setItem(KEY, 'old-value');
    localStorage.setItem('boerdi_owl_hint_session', 'alt');
    const { ctx, rec } = makeCtx({ persistSession: () => 'true' });
    new ShellLifecycle(ctx).resetSession();
    expect(rec.sessionIds[0]).toMatch(/^bb-/);
    expect(localStorage.getItem(KEY)).toBe(rec.sessionIds[0]);
    expect(localStorage.getItem('boerdi_owl_hint_session')).toBeNull();
    expect(rec.messages[0]).toEqual([]);
    expect(rec.bots[0][0]).toBe('Hallo! Wie kann ich dir helfen?');
  });

  it('die Rückfall-Begrüßungen und die vier Einstiegs-Chips kommen aus dem Übersetzer (C1-b4)', () => {
    const en = createTranslator({
      'greeting.default': 'Hi, glad you are here!',
      'greeting.reset': 'Hello! How can I help?',
      'greeting.reply.aiAge': 'How do I bring my content into the AI age?',
      'greeting.reply.search': 'I am looking for content on a topic.',
      'greeting.reply.tour': 'Guide me through the website.',
      'greeting.reply.about': 'What is WissenLebtOnline?',
    }, DE);
    const { ctx, rec } = makeCtx({ t: en });
    const lc = new ShellLifecycle(ctx);

    lc.showGreeting();
    expect(rec.bots[0][0]).toBe('Hi, glad you are here!');
    expect(rec.bots[0][3]).toEqual([
      'How do I bring my content into the AI age?',
      'I am looking for content on a topic.',
      '__action__|Guide me through the website.|ablauf_starten|{"ablauf":"fuehrung","chip":true}',
      'What is WissenLebtOnline?',
    ]);

    lc.resetSession();
    expect(rec.bots[1][0]).toBe('Hello! How can I help?');
  });

  it('updateContext: merged in den bestehenden Seitenkontext', () => {
    const { ctx, rec } = makeCtx();
    const lc = new ShellLifecycle(ctx);
    lc.updateContext({ a: 1 });
    lc.updateContext({ b: 2 });
    expect(rec.parsedPC[rec.parsedPC.length - 1]).toEqual({ a: 1, b: 2 });
  });

  it('onSpaContextChange: ersetzt Kontext, resetForNewPage, adressierbar → Kontext-Ping', () => {
    vi.useFakeTimers();
    const { ctx, cg, rec } = makeCtx();
    new ShellLifecycle(ctx).onSpaContextChange({ collection_id: 'c1' });
    expect(rec.parsedPC[0]).toEqual({ collection_id: 'c1' });
    expect(cg.resetForNewPage).toHaveBeenCalled();
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalled();
  });

  it('onSpaContextChange: jungfraeulicher Chat → Ping als context_open_initial (EK7)', () => {
    // Live-Befund Prüftisch 2026-08-21: der Repo-Rahmen reicht den Kontext
    // erst NACH dem Mount per replaceContext herein. Der Ping lief als
    // context_open, und das Backend wertet das bei leerer History als
    // verirrten Ping — bewusste Stille. Ein absichtlicher Laufzeit-Kontext
    // auf einem Chat ohne Nutzer-Nachricht ist aber der ERSTLADE-Fall.
    vi.useFakeTimers();
    const { ctx, cg } = makeCtx({ hasUserMessages: () => false });
    new ShellLifecycle(ctx).onSpaContextChange({ node_id: 'n-1' });
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
  });

  it('onSpaContextChange: laufende Unterhaltung → Ping als context_open', () => {
    vi.useFakeTimers();
    const { ctx, cg } = makeCtx({ hasUserMessages: () => true });
    new ShellLifecycle(ctx).onSpaContextChange({ node_id: 'n-1' });
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open');
  });

  it('onSpaContextChange: nicht adressierbar → kein Ping', () => {
    vi.useFakeTimers();
    const { ctx, cg } = makeCtx();
    // `subject` (Fachportal) wird erkannt, bleibt aber bewusst stumm — der
    // eindeutige Fall für „nicht adressierbar".
    new ShellLifecycle(ctx).onSpaContextChange({ page_kind: 'subject' });
    vi.runAllTimers();
    expect(cg.sendContextPing).not.toHaveBeenCalled();
  });
});

// ── Aufgabe 8: welche Seiten überhaupt einen Ping wert sind ─────────────────
// Wichtig und nicht offensichtlich: `home`/`external` setzt der Erkenner NIE —
// die entscheidet das Backend am Hostnamen. Eine Widget-Liste, die einfach die
// begrüßbaren Backend-Arten spiegelte, pingte auf einer fremden Seite also nie
// und liesse das Backend gar nicht erst zu Wort kommen. Die Bedingung hier
// lautet deshalb „könnte begrüßbar sein", nicht „ist begrüßbar".

describe('shouldSendContextPing', () => {
  it('Sammlung, Inhalt, Themenseite — wie bisher', () => {
    expect(shouldSendContextPing({ page_kind: 'collection' })).toBe(true);
    expect(shouldSendContextPing({ page_kind: 'content' })).toBe(true);
    expect(shouldSendContextPing({ page_kind: 'topic' })).toBe(true);
    expect(shouldSendContextPing({ collection_id: 'c1' })).toBe(true);
    expect(shouldSendContextPing({ node_id: 'n1' })).toBe(true);
  });

  it('Suche nur mit Begriff — ohne bleibt das Backend ohnehin stumm', () => {
    expect(shouldSendContextPing({ page_kind: 'search', search_query: 'Optik' })).toBe(true);
    expect(shouldSendContextPing({ page_kind: 'search' })).toBe(false);
  });

  it('nicht eingeordnete Seite mit Hostnamen — hier entscheidet das Backend', () => {
    expect(shouldSendContextPing({ page_kind: 'other', page_host: 'beispiel.org' })).toBe(true);
    expect(shouldSendContextPing({ page_host: 'wirlernenonline.de' })).toBe(true);
  });

  it('ohne Hostnamen kann das Backend nichts entscheiden → kein Ping', () => {
    expect(shouldSendContextPing({ page_kind: 'other' })).toBe(false);
    expect(shouldSendContextPing({})).toBe(false);
  });

  it('Fachportal bleibt bewusst draussen', () => {
    expect(shouldSendContextPing({ page_kind: 'subject', page_host: 'wirlernenonline.de' })).toBe(false);
  });
});

// ── Aufgabe 9: genau EINE Nachricht beim ersten Laden ───────────────────────
// Ansatz C aus dem Plan: die Begrüßung wird zurückgestellt, bis der Ping
// antwortet. Hat er Inhalt, IST er die Begrüßung; sonst kommt die normale.
// Verworfen wurden (A) die Begrüßung bei erkannter Seite zu unterdrücken —
// fällt der Ping aus, gäbe es GAR KEINE — und (B) sie zu zeigen und danach zu
// ersetzen: sichtbares Flackern und kurz eine falsche Zeile im Verlauf.

describe('ShellLifecycle: Begrüßung beim ersten Laden', () => {
  beforeEach(() => {
    localStorage.clear();
    history.replaceState({}, '', '/');
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  async function boot(overrides: Partial<LifecycleContext> = {}) {
    const made = makeCtx(overrides);
    new ShellLifecycle(made.ctx).init();
    for (let i = 0; i < 5; i++) await Promise.resolve();
    return made;
  }

  it('erkannte Seite + Ping mit Inhalt ⇒ genau eine Nachricht, und zwar die Kontextmeldung', async () => {
    const { ctx, rec, cg } = makeCtx({ pageContextInput: () => '{"page_kind":"collection"}' });
    // `true` heisst: der Regler hat die Kontextmeldung selbst gerendert.
    cg.sendContextPing.mockResolvedValue(true);
    new ShellLifecycle(ctx).init();
    for (let i = 0; i < 5; i++) await Promise.resolve();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
    expect(rec.bots.length).toBe(0);  // KEINE zusätzliche Standard-Begrüßung
  });

  it('Ping ohne Inhalt ⇒ die normale Begrüßung', async () => {
    const { rec } = await boot({ pageContextInput: () => '{"page_kind":"collection"}' });
    expect(rec.bots.length).toBe(1);
  });

  it('Ping-Fehler ⇒ die normale Begrüßung (nie gar keine)', async () => {
    const { ctx, rec } = makeCtx({ pageContextInput: () => '{"page_kind":"collection"}' });
    (ctx.contextGreeting as any).sendContextPing = vi.fn(async () => { throw new Error('offline'); });
    new ShellLifecycle(ctx).init();
    for (let i = 0; i < 5; i++) await Promise.resolve();
    expect(rec.bots.length).toBe(1);
  });

  it('nicht erkannte Seite ⇒ die normale Begrüßung, ohne Ping', async () => {
    const { rec, cg } = await boot();
    expect(cg.sendContextPing).not.toHaveBeenCalled();
    expect(rec.bots.length).toBe(1);
  });

  it('Übergabe per ?bsid= ⇒ normale Begrüßung, kein Kontext-Gruß', async () => {
    const made = makeCtx({ pageContextInput: () => '{"page_kind":"collection"}', resumedViaBsid: () => true });
    new ShellLifecycle(made.ctx).init();
    for (let i = 0; i < 5; i++) await Promise.resolve();
    expect(made.cg.sendContextPing).not.toHaveBeenCalled();
    expect(made.rec.bots.length).toBe(1);
  });
});

// ── Paket 19, Audit 2026-10-31 M-14 + N-32: Neustart während des Ladens ────
// Ein Vorgang gehört der Sitzung, in der er begann (`sitzungsWache`). Der
// Wiederherstellungs- und der Erstgruß-Weg hatten keine: ein langsamer Verlauf
// landete nach „Neustart“ im frischen Gespräch, ein später Kontext-Ping ergab
// eine zweite Begrüßung.
describe('ShellLifecycle — Neustart während Wiederherstellung und Erstgruß', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); localStorage.clear(); });

  function aufgeschoben<T>() {
    let loesen!: (v: T) => void;
    const p = new Promise<T>((r) => { loesen = r; });
    return { p, loesen };
  }

  it('Verlauf kommt nach dem Neustart an → nicht eingefügt, kein Ping (M-14)', async () => {
    localStorage.setItem(KEY, VALID_SID);
    const verlauf = aufgeschoben<unknown[]>();
    const users: string[] = [];
    const made = makeCtx({
      persistSession: () => true,
      parsedPageContext: () => ({ collection_id: 'c1' }),
      addUserMessage: (c) => { users.push(c); },
    });
    made.api.loadHistory.mockImplementation(() => verlauf.p);
    const lc = new ShellLifecycle(made.ctx);
    lc.init();
    lc.restart();                                  // neue Sitzung, eigene Begrüßung
    const botsNachNeustart = made.rec.bots.length;
    vi.useFakeTimers();
    verlauf.loesen([{ role: 'user', content: 'Alte Frage' }, { role: 'assistant', content: 'Alt' }]);
    for (let i = 0; i < 6; i++) await Promise.resolve();
    vi.runAllTimers();
    expect(users).toEqual([]);
    expect(made.rec.bots.length).toBe(botsNachNeustart);
    expect(made.cg.sendContextPing).not.toHaveBeenCalled();
  });

  it('Kontext-Ping antwortet nach dem Neustart leer → keine zweite Begrüßung (N-32)', async () => {
    const ping = aufgeschoben<boolean>();
    const made = makeCtx({ pageContextInput: () => '{"page_kind":"collection"}' });
    made.cg.sendContextPing.mockImplementation(() => ping.p);
    const lc = new ShellLifecycle(made.ctx);
    lc.init();
    await Promise.resolve();
    expect(made.cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
    lc.restart();
    expect(made.rec.bots.length).toBe(1);          // die Begrüßung des Neustarts
    ping.loesen(false);
    for (let i = 0; i < 5; i++) await Promise.resolve();
    expect(made.rec.bots.length).toBe(1);
  });
});

// ── Übergabe per ?bsid=: kein Kontext-Gruß ─────────────────────────────────
// Bis zum Tour-Rückbau (Plan 2026-12-11) übernahm der Tour-Tick einen per `?bsid=`
// übernommenen Aufruf; der Kontext-Gruß blieb deshalb aus. Die Regel bleibt ohne Tick:
// die Person kommt mitten aus dem Gespräch, ein Gruß der neuen Seite wäre Rauschen.
describe('ShellLifecycle — Übergabe per ?bsid= und Neugruß', () => {
  afterEach(() => { vi.useRealTimers(); localStorage.clear(); history.replaceState({}, '', '/'); });

  it('Resume per ?bsid=: Verlauf geladen, weder Tick noch Kontext-Ping', async () => {
    vi.useFakeTimers();
    history.replaceState({}, '', `/?bsid=${VALID_SID}`);
    let viaBsid = false;
    const made = makeCtx({
      persistSession: () => true,
      parsedPageContext: () => ({ collection_id: 'c1', page_host: 'wirlernenonline.de' }),
      resumedViaBsid: () => viaBsid,
      setResumedViaBsid: (v) => { viaBsid = v; },
    });
    made.api.loadHistory.mockResolvedValue([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
    new ShellLifecycle(made.ctx).init();
    await vi.runAllTimersAsync();
    expect(viaBsid).toBe(true);
    expect(made.api.loadHistory).toHaveBeenCalledWith(VALID_SID, 20);
    expect(made.cg.sendContextPing).not.toHaveBeenCalled();
  });

  // Review Tour-Rückbau: kommt die Person per ?bsid= auf die nächste Seite einer wartenden
  // Führung, meldet der Seiten-Ping die Ankunft — genau einmal, und ein Kontext-Gruß kommt nie
  // dazu, gleich ob die Führung die Seite zeigt (true) oder nicht (false).
  for (const gezeigt of [true, false]) {
    it(`Resume per ?bsid= mit wartender Führung: ein Seiten-Ping, kein Kontext-Gruß (${gezeigt})`, async () => {
      vi.useFakeTimers();
      history.replaceState({}, '', `/?bsid=${VALID_SID}`);
      let viaBsid = false;
      const seitenPing = vi.fn(async () => gezeigt);
      const made = makeCtx({
        persistSession: () => true,
        parsedPageContext: () => ({ collection_id: 'c1', page_host: 'wirlernenonline.de' }),
        resumedViaBsid: () => viaBsid,
        setResumedViaBsid: (v) => { viaBsid = v; },
        seitenPing,
        seitenPingWartet: () => true,
      });
      made.api.loadHistory.mockResolvedValue([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
      new ShellLifecycle(made.ctx).init();
      await vi.runAllTimersAsync();
      expect(viaBsid).toBe(true);
      expect(seitenPing).toHaveBeenCalledTimes(1);
      expect(made.cg.sendContextPing).not.toHaveBeenCalled();
    });
  }

  it('Resume ohne ?bsid= (Gegenprobe): der Kontext-Gruß kommt', async () => {
    vi.useFakeTimers();
    localStorage.setItem(KEY, VALID_SID);
    const made = makeCtx({
      persistSession: () => true,
      parsedPageContext: () => ({ collection_id: 'c1' }),
    });
    made.api.loadHistory.mockResolvedValue([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
    new ShellLifecycle(made.ctx).init();
    await vi.runAllTimersAsync();
    expect(made.cg.sendContextPing).toHaveBeenCalled();
  });

  // Paket 7, T2 (Nutzer-Entscheid 2026-10-09: „bei Sprachwechsel passenden
  // Seitengruß“): das Backend merkt sich je Seite die zuletzt begrüßte Sprache —
  // in der neuen ist die Seite für es neu. Dieselben Tore wie nach einer
  // SPA-Navigation.
  it('regreetForLocale: Ping-Gate zurück, Gruß neu anfragen (ohne Frage: Erstlade-Fall)', () => {
    vi.useFakeTimers();
    const { ctx, cg } = makeCtx({ parsedPageContext: () => ({ collection_id: 'c1' }) });
    new ShellLifecycle(ctx).regreetForLocale();
    expect(cg.resetForNewPage).toHaveBeenCalled();
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
  });

  it('regreetForLocale: laufende Unterhaltung → Ping als context_open', () => {
    vi.useFakeTimers();
    const { ctx, cg } = makeCtx({
      parsedPageContext: () => ({ collection_id: 'c1' }), hasUserMessages: () => true });
    new ShellLifecycle(ctx).regreetForLocale();
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open');
  });

  it('regreetForLocale: nicht adressierbare Seite → kein Ping', () => {
    vi.useFakeTimers();
    const fachportal = makeCtx({ parsedPageContext: () => ({ page_kind: 'subject' }) });
    new ShellLifecycle(fachportal.ctx).regreetForLocale();
    vi.runAllTimers();
    expect(fachportal.cg.sendContextPing).not.toHaveBeenCalled();
  });

  // Review Paket 7, C-5: am `isLoading`-Tor des Pings fiel der Neugruß still weg —
  // während eines Zuges, der Nachfrage im Verlauf oder des Erstlade-Pings.
  it('regreetForLocale während eines Zuges → nach dem Laden nachgeholt', () => {
    vi.useFakeTimers();
    let laedt = true;
    const { ctx, cg } = makeCtx({
      parsedPageContext: () => ({ collection_id: 'c1' }), isLoading: () => laedt });
    const lc = new ShellLifecycle(ctx);
    lc.regreetForLocale();
    vi.runAllTimers();
    expect(cg.sendContextPing).not.toHaveBeenCalled();
    laedt = false;
    lc.loadingEnded();
    vi.runAllTimers();
    expect(cg.resetForNewPage).toHaveBeenCalledOnce();
    expect(cg.sendContextPing).toHaveBeenCalledWith('context_open_initial');
    lc.loadingEnded();                     // nur einmal
    vi.runAllTimers();
    expect(cg.sendContextPing).toHaveBeenCalledOnce();
  });

  it('ein Neustart verwirft den zurückgestellten Neugruß', () => {
    vi.useFakeTimers();
    let laedt = true;
    const { ctx, cg } = makeCtx({
      parsedPageContext: () => ({ collection_id: 'c1' }), isLoading: () => laedt });
    const lc = new ShellLifecycle(ctx);
    lc.regreetForLocale();
    lc.restart();                          // gibt das Laden frei und begrüßt selbst
    laedt = false;
    lc.loadingEnded();
    vi.runAllTimers();
    expect(cg.sendContextPing).not.toHaveBeenCalled();
  });
});
