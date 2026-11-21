// @vitest-environment jsdom
import { provideZonelessChangeDetection, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { AblaufApi } from '../core/ablauf-api.service';
import { ChoicesApi } from '../core/choices-api.service';
import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AREA_SCHEMAS } from './area-schemas.fixture';
import type { JsonSchema } from './json-schema';
import { SchemaFormComponent } from './schema-form.component';

/**
 * Review Studio, Befund 7 (Plan 2026-11-20): ein freiwilliger Block (`X | None` — `freitext`,
 * `umsehen`, `aufteilen`, `agent` …), der nicht gesetzt ist, stand voll aufgeklappt da, seine Kinder
 * als „(Pflichtfeld)“ markiert — als fehle etwas. Jetzt sagt der Block „optional – nichts
 * eingetragen“ und bietet „Anlegen“; Pflichtmarken gibt es erst, wenn es ihn gibt, und „Entfernen“
 * nimmt ihn wieder heraus. Für jeden Bereich gleich, aus dem Schema.
 */
const SCHEMA: JsonSchema = {
  type: 'object',
  properties: {
    freitext: { anyOf: [{ $ref: '#/$defs/Freitext' }, { type: 'null' }], default: null,
                description: 'Getippter Text statt einer Wahl.' },
    fest: { $ref: '#/$defs/Freitext' },
    vorbelegt: { anyOf: [{ $ref: '#/$defs/Freitext' }, { type: 'null' }], default: { ziel: 'ende', schreibt: 'x' } },
  },
  $defs: {
    Freitext: { type: 'object', title: 'Freitext', required: ['ziel'],
                properties: { ziel: { type: 'string' }, schreibt: { type: 'string', default: '' } } },
  },
};

interface Harness {
  fixture: ComponentFixture<SchemaFormComponent>;
  el: HTMLElement;
  emitted: Record<string, unknown>[];
}

async function mount(
  value: Record<string, unknown>, sprache = 'de', schema: JsonSchema = SCHEMA,
  sichtbar: readonly string[] | null = ['freitext', 'fest', 'vorbelegt'],
): Promise<Harness> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [
    provideZonelessChangeDetection(),
    { provide: ChoicesApi, useValue: { entries: () => [], geladen: () => null, prime: async () => undefined,
                                       areaFor: () => '', catalogs: signal({}) } },
    { provide: AblaufApi, useValue: { pruefen: async () => ({ befunde: [], warnungen: [] }), testen: async () => [] } },
  ] });
  const fixture = TestBed.createComponent(SchemaFormComponent);
  const emitted: Record<string, unknown>[] = [];
  fixture.componentRef.setInput('schema', schema);
  fixture.componentRef.setInput('value', value);
  if (sichtbar) fixture.componentRef.setInput('visiblePaths', sichtbar);
  fixture.componentInstance.valueChange.subscribe((next) => emitted.push(next));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted };
}

async function neuerWert(h: Harness, value: Record<string, unknown>): Promise<void> {
  h.fixture.componentRef.setInput('value', value);
  await h.fixture.whenStable();
}

/** Der Block (`<fieldset>`) eines Felds, an seiner Legende erkannt. */
function block(el: HTMLElement, name: string): HTMLElement {
  return [...el.querySelectorAll<HTMLElement>('fieldset.sf-group')]
    .find((f) => f.querySelector(':scope > legend')?.textContent?.trim().startsWith(name))!;
}
const knopf = (b: HTMLElement, text: string) =>
  [...b.querySelectorAll<HTMLButtonElement>(':scope > * > button, :scope > button')].find((k) => k.textContent?.trim() === text);

describe('Freiwilliger Block — nicht gesetzt (Befund 7)', () => {
  it('sagt „optional – nichts eingetragen“ und bietet „Anlegen“ — keine Felder, keine Pflichtmarke', async () => {
    for (const wert of [{ freitext: null }, {}]) {
      const { el } = await mount(wert);
      const b = block(el, 'freitext');
      expect(b.querySelector('.sf-block-leer')?.textContent).toContain('optional – nichts eingetragen');
      expect(b.querySelector('input')).toBeNull();
      expect(b.querySelector('.sf-required')).toBeNull();
      const anlegen = knopf(b, 'Anlegen')!;
      expect(anlegen.getAttribute('aria-label')).toBe('freitext anlegen');
      expect(anlegen.type).toBe('button');
      // der Hilfetext bleibt: er sagt, wozu der Block da wäre
      expect(b.querySelector('.sf-desc')?.textContent).toContain('Getippter Text');
    }
  });

  it('„Anlegen“ legt den Block an — dann stehen seine Felder da, mit Pflichtmarke und „Entfernen“', async () => {
    const h = await mount({ freitext: null });
    document.body.appendChild(h.el);
    try {
      knopf(block(h.el, 'freitext'), 'Anlegen')!.click();
      expect(h.emitted.at(-1)).toEqual({ freitext: {} });
      await neuerWert(h, h.emitted.at(-1)!);
      await new Promise((r) => setTimeout(r, 0));
      const b = block(h.el, 'freitext');
      expect(b.querySelector('.sf-block-leer')).toBeNull();
      expect([...b.querySelectorAll('input')].map((i) => i.id)).toEqual(['sf-freitext.ziel', 'sf-freitext.schreibt']);
      expect(b.querySelector('label[for="sf-freitext.ziel"] .sf-required')).not.toBeNull();
      expect(knopf(b, 'Entfernen')!.getAttribute('aria-label')).toBe('freitext entfernen');
      // der Fokus steht im ersten Feld des Blocks — dort wird weitergeschrieben
      expect(document.activeElement?.id).toBe('sf-freitext.ziel');
    } finally {
      h.el.remove();
    }
  });

  it('„Entfernen“ nimmt den Block wieder aus dem Dokument — der Fokus geht auf „Anlegen“', async () => {
    const h = await mount({ freitext: { ziel: 'a', schreibt: 'b' }, fest: { ziel: 'x' } });
    document.body.appendChild(h.el);
    try {
      knopf(block(h.el, 'freitext'), 'Entfernen')!.click();
      expect(h.emitted.at(-1)).toEqual({ fest: { ziel: 'x' } });
      await neuerWert(h, h.emitted.at(-1)!);
      await new Promise((r) => setTimeout(r, 0));
      const anlegen = knopf(block(h.el, 'freitext'), 'Anlegen')!;
      expect(document.activeElement).toBe(anlegen);
    } finally {
      h.el.remove();
    }
  });

  it('ein Block, den es gibt, steht wie bisher aufgeklappt da', async () => {
    const { el } = await mount({ freitext: { ziel: 'a' } });
    const b = block(el, 'freitext');
    expect(b.querySelector<HTMLInputElement>('[id="sf-freitext.ziel"]')?.value).toBe('a');
    expect(b.querySelector('.sf-block-leer')).toBeNull();
  });

  it('ein Pflicht-Block (nicht `| None`) kennt weder „Anlegen“ noch „Entfernen“', async () => {
    const { el } = await mount({});
    const b = block(el, 'fest');
    expect(b.querySelector('[id="sf-fest.ziel"]')).not.toBeNull();
    expect(knopf(b, 'Anlegen')).toBeUndefined();
    expect(knopf(b, 'Entfernen')).toBeUndefined();
  });

  it('ein freiwilliger Block mit sprechender Vorgabe zeigt die Vorgabe — er ist nicht „leer“', async () => {
    const { el } = await mount({});
    const b = block(el, 'vorbelegt');
    expect(b.querySelector<HTMLInputElement>('[id="sf-vorbelegt.ziel"]')?.value).toBe('ende');
    expect(b.querySelector('.sf-block-leer')).toBeNull();
    // gespeichert ist nichts — es gibt nichts zu entfernen
    expect(knopf(b, 'Entfernen')).toBeUndefined();
  });

  it('auf Englisch', async () => {
    const { el } = await mount({}, 'en');
    const b = block(el, 'freitext');
    expect(b.querySelector('.sf-block-leer')?.textContent).toContain('optional – nothing entered');
    expect(knopf(b, 'Create')?.getAttribute('aria-label')).toBe('Create freitext');
  });
});

describe('Freiwilliger Block — im echten Ablaufschema (Befund 7)', () => {
  it('eine frische Nachricht zeigt „Freitext“ als nicht gesetzt — ohne Pflichtmarken darin', async () => {
    const { el } = await mount(
      { id: 'a', titel: { de: 'A' }, schritte: [{ id: 'frage', typ: 'nachricht' }] }, 'de',
      AREA_SCHEMAS['06-ablaeufe'], null);
    const editor = el.querySelector<HTMLElement>('.ol-editor')!;
    const leere = [...editor.querySelectorAll<HTMLElement>('fieldset.sf-group')]
      .filter((f) => f.querySelector(':scope > .sf-block-leer'));
    // der getippte Text — je nach Modell weitere freiwillige Blöcke
    expect(leere.length).toBeGreaterThanOrEqual(1);
    for (const f of leere) {
      expect(f.querySelector('.sf-required')).toBeNull();
      expect(knopf(f, 'Anlegen')).toBeDefined();
    }
    const namen = leere.map((f) => f.querySelector(':scope > legend .sf-key')?.textContent?.trim());
    expect(namen).toContain('freitext');
  });
});

describe('Freiwilliger Block — der eine Art ausmacht (Befund 7)', () => {
  it('der KI-Abschnitt eines KI-Schritts heißt nicht „optional“ — das Schema erlaubt sein Fehlen, die Prüfung nicht', async () => {
    const { el } = await mount(
      { id: 'a', titel: { de: 'A' }, schritte: [{ id: 'ki', typ: 'agent' }] }, 'de', AREA_SCHEMAS['06-ablaeufe'], null);
    const agent = [...el.querySelectorAll<HTMLElement>('.ol-editor fieldset.sf-group')]
      .find((f) => f.querySelector(':scope > legend .sf-key')?.textContent?.trim() === 'agent')!;
    const satz = agent.querySelector(':scope > .sf-block-leer span')?.textContent?.trim();
    expect(satz).toBe('nichts eingetragen');
    expect(knopf(agent, 'Anlegen')).toBeDefined();
  });
});
