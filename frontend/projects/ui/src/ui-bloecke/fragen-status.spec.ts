import { describe, expect, it } from 'vitest';

import type { UiBlock } from '@boerdi/ui-module';

import type { ChatMessage } from '../grouping/message-types';
import { alsBeantwortet, FragenSchluss, freigabeWiederOffen, offeneFragenSchliessen, wiederOffen } from './fragen-status';

/**
 * Paket U1-d1: der Zustand abfragender Blöcke im Widget. Der Server schließt die offene Frage mit
 * jedem Zug der Person; das Widget zieht sofort nach, statt erst nach dem Neuladen (dort leitet
 * der Verlauf denselben Zustand ab).
 */
function frage(block_id: string, status: UiBlock['status'] = 'offen'): UiBlock {
  return { block_id, modul: 'ui_entscheidung', version: 1, art: 'abfragen', daten: {}, text: '', status };
}

function bot(id: string, bloecke: UiBlock[]): ChatMessage {
  return { id, sender: 'bot', content: '', timestamp: new Date(0), ui: { ui_bloecke: bloecke } };
}

const ANZEIGE: UiBlock = { block_id: 'b0000009', modul: 'ui_linkbox', version: 1, art: 'anzeigen',
  daten: {}, text: '', status: 'nur_anzeige' };

describe('alsBeantwortet', () => {
  it('setzt genau den Block der Nachricht auf beantwortet, mit Antwort', () => {
    const msgs = [bot('m1', [frage('b0000001')]), bot('m2', [frage('b0000001')])];
    const neu = alsBeantwortet(msgs, 'm2', 'b0000001', { gewaehlt: ['a'] });
    expect(neu[0]).toBe(msgs[0]);                       // unberührt, gleiche Identität
    expect(neu[1].ui!.ui_bloecke![0]).toMatchObject({ status: 'beantwortet', antwort: { gewaehlt: ['a'] } });
  });

  it('lässt einen schon geschlossenen Block, wie er ist', () => {
    const msgs = [bot('m1', [frage('b0000001', 'veraltet')])];
    expect(alsBeantwortet(msgs, 'm1', 'b0000001', { gewaehlt: ['a'] })[0]).toBe(msgs[0]);
  });
});

describe('wiederOffen (Review U1-d1)', () => {
  it('macht die lokal beantwortete Frage wieder offen, ohne Antwort', () => {
    const msgs = alsBeantwortet([bot('m1', [frage('b0000001')])], 'm1', 'b0000001', { gewaehlt: ['a'] });
    const block = wiederOffen(msgs, 'm1', 'b0000001')[0].ui!.ui_bloecke![0];
    expect(block.status).toBe('offen');
    expect(block.antwort ?? null).toBeNull();
  });

  it('lässt veraltete und fremde Blöcke, wie sie sind', () => {
    const msgs = [bot('m1', [frage('b0000001', 'veraltet')]), bot('m2', [frage('b0000002', 'beantwortet')])];
    expect(wiederOffen(msgs, 'm1', 'b0000001')).toBe(msgs);
    expect(wiederOffen(msgs, 'm1', 'b0000002')).toBe(msgs);
  });
});

describe('freigabeWiederOffen (Review UE-E, Befund 1)', () => {
  const box = (block_id: string, id: string, ablauf = 'themenbaum'): UiBlock => ({
    block_id, modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen', text: '', status: 'nur_anzeige',
    daten: { art: 'schreib_vorschau', freigabe: { ablauf, id } },
  });

  it('öffnet genau die Box mit dieser Kennung; alles andere bleibt veraltet', () => {
    const msgs = offeneFragenSchliessen([
      bot('m1', [frage('b0000001'), box('b0000002', 'f1')]),
      bot('m2', [box('b0000003', 'f2'), box('b0000004', 'f1', 'anderer')]),
    ]);
    const neu = freigabeWiederOffen(msgs, 'themenbaum', 'f1');
    expect(neu[0].ui!.ui_bloecke!.map((b) => b.status)).toEqual(['veraltet', 'nur_anzeige']);
    expect(neu[1]).toBe(msgs[1]);
  });
});

describe('offeneFragenSchliessen', () => {
  it('macht jede noch offene Frage veraltet — anzeigende und beantwortete bleiben', () => {
    const beantwortet = { ...frage('b0000002', 'beantwortet'), antwort: { gewaehlt: ['x'] } };
    const msgs = [bot('m1', [frage('b0000001'), ANZEIGE]), bot('m2', [beantwortet]),
      { id: 'u1', sender: 'user', content: 'x', timestamp: new Date(0) } as ChatMessage];
    const neu = offeneFragenSchliessen(msgs);
    expect(neu[0].ui!.ui_bloecke!.map((b) => b.status)).toEqual(['veraltet', 'nur_anzeige']);
    expect(neu[1]).toBe(msgs[1]);
    expect(neu[2]).toBe(msgs[2]);
  });

  it('ohne offene Frage bleibt die Liste dieselbe', () => {
    const msgs = [bot('m1', [ANZEIGE])];
    expect(offeneFragenSchliessen(msgs)).toBe(msgs);
  });
});

describe('FragenSchluss — was ein Zug schloss, der nie ankam', () => {
  function aufbau(...bloecke: UiBlock[]) {
    const s = { msgs: [bot('m1', bloecke)], sitzung: 's1' };
    const schluss = new FragenSchluss((u) => { s.msgs = u(s.msgs); }, () => s.sitzung);
    return { s, schluss, status: () => s.msgs[0].ui!.ui_bloecke!.map((b) => b.status) };
  }

  it('öffnet genau die Blöcke wieder, die dieser Zug schloss — mit ihrem Stand davor', () => {
    const freigabe = { ...ANZEIGE, block_id: 'f1', modul: 'ui_inhaltsrahmen', daten: { freigabe: { id: 'x' } } };
    const { schluss, status } = aufbau(frage('a'), frage('b', 'veraltet'), freigabe);
    const oeffnen = schluss.schliessen();
    expect(status()).toEqual(['veraltet', 'veraltet', 'veraltet']);
    oeffnen();
    expect(status()).toEqual(['offen', 'veraltet', 'nur_anzeige']);
  });

  it('öffnet nichts mehr, wenn inzwischen ein späterer Zug lief', () => {
    const { schluss, status } = aufbau(frage('a'));
    const oeffnen = schluss.schliessen();
    schluss.schliessen();
    oeffnen();
    expect(status()).toEqual(['veraltet']);
  });

  it('öffnet nichts in einer anderen Sitzung', () => {
    const { s, schluss, status } = aufbau(frage('a'));
    const oeffnen = schluss.schliessen();
    s.sitzung = 's2';
    oeffnen();
    expect(status()).toEqual(['veraltet']);
  });
});

describe('offeneFragenSchliessen — Freigabe-Box (Paket N4)', () => {
  const box = (daten: Record<string, unknown>): UiBlock => ({
    block_id: 'b0000010', modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen', daten, text: '',
    status: 'nur_anzeige',
  });

  it('macht die Freigabe-Box mit dem nächsten Zug zur Quittung (wie der Verlauf)', () => {
    const msgs = [bot('m1', [box({ art: 'schreib_vorschau', freigabe: { id: 'x' } })])];
    expect(offeneFragenSchliessen(msgs)[0].ui!.ui_bloecke![0].status).toBe('veraltet');
  });

  it('lässt einen gewöhnlichen Inhaltsrahmen stehen', () => {
    const msgs = [bot('m1', [box({ art: 'dokument' })])];
    expect(offeneFragenSchliessen(msgs)).toBe(msgs);
  });
});
