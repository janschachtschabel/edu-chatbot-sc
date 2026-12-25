import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ChatResponse } from '../grouping/message-types';
import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { ZUG_POST_FRIST_MS } from '../stream/stream-client';
import { CHIP_FRIST_MS, ChatShellComponent } from './chat-shell.component';

/**
 * Turn-Maschinerie der Chat-Shell (8-4S-d2a): das Wiring, mit dem die Shell den
 * `SendMessageContext` (8-4S-c) baut + die Erfolgs-Seiteneffekte (`onResult`)
 * verdrahtet. Gepinnt: sendMessage produziert User+Bot-Bubble über das LIVE
 * `_api` (mit `sessionId` gebunden), Stale-freier POST-Fallback, und onResult
 * setzt latestDebug + feuert das query-meta-Event + dispatcht die page_action.
 * NICHT erneut getestet: der runSendMessage-Lebenszyklus selbst (8-4S-c-Spec)
 * und die Context-Delegation (8-4S-d1-Spec).
 */

/** Start-Chip der Führung, wie ihn das Backend in `welcome.quick_replies` liefert (Tour-Rückbau). */
const FUEHRUNG_CHIP = '__action__|Zeig mir die Seite|ablauf_starten|{"ablauf":"fuehrung","chip":true}';

const RESP = {
  content: 'Antwort', session_id: 's1', debug: { pattern: 'M06' }, ui: { pattern: 'M06', intent: 'I03' },
  query_metas: [{ query: 'mathe', total_count: 3 }], page_action: { action: 'canvas', payload: { n: 1 } },
  cards: [], quick_replies: [],
} as unknown as ChatResponse;

function make(): ChatShellComponent {
  TestBed.configureTestingModule({
    imports: [ChatShellComponent],
    providers: [provideZonelessChangeDetection()],
  });
  return TestBed.createComponent(ChatShellComponent).componentInstance;
}

/** Fake-API, das stream/post aufzeichnet und RESP liefert. `streamRejects`
 *  erzwingt den POST-Fallback-Pfad. */
function fakeApi(opts: { streamRejects?: Error; resp?: ChatResponse } = {}) {
  const antwort = opts.resp ?? RESP;
  return {
    stream: vi.fn(async (_sid: string, _msg: string, onEvent: (e: any) => void) => {
      if (opts.streamRejects) throw opts.streamRejects;
      onEvent({ event: 'phase', data: { step: 'wlo_search' } });
      return antwort;
    }),
    post: vi.fn(async () => antwort),
    setResultSchema: vi.fn(),
    // Vom Lebenszyklus gerufen. Die meisten Tests hier rendern nie, ein
    // wartender Test schon — ohne diese Attrappen stürbe er an einem Fehler
    // aus `ngOnInit` statt an seiner eigenen Aussage.
    setUiLocale: vi.fn(),
    setUiModule: vi.fn(),
    setGuideEnv: vi.fn(),
    setBaseUrl: vi.fn(),
    getSpeechEnabled: vi.fn(async () => false),
    loadHistory: vi.fn(async () => []),
    warteAufAnmeldung: vi.fn(),
    abmelden: vi.fn(async () => true),
  };
}

describe('ChatShellComponent — Turn-Maschinerie (8-4S-d2a)', () => {
  afterEach(() => vi.restoreAllMocks());

  it('sendMessage: User+Bot-Bubble, _api.stream mit LIVE sessionId, isLoading am Ende false', async () => {
    const c = make();
    c.sessionId = 'sess-x';
    const api = fakeApi();
    (c as any)._api = api;

    await c.sendMessage('hallo');

    const msgs = c.messages();
    expect(msgs.map(m => [m.sender, m.content])).toEqual([['user', 'hallo'], ['bot', 'Antwort']]);
    expect(c.isLoading()).toBe(false);
    expect(api.stream.mock.calls[0][0]).toBe('sess-x'); // sessionId gebunden
    expect(api.stream.mock.calls[0][1]).toBe('hallo');
  });

  // ── Auftrag von außen (Nutzer-Entscheid 2026-08-14) ────────────────────
  // Ein Gastgeber (Browser-Plugin, Repo-Seite) soll den Chat auf ein Thema
  // starten können: „hier ist die Sammlung, hier der Seitentext, leg los".
  // Der Satz erscheint im Verlauf, aber als EIGENE Auftrags-Blase — er wurde
  // nicht von der Person gesagt, und ein untergeschobener Satz im Verlauf wäre
  // eine Behauptung über sie.

  it('startTask: Auftrags-Blase statt Nutzernachricht, Zug geht ab', async () => {
    const c = make();
    c.sessionId = 'sess-a';
    const api = fakeApi();
    (c as any)._api = api;

    await c.startTask('Bestimme das Schulfach dieser Seite.');

    const msgs = c.messages();
    // `sender` bleibt 'user': Grouping und Verlauf kennen zwei Seiten, eine
    // dritte einzuführen kostete jede Consumer-Regel. Die Markierung sagt,
    // WER den Satz beigesteuert hat.
    expect(msgs[0].sender).toBe('user');
    expect(msgs[0].fromHost).toBe(true);
    expect(msgs[0].content).toBe('Bestimme das Schulfach dieser Seite.');
    expect(api.stream.mock.calls[0][1]).toBe('Bestimme das Schulfach dieser Seite.');
    expect(msgs[1].sender).toBe('bot');
  });

  it('eine getippte Nachricht bleibt ohne die Auftrags-Markierung', async () => {
    const c = make();
    (c as any)._api = fakeApi();
    await c.sendMessage('hallo');
    expect(c.messages()[0].fromHost).toBeFalsy();
  });

  it('die Markierung gilt nur für den einen Zug', async () => {
    // Sonst trüge jede spätere Nutzereingabe das Etikett des Gastgebers.
    const c = make();
    (c as any)._api = fakeApi();
    await c.startTask('Auftrag');
    await c.sendMessage('und jetzt ich');
    expect(c.messages()[0].fromHost).toBe(true);
    expect(c.messages()[2].fromHost).toBeFalsy();
  });

  it('ein Auftrag während eines laufenden Zugs wartet und geht danach ab (Paket 10, H-2)', async () => {
    // Audit 2026-10-10, H-2: beim Erstaufruf läuft oft noch der Kontext-Ping —
    // `runSendMessage` kehrte am `isLoading`-Tor still zurück, der Auftrag der
    // Gastseite war weg, und ihr Promise wurde trotzdem erfüllt.
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
    const f = TestBed.createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    const c = f.componentInstance;
    const api = fakeApi();
    (c as any)._api = api;
    c.isLoading.set(true);                        // der Kontext-Ping läuft

    const erledigt = c.startTask('Leg mit dieser Sammlung los.');
    expect(api.stream).not.toHaveBeenCalled();

    c.isLoading.set(false);                       // der Ping ist fertig
    await erledigt;

    expect(api.stream).toHaveBeenCalledTimes(1);
    expect(api.stream.mock.calls[0][1]).toBe('Leg mit dieser Sammlung los.');
    expect(c.messages().find((m) => m.fromHost)?.content).toBe('Leg mit dieser Sammlung los.');
  });

  // ── FS-2 (Plan 2026-11-20, F0): ein Chip, gedrückt während ein Zug lädt ──────────
  // Beim Wiederkehrer ohne Verlauf steht die Begrüßung samt Chips, während der Kontext-Ping noch
  // unsichtbar lädt. Der damalige Tour-Start und `runSendMessage()` kehrten am `isLoading`-Tor still
  // um — der Klick war weg („der Tour-Chip klappt teilweise gar nicht“).
  //
  // Drittes Review („Warteschlange vereinfacht“) — die Regel in einem Satz je Buchstabe:
  //   A  vorgemerkt wird NUR, während der Kontext-Gruß lädt; gesendet nur, wenn er gelungen ist.
  //   B  der Seiten-Ping lädt wie ein Zug der Person: Chips gesperrt, Klick wirkungslos.
  //   C  nach jeder ungefragten Antwort bleiben die Standard-Chips eine Schonfrist lang gesperrt.
  // Vorher (erstes und zweites Review): vorgemerkt in jedem „Hintergrund-Zug“, gesendet nach einem
  // stillen Ping oder Tick, verworfen kurz vor einer gezeigten Antwort — drei Runden fanden je
  // einen Weg, auf dem der Chip doch etwas Ungesehenes beantwortete.

  function mitChips(): { c: ChatShellComponent; api: ReturnType<typeof fakeApi> } {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
    const f = TestBed.createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    f.componentRef.setInput('startReplies', [FUEHRUNG_CHIP]);
    const c = f.componentInstance;
    const api = fakeApi();
    (c as any)._api = api;
    return { c, api };
  }

  const LEER = { content: '', session_id: 's1', cards: [], quick_replies: [] } as unknown as ChatResponse;

  /** Ein echter Kontext-Ping — ohne Lade-Blase —, aufgehalten bis `fertig()`. */
  function pingLaeuft(c: ChatShellComponent, api: ReturnType<typeof fakeApi>): () => void {
    let fertig: () => void = () => undefined;
    api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(LEER); }));
    void (c as any)._contextGreeting.sendContextPing();
    expect(c.isLoading()).toBe(true);
    return () => fertig();
  }

  /** Ein Zug der Person (getippt), dessen Antwort noch aussteht — aufgehalten bis `fertig()`. */
  function zugLaeuft(c: ChatShellComponent, api: ReturnType<typeof fakeApi>, text: string): () => void {
    let fertig: () => void = () => undefined;
    api.stream.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(RESP); }));
    void c.sendMessage(text);
    expect(c.isLoading()).toBe(true);
    return () => fertig();
  }

  it('ein Chip während des Kontext-Pings wird vorgemerkt und geht danach EINMAL ab (FS-2)', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);

    c.onQuickReply('Was kannst du?');
    expect(api.stream).not.toHaveBeenCalled();
    expect(c.vorgemerkterChip()).toBe('Was kannst du?');   // sichtbar am Chip, nicht still weg
    expect(c.chipsGesperrt()).toBe(false);                 // hinter dem Gruß bleiben Chips wählbar

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
    expect(c.vorgemerkterChip()).toBeNull();
  });

  it('F0-Review 1: ein Chip während eines Zugs der Person wird NICHT vorgemerkt und nie gesendet', async () => {
    // Vorschau A zeigt „Ja, so ausführen“; die Person tippt eine Korrektur und drückt, während
    // Vorschau B rechnet, den alten Chip. Er darf nach der Antwort nicht als Zustimmung abgehen.
    const { c, api } = mitChips();
    const fertig = zugLaeuft(c, api, 'Nein, bitte mit anderem Titel');

    c.onQuickReply('Ja, so ausführen');
    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipsGesperrt()).toBe(true);                  // die Chip-Reihe zeigt es (`aria-disabled`)

    fertig();
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));           // ein vorgemerkter Zug ginge jetzt ab

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Nein, bitte mit anderem Titel']);
    expect(c.chipsGesperrt()).toBe(false);
  });

  it('F0-Review 1: auch nicht während eines Auftrags der Gastseite oder des Führungs-Starts', async () => {
    const { c, api } = mitChips();
    let fertig: () => void = () => undefined;
    api.stream.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(RESP); }));
    void c.startTask('Leg mit dieser Sammlung los.');
    c.onQuickReply('Was kannst du?');
    expect(c.vorgemerkterChip()).toBeNull();
    fertig();
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    // S1-Review 7: um die Antwort auf den Auftrag bat die Person nicht — Schonfrist (Regel C)
    expect(c.chipsGesperrt()).toBe(true);
    await vi.waitFor(() => expect(c.chipsGesperrt()).toBe(false), { timeout: 3000 });

    api.stream.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(RESP); }));
    c.startFuehrung();                                     // der Führungs-Start: ein Zug der Person
    expect(c.isLoading()).toBe(true);
    c.onQuickReply('Was kannst du?');
    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipsGesperrt()).toBe(true);
    fertig();
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Leg mit dieser Sammlung los.', 'Zeig mir die Seite']);
    expect((api.stream.mock.calls[1] as unknown[])[4]).toBe('ablauf_starten');
  });

  it('F0-Review 1: startet vor dem vorgemerkten Chip ein anderer Zug, verfällt der Chip', async () => {
    // Ein Auftrag der Gastseite wartete schon in der Reihe: nach dem Ping läuft ER. Ginge der Chip
    // nach dessen Antwort ab, gälte er wieder einer Antwort, die die Person nie sah.
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);
    const auftrag = c.startTask('Leg mit dieser Sammlung los.');   // wartet hinter dem Ping
    c.onQuickReply('Ja, so ausführen');
    expect(c.vorgemerkterChip()).toBe('Ja, so ausführen');

    fertig();
    await auftrag;
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Leg mit dieser Sammlung los.']);
    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipMeldung()).toBe(DE['chips.verworfen']);    // angesagt, nicht still
  });

  it('F0-Review 1: unbekanntes Laden gilt als Zug der Person — nichts wird vorgemerkt', () => {
    // Im Zweifel zu: nur der Kontext-Gruß sagt etwas dazu — jedes andere Laden sperrt die Chips.
    const { c } = mitChips();
    c.isLoading.set(true);

    c.onQuickReply('Was kannst du?');

    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipsGesperrt()).toBe(true);
  });

  it('der Führungs-Start während des Kontext-Pings startet die Führung danach (FS-2)', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);

    c.startFuehrung();                                     // wie ein Chip-Klick: vorgemerkt
    expect(c.vorgemerkterChip()).toBe(FUEHRUNG_CHIP);
    expect(api.stream).not.toHaveBeenCalled();

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));

    const aufruf = api.stream.mock.calls[0] as unknown as [string, string, unknown, unknown, string, any];
    expect(aufruf[1]).toBe('Zeig mir die Seite');
    expect(aufruf[4]).toBe('ablauf_starten');
    expect(aufruf[5]).toEqual({ ablauf: 'fuehrung', chip: true });
  });

  it('Review Tour-Rückbau: ein zweiter Eulen-Klick während der Vormerkung hebt sie nicht auf', async () => {
    // Der Umschalter (derselbe Chip noch einmal = aufheben) gilt nur dem sichtbaren Chip mit
    // `aria-pressed`. Die Eule zeigt keine Vormerkung — ihr zweiter Klick bestätigt nur.
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);
    c.startFuehrung();
    expect(c.vorgemerkterChip()).toBe(FUEHRUNG_CHIP);
    (c as any)._chipUm -= CHIP_FRIST_MS;                  // kein Doppelklick mehr
    c.startFuehrung();
    expect(c.vorgemerkterChip()).toBe(FUEHRUNG_CHIP);
    expect(c.chipMeldung()).not.toBe(DE['chips.verworfen']);

    // der sichtbare Chip schaltet weiterhin um
    c.onQuickReply(FUEHRUNG_CHIP);
    expect(c.vorgemerkterChip()).toBeNull();
    fertig();
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
  });

  const antwort = (felder: Partial<ChatResponse>) =>
    ({ content: '', session_id: 's1', cards: [], quick_replies: [], ...felder }) as unknown as ChatResponse;
  const VORSCHAU = antwort({ content: 'Vorschau B: Sammlung „Optik 7“ anlegen?', quick_replies: ['Ja, so ausführen'] });
  const seitenPing = (c: ChatShellComponent) => (c as any)._seitenPing.senden() as Promise<unknown>;
  const kontextGruss = (c: ChatShellComponent) => (c as any)._contextGreeting.sendContextPing() as Promise<unknown>;

  it('Regel B: während des Seiten-Pings sind die Chips gesperrt — ein Klick wird nie gesendet', async () => {
    // Die Umkehr gegenüber dem ersten und zweiten Review IST der Fix: der Zug führt einen
    // Ablauf weiter (Schreib-Vorschau mit offener Freigabe, neue Frage). Ein Chip,
    // der währenddessen gedrückt wird, gilt nie einer Antwort, die die Person nicht sah — weil er
    // gar nicht erst wartet. Egal wie der Zug ausgeht: still, mit Antwort, mit Fehler.
    const still = antwort({});
    for (const [starte, ausgang] of [
      [seitenPing, still], [seitenPing, VORSCHAU], [seitenPing, new Error('HTTP 500')],
    ] as const) {
      TestBed.resetTestingModule();
      const { c, api } = mitChips();
      let fertig: () => void = () => undefined;
      api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f, r) => {
        fertig = () => (ausgang instanceof Error ? r(ausgang) : f(ausgang));
      }));
      void starte(c);
      expect(c.isLoading()).toBe(true);
      expect(c.chipsGesperrt()).toBe(true);                    // die Chip-Reihe zeigt es (`aria-disabled`)

      c.onQuickReply('Ja, so ausführen');
      expect(c.vorgemerkterChip()).toBeNull();                 // nicht vorgemerkt
      expect((c as any)._wartendeAuftraege).toHaveLength(0);

      fertig();
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
      await new Promise((f) => setTimeout(f, 30));             // ein vorgemerkter Zug ginge jetzt ab

      expect(api.stream).not.toHaveBeenCalled();
      expect(api.post).toHaveBeenCalledTimes(1);               // nur der Ping selbst
      if (!(ausgang instanceof Error) && (ausgang.content || ausgang.quick_replies?.length)) {
        const gezeigt = c.messages().find((m) => m.content === ausgang.content && !m.isLoading);
        expect(gezeigt?.quickReplies).toEqual(ausgang.quick_replies);
      }
    }
  });

  it('Regel A: scheitert der Kontext-Gruß, wird der vorgemerkte Chip NICHT gesendet — angesagt', async () => {
    // HTTP 500, Frist, Netz: der Ausgang auf dem Server ist unbekannt. Vorher ging der Chip nach
    // jedem Ende des Pings ab.
    const { c, api } = mitChips();
    let scheitern: () => void = () => undefined;
    api.post.mockImplementationOnce(() => new Promise<ChatResponse>((_f, r) => {
      scheitern = () => r(new Error('HTTP 500'));
    }));
    void kontextGruss(c);
    c.onQuickReply('Was kannst du?');
    expect(c.vorgemerkterChip()).toBe('Was kannst du?');

    scheitern();
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));               // ein vorgemerkter Zug ginge jetzt ab

    expect(api.stream).not.toHaveBeenCalled();
    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipMeldung()).toBe(DE['chips.verworfen']);       // „Vormerkung aufgehoben“, nicht still
    expect((c as any)._wartendeAuftraege).toHaveLength(0);
    expect(c.chipsGesperrt()).toBe(false);                     // danach wieder wählbar
  });

  it('Regel A: der vorgemerkte Chip steht nicht in der Reihe der wartenden Aufträge — nur der Gruß löst ihn ein', async () => {
    // Vorher wartete er dort wie ein Auftrag der Gastseite und ging mit JEDEM Ladeende ab, das ihn
    // erreichte. Jetzt gibt es genau eine Stelle, die ihn sendet: das gelungene Ende des Grußes.
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);
    c.onQuickReply('Was kannst du?');
    expect(c.vorgemerkterChip()).toBe('Was kannst du?');
    expect((c as any)._wartendeAuftraege).toHaveLength(0);

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
  });

  it('Regel A: geht das Widget, während der Gruß lädt, wird der vorgemerkte Chip nicht mehr gesendet', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);
    c.onQuickReply('Was kannst du?');

    c.ngOnDestroy();
    expect(c.vorgemerkterChip()).toBeNull();
    fertig();
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream).not.toHaveBeenCalled();
  });

  it('Regel C: nach einer ungefragten Antwort bleiben die Chips eine Schonfrist lang gesperrt', async () => {
    // Befund des dritten Reviews: die Antwort eines Pings steht da, das Laden ist zu Ende — und
    // der Klick, der schon unterwegs war, landet im selben Augenblick auf einem Chip („Ja, so
    // ausführen“). Er gälte einer Vorschau, die niemand lesen konnte.
    const abholen = (c: ChatShellComponent) =>
      (c as any).modulTreffer.auftrag({ schritt: 'abholen', ablauf: 'lesen' }) as Promise<unknown>;
    for (const starte of [seitenPing, kontextGruss, abholen]) {
      TestBed.resetTestingModule();
      vi.useFakeTimers();
      try {
        const { c, api } = mitChips();
        api.post.mockResolvedValueOnce(VORSCHAU);
        await starte(c);
        expect(c.isLoading()).toBe(false);
        expect(c.messages().some((m) => m.content === VORSCHAU.content)).toBe(true);

        expect(c.chipsGesperrt()).toBe(true);                  // sichtbar: `aria-disabled`
        c.onQuickReply('Ja, so ausführen');                    // im selben Augenblick
        // S1-Review 9: die Frist zählt ab dem nächsten Bild — erst dann steht die Blase da
        vi.advanceTimersToNextFrame();
        vi.advanceTimersByTime(CHIP_FRIST_MS - 1);
        c.onQuickReply('Ja, so ausführen');                    // kurz vor dem Ende der Frist
        expect(c.isLoading()).toBe(false);
        expect(c.vorgemerkterChip()).toBeNull();
        expect(api.stream).not.toHaveBeenCalled();

        vi.advanceTimersByTime(1);
        expect(c.chipsGesperrt()).toBe(false);                 // jetzt gesehen: wieder wählbar
        c.onQuickReply('Ja, so ausführen');
        expect(c.isLoading()).toBe(true);                      // der Zug der Person beginnt
        expect(c.messages().some((m) => m.sender === 'user' && m.content === 'Ja, so ausführen')).toBe(true);
        vi.useRealTimers();
        await vi.waitFor(() => expect(c.isLoading()).toBe(false));
      } finally {
        vi.useRealTimers();
      }
    }
  });

  it('Regel C: still keine Schonfrist; in der Schonfrist wartet auch hinter dem Gruß nichts, der Anmelde-Chip geht', async () => {
    vi.useFakeTimers();
    try {
      const { c, api } = mitChips();
      api.post.mockResolvedValueOnce(antwort({}));
      await seitenPing(c);
      expect(c.chipsGesperrt()).toBe(false);                   // nichts gezeigt, nichts zu schonen

      api.post.mockResolvedValueOnce(VORSCHAU);
      (c as any)._seitenPing.zuruecksetzen();
      await seitenPing(c);
      expect(c.chipsGesperrt()).toBe(true);
      // In der Schonfrist wird auch hinter einem Kontext-Gruß nichts vorgemerkt …
      let fertig: () => void = () => undefined;
      api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(antwort({})); }));
      void kontextGruss(c);
      c.onQuickReply('Ja, so ausführen');
      expect(c.vorgemerkterChip()).toBeNull();
      // … der Anmelde-Chip sendet nichts und braucht den Klick selbst: er geht immer.
      const anmelden = vi.spyOn(c as any, '_signInAndRefresh').mockImplementation(() => undefined);
      c.onQuickReply('__auth__');
      expect(anmelden).toHaveBeenCalledTimes(1);
      fertig();
    } finally {
      vi.useRealTimers();
    }
  });

  it('Regel C: geht das Widget, läuft die Uhr der Schonfrist nicht nach', async () => {
    vi.useFakeTimers();
    try {
      const { c, api } = mitChips();
      api.post.mockResolvedValueOnce(VORSCHAU);
      await seitenPing(c);
      expect(c.chipsGesperrt()).toBe(true);
      const uhren = vi.getTimerCount();

      c.ngOnDestroy();
      expect(vi.getTimerCount()).toBe(uhren - 1);
    } finally {
      vi.useRealTimers();
    }
  });

  it('der Kontext-Gruß MIT Antwort: der vorgemerkte Chip geht danach ab (FS-2 bleibt)', async () => {
    // Der Ursprungsfall: die Begrüßung steht, der Gruß zur Seite kommt als zweite Blase — der
    // Chip der Begrüßung wird danach gesendet. (Ein sichtbarer Gruß lässt auf dem Server eine
    // offene Freigabe fallen; er öffnet nichts Neues.) Die Schonfrist nach seiner Antwort (Regel C)
    // gilt neuen Klicks, nicht dem Chip, der vorher gewählt wurde.
    const { c, api } = mitChips();
    let fertig: () => void = () => undefined;
    const gruss = { content: 'Du bist gerade in der Sammlung „Optik“.', session_id: 's1', cards: [],
      quick_replies: [] } as unknown as ChatResponse;
    api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(gruss); }));
    void (c as any)._contextGreeting.sendContextPing();

    c.onQuickReply('Was kannst du?');
    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
    expect(c.messages().some((m) => m.content === gruss.content)).toBe(true);
    expect(c.chipMeldung()).toBe(DE['chips.gesendet']);
  });

  it('der letzte Klick gilt: ein zweiter Chip ersetzt den vorgemerkten, es geht EIN Zug ab (FS-2)', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);

    c.onQuickReply('Was kannst du?');
    const erste = c.chipMeldung();
    c.onQuickReply('Zeig mir Mathe');
    expect(c.vorgemerkterChip()).toBe('Zeig mir Mathe');
    // Zweites F0-Review 4: die Ansage nennt den Chip — ein gleicher Text würde nicht noch einmal
    // vorgelesen, und wer zuhört, wüsste nicht, welcher Chip jetzt wartet.
    expect(c.chipMeldung()).toBe(`Zeig mir Mathe: ${DE['chips.vorgemerkt']}`);
    expect(c.chipMeldung()).not.toBe(erste);

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));

    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Zeig mir Mathe']);
  });

  it('ein Doppelklick auf einen Chip bleibt EIN Zug — der zweite Klick wird nicht vorgemerkt (FS-2)', async () => {
    // Der erste Klick startet den Zug (das Laden beginnt sofort); der zweite trifft schon auf den
    // Zug der Person und bleibt wirkungslos.
    const { c, api } = mitChips();

    c.onQuickReply('Was kannst du?');
    c.onQuickReply('Was kannst du?');
    expect(c.vorgemerkterChip()).toBeNull();

    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((fertig) => setTimeout(fertig, 30));     // ein vorgemerkter Zug ginge jetzt ab
    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
  });

  it('F0-Review 2: derselbe Chip später noch einmal, während SEIN Zug lädt, geht nicht ein zweites Mal ab', async () => {
    // Die alte Doppelklick-Frist galt nur 700 ms — danach wurde derselbe Chip vorgemerkt und nach
    // der Antwort noch einmal gesendet.
    vi.useFakeTimers({ toFake: ['Date'] });
    try {
      const { c, api } = mitChips();
      let fertig: () => void = () => undefined;
      api.stream.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { fertig = () => f(RESP); }));
      c.onQuickReply('Was kannst du?');                     // startet den Zug
      vi.setSystemTime(Date.now() + 5_000);
      c.onQuickReply('Was kannst du?');                     // derselbe Chip, lange nach der Frist
      expect(c.vorgemerkterChip()).toBeNull();
      fertig();
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
      await new Promise((f) => setTimeout(f, 30));
      expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
    } finally {
      vi.useRealTimers();
    }
  });

  it('F0-Review 2: ein Doppelklick hinter dem Kontext-Gruß bleibt EIN vorgemerkter Chip und EIN Zug', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);

    c.onQuickReply('Was kannst du?');
    c.onQuickReply('Was kannst du?');                       // Doppelklick: hebt nicht gleich wieder auf
    expect(c.vorgemerkterChip()).toBe('Was kannst du?');

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));
    expect(api.stream.mock.calls.map((a) => a[1])).toEqual(['Was kannst du?']);
  });

  it('F0-Review 4: ein zweiter Klick auf den vorgemerkten Chip hebt die Vormerkung auf (Umschalter)', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    try {
      const { c, api } = mitChips();
      const fertig = pingLaeuft(c, api);
      c.onQuickReply('Was kannst du?');
      expect(c.chipMeldung()).toBe(`Was kannst du?: ${DE['chips.vorgemerkt']}`);  // angesagt (Live-Region der Shell)

      vi.setSystemTime(Date.now() + 2_000);                  // kein Doppelklick mehr
      c.onQuickReply('Was kannst du?');
      expect(c.vorgemerkterChip()).toBeNull();
      expect(c.chipMeldung()).toBe(DE['chips.verworfen']);
      expect((c as any)._wartendeAuftraege).toHaveLength(0);  // kein toter Eintrag hält die Reihe auf

      fertig();
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
      await new Promise((f) => setTimeout(f, 30));
      expect(api.stream).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  it('F0-Review 4: angesagt wird auch, wenn der vorgemerkte Chip abgeht', async () => {
    const { c, api } = mitChips();
    const fertig = pingLaeuft(c, api);
    c.onQuickReply('Was kannst du?');

    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));

    expect(c.chipMeldung()).toBe(DE['chips.gesendet']);
  });

  it('ein Neustart vergisst den vorgemerkten Chip — er gehörte zum alten Gespräch (FS-2)', async () => {
    const { c, api } = mitChips();
    c.sessionId = 'alt';
    pingLaeuft(c, api);
    c.onQuickReply('Was kannst du?');

    c.restart();                                  // neue Sitzung, das Laden ist frei
    await vi.waitFor(() => expect(c.vorgemerkterChip()).toBeNull());
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream).not.toHaveBeenCalled();
    expect(c.chipMeldung()).toBe(DE['chips.verworfen']);   // F0-Review 4: nicht still
  });

  it('F0-Review 3: nach einem Gesprächswechsel gilt ein neuer Chip-Klick dem neuen Gespräch', async () => {
    // Der Eintrag trug die Kennung des ersten Klicks; ein Klick im neuen Gespräch ersetzte nur den
    // Wert — beim Einlösen verfiel er als „altes Gespräch“.
    const NEU = 'bb-7c9e6679-7425-40de-944b-e07fc1f90ae7';
    const { c, api } = mitChips();
    c.sessionId = 'bb-11111111-1111-4111-8111-111111111111';
    pingLaeuft(c, api);                                     // der Ping des alten Gesprächs: kommt nie
    c.onQuickReply('Alter Chip');

    let verlaufDa: () => void = () => undefined;
    api.loadHistory.mockImplementationOnce(() => new Promise<never[]>((f) => { verlaufDa = () => f([]); }));
    const gewechselt = (c as any)._lifecycle.wechseln(NEU);  // wie „Fortsetzen“ / `vorgangFortsetzen`
    expect(c.sessionId).toBe(NEU);
    expect(c.vorgemerkterChip()).toBeNull();                // der alte Chip steht nicht mehr als gedrückt da

    // Zweites F0-Review 3: der Verlauf, der gerade lädt, ist per Definition ungesehen. Ein Klick
    // davor bleibt wirkungslos, die Chips sind gesperrt.
    c.onQuickReply('Zu früh');
    expect(c.vorgemerkterChip()).toBeNull();
    expect(c.chipsGesperrt()).toBe(true);

    verlaufDa();
    await gewechselt;
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(api.stream).not.toHaveBeenCalled();

    let pingDa: () => void = () => undefined;               // der Kontext-Gruß im NEUEN Gespräch
    api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f) => { pingDa = () => f(LEER); }));
    (c as any)._contextGreeting.resetForNewPage();
    void (c as any)._contextGreeting.sendContextPing();
    c.onQuickReply('Neuer Chip');
    expect(c.vorgemerkterChip()).toBe('Neuer Chip');
    pingDa();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await new Promise((f) => setTimeout(f, 30));

    expect(api.stream.mock.calls.map((a) => [a[0], a[1]])).toEqual([[NEU, 'Neuer Chip']]);
  });

  it('der Anmelde-Chip wartet nicht: das Anmeldefenster braucht den Klick selbst (FS-2)', () => {
    const { c } = mitChips();
    const anmelden = vi.spyOn(c as any, '_signInAndRefresh').mockImplementation(() => undefined);
    c.isLoading.set(true);

    c.onQuickReply('__auth__');

    expect(anmelden).toHaveBeenCalledTimes(1);
    expect(c.vorgemerkterChip()).toBeNull();
  });

  it('ein leerer Auftrag löst keinen Zug aus', async () => {
    const c = make();
    const api = fakeApi();
    (c as any)._api = api;
    await c.startTask('   ');
    expect(api.stream).not.toHaveBeenCalled();
    expect(c.messages()).toEqual([]);
  });

  it('onResult: latestDebug gesetzt, query-meta-Event gefeuert (mit emit-query-meta), page_action dispatcht', async () => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
    const f = TestBed.createComponent(ChatShellComponent);
    f.componentRef.setInput('emitQueryMeta', true);
    const c = f.componentInstance;
    (c as any)._api = fakeApi();
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');
    const onPageAction = vi.fn();
    c.onPageAction = onPageAction;

    await c.sendMessage('frag');

    expect(c.latestDebug()).toEqual({ pattern: 'M06' });
    expect(c.latestUi()).toEqual({ pattern: 'M06', intent: 'I03' });
    const qm = dispatchSpy.mock.calls.find(([e]) => (e as CustomEvent).type === 'boerdi:query-meta');
    expect(qm).toBeTruthy();
    expect((qm![0] as CustomEvent).detail).toEqual({ queries: RESP.query_metas });
    expect(onPageAction).toHaveBeenCalledWith({ action: 'canvas', payload: { n: 1 } });
  });

  // Paket 19, Audit 2026-10-31 N-6: `boerdi:query-meta` (Suchbegriff, Such-URL)
  // ging ungefragt an `window` — die anderen Ereignisse nur per Attribut. Die
  // eigene Hülle bekommt die Daten über den Angular-Ausgang `queryMeta`.
  // Review zu N-6: Angular Elements macht jeden Output zum DOM-Ereignis am
  // Element — ein ungegateter `queryMeta` war für die Gastseite genauso lesbar.
  it('ohne emit-query-meta weder window-Ereignis noch Angular-Ausgang (N-6)', async () => {
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    const c = f.componentInstance;
    (c as any)._api = fakeApi();
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');
    const ausgang: unknown[] = [];
    c.queryMeta.subscribe((d) => ausgang.push(d));

    await c.sendMessage('frag');

    const typen = dispatchSpy.mock.calls.map(([e]) => (e as CustomEvent).type);
    expect(typen).not.toContain('boerdi:query-meta');
    expect(typen).not.toContain('badboerdi:query-meta');
    expect(ausgang).toEqual([]);
  });

  it('emit-query-meta="true" schaltet das window-Ereignis ein (N-6)', async () => {
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    f.componentRef.setInput('emitQueryMeta', 'true');
    const c = f.componentInstance;
    (c as any)._api = fakeApi();
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');
    const ausgang: unknown[] = [];
    c.queryMeta.subscribe((d) => ausgang.push(d));

    await c.sendMessage('frag');

    const qm = dispatchSpy.mock.calls.find(([e]) => (e as CustomEvent).type === 'boerdi:query-meta');
    expect((qm?.[0] as CustomEvent | undefined)?.detail).toEqual({ queries: RESP.query_metas });
    expect(ausgang).toEqual([{ queries: RESP.query_metas }]);
  });

  // Review zu N-33: der Host-Rückruf `onPageAction` riss Output und Ereignisse
  // danach mit — er ist jetzt einzeln gekapselt.
  it('ein werfender onPageAction nimmt Output, window-Ereignis und Agent-Ergebnis nicht mit (N-33)', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const c = make();
    (c as any)._api = fakeApi({
      resp: { ...RESP, result: { a: 1 }, result_stop_reason: 'submit' } as unknown as ChatResponse,
    });
    c.onPageAction = () => { throw new Error('host'); };
    const ausgang: unknown[] = [];
    c.pageAction.subscribe((pa) => ausgang.push(pa));
    const ergebnis: unknown[] = [];
    c.agentResult.subscribe((r) => ergebnis.push(r));
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');

    await c.sendMessage('frag');

    expect(ausgang).toEqual([RESP.page_action]);
    const typen = dispatchSpy.mock.calls.map(([e]) => (e as CustomEvent).type);
    expect(typen).toContain('boerdi:page-action');
    expect(ergebnis).toEqual([{ result: { a: 1 }, stop_reason: 'submit' }]);
  });

  // Review zu M-15: der POST-Rückfall eines Chat-Zugs bekommt die Frist eines
  // Agent-Laufs, nicht die 120 s des Stroms (dort fehlen die Fortschrittsrahmen).
  it('der POST-Rückfall eines Zugs läuft mit ZUG_POST_FRIST_MS (M-15)', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const c = make();
    const api = fakeApi({ streamRejects: new Error('netz') });
    (c as any)._api = api;

    await c.sendMessage('frag');

    expect((api.post.mock.calls[0] as unknown[])?.[5]).toBe(ZUG_POST_FRIST_MS);
  });

  // N-33: ein werfender Rückruf der Gastseite stand vor `prepared_write`,
  // `auth_invalid` und dem Vorlesen — die fielen dann aus, und unter der gültigen
  // Antwort stand eine Fehlerblase.
  it('ein werfender Host-Rückruf nimmt dem Zug weder Abmeldung noch Antwort (N-33)', async () => {
    sessionStorage.setItem('boerdi.mcp-access', 'wlo2.QUJD-_x=.aXY.Y3Q');
    const fehler = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: { ...RESP, auth_invalid: true } as unknown as ChatResponse });
    c.onPageAction = () => { throw new Error('KANARIE-host'); };

    await c.sendMessage('frag');

    const inhalte = c.messages().map((m) => m.content);
    expect(inhalte).toContain('Antwort');
    expect(inhalte).toContain(DE['auth.expired']);
    expect(inhalte).not.toContain(DE['error.generic']);
    expect(sessionStorage.getItem('boerdi.mcp-access')).toBeNull();
    expect(c.isLoading()).toBe(false);
    expect(fehler.mock.calls.flat().map(String).join(' ')).not.toContain('KANARIE');
    sessionStorage.clear();
  });

  // Durchtest 13.11.: Enter im selben Frame wie die letzte Eingabe — `[value]` vergleicht mit dem zuletzt
  // gerenderten Wert (noch ''), `userInput.set('')` änderte für Angular nichts, der Text blieb im Feld.
  it('ein schnelles Enter nach dem Tippen leert das Feld trotzdem', async () => {
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    f.detectChanges();
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: RESP });
    const feld = f.nativeElement.querySelector('.chat-input') as HTMLInputElement;
    feld.value = 'Schnell getippt';
    feld.dispatchEvent(new Event('input'));     // kein Rendern dazwischen
    await c.sendMessage();
    f.detectChanges();
    expect(feld.value).toBe('');
  });

  // K2b: ein Auftragsschritt mit `warten: gesperrt` — das Feld zeigt den Hinweis, bis eine Antwort
  // ohne die Marke kommt; ein Neustart nimmt ihn weg. Weiche Sperre (zweites Review K2b): das Feld
  // bleibt bedienbar — eine Krisennachricht muss sich immer tippen lassen.
  it('eingabe_gesperrt zeigt den Hinweis im bedienbaren Feld, die nächste Antwort ohne Marke nimmt ihn weg (K2b)', async () => {
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: { ...RESP, eingabe_gesperrt: true } as unknown as ChatResponse });
    await c.sendMessage('starte');
    f.detectChanges();
    const feld = f.nativeElement.querySelector('.chat-input') as HTMLInputElement;
    expect(c.eingabeGesperrt()).toBe(true);
    expect(feld.disabled).toBe(false);
    expect(feld.placeholder).toBe(DE['chat.input.gesperrt']);
    (c as any)._api = fakeApi({ resp: RESP });
    await c.sendMessage('Stand prüfen', 'ablauf_auftrag_pruefen', { ablauf: 'lesen' });
    f.detectChanges();
    expect(c.eingabeGesperrt()).toBe(false);
    expect(feld.placeholder).toBe(DE['chat.input.placeholder']);
    c.eingabeGesperrt.set(true);
    c.restart();
    expect(c.eingabeGesperrt()).toBe(false);
  });

  // Paket K7 (E16/E17): „Später weitermachen“ — die Antwort kommt ohne Marke, das Feld ist wieder frei;
  // „Stand prüfen“ (auch nach „Fortsetzen“) bringt die Marke zurück, solange der Auftrag läuft.
  it('K7: „Später weitermachen“ gibt das Feld frei, „Stand prüfen“ sperrt es wieder, solange der Auftrag läuft', async () => {
    const f = TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    }).createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: { ...RESP, eingabe_gesperrt: true } as unknown as ChatResponse });
    await c.sendMessage('starte');
    expect(c.eingabeGesperrt()).toBe(true);
    const spaeter = fakeApi({ resp: RESP });
    (c as any)._api = spaeter;
    await c.sendMessage('Später weitermachen', 'ablauf_auftrag_spaeter', { ablauf: 'lesen' });
    f.detectChanges();
    const feld = f.nativeElement.querySelector('.chat-input') as HTMLInputElement;
    expect(c.eingabeGesperrt()).toBe(false);
    expect(feld.placeholder).toBe(DE['chat.input.placeholder']);
    (c as any)._api = fakeApi({ resp: { ...RESP, eingabe_gesperrt: true } as unknown as ChatResponse });
    await c.sendMessage('Stand prüfen', 'ablauf_auftrag_pruefen', { ablauf: 'lesen' });
    f.detectChanges();
    expect(c.eingabeGesperrt()).toBe(true);
    expect(feld.placeholder).toBe(DE['chat.input.gesperrt']);
  });

  // ── Das maschinenlesbare Ergebnis (Nutzer-Entscheid 2026-08-14) ──────
  // Der Gastgeber erklärt ein Schema; kommt ein Ergebnis, muss es ihn
  // erreichen. Ohne diesen Weg produzierte das Backend ein `result`, das
  // niemand lesen kann.

  it('setResultSchema wird an den Client durchgereicht', () => {
    const c = make();
    const api = fakeApi();
    (c as any)._api = api;
    c.setResultSchema({ type: 'object' });
    expect(api.setResultSchema).toHaveBeenCalledWith({ type: 'object' });
  });

  it('ein Ergebnis im Zug feuert boerdi:agent-result und den Angular-Ausgang', async () => {
    const c = make();
    (c as any)._api = fakeApi({ resp: {
      ...RESP, result: { taxon_id: '…/460' }, result_stop_reason: 'submit',
    } as unknown as ChatResponse });
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');
    const gesehen: unknown[] = [];
    c.agentResult.subscribe((v: unknown) => gesehen.push(v));

    await c.sendMessage('welches Fach?');

    const evt = dispatchSpy.mock.calls
      .find(([e]) => (e as CustomEvent).type === 'boerdi:agent-result');
    expect(evt).toBeTruthy();
    expect((evt![0] as CustomEvent).detail)
      .toEqual({ result: { taxon_id: '…/460' }, stop_reason: 'submit' });
    expect(gesehen).toEqual([{ result: { taxon_id: '…/460' }, stop_reason: 'submit' }]);
  });

  it('ein Zug OHNE Ergebnis, aber mit Ende-Grund, meldet den Grund', async () => {
    // „Hallo" bei erklärtem Schema: kein Ergebnis. Der Gastgeber soll den
    // Unterschied zwischen „nichts dabei" und „abgeschnitten" sehen können.
    const c = make();
    (c as any)._api = fakeApi({ resp: {
      ...RESP, result: null, result_stop_reason: 'text',
    } as unknown as ChatResponse });
    const gesehen: unknown[] = [];
    c.agentResult.subscribe((v: unknown) => gesehen.push(v));

    await c.sendMessage('hallo');

    expect(gesehen).toEqual([{ result: null, stop_reason: 'text' }]);
  });

  it('ein gewöhnlicher Zug ohne Schema schweigt', async () => {
    // Die Gegenprobe: kein Ereignis bei jeder normalen Antwort — sonst hörte
    // eine Gastseite auf ein Signal, das nichts bedeutet.
    const c = make();
    (c as any)._api = fakeApi();
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');
    const gesehen: unknown[] = [];
    c.agentResult.subscribe((v: unknown) => gesehen.push(v));

    await c.sendMessage('hallo');

    expect(dispatchSpy.mock.calls
      .find(([e]) => (e as CustomEvent).type === 'boerdi:agent-result')).toBeFalsy();
    expect(gesehen).toEqual([]);
  });

  it('Stream-Fehler (non-stale) → stiller POST-Fallback, Bot-Bubble erscheint', async () => {
    const c = make();
    const api = fakeApi({ streamRejects: new Error('proxy down') });
    (c as any)._api = api;
    vi.spyOn(console, 'warn').mockImplementation(() => {});

    await c.sendMessage('hallo');

    expect(api.post).toHaveBeenCalledTimes(1);
    expect(c.messages().map(m => m.sender)).toEqual(['user', 'bot']);
    expect(c.messages()[1].content).toBe('Antwort');
  });

  it('leere Eingabe / laufender Turn → no-op (Guard)', async () => {
    const c = make();
    (c as any)._api = fakeApi();
    await c.sendMessage('');            // leer
    expect(c.messages()).toEqual([]);
    c.isLoading.set(true);
    await c.sendMessage('x');           // Turn läuft
    expect(c.messages()).toEqual([]);
  });
});

/**
 * E4 — die vorbereitete Änderung erreicht den Ausführer.
 *
 * Hier hängt nur die NAHT: dass die Shell das Feld bemerkt, den Vorgang startet
 * und dessen Ergebnis in den Verlauf schreibt. Riegel, Erlaubnisliste und die
 * fünf Ausgänge sind in `session/prepared-write.spec.ts` gepinnt und werden
 * nicht ein zweites Mal geprüft.
 */
describe('ChatShellComponent — vorbereitete Änderung (E4)', () => {
  afterEach(() => vi.restoreAllMocks());

  /** Wie oben, aber mit gesetztem Übersetzer — der Vorgang übersetzt seinen
   *  Ausgang, und ohne den Pflicht-Input wirft die Shell (NG0950). */
  function makeUebersetzt(): ChatShellComponent {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
    const f = TestBed.createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    return f.componentInstance;
  }

  const WRITE = {
    method: 'PUT',
    path: '/edu-sharing/rest/collection/v1/collections/-home-/aaa/references/bbb',
    body: null,
    done_message: '',
  };

  /** Antwortet als Gast — dann schreibt der Ausführer NICHTS und sagt es. */
  function fetchAlsGast() {
    return vi.fn(async () => ({
      ok: true,
      json: async () => ({ person: { authorityName: 'esguest' } }),
    })) as unknown as typeof fetch;
  }

  it('startet den Vorgang und schreibt sein Ergebnis in den Verlauf', async () => {
    const c = makeUebersetzt();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(fetchAlsGast());
    (c as any)._api = {
      ...fakeApi(),
      stream: vi.fn(async () => ({ ...RESP, prepared_write: WRITE })),
    };

    await c.sendMessage('leg das bitte ab');

    // `toContain` und nicht „letzte Blase": das Warten lässt hier auch den
    // Lebenszyklus anlaufen, der die Begrüßung nachschiebt. Im Betrieb steht
    // die längst da; die Reihenfolge ist ein Artefakt dieses Aufbaus.
    await vi.waitFor(() => {
      expect(c.messages().map(m => m.content)).toContain(DE['prepared.signedOut']);
    });
    expect(fetchSpy).toHaveBeenCalledTimes(1);   // nur die Frage nach der Person
  });

  it('rührt ohne vorbereitete Änderung nichts an', async () => {
    const c = makeUebersetzt();
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    (c as any)._api = fakeApi();

    await c.sendMessage('nur eine Frage');

    expect(fetchSpy).not.toHaveBeenCalled();
    expect(c.messages().map(m => m.sender)).toEqual(['user', 'bot']);
  });
});

/**
 * Ticket-Anmeldung — die Naht zwischen Attribut und Tausch.
 *
 * Hier hängt nur: dass der Effect anspringt, sobald BEIDE Zutaten da sind
 * (Ticket sofort, `mcpAuthBase` erst nach dem Config-Abruf), dass derselbe
 * Wert nur einmal getauscht wird, und dass der Knopf danach „Abmelden" zeigt.
 * Der Tausch selbst ist in `session/ticket-login.spec.ts` gepinnt.
 */
describe('ChatShellComponent — Ticket-Anmeldung', () => {
  const TICKET = 'TICKET_c001d00dfeedface0123456789abcdef01234567';
  const BLOCK = 'wlo2.QUJD-_x=.aXY.Y3Q';

  beforeEach(() => sessionStorage.clear());
  afterEach(() => vi.restoreAllMocks());

  function makeFixture() {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
    const f = TestBed.createComponent(ChatShellComponent);
    f.componentRef.setInput('translate', createTranslator(DE, DE));
    (f.componentInstance as any)._api = fakeApi();
    return f;
  }

  it('tauscht, sobald die Anmelde-Adresse nachkommt — und je Ticket nur einmal', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((async () => new Response(
      JSON.stringify({ ok: true, block: BLOCK, authority: 'lehrerin' }),
      { status: 200, headers: { 'content-type': 'application/json' } },
    )) as typeof fetch);

    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.detectChanges();
    expect(fetchSpy).not.toHaveBeenCalled(); // die Adresse fehlt noch — wie im Betrieb beim Boot

    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();

    await vi.waitFor(() => {
      expect(sessionStorage.getItem('boerdi.mcp-access')).toBe(BLOCK);
      expect(f.componentInstance.authButton()).toBe('signOut');
    });

    // Weitere Signal-Läufe stoßen KEINEN zweiten Tausch an.
    f.detectChanges();
    expect(fetchSpy.mock.calls.filter(([url]) => String(url).endsWith('/auth/ticket'))).toHaveLength(1);
  });

  it('ein abgewiesener Zugang räumt den Block und sagt es (Paket 10, A-3)', async () => {
    // Kurzaudit 2026-10-10, A-3: der Server wies den Block ab (abgelaufen,
    // widerrufen), das Widget erfuhr nichts — der Knopf blieb auf „Abmelden“, und
    // jeder weitere Zug schickte denselben toten Block.
    sessionStorage.setItem('boerdi.mcp-access', BLOCK);
    const f = makeFixture();
    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: { ...RESP, auth_invalid: true } as unknown as ChatResponse });

    await c.sendMessage('suche Optik');

    expect(sessionStorage.getItem('boerdi.mcp-access')).toBeNull();
    expect(c.authButton()).toBe('signIn');
    expect(c.messages().map((m) => m.content)).toContain(DE['auth.expired']);
  });

  for (const [was, ausloesen] of [
    ['Karten-Aktion', (c: any) => c.browseCollection('c1', 'Optik')],
    ['„Weitere laden“', (c: any) => c.loadMoreCards(c._store.addBotMessage('T', false, [], undefined, {}, {
      total_count: 12, skip_count: 0, page_size: 5, has_more: true, collection_id: 'c1', collection_title: 'M' }))],
  ] as [string, (c: any) => Promise<void>][]) {
    it(`auch nach einer ${was}: ein abgewiesener Zugang räumt den Block und sagt es`, async () => {
      sessionStorage.setItem('boerdi.mcp-access', BLOCK);
      const f = makeFixture();
      f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
      const c = f.componentInstance;
      (c as any)._api = fakeApi({ resp: { ...RESP, auth_invalid: true } as unknown as ChatResponse });
      await ausloesen(c);
      expect(sessionStorage.getItem('boerdi.mcp-access')).toBeNull();
      expect(c.messages().map((m) => m.content)).toContain(DE['auth.expired']);
    });
  }

  it('eine Karten-Aktion plant die Frist der Anmeldung und übernimmt den Namen', async () => {
    const f = makeFixture();
    const c = f.componentInstance as any;
    const planen = vi.spyOn(c._frist, 'planen');
    const name = vi.spyOn(c, '_nameUebernehmen');
    c._api = fakeApi({ resp: { ...RESP, auth_expires_at: '2026-12-25T10:00:00Z', auth_display_name: 'Kim' } as unknown as ChatResponse });
    await c.browseCollection('c1', 'Optik');
    expect(planen).toHaveBeenCalledWith('2026-12-25T10:00:00Z');
    expect(name).toHaveBeenCalledWith('Kim');
  });

  it('frühe Züge warten auf den Tausch (Paket 10, S-4)', async () => {
    // Kurzaudit 2026-10-10, S-4: der Tausch startet erst mit der Anmelde-Adresse aus
    // der Konfiguration; Kontext-Ping und frühe Aufträge gingen davor anonym hinaus.
    let antworten!: (r: Response) => void;
    vi.spyOn(globalThis, 'fetch').mockImplementation(
      (() => new Promise<Response>((resolve) => { antworten = resolve; })) as typeof fetch);
    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.detectChanges();
    const api = (f.componentInstance as any)._api;
    expect(api.warteAufAnmeldung).toHaveBeenCalledTimes(1);   // schon ohne Anmelde-Adresse
    let frei = false;
    void (api.warteAufAnmeldung.mock.calls[0][0] as Promise<unknown>).then(() => { frei = true; });

    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();
    await vi.waitFor(() => expect(antworten).toBeTypeOf('function'));
    expect(frei).toBe(false);

    antworten(new Response(JSON.stringify({ ok: true, block: BLOCK, authority: 'lehrerin' }),
      { status: 200, headers: { 'content-type': 'application/json' } }));
    await vi.waitFor(() => expect(frei).toBe(true));
  });

  it('lässt bei abgelehntem Ticket die Handanmeldung stehen und warnt die Betreiberseite', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((async () => new Response(
      JSON.stringify({ error: 'abgelaufen' }),
      { status: 400, headers: { 'content-type': 'application/json' } },
    )) as typeof fetch);
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {});

    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();

    await vi.waitFor(() => {
      expect(warnSpy).toHaveBeenCalledWith(
        'WLO-Anmeldung über das Seiten-Ticket nicht gelungen:', 'rejected',
      );
    });
    expect(sessionStorage.getItem('boerdi.mcp-access')).toBeNull();
    expect(f.componentInstance.authButton()).toBe('signIn'); // Rückfall: Knopf bietet die Anmeldung an
  });

  // Plan 2026-11-07 (R1): Ticket-Blöcke laufen nach 12 h ab; der Server nimmt dann 401.
  it('tauscht ein Ticket nach einer Abweisung still neu — einmal', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((async () => new Response(
      JSON.stringify({ ok: true, block: BLOCK, authority: 'lehrerin' }),
      { status: 200, headers: { 'content-type': 'application/json' } },
    )) as typeof fetch);
    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();
    await vi.waitFor(() => expect(sessionStorage.getItem('boerdi.mcp-access')).toBe(BLOCK));
    const c = f.componentInstance;
    (c as any)._api = fakeApi({ resp: { ...RESP, auth_invalid: true } as unknown as ChatResponse });

    await c.sendMessage('suche Optik');
    await vi.waitFor(() => expect(sessionStorage.getItem('boerdi.mcp-access')).toBe(BLOCK));
    expect(fetchSpy.mock.calls.filter(([url]) => String(url).endsWith('/auth/ticket')))
      .toHaveLength(2);
    expect(c.messages().map((m) => m.content)).not.toContain(DE['auth.expired']);

    // Die zweite Abweisung desselben Tickets: kein Kreis, sondern der Satz.
    await c.sendMessage('noch einmal');
    await vi.waitFor(() => expect(c.messages().map((m) => m.content))
      .toContain(DE['auth.expired']));
    expect(fetchSpy.mock.calls.filter(([url]) => String(url).endsWith('/auth/ticket')))
      .toHaveLength(2);
  });

  // Review 2026-11-07 (Befund 6): wer während eines laufenden Tauschs abmeldet, bleibt abgemeldet.
  it('verwirft einen Block, der nach dem Abmelden aus einem laufenden Tausch kommt', async () => {
    let antworten!: (r: Response) => void;
    vi.spyOn(globalThis, 'fetch').mockImplementation((() => new Promise<Response>((r) => {
      antworten = r;
    })) as typeof fetch);
    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();
    await vi.waitFor(() => expect(antworten).toBeDefined());

    sessionStorage.setItem('boerdi.mcp-signed-out', '1');   // „Abmelden“ während des Tauschs
    antworten(new Response(JSON.stringify({ ok: true, block: BLOCK, authority: 'lehrerin' }),
      { status: 200, headers: { 'content-type': 'application/json' } }));
    await new Promise((r) => setTimeout(r, 0));
    await new Promise((r) => setTimeout(r, 0));
    expect(sessionStorage.getItem('boerdi.mcp-access')).toBeNull();
    expect(f.componentInstance.authButton()).toBe('signIn');
    // Review 2026-11-15: auch am Server — der Widerruf beim Abmelden traf nur den alten Block.
    expect((f.componentInstance as any)._api.abmelden).toHaveBeenCalledWith(BLOCK);
  });

  // Plan 2026-11-07 (R2): nach „Abmelden“ meldet das Seiten-Ticket nicht von selbst wieder an.
  it('tauscht nach einem Abmelden im selben Tab kein Ticket', async () => {
    sessionStorage.setItem('boerdi.mcp-signed-out', '1');
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const f = makeFixture();
    f.componentRef.setInput('ticket', TICKET);
    f.componentRef.setInput('mcpAuthBase', 'https://mcp.example.org');
    f.detectChanges();
    await new Promise((r) => setTimeout(r, 0));
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(f.componentInstance.authButton()).toBe('signIn');
  });
});
