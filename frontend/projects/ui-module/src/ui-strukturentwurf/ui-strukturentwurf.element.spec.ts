// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ICONS } from '@boerdi/ui/icons/icons';

import type { ModulKontext } from '../_vertrag/ui-block';
import { PFEIL, SYMBOL } from './entwurf-symbole';
import { angaben, type BoerdiAngaben, type EntwurfDaten } from './entwurf-export';
import type { EntwurfKnoten, Rahmen } from './entwurf-regeln';
import { optionen } from './entwurf-vokabular';
import manifest from './manifest.json';
import { definiere, ELEMENT, UiStrukturentwurfElement, VORMERKEN_MS } from './ui-strukturentwurf.element';

/**
 * Paket U2-e (Plan 2026-11-04, T-10 … T-12): der Strukturentwurf — Baum nach APG wie der Bestand,
 * dazu Bearbeiten (Leiste, Tasten, Detailfeld, Rückgängig), Übernehmen, Vormerken und Herunterladen.
 *
 * Seit Paket BU-2 ein nachgeladenes Custom Element (Shadow Root): dieselben Fälle wie zuvor an der
 * Komponente, nur über `shadowRoot` gefragt. `f.whenStable()` bleibt als Name — das Element zeichnet
 * sofort.
 */
let beschaeftigt = false;

function host() {
  return {
    antworten: vi.fn(), vormerken: vi.fn(), herunterladen: vi.fn(), beschaeftigt: vi.fn(() => beschaeftigt),
    drucken: vi.fn(), link: vi.fn(), aktion: vi.fn(), zweig: vi.fn(), hochladen: vi.fn(), ablegen: vi.fn(), auftrag: vi.fn(),
  };
}

let h = host();

const KONTEXT: ModulKontext = {
  blockId: 'b0000001', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null,
};

async function render(daten: EntwurfDaten, kontext: Partial<ModulKontext> = {}) {
  h = host();
  definiere();
  const knoten = document.createElement(ELEMENT) as UiStrukturentwurfElement;
  knoten.host = h as never;
  knoten.daten = daten as unknown as Record<string, unknown>;
  knoten.kontext = { ...KONTEXT, ...kontext };
  knoten.beschaeftigt = beschaeftigt;
  document.body.appendChild(knoten);
  const el = knoten.shadowRoot as ShadowRoot;
  const f = {
    knoten,
    whenStable: async () => undefined,
    setzeKontext: (k: ModulKontext) => { knoten.kontext = k; },
    destroy: () => knoten.remove(),
  };
  return { f, el };
}

const BEISPIEL = manifest.beispiele[0].daten as unknown as EntwurfDaten;

/** TV-5: Testdaten in der Kurzform (`id`, `titel`, `kinder`, weitere Felder wie im Baum v2) als Baum v2. */
type Kurz = { readonly id: string; readonly titel: string; readonly kinder?: readonly Kurz[]; readonly [f: string]: unknown };
const punktV2 = ({ id, titel, kinder, ...rest }: Kurz): EntwurfKnoten =>
  ({ key: id, title: titel, ...rest, ...(kinder ? { subcollections: kinder.map(punktV2) } : {}) }) as EntwurfKnoten;
const v2 = (titel: string, knoten: readonly Kurz[], boerdi: BoerdiAngaben = { quelle: 'ki' }): EntwurfDaten =>
  ({ metadata: { title: titel, generation: { boerdi } }, collection: knoten.map(punktV2), unassigned: [] });
const mitPunkten = (d: EntwurfDaten, knoten: readonly Kurz[]): EntwurfDaten => ({ ...d, collection: knoten.map(punktV2) });
const mitAngaben = (d: EntwurfDaten, boerdi: Record<string, unknown>): EntwurfDaten =>
  ({ ...d, metadata: { ...d.metadata, generation: { ...d.metadata.generation, boerdi: { ...angaben(d), ...boerdi } } } });
const mitRahmen = (d: EntwurfDaten, frame: Rahmen): EntwurfDaten =>
  ({ ...d, metadata: { ...d.metadata, generation: { ...d.metadata.generation, frame } } });
const FACH = 'ccm:taxonid';
const ROLLE = 'ccm:educationalintendedenduserrole';

const items = (el: ShadowRoot) => [...el.querySelectorAll<HTMLElement>('[role="treeitem"]')];
const name = (el: ShadowRoot, item: HTMLElement) =>
  el.querySelector(`#${item.getAttribute('aria-labelledby')}`)?.textContent?.trim();
const titel = (el: ShadowRoot) => items(el).map((i) => name(el, i));
// Gestaltung 2026-12-17: Symbolknöpfe tragen ihren Namen als `aria-label`
const knopf = (el: ShadowRoot, text: string) =>
  [...el.querySelectorAll<HTMLButtonElement>('button')]
    .find((b) => b.textContent?.trim() === text || b.getAttribute('aria-label') === text) as HTMLButtonElement;
const ansage = (el: ShadowRoot) => el.querySelector('[role="status"]')?.textContent?.trim();

async function taste(f: { whenStable(): Promise<unknown> }, item: HTMLElement, key: string, mehr: KeyboardEventInit = {}) {
  item.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, composed: true, ...mehr }));
  await f.whenStable();
}

/** Der sichtbare Text des Moduls (ohne das Stilblatt im Shadow Root). */
const text = (el: ShadowRoot) => el.querySelector('section')?.textContent ?? '';

afterEach(() => {
  document.body.innerHTML = '';
  beschaeftigt = false;
});

describe('ui_strukturentwurf (Element)', () => {
  for (const beispiel of manifest.beispiele) {
    it(`rendert das Beispiel „${beispiel.titel}“`, async () => {
      const daten = beispiel.daten as unknown as EntwurfDaten;
      const { el } = await render(daten);
      expect(items(el).length).toBe(daten.collection.length);        // zugeklappt: erste Ebene
      expect(text(el)).toContain(daten.metadata.title);
    });
  }

  it('sagt im Kopf „Entwurf (KI)“ bzw. „Entwurf (aus edu-sharing)“ — nie wie der Bestand', async () => {
    const { el } = await render(BEISPIEL);
    expect(el.querySelector('.ui-strukturentwurf__marke')?.textContent).toBe('Entwurf (KI)');
    const wlo = await render(manifest.beispiele[1].daten as unknown as EntwurfDaten);
    expect(wlo.el.querySelector('.ui-strukturentwurf__marke')?.textContent).toBe('Entwurf (aus edu-sharing)');
    expect(text(wlo.el)).toContain('mehr Knoten, als der Entwurf übernommen hat');
  });

  it('Review U3-1, Befund 5: ein Entwurf aus Ordnern sagt seine Herkunft und kürzt ohne den Satz zur Sammlung', async () => {
    const { el } = await render(mitAngaben(BEISPIEL, { quelle: 'ordner', gekuerzt: true }));
    expect(el.querySelector('.ui-strukturentwurf__marke')?.textContent).toBe('Entwurf (aus Ordnern)');
    expect(text(el)).toContain('Der Ordner hat mehr Ebenen oder Unterordner');
    expect(text(el)).not.toContain('Sammlung in edu-sharing');
  });

  it('Baum mit Ebene, Position, Zustand; ohne Dateien keine Beschreibung am Eintrag', async () => {
    const { el } = await render(manifest.beispiele[2].daten as unknown as EntwurfDaten);
    const [ursachen, folgen] = items(el);
    expect(el.querySelector('[role="tree"]')?.getAttribute('aria-labelledby')).toBe('se-b0000001-kopf');
    expect(ursachen.getAttribute('aria-expanded')).toBe('false');
    expect(ursachen.getAttribute('aria-level')).toBe('1');
    expect(folgen.getAttribute('aria-posinset')).toBe('2');
    expect(folgen.getAttribute('aria-expanded')).toBeNull();
    expect(folgen.getAttribute('aria-describedby')).toBeNull();
    expect(el.querySelector('.ui-strukturentwurf__ausstehend')).toBeNull();
    expect(ursachen.getAttribute('tabindex')).toBe('0');
  });

  it('Pfeiltasten wie im Bestand: → klappt auf, ↓ geht ins Kind', async () => {
    const { f, el } = await render(BEISPIEL);
    const [licht] = items(el);
    licht.focus();
    await taste(f, licht, 'ArrowRight');
    expect(licht.getAttribute('aria-expanded')).toBe('true');
    await taste(f, licht, 'ArrowDown');
    expect(el.activeElement?.id).toBe('se-b0000001-k-k1-1');
  });

  it('Unterpunkt und Punkt danach; das Titelfeld bekommt den Fokus', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Auf gleicher Ebene').click();
    await f.whenStable();
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Neuer Knoten', 'Reflexion', 'Brechung']);
    expect(el.activeElement?.id).toBe('se-b0000001-titel');
    expect(ansage(el)).toBe('Neuer Knoten. Titel eingeben.');
    const feld = el.activeElement as HTMLInputElement;
    feld.value = 'Linsen';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(titel(el)[1]).toBe('Linsen');
    knopf(el, 'Unterknoten').click();
    await f.whenStable();
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Linsen', 'Neuer Knoten', 'Reflexion', 'Brechung']);
    expect(items(el)[2].getAttribute('aria-level')).toBe('2');
  });

  it('Tasten: Alt+Umschalt+↓ verschiebt, Entf löscht, Strg+Z nimmt zurück — jeweils angesagt', async () => {
    const { f, el } = await render(BEISPIEL);
    let [licht] = items(el);
    licht.focus();
    await taste(f, licht, 'ArrowDown', { altKey: true, shiftKey: true });
    expect(titel(el)).toEqual(['Reflexion', 'Ausbreitung des Lichts', 'Brechung']);
    expect(ansage(el)).toBe('„Ausbreitung des Lichts“ nach unten verschoben.');
    expect(el.activeElement?.id).toBe('se-b0000001-k-k1');
    [, licht] = items(el);
    await taste(f, licht, 'Delete');
    expect(titel(el)).toEqual(['Reflexion', 'Brechung']);
    expect(ansage(el)).toBe('„Ausbreitung des Lichts“ gelöscht. Rückgängig mit Strg+Z.');
    expect(el.activeElement?.id).toBe('se-b0000001-k-k3');         // der nächste Punkt
    await taste(f, el.activeElement as HTMLElement, 'z', { ctrlKey: true });
    expect(titel(el)).toEqual(['Reflexion', 'Ausbreitung des Lichts', 'Brechung']);
  });

  it('ein unmöglicher Schritt sagt seinen Grund und ändert nichts', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Hoch').click();
    await f.whenStable();
    expect(ansage(el)).toBe('Schon ganz oben.');
    knopf(el, 'Einrücken').click();
    await f.whenStable();
    expect(ansage(el)).toBe('Der erste Knoten lässt sich nicht einrücken.');
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Reflexion', 'Brechung']);
  });

  it('Einrücken macht den Punkt zum Unterpunkt und hält ihn sichtbar', async () => {
    const { f, el } = await render(BEISPIEL);
    items(el)[2].focus();
    await taste(f, items(el)[2], 'ArrowRight', { altKey: true, shiftKey: true });
    const brechung = el.querySelector('#se-b0000001-k-k3') as HTMLElement;
    expect(brechung.getAttribute('aria-level')).toBe('2');
    expect(ansage(el)).toBe('„Brechung“ eingerückt, Ebene 2.');
  });

  it('Beschreibung und Schlagworte im Detailfeld; Komma und Leerzeichen bleiben beim Tippen', async () => {
    const { f, el } = await render(BEISPIEL);
    const beschreibung = el.querySelector<HTMLTextAreaElement>('[data-feld="beschreibung"]')!;
    beschreibung.dispatchEvent(new Event('focus'));
    beschreibung.value = 'Neu beschrieben.';
    beschreibung.dispatchEvent(new Event('input'));
    const kw = el.querySelector<HTMLInputElement>('[data-feld="keywords"]')!;
    kw.dispatchEvent(new Event('focus'));
    kw.value = 'Licht, ';
    kw.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(kw.value).toBe('Licht, ');
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [daten] = h.antworten.mock.calls[0];
    expect(daten.collection[0].properties).toMatchObject({ 'cm:description': ['Neu beschrieben.'],
      'cclom:general_keyword': ['Licht'] });
  });

  it('TV-7: ein alter Merker `ausstehend` geht nicht mit der Antwort zurück, die Fundstelle schon', async () => {
    const k1 = BEISPIEL.collection[0].key;
    const { el } = await render(mitAngaben(BEISPIEL, { knoten: { [k1]: { fundstelle: 'S. 3', ausstehend: true } } }));
    expect(el.querySelector('.ui-strukturentwurf__ausstehend')).toBeNull();
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [daten] = h.antworten.mock.calls[0];
    expect(angaben(daten).knoten).toEqual({ [k1]: { fundstelle: 'S. 3' } });
  });

  it('Übernehmen antwortet mit dem bereinigten Stand und einem lesbaren Satz', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Auf gleicher Ebene').click();
    await f.whenStable();
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.value = '   ';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    // TE-4 (RE-13a): ein leerer Titel sperrt „Übernehmen“; die Vormerkung bleibt nie leer (Schema)
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(h.antworten).not.toHaveBeenCalled();
    expect(h.vormerken.mock.calls.at(-1)![0].collection[1].title).toBe('Neuer Knoten');
    feld.value = '  Linsen ';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [daten, text] = h.antworten.mock.calls[0];
    expect(daten).toMatchObject({ metadata: { title: 'Optik in Klasse 8', generation: { boerdi: { quelle: 'ki' } } },
      uebernommen: true, bearbeitet: true });
    expect(daten.collection[1].title).toBe('Linsen');            // ohne Rand
    expect(text).toBe('Entwurf „Optik in Klasse 8“ übernommen (7 Knoten).');
  });

  it('während eines Zugs geht nichts hinaus', async () => {
    beschaeftigt = true;
    const { el } = await render(BEISPIEL);
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(h.antworten).not.toHaveBeenCalled();
    expect(knopf(el, 'Ganzen Entwurf übernehmen').getAttribute('aria-disabled')).toBe('true');
  });

  it('merkt den Stand vor — unverändert und nach jeder Änderung (T-10)', async () => {
    const { f, el } = await render(BEISPIEL);
    expect(h.vormerken).toHaveBeenLastCalledWith(expect.objectContaining({ uebernommen: false, bearbeitet: false }));
    knopf(el, 'Löschen').click();
    await f.whenStable();
    const letzte = h.vormerken.mock.calls.at(-1)![0];
    expect(letzte).toMatchObject({ bearbeitet: true });
    expect(letzte.collection).toHaveLength(2);
  });

  it('herunterladen als JSON und Markdown', async () => {
    const { el } = await render(BEISPIEL);
    knopf(el, 'Als JSON herunterladen').click();
    knopf(el, 'Als Markdown herunterladen').click();
    const [[datei, mime, json], [md]] = h.herunterladen.mock.calls;
    expect([datei, mime]).toEqual(['optik-in-klasse-8.json', 'application/json']);
    expect(JSON.parse(json).typ).toBe('wlo.themenbaum@2');
    expect(md).toBe('optik-in-klasse-8.md');
  });

  it('beantwortet: nur lesend mit der Antwort der Person, Herunterladen bleibt', async () => {
    const antwort = manifest.beispiele[0].antwort as Record<string, unknown>;
    const { el } = await render(BEISPIEL, { nurLesen: true, antwort });
    expect(titel(el)).toEqual(['Licht und Schatten', 'Linsen']);
    expect(text(el)).toContain('Entwurf übernommen. Er lässt sich hier nicht mehr ändern.');
    expect(knopf(el, 'Ganzen Entwurf übernehmen')).toBeUndefined();
    expect(knopf(el, 'Löschen')).toBeUndefined();
    expect(knopf(el, 'Als JSON herunterladen')).toBeDefined();
    // Nur lesend nichts vormerken — die Vormerkung wird zurückgenommen (Review U2, Befund 12).
    expect(h.vormerken.mock.calls.every(([d]) => d === null)).toBe(true);
  });

  it('TV-8 (Review, NIT 11): ungültige Daten (kein Baum v2) — nur lesend, mit Grund, nichts vorgemerkt', async () => {
    const { el } = await render({ version: 1, struktur: [{ id: 'a', titel: 'A' }] } as unknown as EntwurfDaten);
    expect(el.querySelector('input, select, textarea')).toBeNull();
    expect(knopf(el, 'Ganzen Entwurf übernehmen')).toBeUndefined();
    expect(knopf(el, 'Knoten hinzufügen')).toBeUndefined();
    // UE-E: nur der Satz — kein Titel, keine Zahl, kein leerer Baum
    expect(text(el).trim()).toBe('Dieser Entwurf lässt sich nicht lesen.');
    expect(el.querySelector<HTMLElement>('[role="tree"]')!.hidden).toBe(true);
    expect(h.vormerken.mock.calls.every(([d]) => d === null)).toBe(true);
    // TV-8 (Review 2, NIT 11): nichts zum Herunterladen — es gäbe nur einen leeren Baum
    expect(knopf(el, 'Als JSON herunterladen')).toBeUndefined();
    expect(knopf(el, 'Als Markdown herunterladen')).toBeUndefined();
    document.body.innerHTML = '';
    const en = await render({} as EntwurfDaten, { sprache: 'en' });
    expect(text(en.el)).toContain('This draft cannot be read.');
  });

  it('UE-E: Alt+Pfeil und Strg/Cmd+Pos1/Ende gehören dem Browser; Alt+Umschalt+Pfeil verschiebt weiter', async () => {
    const { el } = await render(BEISPIEL);
    const druecke = (key: string, mehr: KeyboardEventInit) => {
      const e = new KeyboardEvent('keydown', { key, bubbles: true, composed: true, cancelable: true, ...mehr });
      items(el)[0].dispatchEvent(e);
      return e.defaultPrevented;
    };
    const vorher = titel(el);
    for (const [key, mehr] of [['ArrowLeft', { altKey: true }], ['ArrowRight', { altKey: true }], ['Home', { ctrlKey: true }], ['End', { metaKey: true }]] as const) {
      expect(druecke(key, mehr), key).toBe(false);
    }
    expect(titel(el)).toEqual(vorher);
    expect(druecke('ArrowDown', { altKey: true, shiftKey: true })).toBe(true);
    expect(titel(el)).not.toEqual(vorher);
    expect(druecke('z', { ctrlKey: true })).toBe(true);
    expect(titel(el)).toEqual(vorher);
  });

  it('veraltet ohne Antwort: der ursprüngliche Entwurf, nur lesend', async () => {
    const { f, el } = await render(BEISPIEL, { nurLesen: true });
    expect(text(el)).toContain('Dieser Entwurf ist nicht mehr offen.');
    await taste(f, items(el)[0], 'Delete');
    expect(items(el)).toHaveLength(3);
  });

  // Review UE-E, Befund 3: eine Karten-Aktion schließt den Entwurf, ohne ihn mitzuschicken
  it('veraltet nach Bearbeitung: der bearbeitete Stand bleibt stehen, nur lesend und herunterladbar', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Löschen').click();
    await f.whenStable();
    const stand = titel(el);
    h.vormerken.mockClear();
    f.setzeKontext({ ...KONTEXT, nurLesen: true });
    await f.whenStable();
    expect(titel(el)).toEqual(stand);
    expect(stand).toEqual(['Reflexion', 'Brechung']);
    expect(text(el)).toContain('Dieser Entwurf ist nicht mehr offen.');
    expect(text(el)).toContain('Du siehst deinen bearbeiteten Stand.');
    expect(knopf(el, 'Ganzen Entwurf übernehmen')).toBeUndefined();
    knopf(el, 'Als JSON herunterladen').click();
    expect(JSON.parse(h.herunterladen.mock.calls[0][2]).collection.map((k: { title: string }) => k.title)).toEqual(stand);
    for (const [daten] of h.vormerken.mock.calls) expect(daten).toBeNull();      // T-10: nichts geht mit
    f.knoten.daten = structuredClone(BEISPIEL) as unknown as Record<string, unknown>;   // Daten neu gesetzt
    await f.whenStable();
    expect(titel(el)).toEqual(stand);

    const neu = await render(BEISPIEL, { nurLesen: true });                        // nach dem Neuladen
    expect(titel(neu.el)).toHaveLength(3);
    expect(text(neu.el)).not.toContain('Du siehst deinen bearbeiteten Stand.');
  });

  it('leer: ein Knopf für den ersten Punkt', async () => {
    const { f, el } = await render(v2('Leer', [{ id: 'k1', titel: 'Nur' }]));
    knopf(el, 'Löschen').click();
    await f.whenStable();
    expect(text(el)).toContain('Der Entwurf ist leer.');
    knopf(el, 'Knoten hinzufügen').click();
    await f.whenStable();
    expect(titel(el)).toEqual(['Neuer Knoten']);
  });

  it('englisch', async () => {
    const { el } = await render(BEISPIEL, { sprache: 'en' });
    expect(el.querySelector('.ui-strukturentwurf__marke')?.textContent).toBe('Draft (AI)');
    expect(knopf(el, 'Accept whole draft')).toBeDefined();
    expect(text(el)).toContain('6 nodes');
  });
});

describe('ui_strukturentwurf (Element) — Review U2 (Frontend)', () => {
  const kontext = (mehr: Partial<ModulKontext> = {}): ModulKontext => ({
    blockId: 'b0000001', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null, ...mehr,
  });

  it('Befund 1: beantwortet → wieder offen (Zug kam nicht an) behält die Bearbeitung', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Löschen').click();
    await f.whenStable();
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [gesendet] = h.antworten.mock.calls[0];
    f.setzeKontext(kontext({ nurLesen: true, antwort: gesendet }));
    await f.whenStable();
    f.setzeKontext(kontext());           // `wiederOffen`: antwort null
    await f.whenStable();
    expect(titel(el)).toEqual(['Reflexion', 'Brechung']);
    expect(h.vormerken).toHaveBeenLastCalledWith(expect.objectContaining({ bearbeitet: true }));
  });

  it('Befund 2: Esc im Titelfeld bleibt im Modul und führt in den Baum', async () => {
    const { f, el } = await render(BEISPIEL);
    const aussen = vi.fn();
    f.knoten.addEventListener('keydown', aussen);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.focus();
    feld.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, composed: true }));
    await f.whenStable();
    expect(aussen).not.toHaveBeenCalled();
    expect(el.activeElement?.id).toBe('se-b0000001-k-k1');
  });

  it('Befund 3: Strg+Z nach dem Einrücken und nach dem Hinzufügen lässt den Fokus im Baum', async () => {
    const { f, el } = await render(BEISPIEL);
    const brechung = () => el.querySelector<HTMLElement>('#se-b0000001-k-k3')!;
    brechung().focus();
    await taste(f, brechung(), 'ArrowRight', { altKey: true, shiftKey: true });
    await taste(f, brechung(), 'z', { ctrlKey: true });
    await f.whenStable();
    expect(el.activeElement?.id).toBe('se-b0000001-k-k3');
    expect(brechung().getAttribute('aria-level')).toBe('1');
    knopf(el, 'Auf gleicher Ebene').click();
    await f.whenStable();
    const neu = items(el).find((i) => name(el, i) === 'Neuer Knoten')!;
    neu.focus();
    await taste(f, neu, 'z', { ctrlKey: true });
    await f.whenStable();
    expect(el.activeElement?.getAttribute('role')).toBe('treeitem');
    expect(titel(el)).not.toContain('Neuer Knoten');
  });

  it('Befund 4: nach „Übernehmen“ steht der Fokus auf der Statuszeile', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    f.setzeKontext(kontext({ nurLesen: true, antwort: h.antworten.mock.calls[0][0] }));
    await f.whenStable();
    expect(el.activeElement?.textContent?.trim()).toBe('Entwurf übernommen. Er lässt sich hier nicht mehr ändern.');
  });

  it('Befund 8: zu viele Schlagworte werden angesagt, der Hinweis hängt am Feld', async () => {
    const { f, el } = await render(BEISPIEL);
    const kw = el.querySelector<HTMLInputElement>('[data-feld="keywords"]')!;
    expect(el.querySelector(`#${kw.getAttribute('aria-describedby')}`)?.textContent).toContain('8');
    kw.dispatchEvent(new Event('focus'));
    kw.value = Array.from({ length: 9 }, (_, i) => `w${i}`).join(', ');
    kw.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(ansage(el)).toContain('Höchstens 8 Schlagworte');
  });

  it('Befund 10: aus der Leiste bleibt der Fokus am Knopf', async () => {
    const { f, el } = await render(BEISPIEL);
    const runter = knopf(el, 'Runter');
    runter.focus();
    runter.click();
    await f.whenStable();
    expect(el.activeElement).toBe(knopf(el, 'Runter'));
  });

  it('Befund 12: nur lesend nimmt die Vormerkung zurück, ebenso beim Zerstören', async () => {
    const lesend = await render(BEISPIEL, { nurLesen: true });
    expect(h.vormerken).toHaveBeenLastCalledWith(null);
    lesend.f.destroy();
    const { f } = await render(BEISPIEL);
    h.vormerken.mockClear();
    f.destroy();
    expect(h.vormerken).toHaveBeenCalledWith(null);
  });

  it('Befund 14: Strg+Umschalt+Z ist kein Rückgängig; Rücktaste löscht wie Entf', async () => {
    const { f, el } = await render(BEISPIEL);
    const [licht] = items(el);
    licht.focus();
    await taste(f, licht, 'Backspace');
    expect(titel(el)).toEqual(['Reflexion', 'Brechung']);
    await taste(f, el.activeElement as HTMLElement, 'Z', { ctrlKey: true, shiftKey: true });
    expect(titel(el)).toEqual(['Reflexion', 'Brechung']);
  });

  it('Befund 15: wer den letzten Punkt löscht, landet auf „Punkt hinzufügen“', async () => {
    const { f, el } = await render(v2('Leer', [{ id: 'k1', titel: 'Nur' }]));
    const [nur] = items(el);
    nur.focus();
    await taste(f, nur, 'Delete');
    await f.whenStable();
    expect(el.activeElement).toBe(knopf(el, 'Knoten hinzufügen'));
  });
});

describe('ui_strukturentwurf (Element) — Gegenreview U2 (Befund 2)', () => {
  const kontext = (mehr: Partial<ModulKontext> = {}): ModulKontext => ({
    blockId: 'b0000001', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null, ...mehr,
  });

  it('ohne Bearbeitung bleibt „bearbeitet“ auch nach beantwortet → wieder offen falsch', async () => {
    const { f } = await render(BEISPIEL);
    f.setzeKontext(kontext({ nurLesen: true, antwort: { ...structuredClone(BEISPIEL), uebernommen: true, bearbeitet: false } }));
    await f.whenStable();
    f.setzeKontext(kontext());
    await f.whenStable();
    expect(h.vormerken).toHaveBeenLastCalledWith(expect.objectContaining({ bearbeitet: false }));
  });

  it('Rückgängig bis zum Anfang: wieder unbearbeitet', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Löschen').click();
    await f.whenStable();
    expect(h.vormerken).toHaveBeenLastCalledWith(expect.objectContaining({ bearbeitet: true }));
    knopf(el, 'Rückgängig').click();
    await f.whenStable();
    expect(h.vormerken).toHaveBeenLastCalledWith(expect.objectContaining({ bearbeitet: false }));
  });
});

describe('ui_strukturentwurf (Element) — drittes Review U2 (Befund 4)', () => {
  it('nach „Alles zuklappen“ gilt die Leiste dem nächsten sichtbaren Vorfahren, nicht dem ersten Punkt', async () => {
    const { f, el } = await render(BEISPIEL);
    const reflexion = el.querySelector<HTMLElement>('#se-b0000001-k-k2')!;
    reflexion.focus();
    await taste(f, reflexion, 'ArrowRight');
    el.querySelector<HTMLElement>('#se-b0000001-k-k2-1')!.click();
    await f.whenStable();
    knopf(el, 'Alles aufklappen').click();
    await f.whenStable();
    knopf(el, 'Alles zuklappen').click();
    await f.whenStable();
    expect(el.querySelector('.ui-strukturentwurf__bearbeiten > summary')?.textContent).toBe('Knoten bearbeiten: Reflexion');
    knopf(el, 'Löschen').click();
    await f.whenStable();
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Brechung']);
  });
});

describe('ui_strukturentwurf (Element) — Paket BU-2', () => {
  it('die Symbole sind dieselben wie im Widget (ICONS): gleiche viewBox, gleicher Pfad', () => {
    const teile = (svg: string) => ({ viewBox: /viewBox="([^"]+)"/.exec(svg)![1], d: /<path d="([^"]+)"/.exec(svg)![1] });
    expect(SYMBOL).toEqual(teile(ICONS.edit_note));
    expect(PFEIL).toEqual(teile(ICONS.chevron_right));
  });

  it('Querschnitts-Review Q-3: auf einer Seite mit Trusted Types (String an innerHTML wirft) zeichnet das Element', async () => {
    const tt = vi.spyOn(Element.prototype, 'innerHTML', 'set').mockImplementation(() => {
      throw new TypeError('This document requires TrustedHTML assignment');
    });
    try {
      const { el } = await render(manifest.beispiele[2].daten as unknown as EntwurfDaten);
      expect(items(el).length).toBeGreaterThan(0);
      expect(el.querySelector('.ui-strukturentwurf__kopf svg path')?.getAttribute('d')).toBe(SYMBOL.d);
      expect(el.querySelector('.ui-strukturentwurf__pfeil svg')?.getAttribute('viewBox')).toBe(PFEIL.viewBox);
    } finally {
      tt.mockRestore();
    }
  });

  it('ein zweites Laden des Bündels definiert nicht noch einmal (Element-Vertrag)', () => {
    definiere();
    expect(() => definiere()).not.toThrow();
    expect(customElements.get(ELEMENT)).toBe(UiStrukturentwurfElement);
  });

  it('die Statuszeile bleibt dasselbe Element (sonst sagen Vorleser nichts an)', async () => {
    const { f, el } = await render(BEISPIEL);
    const zeile = el.querySelector('[role="status"]');
    knopf(el, 'Hoch').click();
    await f.whenStable();
    expect(el.querySelector('[role="status"]')).toBe(zeile);
    expect(ansage(el)).toBe('Schon ganz oben.');
  });

  it('ein Mausklick auf einen Eintrag: der Fokus ersetzt den Eintrag nicht, der Klick klappt auf', async () => {
    const { f, el } = await render(BEISPIEL);
    const reflexion = el.querySelector<HTMLElement>('#se-b0000001-k-k2')!;
    reflexion.focus();                                     // Maus: erst Fokus, dann Klick
    expect(el.querySelector('#se-b0000001-k-k2')).toBe(reflexion);
    reflexion.click();
    await f.whenStable();
    expect(el.querySelector('#se-b0000001-k-k2')?.getAttribute('aria-expanded')).toBe('true');
    expect(el.querySelector('.ui-strukturentwurf__bearbeiten > summary')?.textContent).toBe('Knoten bearbeiten: Reflexion');
  });

  it('beim Tippen bleibt das Feld dasselbe; der Baum zeigt den neuen Titel', async () => {
    const { f, el } = await render(BEISPIEL);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.focus();
    feld.value = 'Licht';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(el.querySelector('#se-b0000001-titel')).toBe(feld);
    expect(el.activeElement).toBe(feld);
    expect(titel(el)[0]).toBe('Licht');
    expect(el.querySelector('.ui-strukturentwurf__aktionen')?.getAttribute('aria-label')).toBe('Umbauen: Licht');
  });

  it('„beschäftigt“ schaltet nur den Übernehmen-Knopf, ein Feld bleibt beim Tippen stehen', async () => {
    const { f, el } = await render(BEISPIEL);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.focus();
    f.knoten.beschaeftigt = true;
    expect(el.querySelector('#se-b0000001-titel')).toBe(feld);
    expect(knopf(el, 'Ganzen Entwurf übernehmen').getAttribute('aria-disabled')).toBe('true');
    f.knoten.beschaeftigt = false;
    expect(knopf(el, 'Ganzen Entwurf übernehmen').hasAttribute('aria-disabled')).toBe(false);
  });

  it('das Schlagwort-Feld zeigt nach dem Verlassen die bereinigte Liste', async () => {
    const { f, el } = await render(BEISPIEL);
    const kw = el.querySelector<HTMLInputElement>('[data-feld="keywords"]')!;
    kw.focus();
    kw.value = 'Licht, , licht, Schatten';
    kw.dispatchEvent(new Event('input'));
    kw.blur();
    await f.whenStable();
    expect(el.querySelector<HTMLInputElement>('[data-feld="keywords"]')!.value).toBe('Licht, Schatten');
  });
});

describe('ui_strukturentwurf (Element) — Review BU-2', () => {
  it('Befund 1: Rückgängig bei fokussiertem Feld zeigt im Feld den zurückgenommenen Stand', async () => {
    const { f, el } = await render(BEISPIEL);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.focus();
    feld.value = 'Licht';
    feld.dispatchEvent(new Event('input'));
    knopf(el, 'Rückgängig').click();                       // Klick ohne Fokuswechsel (Tippen auf iOS, jsdom)
    await f.whenStable();
    expect(titel(el)[0]).toBe('Ausbreitung des Lichts');
    expect(el.querySelector<HTMLInputElement>('#se-b0000001-titel')!.value).toBe('Ausbreitung des Lichts');
  });

  it('Befund 5: neue Daten/neuer Kontext mit gleichem Stand lassen das Feld beim Tippen stehen (Cursor bleibt)', async () => {
    const { f, el } = await render(BEISPIEL);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.focus();
    feld.value = 'Licht und Farbe';
    feld.dispatchEvent(new Event('input'));
    feld.setSelectionRange(5, 5);
    f.setzeKontext({ ...KONTEXT });                         // der Platzhalter setzt neu (neues Objekt)
    f.knoten.daten = { ...(BEISPIEL as unknown as Record<string, unknown>) };
    expect(el.querySelector('#se-b0000001-titel')).toBe(feld);
    expect(el.activeElement).toBe(feld);
    expect([feld.value, feld.selectionStart]).toEqual(['Licht und Farbe', 5]);
  });

  it('Befund 2: lehnt die Shell die Antwort ab, holt eine spätere Statuszeile den Fokus nicht', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    f.setzeKontext({ ...KONTEXT });                         // nicht angenommen: weiter offen
    const eingabe = document.createElement('input');
    document.body.appendChild(eingabe);
    eingabe.focus();
    f.setzeKontext({ ...KONTEXT, nurLesen: true });         // später veraltet (z. B. getippte Nachricht)
    expect(document.activeElement).toBe(eingabe);
  });

  it('Befund 2: während eines Zugs (live am Host) geht nichts hinaus, auch bevor der Spiegel ankommt', async () => {
    const { el } = await render(BEISPIEL);
    beschaeftigt = true;                                    // Host weiß es schon, das Element noch nicht
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(h.antworten).not.toHaveBeenCalled();
  });

  it('Befund 6: eine unbekannte Herkunft zeigt keine falsche Marke', async () => {
    const { el } = await render(mitAngaben(BEISPIEL, { quelle: 'unbekannt' }));
    expect(el.querySelector('.ui-strukturentwurf__marke')?.textContent).toBe('');
  });
});

describe('R4: Hinweise zur Struktur (Leitfaden, nur Warnungen)', () => {
  it('nennt Abweichungen in einem zugeklappten Abschnitt', async () => {
    const daten = mitPunkten(BEISPIEL, [
      { id: 'a', titel: 'Optik', kinder: [{ id: 'a1', titel: 'Linsen' }] },
      { id: 'b', titel: 'Arbeitsblätter' },
    ]);
    const { el } = await render(daten);
    const abschnitt = el.querySelector('details.ui-strukturentwurf__hinweise') as HTMLDetailsElement;
    expect(abschnitt).toBeTruthy();
    expect(abschnitt.open).toBe(false);
    expect(abschnitt.querySelector('summary')?.textContent).toBe('Hinweise zur Struktur (3)');
    const saetze = [...abschnitt.querySelectorAll('li')].map((li) => li.textContent);
    expect(saetze).toContain('„Optik“ hat genau einen Unterknoten – fasse ihn mit dem übergeordneten Knoten zusammen oder ergänze weitere.');
    expect(saetze.some((s) => s?.startsWith('Oben stehen 2 Knoten'))).toBe(true);
  });

  it('Querschnitts-Review, Befund 5: die Überschrift nennt ALLE Hinweise, nicht nur die gezeigten', async () => {
    const knoten = Array.from({ length: 14 }, (_v, i) => ({ id: `k${i}`, titel: `Klasse ${i + 1}` }));
    const { el } = await render(mitPunkten(BEISPIEL, knoten));
    expect(el.querySelector('details.ui-strukturentwurf__hinweise summary')?.textContent).toBe('Hinweise zur Struktur (14)');
  });

  it('ohne Abweichung kein Abschnitt', async () => {
    const knoten = ['A', 'B', 'C', 'D', 'E'].map((t) => ({ id: t, titel: `Thema ${t}` }));
    const { el } = await render(mitPunkten(BEISPIEL, knoten));
    expect(el.querySelector('details.ui-strukturentwurf__hinweise')).toBeNull();
  });
});

// ── Plan 2026-11-16, TG-3f: Inhalte (Dateien des Ordners) am Punkt ─────────────────────────────

const NODE = '11111111-2222-3333-4444-555555555555';
const AUS_ORDNERN = v2('Physik', [
  { id: 'k1', titel: 'Mechanik', contents: [{ id: '0' }, { id: '1', nodeId: NODE }, { id: '2' }] },
  { id: 'k2', titel: 'Optik', contents: [{ id: '3' }] },
  { id: 'k3', titel: 'Akustik' },
], { quelle: 'ordner', inhalte: { 0: 'hebel.pdf', 1: 'kraft.pdf', 2: 'arbeit.pdf', 3: 'linsen.pdf' } });

describe('ui_strukturentwurf: Inhalte am Punkt (TG-3f)', () => {
  it('zeigt je Punkt die Zahl seiner Dateien — Namen nicht im Baum —, beschreibt den Eintrag damit', async () => {
    const { el } = await render(AUS_ORDNERN);
    const [mechanik, optik, akustik] = items(el);
    const beschreibung = (i: HTMLElement) => (i.getAttribute('aria-describedby') ?? '').split(' ')
      .map((id) => el.querySelector(`#${id}`)?.textContent).join(' ');
    expect(beschreibung(mechanik)).toBe('3 Dateien');
    expect(beschreibung(optik)).toBe('1 Datei');
    expect(akustik.hasAttribute('aria-describedby')).toBe(false);
    // Paket N3: die Namen stehen nur aufklappbar beim gewählten Punkt (zugeklappt), nie im Baum
    expect(el.querySelector('[role="tree"]')?.textContent).not.toContain('hebel.pdf');
    expect(el.querySelector('details.ui-strukturentwurf__punktinhalte:not([open])')?.textContent).toContain('hebel.pdf');
  });

  it('auf Englisch', async () => {
    const { el } = await render(AUS_ORDNERN, { sprache: 'en' });
    expect(text(el)).toContain('3 files');
    expect(text(el)).toContain('1 file');
  });

  it('beim Umbenennen und Verschieben bleiben die Inhalte am Punkt, beim Löschen gehen sie nach „nicht zugeordnet“', async () => {
    const { f, el } = await render(AUS_ORDNERN);
    const [mechanik] = items(el);
    mechanik.focus();
    await taste(f, mechanik, 'ArrowDown', { altKey: true, shiftKey: true });
    expect(titel(el)).toEqual(['Optik', 'Mechanik', 'Akustik']);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.value = 'Kräfte';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    const optik = items(el)[0];
    optik.focus();
    await taste(f, optik, 'Delete');
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [daten] = h.antworten.mock.calls[0];
    expect(daten.collection.map((k: { title: string }) => k.title)).toEqual(['Kräfte', 'Akustik']);
    expect(daten.collection[0].contents).toEqual(AUS_ORDNERN.collection[0].contents);
    // Review N3, MINOR 9: die Dateien des gelöschten Punkts gehen nicht verloren
    expect(JSON.stringify(daten.collection)).not.toContain('"3"');
    expect(daten.unassigned).toEqual([{ id: '3', reason: 'no_matching_node' }]);
    // die Namen bleiben unter den Chatbot-Angaben
    expect(daten.metadata.generation.boerdi.inhalte['3']).toBe('linsen.pdf');
  });

  it('das Manifest kennt contents an jedem Punkt (Eingabe und Antwort), optional', () => {
    for (const teil of [manifest.eingabe, manifest.antwort] as unknown as
      { $defs: Record<string, { properties: Record<string, { items?: { $ref?: string } }>; required?: string[] }> }[]) {
      expect(teil.$defs['felder'].properties['contents'].items?.$ref).toBe('#/$defs/verweis');
      expect(teil.$defs['felder'].required).not.toContain('contents');
      expect(teil.$defs['verweis'].required).toEqual(['id']);
    }
  });
});

// ── Plan 2026-12-25, EF-C: Zahl der Inhalte in edu-sharing (`boerdi.knoten[key].inhalte_anzahl`) ──

describe('ui_strukturentwurf: Zahl der Inhalte in edu-sharing (EF-C)', () => {
  const BESTAND = v2('Mathematik', [
    { id: 'k1', titel: 'Algebra', nodeId: NODE }, { id: 'k2', titel: 'Geometrie' }, { id: 'k3', titel: 'Stochastik' },
    { id: 'k4', titel: 'Analysis' },
  ], { quelle: 'wlo', knoten: { k1: { inhalte_anzahl: 70, url: 'https://x.test/algebra', mehr: true },
    k2: { inhalte_anzahl: 1 }, k3: { inhalte_anzahl: 0 } } });
  /** Je Titel die Texte hinter `aria-describedby`; sie stehen auch sichtbar in der Zeile. */
  const zahlen = (el: ShadowRoot) => Object.fromEntries(items(el).map((i) => {
    const teile = (i.getAttribute('aria-describedby') ?? '').split(' ').filter(Boolean)
      .map((id) => el.querySelector(`#${id}`)?.textContent ?? '');
    expect(i.firstElementChild?.textContent).toBe([name(el, i), ...teile].join(''));
    return [name(el, i), teile];
  }));

  it('steht am Punkt und beschreibt ihn: 70, 1, 0 — ohne Angabe nichts', async () => {
    const { el } = await render(BESTAND);
    expect(zahlen(el)).toEqual({ Algebra: ['70 Inhalte'], Geometrie: ['1 Inhalt'], Stochastik: ['0 Inhalte'], Analysis: [] });
    expect(items(el)[3].hasAttribute('aria-describedby')).toBe(false);
    const en = await render(BESTAND, { sprache: 'en' });
    expect(zahlen(en.el)).toEqual({ Algebra: ['70 items'], Geometrie: ['1 item'], Stochastik: ['0 items'], Analysis: [] });
  });

  it('getrennt von der Zahl der Dateien: beide stehen am Punkt', async () => {
    const { el } = await render(mitAngaben(AUS_ORDNERN, { knoten: { k1: { inhalte_anzahl: 12 } } }));
    expect(zahlen(el)).toEqual({ Mechanik: ['12 Inhalte', '3 Dateien'], Optik: ['1 Datei'], Akustik: [] });
    // ohne Ordner hießen sonst beide Zahlen „Inhalte“
    const wlo = await render(mitAngaben(AUS_ORDNERN, { quelle: 'wlo', knoten: { k1: { inhalte_anzahl: 12 } } }));
    expect(zahlen(wlo.el)).toEqual({ Mechanik: ['12 Inhalte', '3 zugeordnet'], Optik: ['1 Inhalt'], Akustik: [] });
  });

  it('bleibt beim Umbenennen, Verschieben und nach Rückgängig am Punkt; ein neuer Punkt hat keine', async () => {
    const { f, el } = await render(BESTAND);
    const [algebra] = items(el);
    algebra.focus();
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.value = 'Rechnen';
    feld.dispatchEvent(new Event('input'));
    await taste(f, items(el)[0], 'ArrowDown', { altKey: true, shiftKey: true });
    knopf(el, 'Auf gleicher Ebene').click();
    expect(zahlen(el)).toEqual({ Geometrie: ['1 Inhalt'], Rechnen: ['70 Inhalte'], 'Neuer Knoten': [],
      Stochastik: ['0 Inhalte'], Analysis: [] });
    items(el)[1].focus();
    await taste(f, items(el)[1], 'Delete');
    expect(zahlen(el)['Rechnen']).toBeUndefined();
    knopf(el, 'Rückgängig').click();
    expect(zahlen(el)['Rechnen']).toEqual(['70 Inhalte']);
  });

  it('geht mit Antwort und Download zurück; Angaben gelöschter Punkte fallen weg', async () => {
    const { f, el } = await render(BESTAND);
    items(el)[1].focus();
    await taste(f, items(el)[1], 'Delete');
    knopf(el, 'Als JSON herunterladen').click();
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const soll = { k1: { inhalte_anzahl: 70, url: 'https://x.test/algebra', mehr: true }, k3: { inhalte_anzahl: 0 } };
    const [antwort] = h.antworten.mock.calls[0];
    expect(angaben(antwort).knoten).toEqual(soll);
    expect(angaben(JSON.parse(h.herunterladen.mock.calls[0][2])).knoten).toEqual(soll);
    // nach der Antwort zeigt das Modul den Stand der Person — mit ihren Zahlen
    const danach = await render(BESTAND, { nurLesen: true, antwort });
    expect(zahlen(danach.el)).toEqual({ Algebra: ['70 Inhalte'], Stochastik: ['0 Inhalte'], Analysis: [] });
  });
});

describe('ui_strukturentwurf: Auswahl des Entwurfs (Nachprüfung TG-3d–f, MINOR 2)', () => {
  it('`quelle_block` geht mit der Antwort unverändert zurück', async () => {
    const { el } = await render(mitAngaben(AUS_ORDNERN, { quelle_block: 'bauswahl1' }));
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [daten] = h.antworten.mock.calls[0];
    expect(daten.metadata.generation.boerdi.quelle_block).toBe('bauswahl1');
  });

  it('das Manifest kennt `quelle_block` in Eingabe und Antwort', () => {
    for (const teil of [manifest.eingabe, manifest.antwort] as unknown as { $defs: { metadata: { properties: {
      generation: { properties: { boerdi: { properties: Record<string, { pattern?: string }> } } } } } } }[]) {
      expect(teil.$defs.metadata.properties.generation.properties.boerdi.properties['quelle_block'].pattern)
        .toBe('^[a-z0-9]{8,32}$');
    }
  });
});

describe('ui_strukturentwurf (Element) — Format v2 (Plan 2026-12-15, TE-4)', () => {
  const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
  const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
  const SEK1 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1';
  const LEHRER = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';
  const BIO = 'http://w3id.org/openeduhub/vocabs/discipline/080';
  // MS-1: je Feld eine aufklappbare Liste mit Kästchen (`<details>` → `<fieldset>`)
  const vorgabe = (el: ShadowRoot, feld: string) => el.querySelector<HTMLFieldSetElement>(`fieldset[data-vorgabe="${feld}"]`)!;
  const vokabular = (el: ShadowRoot, feld: string) => el.querySelector<HTMLFieldSetElement>(`fieldset[data-vokabular="${feld}"]`)!;
  const kaestchen = (fs: HTMLFieldSetElement, uri: string) =>
    fs.querySelector<HTMLInputElement>(`input[type="checkbox"][value="${uri}"]`)!;
  const gewaehlt = (fs: HTMLFieldSetElement) =>
    [...fs.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].filter((i) => i.checked).map((i) => i.value);
  const kurz = (fs: HTMLFieldSetElement) => fs.closest('details')?.querySelector('summary')?.textContent;
  const schalte = async (f: { whenStable(): Promise<unknown> }, fs: HTMLFieldSetElement, uri: string) => {
    kaestchen(fs, uri).click();
    await f.whenStable();
  };
  const tippe = async (f: { whenStable(): Promise<unknown> }, feld: HTMLInputElement, wert: string) => {
    feld.dispatchEvent(new Event('focus'));
    feld.value = wert;
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
  };
  const vorgemerkt = () => h.vormerken.mock.calls.at(-1)![0] as Record<string, any>;
  const rahmen = (d: Record<string, any>) => d['metadata'].generation.frame;
  const props = (d: Record<string, any>, i: number) => d['collection'][i].properties ?? {};

  it('Vorgaben-Kopf (MS-1): je Feld eine Mehrfachauswahl aus dem Rahmen, Zusammenfassung sichtbar', async () => {
    const { el } = await render(BEISPIEL);
    expect(el.querySelector('[role="group"][aria-label="Vorgaben für alle Knoten"]')).not.toBeNull();
    expect(gewaehlt(vorgabe(el, 'fach'))).toEqual([PHYSIK]);
    expect(gewaehlt(vorgabe(el, 'stufe'))).toEqual([SEK1]);
    expect(gewaehlt(vorgabe(el, 'rolle'))).toEqual([]);
    expect(kurz(vorgabe(el, 'fach'))).toBe('Fach: Physik');
    expect(kurz(vorgabe(el, 'rolle'))).toBe('Zielgruppe: keine Vorgabe');
    expect(vorgabe(el, 'fach').querySelector('legend')?.textContent).toBe('Fach');
    expect(kaestchen(vorgabe(el, 'fach'), CHEMIE).closest('label')?.textContent).toBe('Chemie');
    expect(vorgabe(el, 'fach').querySelectorAll('input[type="checkbox"]').length).toBeGreaterThan(60);
    // lange Liste (Fach): ein Filterfeld mit Namen; die kurzen nicht
    expect(vorgabe(el, 'fach').querySelector('input[type="search"]')?.getAttribute('aria-label')).toBe('Fach filtern');
    expect(vorgabe(el, 'rolle').querySelector('input[type="search"]')).toBeNull();
    expect(el.querySelector('select')).toBeNull();
  });

  it('Vorgabe ändern (MS-1): Liste, angesagt, vorgemerkt, Rückgängig; Fokus und Aufklappen bleiben', async () => {
    const { f, el } = await render(BEISPIEL);
    vorgabe(el, 'fach').closest('details')!.open = true;
    vorgabe(el, 'fach').closest('details')!.dispatchEvent(new Event('toggle'));
    kaestchen(vorgabe(el, 'fach'), CHEMIE).focus();
    await schalte(f, vorgabe(el, 'fach'), CHEMIE);
    expect(ansage(el)).toBe('Vorgabe Fach: Physik, Chemie. Gilt für alle Knoten ohne eigenen Wert.');
    expect(vorgemerkt()).toMatchObject({ bearbeitet: true });
    expect(rahmen(vorgemerkt())).toMatchObject({ discipline_uri: [PHYSIK, CHEMIE], educational_context_uri: [SEK1] });
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([PHYSIK, CHEMIE]);    // die Punkte „wie Vorgabe“ folgen
    expect(vorgemerkt()['metadata'].vocab_labels[CHEMIE]).toBe('Chemie');
    expect(kurz(vorgabe(el, 'fach'))).toBe('Fach: Physik, Chemie');
    expect(vorgabe(el, 'fach').closest('details')!.open).toBe(true);     // bleibt aufgeklappt
    expect(el.activeElement).toBe(kaestchen(vorgabe(el, 'fach'), CHEMIE));   // der Fokus findet zurück
    await schalte(f, vorgabe(el, 'fach'), PHYSIK);
    expect(rahmen(vorgemerkt()).discipline_uri).toEqual([CHEMIE]);
    knopf(el, 'Rückgängig').click();
    knopf(el, 'Rückgängig').click();
    await f.whenStable();
    expect(gewaehlt(vorgabe(el, 'fach'))).toEqual([PHYSIK]);
    expect(vorgemerkt()).toMatchObject({ bearbeitet: false });
    expect(rahmen(vorgemerkt()).discipline_uri).toEqual([PHYSIK]);
    await schalte(f, vorgabe(el, 'rolle'), LEHRER);
    expect(rahmen(vorgemerkt()).intended_end_user_role_uri).toEqual([LEHRER]);
    await schalte(f, vorgabe(el, 'fach'), PHYSIK);
    expect(ansage(el)).toBe('Keine Vorgabe mehr für Fach.');
    expect(rahmen(vorgemerkt()).discipline_uri).toEqual([]);
    expect(props(vorgemerkt(), 0)).not.toHaveProperty(FACH);
  });

  it('MS-1: mehrere Werte im Rahmen bleiben beim Ändern erhalten (kein stilles Kürzen)', async () => {
    const { f, el } = await render(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK, CHEMIE] }));
    expect(gewaehlt(vorgabe(el, 'fach')).sort()).toEqual([CHEMIE, PHYSIK].sort());
    expect(kurz(vorgabe(el, 'fach'))).toBe('Fach: Physik, Chemie');
    expect(text(el)).not.toContain('Bisher mehrere Werte');
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(rahmen(h.antworten.mock.calls[0][0]).discipline_uri).toEqual([PHYSIK, CHEMIE]);   // unverändert: bleibt
    await schalte(f, vorgabe(el, 'fach'), BIO);
    expect(rahmen(vorgemerkt()).discipline_uri).toEqual([PHYSIK, CHEMIE, BIO]);
    await schalte(f, vorgabe(el, 'stufe'), SEK1);
    expect(rahmen(vorgemerkt()).discipline_uri).toEqual([PHYSIK, CHEMIE, BIO]);
  });

  it('MS-1: Filter bei langer Liste (bleibt beim Neuzeichnen), Esc schließt nur die Liste, von Hand mehr als 20 (MS-E7)', async () => {
    const { f, el } = await render(BEISPIEL);
    const sichtbar = () => [...vorgabe(el, 'fach').querySelectorAll<HTMLLabelElement>('label')]
      .filter((l) => !l.hidden).map((l) => l.textContent);
    const filter = () => vorgabe(el, 'fach').querySelector<HTMLInputElement>('input[type="search"]')!;
    const zahl = h.vormerken.mock.calls.length;
    filter().value = 'CHEM';
    filter().dispatchEvent(new Event('input', { bubbles: true }));
    expect(sichtbar()).toContain('Chemie');
    expect(sichtbar()).not.toContain('Physik');
    expect(h.vormerken.mock.calls.length).toBe(zahl);                 // Filtern ändert nichts am Stand
    await schalte(f, vorgabe(el, 'fach'), CHEMIE);
    expect(filter().value).toBe('CHEM');
    expect(sichtbar()).not.toContain('Physik');
    expect(sichtbar()).toContain('Chemie');
    const details = vorgabe(el, 'fach').closest('details')!;
    details.open = true;
    const box = kaestchen(vorgabe(el, 'fach'), CHEMIE);
    box.focus();
    const draussen = vi.fn();
    document.addEventListener('keydown', draussen);
    box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, composed: true, cancelable: true }));
    document.removeEventListener('keydown', draussen);
    expect(details.open).toBe(false);
    expect(el.activeElement).toBe(details.querySelector('summary'));
    expect(draussen).not.toHaveBeenCalled();                          // das Chat-Fenster bleibt offen
    // MS-E7 (Nutzer 17.12.): von Hand gehen mehr als 20 Werte je Feld — das 31. kommt dazu, nichts fällt weg
    const dreissig = optionen('fach').slice(0, 30).map((o) => o.uri);
    const voll = await render(mitRahmen(BEISPIEL, { discipline_uri: dreissig }));
    expect(gewaehlt(vorgabe(voll.el, 'fach'))).toHaveLength(30);
    await schalte(voll.f, vorgabe(voll.el, 'fach'), optionen('fach')[30].uri);
    expect(ansage(voll.el)).not.toBe('Höchstens 500 Werte je Feld.');
    expect(gewaehlt(vorgabe(voll.el, 'fach'))).toHaveLength(31);
  });

  it('TV-8 (Review, MINOR 3): der Rahmen geht nur mit bekannten URIs hinaus (Antwort, Vormerkung, Download)', async () => {
    const HS = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/';
    const { f, el } = await render(mitRahmen(BEISPIEL, {
      discipline_uri: [PHYSIK, 'Physik', `${HS}erfunden`, `${PHYSIK}/`], intended_end_user_role_uri: ['http://example.org/x'],
    }));
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(rahmen(h.antworten.mock.calls[0][0])).toEqual({ discipline_uri: [PHYSIK], intended_end_user_role_uri: [] });
    await schalte(f, vorgabe(el, 'stufe'), SEK1);
    expect(rahmen(vorgemerkt())).toEqual({ discipline_uri: [PHYSIK], educational_context_uri: [SEK1],
      intended_end_user_role_uri: [] });
  });

  it('nur lesend: keine Auswahl, die Vorgaben als Text — alle Werte', async () => {
    const { el } = await render(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK, CHEMIE], intended_end_user_role_uri: [LEHRER] }),
      { nurLesen: true });
    expect(el.querySelector('select, input[type="checkbox"], details fieldset')).toBeNull();
    expect(text(el)).toContain('Fach: Physik, Chemie');
    expect(text(el)).toContain('Zielgruppe: Lehrer/in');
  });

  it('nur lesend ohne Rahmen: Freitexte als Liste mit „, “ verbunden, auch die Zielgruppe (MS-Nachzug)', async () => {
    const { el } = await render(mitAngaben(mitRahmen(BEISPIEL, {}), {
      fach: ['Physik', 'Chemie'], bildungsstufe: ['Sekundarstufe I', 'Sekundarstufe II'], zielgruppe: 'Lehrer/in' }),
    { nurLesen: true });
    expect(text(el)).toContain('Fach: Physik, Chemie');
    expect(text(el)).toContain('Bildungsstufe: Sekundarstufe I, Sekundarstufe II');
    expect(text(el)).toContain('Zielgruppe: Lehrer/in');
  });

  it('Kurztitel: höchstens 20, Platzhalter folgt dem Titel, geht mit der Antwort', async () => {
    const { f, el } = await render(BEISPIEL);
    const kurz = el.querySelector<HTMLInputElement>('[data-feld="kurztitel"]')!;
    expect(kurz.maxLength).toBe(20);
    expect(kurz.placeholder).toBe('Ausbreitung des');
    expect(el.querySelector(`#${kurz.getAttribute('aria-describedby')}`)?.textContent).toContain('Höchstens 20 Zeichen');
    const titelFeld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    await tippe(f, titelFeld, 'Licht');
    expect(kurz.placeholder).toBe('Licht');
    titelFeld.dispatchEvent(new Event('blur'));
    await tippe(f, kurz, 'Lichtweg');
    kurz.dispatchEvent(new Event('blur'));               // TV-8: beim Tippen entprellt, beim Verlassen sofort
    expect(vorgemerkt()['collection'][0]).toMatchObject({ title: 'Licht', shorttitle: 'Lichtweg' });
    expect(props(vorgemerkt(), 0)).toMatchObject({ 'cm:title': ['Licht'], 'ccm:collectionshorttitle': ['Lichtweg'] });
  });

  it('Vokabular je Punkt (MS-1): „wie Vorgabe“ zeigt die Vorgaben, eigene Liste, „Wie die Vorgaben“ setzt zurück', async () => {
    const { f, el } = await render(BEISPIEL);
    expect(kurz(vokabular(el, 'fach'))).toBe('Fach: wie Vorgabe (Physik)');
    expect(kurz(vokabular(el, 'rolle'))).toBe('Zielgruppe: wie Vorgabe (keine)');
    expect(gewaehlt(vokabular(el, 'fach'))).toEqual([PHYSIK]);                  // die wirksamen Werte
    expect(vokabular(el, 'fach').textContent).toContain('Ohne eigene Wahl gilt die Vorgabe.');
    expect(knopf(el, 'Wie die Vorgaben')).toBeUndefined();
    await schalte(f, vokabular(el, 'fach'), CHEMIE);
    expect(ansage(el)).toBe('Fach von „Ausbreitung des Lichts“: Physik, Chemie.');
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([PHYSIK, CHEMIE]);
    expect(kurz(vokabular(el, 'fach'))).toBe('Fach: Physik, Chemie');
    await schalte(f, vokabular(el, 'fach'), PHYSIK);
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([CHEMIE]);
    const zurueck = knopf(el, 'Wie die Vorgaben');
    zurueck.focus();
    zurueck.click();
    await f.whenStable();
    expect(ansage(el)).toBe('Fach von „Ausbreitung des Lichts“: wie Vorgabe.');
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([PHYSIK]);                    // der Punkt trägt den wirksamen Wert
    expect(kurz(vokabular(el, 'fach'))).toBe('Fach: wie Vorgabe (Physik)');
    expect(el.activeElement).toBe(kaestchen(vokabular(el, 'fach'), PHYSIK));    // der Knopf ist weg: ins Feld
    await schalte(f, vokabular(el, 'rolle'), LEHRER);
    await schalte(f, vokabular(el, 'rolle'), LEHRER);                           // leer = wie Vorgabe
    expect(ansage(el)).toBe('Zielgruppe von „Ausbreitung des Lichts“: wie Vorgabe.');
    expect(props(vorgemerkt(), 0)).not.toHaveProperty(ROLLE);
  });

  it('TV-8 (Review, MINOR 4): ein bekannter Wert außerhalb der Liste steht als eigener Eintrag', async () => {
    const HS = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n044';
    const HS2 = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0';
    const d = mitRahmen(BEISPIEL, { discipline_uri: [HS2] });
    const mitLabel: EntwurfDaten = { ...d, metadata: { ...d.metadata, vocab_labels: { [HS]: 'Osteuropa-Studien' } },
      collection: d.collection.map((k, i) => (i ? k : { ...k, properties: { ...k.properties, [FACH]: [HS, CHEMIE] } })) };
    const { f, el } = await render(mitLabel);
    const s = vokabular(el, 'fach');
    expect(gewaehlt(s).sort()).toEqual([CHEMIE, HS].sort());
    expect(kaestchen(s, HS).closest('label')?.textContent).toBe('Osteuropa-Studien');
    expect(kurz(s)).toBe('Fach: Osteuropa-Studien, Chemie');
    expect(gewaehlt(vorgabe(el, 'fach'))).toEqual([HS2]);
    expect(kaestchen(vorgabe(el, 'fach'), HS2).closest('label')?.textContent).toBe(HS2);   // ohne Label: die URI
    await schalte(f, vokabular(el, 'fach'), CHEMIE);
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([HS]);                       // das Hochschulfach bleibt
  });

  it('MS-Fix (Review MINOR 2/3/4): die Vorgabe abwählen ändert nichts, sagt warum; geerbte Kästchen gekennzeichnet', async () => {
    const { f, el } = await render(mitPunkten(BEISPIEL, [{ id: 'k1', titel: 'Ohne' }]));
    const zahl = h.vormerken.mock.calls.length;
    const s = vokabular(el, 'fach');
    expect(kaestchen(s, PHYSIK).closest('label')?.textContent).toBe('Physik (wie Vorgabe)');
    expect(kaestchen(s, CHEMIE).closest('label')?.textContent).toBe('Chemie');
    // der Hinweis „wie Vorgabe“ hängt am Feld
    expect(el.querySelector(`#${s.getAttribute('aria-describedby')}`)?.textContent).toBe('Ohne eigene Wahl gilt die Vorgabe.');
    await schalte(f, s, PHYSIK);
    expect(ansage(el)).toBe('„Physik“ ist die Vorgabe. Ohne eigene Wahl gilt sie; wähle andere Werte, um sie zu ersetzen.');
    expect(h.vormerken.mock.calls.length).toBe(zahl + 1);
    expect(vorgemerkt()).toMatchObject({ bearbeitet: false });                 // kein grundloser Schritt
    expect(props(vorgemerkt(), 0)).not.toHaveProperty(FACH);
    expect(gewaehlt(vokabular(el, 'fach'))).toEqual([PHYSIK]);
    await schalte(f, vokabular(el, 'fach'), CHEMIE);
    expect(kaestchen(vokabular(el, 'fach'), PHYSIK).closest('label')?.textContent).toBe('Physik');   // eigene Wahl
    expect(vokabular(el, 'fach').hasAttribute('aria-describedby')).toBe(false);
  });

  it('MS-Fix (Review MINOR 5): ein abgewähltes Hochschulfach aus den Daten bleibt wählbar', async () => {
    const HS = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n044';
    const d = mitPunkten(BEISPIEL, [{ id: 'k1', titel: 'Eins', properties: { [FACH]: [HS, CHEMIE] } }]);
    const { f, el } = await render({ ...d, metadata: { ...d.metadata, vocab_labels: { [HS]: 'Osteuropa-Studien' } } });
    await schalte(f, vokabular(el, 'fach'), HS);
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([CHEMIE]);
    expect(kaestchen(vokabular(el, 'fach'), HS).checked).toBe(false);
    expect(kaestchen(vokabular(el, 'fach'), HS).closest('label')?.textContent).toBe('Osteuropa-Studien');
    expect(kaestchen(vorgabe(el, 'stufe'), HS)).toBeNull();                    // nur beim Fach
    await schalte(f, vokabular(el, 'fach'), HS);
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([CHEMIE, HS]);
  });

  it('MS-Fix (Review NIT 8): Filter mit dir="auto", „Keine Treffer“, Zustand je Punkt', async () => {
    const { f, el } = await render(mitPunkten(BEISPIEL, [{ id: 'k1', titel: 'Eins' }, { id: 'k2', titel: 'Zwei' }]));
    const filter = () => vokabular(el, 'fach').querySelector<HTMLInputElement>('input[type="search"]')!;
    const leer = () => [...vokabular(el, 'fach').querySelectorAll('p')].find((p) => p.textContent === 'Keine Treffer');
    expect(filter().dir).toBe('auto');
    expect(filter().placeholder).toBe('Fach filtern');                         // MS-Fix2 (MINOR 6): sichtbar
    expect(leer()?.hidden).toBe(true);
    filter().value = 'xyz';
    filter().dispatchEvent(new Event('input', { bubbles: true }));
    expect(leer()?.hidden).toBe(false);
    expect(ansage(el)).toBe('Keine Treffer');                                  // über die Statuszeile
    filter().value = 'physik';
    filter().dispatchEvent(new Event('input', { bubbles: true }));
    expect(ansage(el)).toMatch(/^\d+ Treffer$/);
    vokabular(el, 'fach').closest('details')!.open = true;
    vokabular(el, 'fach').closest('details')!.dispatchEvent(new Event('toggle'));
    const zwei = items(el)[1];
    zwei.click();
    await f.whenStable();
    expect(filter().value).toBe('');                                           // wandert nicht zum nächsten Punkt
    expect(vokabular(el, 'fach').closest('details')!.open).toBe(false);
  });

  it('TV-8 (Review, NIT 12): Fremdtext trägt dir="auto" (Baum, Leiste, Kopf, Leseansicht)', async () => {
    const { el } = await render(BEISPIEL);
    expect(el.querySelector('.ui-strukturentwurf__titel')?.getAttribute('dir')).toBe('auto');
    expect(el.querySelector('.ui-strukturentwurf__ziel')?.getAttribute('dir')).toBe('auto');
    expect(el.querySelector('.ui-strukturentwurf__kopf [dir="auto"]')?.textContent).toBe(BEISPIEL.metadata.title);
    document.body.innerHTML = '';
    const lesen = await render(BEISPIEL, { nurLesen: true });
    const details = lesen.el.querySelector('.ui-strukturentwurf__details--lesen')!;
    expect([...details.querySelectorAll('p')].slice(0, 2).map((p) => p.getAttribute('dir'))).toEqual(['auto', 'auto']);
  });

  it('ein neuer Rahmen gleich dem Punktwert nimmt den Punktwert zurück (wie das Backend)', async () => {
    const { f, el } = await render(BEISPIEL);
    await schalte(f, vokabular(el, 'fach'), CHEMIE);                 // Punkt: Physik, Chemie
    await schalte(f, vorgabe(el, 'fach'), CHEMIE);                   // Rahmen: Physik, Chemie
    expect(props(vorgemerkt(), 0)[FACH]).toEqual([PHYSIK, CHEMIE]);
    expect(kurz(vokabular(el, 'fach'))).toBe('Fach: wie Vorgabe (Physik, Chemie)');
  });

  it('Nutzer 15.12. (TV-5): Freitext oder fremde URIs landen nie in den Properties', async () => {
    // was die Daten an Fremdem tragen, bietet die Auswahl nicht an und die Antwort lässt es weg
    const daten = mitPunkten(BEISPIEL, [{ id: 'k1', titel: 'Licht',
      properties: { [FACH]: ['Physik frei', 'http://example.org/fremd'], [ROLLE]: ['Lehrer'] } }]);
    const { f, el } = await render(daten);
    const werte = [...vokabular(el, 'fach').querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].map((i) => i.value);
    expect(werte).not.toContain('Physik frei');
    expect(werte).not.toContain('http://example.org/fremd');
    expect(props(vorgemerkt(), 0)).not.toHaveProperty(FACH);
    expect(props(vorgemerkt(), 0)).not.toHaveProperty(ROLLE);
    // ein untergeschobenes Kästchen mit Freitext wird abgelehnt (der Grund angesagt), nichts gespeichert
    const unterschieben = async (fs: HTMLFieldSetElement, wert: string) => {
      const fremd = document.createElement('input');
      fremd.type = 'checkbox';
      fremd.value = wert;
      fs.append(fremd);
      fremd.click();
      await f.whenStable();
    };
    for (const [feld, wert] of [['fach', 'Physik frei'], ['rolle', 'http://example.org/fremd']] as const) {
      await unterschieben(vokabular(el, feld), wert);
      // derselbe Satz ein zweites Mal kommt nach einer kurzen Pause (Ansage-Kern) — der erste sofort
      if (feld === 'fach') expect(ansage(el)).toBe('Diesen Wert gibt es in der Liste nicht.');
    }
    expect(JSON.stringify(vorgemerkt())).not.toContain('Physik frei');
    expect(JSON.stringify(vorgemerkt())).not.toContain('example.org');
    await unterschieben(vorgabe(el, 'stufe'), 'Oberstufe');
    expect(JSON.stringify(vorgemerkt())).not.toContain('Oberstufe');
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const [antwort] = h.antworten.mock.calls[0];
    expect(props(antwort, 0)).not.toHaveProperty(FACH);
    expect(JSON.stringify(antwort)).not.toMatch(/Physik frei|example\.org|Oberstufe|"Lehrer"/);
  });

  it('Leseansicht zeigt die wirksamen Werte und den Kurztitel', async () => {
    const daten = mitPunkten(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK], educational_context_uri: [SEK1],
      intended_end_user_role_uri: [LEHRER] }),
    [{ id: 'k1', titel: 'Licht', shorttitle: 'Li', properties: { [FACH]: [CHEMIE] } }]);
    const { el } = await render(daten, { nurLesen: true });
    const lesen = el.querySelector('.ui-strukturentwurf__details--lesen')?.textContent ?? '';
    expect(lesen).toContain('Kurztitel: Li');
    expect(lesen).toContain('Fach: Chemie');
    expect(lesen).toContain('Bildungsstufe: Sekundarstufe I');
    expect(lesen).toContain('Zielgruppe: Lehrer/in');
  });

  it('Titel leer: Feldfehler am Feld, „Übernehmen“ gesperrt mit sichtbarem Grund', async () => {
    const { f, el } = await render(BEISPIEL);
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    await tippe(f, feld, ' ');
    expect(feld.getAttribute('aria-invalid')).toBe('true');
    expect(el.querySelector(`#${feld.getAttribute('aria-describedby')}`)?.textContent).toBe('Der Titel fehlt.');
    const haupt = knopf(el, 'Ganzen Entwurf übernehmen');
    expect(haupt.getAttribute('aria-disabled')).toBe('true');
    expect(el.querySelector(`#${haupt.getAttribute('aria-describedby')}`)?.textContent).toBe(
      'Ein Knoten hat keinen Titel. Ergänze ihn, dann kannst du übernehmen.');
    haupt.click();
    expect(h.antworten).not.toHaveBeenCalled();
    expect(ansage(el)).toBe('Ein Knoten hat keinen Titel. Ergänze ihn, dann kannst du übernehmen.');
    f.knoten.beschaeftigt = false;                                // der Spiegel hebt die Sperre nicht auf
    expect(knopf(el, 'Ganzen Entwurf übernehmen').getAttribute('aria-disabled')).toBe('true');
    await tippe(f, feld, 'Licht');
    expect(feld.hasAttribute('aria-invalid')).toBe(false);
    expect(knopf(el, 'Ganzen Entwurf übernehmen').hasAttribute('aria-disabled')).toBe(false);
  });

  it('Status: Feldänderung macht unchanged → changed, Umsortieren lässt den Status, neue Punkte new', async () => {
    const daten = v2('T', [
      { id: 'a', titel: 'A', status: 'unchanged' }, { id: 'b', titel: 'B', status: 'unchanged' },
      { id: 'c', titel: 'C', status: 'suggested', confidence: 0.3 }], { quelle: 'wlo' });
    const { f, el } = await render(daten);
    await tippe(f, el.querySelector<HTMLInputElement>('#se-b0000001-titel')!, 'A2');
    el.querySelector<HTMLInputElement>('#se-b0000001-titel')!.dispatchEvent(new Event('blur'));
    expect(vorgemerkt()['collection'][0].status).toBe('changed');
    items(el)[1].focus();
    await taste(f, items(el)[1], 'ArrowUp', { altKey: true, shiftKey: true });
    expect(vorgemerkt()['collection'].map((k: { key: string; status?: string }) => [k.key, k.status])).toEqual(
      [['b', 'unchanged'], ['a', 'changed'], ['c', 'suggested']]);
    items(el)[2].focus();
    await schalte(f, vokabular(el, 'fach'), CHEMIE);
    expect(vorgemerkt()['collection'][2]).toMatchObject({ status: 'changed', properties: { [FACH]: [CHEMIE] } });
    expect(vorgemerkt()['collection'][2]).not.toHaveProperty('confidence');
    knopf(el, 'Auf gleicher Ebene').click();
    await f.whenStable();
    expect(vorgemerkt()['collection'][3].status).toBe('new');
  });

  it('Antwort und Download tragen Beschreibung, Rahmen, Version — nie uebernahme und gelesen', async () => {
    const basis = mitRahmen(BEISPIEL, { intended_end_user_role_uri: [LEHRER] });
    const daten = mitAngaben({ ...basis, metadata: { ...basis.metadata, description: 'Ein Baum.', version: 'v3' } }, {
      uebernahme: { quelle: 'redaktion', zaehler: 1 },
      gelesen: [{ name: 'd.pdf', zeichen: 1, weg: 'ganz', anfang: 'x', abschnitte: [] }] });
    const { el } = await render(daten);
    knopf(el, 'Als JSON herunterladen').click();
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    const json = JSON.parse(h.herunterladen.mock.calls[0][2]);
    const [antwort] = h.antworten.mock.calls[0];
    for (const d of [json, antwort]) {
      expect(d.metadata).toMatchObject({ description: 'Ein Baum.', version: 'v3',
        generation: { frame: { intended_end_user_role_uri: [LEHRER] } } });
      expect(d.metadata.generation.boerdi).not.toHaveProperty('uebernahme');
      expect(d.metadata.generation.boerdi).not.toHaveProperty('gelesen');
    }
    expect(json.typ).toBe('wlo.themenbaum@2');
    // die Antwort hält das Schema ein (keine unbekannten Felder)
    for (const feld of Object.keys(antwort).filter((k) => antwort[k] !== undefined)) {
      expect(Object.keys(manifest.antwort.properties)).toContain(feld);
    }
    for (const feld of Object.keys(antwort.metadata).filter((k) => antwort.metadata[k] !== undefined)) {
      expect(Object.keys(manifest.antwort.$defs.metadata.properties)).toContain(feld);
    }
  });

  it('Übernahme aus der Redaktion: steigt der Zähler, gilt der neue Stand (Rückgängig, Hinweise, vorgemerkt)', async () => {
    const { f, el } = await render(BEISPIEL);
    items(el)[1].focus();                                          // aktiv: Reflexion (k2)
    const basis = mitRahmen(mitPunkten(BEISPIEL, [{ id: 'k2', titel: 'Reflexion', status: 'unchanged' },
      { id: 'x1', titel: 'Neu' }]), { discipline_uri: [CHEMIE] });
    const neu = mitAngaben({ ...basis, metadata: { ...basis.metadata, title: 'Optik neu', description: 'Aus der Redaktion.' } },
      { uebernahme: { quelle: 'redaktion', zaehler: 1, hinweise: ['Titel von „Neu“ auf 120 Zeichen gekürzt.'] } });
    f.knoten.daten = neu as unknown as Record<string, unknown>;
    await f.whenStable();
    expect(titel(el)).toEqual(['Reflexion', 'Neu']);
    expect(ansage(el)).toBe('Aus der Bearbeitungsansicht übernommen.');
    expect(el.querySelector('#se-b0000001-titel')).toHaveProperty('value', 'Reflexion');   // aktiver Punkt bleibt
    expect(text(el)).toContain('Hinweise zur Übernahme');
    expect([...el.querySelectorAll('.ui-strukturentwurf__hinweis li')].map((li) => li.textContent)).toEqual(
      ['Titel von „Neu“ auf 120 Zeichen gekürzt.']);
    expect(gewaehlt(vorgabe(el, 'fach'))).toEqual([CHEMIE]);
    expect(vorgemerkt()).toMatchObject({ bearbeitet: true, metadata: { title: 'Optik neu',
      description: 'Aus der Redaktion.', generation: { frame: { discipline_uri: [CHEMIE] } } } });
    expect(vorgemerkt()['metadata'].generation.boerdi).not.toHaveProperty('uebernahme');
    // derselbe Zähler noch einmal (neues Setzen): kein zweites Übernehmen
    f.knoten.daten = mitPunkten(neu, [{ id: 'y', titel: 'Anders' }]) as unknown as Record<string, unknown>;
    await f.whenStable();
    expect(titel(el)).toEqual(['Reflexion', 'Neu']);
    // die nächste Bearbeitung nimmt die Hinweise weg; Rückgängig holt den Stand davor
    knopf(el, 'Rückgängig').click();
    await f.whenStable();
    expect(text(el)).not.toContain('Hinweise zur Übernahme');
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Reflexion', 'Brechung']);
    expect(gewaehlt(vorgabe(el, 'fach'))).toEqual([PHYSIK]);
    expect(vorgemerkt()).toMatchObject({ metadata: { title: 'Optik in Klasse 8' } });
  });

  it('Übernahme: nur lesend nichts, und der erste Stand übernimmt still', async () => {
    const mit = mitAngaben(BEISPIEL, { uebernahme: { quelle: 'redaktion', zaehler: 2, hinweise: ['h'] } });
    const { f, el } = await render(mit);
    expect(text(el)).not.toContain('Hinweise zur Übernahme');
    expect(vorgemerkt().bearbeitet).toBe(false);
    f.setzeKontext({ ...KONTEXT, nurLesen: true });
    f.knoten.daten = mitAngaben(mitPunkten(mit, [{ id: 'z', titel: 'Z' }]), { uebernahme: { quelle: 'redaktion', zaehler: 3 } }) as
      unknown as Record<string, unknown>;
    await f.whenStable();
    expect(ansage(el)).not.toBe('Aus der Bearbeitungsansicht übernommen.');
  });

  it('„In großer Ansicht bearbeiten“ nur mit der Ansicht und nicht nur lesend; gibt den Stand', async () => {
    const ohne = await render(BEISPIEL);
    expect(knopf(ohne.el, 'In großer Ansicht bearbeiten')).toBeUndefined();   // älterer Host ohne Frage
    document.body.innerHTML = '';
    h = host();
    definiere();
    const knoten = document.createElement(ELEMENT) as UiStrukturentwurfElement;
    const gross = vi.fn();
    knoten.host = { ...h, grosseAnsichtMoeglich: vi.fn(() => true), grosseAnsicht: gross } as never;
    knoten.daten = BEISPIEL as unknown as Record<string, unknown>;
    knoten.kontext = KONTEXT;
    document.body.appendChild(knoten);
    const el = knoten.shadowRoot as ShadowRoot;
    knopf(el, 'Löschen').click();
    knopf(el, 'In großer Ansicht bearbeiten').click();
    expect(gross).toHaveBeenCalledTimes(1);
    expect(gross.mock.calls[0][0]).toMatchObject({ uebernommen: false, bearbeitet: true, metadata: { title: 'Optik in Klasse 8' } });
    expect(gross.mock.calls[0][0].collection).toHaveLength(2);
    knoten.kontext = { ...KONTEXT, nurLesen: true };
    expect(knopf(el, 'In großer Ansicht bearbeiten')).toBeUndefined();
    const nein = await render(BEISPIEL);
    nein.f.knoten.host = { ...h, grosseAnsichtMoeglich: () => false, grosseAnsicht: vi.fn() } as never;
    nein.f.knoten.kontext = { ...KONTEXT, sprache: 'en' };
    expect(knopf(nein.el, 'Edit in large view')).toBeUndefined();
  });

  it('englisch: Vorgaben und Felder', async () => {
    const { el } = await render(BEISPIEL, { sprache: 'en' });
    expect(kurz(vorgabe(el, 'rolle'))).toBe('Target group: no default');
    expect(kurz(vokabular(el, 'fach'))).toBe('Subject: as default (Physik)');
    expect(vorgabe(el, 'fach').querySelector('input[type="search"]')?.getAttribute('aria-label')).toBe('Filter: Subject');
    expect(kaestchen(vokabular(el, 'fach'), PHYSIK).closest('label')?.textContent).toBe('Physik (as default)');
    expect(vorgabe(el, 'fach').textContent).toContain('No matches');
    expect(text(el)).toContain('Target group');
    expect(text(el)).toContain('Short title');
  });
});

describe('TV-8 (Review 2, MINOR 4): Vormerken beim Tippen entprellt — nichts geht verloren', () => {
  afterEach(() => {
    vi.useRealTimers();
    document.body.innerHTML = '';
  });
  const feld = (el: ShadowRoot) => el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
  const tippen = (el: ShadowRoot, ...werte: string[]) => {
    feld(el).dispatchEvent(new Event('focus'));
    for (const w of werte) {
      feld(el).value = w;
      feld(el).dispatchEvent(new Event('input'));
    }
  };
  const letzte = () => h.vormerken.mock.calls.at(-1)![0] as Record<string, any>;

  it('je Pause einmal, mit dem letzten Stand', async () => {
    vi.useFakeTimers();
    const { el } = await render(BEISPIEL);
    const vorher = h.vormerken.mock.calls.length;
    tippen(el, 'L', 'Li', 'Lic', 'Licht');
    expect(h.vormerken.mock.calls.length).toBe(vorher);
    vi.advanceTimersByTime(VORMERKEN_MS);
    expect(h.vormerken.mock.calls.length).toBe(vorher + 1);
    expect(letzte()['collection'][0].title).toBe('Licht');
  });

  it('Verlassen des Felds gibt den Stand sofort ab — kein zweites Mal danach', async () => {
    vi.useFakeTimers();
    const { el } = await render(BEISPIEL);
    tippen(el, 'Licht', 'Lichtweg');
    feld(el).dispatchEvent(new Event('blur'));
    expect(letzte()['collection'][0].title).toBe('Lichtweg');
    const zahl = h.vormerken.mock.calls.length;
    vi.advanceTimersByTime(VORMERKEN_MS * 2);
    expect(h.vormerken.mock.calls.length).toBe(zahl);
  });

  it('Übernehmen direkt nach dem Tippen antwortet mit dem letzten Stand', async () => {
    vi.useFakeTimers();
    const { el } = await render(BEISPIEL);
    tippen(el, 'Licht', 'Lichtweg');
    knopf(el, 'Ganzen Entwurf übernehmen').click();
    expect(h.antworten.mock.calls.at(-1)![0]['collection'][0].title).toBe('Lichtweg');
    expect(letzte()['collection'][0].title).toBe('Lichtweg');
  });

  it('beim Tippen bleiben andere Zeilen und der Vorgaben-Kopf dieselben Elemente', async () => {
    const { el } = await render(BEISPIEL);
    const zeile = (id: string) => el.querySelector(`#se-b0000001-k-${id} > span`);
    const andere = zeile('k2');
    const eigene = zeile('k1');
    const kopf = el.querySelector('[data-vorgabe="fach"]');
    tippen(el, 'Licht');
    expect(zeile('k2')).toBe(andere);
    expect(el.querySelector('[data-vorgabe="fach"]')).toBe(kopf);
    expect(zeile('k1')).not.toBe(eigene);
    expect(el.querySelector('#se-b0000001-n-k1')?.textContent).toBe('Licht');
  });

  it('nach dem Aushängen geht keine verspätete Vormerkung mehr hinaus', async () => {
    vi.useFakeTimers();
    const { f, el } = await render(BEISPIEL);
    tippen(el, 'Licht');
    f.destroy();
    vi.advanceTimersByTime(VORMERKEN_MS * 2);
    expect(h.vormerken).toHaveBeenLastCalledWith(null);
  });
});

describe('TV-8 (Review 2, MINOR 5 / NIT 8): zu großer Entwurf, Texte', () => {
  afterEach(() => { document.body.innerHTML = ''; });

  it('über 1 000 000 Bytes: Grund am Übernehmen-Knopf, keine große Ansicht', async () => {
    const gross = { ...BEISPIEL, metadata: { ...BEISPIEL.metadata, description: 'x'.repeat(1_000_001) } } as EntwurfDaten;
    const { el } = await render(gross);
    const grund = el.querySelector('#se-b0000001-zu-gross');
    expect(grund?.textContent).toContain('zu groß');
    expect(knopf(el, 'Ganzen Entwurf übernehmen').getAttribute('aria-describedby')).toContain('se-b0000001-zu-gross');
    expect([...el.querySelectorAll('[data-tat="gross"]')]).toHaveLength(0);
    const { el: klein } = await render(BEISPIEL);
    expect(klein.querySelector('#se-b0000001-zu-gross')).toBeNull();
  });

  it('englisch: „File 3“ groß wie „Item 3“', async () => {
    const { TEXTE } = await import('./entwurf-texte');
    expect(TEXTE.en.material('3', true)).toBe('File 3');
    expect(TEXTE.en.material('3')).toBe('Item 3');
  });
});

describe('TV-8 (Review 2, NIT 10): Schreibrichtung der Eingaben und des Kurztitels', () => {
  afterEach(() => { document.body.innerHTML = ''; });

  it('Titel, Beschreibung, Schlagworte und Kurztitel mit dir="auto"; Kurztitel lesend in <bdi>', async () => {
    const { el } = await render(BEISPIEL);
    for (const f of ['titel', 'beschreibung', 'keywords', 'kurztitel']) {
      expect(el.querySelector(`[data-feld="${f}"]`)?.getAttribute('dir')).toBe('auto');
    }
    document.body.innerHTML = '';
    const lesend = mitPunkten(BEISPIEL, [{ id: 'a', titel: 'Arabisch', shorttitle: 'عربي' }]);
    const { el: l } = await render(lesend, { nurLesen: true });
    const bdi = l.querySelector('bdi');
    expect(bdi?.textContent).toBe('عربي');
    expect(bdi?.parentElement?.textContent).toBe('Kurztitel: عربي');
  });
});

/**
 * Gestaltung 2026-12-17 (Nutzer-Entscheide A–E): Kopf → Baum → Umbau-Leiste → zugeklappte Bereiche.
 * Die Leiste ist eine Zeile Symbolknöpfe (Name als `aria-label`, sichtbarer Hinweis per CSS);
 * „Knoten bearbeiten“ und „Vorgaben für alle Knoten“ sind ab Werk zugeklappt.
 */
describe('ui_strukturentwurf (Element) — Gestaltung 2026-12-17', () => {
  afterEach(() => { document.body.innerHTML = ''; });
  const bearbeiten = (el: ShadowRoot) => el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__bearbeiten')!;
  const vorgabenBox = (el: ShadowRoot) => el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__vorgaben-box')!;
  const umschalten = (d: HTMLDetailsElement, auf: boolean) => {
    d.open = auf;
    d.dispatchEvent(new Event('toggle'));
  };

  it('Reihenfolge: Kopf, Baum, Leiste, Knoten bearbeiten, Vorgaben, Hinweise, Abschluss', async () => {
    const { el } = await render(mitPunkten(BEISPIEL, [{ id: 'a', titel: 'Ein', kinder: [{ id: 'b', titel: 'Kind' }] }]));
    const folge = ['.ui-strukturentwurf__kopf', '[role="tree"]', '.ui-strukturentwurf__aktionen',
      'details.ui-strukturentwurf__bearbeiten', 'details.ui-strukturentwurf__vorgaben-box',
      'details.ui-strukturentwurf__hinweise', '.ui-strukturentwurf__abschluss'].map((s) => el.querySelector(s));
    expect(folge.every(Boolean)).toBe(true);
    for (let i = 1; i < folge.length; i += 1) {
      expect(folge[i - 1]!.compareDocumentPosition(folge[i]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  it('Knoten bearbeiten: ab Werk zu, folgt der Auswahl, bleibt offen', async () => {
    const { f, el } = await render(BEISPIEL);
    expect(bearbeiten(el).open).toBe(false);
    expect(bearbeiten(el).querySelector('summary')?.textContent).toBe('Knoten bearbeiten: Ausbreitung des Lichts');
    expect(bearbeiten(el).querySelector('[data-feld="titel"]')).not.toBeNull();
    items(el)[1].click();
    await f.whenStable();
    expect(bearbeiten(el).open).toBe(false);
    expect(bearbeiten(el).querySelector('summary')?.textContent).toBe('Knoten bearbeiten: Reflexion');
    umschalten(bearbeiten(el), true);
    el.querySelector<HTMLElement>('#se-b0000001-k-k3')!.click();      // Reflexion ist aufgeklappt
    await f.whenStable();
    expect(bearbeiten(el).open).toBe(true);
    expect(bearbeiten(el).querySelector('summary')?.textContent).toBe('Knoten bearbeiten: Brechung');
    // beim Tippen folgt die Zusammenfassung dem Titel
    const feld = el.querySelector<HTMLInputElement>('#se-b0000001-titel')!;
    feld.dispatchEvent(new Event('focus'));
    feld.value = 'Brechung des Lichts';
    feld.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(bearbeiten(el).querySelector('summary')?.textContent).toBe('Knoten bearbeiten: Brechung des Lichts');
  });

  it('Felder in der Reihenfolge Titel, Kurztitel, Beschreibung, Schlagworte; Fach/Stufe/Zielgruppe zugeklappt', async () => {
    const { el } = await render(BEISPIEL);
    const felder = [...bearbeiten(el).querySelectorAll<HTMLElement>('[data-feld]')].map((e) => e.dataset['feld']);
    expect(felder).toEqual(['titel', 'kurztitel', 'beschreibung', 'keywords']);
    const vok = bearbeiten(el).querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__vokabular')!;
    expect(vok.open).toBe(false);
    expect(vok.querySelector('summary')?.textContent).toBe('Fach, Bildungsstufe, Zielgruppe: wie Vorgabe');
    expect(vok.querySelectorAll('fieldset[data-vokabular]')).toHaveLength(3);
  });

  it('eigene Werte am Knoten: die Zusammenfassung nennt die Felder', async () => {
    const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
    const { f, el } = await render(BEISPIEL);
    const vok = () => bearbeiten(el).querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__vokabular')!;
    umschalten(bearbeiten(el), true);
    umschalten(vok(), true);
    el.querySelector<HTMLInputElement>(`fieldset[data-vokabular="fach"] input[value="${CHEMIE}"]`)!.click();
    await f.whenStable();
    expect(vok().open).toBe(true);
    expect(vok().querySelector('summary')?.textContent).toBe('Fach, Bildungsstufe, Zielgruppe: eigene Wahl bei Fach');
  });

  it('Unterknoten und „Auf gleicher Ebene“: Bearbeiten klappt auf, der Fokus geht ins Titelfeld', async () => {
    const { f, el } = await render(BEISPIEL);
    knopf(el, 'Unterknoten').click();
    await f.whenStable();
    expect(bearbeiten(el).open).toBe(true);
    expect(el.activeElement?.id).toBe('se-b0000001-titel');
    umschalten(bearbeiten(el), false);
    knopf(el, 'Auf gleicher Ebene').click();
    await f.whenStable();
    expect(bearbeiten(el).open).toBe(true);
    expect(el.activeElement?.id).toBe('se-b0000001-titel');
  });

  it('F2 im Baum klappt Bearbeiten auf und fokussiert den Titel', async () => {
    const { f, el } = await render(BEISPIEL);
    const [licht] = items(el);
    licht.focus();
    await taste(f, licht, 'F2');
    expect(bearbeiten(el).open).toBe(true);
    expect(el.activeElement?.id).toBe('se-b0000001-titel');
  });

  it('Vorgaben: ein zugeklappter Bereich mit Zusammenfassung', async () => {
    const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
    const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
    const BIO = 'http://w3id.org/openeduhub/vocabs/discipline/080';
    const SEK1 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1';
    const { el } = await render(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK], educational_context_uri: [SEK1] }));
    expect(vorgabenBox(el).open).toBe(false);
    expect(vorgabenBox(el).querySelector('summary')?.textContent).toBe('Vorgaben für alle Knoten: Physik · Sekundarstufe I');
    expect(vorgabenBox(el).querySelectorAll('fieldset[data-vorgabe]')).toHaveLength(3);
    document.body.innerHTML = '';
    const leer = await render(mitRahmen(BEISPIEL, {}));
    expect(vorgabenBox(leer.el).querySelector('summary')?.textContent).toBe('Vorgaben für alle Knoten: keine');
    document.body.innerHTML = '';
    const viele = await render(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK, CHEMIE, BIO], educational_context_uri: [SEK1] }));
    expect(vorgabenBox(viele.el).querySelector('summary')?.textContent).toBe('Vorgaben für alle Knoten: Physik, Chemie +2');
    document.body.innerHTML = '';
    const en = await render(mitRahmen(BEISPIEL, {}), { sprache: 'en' });
    expect(vorgabenBox(en.el).querySelector('summary')?.textContent).toBe('Defaults for all nodes: none');
  });

  it('Vorgaben: aufgeklappt bleibt aufgeklappt, auch nach einer Bearbeitung', async () => {
    const { f, el } = await render(BEISPIEL);
    umschalten(vorgabenBox(el), true);
    knopf(el, 'Runter').click();
    await f.whenStable();
    expect(vorgabenBox(el).open).toBe(true);
  });

  it('Umbau-Leiste: Symbolknöpfe mit Namen, Hinweis und Symbol; die Hinzufügen-Knöpfe mit Wort', async () => {
    const { el } = await render(BEISPIEL);
    const leiste = el.querySelector('.ui-strukturentwurf__aktionen')!;
    expect(leiste.getAttribute('role')).toBe('group');
    expect(leiste.getAttribute('aria-label')).toBe('Umbauen: Ausbreitung des Lichts');
    const knoepfe = [...leiste.querySelectorAll<HTMLButtonElement>('button')];
    expect(knoepfe.map((b) => b.dataset['tat'])).toEqual(['kind', 'danach', 'hoch', 'runter', 'ein', 'aus', 'loeschen', 'rueckgaengig']);
    for (const b of knoepfe) {
      expect(b.querySelector('svg')).not.toBeNull();
      expect(b.querySelector('.bb-icon')?.getAttribute('aria-hidden')).toBe('true');
      expect(b.dataset['hinweis']).toBeTruthy();
    }
    const [kind, danach, ...symbole] = knoepfe;
    expect(kind.textContent?.trim()).toBe('Unterknoten');
    expect(danach.textContent?.trim()).toBe('Auf gleicher Ebene');
    expect(symbole.map((b) => [b.getAttribute('aria-label'), b.dataset['hinweis'], b.textContent?.trim()])).toEqual([
      ['Hoch', 'Hoch', ''], ['Runter', 'Runter', ''], ['Einrücken', 'Einrücken', ''], ['Ausrücken', 'Ausrücken', ''],
      ['Löschen', 'Löschen', ''], ['Rückgängig', 'Rückgängig', '']]);
  });

  describe('Nutzer 25.12.: der Grund, warum ein Schritt nicht geht, steht unter der Leiste', () => {
    const grund = (el: ShadowRoot) => el.querySelector('.ui-strukturentwurf__umbau > .ui-strukturentwurf__fehler')?.textContent ?? '';
    const zwei = v2('Test', [{ id: 'a', titel: 'A', kinder: [{ id: 'a1', titel: 'A1' }] }, { id: 'b', titel: 'B' }]);

    it('steht dort nach einer Ablehnung und verschwindet mit dem nächsten Schritt', async () => {
      const { el } = await render(zwei);
      expect(grund(el)).toBe('');
      knopf(el, 'Hoch').click();
      expect(grund(el)).toBe('Schon ganz oben.');
      knopf(el, 'Runter').click();
      expect(grund(el)).toBe('');
    });

    it('auch „Rückgängig“ ohne Schritt nennt seinen Grund', async () => {
      const { el } = await render(zwei);
      knopf(el, 'Rückgängig').click();
      expect(grund(el)).not.toBe('');
      expect(grund(el)).toBe(el.querySelector('[role="status"]')?.textContent?.trim());
    });

    it('gilt nur für seinen Knoten, folgt der Sprache und kommt nach „nur lesend“ nicht wieder', async () => {
      const { f, el } = await render(zwei);
      knopf(el, 'Hoch').click();
      f.setzeKontext({ ...KONTEXT, sprache: 'en' });
      expect(grund(el)).toBe('Already at the top.');
      f.setzeKontext({ ...KONTEXT, nurLesen: true });
      expect(grund(el)).toBe('');
      f.setzeKontext(KONTEXT);
      expect(grund(el)).toBe('');
      knopf(el, 'Hoch').click();
      items(el).find((i) => name(el, i) === 'B')!.click();
      expect(grund(el)).toBe('');
    });
  });

  it('„Fertig“ klappt „Knoten bearbeiten“ zu, geht an den Knoten und ist kein Schritt', async () => {
    const { el } = await render(BEISPIEL);
    knopf(el, 'Unterknoten').click();
    const offen = () => el.querySelector<HTMLDetailsElement>('.ui-strukturentwurf__bearbeiten')!.open;
    expect(offen()).toBe(true);
    const vorher = titel(el);
    knopf(el, 'Fertig').click();
    expect(offen()).toBe(false);
    expect(el.activeElement?.getAttribute('role')).toBe('treeitem');
    expect(titel(el)).toEqual(vorher);
    expect(h.antworten).not.toHaveBeenCalled();
    knopf(el, 'Rückgängig').click();                       // nimmt den Unterknoten zurück, nicht „Fertig“
    expect(titel(el)).toHaveLength(vorher.length - 1);
  });

  it('Esc an einem Symbolknopf ohne sichtbaren Hinweis geht weiter an das Widget (Review-Befund 1)', async () => {
    const { el } = await render(BEISPIEL);
    const hoch = knopf(el, 'Hoch');
    hoch.focus();                                          // per Skript: kein :focus-visible, kein Hinweis
    const esc = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, composed: true, cancelable: true });
    hoch.dispatchEvent(esc);
    expect(esc.defaultPrevented).toBe(false);
    expect(hoch.hasAttribute('data-still')).toBe(false);
  });

  it('Strg+Z wirkt auch mit dem Fokus in der Leiste (Review-Befund 7)', async () => {
    const { f, el } = await render(BEISPIEL);
    const loeschen = knopf(el, 'Löschen');
    loeschen.focus();
    loeschen.click();
    await f.whenStable();
    expect(titel(el)).toEqual(['Reflexion', 'Brechung']);
    const z = new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true, composed: true, cancelable: true });
    (el.activeElement as HTMLElement).dispatchEvent(z);
    await f.whenStable();
    expect(z.defaultPrevented).toBe(true);
    expect(titel(el)).toEqual(['Ausbreitung des Lichts', 'Reflexion', 'Brechung']);
    expect(ansage(el)).toBe('Rückgängig gemacht.');
  });

  it('Vorgabe ändern und Rückgängig: Zusammenfassung folgt, der Bereich bleibt offen (Review-Befund 3c)', async () => {
    const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
    const { f, el } = await render(BEISPIEL);
    umschalten(vorgabenBox(el), true);
    el.querySelector<HTMLInputElement>(`fieldset[data-vorgabe="fach"] input[value="${CHEMIE}"]`)!.click();
    await f.whenStable();
    expect(vorgabenBox(el).open).toBe(true);
    expect(vorgabenBox(el).querySelector('summary')?.textContent).toBe('Vorgaben für alle Knoten: Physik, Chemie +1');
    knopf(el, 'Rückgängig').click();
    await f.whenStable();
    expect(vorgabenBox(el).open).toBe(true);
    expect(vorgabenBox(el).querySelector('summary')?.textContent).toBe('Vorgaben für alle Knoten: Physik · Sekundarstufe I');
  });

  it('Fokus auf „Knoten bearbeiten“ bleibt, wenn Kontext und Daten neu gesetzt werden (Review-Befund 3d)', async () => {
    const { f, el } = await render(BEISPIEL);
    bearbeiten(el).querySelector('summary')!.focus();
    f.setzeKontext({ ...KONTEXT });
    f.knoten.daten = { ...BEISPIEL } as unknown as Record<string, unknown>;
    await f.whenStable();
    expect(el.activeElement).toBe(bearbeiten(el).querySelector('summary'));
  });

  it('Fokus auf der Zusammenfassung „Hinweise zur Struktur“ übersteht das Neuzeichnen (Review-Befund 8)', async () => {
    const { f, el } = await render(BEISPIEL);
    for (const s of ['details.ui-strukturentwurf__hinweise > summary']) {   // „nicht zugeordnet“: gleiche `liste`
      el.querySelector<HTMLElement>(s)!.focus();
      f.setzeKontext({ ...KONTEXT });
      await f.whenStable();
      expect(el.activeElement).toBe(el.querySelector(s));
    }
  });

  it('Vorgaben: Kürzen je Feld mit „ · “; Werte isoliert in eigener Schreibrichtung (Review-Befund 4)', async () => {
    const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
    const SEK1 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1';
    const SEK2 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_2';
    const { el } = await render(mitRahmen(BEISPIEL, { discipline_uri: [PHYSIK], educational_context_uri: [SEK1, SEK2] }));
    const kopf = vorgabenBox(el).querySelector('summary')!;
    expect(kopf.textContent).toBe('Vorgaben für alle Knoten: Physik · Sekundarstufe I +1');
    expect(kopf.querySelector('bdi')?.textContent).toBe('Physik · Sekundarstufe I +1');
  });

  it('englisch: Leiste und Bereiche', async () => {
    const { el } = await render(BEISPIEL, { sprache: 'en' });
    expect(bearbeiten(el).querySelector('summary')?.textContent).toBe('Edit node: Ausbreitung des Lichts');
    expect(knopf(el, 'Undo').getAttribute('aria-label')).toBe('Undo');
    expect(bearbeiten(el).querySelector('details.ui-strukturentwurf__vokabular summary')?.textContent)
      .toBe('Subject, educational level, target group: as default');
  });

  it('nur lesend: keine Leiste, kein Bearbeiten, keine Vorgaben-Auswahl', async () => {
    const { el } = await render(BEISPIEL, { nurLesen: true });
    expect(el.querySelector('.ui-strukturentwurf__aktionen')).toBeNull();
    expect(el.querySelector('details.ui-strukturentwurf__bearbeiten')).toBeNull();
    expect(el.querySelector('details.ui-strukturentwurf__vorgaben-box')).toBeNull();
    expect(el.querySelector('.ui-strukturentwurf__details--lesen')).not.toBeNull();
  });
});
