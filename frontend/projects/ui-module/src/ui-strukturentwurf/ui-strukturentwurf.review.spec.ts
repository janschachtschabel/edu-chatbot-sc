// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { CollectionTreeBruecke, type CollectionTreeDeps, mitUebernahme } from '@boerdi/ui/host-events/collection-tree';

import type { ModulKontext } from '../_vertrag/ui-block';
import type { EntwurfDaten } from './entwurf-export';
import { definiere, ELEMENT, UiStrukturentwurfElement, VORMERKEN_MS } from './ui-strukturentwurf.element';

/** Review der Baum-Module (25.12.2026): Übernahme, Rollen, Eingabemethode, Größe, Rückgängig. */
const KONTEXT: ModulKontext = {
  blockId: 'b1', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null,
};
type Angaben = NonNullable<NonNullable<EntwurfDaten['metadata']['generation']>['boerdi']>['knoten'];
const daten = (titel: readonly string[], knoten?: Angaben, description?: string): Record<string, unknown> => ({
  metadata: { title: 'Optik', ...(description ? { description } : {}), generation: { boerdi: { quelle: 'ki', ...(knoten ? { knoten } : {}) } } },
  collection: titel.map((t, i) => ({ key: `k${i + 1}`, title: t,
    ...(i === 0 ? { subcollections: [{ key: 'k1-1', title: 'Unten' }] } : {}) })),
  unassigned: [],
});

let h: ReturnType<typeof host>;
const host = () => ({ antworten: vi.fn(), vormerken: vi.fn(), herunterladen: vi.fn(), beschaeftigt: vi.fn(() => false) });

function render(d: Record<string, unknown>) {
  definiere();
  h = host();
  const knoten = document.createElement(ELEMENT) as UiStrukturentwurfElement;
  knoten.host = h as never;
  knoten.daten = d;
  knoten.kontext = KONTEXT;
  document.body.append(knoten);
  return { knoten, el: knoten.shadowRoot as ShadowRoot };
}
const titel = (el: ShadowRoot) => [...el.querySelectorAll('.ui-strukturentwurf__titel')].map((t) => t.textContent);
const tat = (el: ShadowRoot, name: string) => el.querySelector<HTMLElement>(`[data-tat="${name}"]`)!;
const eintrag = (el: ShadowRoot, id: string) => el.querySelector<HTMLElement>(`[data-id="${id}"]`)!;
const ansage = (el: ShadowRoot) => el.querySelector('[role="status"]')?.textContent;
const vorgemerkt = () => h.vormerken.mock.calls.at(-1)?.[0];
const druecke = (ziel: HTMLElement, mehr: KeyboardEventInit): KeyboardEvent => {
  const e = new KeyboardEvent('keydown', { bubbles: true, composed: true, cancelable: true, ...mehr });
  ziel.dispatchEvent(e);
  return e;
};
function tippe(el: ShadowRoot, wert: string): void {
  const feld = el.querySelector<HTMLInputElement>('[data-feld="titel"]')!;
  feld.value = wert;
  feld.dispatchEvent(new Event('input', { bubbles: true }));
}

afterEach(() => {
  document.body.innerHTML = '';
  vi.restoreAllMocks();
});

describe('Brücke und Element zusammen: die erste Übernahme kommt an', () => {
  for (const [fall, vomServer] of [['ein Block aus `apply_collection_tree` (Zähler 1)', 1], ['ein Entwurf der KI (ohne Zähler)', 0]] as const) {
    it(fall, async () => {
      const start = vomServer ? mitUebernahme(daten(['Alt']), { quelle: 'redaktion', zaehler: vomServer }) : daten(['Alt']);
      const block = { block_id: 'b1', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen', daten: start };
      const msgs = () => [{ id: 'm1', sender: 'bot', text: '', ui: { ui_bloecke: [{ ...block }] } }] as never;
      let neu = daten(['Aus der Redaktion']);
      const { knoten, el } = render(start);
      const deps: CollectionTreeDeps = {
        aktiv: () => true, element: () => knoten, sessionId: () => 's', messages: msgs,
        vorschlag: async () => ({}), ausRedaktion: async () => ({ daten: neu, hinweise: [] }), neuerEntwurf: async () => null,
        blockErsetzen: (_m, _b, d) => { block.daten = d; knoten.daten = d; },
      };
      const bruecke = new CollectionTreeBruecke(deps);
      // das Modul merkt zuerst vor (ohne Zähler), dann meldet die Shell den Block
      bruecke.melden('m1', 'b1', vorgemerkt(), 'update');
      bruecke.neueBloecke(msgs());
      expect(await bruecke.bestaetigen({ proposal_id: 'b1', tree: {} })).toEqual({ ok: true });
      expect(titel(el)).toEqual(['Aus der Redaktion']);
      expect(vorgemerkt().collection[0].title).toBe('Aus der Redaktion');
      neu = daten(['Zweite']);
      await bruecke.bestaetigen({ proposal_id: 'b1', tree: {} });
      expect(titel(el)).toEqual(['Zweite']);
      bruecke.beenden();
    });
  }
});

describe('Brücke und Element zusammen: bearbeitet, während eine Übernahme läuft', () => {
  /** Eine Übernahme, die erst mit `fertig()` ankommt; die Vormerkungen gehen den Weg der Shell (`modulVormerken`). */
  async function laufend(start: Record<string, unknown>) {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const block = { block_id: 'b1', modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen', daten: start };
    const msgs = () => [{ id: 'm1', sender: 'bot', text: '', ui: { ui_bloecke: [{ ...block }] } }] as never;
    const { knoten, el } = render(start);
    let fertig: () => void = () => undefined;
    const bruecke = new CollectionTreeBruecke({
      aktiv: () => true, element: () => knoten, sessionId: () => 's', messages: msgs, vorschlag: async () => ({}),
      ausRedaktion: () => new Promise((ok) => { fertig = () => ok({ daten: daten(['Aus der Redaktion']), hinweise: [] }); }),
      neuerEntwurf: async () => null, blockErsetzen: (_m, _b, d) => { block.daten = d; knoten.daten = d; },
    });
    h.vormerken.mockImplementation((d, zuGross) => {
      bruecke.melden('m1', 'b1', d, 'update');
      if (zuGross) bruecke.geaendert('b1', zuGross);
    });
    bruecke.neueBloecke(msgs());
    knoten.kontext = { ...KONTEXT };                       // das Modul merkt vor, sobald es geladen ist
    const lauf = bruecke.bestaetigen({ proposal_id: 'b1', tree: {} });
    await vi.advanceTimersByTimeAsync(0);
    return { knoten, el, ergebnis: async () => { fertig(); return lauf; } };
  }
  afterEach(() => vi.useRealTimers());

  it('über den Deckel getippt: die Bearbeitung bleibt, die Übernahme gilt als veraltet', async () => {
    const { el, ergebnis } = await laufend(daten(['Alt'], undefined, 'x'.repeat(999_600)));
    eintrag(el, 'k1').click();
    if (!el.querySelector('[data-feld="titel"]')) tat(el, 'bearbeiten').click();
    tippe(el, 'Von mir ' + 'x'.repeat(150));
    await vi.advanceTimersByTimeAsync(VORMERKEN_MS);
    expect(vorgemerkt()).toBeNull();
    expect(await ergebnis()).toEqual({ ok: false, grund: 'veraltet' });
    expect(titel(el)[0]).toContain('Von mir');
  });

  it('nur ausgewählt, der Entwurf ist schon zu groß: das ist keine Bearbeitung', async () => {
    const { el, ergebnis } = await laufend(daten(['Alt'], undefined, 'x'.repeat(1_000_001)));
    eintrag(el, 'k1').click();
    expect(vorgemerkt()).toBeNull();
    expect(await ergebnis()).toEqual({ ok: true });
  });

  it('ausgehängt: die zurückgenommene Vormerkung ist keine Bearbeitung', async () => {
    const { knoten, ergebnis } = await laufend(daten(['Alt']));
    knoten.remove();
    expect(vorgemerkt()).toBeNull();
    expect(await ergebnis()).toEqual({ ok: true });
  });
});

describe('Rollen: der Baum folgt der Auswahl, nicht dem Tippen', () => {
  /** jsdom misst nicht: der Baum ist 100 px hoch, jede Zeile liegt darunter — jedes Nachrollen setzt `scrollTop`. */
  let gerollt = 0;
  beforeEach(() => {
    gerollt = 0;
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return (this.getAttribute('role') === 'tree' ? { top: 0, bottom: 100 } : { top: 200, bottom: 228 }) as DOMRect;
    });
  });
  function mitBaum() {
    const r = render(daten(['Eins', 'Zwei', 'Drei']));
    Object.defineProperty(r.el.querySelector('[role="tree"]')!, 'scrollTop', { get: () => 0, set: () => { gerollt += 1; } });
    return r;
  }

  it('nach dem Wechsel per Pfeiltaste rollt das Tippen im Titelfeld nicht', () => {
    const { el } = mitBaum();
    eintrag(el, 'k1').focus();
    druecke(eintrag(el, 'k1'), { key: 'ArrowDown' });
    expect(el.activeElement).toBe(eintrag(el, 'k2'));
    druecke(eintrag(el, 'k2'), { key: 'F2' });
    gerollt = 0;
    tippe(el, 'Zwei neu');
    expect(titel(el)).toContain('Zwei neu');
    expect(gerollt).toBe(0);
  });

  it('„Alles auf-/zuklappen“ und ein Klick holen den gewählten Knoten ins Bild', () => {
    const { el } = mitBaum();
    eintrag(el, 'k3').focus();
    gerollt = 0;
    tat(el, 'alles').click();
    expect(gerollt).toBe(1);
    tat(el, 'alles').click();
    expect(gerollt).toBe(2);
    eintrag(el, 'k2').focus();
    eintrag(el, 'k2').click();
    expect(gerollt).toBe(3);
  });

  it('nach dem Aushängen und Einhängen steht der gewählte Knoten wieder im Bild', () => {
    const { knoten } = mitBaum();
    knoten.remove();
    gerollt = 0;
    document.body.append(knoten);
    expect(gerollt).toBe(1);
  });
});

describe('Titelfeld und Eingabemethode', () => {
  for (const [name, mehr] of [['isComposing', { isComposing: true }], ['keyCode 229', { keyCode: 229 }]] as const) {
    it(`Enter und Esc der Eingabemethode (${name}) verlassen weder Feld noch Modul`, () => {
      const { el } = render(daten(['Eins']));
      druecke(eintrag(el, 'k1'), { key: 'F2' });
      const feld = el.querySelector<HTMLElement>('[data-feld="titel"]')!;
      const draussen = vi.fn();
      document.body.addEventListener('keydown', draussen);
      for (const key of ['Enter', 'Escape']) {
        expect(druecke(feld, { key, ...mehr }).defaultPrevented).toBe(false);
        expect(el.activeElement).toBe(feld);
      }
      expect(draussen).not.toHaveBeenCalled();             // Esc schlösse das Chat-Fenster
      document.body.removeEventListener('keydown', draussen);
      druecke(feld, { key: 'Enter' });
      expect(el.activeElement).toBe(eintrag(el, 'k1'));
    });
  }
});

it('Esc der Eingabemethode im Filterfeld klappt die Mehrfachauswahl nicht zu', () => {
  const { el } = render(daten(['Eins']));
  const filter = el.querySelector<HTMLInputElement>('input[type="search"]')!;
  const auf = filter.closest('details')!;
  auf.open = true;
  druecke(filter, { key: 'Escape', isComposing: true });
  expect(auf.open).toBe(true);
  druecke(filter, { key: 'Escape' });
  expect(auf.open).toBe(false);
});

describe('Rückgängig', () => {
  it('nach dem Löschen des letzten Knotens steht der Knopf da; ohne Schritt nicht', () => {
    const { el } = render(daten(['Nur']));
    tat(el, 'loeschen').click();
    expect(tat(el, 'erster')).not.toBeNull();
    tat(el, 'rueckgaengig').focus();
    tat(el, 'rueckgaengig').click();
    expect(titel(el)).toEqual(['Nur']);
    expect(el.activeElement).toBe(tat(el, 'rueckgaengig'));
    const leer = render(daten([]));
    expect(tat(leer.el, 'erster')).not.toBeNull();
    expect(tat(leer.el, 'rueckgaengig')).toBeNull();
  });

  it('nach einer Übernahme: die Angaben je Knoten kommen zurück, der Stand gilt als bearbeitet', () => {
    const angaben: Angaben = { k2: { inhalte_anzahl: 70, url: 'https://example.org/k2' } };
    const { knoten, el } = render(daten(['Eins', 'Zwei'], angaben));
    knoten.daten = mitUebernahme(daten(['Eins'], { k1: { inhalte_anzahl: 5 } }), { quelle: 'redaktion', zaehler: 1 });
    expect(eintrag(el, 'k1').textContent).toContain('5 Inhalte');
    tat(el, 'rueckgaengig').click();
    expect(eintrag(el, 'k2').textContent).toContain('70 Inhalte');
    expect(eintrag(el, 'k1').textContent).not.toContain('5 Inhalte');
    expect(vorgemerkt().metadata.generation.boerdi.knoten).toEqual(angaben);
    expect(vorgemerkt().bearbeitet).toBe(true);
    // die Antwort trägt den Stand der Person — auch nur lesend stehen ihre Zahlen da
    knoten.kontext = { ...KONTEXT, nurLesen: true, antwort: { ...vorgemerkt(), uebernommen: true } };
    expect(eintrag(el, 'k2').textContent).toContain('70 Inhalte');
  });

  it('auch wer danach frühere Schritte zurücknimmt, weicht vom Stand der Redaktion ab', () => {
    const { knoten, el } = render(daten(['Eins', 'Zwei']));
    tat(el, 'loeschen').click();
    knoten.daten = mitUebernahme(daten(['Drei']), { quelle: 'redaktion', zaehler: 1 });
    tat(el, 'rueckgaengig').click();
    tat(el, 'rueckgaengig').click();
    expect(titel(el)).toEqual(['Eins', 'Zwei']);
    expect(vorgemerkt().bearbeitet).toBe(true);
  });
});

describe('Zu großer Entwurf', () => {
  it('sperrt „Übernehmen“, geht nicht mit der nächsten Nachricht mit und bleibt herunterladbar', async () => {
    const { knoten, el } = render(daten(['Eins'], undefined, 'x'.repeat(1_000_001)));
    const haupt = tat(el, 'uebernehmen');
    expect(haupt.getAttribute('aria-disabled')).toBe('true');
    expect(vorgemerkt()).toBeNull();
    haupt.click();
    expect(h.antworten).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(ansage(el)).toContain('zu groß'));   // derselbe Satz noch einmal, nach der Pause
    knoten.beschaeftigt = true;
    knoten.beschaeftigt = false;                           // der Spiegel hebt die Sperre nicht auf
    expect(tat(el, 'uebernehmen').getAttribute('aria-disabled')).toBe('true');
    tat(el, 'json').click();
    tat(el, 'md').click();
    expect(h.herunterladen).toHaveBeenCalledTimes(2);
  });

  it('wieder klein genug: entsperrt und vorgemerkt', () => {
    vi.useFakeTimers();
    try {
      const { knoten, el } = render(daten(['Eins'], undefined, 'x'.repeat(1_000_001)));
      knoten.daten = mitUebernahme(daten(['Klein']), { quelle: 'redaktion', zaehler: 1 });
      vi.advanceTimersByTime(VORMERKEN_MS);
      expect(tat(el, 'uebernehmen').hasAttribute('aria-disabled')).toBe(false);
      expect(vorgemerkt().collection[0].title).toBe('Klein');
      tat(el, 'uebernehmen').click();
      expect(h.antworten).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });
});
