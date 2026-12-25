// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ElementHost, NachladeElement } from '../_nachladen/element-vertrag';
import type { ModulKontext } from '../_vertrag/ui-block';
import { texte } from './abgleich-texte';
import { definiere, ELEMENT } from './ui-strukturabgleich.element';

/**
 * Plan 2026-12-24, UE-C: der Abgleich als Baum wie Bestand und Entwurf — Rollen, Tasten, Klappen, Summe
 * zugeklappter Zweige — und die Texte nach UE-1.
 */
const KONTEXT: ModulKontext = { blockId: 'b1', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null };
const URL_1 = 'https://redaktion.openeduhub.net/a';

const zeileZu = (titel: string, ebene: number, art: string, mehr = {}) => ({ id: titel, titel, ebene, art, ...mehr });
const wlo = (titel: string, anzahl = 5) => ({ wlo: { nodeId: titel, titel, anzahl, url: URL_1 } });
const daten = (zeilen: unknown[], mehr = {}) => ({
  titel: 'Physik', sammlung: { nodeId: 's', titel: 'Physik', url: URL_1 }, zeilen, nur_in_wlo: [], zahlen: {}, ...mehr,
});
const KLEIN = daten([
  zeileZu('Optik', 1, 'vorhanden', wlo('Optik')), zeileZu('Linsen', 2, 'aehnlich', wlo('Linsen und Spiegel')), zeileZu('Lupe', 3, 'neu'),
  zeileZu('Akustik', 1, 'neu'),
]);
/** Drei Themen mit je drei Unterthemen: mehr als acht Zeilen, also zugeklappt. */
const GROSS = daten(['A', 'B', 'C'].flatMap((t) => [zeileZu(t, 1, 'vorhanden', wlo(t)),
  zeileZu(`${t}1`, 2, 'neu'), zeileZu(`${t}2`, 2, 'neu', { ungewiss: true }), zeileZu(`${t}3`, 2, 'aehnlich', wlo('Anders'))]));

function erzeuge(d: Record<string, unknown>, sprache: 'de' | 'en' = 'de') {
  definiere();
  const el = document.createElement(ELEMENT) as NachladeElement;
  el.host = { link: vi.fn((href: string) => ({ href, hinweis: '' })) } as unknown as ElementHost;
  el.daten = d;
  el.kontext = { ...KONTEXT, sprache };
  document.body.appendChild(el);
  const w = el.shadowRoot as ShadowRoot;
  const eintrag = (name: string) => [...w.querySelectorAll<HTMLElement>('[role="treeitem"]')].find((e) => e.getAttribute('aria-label') === name)!;
  const taste = (key: string, mehr = {}) => {
    const e = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, composed: true, ...mehr });
    (w.activeElement ?? w.querySelector('[role="tree"]'))!.dispatchEvent(e);
    return e;
  };
  return { el, w, eintrag, taste, aktiv: () => w.activeElement?.getAttribute('aria-label') };
}
const text = (e: Element | null) => (e?.textContent ?? '').replace(/\s+/g, ' ').trim();

afterEach(() => document.body.replaceChildren());

describe('ui_strukturabgleich — Baum (UE-C)', () => {
  it('Rollen, Ebene, Position und Name; die Angaben als Beschreibung; genau ein Eintrag in der Tab-Folge', () => {
    const { w, eintrag } = erzeuge(KLEIN);
    expect(w.querySelector('[role="tree"]')?.getAttribute('aria-label')).toBeTruthy();
    const lupe = eintrag('Lupe');
    expect([lupe.getAttribute('aria-level'), lupe.getAttribute('aria-posinset'), lupe.getAttribute('aria-setsize')]).toEqual(['3', '1', '1']);
    expect(lupe.hasAttribute('aria-expanded')).toBe(false);
    expect(eintrag('Akustik').getAttribute('aria-posinset')).toBe('2');
    expect(text(w.getElementById(eintrag('Linsen').getAttribute('aria-describedby')!)))
      .toBe('Ähnlich darunter 1 neu in edu-sharing: Linsen und Spiegel · 5 Inhalte');
    expect(w.querySelectorAll('[role="treeitem"][tabindex="0"]')).toHaveLength(1);
    // Links gehören nur beim aktiven Eintrag in die Tab-Folge
    expect([...w.querySelectorAll<HTMLElement>('[role="tree"] a')].map((a) => a.tabIndex)).toEqual([0, -1]);
  });

  it('bis acht Zeilen ist alles offen, sonst zugeklappt mit Summe je Zweig', () => {
    const klein = erzeuge(KLEIN);
    expect(klein.eintrag('Optik').getAttribute('aria-expanded')).toBe('true');
    const { w, eintrag } = erzeuge(GROSS);
    expect(eintrag('A').getAttribute('aria-expanded')).toBe('false');
    expect(w.querySelector<HTMLElement>('.a__gruppe')?.hidden).toBe(true);
    expect(text(eintrag('A').querySelector('.a__summe'))).toBe('darunter 1 neu, 1 nicht gefunden, 1 ähnlich');
    const alle = erzeuge(daten([zeileZu('X', 1, 'neu'), zeileZu('X1', 2, 'vorhanden', wlo('X1'))]));
    expect(text(alle.w.querySelector('.a__summe'))).toBe('darunter alle vorhanden');
    // Review: „alle vorhanden“ steht nie allein neben Lücken im Zweig
    const mitLuecken = daten([zeileZu('X', 1, 'neu', { abdeckung: { total: 9, luecke: false } }),
      ...['X1', 'X2'].map((t) => zeileZu(t, 2, 'vorhanden', { ...wlo(t), abdeckung: { total: 1, luecke: true } }))], { abdeckung: { gezaehlt: 3 } });
    expect(text(erzeuge(mitLuecken).w.querySelector('.a__summe'))).toBe('darunter alle vorhanden, 2 Lücken');
    expect(text(erzeuge(mitLuecken, 'en').w.querySelector('.a__summe'))).toBe('below: all exist, 2 gaps');
    expect(text(erzeuge(GROSS, 'en').w.querySelector('.a__summe'))).toBe('below: 1 new, 1 not found, 1 similar');
  });

  it('„Alles aufklappen“ holt den gewählten Eintrag ins Bild des rollenden Baums', () => {
    const { w, eintrag } = erzeuge(GROSS);
    eintrag('C').focus();
    let gerollt = 0;
    Object.defineProperty(w.querySelector('[role="tree"]')!, 'scrollTop', { get: () => 0, set: () => { gerollt += 1; } });
    // jsdom misst nicht: der Baum ist 100 px hoch, jede Zeile liegt darunter
    const masse = vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return (this.getAttribute('role') === 'tree' ? { top: 0, bottom: 100 } : { top: 200, bottom: 228 }) as DOMRect;
    });
    w.querySelector<HTMLButtonElement>('.a__alles')!.click();
    expect(gerollt).toBe(1);
    masse.mockRestore();
  });

  it('„Alles aufklappen“ und zurück; ohne Unterpunkte kein Knopf', () => {
    const { w, eintrag } = erzeuge(GROSS);
    const knopf = w.querySelector<HTMLButtonElement>('.a__alles')!;
    expect(knopf.textContent).toBe('Alles aufklappen');
    knopf.click();
    expect(['A', 'B', 'C'].map((n) => eintrag(n).getAttribute('aria-expanded'))).toEqual(['true', 'true', 'true']);
    expect(knopf.textContent).toBe('Alles zuklappen');
    knopf.click();
    expect(eintrag('A').getAttribute('aria-expanded')).toBe('false');
    expect(erzeuge(daten([zeileZu('X', 1, 'neu')])).w.querySelector('.a__alles')).toBeNull();
  });

  it('Tasten wie Bestand und Entwurf; Tasten mit Strg/Alt gehören dem Browser', () => {
    const { eintrag, taste, aktiv } = erzeuge(GROSS);
    eintrag('A').focus();
    expect(taste('ArrowDown').defaultPrevented).toBe(true);
    expect(aktiv()).toBe('B');
    taste('ArrowRight');
    expect(eintrag('B').getAttribute('aria-expanded')).toBe('true');
    taste('ArrowRight');
    expect(aktiv()).toBe('B1');
    taste('ArrowLeft');
    expect(aktiv()).toBe('B');
    taste('ArrowLeft');
    expect(eintrag('B').getAttribute('aria-expanded')).toBe('false');
    taste('End');
    expect(aktiv()).toBe('C');
    taste('Home');
    expect(aktiv()).toBe('A');
    taste(' ');
    expect(eintrag('A').getAttribute('aria-expanded')).toBe('true');
    expect(taste('ArrowDown', { altKey: true }).defaultPrevented).toBe(false);
    expect(aktiv()).toBe('A');
  });

  it('„Alles zuklappen“ und Zuklappen lassen den aktiven Eintrag nie im Verborgenen', () => {
    const { w, eintrag, taste } = erzeuge(KLEIN);
    eintrag('Optik').focus();
    taste('ArrowDown');
    taste('ArrowDown');
    expect(eintrag('Lupe').tabIndex).toBe(0);
    w.querySelector<HTMLButtonElement>('.a__alles')!.click();
    expect(eintrag('Lupe').tabIndex).toBe(-1);
    expect(eintrag('Optik').tabIndex).toBe(0);
  });

  it('Enter auf einem Blatt öffnet seine Sammlung; Enter und Leertaste auf einem Link gehören dem Link', () => {
    const { w, eintrag, taste } = erzeuge(daten([zeileZu('Optik', 1, 'vorhanden', wlo('Optik')), zeileZu('Akustik', 1, 'neu')]));
    const link = w.querySelector<HTMLAnchorElement>('[role="tree"] a')!;
    const klick = vi.fn((e: Event) => e.preventDefault());
    link.addEventListener('click', klick);
    eintrag('Optik').focus();
    taste('Enter');
    expect(klick).toHaveBeenCalledTimes(1);
    link.focus();
    expect(taste('Enter').defaultPrevented).toBe(false);
    expect(taste(' ').defaultPrevented).toBe(false);
    expect(taste('ArrowDown').defaultPrevented).toBe(true);
    expect(w.activeElement?.getAttribute('aria-label')).toBe('Akustik');
  });

  it('ein Klick auf die Zeile klappt, ein Klick auf den Link nicht; nichts wird neu gezeichnet', () => {
    const { w, eintrag } = erzeuge(GROSS);
    const vorher = eintrag('A');
    vorher.querySelector<HTMLElement>('.a__zeile')!.click();
    expect(vorher.getAttribute('aria-expanded')).toBe('true');
    expect(eintrag('A')).toBe(vorher);
    const link = vorher.querySelector('a')!;
    link.addEventListener('click', (e) => e.preventDefault());
    link.click();
    expect(vorher.getAttribute('aria-expanded')).toBe('true');
    expect(w.querySelectorAll('[role="treeitem"][tabindex="0"]')).toHaveLength(1);
  });

  it('Sprachwechsel behält Klappstand und aktiven Eintrag, neue Daten beginnen von vorn', () => {
    const { el, eintrag, taste, aktiv } = erzeuge(GROSS);
    eintrag('A').focus();
    taste('ArrowRight');
    taste('ArrowDown');
    el.kontext = { ...KONTEXT, sprache: 'en' };
    expect(eintrag('A').getAttribute('aria-expanded')).toBe('true');
    expect(aktiv()).toBe('A1');
    el.daten = { ...GROSS };
    expect(eintrag('A').getAttribute('aria-expanded')).toBe('false');
    expect(eintrag('A').tabIndex).toBe(0);
  });

  it('gleicher Name (Groß/Klein, Leerraum egal): der Titel ist der Link; Name für Vorleser mit Ziel', () => {
    const { w } = erzeuge(daten([zeileZu('Optik ', 1, 'vorhanden', wlo('optik'))]));
    const link = w.querySelector<HTMLAnchorElement>('.a__titel a')!;
    expect(link.getAttribute('aria-label')).toContain('öffnet in einem neuen Tab');
    expect(w.querySelector('.a__anders')).toBeNull();
  });

  it('nichts gezählt: kein „nicht gezählt“ an jeder Zeile, ein Hinweis genügt', () => {
    const { w } = erzeuge(daten([zeileZu('Optik', 1, 'neu', { abdeckung_fehlt: 'gesperrt' })], { abdeckung: { gezaehlt: 0, gesperrt: true } }));
    expect(text(w.querySelector('.a__zeile'))).toBe('Optik Neu');
    expect(text(w.querySelector('.a__hinweis'))).toContain('gerade nicht möglich');
    expect(w.textContent).not.toContain('Treffer: in ganz');
  });

  it('UE-1: kein sichtbarer Text nennt WLO (de/en)', () => {
    const z = { vorhanden: 1, aehnlich: 2, neu: 3, nurInWlo: 4, ungewiss: 1, luecken: 1 };
    const alle = (wert: unknown): string[] => {
      if (typeof wert === 'string') return [wert];
      if (typeof wert === 'function') return [wert('X', 1), wert(1, 2), wert(2, 2), wert(z)].flatMap(alle);
      return wert && typeof wert === 'object' ? Object.values(wert).flatMap(alle) : [];
    };
    for (const sprache of ['de', 'en'] as const) {
      const saetze = alle(texte(sprache));
      expect(saetze.length).toBeGreaterThan(30);
      expect(saetze.filter((s) => /WLO|WirLernenOnline/.test(s))).toEqual([]);
      expect(saetze.some((s) => s.includes('edu-sharing'))).toBe(true);
    }
  });
});
