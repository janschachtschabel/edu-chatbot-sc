import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ChatResponse } from '../grouping/message-types';
import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { TourContext, TourController, TOUR_START_LABEL } from './tour.controller';

/**
 * Charakterisierung des TourControllers — Verbatim-Port aus ALT (dort nur
 * integrativ über chat.component.spec gedeckt). Gepinnt: Start-/Tick-Sequenz
 * (User-Bubble, sendMessage-Env, Flag-Pflege, Render nur bei Inhalt),
 * Loading-Guard, Fehlerpfad, applyTourState, tourEnv, localStorage-Flag.
 */
interface Calls {
  user: string[];
  bot: Array<{ id: string; content: string; loading?: boolean; rest: unknown[] }>;
  removed: string[];
  scroll: string[];
  debug: unknown[];
  loading: boolean[];
  ungefragt: number;
}

function makeCtx(over: Partial<TourContext> = {}): { ctx: TourContext; calls: Calls } {
  const calls: Calls = { user: [], bot: [], removed: [], scroll: [], debug: [], loading: [], ungefragt: 0 };
  let loading = false;
  let n = 0;
  const ctx: TourContext = {
    sendMessage: over.sendMessage ?? (async () => makeResp()),
    pageContext: over.pageContext ?? (() => ({})),
    sessionId: over.sessionId ?? (() => 'bb-1'),
    isLoading: over.isLoading ?? (() => loading),
    setLoading: (v) => {
      loading = v;
      calls.loading.push(v);
    },
    ungefragt: () => { calls.ungefragt++; },
    addUserMessage: (c) => calls.user.push(c),
    addBotMessage: (c, isLoading, ...rest) => {
      const id = 'b' + ++n;
      calls.bot.push({ id, content: c, loading: isLoading, rest });
      return id;
    },
    removeMessage: (id) => calls.removed.push(id),
    setScrollTarget: (id) => calls.scroll.push(id),
    setLatestDebug: (d, ui) => calls.debug.push([d, ui]),
    t: over.t ?? createTranslator(DE, DE),
  };
  return { ctx, calls };
}

function makeResp(fields: Partial<ChatResponse> = {}): ChatResponse {
  return {
    session_id: 's', content: 'Hallo', cards: [], follow_up: '', quick_replies: [],
    // Paket 18C/D: wie eine anonyme Antwort — Muster in `ui`, kein Debug-Block.
    debug: null, ui: { pattern: 'TOUR:1' }, page_action: null, pagination: null,
    tour: { active: true, step: 's1', group: 'g' }, ...fields,
  } as ChatResponse;
}

describe('TourController', () => {
  beforeEach(() => localStorage.clear());

  it('startTour: User-Bubble + sendMessage(start) + Flag + Render + Loading-Toggle', async () => {
    let sentEnv: any = null;
    const { ctx, calls } = makeCtx({
      sendMessage: async (_m, env) => {
        sentEnv = env;
        return makeResp({ content: 'Willkommen' });
      },
    });
    await new TourController(ctx).startTour();

    expect(calls.user).toEqual([TOUR_START_LABEL]);
    expect(sentEnv).toEqual({ tour_action: 'start' });
    expect(localStorage.getItem('boerdi_tour_active')).toBe('1');
    // Loading-Bubble entfernt, echte Antwort gerendert
    expect(calls.removed.length).toBe(1);
    const antwort = calls.bot.find((b) => b.content === 'Willkommen')!;
    // `ui` an Position 5: daran erkennt das Grouping die Tour und unterdrückt die Boxen (R1).
    expect(antwort.rest[2]).toEqual({ pattern: 'TOUR:1' });
    expect(calls.debug).toEqual([[null, { pattern: 'TOUR:1' }]]);
    expect(calls.loading).toEqual([true, false]);
  });

  it('startTour: bei isLoading → No-Op (kein sendMessage, keine User-Bubble)', async () => {
    let sent = false;
    const { ctx, calls } = makeCtx({ isLoading: () => true, sendMessage: async () => ((sent = true), makeResp()) });
    await new TourController(ctx).startTour();
    expect(sent).toBe(false);
    expect(calls.user).toEqual([]);
  });

  it('startTour: sendMessage wirft → Loading-Bubble weg + Fehler-Bubble + Loading false', async () => {
    const { ctx, calls } = makeCtx({ sendMessage: async () => { throw new Error('x'); } });
    await new TourController(ctx).startTour();
    expect(calls.removed.length).toBe(1);
    expect(calls.bot.some((b) => b.content.includes('konnte gerade nicht gestartet werden'))).toBe(true);
    expect(calls.loading).toEqual([true, false]);
  });

  it('die Fehler-Bubble kommt aus dem Übersetzer (C1-b4)', async () => {
    const en = createTranslator({ 'error.tourStart': 'Sorry, the tour could not be started.' }, DE);
    const { ctx, calls } = makeCtx({
      t: en, sendMessage: async () => { throw new Error('x'); },
    });
    await new TourController(ctx).startTour();
    expect(calls.bot.some((b) => b.content === 'Sorry, the tour could not be started.')).toBe(true);
    // Der gesendete Text bleibt deutsch: er ist die Anweisung ans Backend/Modell,
    // kein Oberflächentext (C1-Entscheid „Sprachdirektive im Prompt").
    expect(calls.user).toEqual([TOUR_START_LABEL]);
  });

  it('sendTourTick: sendMessage(tick) + Render bei Inhalt; zweiter Aufruf No-Op (Guard)', async () => {
    let calls2 = 0;
    let sentEnv: any = null;
    const { ctx, calls } = makeCtx({
      sendMessage: async (_m, env) => {
        calls2++;
        sentEnv = env;
        return makeResp({ content: 'Schritt 2' });
      },
    });
    const tc = new TourController(ctx);
    await tc.sendTourTick();
    await tc.sendTourTick(); // Guard: _tourTicked
    expect(calls2).toBe(1);
    expect(sentEnv).toEqual({ tour_action: 'tick' });
    expect(calls.bot.some((b) => b.content === 'Schritt 2')).toBe(true);
  });

  // Drittes Review (Plan 2026-11-20, „Warteschlange vereinfacht“), Regel B: der Tick ist von Anfang
  // an ein Zug wie jeder der Person — die Chips sind so lange gesperrt, nichts wird vorgemerkt.
  // Vorher: „Hintergrund“ bis zur Antwort, dann umgeschaltet (`[true, true] → [true] → [false]`).
  it('B: der Tick lädt wie ein Zug der Person — ohne Angabe, mit Antwort, still und im Fehlerfall', async () => {
    for (const sendMessage of [
      async () => makeResp({ content: '', quick_replies: ['Weiter'] }),
      async () => makeResp({ content: ' ', quick_replies: [] }),
      async () => { throw new Error('Netz'); },
    ]) {
      const { ctx } = makeCtx({ sendMessage });
      const laden = vi.spyOn(ctx, 'setLoading');
      await new TourController(ctx).sendTourTick();
      expect(laden.mock.calls).toEqual([[true], [false]]);
    }
  });

  it('B: der Typ lässt die Angabe „Chip“ am Laden nicht zu (nur der Kontext-Gruß kennt sie)', () => {
    const laden: TourContext['setLoading'] = vi.fn();
    // @ts-expect-error — ein zweites Argument gibt es hier nicht; ließe der Typ es zu, bräche der Bau
    laden(true, true);
    expect(laden).toHaveBeenCalled();
  });

  it('C: die gezeigte Antwort eines Ticks ist ungefragt (Schonfrist der Chips); still und beim Start nicht', async () => {
    const mit = makeCtx({ sendMessage: async () => makeResp({ content: '', quick_replies: ['Weiter'] }) });
    await new TourController(mit.ctx).sendTourTick();
    expect(mit.calls.ungefragt).toBe(1);

    const still = makeCtx({ sendMessage: async () => makeResp({ content: ' ', quick_replies: [] }) });
    await new TourController(still.ctx).sendTourTick();
    expect(still.calls.ungefragt).toBe(0);

    const start = makeCtx();                       // der Tour-Start ist ein Zug der Person
    await new TourController(start.ctx).startTour();
    expect(start.calls.ungefragt).toBe(0);
  });

  it('sendTourTick: leere Antwort (kein content, keine QR) → NICHT gerendert', async () => {
    const { ctx, calls } = makeCtx({ sendMessage: async () => makeResp({ content: '   ', quick_replies: [] }) });
    await new TourController(ctx).sendTourTick();
    expect(calls.removed.length).toBe(1); // Loading-Bubble weg
    // Nur die Loading-Bubble wurde je hinzugefügt, keine echte Antwort
    expect(calls.bot.every((b) => b.loading === true)).toBe(true);
  });

  it('applyTourState: aktive Tour → Flag "1"; fehlende Tour → Flag gelöscht', () => {
    const { ctx } = makeCtx();
    const tc = new TourController(ctx);
    tc.applyTourState(makeResp({ tour: { active: true, step: 's', group: 'g' } }));
    expect(tc.isTourFlagSet()).toBe(true);
    tc.applyTourState(makeResp({ tour: null }));
    expect(tc.isTourFlagSet()).toBe(false);
  });

  it('tourEnv: page_context nur bei nicht-leerem Kontext', () => {
    const empty = new TourController(makeCtx({ pageContext: () => ({}) }).ctx);
    expect(empty.tourEnv('start')).toEqual({ tour_action: 'start' });
    const full = new TourController(makeCtx({ pageContext: () => ({ nodeId: 'n1' }) }).ctx);
    expect(full.tourEnv('tick')).toEqual({ tour_action: 'tick', page_context: { nodeId: 'n1' } });
  });
});

// Paket 3, T6 (Review 2026-10-03): ein Tour-Aufruf gehört der Sitzung, in der er
// begann. Nach einem Neustart fasst sein Ausgang den frischen Verlauf nicht an
// und gibt das Laden nicht frei — sonst gäbe er die Eingabe mitten in einem
// neuen Zug frei.
describe('TourController nach einem Neustart', () => {
  beforeEach(() => localStorage.clear());

  it('startTour: kein Rendern, keine Freigabe, kein Tour-Merker', async () => {
    let sitzung = 'bb-1';
    const { ctx, calls } = makeCtx({
      sessionId: () => sitzung,
      sendMessage: async () => { sitzung = 'bb-2'; return makeResp({ content: 'Tour' }); },
    });
    const tc = new TourController(ctx);
    await tc.startTour();
    expect(calls.bot.map((b) => b.content)).toEqual(['']);   // nur die Ladeblase
    expect(calls.loading).toEqual([true]);
    expect(tc.isTourFlagSet()).toBe(false);
  });

  it('sendTourTick: kein Rendern, keine Freigabe', async () => {
    let sitzung = 'bb-1';
    const { ctx, calls } = makeCtx({
      sessionId: () => sitzung,
      sendMessage: async () => { sitzung = 'bb-2'; return makeResp({ content: 'Station' }); },
    });
    await new TourController(ctx).sendTourTick();
    expect(calls.bot.map((b) => b.content)).toEqual(['']);
    expect(calls.loading).toEqual([true]);
  });
});

// ── Paket 18E: Spur in der Konsole — die Fehlerart, nie der Text ─────────────
const MARKE = 'KANARIE7Q';
const ausgabe = (spy: { mock: { calls: unknown[][] } }): string =>
  spy.mock.calls.flat().map(String).join(' ');

describe('Paket 18E: Spur der Tour', () => {
  afterEach(() => vi.restoreAllMocks());

  it('startTour warnt mit der Fehlerart, nie mit dem Text', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const { ctx } = makeCtx({ sendMessage: async () => { throw new Error(MARKE); } });
    await new TourController(ctx).startTour();
    expect(warn).toHaveBeenCalledTimes(1);
    expect(ausgabe(warn)).toContain('Error');
    expect(ausgabe(warn)).not.toContain(MARKE);
  });

  it('ein gescheiterter Tour-Tick steht auf DEBUG', async () => {
    const debug = vi.spyOn(console, 'debug').mockImplementation(() => {});
    const { ctx } = makeCtx({ sendMessage: async () => { throw new Error(MARKE); } });
    await new TourController(ctx).sendTourTick();
    expect(debug).toHaveBeenCalledTimes(1);
    expect(ausgabe(debug)).toContain('Error');
    expect(ausgabe(debug)).not.toContain(MARKE);
  });
});

// ── Paket 19, Audit 2026-10-31 M-15: der POST der Tour läuft in eine Frist ───
describe('TourController — Frist (Paket 19)', () => {
  afterEach(() => vi.restoreAllMocks());

  it('startTour: Frist abgelaufen → „veraltet“-Satz, Laden frei', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const frist = Object.assign(new Error('frist'), { name: 'StreamStaleError' });
    const { ctx, calls } = makeCtx({ sendMessage: async () => { throw frist; } });
    await new TourController(ctx).startTour();
    expect(calls.bot.at(-1)?.content).toBe(DE['error.stale']);
    expect(calls.loading).toEqual([true, false]);
  });
});
