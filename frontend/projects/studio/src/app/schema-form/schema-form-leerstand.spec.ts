// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import type { JsonSchema } from './json-schema';
import { SchemaFormComponent } from './schema-form.component';

/**
 * Paket E (Plan 2026-11-20): Leerzustände. Ein leerer freiwilliger Abschnitt sagt es in seiner
 * Kopfzeile („optional – nichts eingetragen“) statt mit einem Zähler „(0)“; in der leeren Liste
 * stehen eine kurze Zeile und der Knopf zum Hinzufügen, der lange Hilfetext wartet hinter
 * „Wozu dient das?“. Sobald Einträge da sind, steht alles wie gewohnt.
 */
const LANG = 'Was erfüllt sein muss, damit der Ablauf startet. Jede Zeile ist eine Bedingung; ohne Zeilen startet er immer.';
const SCHEMA: JsonSchema = {
  type: 'object',
  required: ['schritte'],
  properties: {
    voraussetzungen: { type: 'array', items: { type: 'string' }, default: [], description: LANG },
    start: { type: 'array', items: { $ref: '#/$defs/StartFeld' }, default: [], description: 'Startdaten des Ablaufs.' },
    schritte: { type: 'array', items: { type: 'string' } },
    namen: { type: 'object', additionalProperties: { type: 'string' }, description: 'Persona → Anrede.' },
  },
  $defs: {
    StartFeld: { type: 'object', title: 'StartFeld', properties: { name: { type: 'string' }, pflicht: { type: 'boolean' } } },
  },
};

interface Harness {
  fixture: ComponentFixture<SchemaFormComponent>;
  el: HTMLElement;
  emitted: Record<string, unknown>[];
}

async function mount(value: Record<string, unknown>, sprache = 'de'): Promise<Harness> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(SchemaFormComponent);
  const emitted: Record<string, unknown>[] = [];
  fixture.componentRef.setInput('schema', SCHEMA);
  fixture.componentRef.setInput('value', value);
  fixture.componentInstance.valueChange.subscribe((next) => emitted.push(next));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted };
}

/** Der Abschnitt (`<details>`), dessen Kopf mit `name` beginnt. */
function abschnitt(el: HTMLElement, name: string): HTMLDetailsElement {
  return [...el.querySelectorAll<HTMLDetailsElement>('details.sf-section')]
    .find((d) => d.querySelector('summary')!.textContent!.trim().startsWith(name))!;
}
const stand = (el: HTMLElement, name: string) => abschnitt(el, name).querySelector('summary .sf-stand')?.textContent?.trim();

describe('Abschnittskopf — der Stand statt eines Zählers (Paket E)', () => {
  it('leer und freiwillig: „optional – nichts eingetragen“ — auch ohne den Schlüssel im Dokument', async () => {
    const { el } = await mount({ voraussetzungen: [], schritte: ['a'] });
    expect(stand(el, 'voraussetzungen')).toBe('optional – nichts eingetragen');
    expect(stand(el, 'start')).toBe('optional – nichts eingetragen');
    expect(stand(el, 'namen')).toBe('optional – nichts eingetragen');
  });

  it('mit Einträgen: die Anzahl', async () => {
    const { el } = await mount({ voraussetzungen: ['a', 'b', 'c'], start: [{ name: 'x' }], schritte: ['a'], namen: { lk: 'Sie' } });
    expect(stand(el, 'voraussetzungen')).toBe('3 Einträge');
    expect(stand(el, 'start')).toBe('1 Eintrag');
    expect(stand(el, 'namen')).toBe('1 Eintrag');
  });

  it('eine leere Pflichtliste heißt nicht „optional“', async () => {
    const { el } = await mount({ schritte: [] });
    expect(stand(el, 'schritte')).toBe('Pflicht – noch nichts eingetragen');
  });

  it('auf Englisch', async () => {
    const { el } = await mount({ schritte: ['a', 'b'] }, 'en');
    expect(stand(el, 'voraussetzungen')).toBe('optional – nothing entered');
    expect(stand(el, 'schritte')).toBe('2 entries');
  });
});

describe('Eine leere Liste (Paket E)', () => {
  it('eine kurze Zeile und der Knopf — kein Zähler „(0)“', async () => {
    const { el } = await mount({ voraussetzungen: [], schritte: ['a'] });
    const liste = abschnitt(el, 'voraussetzungen');
    expect(liste.querySelector('.sf-count')).toBeNull();
    expect(liste.querySelector('.sf-empty')?.textContent?.trim()).toBe('optional – nichts eingetragen');
    expect(liste.querySelector('button.sf-add')?.textContent?.trim()).toBe('+ Eintrag');
    expect(el.textContent).not.toContain('Noch keine Einträge');
  });

  it('der lange Hilfetext steht eingeklappt hinter „Wozu dient das?“ — und bleibt die Beschreibung der Liste', async () => {
    const { el } = await mount({ voraussetzungen: [], schritte: ['a'] });
    const wozu = abschnitt(el, 'voraussetzungen').querySelector<HTMLDetailsElement>('details.sf-wozu')!;
    expect(wozu.open).toBe(false);
    expect(wozu.querySelector('summary')?.textContent?.trim()).toBe('Wozu dient das?');
    const text = wozu.querySelector('.sf-desc')!;
    expect(text.textContent?.trim()).toBe(LANG);
    const liste = wozu.closest('fieldset')!;
    expect(liste.getAttribute('aria-describedby')).toContain(text.id);
  });

  it('mit Einträgen: der Hilfetext steht offen da, der Zähler nennt die Anzahl', async () => {
    const { el } = await mount({ voraussetzungen: ['a', 'b'], schritte: ['a'] });
    const bereich = abschnitt(el, 'voraussetzungen');
    expect(bereich.querySelector('details.sf-wozu')).toBeNull();
    expect(bereich.querySelector('p.sf-desc')?.textContent?.trim()).toBe(LANG);
    expect(bereich.querySelector('.sf-count')?.textContent?.trim()).toBe('(2)');
    expect(bereich.querySelector('.sf-empty')).toBeNull();
  });

  it('der erste Eintrag klappt den Hilfetext wieder auf', async () => {
    const h = await mount({ voraussetzungen: [], schritte: ['a'] });
    abschnitt(h.el, 'voraussetzungen').querySelector<HTMLButtonElement>('button.sf-add')!.click();
    expect(h.emitted.at(-1)?.['voraussetzungen']).toEqual(['']);
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    expect(abschnitt(h.el, 'voraussetzungen').querySelector('details.sf-wozu')).toBeNull();
    expect(stand(h.el, 'voraussetzungen')).toBe('1 Eintrag');
  });

  it('eine leere Liste von Objekten: kein Suchfeld, kein „0 Einträge“ — die kurze Zeile und „Neu“', async () => {
    const { el } = await mount({ start: [], schritte: ['a'] });
    const bereich = abschnitt(el, 'start');
    expect(bereich.querySelector('input[type="search"]')).toBeNull();
    expect(bereich.querySelector('.ol-count')).toBeNull();
    expect(bereich.querySelector('.ol-empty')?.textContent?.trim()).toBe('optional – nichts eingetragen');
    expect(bereich.querySelector('button.ol-neu')).not.toBeNull();
    expect(bereich.querySelector('details.sf-wozu summary')?.textContent?.trim()).toBe('Wozu dient das?');
  });

  it('eine Liste von Objekten mit Einträgen behält Zähler und Suche', async () => {
    const { el } = await mount({ start: [{ name: 'x' }], schritte: ['a'] });
    const bereich = abschnitt(el, 'start');
    expect(bereich.querySelector('input[type="search"]')).not.toBeNull();
    expect(bereich.querySelector('.ol-count')?.textContent).toContain('1 Eintrag');
  });

  it('eine leere Map: dieselbe kurze Zeile, der Hilfetext eingeklappt', async () => {
    const { el } = await mount({ schritte: ['a'] });
    const bereich = abschnitt(el, 'namen');
    expect(bereich.querySelector('.sf-count')).toBeNull();
    expect(bereich.querySelector('.sf-empty')?.textContent?.trim()).toBe('optional – nichts eingetragen');
    expect(bereich.querySelector('details.sf-wozu .sf-desc')?.textContent?.trim()).toBe('Persona → Anrede.');
  });
});
