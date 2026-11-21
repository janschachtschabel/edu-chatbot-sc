// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ChatResponse } from '../grouping/message-types';
import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { CHIP_FRIST_MS, ChatShellComponent } from './chat-shell.component';

/**
 * S1-Review (Plan 2026-11-20, „S1-Review behoben“), der Teil des Widgets:
 *
 *  5  Ein Zug, den ein Klick auf eine Schnellantwort sendet, trägt `environment.eingabe: 'chip'` —
 *     der Server nimmt solchen Text nie als Zustimmung zu einer offenen Schreib-Vorschau. Getippt,
 *     gesprochen und von der Gastseite: ohne das Merkmal.
 *  7  Die Schonfrist nach einer ungefragten Antwort (Regel C) gilt auch nach Aufträgen der
 *     Gastseite, „Stand prüfen“ und dem Direktstart — und für die Knöpfe IN den Blöcken
 *     („Freigeben“ in der Freigabe-Box eines Auftrags).
 *  8  Der Seiten-Ping hat einen eigenen Kontext: die Angabe „Chip“ am Laden kommt auch zur
 *     Laufzeit nicht durch.
 *  9  Die Uhr der Schonfrist läuft erst ab dem nächsten Bild; gesperrt ist sofort.
 */

const ANTWORT = { content: 'Antwort', session_id: 's1', cards: [], quick_replies: ['Okay'] } as unknown as ChatResponse;
const KNOPF = '__action__|Baum|ablauf_starten|{"ablauf":"baum","start_quelle":"ki"}';

function fakeApi() {
  return {
    stream: vi.fn(async (..._args: unknown[]) => ANTWORT),
    post: vi.fn(async (..._args: unknown[]) => ANTWORT),
    setResultSchema: vi.fn(), setUiLocale: vi.fn(), setUiModule: vi.fn(), setGuideEnv: vi.fn(),
    setBaseUrl: vi.fn(), getSpeechEnabled: vi.fn(async () => false),
    loadHistory: vi.fn(async () => []), warteAufAnmeldung: vi.fn(),
  };
}

function make(): { c: ChatShellComponent; api: ReturnType<typeof fakeApi> } {
  TestBed.configureTestingModule({
    imports: [ChatShellComponent],
    providers: [provideZonelessChangeDetection()],
  });
  const f = TestBed.createComponent(ChatShellComponent);
  f.componentRef.setInput('translate', createTranslator(DE, DE));
  const c = f.componentInstance;
  const api = fakeApi();
  (c as any)._api = api;
  return { c, api };
}

/** `environment`-Überschreibung des n-ten Zugs (viertes Argument von `_api.stream`). */
const env = (api: ReturnType<typeof fakeApi>, n = 0) => api.stream.mock.calls[n][3] as Record<string, unknown> | undefined;

describe('S1-Review 5: per Klick gesendeter Text trägt das Merkmal „chip“', () => {
  afterEach(() => vi.restoreAllMocks());

  it('ein Text-Chip sendet `eingabe: chip`', async () => {
    const { c, api } = make();
    c.onQuickReply('Ja, bitte');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(api.stream.mock.calls[0][1]).toBe('Ja, bitte');
    expect(env(api)).toEqual({ eingabe: 'chip' });
  });

  it('auch ein Aktions-Chip — den einen, der bestätigt, erkennt der Server an Aktion und Kennung', async () => {
    const { c, api } = make();
    c.onQuickReply('__action__|Ja, so ausführen|abnahme_bestaetigen|{"id":"abc"}');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(api.stream.mock.calls[0][4]).toBe('abnahme_bestaetigen');
    expect(env(api)?.['eingabe']).toBe('chip');
  });

  it('der Seitenkontext reist daneben mit', async () => {
    const { c, api } = make();
    (c as any).parsedPageContext = { thema: 'Optik' };
    c.onQuickReply('Okay');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(env(api)).toEqual({ page_context: { thema: 'Optik' }, eingabe: 'chip' });
  });

  it('getippt: ohne das Merkmal — auch direkt nach einem Chip-Klick', async () => {
    const { c, api } = make();
    c.onQuickReply('Okay');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    c.userInput.set('ja');
    await c.sendMessage();
    expect(api.stream.mock.calls[1][1]).toBe('ja');
    expect(env(api, 1)).toBeUndefined();
  });

  it('ein Auftrag der Gastseite und ein gesprochener Satz: ohne das Merkmal', async () => {
    const { c, api } = make();
    await c.startTask('Leg los.');
    expect(env(api)).toBeUndefined();
    (c as any)._host.onTranscript('ja bitte');
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(2));
    expect(env(api, 1)).toBeUndefined();
  });

  it('der vorgemerkte Chip hinter dem Kontext-Gruß trägt es ebenfalls', async () => {
    const { c, api } = make();
    let fertig: () => void = () => undefined;
    api.post.mockImplementationOnce(() => new Promise<ChatResponse>((f) => {
      fertig = () => f({ content: '', session_id: 's1', cards: [], quick_replies: [] } as unknown as ChatResponse);
    }));
    void (c as any)._contextGreeting.sendContextPing();
    c.onQuickReply('Okay');
    expect(api.stream).not.toHaveBeenCalled();
    fertig();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(1));
    expect(env(api)).toEqual({ eingabe: 'chip' });
  });
});

describe('S1-Review 7: die Schonfrist gilt jeder ungefragten Antwort und den Knöpfen in den Blöcken', () => {
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

  it('die Knöpfe in den Blöcken sind in der Schonfrist beschäftigt', () => {
    vi.useFakeTimers();
    const { c } = make();
    const beschaeftigt = () => (c as any).modulTreffer.beschaeftigt() as boolean;
    expect(beschaeftigt()).toBe(false);

    (c as any)._ungefragt();
    expect(c.isLoading()).toBe(false);
    expect(beschaeftigt()).toBe(true);                       // „Freigeben“ ist gesperrt

    vi.runAllTimers();
    expect(beschaeftigt()).toBe(false);
  });

  it('nach der Antwort auf einen Auftrag der Gastseite', async () => {
    const { c } = make();
    await c.startTask('Leg mit dieser Sammlung los.');
    expect(c.isLoading()).toBe(false);
    expect(c.chipsGesperrt()).toBe(true);
  });

  it('nach der Antwort auf einen Ablauf-Start der Gastseite', async () => {
    const { c } = make();
    await c.startAblauf('baum');
    expect(c.chipsGesperrt()).toBe(true);
  });

  it('nach der Antwort auf „Stand prüfen“', async () => {
    const { c } = make();
    c.sessionId = 'sess-1';
    await (c as any)._zumVorgang({ session_id: 'sess-1', status: 'wartet_auftrag', ablauf: 'lesen' });
    expect(c.isLoading()).toBe(false);
    expect(c.chipsGesperrt()).toBe(true);
  });

  it('nach der Antwort auf den Direktstart, den das Widget selbst drückt', async () => {
    const { c, api } = make();
    api.stream.mockResolvedValueOnce({ ...ANTWORT, quick_replies: [KNOPF], ui: { direkt_start: KNOPF } } as unknown as ChatResponse);
    await c.sendMessage('Bau mir einen Themenbaum');
    expect(c.chipsGesperrt()).toBe(false);                   // um DIESE Antwort bat die Person
    TestBed.tick();
    await vi.waitFor(() => expect(api.stream).toHaveBeenCalledTimes(2));
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(c.chipsGesperrt()).toBe(true);                    // um die des Starts nicht
  });

  it('nicht nach einer Antwort, um die die Person bat — auch nicht nach einem Auftrag davor', async () => {
    const { c } = make();
    await c.sendMessage('hallo');
    expect(c.chipsGesperrt()).toBe(false);
    c.onQuickReply('Okay');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(c.chipsGesperrt()).toBe(false);

    vi.useFakeTimers();
    await c.startTask('Auftrag');
    expect(c.chipsGesperrt()).toBe(true);
    vi.runAllTimers();
    expect(c.chipsGesperrt()).toBe(false);
    await c.sendMessage('und jetzt ich');
    expect(c.chipsGesperrt()).toBe(false);                   // das Merkmal galt dem einen Zug
  });
});

describe('S1-Review 8: der Seiten-Ping reicht die Angabe „Chip“ auch zur Laufzeit nicht durch', () => {
  it('ein zweites Argument an seinem `setLoading` macht aus dem Laden keinen Kontext-Gruß', () => {
    const { c } = make();
    const ping = (c as any)._seitenPing.ctx as { setLoading: (...a: unknown[]) => void };
    const gruss = (c as any)._contextGreeting.ctx as { setLoading: (...a: unknown[]) => void };

    ping.setLoading(true, true);
    expect(c.isLoading()).toBe(true);
    expect(c.chipsGesperrt()).toBe(true);                    // ein Zug wie der der Person (Regel B)
    ping.setLoading(false, true);

    gruss.setLoading(true, true);                            // Gegenprobe: der Gruß darf es
    expect(c.chipsGesperrt()).toBe(false);
    gruss.setLoading(false);
  });
});

describe('S1-Review 9: die Uhr der Schonfrist läuft ab dem nächsten Bild', () => {
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  /** `requestAnimationFrame` von Hand: der Test bestimmt, wann das nächste Bild kommt. */
  function bildVonHand(): () => void {
    const wartend: FrameRequestCallback[] = [];
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => wartend.push(cb));
    return () => wartend.splice(0).forEach((cb) => cb(0));
  }

  it('gesperrt ist sofort; gezählt wird erst, wenn die Blase im Bild ist', () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const bild = bildVonHand();
    const { c } = make();

    (c as any)._ungefragt();
    expect(c.chipsGesperrt()).toBe(true);
    vi.advanceTimersByTime(CHIP_FRIST_MS + 50);              // das Bild lässt auf sich warten
    expect(c.chipsGesperrt()).toBe(true);

    bild();
    vi.advanceTimersByTime(CHIP_FRIST_MS - 1);
    expect(c.chipsGesperrt()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(c.chipsGesperrt()).toBe(false);
  });

  it('kommt kein Bild (verdeckter Tab), endet die Sperre trotzdem', () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    bildVonHand();                                           // nie ausgelöst
    const { c } = make();

    (c as any)._ungefragt();
    vi.advanceTimersByTime(3 * CHIP_FRIST_MS - 1);
    expect(c.chipsGesperrt()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(c.chipsGesperrt()).toBe(false);
  });

  it('eine zweite ungefragte Antwort beginnt die Frist neu; ein altes Bild stört sie nicht', () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const bild = bildVonHand();
    const { c } = make();
    const uhrenVorher = vi.getTimerCount();

    (c as any)._ungefragt();
    (c as any)._ungefragt();
    expect(vi.getTimerCount()).toBe(uhrenVorher + 1);        // die erste Uhr ist abgestellt
    bild();                                                  // beide Bilder: nur die zweite Frist zählt
    vi.advanceTimersByTime(CHIP_FRIST_MS - 1);
    expect(c.chipsGesperrt()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(c.chipsGesperrt()).toBe(false);
    expect(vi.getTimerCount()).toBe(uhrenVorher);            // keine Uhr läuft nach
  });

  it('geht das Widget vor dem nächsten Bild, beginnt danach keine Uhr mehr', () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const bild = bildVonHand();
    const { c } = make();
    const uhrenVorher = vi.getTimerCount();

    (c as any)._ungefragt();
    c.ngOnDestroy();
    bild();
    expect(vi.getTimerCount()).toBe(uhrenVorher);
  });
});
