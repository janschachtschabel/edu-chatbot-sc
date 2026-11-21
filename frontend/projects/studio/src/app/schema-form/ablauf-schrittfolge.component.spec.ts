// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { schrittFolge } from './ablauf-folge';
import { AblaufSchrittfolgeComponent } from './ablauf-schrittfolge.component';

/**
 * AS-2c: ein Modul-Schritt verweist auf die Seite seines Moduls — im Studio mit Router als Link,
 * ohne Router als Text. Ohne Formular (keine Listenwahl) fehlt „Zum Schritt“.
 */
const ABLAUF = { schritte: [
  { id: 'frage', typ: 'modul', modul: 'ui_entscheidung' },
  { id: 'ende', typ: 'ende' },
] };

function mount(mitRouter: boolean): HTMLElement {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({ providers: [
    provideZonelessChangeDetection(), ...(mitRouter ? [provideRouter([])] : [])] });
  const fixture = TestBed.createComponent(AblaufSchrittfolgeComponent);
  fixture.componentRef.setInput('folge', schrittFolge(ABLAUF));
  fixture.componentRef.setInput('pfad', []);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('AblaufSchrittfolgeComponent (AS-2c)', () => {
  it('mit Router: der Modul-Schritt verweist auf die Seite des Moduls', () => {
    const el = mount(true);
    const links = el.querySelectorAll<HTMLAnchorElement>('a.ap-modul');
    expect(links.length).toBe(1);
    expect(links[0].getAttribute('href')).toBe('/ui-module?modul=ui_entscheidung');
    expect(links[0].textContent).toContain('ui_entscheidung');
    expect(el.querySelector('.ap-zum')).toBeNull();
  });

  it('ohne Router: der Name steht als Text da', () => {
    const el = mount(false);
    expect(el.querySelector('a.ap-modul')).toBeNull();
    expect(el.querySelector('span.ap-modul')?.textContent).toContain('ui_entscheidung');
  });
});

describe('AblaufSchrittfolgeComponent — Paket B (Plan 2026-11-20)', () => {
  function zeilen(ablauf: unknown): { el: HTMLElement; texte: (string | null)[][] } {
    TestBed.resetTestingModule();
    sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
    TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
    const fixture = TestBed.createComponent(AblaufSchrittfolgeComponent);
    fixture.componentRef.setInput('folge', schrittFolge(ablauf));
    fixture.componentRef.setInput('pfad', []);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    // Kennung, Art, Anhang — einzeln gelesen: zwischen den Elementen steht kein Leerzeichen im DOM
    const teil = (s: Element, was: string): string | null => s.querySelector(was)?.textContent?.trim() ?? null;
    return { el, texte: [...el.querySelectorAll('.ap-schritt')].map(
      (s) => [teil(s, 'code'), teil(s, '.ap-typ'), teil(s, '.ap-modul')]) };
  }

  it('die Textliste nennt auch Werkzeug, Flow, die Werkzeuge der KI und die Zielseite', () => {
    const { texte } = zeilen({ schritte: [
      { id: 'w', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
      { id: 'a', typ: 'auftrag', flow: 'wlo/node-metadata-write', repo_schreibt: true },
      { id: 'k', typ: 'agent', agent: { werkzeuge: ['x', 'y'] } },
      { id: 's', typ: 'seite', url: 'https://wirlernenonline.de/mitmachen/' },
      { id: 'n', typ: 'nachricht' },
    ] });
    expect(texte).toEqual([
      ['w', 'Werkzeug', 'search_wlo_content'],
      ['a', 'Auftrag (b-api)', 'wlo/node-metadata-write, schreibt ins Repository'],
      ['k', 'KI-Abschnitt', 'KI: 2 Werkzeuge (x, y)'],
      ['s', 'Seite (Führung)', 'https://wirlernenonline.de/mitmachen/'],
      ['n', 'Nachricht', null],
    ]);
  });

  it('zeichnet das Bild nicht mehr selbst — es steht oben im Abschnitt „Schritte“ — und sagt, wo', () => {
    const { el } = zeilen({ schritte: [
      ...Array.from({ length: 13 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht' }))] });
    expect(el.querySelector('studio-ablauf-bild')).toBeNull();
    expect(el.querySelector('details')).toBeNull();
    expect(el.querySelectorAll('.ap-folge > li').length).toBe(13);
    expect(el.textContent).toContain('Das Ablaufbild steht oben im Abschnitt „Schritte“');
  });
});

describe('AblaufSchrittfolgeComponent — wenn_wert (Review AS-3c, Befund 5)', () => {
  it.each([
    ['de', 'teil.zahlen.n ist größer als „10“'],
    ['en', 'teil.zahlen.n is greater than “10”'],   // Review PR #51, S4: auch die Zeichen der Sprache
  ])('zeigt den Vergleich übersetzt, den Wert in Anführungszeichen (%s)', (sprache, erwartet) => {
    TestBed.resetTestingModule();
    sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
    TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
    const fixture = TestBed.createComponent(AblaufSchrittfolgeComponent);
    fixture.componentRef.setInput('folge', schrittFolge({ schritte: [
      { id: 'v', typ: 'verzweigung', weiter: [
        { wenn_wert: { quelle: 'teil.zahlen.n', vergleich: 'groesser', wert: '10' }, dann: 'e' }, { sonst: 'e' }] },
      { id: 'e', typ: 'ende' }] }));
    fixture.componentRef.setInput('pfad', []);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(erwartet);
  });
});
