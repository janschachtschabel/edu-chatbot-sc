// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { verwendetAus } from './ablauf-verwendet';
import { AblaufVerwendetComponent } from './ablauf-verwendet.component';

/**
 * Paket B (Nachtrag): die Übersicht „Verwendet“ — Werkzeuge, UI-Module, Kestra-Flows und Seiten
 * eines Ablaufs, je Eintrag die Schritte, die ihn nutzen, als Knöpfe zum Schritt.
 */
const ABLAUF = { schritte: [
  { id: 'frage', typ: 'modul', modul: 'ui_entscheidung' },
  { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
  { id: 'ki', typ: 'agent', agent: { werkzeuge: ['search_wlo_content'] } },
  { id: 'schreiben', typ: 'auftrag', flow: 'wlo/node-metadata-write', repo_schreibt: true },
  { id: 'ende', typ: 'ende' },
] };

function mount(ablauf: unknown, sprache = 'de', module: ReadonlyMap<string, string> | null = null) {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(AblaufVerwendetComponent);
  fixture.componentRef.setInput('verwendet', verwendetAus(ablauf, module));
  fixture.componentRef.setInput('idBasis', 't');
  fixture.detectChanges();
  const gewaehlt: number[] = [];
  fixture.componentInstance.waehlen.subscribe((nr) => gewaehlt.push(nr));
  return { el: fixture.nativeElement as HTMLElement, gewaehlt };
}

const gruppen = (el: HTMLElement): string[] =>
  [...el.querySelectorAll('.av-art')].map((d) => d.textContent!.replace(/\s+/g, ' ').trim());

describe('AblaufVerwendetComponent', () => {
  it('drei Gruppen mit Zähler, in fester Reihenfolge; eine benannte Gruppe', () => {
    const { el } = mount(ABLAUF);
    expect(gruppen(el)).toEqual(['Werkzeuge (1)', 'UI-Module (1)', 'Kestra-Flows (1)']);
    const rahmen = el.querySelector('[role="group"]')!;
    const titel = el.querySelector('#' + rahmen.getAttribute('aria-labelledby'))!;
    expect(titel.textContent?.trim()).toBe('Verwendet');
  });

  it('je Eintrag der Name, die Zahl der Schritte und je Schritt ein Knopf dorthin', () => {
    const { el, gewaehlt } = mount(ABLAUF);
    const werkzeug = el.querySelector('.av-eintrag')!;
    expect(werkzeug.querySelector('.av-name')?.textContent).toBe('search_wlo_content');
    expect(werkzeug.textContent).toContain('2 Schritte');
    const knoepfe = [...werkzeug.querySelectorAll<HTMLButtonElement>('button')];
    expect(knoepfe.map((k) => k.textContent?.trim())).toEqual(['suche', 'ki']);
    expect(knoepfe.map((k) => k.getAttribute('aria-label'))).toEqual(['Zum Schritt suche', 'Zum Schritt ki']);
    expect(knoepfe.every((k) => k.type === 'button')).toBe(true);
    knoepfe[1].click();
    expect(gewaehlt).toEqual([2]);
    expect(el.querySelectorAll('.av-eintrag')[1].textContent).toContain('1 Schritt:');
  });

  it('ein Flow, der ins Repository schreibt, sagt es als Text (nicht nur mit einem Zeichen)', () => {
    const { el } = mount(ABLAUF);
    const flow = [...el.querySelectorAll('.av-eintrag')].find((e) => e.textContent?.includes('node-metadata-write'))!;
    expect(flow.querySelector('.av-schreibt')?.textContent).toContain('schreibt ins Repository');
    expect(el.querySelectorAll('.av-schreibt').length).toBe(1);
  });

  it('jede Gruppe trägt die Marke ihrer Sorte — dieselbe wie im Ablaufbild', () => {
    const { el } = mount(ABLAUF);
    const marken = [...el.querySelectorAll('.av-art svg')];
    expect(marken.length).toBe(3);
    expect(marken.every((m) => m.getAttribute('aria-hidden') === 'true')).toBe(true);
    expect(new Set(marken.map((m) => m.querySelector('path')?.getAttribute('d'))).size).toBe(3);
  });

  it('Seiten: die Zahl, die Rechner und ein Knopf zur ersten Seite', () => {
    const { el, gewaehlt } = mount({ schritte: [
      { id: 'start', typ: 'nachricht' },
      { id: 'home', typ: 'seite', url: 'https://wp-test.wirlernenonline.de/home/' },
      { id: 'mit', typ: 'seite', url: 'https://wp-test.wirlernenonline.de/mitmachen/' },
    ] });
    expect(gruppen(el)).toEqual(['Seiten']);
    const seiten = el.querySelector('.av-seiten')!;
    expect(seiten.textContent?.replace(/\s+/g, ' ')).toContain('2 Seiten · wp-test.wirlernenonline.de');
    const knopf = seiten.querySelector('button')!;
    expect(knopf.getAttribute('aria-label')).toBe('Zum Schritt home');
    knopf.click();
    expect(gewaehlt).toEqual([1]);
  });

  it('leere Gruppen fehlen; ein Ablauf, der nichts einsetzt, zeigt nichts', () => {
    expect(gruppen(mount({ schritte: [{ id: 'f', typ: 'modul', modul: 'ui_x' }] }).el)).toEqual(['UI-Module (1)']);
    const leer = mount({ schritte: [{ id: 'a', typ: 'nachricht' }, { id: 'e', typ: 'ende' }] }).el;
    expect(leer.textContent?.trim()).toBe('');
    expect(leer.querySelector('[role="group"]')).toBeNull();
  });

  it('auf Englisch', () => {
    const { el } = mount(ABLAUF, 'en');
    expect(gruppen(el)).toEqual(['Tools (1)', 'UI modules (1)', 'Kestra flows (1)']);
    expect(el.textContent).toContain('writes to the repository');
    expect(el.querySelector('.av-eintrag button')?.getAttribute('aria-label')).toBe('Go to step suche');
  });
});

describe('AblaufVerwendetComponent — Review Studio', () => {
  it('Befund 6: ein UI-Modul steht mit seinem Titel da, der Name klein dahinter', () => {
    const { el } = mount(ABLAUF, 'de', new Map([['ui_entscheidung', 'Entscheidung']]));
    const modul = [...el.querySelectorAll('.av-eintrag')].find((e) => e.textContent?.includes('ui_entscheidung'))!;
    expect(modul.querySelector('.av-klar')?.textContent?.trim()).toBe('Entscheidung');
    expect(modul.querySelector('.av-name')?.textContent?.trim()).toBe('ui_entscheidung');
    // ohne Titel bleibt der Name allein
    const werkzeug = el.querySelector('.av-eintrag')!;
    expect(werkzeug.querySelector('.av-klar')).toBeNull();
  });

  it('Befund 10: bis fünf Schritte stehen ihre Knöpfe offen da; darüber hinter einem Aufklapper', () => {
    const viele = { schritte: Array.from({ length: 7 }, (_, i) => ({ id: `s${i}`, typ: 'werkzeug', werkzeug: 'suche' })) };
    const { el, gewaehlt } = mount(viele);
    const eintrag = el.querySelector('.av-eintrag')!;
    const klappe = eintrag.querySelector('details.av-mehr')!;
    expect((klappe as HTMLDetailsElement).open).toBe(false);
    expect(klappe.querySelector('summary')?.textContent?.trim()).toBe('7 Schritte zeigen');
    // die Knöpfe stehen IN der Klappe — zugeklappt sind sie kein Tab-Stopp
    expect(eintrag.querySelectorAll('button').length).toBe(7);
    expect([...eintrag.querySelectorAll('button')].every((b) => klappe.contains(b))).toBe(true);
    eintrag.querySelectorAll<HTMLButtonElement>('button')[6].click();
    expect(gewaehlt).toEqual([6]);
    // fünf Schritte: wie bisher offen
    const fuenf = mount({ schritte: viele.schritte.slice(0, 5) }).el.querySelector('.av-eintrag')!;
    expect(fuenf.querySelector('details')).toBeNull();
    expect(fuenf.querySelectorAll('button').length).toBe(5);
  });
});
