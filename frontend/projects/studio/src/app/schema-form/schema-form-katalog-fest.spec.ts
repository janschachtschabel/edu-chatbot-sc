// @vitest-environment jsdom
import { provideZonelessChangeDetection, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { AblaufApi } from '../core/ablauf-api.service';
import { type ChoiceEntry, ChoicesApi } from '../core/choices-api.service';
import { STUDIO_DE } from '../i18n/de';
import { STUDIO_EN } from '../i18n/en';
import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AREA_SCHEMAS } from './area-schemas.fixture';
import type { JsonSchema } from './json-schema';
import { FEST_ALS_AUSWAHL_BIS } from './katalog-auswahl';
import { SchemaFormComponent } from './schema-form.component';
import { rootField, type SchemaField } from './schema-to-fields';

/**
 * Paket C (Plan 2026-11-20): Auswahl statt Freitext.
 *
 * Ein GESCHLOSSENER Katalog (`x-catalog-fest`) ist eine echte Auswahl: gewählt wird nur, was es gibt.
 * Ein gespeicherter Wert außerhalb bleibt sichtbar und markiert („nicht (mehr) in der Auswahl“) —
 * nichts wird still verworfen. Ein langer Katalog (über 30 Einträge) bleibt ein Feld mit
 * Vorschlägen und sagt, wenn der Wert nicht darin steht. Ohne geladenen Katalog bleibt es Freitext.
 * Teilnamen (`vorgang_teile`) bleiben offen: Vorschläge aus den Modulen und aus den Schritten des
 * offenen Ablaufs, tippen darf man weiter.
 */
const MODULE: readonly ChoiceEntry[] = [
  { value: 'ui_entscheidung', label: 'ui_entscheidung: Entscheidung', area: '' },
  { value: 'ui_upload', label: 'ui_upload: Ordner und Dateien', area: '' },
];
const WERKZEUGE: readonly ChoiceEntry[] = [
  { value: 'get_node_details', label: 'get_node_details (lesend)', area: '' },
  { value: 'search_wlo_all', label: 'search_wlo_all (lesend)', area: '' },
  { value: 'ui_strukturentwurf', label: 'ui_strukturentwurf: Strukturentwurf', area: '' },
];
const TEILE: readonly ChoiceEntry[] = [{ value: 'document', label: 'document (ui_upload)', area: '' }];
const VIELE: readonly ChoiceEntry[] = Array.from({ length: FEST_ALS_AUSWAHL_BIS + 1 }, (_, i) => (
  { value: `w${i}`, label: `Werkzeug ${i}`, area: '' }));

const KATALOGE: Record<string, readonly ChoiceEntry[]> = {
  ablauf_module: MODULE, agent_werkzeuge: WERKZEUGE, vorgang_teile: TEILE, viele: VIELE,
};

/** Wie der Server sie seit dem Review liefert (Befund 9): Art, „schreibt“ und Titel einzeln. */
const WERKZEUGE_MIT_ART: readonly ChoiceEntry[] = [
  { value: 'gliederung_lesen', label: 'gliederung_lesen (Dienst)', area: '', art: 'dienst', schreibt: false },
  { value: 'search_wlo_all', label: 'search_wlo_all (lesend)', area: '', art: 'lesend', schreibt: false },
  { value: 'wlo_add_to_collections', label: 'wlo_add_to_collections (schreibend, mit Freigabe)', area: '',
    art: 'schreibend', schreibt: true },
];
const MODULE_MIT_TITEL: readonly ChoiceEntry[] = [
  { value: 'ui_upload', label: 'ui_upload: Ordner und Dateien', area: '', art: 'modul',
    titel: { de: 'Ordner und Dateien', en: 'Folders and files' } },
  { value: 'ui_ohne', label: 'ui_ohne', area: '', art: 'modul' },
];
const FLOWS: readonly ChoiceEntry[] = [
  { value: 'test/volltext', label: 'test/volltext', area: '', art: 'flow', schreibt: false },
  { value: 'wlo/anlegen', label: 'anlegen – schreibt ins Repository', area: '', art: 'flow', schreibt: true },
  { value: 'wlo/volltext', label: 'wlo/volltext', area: '', art: 'flow', schreibt: false },
];
const MIT_ART: Record<string, readonly ChoiceEntry[]> = {
  ablauf_werkzeuge: WERKZEUGE_MIT_ART, ablauf_module: MODULE_MIT_TITEL, ablauf_flows: FLOWS,
  agent_werkzeuge: [WERKZEUGE_MIT_ART[1], MODULE_MIT_TITEL[0]],
};
const SCHEMA_ART: JsonSchema = {
  type: 'object',
  properties: {
    werkzeug: { anyOf: [{ type: 'string', 'x-catalog': 'ablauf_werkzeuge', 'x-catalog-fest': true }, { type: 'null' }] },
    modul: { anyOf: [{ type: 'string', 'x-catalog': 'ablauf_module', 'x-catalog-fest': true }, { type: 'null' }] },
    flow: { anyOf: [{ type: 'string', 'x-catalog': 'ablauf_flows', 'x-catalog-fest': true }, { type: 'null' }] },
    werkzeuge: { type: 'array', items: { type: 'string', 'x-catalog': 'agent_werkzeuge', 'x-catalog-fest': true } },
  },
};

const SCHEMA: JsonSchema = {
  type: 'object',
  properties: {
    modul: { anyOf: [{ type: 'string', 'x-catalog': 'ablauf_module', 'x-catalog-fest': true }, { type: 'null' }] },
    pflicht: { type: 'string', 'x-catalog': 'ablauf_module', 'x-catalog-fest': true },
    lang: { type: 'string', 'x-catalog': 'viele', 'x-catalog-fest': true },
    offen: { type: 'string', 'x-catalog': 'ablauf_module' },
    werkzeuge: { type: 'array', items: { type: 'string', 'x-catalog': 'agent_werkzeuge', 'x-catalog-fest': true } },
    frei: { type: 'array', items: { type: 'string', 'x-catalog': 'agent_werkzeuge' } },
    lange: { type: 'array', items: { type: 'string', 'x-catalog': 'viele', 'x-catalog-fest': true } },
  },
};

interface Harness {
  fixture: ComponentFixture<SchemaFormComponent>;
  el: HTMLElement;
  emitted: Record<string, unknown>[];
}

async function mount(
  schema: JsonSchema, value: Record<string, unknown>, kataloge = KATALOGE, sprache = 'de',
): Promise<Harness> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [
    provideZonelessChangeDetection(),
    { provide: ChoicesApi, useValue: {
      entries: (name: string | undefined) => (name ? kataloge[name] ?? [] : []),
      geladen: (name: string | undefined) => (name ? kataloge[name] ?? null : null),
      prime: async () => undefined, areaFor: () => '', catalogs: signal(kataloge),
    } },
    { provide: AblaufApi, useValue: { pruefen: async () => ({ befunde: [], warnungen: [] }), testen: async () => [] } },
  ] });
  const fixture = TestBed.createComponent(SchemaFormComponent);
  const emitted: Record<string, unknown>[] = [];
  fixture.componentRef.setInput('schema', schema);
  fixture.componentRef.setInput('value', value);
  fixture.componentInstance.valueChange.subscribe((next) => emitted.push(next));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted };
}

const byId = <T extends HTMLElement>(el: HTMLElement, id: string): T => el.querySelector<T>(`[id="${id}"]`)!;
const optionen = (s: HTMLSelectElement) => [...s.options].map((o) => [o.value, o.textContent?.trim()]);

function waehle(select: HTMLSelectElement, wert: string): void {
  select.value = wert;
  select.dispatchEvent(new Event('change'));
}

describe('Geschlossener Katalog — ein Wert (Paket C)', () => {
  it('ist eine echte Auswahl mit den Beschriftungen des Katalogs, die leere Option zuerst', async () => {
    const h = await mount(SCHEMA, { modul: 'ui_upload' });
    const feld = byId<HTMLSelectElement>(h.el, 'sf-modul');
    expect(feld.tagName).toBe('SELECT');
    expect(optionen(feld)).toEqual([
      ['', '— nicht gesetzt —'],
      ['ui_entscheidung', 'ui_entscheidung: Entscheidung'],
      ['ui_upload', 'ui_upload: Ordner und Dateien'],
    ]);
    expect(feld.value).toBe('ui_upload');
    expect(h.el.querySelector('label[for="sf-modul"]')).not.toBeNull();
    expect(h.emitted).toEqual([]);
  });

  it('schreibt die Wahl; „nicht gesetzt“ ist an einem optionalen Feld null, sonst leer', async () => {
    const h = await mount(SCHEMA, { modul: 'ui_upload', pflicht: 'ui_upload' });
    waehle(byId(h.el, 'sf-modul'), 'ui_entscheidung');
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['modul']).toBe('ui_entscheidung');
    waehle(byId(h.el, 'sf-modul'), '');
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['modul']).toBeNull();
    waehle(byId(h.el, 'sf-pflicht'), '');
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['pflicht']).toBe('');
  });

  it('ein gespeicherter Wert außerhalb bleibt gewählt, markiert und erklärt — nichts wird verworfen', async () => {
    const h = await mount(SCHEMA, { modul: 'ui_abgeschafft' });
    const feld = byId<HTMLSelectElement>(h.el, 'sf-modul');
    expect(feld.value).toBe('ui_abgeschafft');
    expect(optionen(feld).at(-1)).toEqual(['ui_abgeschafft', 'ui_abgeschafft — nicht (mehr) in der Auswahl']);
    // der Hinweis steht sichtbar da und gehört zur Beschreibung des Felds (nicht nur Farbe)
    const hinweis = h.el.querySelector<HTMLElement>('.sf-fremd')!;
    expect(hinweis.textContent).toContain('„ui_abgeschafft“');
    expect(hinweis.textContent).toContain('nicht (mehr) in der Auswahl');
    expect(feld.getAttribute('aria-describedby')?.split(' ')).toContain(hinweis.id);
    expect(h.emitted).toEqual([]);
    // mit einem Wert aus dem Katalog verschwinden Markierung und Hinweis
    const gut = await mount(SCHEMA, { modul: 'ui_upload' });
    expect(gut.el.querySelector('.sf-fremd')).toBeNull();
    expect(optionen(byId(gut.el, 'sf-modul'))).toHaveLength(3);
  });

  it('ohne geladenen Katalog bleibt es ein Textfeld — eine Auswahl ohne Optionen wäre nicht bedienbar', async () => {
    const h = await mount(SCHEMA, { modul: 'ui_upload' }, {});
    const feld = byId<HTMLInputElement>(h.el, 'sf-modul');
    expect(feld.tagName).toBe('INPUT');
    expect(feld.value).toBe('ui_upload');
    expect(h.el.querySelector('.sf-fremd')).toBeNull();
  });

  it('ein offener Katalog bleibt ein Textfeld mit Vorschlägen', async () => {
    const h = await mount(SCHEMA, { offen: 'neu_hier' });
    const feld = byId<HTMLInputElement>(h.el, 'sf-offen');
    expect(feld.tagName).toBe('INPUT');
    expect(byId(h.el, feld.getAttribute('list')!).tagName).toBe('DATALIST');
    expect(h.el.querySelector('.sf-fremd')).toBeNull();
  });

  it(`über ${FEST_ALS_AUSWAHL_BIS} Einträge: ein Feld mit Vorschlägen zum Filtern — und einer Meldung, wenn der Wert fehlt`, async () => {
    const h = await mount(SCHEMA, { lang: 'gibt_es_nicht' });
    const feld = byId<HTMLInputElement>(h.el, 'sf-lang');
    expect(feld.tagName).toBe('INPUT');
    expect(byId(h.el, feld.getAttribute('list')!).querySelectorAll('option')).toHaveLength(FEST_ALS_AUSWAHL_BIS + 1);
    const hinweis = h.el.querySelector<HTMLElement>('.sf-fremd')!;
    expect(hinweis.textContent).toContain('„gibt_es_nicht“');
    expect(feld.getAttribute('aria-describedby')?.split(' ')).toContain(hinweis.id);
    const gut = await mount(SCHEMA, { lang: 'w3' });
    expect(gut.el.querySelector('.sf-fremd')).toBeNull();
    const leer = await mount(SCHEMA, { lang: '' });
    expect(leer.el.querySelector('.sf-fremd')).toBeNull();
  });

  it('folgt der Sprache', async () => {
    const h = await mount(SCHEMA, { modul: 'ui_abgeschafft' }, KATALOGE, 'en');
    expect(optionen(byId(h.el, 'sf-modul')).at(-1)?.[1]).toBe('ui_abgeschafft — not (or no longer) in the list');
  });
});

describe('Geschlossener Katalog — Chips (Paket C)', () => {
  const chips = (el: HTMLElement, feld: string) =>
    [...byId(el, `sf-${feld}-neu`).closest('fieldset')!.querySelectorAll<HTMLElement>('.sf-chip')];

  it('ein Wert außerhalb des Katalogs steht als markierter Chip da', async () => {
    const h = await mount(SCHEMA, { werkzeuge: ['search_wlo_all', 'wlo_update_node'] });
    const [gut, fremd] = chips(h.el, 'werkzeuge');
    expect(gut.classList.contains('sf-chip--fremd')).toBe(false);
    expect(gut.querySelector('.sf-chip-fremd')).toBeNull();
    expect(fremd.classList.contains('sf-chip--fremd')).toBe(true);
    expect(fremd.querySelector('.sf-chip-text')?.textContent?.trim()).toBe('wlo_update_node');
    expect(fremd.querySelector('.sf-chip-fremd')?.textContent?.trim()).toBe('nicht (mehr) in der Auswahl');
    // der Chip lässt sich entfernen, der andere bleibt
    fremd.querySelector<HTMLButtonElement>('.sf-chip-remove')!.click();
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['werkzeuge']).toEqual(['search_wlo_all']);
  });

  it('hinzugefügt wird aus einer Auswahl der noch nicht gewählten Einträge', async () => {
    const h = await mount(SCHEMA, { werkzeuge: ['search_wlo_all'] });
    const wahl = byId<HTMLSelectElement>(h.el, 'sf-werkzeuge-neu');
    expect(wahl.tagName).toBe('SELECT');
    expect(wahl.getAttribute('aria-label')).toContain('werkzeuge');
    expect(optionen(wahl)).toEqual([
      ['', '— wählen —'],
      ['get_node_details', 'get_node_details (lesend)'],
      ['ui_strukturentwurf', 'ui_strukturentwurf: Strukturentwurf'],
    ]);
    // die Wahl allein schreibt nichts (Pfeiltasten wechseln sie) — erst der Knopf
    wahl.value = 'ui_strukturentwurf';
    wahl.dispatchEvent(new Event('change'));
    await h.fixture.whenStable();
    expect(h.emitted).toEqual([]);
    wahl.closest('.sf-chip-add')!.querySelector<HTMLButtonElement>('button.sf-add')!.click();
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['werkzeuge']).toEqual(['search_wlo_all', 'ui_strukturentwurf']);
  });

  it('ohne Wahl legt der Knopf nichts an', async () => {
    const h = await mount(SCHEMA, { werkzeuge: [] });
    byId(h.el, 'sf-werkzeuge-neu').closest('.sf-chip-add')!.querySelector<HTMLButtonElement>('button.sf-add')!.click();
    await h.fixture.whenStable();
    expect(h.emitted).toEqual([]);
  });

  it('ein offener Katalog behält das Eingabefeld und markiert nichts', async () => {
    const h = await mount(SCHEMA, { frei: ['etwas_neues'] });
    expect(byId(h.el, 'sf-frei-neu').tagName).toBe('INPUT');
    expect(chips(h.el, 'frei')[0].classList.contains('sf-chip--fremd')).toBe(false);
  });

  it('ein langer geschlossener Katalog: Feld mit Vorschlägen — ein Name außerhalb kommt nicht hinein', async () => {
    const h = await mount(SCHEMA, { lange: ['w1'] });
    const feld = byId<HTMLInputElement>(h.el, 'sf-lange-neu');
    expect(feld.tagName).toBe('INPUT');
    expect(byId(h.el, feld.getAttribute('list')!).tagName).toBe('DATALIST');
    const knopf = feld.closest('.sf-chip-add')!.querySelector<HTMLButtonElement>('button.sf-add')!;
    feld.value = 'vertippt';
    knopf.click();
    await h.fixture.whenStable();
    expect(h.emitted).toEqual([]);
    expect(feld.closest('.sf-chip-add')!.querySelector('.sf-error')?.textContent)
      .toContain('„vertippt“ steht nicht in der Auswahl.');
    feld.value = 'w7';
    knopf.click();
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['lange']).toEqual(['w1', 'w7']);
    expect(feld.closest('.sf-chip-add')!.querySelector('.sf-error')?.textContent).toBe('');
  });

  it('ohne geladenen Katalog: Eingabefeld, nichts markiert', async () => {
    const h = await mount(SCHEMA, { werkzeuge: ['irgendwas'] }, {});
    expect(byId(h.el, 'sf-werkzeuge-neu').tagName).toBe('INPUT');
    expect(chips(h.el, 'werkzeuge')[0].classList.contains('sf-chip--fremd')).toBe(false);
  });
});

describe('Ablauf aus der Fixture — was die Modelle auszeichnen (Paket C)', () => {
  const wurzel = rootField(AREA_SCHEMAS['06-ablaeufe']);
  const kind = (f: SchemaField, key: string): SchemaField => f.children!.find((c) => c.key === key)!;
  const schritt = kind(wurzel, 'schritte').item!;

  it('Modul, Werkzeug und Flow sind geschlossene Kataloge, die Teilnamen offene', () => {
    const lage = (f: SchemaField) => [f.catalog, f.catalogFest === true];
    expect(lage(kind(schritt, 'modul'))).toEqual(['ablauf_module', true]);
    expect(lage(kind(schritt, 'werkzeug'))).toEqual(['ablauf_werkzeuge', true]);
    expect(lage(kind(schritt, 'flow'))).toEqual(['ablauf_flows', true]);
    expect(lage(kind(kind(wurzel, 'ausloeser').item!, 'modul'))).toEqual(['ablauf_module', true]);
    expect(lage(kind(kind(schritt, 'agent'), 'werkzeuge').item!)).toEqual(['agent_werkzeuge', true]);
    expect(lage(kind(schritt, 'schreibt'))).toEqual(['vorgang_teile', false]);
    expect(lage(kind(kind(schritt, 'agent'), 'ausgabe'))).toEqual(['vorgang_teile', false]);
    expect(lage(kind(kind(schritt, 'freitext'), 'schreibt'))).toEqual(['vorgang_teile', false]);
    expect(lage(kind(kind(wurzel, 'ausloeser').item!, 'wenn_teil'))).toEqual(['vorgang_teile', false]);
    expect(lage(kind(kind(schritt, 'optionen').item!, 'verwirft').item!)).toEqual(['vorgang_teile', false]);
  });

  it('Schritt-Kennungen sind eine Auswahl der Schritte', () => {
    const test = kind(wurzel, 'tests').item!;
    expect(kind(schritt, 'bei_fehler').widget).toBe('schritt-ziel');
    expect(kind(schritt, 'bei_fehler').nullable).toBe(true);
    expect(kind(test, 'ab').widget).toBe('schritt-ziel');
    expect(kind(kind(test, 'eingaben').item!, 'bei').widget).toBe('schritt-ziel');
  });

  it('die Texte je Sprache tragen `x-sprachen` — das Studio muss nicht mehr raten', () => {
    for (const key of ['text', 'label', 'freigabe', 'kein_treffer', 'abweichung', 'text_erneut']) {
      expect(kind(schritt, key).sprachen, key).toBe(true);
    }
    expect(kind(wurzel, 'titel').sprachen).toBe(true);
    expect(kind(kind(schritt, 'agent'), 'hinweis').sprachen).toBe(true);
    expect(kind(kind(wurzel, 'start').item!, 'beschreibung').sprachen).toBe(true);
    // Objekte, die keine Sprachen sind
    for (const key of ['daten', 'argumente']) expect(kind(schritt, key).sprachen, key).toBeUndefined();
    expect(kind(kind(schritt, 'agent'), 'feste_argumente').sprachen).toBeUndefined();
  });
});

describe('Ablauf-Formular — Auswahl und Vorschläge im echten Schema (Paket C)', () => {
  const ABLAUF = { id: 'a', titel: { de: 'A' }, schritte: [
    { id: 'frage', typ: 'nachricht', text: { de: '?' }, freitext: { ziel: 'suche', schreibt: 'thema' } },
    { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_all', schreibt: 'treffer', bei_fehler: 'ende' },
    { id: 'ki', typ: 'agent', agent: { werkzeuge: ['search_wlo_all'], ausgabe: 'entwurf' } },
    { id: 'hin', typ: 'seite', url: '/x' },
    { id: 'ende', typ: 'ende' },
  ] };
  const KAT = { ...KATALOGE, ablauf_werkzeuge: WERKZEUGE };

  async function schritt(nr: number): Promise<Harness> {
    const h = await mount(AREA_SCHEMAS['06-ablaeufe'], ABLAUF, KAT);
    h.el.querySelectorAll<HTMLButtonElement>('.ol-side .ol-entry')[nr].click();
    await h.fixture.whenStable();
    return h;
  }

  it('die Teilnamen schlagen die Teile der Module UND die der Schritte dieses Ablaufs vor', async () => {
    const h = await schritt(1);
    const feld = h.el.querySelector<HTMLInputElement>('.ol-editor input[id$="schritte.1.schreibt"]')!;
    const liste = byId(h.el, feld.getAttribute('list')!);
    expect(liste.tagName).toBe('DATALIST');
    const werte = [...liste.querySelectorAll('option')].map((o) => o.value);
    expect(werte).toEqual(['thema', 'treffer', 'entwurf', 'document']);
    // offen: ein neuer Name darf getippt werden
    feld.value = 'ganz_neu';
    feld.dispatchEvent(new Event('input'));
    await h.fixture.whenStable();
    const neu = (h.emitted.at(-1)?.['schritte'] as Record<string, unknown>[])[1];
    expect(neu['schreibt']).toBe('ganz_neu');
    expect(h.el.querySelector('.ol-editor .sf-fremd')).toBeNull();
  });

  it('„Bei Fehler“ wählt einen Schritt — und lässt sich wieder leeren', async () => {
    const h = await schritt(1);
    const feld = h.el.querySelector<HTMLSelectElement>('.ol-editor select[id$="schritte.1.bei_fehler"]')!;
    expect(optionen(feld).map(([v]) => v)).toEqual(['', 'frage', 'suche', 'ki', 'hin', 'ende']);
    expect(feld.value).toBe('ende');
    waehle(feld, '');
    await h.fixture.whenStable();
    expect((h.emitted.at(-1)?.['schritte'] as Record<string, unknown>[])[1]['bei_fehler']).toBeNull();
  });

  it('die Werkzeuge des KI-Schritts sind Chips mit einer Auswahl', async () => {
    const h = await schritt(2);
    const wahl = h.el.querySelector<HTMLSelectElement>('.ol-editor select[id$="agent.werkzeuge-neu"]')!;
    expect(optionen(wahl).map(([v]) => v)).toEqual(['', 'get_node_details', 'ui_strukturentwurf']);
  });

  it('ein leeres Label ohne Hilfetext zeigt die Sprachzeilen (x-sprachen aus der Fixture)', async () => {
    const h = await schritt(3);
    const label = [...h.el.querySelectorAll<HTMLElement>('.ol-editor fieldset.sf-group')]
      .find((f) => f.querySelector(':scope > legend .sf-key')?.textContent?.trim() === 'label')!;
    expect(label.querySelector('studio-sprach-map')).not.toBeNull();
    expect([...label.querySelectorAll('.sm-zeile label')].map((l) => l.textContent!.trim()))
      .toEqual(['Deutsch (de)', 'Englisch (en)']);
  });
});

describe('Review Studio, Befund 3: geladen, aber leer ist nicht „nicht geladen“', () => {
  it('ohne freigegebenen Flow: eine gesperrte Auswahl und ein Satz, wo man freigibt — kein stilles Freitextfeld', async () => {
    const h = await mount(SCHEMA_ART, { flow: null }, { ...MIT_ART, ablauf_flows: [] });
    const feld = byId<HTMLSelectElement>(h.el, 'sf-flow');
    expect(feld.tagName).toBe('SELECT');
    expect(feld.disabled).toBe(true);
    const satz = h.el.querySelector<HTMLElement>('.sf-katalog-leer')!;
    expect(satz.textContent?.trim()).toBe('Kein Flow freigegeben — unter Abläufe › Kestra-Flows freigeben.');
    expect(feld.getAttribute('aria-describedby')?.split(' ')).toContain(satz.id);
  });

  it('ein gespeicherter Wert bleibt sichtbar, markiert — und lässt sich leeren (die Auswahl ist dann nicht gesperrt)', async () => {
    const h = await mount(SCHEMA_ART, { flow: 'wlo/alt' }, { ...MIT_ART, ablauf_flows: [] });
    const feld = byId<HTMLSelectElement>(h.el, 'sf-flow');
    expect(feld.disabled).toBe(false);
    expect(optionen(feld)).toEqual([['', '— nicht gesetzt —'], ['wlo/alt', 'wlo/alt — nicht (mehr) in der Auswahl']]);
    expect(h.el.querySelector('.sf-fremd')).not.toBeNull();
    expect(h.el.querySelector('.sf-katalog-leer')).not.toBeNull();
    waehle(feld, '');
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['flow']).toBeNull();
  });

  it('ein Katalog ohne eigenen Satz nimmt den allgemeinen; nicht geladen bleibt es Freitext', async () => {
    const eigen: JsonSchema = { type: 'object', properties: {
      x: { type: 'string', 'x-catalog': 'unbekannter_katalog', 'x-catalog-fest': true } } };
    const leer = await mount(eigen, { x: '' }, { unbekannter_katalog: [] });
    expect(leer.el.querySelector('.sf-katalog-leer')?.textContent?.trim()).toBe('Hier gibt es zurzeit nichts zu wählen.');
    const fehlt = await mount(eigen, { x: 'frei' }, {});
    expect(byId(fehlt.el, 'sf-x').tagName).toBe('INPUT');
    expect(fehlt.el.querySelector('.sf-katalog-leer')).toBeNull();
  });

  it('Chips: ohne Einträge nichts hinzuzufügen — der Satz steht da, vorhandene Chips bleiben entfernbar', async () => {
    const h = await mount(SCHEMA_ART, { werkzeuge: ['alt'] }, { ...MIT_ART, agent_werkzeuge: [] });
    const gruppe = h.el.querySelector<HTMLElement>('[id="sf-werkzeuge-neu"]')!.closest('fieldset')!;
    expect(byId<HTMLSelectElement>(h.el, 'sf-werkzeuge-neu').disabled).toBe(true);
    expect(gruppe.querySelector('.sf-katalog-leer')?.textContent?.trim()).toBe('Kein Werkzeug für die KI verfügbar.');
    expect(gruppe.querySelector('.sf-chip')?.classList.contains('sf-chip--fremd')).toBe(true);
  });

  it('jeder geschlossene Katalog der Bereichs-Schemas hat seinen Satz — in beiden Sprachen', () => {
    const namen = new Set<string>();
    const sammle = (f: SchemaField): void => {
      if (f.catalogFest && f.catalog) namen.add(f.catalog);
      f.children?.forEach(sammle);
      if (f.item) sammle(f.item);
    };
    Object.values(AREA_SCHEMAS).forEach((schema) => sammle(rootField(schema)));
    expect(namen.size).toBeGreaterThan(0);
    for (const name of namen) {
      expect([name, typeof STUDIO_DE[`katalog.leer.${name}`], typeof STUDIO_EN[`katalog.leer.${name}`]])
        .toEqual([name, 'string', 'string']);
    }
  });
});

describe('Review Studio, Befund 9: Beschriftung je Sprache, Werkzeuge in Gruppen', () => {
  const gruppen = (s: HTMLSelectElement) => [...s.querySelectorAll('optgroup')].map(
    (g) => [g.label, [...g.querySelectorAll('option')].map((o) => o.textContent?.trim())]);

  it('die Werkzeuge eines Schritts stehen in Gruppen: Dienste, lesende, schreibende mit Freigabe', async () => {
    const h = await mount(SCHEMA_ART, { werkzeug: 'search_wlo_all' }, MIT_ART);
    const feld = byId<HTMLSelectElement>(h.el, 'sf-werkzeug');
    expect(gruppen(feld)).toEqual([
      ['Dienste', ['gliederung_lesen']],
      ['Lesende WLO-Werkzeuge', ['search_wlo_all']],
      ['Schreibende WLO-Werkzeuge (mit Freigabe)', ['wlo_add_to_collections']],
    ]);
    // die leere Option steht vor den Gruppen, der gespeicherte Wert ist gewählt
    expect(feld.options[0].textContent?.trim()).toBe('— nicht gesetzt —');
    expect(feld.options[0].parentElement).toBe(feld);
    expect(feld.value).toBe('search_wlo_all');
    waehle(feld, 'wlo_add_to_collections');
    await h.fixture.whenStable();
    expect(h.emitted.at(-1)?.['werkzeug']).toBe('wlo_add_to_collections');
  });

  it('auf Englisch heißen die Gruppen englisch — der Server liefert nur die Art', async () => {
    const h = await mount(SCHEMA_ART, {}, MIT_ART, 'en');
    expect(gruppen(byId(h.el, 'sf-werkzeug')).map(([label]) => label)).toEqual([
      'Services', 'Read-only WLO tools', 'Writing WLO tools (with approval)']);
  });

  it('ein UI-Modul steht mit seinem Titel in der Sprache des Studios da, der Name dahinter', async () => {
    const de = await mount(SCHEMA_ART, {}, MIT_ART);
    expect(optionen(byId(de.el, 'sf-modul'))).toEqual([
      ['', '— nicht gesetzt —'], ['ui_upload', 'Ordner und Dateien (ui_upload)'], ['ui_ohne', 'ui_ohne']]);
    // eine einzige Art: keine Gruppe (eine Überschrift über allem sagte nichts)
    expect(byId(de.el, 'sf-modul').querySelector('optgroup')).toBeNull();
    const en = await mount(SCHEMA_ART, {}, MIT_ART, 'en');
    expect(optionen(byId(en.el, 'sf-modul'))[1]).toEqual(['ui_upload', 'Folders and files (ui_upload)']);
  });

  it('ein Flow: kurzer Name, bei gleichem Kurznamen der volle — „schreibt ins Repository“ in der Sprache', async () => {
    const de = await mount(SCHEMA_ART, {}, MIT_ART);
    expect(optionen(byId(de.el, 'sf-flow'))).toEqual([
      ['', '— nicht gesetzt —'], ['test/volltext', 'test/volltext'],
      ['wlo/anlegen', 'anlegen – schreibt ins Repository'], ['wlo/volltext', 'wlo/volltext']]);
    const en = await mount(SCHEMA_ART, {}, MIT_ART, 'en');
    expect(optionen(byId(en.el, 'sf-flow'))[2]).toEqual(['wlo/anlegen', 'anlegen – writes to the repository']);
  });

  it('Chips der KI-Werkzeuge: der Titel des Moduls statt des rohen Namens, die Auswahl in Gruppen', async () => {
    const h = await mount(SCHEMA_ART, { werkzeuge: ['ui_upload'] }, MIT_ART);
    const chip = h.el.querySelector<HTMLElement>('.sf-chip')!;
    expect(chip.querySelector('.sf-chip-text')?.textContent?.trim()).toBe('Ordner und Dateien (ui_upload)');
    const wahl = byId<HTMLSelectElement>(h.el, 'sf-werkzeuge-neu');
    // noch frei ist nur das lesende Werkzeug — eine einzige Art, also ohne Gruppe
    expect(optionen(wahl)).toEqual([['', '— wählen —'], ['search_wlo_all', 'search_wlo_all (lesend)']]);
    // der Name zum Entfernen bleibt der Wert (so steht er im Dokument)
    expect(chip.querySelector('button')?.getAttribute('aria-label')).toContain('ui_upload');
  });
});

describe('Bedienbarkeit U3: der Auftragsschritt (Plan 2026-11-20)', () => {
  const FLOW_KATALOG: Record<string, readonly ChoiceEntry[]> = { ...MIT_ART };
  const ablauf = (schritt: Record<string, unknown>) => ({ id: 'a', titel: { de: 'A' }, schritte: [
    { id: 'auftrag', typ: 'auftrag', ...schritt }, { id: 'ende', typ: 'ende' }] });
  const vermerk = (el: HTMLElement) => el.querySelector<HTMLElement>('.sf-flow-vermerk');

  it('der Flow ist als schreibend freigegeben, der Vermerk fehlt: ein Satz und „Vermerk setzen“ am Schalter', async () => {
    const h = await mount(AREA_SCHEMAS['06-ablaeufe'], ablauf({ flow: 'wlo/anlegen' }), FLOW_KATALOG);
    const hinweis = vermerk(h.el)!;
    expect(hinweis.textContent).toContain('Dieser Flow ist als schreibend freigegeben — der Vermerk muss gesetzt sein.');
    const schalter = byId<HTMLInputElement>(h.el, 'sf-schritte.0.repo_schreibt');
    expect(schalter.getAttribute('aria-describedby')?.split(' ')).toContain(hinweis.id);
    const knopf = hinweis.querySelector<HTMLButtonElement>('button')!;
    expect(knopf.textContent?.trim()).toBe('Vermerk setzen');
    knopf.click();
    await h.fixture.whenStable();
    const schritte = h.emitted.at(-1)?.['schritte'] as Record<string, unknown>[];
    expect(schritte[0]['repo_schreibt']).toBe(true);
  });

  it('mit Vermerk, bei einem lesenden Flow und ohne Katalog: kein Hinweis', async () => {
    const gesetzt = await mount(AREA_SCHEMAS['06-ablaeufe'], ablauf({ flow: 'wlo/anlegen', repo_schreibt: true }), FLOW_KATALOG);
    expect(vermerk(gesetzt.el)).toBeNull();
    const lesend = await mount(AREA_SCHEMAS['06-ablaeufe'], ablauf({ flow: 'wlo/volltext' }), FLOW_KATALOG);
    expect(vermerk(lesend.el)).toBeNull();
    const ohne = await mount(AREA_SCHEMAS['06-ablaeufe'], ablauf({ flow: 'wlo/anlegen' }), {});
    expect(vermerk(ohne.el)).toBeNull();
  });

  it('„Zustimmung zum Start“: kurze Namen in der Auswahl, die Erklärung der gewählten darunter', async () => {
    const h = await mount(AREA_SCHEMAS['06-ablaeufe'],
      ablauf({ flow: 'wlo/anlegen', repo_schreibt: true, zustimmung: 'freigabe' }), FLOW_KATALOG);
    const wahl = byId<HTMLSelectElement>(h.el, 'sf-schritte.0.zustimmung');
    const namen = optionen(wahl).map(([, text]) => text).filter((text) => !text?.startsWith('—'));
    expect(namen).toEqual(['Freigabe-Box (freigabe)', 'Upload-Klick (upload)']);
    const dazu = h.el.querySelector<HTMLElement>('[id="sf-schritte.0.zustimmung-dazu"]')!;
    expect(dazu.textContent).toContain('klickt „Freigeben“');
    expect(wahl.getAttribute('aria-describedby')?.split(' ')).toContain(dazu.id);
    waehle(wahl, 'upload');
    await h.fixture.whenStable();
    h.fixture.componentRef.setInput('value', h.emitted.at(-1));
    await h.fixture.whenStable();
    expect(h.el.querySelector('[id="sf-schritte.0.zustimmung-dazu"]')?.textContent).toContain('In edu-sharing ablegen und erschließen');
  });

  it('Umgebungsvariablen und der Weg über den MCP stehen hinter „Technischer Hinweis“, nicht im Hauptsatz', async () => {
    const h = await mount(AREA_SCHEMAS['06-ablaeufe'], ablauf({ flow: 'wlo/anlegen' }), FLOW_KATALOG);
    const zeile = byId(h.el, 'sf-schritte.0.repo_schreibt').closest('.sf-row')!;
    expect(zeile.querySelector(':scope > .sf-desc')?.textContent).not.toMatch(/WLO_BAPI_FLOWS|MCP/);
    const technik = zeile.querySelector<HTMLDetailsElement>('details.sf-technik')!;
    expect(technik.open).toBe(false);
    expect(technik.querySelector('summary')?.textContent?.trim()).toBe('Technischer Hinweis');
    expect(technik.textContent).toContain('WLO_BAPI_FLOWS');
  });

  it('Wächter: kein Hilfetext eines Ablauf-Felds nennt eine Umgebungsvariable — sie steht im technischen Hinweis', () => {
    const variable = /\b[A-Z][A-Z0-9]+(_[A-Z0-9]+)+\b/;
    const treffer: string[] = [];
    const pruefe = (f: SchemaField): void => {
      for (const katalog of [STUDIO_DE, STUDIO_EN]) {
        const hinweis = f.textKey ? katalog[`${f.textKey}.hint`] : undefined;
        if (hinweis && variable.test(hinweis)) treffer.push(`${f.textKey}: ${variable.exec(hinweis)![0]}`);
      }
      f.children?.forEach(pruefe);
      if (f.item) pruefe(f.item);
    };
    pruefe(rootField(AREA_SCHEMAS['06-ablaeufe']));
    expect(treffer).toEqual([]);
  });
});
