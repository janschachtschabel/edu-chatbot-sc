// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AblaufBildComponent } from './ablauf-bild.component';

import { schrittFolge } from './ablauf-folge';
import { bildAus, KASTEN_H } from './ablauf-bild';
import { markePfad, symbolPfad } from './ablauf-symbole';

/**
 * AS-2b: das Ablaufbild — je Schritt ein Kasten untereinander, der reguläre Weg zum nächsten als
 * gerade Linie, Sprünge, Regeln und „bei Fehler“ als Bögen rechts daneben (je Bogen eine eigene
 * Spur, damit sie sich nicht überdecken). Ein unbekanntes Ziel hat keinen Bogen, sein Kasten ist
 * markiert.
 *
 * Paket B (Plan 2026-11-20): der Kasten ist ein Knopf und zeigt Kennung, Art (Text und Zeichen) und
 * was am Schritt hängt; der geöffnete Schritt ist markiert; es gibt keine Schwelle mehr, ab der das
 * Bild zugeklappt wäre.
 */
const ABLAUF = { schritte: [
  { id: 'frage', typ: 'modul', bei_fehler: 'ende' },
  { id: 'wohin', typ: 'verzweigung', weiter: [{ wenn_gewaehlt: 'a', dann: 'ende' }, { sonst: 'frage' }] },
  { id: 'mitte', typ: 'nachricht', weiter: 'gibtsnicht' },
  { id: 'ende', typ: 'ende' },
] };

describe('bildAus (AS-2b)', () => {
  const bild = bildAus(schrittFolge(ABLAUF));

  it('ein Kasten je Schritt, untereinander', () => {
    expect(bild.kaesten.map((k) => k.id)).toEqual(['frage', 'wohin', 'mitte', 'ende']);
    const ys = bild.kaesten.map((k) => k.y);
    expect([...ys].sort((a, b) => a - b)).toEqual(ys);
    expect(bild.kaesten[2].unbekannt).toBe(true);
    expect(bild.kaesten[0].unbekannt).toBe(false);
  });

  it('der Weg zum nächsten ist gerade, Sprünge sind Bögen auf eigenen Spuren', () => {
    const gerade = bild.linien.filter((l) => l.gerade);
    // frage → wohin (regulär)
    expect(gerade.map((l) => [l.von, l.nach])).toEqual([[0, 1]]);
    const boegen = bild.linien.filter((l) => !l.gerade);
    expect(boegen.map((l) => [l.von, l.nach, l.art])).toEqual([
      [0, 3, 'fehler'], [1, 3, 'regel'], [1, 0, 'regel']]);
    expect(new Set(boegen.map((l) => l.spur)).size).toBe(boegen.length);
    expect(boegen.find((l) => l.art === 'regel' && l.nach === 0)!.bedingung).toBe('sonst');
    const wahl = boegen.find((l) => l.art === 'regel' && l.nach === 3)!;
    expect([wahl.bedingung, wahl.beschriftung]).toEqual(['gewaehlt', 'a']);
  });

  it('die Fläche reicht für alle Spuren und Kästen', () => {
    expect(bild.breite).toBeGreaterThan(bild.kaesten[0].breite);
    expect(bild.hoehe).toBeGreaterThan(bild.kaesten[3].y);
    expect(bildAus([]).kaesten).toEqual([]);
  });
});

describe('bildAus — Paket B: was am Schritt hängt, auch bei vielen Schritten', () => {
  it('der Kasten trägt Art und Anhang und ist hoch genug für zwei Zeilen', () => {
    const bild = bildAus(schrittFolge({ schritte: [
      { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
      { id: 'ki', typ: 'agent', agent: { werkzeuge: ['a', 'b'] } },
      { id: 'text', typ: 'nachricht' },
    ] }));
    expect(bild.kaesten.map((k) => [k.typ, k.anhang?.art ?? null, k.anhang?.name ?? null])).toEqual([
      ['werkzeug', 'werkzeug', 'search_wlo_content'], ['agent', 'ki', ''], ['nachricht', null, null]]);
    expect(KASTEN_H).toBeGreaterThanOrEqual(44);
    // Kästen überdecken sich nicht
    expect(bild.kaesten[1].y).toBeGreaterThanOrEqual(bild.kaesten[0].y + KASTEN_H);
  });

  it('Bögen, die sich in der Höhe nicht berühren, teilen sich eine Spur — das Bild bleibt schmal', () => {
    const schritte = [
      { id: 'a', typ: 'nachricht', weiter: 'c' }, { id: 'b', typ: 'nachricht' }, { id: 'c', typ: 'nachricht' },
      { id: 'd', typ: 'nachricht', weiter: 'f' }, { id: 'e', typ: 'nachricht' }, { id: 'f', typ: 'ende' },
    ];
    const bild = bildAus(schrittFolge({ schritte }));
    const boegen = bild.linien.filter((l) => !l.gerade);
    expect(boegen.map((l) => [l.von, l.nach, l.spur])).toEqual([[0, 2, 0], [3, 5, 0]]);
    // ein Bogen, der am selben Kasten ansetzt, an dem ein anderer endet, bekommt seine eigene Spur
    const kette = bildAus(schrittFolge({ schritte: [
      { id: 'a', typ: 'nachricht', weiter: 'c' }, { id: 'b', typ: 'nachricht' },
      { id: 'c', typ: 'nachricht', weiter: 'e' }, { id: 'd', typ: 'nachricht' }, { id: 'e', typ: 'ende' }] }));
    expect(kette.linien.filter((l) => !l.gerade).map((l) => l.spur)).toEqual([0, 1]);
    expect(bild.breite).toBeLessThan(kette.breite);
  });

  it('40 Schritte: 40 Kästen, die Fläche wächst mit', () => {
    const schritte = Array.from({ length: 40 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht' }));
    const bild = bildAus(schrittFolge({ schritte }));
    expect(bild.kaesten.length).toBe(40);
    expect(bild.hoehe).toBeGreaterThanOrEqual(bild.kaesten[39].y + KASTEN_H);
  });
});

describe('Symbole des Ablaufbilds (Paket B)', () => {
  const ARTEN = ['nachricht', 'modul', 'werkzeug', 'verzweigung', 'agent', 'auftrag', 'seite', 'ende'];

  it('jede Art hat ihr eigenes Zeichen — die Form unterscheidet, nicht die Farbe', () => {
    const pfade = ARTEN.map(symbolPfad);
    expect(new Set(pfade).size).toBe(ARTEN.length);
    expect(pfade.every((p) => p.startsWith('M'))).toBe(true);
    // eine unbekannte oder fehlende Art bekommt ein neutrales Zeichen, keins der acht
    expect(pfade).not.toContain(symbolPfad(''));
    expect(symbolPfad('gibtsnicht')).toBe(symbolPfad(''));
  });

  it('die Marke eines Anhangs ist das Zeichen seiner Art von Schritt', () => {
    expect(markePfad('werkzeug')).toBe(symbolPfad('werkzeug'));
    expect(markePfad('ki')).toBe(symbolPfad('werkzeug'));
    expect(markePfad('modul')).toBe(symbolPfad('modul'));
    expect(markePfad('flow')).toBe(symbolPfad('auftrag'));
    expect(markePfad('seite')).toBe(symbolPfad('seite'));
  });
});

function bildMount(ablauf: unknown, aktuell: number | null = null, sprache = 'de', alleWege = false) {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(AblaufBildComponent);
  fixture.componentRef.setInput('folge', schrittFolge(ablauf));
  fixture.componentRef.setInput('aktuell', aktuell);
  fixture.componentRef.setInput('alleWege', alleWege);
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;
  const kaesten = (): HTMLButtonElement[] => [...el.querySelectorAll<HTMLButtonElement>('button.ab-kasten')];
  return { fixture, el, kaesten };
}

describe('AblaufBildComponent (AS-2b, Paket B)', () => {
  it('Kästen sind Knöpfe in einer benannten Liste; die Bögen bleiben Schmuck', () => {
    // Bild-Nachtrag: alle Bögen stehen nur mit „Alle Wege zeigen“ da
    const { el, kaesten } = bildMount(ABLAUF, null, 'de', true);
    const liste = el.querySelector('ol.ab-kaesten')!;
    expect(liste.getAttribute('aria-label')).toBe('Ablaufbild: die Schritte in ihrer Reihenfolge');
    expect(el.querySelector('[aria-hidden="true"] .ab-kasten')).toBeNull();
    expect(kaesten().length).toBe(4);
    expect(kaesten().every((k) => k.type === 'button')).toBe(true);
    const linien = el.querySelector('svg.ab-linien')!;
    expect(linien.getAttribute('aria-hidden')).toBe('true');
    expect(linien.querySelectorAll('.ab-bogen').length).toBe(3);
    expect(linien.querySelectorAll('.ab-fehler').length).toBe(1);
    expect(el.querySelector('.ab-unbekannt')).not.toBeNull();
  });

  it('wählt per Klick einen Schritt (Enter und Leertaste löst der Knopf selbst aus)', () => {
    const { fixture, kaesten } = bildMount(ABLAUF);
    const gewaehlt: number[] = [];
    fixture.componentInstance.waehlen.subscribe((nr) => gewaehlt.push(nr));
    kaesten()[3].click();
    expect(gewaehlt).toEqual([3]);
  });

  it('zeigt Kennung, Art als Text und den Anhang mit seiner Marke', () => {
    const { kaesten } = bildMount({ schritte: [
      { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
      { id: 'frage', typ: 'modul', modul: 'ui_entscheidung' },
      { id: 'auftrag', typ: 'auftrag', flow: 'wlo/node-metadata-write', repo_schreibt: true },
      { id: 'ki', typ: 'agent', agent: { werkzeuge: ['a', 'b', 'c'] } },
      { id: 'seite', typ: 'seite', url: 'https://wp-test.wirlernenonline.de/mitmachen/' },
      { id: 'ende', typ: 'ende' },
    ] });
    const zeile = (k: HTMLElement) => [
      k.querySelector('.ab-id')?.textContent?.trim(), k.querySelector('.ab-art')?.textContent?.trim(),
      k.querySelector('.ab-anhang-text')?.textContent?.trim() ?? null];
    expect(kaesten().map(zeile)).toEqual([
      ['suche', 'Werkzeug', 'search_wlo_content'],
      ['frage', 'Modul', 'ui_entscheidung'],
      ['auftrag', 'Auftrag (b-api)', 'node-metadata-write'],
      ['ki', 'KI-Abschnitt', 'KI: 3 Werkzeuge'],
      ['seite', 'Seite (Führung)', '/mitmachen/'],
      ['ende', 'Ende', null],
    ]);
    // je Kasten das Zeichen der Art; am Anhang die Marke seiner Sorte
    expect(kaesten()[0].querySelector('.ab-symbol path')?.getAttribute('d')).toBe(symbolPfad('werkzeug'));
    expect(kaesten()[3].querySelector('.ab-symbol path')?.getAttribute('d')).toBe(symbolPfad('agent'));
    expect(kaesten()[3].querySelector('.ab-marke path')?.getAttribute('d')).toBe(markePfad('ki'));
    expect(kaesten()[2].querySelector('.ab-schreibt')).not.toBeNull();
    expect(kaesten()[5].querySelector('.ab-anhang-text')).toBeNull();
  });

  it('der Name für Screenreader und der Tooltip nennen alles ungekürzt', () => {
    const { kaesten } = bildMount({ schritte: [
      { id: 'auftrag', typ: 'auftrag', flow: 'wlo/node-metadata-write', repo_schreibt: true },
      { id: 'ki', typ: 'agent', agent: { werkzeuge: ['a', 'b'] } },
      { id: 'weg', typ: 'nachricht', weiter: 'gibtsnicht' },
      { id: '', typ: '' },
    ] });
    const namen = kaesten().map((k) => k.getAttribute('aria-label'));
    expect(namen).toEqual([
      'Start, Schritt auftrag, Auftrag (b-api), wlo/node-metadata-write, schreibt ins Repository',
      'Schritt ki, KI-Abschnitt, KI: 2 Werkzeuge (a, b)',
      'Schritt weg, Nachricht, ein Ziel ist unbekannt',
      // Befund 5: der letzte Schritt ist kein Ende — der Lauf läuft dort aus
      'Schritt ohne Kennung, ohne Art, endet ohne Ende-Schritt',
    ]);
    expect(kaesten().map((k) => k.getAttribute('title'))).toEqual(namen);
  });

  it('markiert den geöffneten Schritt (aria-current) — und nur ihn', async () => {
    const { fixture, kaesten } = bildMount(ABLAUF, 1);
    expect(kaesten().map((k) => k.getAttribute('aria-current'))).toEqual([null, 'true', null, null]);
    fixture.componentRef.setInput('aktuell', 3);
    await fixture.whenStable();
    expect(kaesten().map((k) => k.getAttribute('aria-current'))).toEqual([null, null, null, 'true']);
  });

  it('Pfeiltasten, Pos1 und Ende tragen den Fokus von Kasten zu Kasten', () => {
    const { el, kaesten } = bildMount(ABLAUF);
    document.body.appendChild(el);
    try {
      const taste = (key: string) => (document.activeElement as HTMLElement)
        .dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
      kaesten()[0].focus();
      taste('ArrowDown');
      expect(document.activeElement).toBe(kaesten()[1]);
      taste('End');
      expect(document.activeElement).toBe(kaesten()[3]);
      taste('ArrowDown');   // am Ende bleibt er stehen
      expect(document.activeElement).toBe(kaesten()[3]);
      taste('ArrowUp');
      expect(document.activeElement).toBe(kaesten()[2]);
      taste('Home');
      expect(document.activeElement).toBe(kaesten()[0]);
    } finally {
      el.remove();
    }
  });

  it('zeigt auch 40 Schritte — ohne Schwelle', () => {
    const schritte = Array.from({ length: 40 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht' }));
    expect(bildMount({ schritte }).kaesten().length).toBe(40);
  });

  it('auf Englisch: Art und Name in der Sprache des Studios', () => {
    const { kaesten } = bildMount({ schritte: [{ id: 'ki', typ: 'agent', agent: { werkzeuge: ['a'] } }] }, null, 'en');
    expect(kaesten()[0].getAttribute('aria-label'))
      .toBe('Start, Step ki, AI section, AI: 1 tool (a), ends without an end step');
  });
});

describe('Ablaufbild — Schnellantworten (AS-3a)', () => {
  it('je Wahl ihr Label am Weg des geöffneten Schritts, der Freitext mit „Text“', () => {
    const { el } = bildMount({ schritte: [
      { id: 'f', typ: 'nachricht', optionen: [{ id: 'a', label: { de: 'Neu anlegen' }, ziel: 'e' }],
        freitext: { ziel: 'e', schreibt: 'w' } },
      { id: 'x', typ: 'nachricht' },
      { id: 'e', typ: 'ende' }] }, 0);
    const texte = [...el.querySelectorAll('.ab-beschriftung')].map((t) => t.textContent?.trim());
    // beide Wege führen zum selben Ziel: EIN Bogen, eine Beschriftung
    expect(texte).toEqual(['Neu anlegen · Text']);
    expect(el.querySelectorAll('path.ab-bogen').length).toBe(1);
  });
});
