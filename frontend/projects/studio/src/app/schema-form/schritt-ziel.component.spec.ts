// @vitest-environment jsdom
import { provideZonelessChangeDetection, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { FORM_DOKUMENT } from './form-dokument';
import { SchrittZielComponent } from './schritt-ziel.component';

/** AS-3a: das Ziel einer Schnellantwort — eine Auswahl der Schritte desselben Ablaufs. */
const DOK = { id: 'a', schritte: [
  { id: 'frage', typ: 'nachricht', optionen: [{ id: 'x', label: { de: 'X' }, ziel: '' }] },
  { id: 'ende', typ: 'ende' },
] };

function mount(value: unknown, mehr: { pfad?: (string | number)[]; leerErlaubt?: boolean } = {}) {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({ providers: [
    provideZonelessChangeDetection(), { provide: FORM_DOKUMENT, useValue: signal(DOK) }] });
  const fixture = TestBed.createComponent(SchrittZielComponent);
  const werte: unknown[] = [];
  fixture.componentInstance.valueChange.subscribe((v) => werte.push(v));
  fixture.componentRef.setInput('controlId', 'sf-z');
  fixture.componentRef.setInput('value', value);
  fixture.componentRef.setInput('pfad', mehr.pfad ?? ['schritte', 0, 'optionen', 0, 'ziel']);
  if (mehr.leerErlaubt !== undefined) fixture.componentRef.setInput('leerErlaubt', mehr.leerErlaubt);
  fixture.detectChanges();
  return { el: fixture.nativeElement as HTMLElement, werte };
}

const optionen = (el: HTMLElement) =>
  [...el.querySelectorAll<HTMLOptionElement>('option')].map((o) => [o.value, o.textContent?.trim()]);

describe('SchrittZielComponent (AS-3a)', () => {
  it('bietet die Schritte an, den eigenen als „dieser Schritt“', () => {
    const { el, werte } = mount('');
    expect(optionen(el).map(([v]) => v)).toEqual(['', 'frage', 'ende']);
    expect(optionen(el)[1][1]).toContain('dieser Schritt');
    const sel = el.querySelector('select')!;
    sel.value = 'ende';
    sel.dispatchEvent(new Event('change'));
    expect(werte).toEqual(['ende']);
  });

  it('ein unbekanntes Ziel bleibt sichtbar und ist markiert', () => {
    const { el } = mount('weg');
    expect(optionen(el)[0]).toEqual(['weg', 'weg (unbekannt)']);
    expect(el.querySelector('select')!.getAttribute('aria-invalid')).toBe('true');
  });
});

describe('SchrittZielComponent — optionale Ziele und Testfälle (Paket C)', () => {
  it('ein Pflicht-Ziel mit Wert bietet keine leere Option an (wie bisher)', () => {
    expect(optionen(mount('ende').el).map(([v]) => v)).toEqual(['frage', 'ende']);
  });

  it('ein optionales Ziel („Bei Fehler“) lässt sich leeren — geschrieben wird null, kein leerer Text', () => {
    const { el, werte } = mount('ende', { pfad: ['schritte', 0, 'bei_fehler'], leerErlaubt: true });
    expect(optionen(el)).toEqual([['', '— keiner —'], ['frage', 'frage (dieser Schritt)'], ['ende', 'ende (Ende)']]);
    const sel = el.querySelector('select')!;
    expect(sel.value).toBe('ende');
    sel.value = '';
    sel.dispatchEvent(new Event('change'));
    sel.value = 'frage';
    sel.dispatchEvent(new Event('change'));
    expect(werte).toEqual([null, 'frage']);
  });

  it('ein optionales Ziel ohne Wert zeigt „— keiner —“, ein unbekanntes bleibt markiert', () => {
    expect(optionen(mount(null, { leerErlaubt: true }).el)[0]).toEqual(['', '— keiner —']);
    const { el } = mount('weg', { leerErlaubt: true });
    expect(optionen(el).slice(0, 2)).toEqual([['', '— keiner —'], ['weg', 'weg (unbekannt)']]);
    expect(el.querySelector('select')!.value).toBe('weg');
  });

  it('in einem Testfall (ohne „schritte“ im Pfad) stehen die Schritte des Ablaufs zur Wahl', () => {
    const bei = mount('', { pfad: ['tests', 0, 'eingaben', 1, 'bei'] });
    expect(optionen(bei.el)).toEqual([['', '— Ziel wählen —'], ['frage', 'frage (Nachricht)'], ['ende', 'ende (Ende)']]);
    const ab = mount('ende', { pfad: ['tests', 0, 'ab'], leerErlaubt: true });
    expect(optionen(ab.el).map(([v]) => v)).toEqual(['', 'frage', 'ende']);
    expect(ab.el.querySelector('select')!.getAttribute('aria-invalid')).toBeNull();
  });
});
