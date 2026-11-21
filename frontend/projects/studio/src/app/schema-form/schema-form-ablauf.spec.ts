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
 * Paket B (Plan 2026-11-20): die Prozessansicht eines Ablaufs — „Verwendet“ und das Ablaufbild
 * stehen oben im Abschnitt „Schritte“ (über Liste│Editor), der Abschnitt ist offen, und unten bei
 * „Prüfen und Schrittfolge“ steht das Bild kein zweites Mal. Andere Dokumente bleiben, wie sie sind.
 */
const ABLAUF = { id: 'a', titel: { de: 'A' }, schritte: [
  { id: 'eins', typ: 'nachricht', text: { de: 'Worum geht es?' } },
  { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
  { id: 'ende', typ: 'ende' },
] };

async function mount(schema: JsonSchema, value: Record<string, unknown>):
  Promise<{ fixture: ComponentFixture<SchemaFormComponent>; el: HTMLElement }> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({ providers: [
    provideZonelessChangeDetection(),
    { provide: ChoicesApi, useValue: { entries: () => [], geladen: () => null, prime: async () => undefined, areaFor: () => '', catalogs: signal({}) } },
    { provide: AblaufApi, useValue: { pruefen: async () => ({ befunde: [], warnungen: [] }), testen: async () => [] } },
  ] });
  const fixture = TestBed.createComponent(SchemaFormComponent);
  fixture.componentRef.setInput('schema', schema);
  fixture.componentRef.setInput('value', value);
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement };
}

function abschnitt(el: HTMLElement, mit: string): HTMLDetailsElement {
  const found = [...el.querySelectorAll<HTMLDetailsElement>('details.sf-section')]
    .find((d) => d.querySelector(mit));
  if (!found) throw new Error(`kein Abschnitt mit ${mit}`);
  return found;
}

describe('Ablauf-Formular — Prozessansicht im Abschnitt „Schritte“ (Paket B)', () => {
  it('das Ablaufbild steht im Abschnitt der Schritte, vor Liste│Editor, und nur einmal', async () => {
    const { el } = await mount(AREA_SCHEMAS['06-ablaeufe'], ABLAUF);
    const bilder = el.querySelectorAll('studio-ablauf-bild');
    expect(bilder.length).toBe(1);
    const schritte = abschnitt(el, 'studio-ablauf-bild');
    expect(schritte.querySelector('.sf-section-head')?.textContent).toContain('Schritte');
    const liste = schritte.querySelector('studio-object-list')!;
    expect(liste).not.toBeNull();
    // Reihenfolge im Dokument: erst das Bild, dann die Liste
    expect(bilder[0].compareDocumentPosition(liste) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // unten bleibt „Prüfen und Schrittfolge“ mit der Textliste — ohne zweites Bild
    const pruefen = el.querySelector('studio-ablauf-pruefen')!;
    expect(pruefen.querySelector('studio-ablauf-bild')).toBeNull();
    expect(pruefen.querySelectorAll('.ap-folge > li').length).toBe(3);
  });

  it('der Abschnitt „Schritte“ ist bei einem Ablauf offen — das Bild ist der Einstieg', async () => {
    const { el } = await mount(AREA_SCHEMAS['06-ablaeufe'], ABLAUF);
    expect(abschnitt(el, 'studio-ablauf-bild').open).toBe(true);
    // der erste Abschnitt bleibt offen wie bisher, die übrigen zu
    const alle = [...el.querySelectorAll<HTMLDetailsElement>('details.sf-section')];
    expect(alle[0].open).toBe(true);
    expect(alle.filter((d) => d.open).length).toBe(2);
  });

  it('„Verwendet“ steht über dem Bild und nennt das Werkzeug mit seinem Schritt', async () => {
    const { el } = await mount(AREA_SCHEMAS['06-ablaeufe'], ABLAUF);
    const verwendet = el.querySelector('studio-ablauf-verwendet')!;
    expect(verwendet.textContent).toContain('search_wlo_content');
    const bild = el.querySelector('studio-ablauf-bild')!;
    expect(verwendet.compareDocumentPosition(bild) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('ein Klick auf einen Kasten öffnet den Schritt in der Liste; das Bild markiert den geöffneten', async () => {
    const { fixture, el } = await mount(AREA_SCHEMAS['06-ablaeufe'], ABLAUF);
    document.body.appendChild(el);
    try {
      const kaesten = () => [...el.querySelectorAll<HTMLButtonElement>('button.ab-kasten')];
      // anfangs ist der erste Schritt offen — und im Bild markiert
      expect(kaesten().map((k) => k.getAttribute('aria-current'))).toEqual(['true', null, null]);
      kaesten()[1].click();
      await fixture.whenStable();
      await new Promise((r) => setTimeout(r, 0));
      await fixture.whenStable();
      const offen = el.querySelector('.ol-entry[aria-current="true"]')!;
      expect(offen.textContent).toContain('suche');
      expect(document.activeElement).toBe(offen);
      expect(kaesten().map((k) => k.getAttribute('aria-current'))).toEqual([null, 'true', null]);
      // wählt jemand in der Liste, folgt die Markierung im Bild
      el.querySelectorAll<HTMLButtonElement>('.ol-entry')[2].click();
      await fixture.whenStable();
      expect(kaesten().map((k) => k.getAttribute('aria-current'))).toEqual([null, null, 'true']);
    } finally {
      el.remove();
    }
  });

  it('ein Ablauf ohne Schritte zeigt kein Bild', async () => {
    const { el } = await mount(AREA_SCHEMAS['06-ablaeufe'], { id: 'a', titel: { de: 'A' }, schritte: [] });
    expect(el.querySelector('studio-ablauf-bild')).toBeNull();
    expect(el.querySelector('studio-ablauf-verwendet')).toBeNull();
  });

  it('ein anderes Dokument mit einer Liste „schritte“ bekommt kein Bild, sein Abschnitt bleibt zu', async () => {
    const schema: JsonSchema = {
      type: 'object',
      properties: {
        regeln: { type: 'array', items: { $ref: '#/$defs/Eintrag' } },
        schritte: { type: 'array', items: { $ref: '#/$defs/Eintrag' } },
      },
      $defs: { Eintrag: { type: 'object', title: 'Eintrag', properties: { id: { type: 'string' } } } },
    };
    const { el } = await mount(schema, { regeln: [{ id: 'r' }], schritte: [{ id: 'eins' }] });
    expect(el.querySelector('studio-ablauf-bild')).toBeNull();
    const alle = [...el.querySelectorAll<HTMLDetailsElement>('details.sf-section')];
    expect(alle.map((d) => d.open)).toEqual([true, false]);
  });
});
