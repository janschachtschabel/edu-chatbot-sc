import { describe, expect, it } from 'vitest';

import { ChatMessage } from '../grouping/message-types';
import { parseActionQuickReply } from '../chips/action-qr';
import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { EN } from '../i18n/en';
import { WelcomeContext, WelcomeMessage } from './welcome-message';

/**
 * Feste Startnachricht (2026-10-01 aus `lifecycle.ts` gelöst). Die Anzeige selbst
 * pinnt `lifecycle.spec`; hier der Austausch beim Sprachwechsel (Paket 1, T2):
 * bis dahin blieb die deutsche Begrüßung stehen, obwohl die Oberfläche englisch war.
 */
const ZEIT = new Date(0);

function make(over: Partial<WelcomeContext> = {}) {
  const zustand = { gruss: 'Hallo', chips: ['A'], user: false };
  let msgs: ChatMessage[] = [];
  let n = 0;
  const ctx: WelcomeContext = {
    greeting: () => zustand.gruss,
    startReplies: () => zustand.chips,
    showWelcome: () => true,
    t: createTranslator(DE, DE),
    addBotMessage: (content, _laedt, _karten, quickReplies) => {
      const id = `m${++n}`;
      msgs = [...msgs, { id, sender: 'bot', content, quickReplies, timestamp: ZEIT }];
      return id;
    },
    updateMessages: (f) => { msgs = f(msgs); },
    hasUserMessages: () => zustand.user,
    ...over,
  };
  return {
    wm: new WelcomeMessage(ctx), zustand,
    msgs: () => msgs, setMsgs: (m: ChatMessage[]) => { msgs = m; },
  };
}

describe('WelcomeMessage.relocalize (Paket 1, T2)', () => {
  it('tauscht die Startnachricht samt Chips, solange sie allein steht', () => {
    const { wm, zustand, msgs } = make();
    wm.show();
    zustand.gruss = 'Hello';
    zustand.chips = ['B'];
    wm.relocalize();
    expect(msgs().map((m) => [m.content, m.quickReplies])).toEqual([['Hello', ['B']]]);
  });

  it('nach der ersten Frage bleibt der Verlauf, wie er ist', () => {
    const { wm, zustand, msgs } = make();
    wm.show();
    zustand.user = true;
    zustand.gruss = 'Hello';
    wm.relocalize();
    expect(msgs().map((m) => m.content)).toEqual(['Hallo']);
  });

  it('steht schon mehr als die Startnachricht da (etwa ein Ablauf-Schritt), bleibt alles', () => {
    const { wm, zustand, msgs, setMsgs } = make();
    wm.show();
    setMsgs([...msgs(), { id: 'schritt', sender: 'bot', content: 'Schritt', timestamp: ZEIT }]);
    zustand.gruss = 'Hello';
    wm.relocalize();
    expect(msgs().map((m) => m.content)).toEqual(['Hallo', 'Schritt']);
  });

  it('der Kontext-Gruß des Backends bleibt stehen — ihn speichert der Server', () => {
    const { wm, zustand, msgs, setMsgs } = make();
    setMsgs([{ id: 'ctx', sender: 'bot', content: 'Du bist auf …', timestamp: ZEIT }]);
    zustand.gruss = 'Hello';
    wm.relocalize();
    expect(msgs().map((m) => m.content)).toEqual(['Du bist auf …']);
  });

  it('ohne show-welcome gibt es nichts zu tauschen', () => {
    const { wm, zustand, msgs } = make({ showWelcome: () => false });
    wm.show();
    zustand.gruss = 'Hello';
    wm.relocalize();
    expect(msgs()).toEqual([]);
  });
});

describe('WelcomeMessage — Führungs-Chips (AS-7b, Review Befund 3)', () => {
  const F = '__action__|Führung|ablauf_starten|{"ablauf":"fuehrung"}';

  it('stehen vor den Studio-Chips', () => {
    const { wm, msgs } = make({ fuehrungsChips: () => [F] });
    wm.show();
    expect(msgs()[0].quickReplies).toEqual([F, 'A']);
  });

  it('verdrängen die Vorgabe-Chips nicht, wenn das Studio keine hat', () => {
    const { wm, msgs, zustand } = make({ fuehrungsChips: () => [F] });
    zustand.chips = [];
    wm.show();
    const chips = msgs()[0].quickReplies ?? [];
    expect(chips[0]).toBe(F);
    expect(chips.length).toBe(5);   // dazu die vier Vorgaben
  });
});

describe('WelcomeMessage — eingebauter Führungs-Chip (Review Tour-Rückbau)', () => {
  // Scheitert `/guide-mode`, greifen die Vorgabe-Chips. Der Führungs-Chip darunter startete als
  // Text nichts Verlässliches (englisch traf er keine Wendung der Führung) — er ist dieselbe
  // Direktaktion wie der Eulen-Kopf (`startFuehrung`).
  for (const [sprache, katalog] of [['de', DE], ['en', EN]] as const) {
    it(`startet den Ablauf „fuehrung“ per Direktaktion (${sprache})`, () => {
      const { wm, msgs, zustand } = make({ t: createTranslator(katalog, DE) });
      zustand.chips = [];
      wm.show();
      const chips = msgs()[0].quickReplies ?? [];
      expect(chips.length).toBe(4);
      expect(parseActionQuickReply(chips[2])).toEqual({
        label: katalog['greeting.reply.tour'], action: 'ablauf_starten',
        params: { ablauf: 'fuehrung', chip: true },
      });
      // die übrigen Vorgaben bleiben Text
      expect(chips.filter((c) => parseActionQuickReply(c))).toHaveLength(1);
    });
  }
});
