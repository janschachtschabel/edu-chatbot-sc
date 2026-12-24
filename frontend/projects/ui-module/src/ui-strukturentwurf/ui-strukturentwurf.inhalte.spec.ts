// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ModulKontext } from '../_vertrag/ui-block';
import { alsJson, angaben, type EntwurfDaten } from './entwurf-export';
import manifest from './manifest.json';
import { definiere, ELEMENT, UiStrukturentwurfElement } from './ui-strukturentwurf.element';

/**
 * Paket N3 (Plan 2026-11-19): die Zuordnung Datei → Punkt im Entwurf aus Materialien. Der Baum
 * zeigt je Punkt die Zahl (TG-3f); die Titel stehen aufklappbar (natives `<details>`, Disclosure)
 * beim gewählten Punkt, die nicht zugeordneten unter dem Baum. Nichts davon ist im Baumeintrag
 * selbst bedienbar — der bleibt ein `treeitem` ohne verschachtelte Knöpfe.
 */
const KONTEXT: ModulKontext = {
  blockId: 'b0000001', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null,
};

let h = host();

function host() {
  return {
    antworten: vi.fn(), vormerken: vi.fn(), herunterladen: vi.fn(), beschaeftigt: vi.fn(() => false),
    drucken: vi.fn(), link: vi.fn(), aktion: vi.fn(), zweig: vi.fn(), hochladen: vi.fn(), ablegen: vi.fn(), auftrag: vi.fn(),
  };
}

function render(daten: EntwurfDaten, kontext: Partial<ModulKontext> = {}): ShadowRoot {
  h = host();
  definiere();
  const knoten = document.createElement(ELEMENT) as UiStrukturentwurfElement;
  knoten.host = h as never;
  knoten.daten = daten as unknown as Record<string, unknown>;
  knoten.kontext = { ...KONTEXT, ...kontext };
  document.body.appendChild(knoten);
  return knoten.shadowRoot as ShadowRoot;
}

const NODE = '11111111-2222-3333-4444-555555555555';
/** TV-5: Baum v2 — die Verweise tragen nur die Nummer, die Namen stehen unter `boerdi.inhalte`. */
const AUS_MATERIALIEN: EntwurfDaten = {
  metadata: { title: 'Erdkunde', generation: { boerdi: { quelle: 'ki', quelle_block: 'bauswahl1', inhalte: {
    0: 'Aufbau eines Schichtvulkans', 1: 'Der Ausbruch des Vesuv', 5: 'Bruchrechnung', 6: 'Present Perfect',
    9: 'Ätna heute' } } } },
  collection: [
    { key: 'k1', title: 'Vulkane', contents: [{ id: '0', nodeId: NODE }, { id: '1' }] },
    { key: 'k2', title: 'Klima' },
  ],
  unassigned: [{ id: '5', reason: 'off_topic' }, { id: '6', nodeId: NODE, reason: 'low_confidence' }],
};
const mitAngaben = (d: EntwurfDaten, mehr: Record<string, unknown>): EntwurfDaten =>
  ({ ...d, metadata: { ...d.metadata, generation: { ...d.metadata.generation, boerdi: { ...angaben(d), ...mehr } } } });

const items = (el: ShadowRoot) => [...el.querySelectorAll<HTMLElement>('[role="treeitem"]')];
const offenbar = (el: ShadowRoot) => [...el.querySelectorAll<HTMLDetailsElement>('details.ui-strukturentwurf__inhalte')];
const zusammenfassung = (d: HTMLDetailsElement) => d.querySelector('summary')?.textContent?.trim();
const namen = (d: HTMLDetailsElement) => [...d.querySelectorAll('li')].map((li) => li.textContent);

async function waehle(el: ShadowRoot, item: HTMLElement) {
  item.focus();
  item.dispatchEvent(new FocusEvent('focusin', { bubbles: true, composed: true }));
  item.click();
  await Promise.resolve();
}

afterEach(() => {
  document.body.innerHTML = '';
});

describe('ui_strukturentwurf: Zuordnung Datei → Punkt (N3)', () => {
  it('nennt die nicht zugeordneten unter dem Baum, zugeklappt, mit ihren Titeln', () => {
    const el = render(AUS_MATERIALIEN);
    const rest = offenbar(el).find((d) => d.classList.contains('ui-strukturentwurf__reste'))!;
    expect(zusammenfassung(rest)).toBe('Nicht zugeordnet: 2 Materialien');
    expect(rest.open).toBe(false);
    expect(namen(rest)).toEqual(['Bruchrechnung', 'Present Perfect']);
    expect(rest.closest('[role="tree"]')).toBeNull();
  });

  it('zeigt beim gewählten Punkt seine Inhalte aufklappbar — nicht im Baumeintrag', async () => {
    const el = render(AUS_MATERIALIEN);
    await waehle(el, items(el)[0]);
    const punkt = offenbar(el).find((d) => d.classList.contains('ui-strukturentwurf__punktinhalte'))!;
    expect(zusammenfassung(punkt)).toBe('Inhalte dieses Knotens: 2 Materialien');
    expect(namen(punkt)).toEqual(['Aufbau eines Schichtvulkans', 'Der Ausbruch des Vesuv']);
    expect(items(el)[0].querySelector('details, button, summary')).toBeNull();
    await waehle(el, items(el)[1]);
    expect(offenbar(el).some((d) => d.classList.contains('ui-strukturentwurf__punktinhalte'))).toBe(false);
  });

  it('nur lesend genauso', async () => {
    const el = render(AUS_MATERIALIEN, { nurLesen: true });
    await waehle(el, items(el)[0]);
    const texte = offenbar(el).map(zusammenfassung);
    expect(texte).toContain('Nicht zugeordnet: 2 Materialien');
    expect(texte).toContain('Inhalte dieses Knotens: 2 Materialien');
  });

  it('auf Englisch', async () => {
    const el = render(AUS_MATERIALIEN, { sprache: 'en' });
    await waehle(el, items(el)[0]);
    const texte = offenbar(el).map(zusammenfassung);
    expect(texte).toContain('Not assigned: 2 materials');
    expect(texte).toContain('Content of this node: 2 materials');
  });

  it('aufgeklappt bleibt aufgeklappt, auch nach dem Neuzeichnen', async () => {
    const el = render(AUS_MATERIALIEN);
    const rest = () => el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__reste')!;
    rest().open = true;
    rest().dispatchEvent(new Event('toggle'));
    await waehle(el, items(el)[1]);
    expect(rest().open).toBe(true);
  });

  it('ohne nicht zugeordnete kein Abschnitt', () => {
    const el = render({ ...AUS_MATERIALIEN, unassigned: [] });
    expect(el.querySelector('details.ui-strukturentwurf__reste')).toBeNull();
  });

  it('die Antwort und der Export behalten unassigned, die nodeIds und die Namen', () => {
    const el = render(AUS_MATERIALIEN);
    [...el.querySelectorAll<HTMLButtonElement>('button')].find((b) => b.textContent?.trim() === 'Übernehmen')!.click();
    const [daten] = h.antworten.mock.calls[0];
    expect(daten.unassigned).toEqual(AUS_MATERIALIEN.unassigned);
    expect(daten.collection[0].contents[0].nodeId).toBe(NODE);
    expect(daten.metadata.generation.boerdi.inhalte).toEqual(angaben(AUS_MATERIALIEN).inhalte);
    const json = JSON.parse(alsJson(AUS_MATERIALIEN));
    expect(json.unassigned).toEqual(AUS_MATERIALIEN.unassigned);
    expect(json.collection[0].contents[0].nodeId).toBe(NODE);
  });

  it('ein Material ohne Namen in den Angaben heißt nach seiner Nummer', async () => {
    const el = render({ ...AUS_MATERIALIEN, unassigned: [{ id: '42', reason: 'off_topic' }] });
    expect(namen(el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__reste')!)).toEqual(['Material 42']);
  });

  it('TV-8 (Review, NIT 8): aus Ordnern heißt ein Inhalt ohne Namen „Datei“ (en: „file“)', () => {
    const ordner = mitAngaben({ ...AUS_MATERIALIEN, unassigned: [{ id: '42', reason: 'off_topic' }] }, { quelle: 'ordner', inhalte: {} });
    const reste = () => namen(document.body.lastElementChild!.shadowRoot!.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__reste')!);
    render(ordner);
    expect(reste()).toEqual(['Datei 42']);
    render(ordner, { sprache: 'en' });
    expect(reste()).toEqual(['File 42']);
  });

  it('der Baum zählt Materialien (aus Ordnern bleiben es Dateien)', () => {
    const el = render(AUS_MATERIALIEN);
    const vulkane = items(el)[0];
    const id = (vulkane.getAttribute('aria-describedby') ?? '').split(' ')[0];
    expect(el.querySelector(`#${id}`)?.textContent).toBe('2 Materialien');
  });

  // ── Review N3 ──────────────────────────────────────────────────────────────────────────────

  it('MINOR 9: Löschen schiebt die Inhalte des Punkts (und seiner Unterpunkte) nach „nicht zugeordnet“', async () => {
    const daten: EntwurfDaten = {
      ...AUS_MATERIALIEN, collection: [
        { ...AUS_MATERIALIEN.collection[0], subcollections: [{ key: 'k1-1', title: 'Ätna', contents: [{ id: '9' }] }] },
        AUS_MATERIALIEN.collection[1],
      ],
    };
    const el = render(daten);
    const vulkane = items(el)[0];
    await waehle(el, vulkane);
    vulkane.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true, composed: true }));
    const rest = el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__reste')!;
    expect(zusammenfassung(rest)).toBe('Nicht zugeordnet: 5 Materialien');
    expect(namen(rest)).toEqual(['Bruchrechnung', 'Present Perfect', 'Aufbau eines Schichtvulkans',
      'Der Ausbruch des Vesuv', 'Ätna heute']);
    [...el.querySelectorAll<HTMLButtonElement>('button')].find((b) => b.textContent?.trim() === 'Übernehmen')!.click();
    const [antwort] = h.antworten.mock.calls[0];
    expect(antwort.unassigned.map((e: { id: string }) => e.id)).toEqual(['5', '6', '0', '1', '9']);
    expect(antwort.unassigned[2]).toEqual({ id: '0', nodeId: NODE, reason: 'no_matching_node' });
  });

  it('MINOR 9: Rückgängig holt sie zurück; ein Material an zwei Punkten bleibt beim anderen', async () => {
    const doppelt: EntwurfDaten = {
      ...AUS_MATERIALIEN, collection: [AUS_MATERIALIEN.collection[0], { key: 'k2', title: 'Klima', contents: [{ id: '1' }] }],
    };
    const el = render(doppelt);
    const vulkane = items(el)[0];
    await waehle(el, vulkane);
    vulkane.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true, composed: true }));
    const rest = () => el.querySelector<HTMLDetailsElement>('details.ui-strukturentwurf__reste')!;
    expect(namen(rest())).toEqual(['Bruchrechnung', 'Present Perfect', 'Aufbau eines Schichtvulkans']);
    const klima = items(el)[0];
    klima.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true, composed: true }));
    expect(namen(rest())).toEqual(['Bruchrechnung', 'Present Perfect']);
  });

  it('NIT 10: gekürzte Inhalte eines Entwurfs aus Materialien haben einen eigenen Satz', () => {
    const el = render(mitAngaben(AUS_MATERIALIEN, { gekuerzt: true }));
    const hinweis = el.querySelector('.ui-strukturentwurf__hinweis')?.textContent ?? '';
    expect(hinweis).toContain('Materialien');
    expect(hinweis).not.toContain('Sammlung in edu-sharing');
  });

  it('NIT 12: die Listen sind in der Höhe begrenzt und rollen', async () => {
    const { STIL } = await import('./ui-strukturentwurf.stil.generated');
    expect(STIL).toMatch(/__inhalte ul\{[^}]*max-block-size/);
    expect(STIL).toMatch(/__inhalte ul\{[^}]*overflow-y:auto/);
  });

  it('zweites Review, NIT 6: aus Ordnern heißen sie „Dateien“', async () => {
    const el = render(mitAngaben(AUS_MATERIALIEN, { quelle: 'ordner' }));
    await waehle(el, items(el)[0]);
    const texte = offenbar(el).map(zusammenfassung);
    expect(texte).toContain('Nicht zugeordnet: 2 Dateien');
    expect(texte).toContain('Inhalte dieses Knotens: 2 Dateien');
  });

  it('zweites Review, NIT 7: die rollbare Liste ist per Tastatur erreichbar und benannt', async () => {
    const el = render(AUS_MATERIALIEN);
    await waehle(el, items(el)[0]);
    for (const d of offenbar(el)) {
      const ul = d.querySelector('ul')!;
      expect(ul.tabIndex).toBe(0);
      expect(ul.getAttribute('aria-label')).toBe(zusammenfassung(d));
    }
  });

  it('das Manifest kennt unassigned in Eingabe und Antwort', () => {
    for (const teil of [manifest.eingabe, manifest.antwort] as unknown as
      { properties: Record<string, { items?: { $ref?: string }; maxItems?: number }> }[]) {
      expect(teil.properties['unassigned'].items?.$ref).toBe('#/$defs/rest');
      expect(teil.properties['unassigned'].maxItems).toBe(500);
    }
  });
});
