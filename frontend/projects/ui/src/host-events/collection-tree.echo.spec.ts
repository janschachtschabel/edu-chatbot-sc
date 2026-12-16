// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { ModulKontext } from '@boerdi/ui-module/_vertrag/ui-block';
import { EntwurfZustand } from '@boerdi/ui-module/ui-strukturentwurf/entwurf-zustand';

import type { ChatMessage } from '../grouping/message-types';
import { CollectionTreeBruecke, type CollectionTreeDeps, ENTPRELLUNG_MS, schluessel, standDaten } from './collection-tree';
import faelle from './testdaten/redaktion-rueckweg.json';

/**
 * TV-8 (Review 2, MAJOR 1): Echo nach einer Übernahme aus der Redaktion. Die Fixture ist die echte
 * Ausgabe des Rückwegs (`aus_redaktion`, erzeugt und geprüft von
 * `backend/tests/test_ui_strukturentwurf_redaktion.py::test_echo_fixture_fuer_das_widget_ist_aktuell`):
 * die Redaktion benennt einen Punkt um, ohne `cm:title` anzupassen, lässt einen Kurztitel weg und trägt
 * einen nur als Property. Das Modul nimmt den Stand an und meldet ihn zurück — derselbe Stand darf
 * keinen neuen Vorschlag (`revision + 1`) auslösen.
 */
type Fall = { basis: Record<string, unknown>; daten: Record<string, unknown> };
const FAELLE = faelle as unknown as Record<string, Fall>;
const KONTEXT = { blockId: 'b1', sprache: 'de', nurLesen: false } as unknown as ModulKontext;

function nachricht(daten: Record<string, unknown>): ChatMessage {
  return {
    id: 'm1', sender: 'bot', text: '',
    ui: { ui_bloecke: [{ block_id: 'b1', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen', daten }] },
  } as unknown as ChatMessage;
}

describe('Themenbaum-Brücke — kein Echo nach der Übernahme (echte Backend-Ausgabe)', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  for (const [name, fall] of Object.entries(FAELLE)) {
    it(`${name}: das Modul meldet den übernommenen Stand unverändert zurück`, async () => {
      const zustand = new EntwurfZustand(() => undefined);
      zustand.eingaben(fall.basis, KONTEXT);
      const msgs = { wert: [nachricht(fall.basis)] };
      const deps: CollectionTreeDeps = {
        aktiv: () => true,
        element: () => document.body,
        sessionId: () => 'bb-1',
        messages: () => msgs.wert,
        vorschlag: vi.fn(async () => ({})),
        ausRedaktion: vi.fn(async () => ({ daten: fall.daten, hinweise: [] })),
        blockErsetzen: vi.fn((_m: string, _b: string, daten: Record<string, unknown>) => {
          msgs.wert = [nachricht(daten)];
          zustand.eingaben(daten, KONTEXT);          // das Modul nimmt den Stand an (Zähler steigt)
        }),
        neuerEntwurf: vi.fn(async () => null),
      };
      const bruecke = new CollectionTreeBruecke(deps);
      bruecke.melden('m1', 'b1', zustand.antwortDaten(false), 'update');
      await vi.advanceTimersByTimeAsync(ENTPRELLUNG_MS);
      expect(deps.vorschlag).toHaveBeenCalledTimes(1);

      expect(await bruecke.bestaetigen({ proposal_id: 'b1', based_on_revision: 1, tree: {} })).toEqual({ ok: true });
      expect(deps.blockErsetzen).toHaveBeenCalledTimes(1);
      const zurueck = zustand.antwortDaten(false);
      expect(schluessel(standDaten(zurueck))).toBe(schluessel(standDaten(fall.daten)));
      bruecke.melden('m1', 'b1', zurueck, 'update');
      await vi.advanceTimersByTimeAsync(ENTPRELLUNG_MS);
      expect(deps.vorschlag).toHaveBeenCalledTimes(1);   // kein neuer Vorschlag
    });
  }
});
