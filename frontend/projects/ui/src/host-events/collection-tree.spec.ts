// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { ChatMessage } from '../grouping/message-types';
import {
  COLLECTION_TREE_PROPOSED, CollectionTreeBruecke, type CollectionTreeDeps, type CollectionTreeUmschlag,
  ENTPRELLUNG_MS, mitUebernahme, neuerOffenerEntwurf, standDaten,
} from './collection-tree';

/** TV-5: die Blockdaten sind der Baum v2 — mit Kurztitel, Sammlung und Rolle (Nutzer 15.12.). */
const ROLLE = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';
const SAMMLUNG = '11111111-2222-4333-8444-555555555555';
const DATEN = {
  metadata: { title: 'Brüche', generation: { frame: { discipline_uri: [] }, boerdi: { quelle: 'ki' } } },
  collection: [{ key: 'k1', title: 'Grundlagen', shorttitle: 'Grundl.', nodeId: SAMMLUNG,
    properties: { 'ccm:educationalintendedenduserrole': [ROLLE] } }],
};
/** Derselbe Stand mit anderem Titel. */
const mit = (title: string) => ({ ...DATEN, metadata: { ...DATEN.metadata, title } });
const BAUM = { metadata: { title: 'Brüche' }, collection: [{ key: 'k1', title: 'Grundlagen' }] };

function nachricht(status = 'offen', ablauf: unknown = null): ChatMessage {
  return {
    id: 'm1', sender: 'bot', text: '',
    ui: {
      ablauf,
      ui_bloecke: [{ block_id: 'b1', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status, daten: DATEN }],
    },
  } as unknown as ChatMessage;
}

interface Aufbau {
  bruecke: CollectionTreeBruecke;
  deps: CollectionTreeDeps;
  element: HTMLElement;
  gefeuert: CollectionTreeUmschlag[];
  msgs: { wert: ChatMessage[] };
  aktiv: { wert: boolean };
}

function aufbau(): Aufbau {
  const element = document.createElement('div');
  document.body.appendChild(element);
  const gefeuert: CollectionTreeUmschlag[] = [];
  document.body.addEventListener(COLLECTION_TREE_PROPOSED, (e) => gefeuert.push((e as CustomEvent).detail));
  const msgs = { wert: [nachricht()] };
  const aktiv = { wert: true };
  const deps: CollectionTreeDeps = {
    aktiv: () => aktiv.wert,
    element: () => element,
    sessionId: () => 'bb-1',
    messages: () => msgs.wert,
    vorschlag: vi.fn(async () => BAUM),
    ausRedaktion: vi.fn(async () => ({ daten: mit('Neu'), hinweise: ['h'] })),
    blockErsetzen: vi.fn(),
    neuerEntwurf: vi.fn(async () => null),
  };
  return { bruecke: new CollectionTreeBruecke(deps), deps, element, gefeuert, msgs, aktiv };
}

async function warten(ms = ENTPRELLUNG_MS): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
}

describe('CollectionTreeBruecke', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    vi.useRealTimers();
    document.body.innerHTML = '';
  });

  it('meldet einen neuen offenen Entwurf entprellt, und das Ereignis erreicht document.body', async () => {
    const a = aufbau();
    a.bruecke.neueBloecke(a.msgs.wert);
    expect(a.gefeuert).toHaveLength(0);
    await warten();
    expect(a.gefeuert).toEqual([{
      type: 'boerdi.collection-tree', version: 1, proposal_id: 'b1', revision: 1, intent: 'update',
      in_ablauf: false, tree: BAUM,
    }]);
    a.bruecke.neueBloecke(a.msgs.wert);           // derselbe Block nicht zweimal
    await warten();
    expect(a.gefeuert).toHaveLength(1);
  });

  it('feuert aus dem Shadow-DOM bis document.body (composed)', async () => {
    const a = aufbau();
    const wirt = document.createElement('div');
    document.body.appendChild(wirt);
    const innen = document.createElement('span');
    wirt.attachShadow({ mode: 'open' }).appendChild(innen);
    (a.deps as { element: () => HTMLElement }).element = () => innen;
    a.bruecke.melden('m1', 'b1', DATEN, 'edit');
    await warten(0);
    expect(a.gefeuert).toHaveLength(1);
  });

  it('fasst schnelle Änderungen zusammen; edit geht sofort; die Revision zählt', async () => {
    const a = aufbau();
    a.bruecke.melden('m1', 'b1', DATEN, 'update');
    a.bruecke.melden('m1', 'b1', mit('B'), 'update');
    await warten();
    expect(a.deps.vorschlag).toHaveBeenCalledTimes(1);
    expect(a.deps.vorschlag).toHaveBeenCalledWith(expect.objectContaining({ metadata: expect.objectContaining({ title: 'B' }) }),
      expect.anything());
    a.bruecke.melden('m1', 'b1', DATEN, 'edit');
    await warten(0);
    expect(a.gefeuert.map((u) => [u.revision, u.intent])).toEqual([[1, 'update'], [2, 'edit']]);
  });

  it('trägt in_ablauf und lässt Antwort- und Systemfelder weg', async () => {
    const a = aufbau();
    a.msgs.wert = [nachricht('offen', { id: 'themenbaum', status: 'wartet_person', teile: [] })];
    a.bruecke.melden('m1', 'b1', { ...mitUebernahme(DATEN, { zaehler: 1 }), uebernommen: false, bearbeitet: true }, 'edit');
    await warten(0);
    expect(a.gefeuert[0].in_ablauf).toBe(true);
    expect(a.deps.vorschlag).toHaveBeenCalledWith(DATEN, expect.anything());
  });

  it('ohne Attribut: kein Ereignis, kein Rückweg', async () => {
    const a = aufbau();
    a.aktiv.wert = false;
    a.bruecke.neueBloecke(a.msgs.wert);
    a.bruecke.melden('m1', 'b1', DATEN, 'edit');
    await warten();
    expect(a.deps.vorschlag).not.toHaveBeenCalled();
    expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: false, grund: 'aus' });
  });

  it('ein Fehler der Umwandlung bleibt still (nur Warnung, kein Ereignis)', async () => {
    const a = aufbau();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    (a.deps.vorschlag as ReturnType<typeof vi.fn>).mockRejectedValueOnce(Object.assign(new Error('x'), { status: 422 }));
    a.bruecke.melden('m1', 'b1', DATEN, 'edit');
    await warten(0);
    expect(a.gefeuert).toHaveLength(0);
    expect(warn).toHaveBeenCalledWith(expect.any(String), 'HTTP 422');
  });

  describe('Rückweg', () => {
    it('setzt einen offenen Block an Ort und Stelle, mit wachsendem Zähler — beliebig oft', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: true });
      expect(a.deps.ausRedaktion).toHaveBeenCalledWith(DATEN, BAUM, expect.anything());
      expect(a.deps.blockErsetzen).toHaveBeenLastCalledWith('m1', 'b1',
        mitUebernahme(mit('Neu'), { quelle: 'redaktion', zaehler: 1, hinweise: ['h'] }));
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      const zweiter = (a.deps.blockErsetzen as ReturnType<typeof vi.fn>).mock.calls[1][2];
      expect(zweiter.metadata.generation.boerdi.uebernahme.zaehler).toBe(2);
      // Kurztitel, Sammlung und Rolle bleiben im Datenstrom (Nutzer 15.12.)
      expect(zweiter.collection[0]).toMatchObject({ shorttitle: 'Grundl.', nodeId: SAMMLUNG,
        properties: { 'ccm:educationalintendedenduserrole': [ROLLE] } });
      // Basis des zweiten Rückwegs ist der übernommene Stand
      expect((a.deps.ausRedaktion as ReturnType<typeof vi.fn>).mock.calls[1][0]).toEqual(mit('Neu'));
    });

    it('zählt ab dem Zähler, den der Server dem Block mitgab — sonst übernähme das Modul nichts', async () => {
      const a = aufbau();
      const msg = nachricht();
      (msg.ui!.ui_bloecke![0] as { daten: unknown }).daten = mitUebernahme(DATEN, { quelle: 'redaktion', zaehler: 4 });
      a.msgs.wert = [msg];
      // zuerst meldet das Modul (ohne Systemfelder), wie nach dem Laden aus dem Verlauf
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      expect(a.deps.blockErsetzen).toHaveBeenLastCalledWith('m1', 'b1',
        mitUebernahme(mit('Neu'), { quelle: 'redaktion', zaehler: 5, hinweise: ['h'] }));
    });

    it('sendet das Echo des übernommenen Stands nicht zurück', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      a.bruecke.melden('m1', 'b1', { ...mit('Neu'), bearbeitet: true }, 'update');
      await warten();
      expect(a.gefeuert).toHaveLength(1);
      a.bruecke.melden('m1', 'b1', mit('Neuer'), 'update');
      await warten();
      expect(a.gefeuert).toHaveLength(2);
    });

    it('Review MAJOR 2: ohne Änderung (Neuzeichnen, Echo mit leeren kinder) geht nichts hinaus', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'update');
      await warten();
      a.bruecke.melden('m1', 'b1', { ...DATEN, bearbeitet: true }, 'update');
      await warten();
      expect(a.gefeuert).toHaveLength(1);
      (a.deps.ausRedaktion as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
        daten: { ...mit('Neu'), collection: [{ ...DATEN.collection[0], subcollections: [], contents: [] }] }, hinweise: [] });
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      a.bruecke.melden('m1', 'b1', mit('Neu'), 'update');
      await warten();
      expect(a.gefeuert).toHaveLength(1);
      expect(a.deps.vorschlag).toHaveBeenCalledTimes(1);
    });

    it('eine laufende Entprell-Uhr endet mit der Übernahme', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.bruecke.melden('m1', 'b1', mit('Zwischen'), 'update');
      await a.bruecke.bestaetigen({ proposal_id: 'b1', based_on_revision: 1, tree: BAUM });
      await warten();
      expect(a.gefeuert).toHaveLength(1);
    });

    it('meldet nur Blöcke des Strukturentwurfs', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'anderer', DATEN, 'edit');
      await warten(0);
      expect(a.gefeuert).toHaveLength(0);
    });

    it('ist der Block nicht mehr offen, öffnet ein neuer Entwurf', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.msgs.wert = [nachricht('veraltet')];
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: true });
      expect(a.deps.blockErsetzen).not.toHaveBeenCalled();
      expect(a.deps.neuerEntwurf).toHaveBeenCalledWith(mit('Neu'));
    });

    it('Review MAJOR 4: weitere Bäume zum geschlossenen Vorschlag gehen an den Nachfolger', async () => {
      const a = aufbau();
      let fertig!: (id: string | null) => void;
      (a.deps.neuerEntwurf as ReturnType<typeof vi.fn>).mockImplementationOnce(() => new Promise((ok) => { fertig = ok; }));
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.msgs.wert = [nachricht('veraltet')];
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      // solange der neue Entwurf entsteht, kein zweiter Zug
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: false, grund: 'wartet' });
      // ein fremder neuer Entwurf ist NICHT der Nachfolger (Nach-Review MAJOR 2)
      const fremd = { id: 'm3', sender: 'bot', text: '', ui: { ablauf: null, ui_bloecke: [
        { block_id: 'ki', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen', daten: DATEN }] } } as unknown as ChatMessage;
      const neu = { id: 'm2', sender: 'bot', text: '', ui: { ablauf: null, ui_bloecke: [
        { block_id: 'b2', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen', daten: DATEN }] } } as unknown as ChatMessage;
      a.msgs.wert = [nachricht('veraltet'), fremd, neu];
      a.bruecke.neueBloecke(a.msgs.wert);
      fertig('b2');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: true });
      expect(a.deps.neuerEntwurf).toHaveBeenCalledTimes(1);
      expect(a.deps.blockErsetzen).toHaveBeenCalledWith('m2', 'b2', expect.objectContaining({ metadata: expect.objectContaining({ title: 'Neu' }) }));
    });

    it('Nach-Review MAJOR 2: entsteht kein neuer Entwurf, endet das Warten', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.msgs.wert = [nachricht('veraltet')];
      await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: true });
      expect(a.deps.neuerEntwurf).toHaveBeenCalledTimes(2);
    });

    it('TV-8 (Review, NIT 10): nur Entwürfe version 2 — ein alter Block (@1) gilt nicht als Entwurf', () => {
      const alt = { ...nachricht(), id: 'm9', ui: { ablauf: null, ui_bloecke: [
        { block_id: 'v1', modul: 'ui_strukturentwurf', version: 1, art: 'abfragen', status: 'offen', daten: DATEN }] } } as unknown as ChatMessage;
      expect(neuerOffenerEntwurf([alt], new Set())).toBeNull();
      const a = aufbau();
      a.msgs.wert = [alt];
      a.bruecke.neueBloecke([alt]);
      a.bruecke.melden('m9', 'v1', DATEN, 'edit');
      expect(a.deps.vorschlag).not.toHaveBeenCalled();
    });

    it('neuerOffenerEntwurf nimmt nur Nachrichten nach dem Start', () => {
      const alt = nachricht();
      expect(neuerOffenerEntwurf([alt], new Set(['m1']))).toBeNull();
      expect(neuerOffenerEntwurf([alt], new Set())).toBe('b1');
    });

    it('Review MINOR 7: bearbeitet die Person währenddessen, ist der Baum veraltet', async () => {
      const a = aufbau();
      let freigeben!: () => void;
      (a.deps.ausRedaktion as ReturnType<typeof vi.fn>).mockImplementationOnce(() => new Promise((ok) => {
        freigeben = () => ok({ daten: mit('Neu'), hinweise: [] });
      }));
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      const lauf = a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM });
      await warten(0);
      a.bruecke.melden('m1', 'b1', mit('Eigene Änderung'), 'update');
      freigeben();
      expect(await lauf).toEqual({ ok: false, grund: 'veraltet' });
      expect(a.deps.blockErsetzen).not.toHaveBeenCalled();
    });

    it('based_on_revision älter als der jüngste Vorschlag ist veraltet', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.bruecke.melden('m1', 'b1', mit('Zwei'), 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', based_on_revision: 1, tree: BAUM }))
        .toEqual({ ok: false, grund: 'veraltet' });
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', based_on_revision: 2, tree: BAUM }))
        .toEqual({ ok: true });
    });

    it('ohne proposal_id gilt der jüngste Vorschlag (RE-8a)', async () => {
      const a = aufbau();
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ tree: BAUM })).toEqual({ ok: true });
    });

    it.each([
      [{ proposal_id: 'fremd', tree: BAUM }, 'unbekannt'],
      [{ proposal_id: 'b1' }, 'ungueltig'],
      [{ proposal_id: 'b1', tree: [] }, 'ungueltig'],
      ['text', 'ungueltig'],
      [{ proposal_id: 7, tree: BAUM }, 'unbekannt'],
    ])('verwirft %j als %s', async (detail, grund) => {
      const a = aufbau();
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen(detail)).toEqual({ ok: false, grund });
      expect(a.deps.ausRedaktion).not.toHaveBeenCalled();
    });

    it('meldet eine Ablehnung der Prüfung als abgelehnt', async () => {
      const a = aufbau();
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      (a.deps.ausRedaktion as ReturnType<typeof vi.fn>).mockRejectedValueOnce(Object.assign(new Error('x'), { status: 422 }));
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: false, grund: 'abgelehnt' });
      expect(a.deps.blockErsetzen).not.toHaveBeenCalled();
    });

    it('TV-8 (Review 2, MINOR 6): 413 (Baum über 1 000 000 Bytes) ist abgelehnt, nicht fehler', async () => {
      const a = aufbau();
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      (a.deps.ausRedaktion as ReturnType<typeof vi.fn>).mockRejectedValueOnce(Object.assign(new Error('x'), { status: 413 }));
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: false, grund: 'abgelehnt' });
    });

    it('TV-8 (Review 2, MINOR 5): ein Stand über dem Deckel geht nicht hinaus (sonst 413)', async () => {
      const a = aufbau();
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      const gross = { ...DATEN, metadata: { ...DATEN.metadata, description: 'ä'.repeat(500_001) } };
      a.bruecke.melden('m1', 'b1', gross, 'edit');
      await warten(0);
      expect(a.deps.vorschlag).not.toHaveBeenCalled();
      expect(a.gefeuert).toHaveLength(0);
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      expect(a.deps.vorschlag).toHaveBeenCalledTimes(1);
    });

    it('nach dem Zurücksetzen der Sitzung gilt kein alter Vorschlag', async () => {
      const a = aufbau();
      vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      a.bruecke.melden('m1', 'b1', DATEN, 'edit');
      await warten(0);
      a.bruecke.zuruecksetzen();
      expect(await a.bruecke.bestaetigen({ proposal_id: 'b1', tree: BAUM })).toEqual({ ok: false, grund: 'unbekannt' });
    });
  });

  it('standDaten lässt nur Antwort- und Systemfelder weg (TV-5: die Systemfelder unter boerdi)', () => {
    expect(standDaten({ a: 1, uebernommen: true, bearbeitet: true })).toEqual({ a: 1 });
    const voll = mitUebernahme({ ...DATEN, uebernommen: true, bearbeitet: false }, { zaehler: 3 });
    (voll['metadata'] as { generation: { boerdi: Record<string, unknown> } }).generation.boerdi['gelesen'] = [{ name: 'x' }];
    expect(standDaten(voll)).toEqual(DATEN);
  });

  it('Nutzer 15.12. (TV-5): Kurztitel, Sammlung und Rolle gehen unverändert an den Vorschlag', async () => {
    const a = aufbau();
    a.bruecke.melden('m1', 'b1', { ...DATEN, uebernommen: false, bearbeitet: true }, 'edit');
    await warten(0);
    const [gesendet] = (a.deps.vorschlag as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(gesendet.collection[0]).toEqual(DATEN.collection[0]);
  });
});
