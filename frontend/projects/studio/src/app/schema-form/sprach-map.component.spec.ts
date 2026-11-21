// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import type { JsonSchema } from './json-schema';
import { SchemaFormComponent } from './schema-form.component';

/**
 * Paket E (Plan 2026-11-20): ein Text je Sprache im Formular — feste Zeilen „Deutsch (de)“ und
 * „Englisch (en)“ statt der Tabelle Schlüssel │ Wert mit „+ Eintrag“ → `neuer_eintrag`. Eine leere
 * Zeile ist nicht gesetzt; andere vorhandene Schlüssel bleiben als eigene Zeilen; eine weitere
 * Sprache gibt es als Nebenweg. Durch das ganze Formular geprüft: geschrieben wird das Dokument.
 */
const SCHEMA: JsonSchema = {
  type: 'object',
  properties: {
    text: { type: 'object', additionalProperties: { type: 'string', 'x-widget': 'textarea' }, 'x-sprachen': true,
            description: 'Je Sprache; bei einem Modul der Satz darüber.' },
    label: { anyOf: [{ type: 'object', additionalProperties: { type: 'string' } }, { type: 'null' }], 'x-sprachen': true },
    anrede: { type: 'object', additionalProperties: { type: 'string' }, description: 'Persona → Anrede.' },
    // ohne Auszeichnung — auch mit einem Hilfetext, der von Sprachen spricht (Befund 8)
    kurz: { type: 'object', additionalProperties: { type: 'string' }, description: 'Kurztext je Sprache.' },
    pflicht: { type: 'object', additionalProperties: { type: 'string' }, 'x-sprachen': true },
  },
  required: ['pflicht'],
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
  // ungegliedert: die drei Felder stehen untereinander (Abschnitte prüft `schema-form-leerstand`)
  fixture.componentRef.setInput('visiblePaths', ['text', 'label', 'anrede', 'kurz', 'pflicht']);
  fixture.componentInstance.valueChange.subscribe((next) => emitted.push(next));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted };
}

/** Die Gruppe (`<fieldset>`) eines Felds, an ihrer Legende erkannt. */
function gruppe(el: HTMLElement, name: string): HTMLElement {
  return [...el.querySelectorAll<HTMLElement>('fieldset.sf-group')]
    .find((f) => f.querySelector(':scope > legend')?.textContent?.trim().startsWith(name))!;
}
const zeilen = (g: HTMLElement) => [...g.querySelectorAll('.sm-zeile label')].map((l) => l.textContent!.trim());
const feld = <T extends HTMLElement>(g: HTMLElement, name: string): T => {
  const label = [...g.querySelectorAll<HTMLLabelElement>('.sm-zeile label')].find((l) => l.textContent!.trim() === name)!;
  return g.querySelector<T>(`[id="${label.htmlFor}"]`)!;
};
function tippe(input: HTMLInputElement | HTMLTextAreaElement, text: string): void {
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

describe('Sprachfelder (Paket E)', () => {
  it('feste Zeilen Deutsch und Englisch statt Schlüssel │ Wert — ohne „+ Eintrag“', async () => {
    const { el } = await mount({ text: { de: 'Hallo' } });
    const g = gruppe(el, 'text');
    expect(zeilen(g)).toEqual(['Deutsch (de)', 'Englisch (en)']);
    expect(feld<HTMLTextAreaElement>(g, 'Deutsch (de)').value).toBe('Hallo');
    expect(feld<HTMLTextAreaElement>(g, 'Englisch (en)').value).toBe('');
    expect(g.querySelector('table.sf-map')).toBeNull();
    expect([...g.querySelectorAll('button')].map((b) => b.textContent?.trim())).not.toContain('+ Eintrag');
    // mehrzeilige Texte behalten ihre Textfläche
    expect(feld(g, 'Deutsch (de)').tagName).toBe('TEXTAREA');
    // die festen Zeilen sind das Formular: kein Zähler, der Hilfetext steht offen da
    expect(g.querySelector('.sf-count')).toBeNull();
    expect(g.querySelector('details.sf-wozu')).toBeNull();
    expect(g.querySelector('p.sf-desc')?.textContent).toContain('Je Sprache');
  });

  it('auch eine leere, ausgezeichnete Map zeigt beide Zeilen', async () => {
    const { el } = await mount({});
    expect(zeilen(gruppe(el, 'text'))).toEqual(['Deutsch (de)', 'Englisch (en)']);
    expect(gruppe(el, 'text').querySelector('.sf-empty')).toBeNull();
  });

  it('die Auszeichnung x-sprachen genügt — auch ohne Wert und ohne Hilfetext', async () => {
    const { el } = await mount({ label: null });
    const g = gruppe(el, 'label');
    expect(zeilen(g)).toEqual(['Deutsch (de)', 'Englisch (en)']);
    expect(feld(g, 'Deutsch (de)').tagName).toBe('INPUT');
  });

  it('Tippen setzt die Sprache; eine geleerte Zeile nimmt ihren Schlüssel aus dem Dokument', async () => {
    const h = await mount({ text: { de: 'Hallo' } });
    tippe(feld(gruppe(h.el, 'text'), 'Englisch (en)'), 'Hello');
    expect(h.emitted.at(-1)).toEqual({ text: { de: 'Hallo', en: 'Hello' } });
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    tippe(feld(gruppe(h.el, 'text'), 'Deutsch (de)'), '');
    expect(h.emitted.at(-1)).toEqual({ text: { en: 'Hello' } });
    // die Zeile bleibt stehen — sie ist fest
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    expect(zeilen(gruppe(h.el, 'text'))).toEqual(['Deutsch (de)', 'Englisch (en)']);
  });

  it('die erste Eingabe legt die Map an, auch wenn sie fehlte oder null war', async () => {
    const h = await mount({ label: null });
    tippe(feld(gruppe(h.el, 'label'), 'Deutsch (de)'), 'Weiter');
    expect(h.emitted.at(-1)).toEqual({ label: { de: 'Weiter' } });
  });

  it('andere vorhandene Schlüssel bleiben als eigene Zeilen — mit „Entfernen“', async () => {
    const h = await mount({ text: { de: 'Hallo', fr: 'Bonjour', neuer_eintrag: 'x' } });
    const g = gruppe(h.el, 'text');
    expect(zeilen(g)).toEqual(['Deutsch (de)', 'Englisch (en)', 'Französisch (fr)', 'neuer_eintrag']);
    expect(feld<HTMLTextAreaElement>(g, 'Französisch (fr)').value).toBe('Bonjour');
    const weg = [...g.querySelectorAll<HTMLButtonElement>('button.sf-remove')];
    expect(weg.map((b) => b.getAttribute('aria-label'))).toEqual(['Französisch (fr) entfernen', 'neuer_eintrag entfernen']);
    weg[1].click();
    expect(h.emitted.at(-1)).toEqual({ text: { de: 'Hallo', fr: 'Bonjour' } });
  });

  // ── Review Studio, Befund 2 (Plan 2026-11-20): nie eine leere Map, nie eine leere Sprache speichern ──
  it('Befund 2: die letzte Sprache geleert nimmt die Map selbst aus dem Dokument — kein `{}`', async () => {
    const h = await mount({ label: { de: 'Weiter' }, text: { de: 'Hallo' } });
    tippe(feld(gruppe(h.el, 'label'), 'Deutsch (de)'), '');
    // `{}` statt „nicht gesetzt“ änderte die Fassung des Ablaufs — wartende Läufe endeten
    expect(h.emitted.at(-1)).toEqual({ text: { de: 'Hallo' } });
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    // die Zeilen bleiben (die Auszeichnung trägt sie), und die nächste Eingabe legt die Map wieder an
    expect(zeilen(gruppe(h.el, 'label'))).toEqual(['Deutsch (de)', 'Englisch (en)']);
    tippe(feld(gruppe(h.el, 'text'), 'Deutsch (de)'), '');
    expect(h.emitted.at(-1)).toEqual({});
  });

  it('Befund 2: eine PFLICHT-Map bleibt als leere Map stehen — fehlen dürfte sie nicht', async () => {
    const h = await mount({ pflicht: { de: 'x' } });
    tippe(feld(gruppe(h.el, 'pflicht'), 'Deutsch (de)'), '');
    expect(h.emitted.at(-1)).toEqual({ pflicht: {} });
  });

  it('Befund 2: „Weitere Sprache“ legt nur die Zeile an — gespeichert wird erst ein Text', async () => {
    const h = await mount({ text: { de: 'Hallo' } });
    const weitere = gruppe(h.el, 'text').querySelector<HTMLDetailsElement>('details.sm-weitere')!;
    const eingabe = weitere.querySelector<HTMLInputElement>('input')!;
    eingabe.value = 'FR';
    weitere.querySelector<HTMLButtonElement>('button')!.click();
    await h.fixture.whenStable();
    expect(h.emitted).toEqual([]);                      // kein `fr: ''` im Dokument
    expect(zeilen(gruppe(h.el, 'text'))).toEqual(['Deutsch (de)', 'Englisch (en)', 'Französisch (fr)']);
    expect(eingabe.value).toBe('');
    tippe(feld(gruppe(h.el, 'text'), 'Französisch (fr)'), 'Salut');
    expect(h.emitted.at(-1)).toEqual({ text: { de: 'Hallo', fr: 'Salut' } });
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    // geleert: der Schlüssel geht aus dem Dokument, die Zeile bleibt zum Weiterschreiben stehen
    tippe(feld(gruppe(h.el, 'text'), 'Französisch (fr)'), '');
    expect(h.emitted.at(-1)).toEqual({ text: { de: 'Hallo' } });
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    expect(zeilen(gruppe(h.el, 'text'))).toEqual(['Deutsch (de)', 'Englisch (en)', 'Französisch (fr)']);
    // „Entfernen“ nimmt auch die leere Zeile weg — ohne das Dokument anzufassen
    const vorher = h.emitted.length;
    gruppe(h.el, 'text').querySelector<HTMLButtonElement>('button.sf-remove')!.click();
    await h.fixture.whenStable();
    expect(h.emitted.length).toBe(vorher);
    expect(zeilen(gruppe(h.el, 'text'))).toEqual(['Deutsch (de)', 'Englisch (en)']);
  });

  it('„Weitere Sprache“ ist ein Nebenweg: zugeklappt, mit Kürzel statt freiem Schlüssel', async () => {
    const h = await mount({ text: { de: 'Hallo' } });
    const weitere = gruppe(h.el, 'text').querySelector<HTMLDetailsElement>('details.sm-weitere')!;
    expect(weitere.open).toBe(false);
    expect(weitere.querySelector('summary')?.textContent?.trim()).toBe('Weitere Sprache');
    const eingabe = weitere.querySelector<HTMLInputElement>('input')!;
    expect(weitere.querySelector(`label[for="${eingabe.id}"]`)?.textContent?.trim()).toBe('Sprachkürzel, etwa fr');
    const knopf = weitere.querySelector<HTMLButtonElement>('button')!;
    expect(knopf.textContent?.trim()).toBe('Sprache hinzufügen');
    eingabe.value = 'Französisch';
    knopf.click();
    await h.fixture.whenStable();
    expect(h.emitted).toEqual([]);
    expect(weitere.querySelector('.sf-error')?.textContent?.trim())
      .toBe('Ein Kürzel hat zwei oder drei Buchstaben, etwa „fr“ oder „pt-br“.');
    expect(eingabe.getAttribute('aria-invalid')).toBe('true');
    eingabe.value = 'de';
    knopf.click();
    await h.fixture.whenStable();
    expect(weitere.querySelector('.sf-error')?.textContent?.trim()).toBe('„de“ gibt es schon.');
  });

  it('Befund 8: ohne Auszeichnung bleibt es die Tabelle — auch mit de/en-Schlüsseln und „je Sprache“ im Hilfetext', async () => {
    const { el } = await mount({ kurz: { de: 'Hallo' } });
    const g = gruppe(el, 'kurz');
    expect(g.querySelector('table.sf-map')).not.toBeNull();
    expect(g.querySelector('.sm-zeile')).toBeNull();
  });

  it('eine Map, die keine Sprachen trägt, bleibt die Tabelle Schlüssel │ Wert', async () => {
    const { el } = await mount({ anrede: { lehrkraft: 'Sie' } });
    const g = gruppe(el, 'anrede');
    expect(g.querySelector('table.sf-map')).not.toBeNull();
    expect(g.querySelector('.sm-zeile')).toBeNull();
  });

  it('auf Englisch: German (de), English (en)', async () => {
    const { el } = await mount({ text: { de: 'Hallo' } }, 'en');
    expect(zeilen(gruppe(el, 'text'))).toEqual(['German (de)', 'English (en)']);
  });
});
