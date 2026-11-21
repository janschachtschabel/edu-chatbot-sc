// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { By } from '@angular/platform-browser';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AblaufBildComponent } from './ablauf-bild.component';
import { AblaufUebersichtComponent } from './ablauf-uebersicht.component';

/**
 * Paket B (Plan 2026-11-20): die Prozessansicht über der Liste der Schritte — „Verwendet“, das
 * Ablaufbild in einer rollbaren Fläche (immer sichtbar, auch bei 40 Schritten), eine kurze Legende
 * und ein Knopf, der das Bild für die Tastatur überspringt.
 */
function mount(ablauf: unknown, aktuell: number | string | null = null) {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(AblaufUebersichtComponent);
  fixture.componentRef.setInput('ablauf', ablauf);
  fixture.componentRef.setInput('aktuell', aktuell);
  fixture.componentRef.setInput('idBasis', 't-bild');
  fixture.detectChanges();
  const gewaehlt: number[] = [];
  fixture.componentInstance.waehlen.subscribe((nr) => gewaehlt.push(nr));
  return { fixture, el: fixture.nativeElement as HTMLElement, gewaehlt };
}

const VIELE = { schritte: [
  ...Array.from({ length: 38 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht' })),
  { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content', bei_fehler: 's0' },
  { id: 'ende', typ: 'ende' },
] };

describe('AblaufUebersichtComponent', () => {
  it('40 Schritte: das Bild steht offen da, in einer rollbaren Fläche — kein Aufklapper', () => {
    const { el } = mount(VIELE);
    expect(el.querySelectorAll('button.ab-kasten').length).toBe(40);
    expect(el.querySelector('details')).toBeNull();
    const flaeche = el.querySelector('.ab-flaeche')!;
    expect(flaeche.querySelector('studio-ablauf-bild')).not.toBeNull();
  });

  it('eine benannte Gruppe „Ablaufbild“ mit Bedienhinweis', () => {
    const { el } = mount(VIELE);
    const rahmen = el.querySelector('.ab-rahmen')!;
    expect(rahmen.getAttribute('role')).toBe('group');
    expect(el.querySelector('#' + rahmen.getAttribute('aria-labelledby'))?.textContent?.trim()).toBe('Ablaufbild');
    expect(rahmen.textContent).toContain('öffnet den Schritt');
  });

  it('die Legende nennt nur, was in diesem Ablauf vorkommt', () => {
    const { el } = mount(VIELE);
    const legende = el.querySelector('.ab-legende')!;
    expect(legende.getAttribute('aria-label')).toBe('Legende');
    const texte = [...legende.querySelectorAll('li')].map((li) => li.textContent!.replace(/\s+/g, ' ').trim());
    expect(texte).toEqual(['Werkzeug', 'gestrichelt: bei Fehler', 'gepunktet: führt zum gewählten Schritt']);
    // ohne Anhang und ohne „bei Fehler“: keine Legende
    expect(mount({ schritte: [{ id: 'a', typ: 'nachricht' }] }).el.querySelector('.ab-legende')).toBeNull();
  });

  it('reicht die Wahl aus Bild und „Verwendet“ weiter und markiert den geöffneten Schritt', () => {
    const { el, gewaehlt } = mount(VIELE, 38);
    el.querySelectorAll<HTMLButtonElement>('button.ab-kasten')[5].click();
    el.querySelector<HTMLButtonElement>('studio-ablauf-verwendet button')!.click();
    expect(gewaehlt).toEqual([5, 38]);
    expect(el.querySelector('button.ab-kasten[aria-current="true"] .ab-id')?.textContent?.trim()).toBe('suche');
  });

  it('eine Wahl, die keine Stelle ist (Schlüssel einer Map), markiert nichts', () => {
    const { el } = mount(VIELE, 'schluessel');
    expect(el.querySelector('button.ab-kasten[aria-current="true"]')).toBeNull();
  });

  it('Befund 10: „Übersicht überspringen“ steht VOR „Verwendet“ und setzt den Fokus hinter das Bild', () => {
    const { el } = mount(VIELE);
    document.body.appendChild(el);
    try {
      const knopf = [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Übersicht überspringen')!;
      // vor jedem Knopf von „Verwendet“ — dort steht je Verwendung ein Knopf
      expect(el.querySelector('button')).toBe(knopf);
      const verwendet = el.querySelector('studio-ablauf-verwendet')!;
      expect(knopf.compareDocumentPosition(verwendet) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      knopf.click();
      const ende = document.activeElement as HTMLElement;
      expect(ende.classList.contains('ab-ende')).toBe(true);
      expect(ende.textContent?.trim()).toBe('Ende der Übersicht');
      // hinter allen Kästen
      const letzter = [...el.querySelectorAll('button.ab-kasten')].at(-1)!;
      expect(letzter.compareDocumentPosition(ende) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    } finally {
      el.remove();
    }
  });

  it('Bild-Nachtrag: gezeichnet sind die Wege des gewählten Schritts — „Alle Wege zeigen“ holt alle zurück', async () => {
    const ablauf = { schritte: [
      { id: 'a', typ: 'nachricht', weiter: 'c' }, { id: 'b', typ: 'nachricht', weiter: 'd' },
      { id: 'c', typ: 'nachricht' }, { id: 'd', typ: 'ende' }] };
    const { fixture, el } = mount(ablauf);
    const gruppe = el.querySelector('.ab-wege')!;
    expect(gruppe.getAttribute('role')).toBe('group');
    expect(gruppe.getAttribute('aria-label')).toBe('Wege im Bild');
    const knoepfe = [...gruppe.querySelectorAll('button')];
    const stand = () => knoepfe.map((k) => [k.textContent?.trim(), k.getAttribute('aria-pressed')]);
    expect(stand()).toEqual([['Nur Wege des gewählten Schritts', 'true'], ['Alle Wege zeigen', 'false']]);
    expect(el.querySelectorAll('path.ab-bogen').length).toBe(0);
    knoepfe[1].click();
    await fixture.whenStable();
    expect(stand()).toEqual([['Nur Wege des gewählten Schritts', 'false'], ['Alle Wege zeigen', 'true']]);
    expect(el.querySelectorAll('path.ab-bogen').length).toBe(2);
    knoepfe[0].click();
    await fixture.whenStable();
    expect(el.querySelectorAll('path.ab-bogen').length).toBe(0);
  });

  it('ohne Sprünge gibt es nichts umzuschalten', () => {
    const { el } = mount({ schritte: [{ id: 'a', typ: 'nachricht' }, { id: 'b', typ: 'ende' }] });
    expect(el.querySelector('.ab-wege')).toBeNull();
  });

  it('Befund 22: die Legende erklärt „✎“ und „⚠“ — wo sie im Bild vorkommen', () => {
    const { el } = mount({ schritte: [
      { id: 'a', typ: 'auftrag', flow: 'wlo/schreiben', repo_schreibt: true, weiter: 'fehlt' },
      { id: 'e', typ: 'ende' }] });
    const texte = [...el.querySelectorAll('.ab-legende li')].map((li) => li.textContent!.replace(/\s+/g, ' ').trim());
    expect(texte).toContain('✎ schreibt ins Repository');
    expect(texte).toContain('⚠ dieses Ziel gibt es nicht');
    // ohne beides stehen sie nicht da
    const ohne = [...mount(VIELE).el.querySelectorAll('.ab-legende li')].map((li) => li.textContent!);
    expect(ohne.some((t) => t.includes('✎') || t.includes('⚠'))).toBe(false);
  });

  it('Befund 12: eine Änderung, die keinen Weg berührt, rechnet das Bild nicht neu', async () => {
    const schritte = [
      { id: 'a', typ: 'nachricht', text: { de: 'Hallo' }, hinweis: { de: 'x' } }, { id: 'b', typ: 'ende' }];
    const { fixture, el } = mount({ schritte });
    const bild = fixture.debugElement.query(By.directive(AblaufBildComponent)).componentInstance as AblaufBildComponent;
    const vorher = bild.folge();
    // ein Tastendruck in einem Feld, das im Bild nicht vorkommt: ein neues Dokument, dieselben Wege
    fixture.componentRef.setInput('ablauf', { schritte: [{ ...schritte[0], hinweis: { de: 'xy' } }, schritte[1]] });
    await fixture.whenStable();
    expect(bild.folge()).toBe(vorher);
    // ändert sich, was das Bild zeigt, folgt es
    fixture.componentRef.setInput('ablauf', { schritte: [{ ...schritte[0], text: { de: 'Hallo du' } }, schritte[1]] });
    await fixture.whenStable();
    expect(bild.folge()).not.toBe(vorher);
    expect(el.querySelector('.ab-haupt')?.textContent?.trim()).toBe('Hallo du');
  });

  it('ohne Schritte steht nichts da', () => {
    expect(mount({ schritte: [] }).el.textContent?.trim()).toBe('');
    expect(mount(null).el.textContent?.trim()).toBe('');
  });
});
