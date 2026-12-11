import { describe, expect, it } from 'vitest';

import { gruppenSections } from './form-sections';
import type { JsonSchema } from './json-schema';
import { rootField, type SchemaField } from './schema-to-fields';

/**
 * Rundgang 3: Feldgruppen — benannte Abschnitte in fester Reihenfolge, EIN Editor je Bereich
 * (kein 409), etwa Kontext-Aktionen nach DE/EN getrennt. Die Hülle unten ist erfunden (`block`);
 * die Komponente läuft gegen das echte Schema der Kontext-Aktionen mit deren eigener Gruppe.
 */
const HUELLE: JsonSchema = {
  type: 'object',
  properties: {
    block: {
      type: 'object',
      properties: {
        enabled: { type: 'boolean' },
        intro: { type: 'string' },
        intro_en: { type: 'string' },
        base_host: { type: 'string' },
        neu: { type: 'string' },
      },
    },
  },
};

const blattSchluessel = (feld: SchemaField): string[] =>
  (feld.children ?? []).map((c) => c.key);

describe('gruppenSections', () => {
  it('ordnet Felder in benannte Abschnitte in der Reihenfolge der Gruppen', () => {
    const sections = gruppenSections(rootField(HUELLE), [
      { id: 'texte', labelKey: 'g.texte', felder: ['block.intro', 'block.intro_en'] },
      { id: 'start', labelKey: 'g.start', felder: ['block.enabled'] },
    ]);
    expect(sections.map((s) => s.labelKey)).toEqual(['g.texte', 'g.start', 'schemaForm.weitere']);
    // Eine einzelne Hülle wird aufgelöst: die Felder stehen ohne doppelte Legende darunter.
    expect(sections[0].basePath).toEqual(['block']);
    expect(sections[0].field.ohneLegende).toBe(true);
    expect(blattSchluessel(sections[0].field)).toEqual(['intro', 'intro_en']);
  });

  it('sammelt nicht genannte Felder in „Weitere Einstellungen“ — nichts geht verloren', () => {
    const sections = gruppenSections(rootField(HUELLE), [
      { id: 'texte', labelKey: 'g.texte', felder: ['block.intro', 'block.intro_en'] },
    ]);
    const rest = sections.at(-1)!;
    expect(rest.labelKey).toBe('schemaForm.weitere');
    expect(blattSchluessel(rest.field)).toEqual(['enabled', 'base_host', 'neu']);
  });

  it('findet ein nicht genanntes Feld auch in einem teilweise genannten Block (Review A-3)', () => {
    const zwei: JsonSchema = { type: 'object', properties: {
      a: { type: 'object', properties: { x: { type: 'string' }, y: { type: 'string' } } },
      b: { type: 'object', properties: { z: { type: 'string' } } },
    } };
    const sections = gruppenSections(rootField(zwei), [
      { id: 'eins', labelKey: 'g.eins', felder: ['a.x', 'b.z'] },
    ]);
    const rest = sections.at(-1)!;
    expect(rest.id).toBe('grp-rest');
    expect(rest.paths).toEqual(['a.y']);
    expect(blattSchluessel(rest.field)).toEqual(['a']);
    expect(blattSchluessel(rest.field.children![0])).toEqual(['y']);
    // Der Teil-Ausschnitt behält seinen Namen für Screenreader, ohne sichtbare Legende.
    expect(rest.field.children![0].ohneLegende).toBe(true);
    expect(rest.field.children![0].label).toBeTruthy();
  });

  it('lässt „Weitere Einstellungen“ weg, wenn alle Felder genannt sind', () => {
    const sections = gruppenSections(rootField(HUELLE), [
      { id: 'a', labelKey: 'g.a', felder: ['block.enabled', 'block.intro', 'block.intro_en'] },
      { id: 'b', labelKey: 'g.b', felder: ['block.base_host', 'block.neu'] },
    ]);
    expect(sections.map((s) => s.id)).toEqual(['grp-a', 'grp-b']);
  });
});

describe('SchemaFormComponent — Feldgruppen (Rundgang 3)', () => {
  // R5b-6: echtes Schema, echte Gruppe — der Abschnittskopf ist der Klartext, den die Seite
  // „Kontext-Aktionen“ für genau diese Felder führt (vorher lieh sich der Test einen fremden
  // Schlüssel für eine erfundene Hülle).
  it('zeigt die Gruppen als benannte Abschnitte und schreibt ein Dokument', async () => {
    const { provideZonelessChangeDetection } = await import('@angular/core');
    const { TestBed } = await import('@angular/core/testing');
    const { SchemaFormComponent } = await import('./schema-form.component');
    const { STUDIO_LOCALE_STORAGE_KEY } = await import('../i18n/studio-language.service');
    const { AREA_SCHEMAS } = await import('./area-schemas.fixture');
    const { curatedView, isAreaSection } = await import('../views/curated-views');
    const bereich = curatedView('kontext-aktionen')!.sections.filter(isAreaSection)
      .find((s) => s.area === '01-base/context-actions')!;
    const technik = bereich.gruppen!.find((g) => g.id === 'technik')!;
    expect(technik.felder).toContain('context_actions.report_url');
    TestBed.resetTestingModule();
    sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
    TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
    const fixture = TestBed.createComponent(SchemaFormComponent);
    const emitted: Record<string, unknown>[] = [];
    fixture.componentRef.setInput('schema', AREA_SCHEMAS['01-base/context-actions']);
    fixture.componentRef.setInput('value', { context_actions: { enabled: true, report_url: '' } });
    // nur die erste Gruppe der Seite: der Rest landet in „Weitere Einstellungen“
    fixture.componentRef.setInput('gruppen', [technik]);
    fixture.componentInstance.valueChange.subscribe((v) => emitted.push(v));
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const koepfe = Array.from(el.querySelectorAll('.sf-section-head')).map((h) => h.textContent?.trim());
    expect(koepfe).toEqual(['Technik', 'Weitere Einstellungen']);
    const adresse = el.querySelector<HTMLInputElement>('[id="sf-context_actions.report_url"]')!;
    adresse.value = 'https://example.org/melden';
    adresse.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(emitted.at(-1)).toEqual({
      context_actions: { enabled: true, report_url: 'https://example.org/melden' },
    });
  });
});

describe('Feldgruppen der kuratierten Seiten (Rundgang 3)', () => {
  it('nennen jedes Feld ihres Bereichs genau einmal — keins doppelt, keins im Rest', async () => {
    const { CURATED_VIEWS, isAreaSection } = await import('../views/curated-views');
    const { AREA_SCHEMAS } = await import('./area-schemas.fixture');
    const mitGruppen = CURATED_VIEWS.flatMap((v) => v.sections.filter(isAreaSection)
      .filter((s) => s.gruppen?.length).map((s) => ({ seite: v.slug, s })));
    expect(mitGruppen.map((x) => `${x.seite}:${x.s.area}`)).toEqual(expect.arrayContaining([
      'kontext-aktionen:01-base/context-actions',
      'agent-rolle:01-base/engine']));
    for (const { seite, s } of mitGruppen) {
      const felder = s.gruppen!.flatMap((g) => g.felder);
      expect(new Set(felder).size, `${seite}: doppelt`).toBe(felder.length);
      // Mit Feld-Ausschnitt gliedern die Gruppen nur die gezeigten Felder.
      const { pickFields } = await import('./pick-fields');
      const wurzel = rootField(AREA_SCHEMAS[s.area]);
      const sections = gruppenSections(
        s.felder ? pickFields(wurzel, new Set(s.felder)) : wurzel, s.gruppen!);
      expect(sections.some((x) => x.id === 'grp-rest'), `${seite}: Rest`).toBe(false);
    }
  });
});
