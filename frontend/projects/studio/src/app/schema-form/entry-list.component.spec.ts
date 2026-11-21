// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { EntryListComponent, filterEntries, type ListEntry } from './entry-list.component';

/**
 * Paket F, Listenlayout (Plan 2026-11-20): ein Eintrag mit Fließzeilen (`zeilen`) — die Abläufe mit
 * „Startet durch: …“ und „Verwendet: …“ — zeigt sie als Sätze in der Schrift der Oberfläche, je Zeile
 * höchstens zweizeilig mit dem ganzen Text im Tooltip; das Warnzeichen steht neben dem Etikett.
 * Einträge ohne Fließzeilen (Muster, Schritte) bleiben, wie sie waren.
 */
const START = 'Startet durch: Knopf · Tour-Chip (ersetzt die eingebaute Tour) · getippt (12 Wendungen, z. B. „zeig mir die Seite“)';
const VERWENDET = 'Verwendet: 1 Kestra-Flow (schreibt ins Repository) · 3 Werkzeuge';

function mount(entries: readonly ListEntry[], current: string | number | null = null): HTMLElement {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(EntryListComponent);
  fixture.componentRef.setInput('entries', entries);
  fixture.componentRef.setInput('current', current);
  fixture.componentRef.setInput('countText', `${entries.length} Einträge`);
  fixture.componentRef.setInput('label', 'Abläufe');
  fixture.componentRef.setInput('baseId', 'test');
  fixture.componentRef.setInput('emptyText', 'leer');
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('EntryListComponent — Einträge mit Fließzeilen (Paket F)', () => {
  const ABLAUF: ListEntry = {
    id: '06-ablaeufe/fuehrung', title: 'Führung', badge: 'an', note: 'fuehrung', problem: true,
    zeilen: [START, VERWENDET],
  };

  it('zeigt jede Zeile als eigenen Satz, mit dem ganzen Text im Tooltip', () => {
    const el = mount([ABLAUF]);
    const zeilen = [...el.querySelectorAll<HTMLElement>('.ol-entry .ol-zeile')];
    expect(zeilen.map((z) => z.textContent?.trim())).toEqual([START, VERWENDET]);
    expect(zeilen.map((z) => z.getAttribute('title'))).toEqual([START, VERWENDET]);
    // die Kennung bleibt der kurze Zusatz in Schreibmaschinenschrift — die Sätze stehen nicht darin
    expect(el.querySelector('.ol-note')?.textContent?.trim()).toBe('fuehrung');
  });

  it('der Eintrag sagt, dass er Fließzeilen trägt — daran hängt das Layout (Warnzeichen am Etikett)', () => {
    const el = mount([ABLAUF, { id: 'm', title: 'Muster', note: 'M06', problem: true }]);
    const [ablauf, muster] = [...el.querySelectorAll<HTMLElement>('.ol-entry')];
    expect(ablauf.classList.contains('ol-entry--prosa')).toBe(true);
    expect(muster.classList.contains('ol-entry--prosa')).toBe(false);
    // das Warnzeichen bleibt Zeichen UND Text für Screenreader
    expect(ablauf.querySelector('.ol-problem')?.getAttribute('aria-hidden')).toBe('true');
    expect(ablauf.querySelector('.sr')?.textContent?.trim()).toBe('enthält einen Fehler');
    expect(muster.querySelector('.ol-zeile')).toBeNull();
  });

  it('Review Studio, Befund 11: am gewählten Eintrag stehen die Sätze ganz da — ohne Tooltip als einzigen Weg', () => {
    const el = mount([ABLAUF, { id: 'x', title: 'Anderer', zeilen: [START] }], '06-ablaeufe/fuehrung');
    const [gewaehlt, anderer] = [...el.querySelectorAll<HTMLElement>('.ol-entry')];
    const zeilen = [...gewaehlt.querySelectorAll<HTMLElement>('.ol-zeile')];
    // ungekürzt (die Klasse hebt die Zwei-Zeilen-Grenze auf) — ein Tooltip mit demselben Text wäre doppelt
    expect(zeilen.every((z) => z.classList.contains('ol-zeile--ganz'))).toBe(true);
    expect(zeilen.map((z) => z.getAttribute('title'))).toEqual([null, null]);
    // die anderen bleiben kurz: höchstens zwei Zeilen, ganz im Tooltip (und mit dem Fokus, per CSS)
    const kurz = anderer.querySelector<HTMLElement>('.ol-zeile')!;
    expect(kurz.classList.contains('ol-zeile--ganz')).toBe(false);
    expect(kurz.getAttribute('title')).toBe(START);
  });

  it('leere Zeilen stehen nicht da; ohne Zeilen bleibt der Eintrag gewöhnlich', () => {
    const el = mount([{ id: 'a', title: 'A', zeilen: ['Startet durch: Knopf', ''] }, { id: 'b', title: 'B', zeilen: [] }]);
    const [a, b] = [...el.querySelectorAll<HTMLElement>('.ol-entry')];
    expect(a.querySelectorAll('.ol-zeile')).toHaveLength(1);
    expect(b.classList.contains('ol-entry--prosa')).toBe(false);
  });

  it('die Suche trifft auch die Fließzeilen', () => {
    const liste = [ABLAUF, { id: 'x', title: 'Anderer', zeilen: ['Startet durch: Gastseite'] }];
    expect(filterEntries(liste, 'kestra-flow').map((e) => e.id)).toEqual(['06-ablaeufe/fuehrung']);
    expect(filterEntries(liste, 'gastseite').map((e) => e.id)).toEqual(['x']);
  });
});
