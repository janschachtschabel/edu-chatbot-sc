// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AblaufBildComponent } from './ablauf-bild.component';
import { schrittFolge } from './ablauf-folge';

/**
 * Bild-Nachtrag (Plan 2026-11-20): die Grundansicht ist ruhig — gezeichnet ist nur der gerade Weg
 * zum nächsten Schritt. Sprünge stehen als Ziele im Kasten („→ ende“, „bei Fehler → hilfe“), dazu
 * die Zahl der Schritte, die hierher springen („← 2“). Bögen gibt es für den geöffneten Schritt, als
 * Vorschau für den Kasten unter Zeiger oder Fokus — und für alle nur mit „Alle Wege zeigen“.
 */
const ABLAUF = { schritte: [
  { id: 'start', typ: 'werkzeug', werkzeug: 'w', bei_fehler: 'hilfe' },
  { id: 'frage', typ: 'nachricht', optionen: [
    { id: 'a', label: { de: 'Ja' }, ziel: 'weg_a' },
    { id: 'b', label: { de: 'Nein' }, ziel: 'ende' }],
    freitext: { ziel: 'ende', schreibt: 'x' } },
  { id: 'weg_a', typ: 'nachricht', weiter: 'gibtsnicht' },
  { id: 'hilfe', typ: 'nachricht', optionen: [{ id: 'z', label: { de: 'Zurück' }, ziel: 'frage' }] },
  { id: 'ende', typ: 'ende' },
] };

function mount(ablauf: unknown, aktuell: number | null = null, alleWege = false, sprache = 'de') {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(AblaufBildComponent);
  fixture.componentRef.setInput('folge', schrittFolge(ablauf));
  fixture.componentRef.setInput('aktuell', aktuell);
  fixture.componentRef.setInput('alleWege', alleWege);
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;
  const gewaehlt: number[] = [];
  fixture.componentInstance.waehlen.subscribe((nr) => gewaehlt.push(nr));
  const boxen = (): HTMLElement[] => [...el.querySelectorAll<HTMLElement>('li.ab-box')];
  const boegen = (wahl = 'path.ab-bogen'): Element[] => [...el.querySelectorAll(wahl)];
  const texte = (): (string | undefined)[] => [...el.querySelectorAll('.ab-beschriftung')].map((t) => t.textContent?.trim());
  const ziele = (nr: number): string[] => [...boxen()[nr].querySelectorAll('.ab-ziel')].map((z) => z.textContent!.trim());
  return { fixture, el, gewaehlt, boxen, boegen, texte, ziele };
}

describe('Ablaufbild — Grundansicht (Bild-Nachtrag)', () => {
  it('zeichnet nur den geraden Weg zum nächsten Schritt — keinen Bogen; am geraden Weg steht, welche Wahl ihn geht', () => {
    const { el, boegen, texte } = mount(ABLAUF);
    expect(boegen()).toEqual([]);
    // U1 (Sichtprüfung): „Ja“ führt von der Frage zum folgenden Schritt — ohne das Wort am Pfeil
    // stand im Kasten nur „Nein · Text → ende“, und wohin „Ja“ führt, sah man erst nach einem Klick
    expect(texte()).toEqual(['Ja']);
    // start → frage, frage → weg_a
    expect(el.querySelectorAll('path.ab-linie').length).toBe(2);
  });

  it('U1: je Kasten die Ziele mit dem, was dorthin führt: „Nein · Text → ende“, „bei Fehler → hilfe“', () => {
    const { ziele, boxen } = mount(ABLAUF);
    expect([0, 1, 2, 3, 4].map(ziele)).toEqual([
      ['bei Fehler → hilfe'], ['Nein · Text → ende'], ['→ gibtsnicht ⚠'], ['Zurück → frage'], []]);
    // die Liste der Ziele hat einen Namen; wo nichts wegführt, gibt es sie nicht
    expect(boxen()[1].querySelector('ul.ab-ziele')?.getAttribute('aria-label')).toBe('Schritt frage führt zu');
    expect(boxen()[4].querySelector('ul.ab-ziele')).toBeNull();
  });

  it('ein Ziel ist ein Knopf: Name und Tooltip nennen, welche Wahl dorthin führt; der Klick wählt den Schritt', () => {
    const { boxen, gewaehlt } = mount(ABLAUF);
    const ende = boxen()[1].querySelector<HTMLButtonElement>('button.ab-ziel')!;
    expect(ende.getAttribute('aria-label')).toBe('Zum Schritt ende – Nein · Text');
    expect(ende.getAttribute('title')).toBe('Zum Schritt ende – Nein · Text');
    const fehler = boxen()[0].querySelector<HTMLButtonElement>('button.ab-ziel')!;
    expect(fehler.getAttribute('aria-label')).toBe('Bei Fehler zum Schritt hilfe');
    expect(fehler.classList.contains('ab-ziel-fehler')).toBe(true);
    ende.click();
    fehler.click();
    expect(gewaehlt).toEqual([4, 3]);
  });

  it('ein Ziel, das es nicht gibt, ist kein Knopf — es steht markiert da', () => {
    const { boxen } = mount(ABLAUF);
    const fehlt = boxen()[2].querySelector('.ab-ziel')!;
    expect(fehlt.tagName).toBe('SPAN');
    expect(fehlt.getAttribute('title')).toBe('Das Ziel gibtsnicht gibt es nicht');
    expect(boxen()[2].classList.contains('ab-unbekannt')).toBe(true);
  });

  it('„← n“: wie viele Schritte hierher springen — mit ihren Kennungen im Tooltip und im Namen', () => {
    const { boxen } = mount(ABLAUF);
    const von = (nr: number) => boxen()[nr].querySelector('.ab-von');
    expect(von(1)?.textContent?.trim()).toBe('← 1');
    expect(von(1)?.getAttribute('title')).toBe('1 Schritt springt hierher: hilfe');
    expect(von(2)).toBeNull();   // nur der gerade Weg von oben
    expect(boxen()[1].querySelector('button.ab-kasten')?.getAttribute('aria-label'))
      .toBe('Schritt frage, Nachricht, 1 Schritt springt hierher: hilfe');
  });

  it('ab vier Zielen: die ersten zwei und „+n“ — der Knopf klappt auf und wieder zu', async () => {
    const schritte = [
      { id: 'wahl', typ: 'verzweigung', weiter: [
        { wenn_gewaehlt: 'a', dann: 'z1' }, { wenn_gewaehlt: 'b', dann: 'z2' }, { wenn_gewaehlt: 'c', dann: 'z3' },
        { wenn_gewaehlt: 'd', dann: 'z4' }, { sonst: 'z5' }] },
      ...['x', 'z1', 'z2', 'z3', 'z4', 'z5'].map((id) => ({ id, typ: 'ende' }))];
    const { fixture, boxen, ziele } = mount({ schritte });
    const mehr = () => boxen()[0].querySelector<HTMLButtonElement>('button.ab-mehr')!;
    expect(ziele(0)).toEqual(['a gewählt → z1', 'b gewählt → z2', '+3 weitere']);
    expect(mehr().getAttribute('aria-expanded')).toBe('false');
    expect(mehr().getAttribute('aria-label')).toBe('3 weitere Ziele zeigen');
    const hoehe = boxen()[0].style.height;
    mehr().click();
    await fixture.whenStable();
    expect(ziele(0)).toEqual([
      'a gewählt → z1', 'b gewählt → z2', 'c gewählt → z3', 'd gewählt → z4', 'sonst → z5', 'weniger']);
    expect(mehr().getAttribute('aria-expanded')).toBe('true');
    expect(parseFloat(boxen()[0].style.height)).toBeGreaterThan(parseFloat(hoehe));
    mehr().click();
    await fixture.whenStable();
    expect(ziele(0).length).toBe(3);
  });

  it('vor dem Beginn eines Zweigs steht ein Trennstrich', () => {
    const { el } = mount(ABLAUF);
    // hilfe und ende erreicht nur ein Sprung
    expect(el.querySelectorAll('.ab-zweig').length).toBe(2);
  });

  it('die Ziele sind per Tab nur im Kasten erreichbar, der den Fokus hat oder geöffnet ist', async () => {
    const { fixture, el, boxen } = mount(ABLAUF, 3);
    document.body.appendChild(el);
    try {
      const tab = (nr: number) => boxen()[nr].querySelector('.ab-ziel')?.getAttribute('tabindex');
      expect([tab(0), tab(1), tab(3)]).toEqual(['-1', '-1', '0']);   // 3 ist geöffnet
      boxen()[1].querySelector<HTMLButtonElement>('button.ab-kasten')!.focus();
      await fixture.whenStable();
      expect([tab(0), tab(1), tab(3)]).toEqual(['-1', '0', '0']);
    } finally {
      el.remove();
    }
  });
});

describe('Ablaufbild — die Wege eines Schritts', () => {
  it('der geöffnete Schritt: seine Wege hinaus kräftig und beschriftet, die Wege herein fein', () => {
    const { el, boegen, texte } = mount(ABLAUF, 1);
    // hinaus: → ende (Bogen); herein: hilfe → frage
    expect(boegen('path.ab-bogen.ab-aktiv').length).toBe(1);
    expect(boegen('path.ab-bogen.ab-ein').length).toBe(1);
    expect(boegen().length).toBe(2);
    // der gerade Weg zum nächsten Schritt ist mit hervorgehoben und trägt seine Wahl
    expect(el.querySelectorAll('path.ab-linie.ab-aktiv:not(.ab-bogen)').length).toBe(1);
    expect(texte()).toEqual(['Ja', 'Nein · Text']);
  });

  it('der Fehlerweg des geöffneten Schritts ist gestrichelt und heißt „bei Fehler“', () => {
    const { boegen, texte } = mount(ABLAUF, 0);
    expect(boegen('path.ab-bogen.ab-aktiv.ab-fehler').length).toBe(1);
    expect(texte()).toEqual(['Ja', 'bei Fehler']);
  });

  it('Zeiger oder Fokus auf einem Kasten zeigen dessen Wege als Vorschau — danach wieder die des geöffneten', async () => {
    const { fixture, el, boxen, boegen, texte } = mount(ABLAUF, 1);
    document.body.appendChild(el);
    try {
      boxen()[3].dispatchEvent(new MouseEvent('mouseenter'));
      await fixture.whenStable();
      // hilfe: hinaus → frage, herein start (bei Fehler)
      expect(texte()).toEqual(['Ja', 'Zurück']);
      expect(boegen().length).toBe(2);
      boxen()[3].dispatchEvent(new MouseEvent('mouseleave'));
      await fixture.whenStable();
      expect(texte()).toEqual(['Ja', 'Nein · Text']);
      // Tastatur: der Fokus auf einem Kasten wirkt wie der Zeiger
      boxen()[0].querySelector<HTMLButtonElement>('button.ab-kasten')!.focus();
      await fixture.whenStable();
      expect(texte()).toEqual(['Ja', 'bei Fehler']);
      (document.activeElement as HTMLElement).blur();
      await fixture.whenStable();
      expect(texte()).toEqual(['Ja', 'Nein · Text']);
    } finally {
      el.remove();
    }
  });

  it('eine Regel „wenn Wert“: am Bogen der verglichene Wert, im Tooltip der ganze Vergleich', () => {
    const { boxen, texte } = mount({ schritte: [
      { id: 'wahl', typ: 'verzweigung', weiter: [
        { wenn_wert: { quelle: 'teil.art', vergleich: 'gleich', wert: 'Meine Ordner' }, dann: 'ordner' },
        { wenn_wert: { quelle: 'teil.art', vergleich: 'vorhanden' }, dann: 'rest' }] },
      { id: 'x', typ: 'ende' }, { id: 'ordner', typ: 'ende' }, { id: 'rest', typ: 'ende' }] }, 0);
    expect(texte()).toEqual(['„Meine Ordner“', 'teil.art ist vorhanden']);
    expect([...boxen()[0].querySelectorAll('button.ab-ziel')].map((z) => z.getAttribute('title'))).toEqual([
      'Zum Schritt ordner – teil.art ist gleich „Meine Ordner“', 'Zum Schritt rest – teil.art ist vorhanden']);
  });

  it('ohne geöffneten Schritt und ohne Vorschau: kein Bogen', () => {
    expect(mount(ABLAUF).boegen()).toEqual([]);
  });

  it('„Alle Wege“: jeder Sprung als Bogen; die des geöffneten Schritts sind hervorgehoben und beschriftet', () => {
    const alle = mount(ABLAUF, null, true);
    // start → hilfe (Fehler), frage → ende (Wahl und Text: EIN Bogen), hilfe → frage
    expect(alle.boegen().length).toBe(3);
    expect(alle.boegen('path.ab-bogen.ab-fehler').length).toBe(1);
    expect(alle.texte()).toEqual(['Ja']);
    const mit = mount(ABLAUF, 1, true);
    expect(mit.boegen().length).toBe(3);
    expect(mit.boegen('path.ab-bogen.ab-aktiv').length).toBe(1);
    expect(mit.boegen('path.ab-bogen.ab-ein').length).toBe(1);
    expect(mit.texte()).toEqual(['Ja', 'Nein · Text']);
    // der hervorgehobene liegt obenauf (zuletzt gezeichnet)
    expect(mit.boegen().at(-1)?.classList.contains('ab-aktiv')).toBe(true);
  });

  it('die Fläche ist ohne „Alle Wege“ schmaler', () => {
    const schritte = [
      ...Array.from({ length: 12 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht', weiter: 'ende' })),
      { id: 'ende', typ: 'ende' }];
    const breite = (alle: boolean) => parseFloat(mount({ schritte }, null, alle).el.querySelector<HTMLElement>('.ab')!.style.width);
    expect(breite(false)).toBeLessThan(breite(true));
  });

  it('auf Englisch', () => {
    const { boxen, texte } = mount(ABLAUF, 0, false, 'en');
    expect(boxen()[0].querySelector('.ab-ziel')?.textContent?.trim()).toBe('on error → hilfe');
    expect(boxen()[1].querySelector('.ab-von')?.getAttribute('title')).toBe('1 step jumps here: hilfe');
    expect(texte()).toEqual(['Ja', 'on error']);
  });
});

// ── Review Studio und Bedienbarkeit (Plan 2026-11-20) ──────────────────────────────────────────
describe('Ablaufbild — der Kasten spricht in dem, was die Person sieht (U1, U2)', () => {
  const ABLAUF_U = { schritte: [
    { id: 'frage', typ: 'nachricht', text: { de: 'Worum soll es gehen?' },
      optionen: [{ id: 'j', label: { de: 'Ja' }, ziel: 'suche' }, { id: 'n', label: { de: 'Nein' }, ziel: 'ende' }] },
    { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
    { id: 'wahl', typ: 'modul', modul: 'ui_entscheidung', text: { de: 'Was davon passt?' } },
    { id: 'wohin', typ: 'verzweigung', weiter: [{ wenn_teil: 'ablage', dann: 'frage' }, { sonst: 'ende' }] },
    { id: 'ende', typ: 'ende' },
  ] };

  it('oben die ersten Wörter des Texts, darunter klein Art und Kennung', () => {
    const { boxen } = mount(ABLAUF_U);
    const zeile = (b: HTMLElement) => [
      b.querySelector('.ab-haupt')?.textContent?.trim(), b.querySelector('.ab-art')?.textContent?.trim(),
      b.querySelector('.ab-id')?.textContent?.trim()];
    expect(boxen().map(zeile)).toEqual([
      ['Worum soll es gehen?', 'Nachricht', 'frage'],
      // ohne Text: was am Schritt hängt — ohne zweites Schild
      ['search_wlo_content', 'Werkzeug', 'suche'],
      ['Was davon passt?', 'Modul', 'wahl'],
      // weder Text noch Anhang: die Kennung ist die Hauptzeile (und steht nicht doppelt da)
      ['wohin', 'Verzweigung', 'wohin'],
      ['ende', 'Ende', 'ende'],
    ]);
    // die Marke davor nur, wo sie etwas anderes zeigt als das Zeichen der Art (Sichtprüfung: am
    // Werkzeug-Schritt standen zwei Sechsecke nebeneinander)
    expect(boxen()[1].querySelector('.ab-haupt .ab-marke')).toBeNull();
    expect(boxen()[1].querySelector('.ab-anhang')).toBeNull();
    const ki = mount({ schritte: [{ id: 'ki', typ: 'agent', agent: { werkzeuge: ['a'] } }] }).boxen()[0];
    expect(ki.querySelector('.ab-haupt .ab-marke')).not.toBeNull();
    // mit Text UND Anhang: der Anhang als Schild in der zweiten Zeile
    expect(boxen()[2].querySelector('.ab-anhang .ab-anhang-text')?.textContent?.trim()).toBe('ui_entscheidung');
    expect(boxen()[3].querySelectorAll('.ab-id').length).toBe(1);
  });

  it('ein Ziel sagt, wie man dorthin kommt: die Wahl, die Bedingung in Worten, „sonst“', () => {
    const { ziele } = mount(ABLAUF_U);
    // „Ja“ führt zum folgenden Schritt — gezeichnet, kein Ziel im Kasten
    expect(ziele(0)).toEqual(['Nein → ende']);
    // „sonst → ende“ ist der gerade Weg zum folgenden Schritt
    expect(ziele(3)).toEqual(['Teil ablage da → frage']);
  });

  it('der Name nennt den Text mit; der erste Kasten ist der Start, ein Ende trägt seine Form', () => {
    const { boxen } = mount(ABLAUF_U);
    const kopf = (nr: number) => boxen()[nr].querySelector<HTMLButtonElement>('button.ab-kasten')!;
    expect(kopf(0).getAttribute('aria-label'))
      .toBe('Start, Schritt frage, Nachricht, „Worum soll es gehen?“, 1 Schritt springt hierher: wohin');
    expect(boxen()[0].querySelector('.ab-start')?.textContent?.trim()).toBe('Start');
    expect(boxen().filter((b) => b.querySelector('.ab-start')).length).toBe(1);
    expect(boxen().map((b) => b.classList.contains('ab-ende'))).toEqual([false, false, false, false, true]);
    expect(kopf(2).getAttribute('aria-label')).toBe(
      'Schritt wahl, Modul, „Was davon passt?“, ui_entscheidung');
  });
});

describe('Ablaufbild — Sackgassen und Fehlerweg (Befunde 5 und 17)', () => {
  it('Befund 5: wo der Lauf ausläuft, steht es da — als Text mit Zeichen, kein Knopf, und im Namen des Kastens', () => {
    const { boxen } = mount({ schritte: [
      { id: 'wahl', typ: 'verzweigung', weiter: [{ wenn_gewaehlt: 'a', dann: 'letzter' }] },
      { id: 'letzter', typ: 'nachricht' },
    ] });
    const endet = (nr: number) => boxen()[nr].querySelector('.ab-ziel-endet');
    expect(endet(0)?.tagName).toBe('SPAN');
    expect(endet(0)?.textContent?.trim()).toBe('endet hier, wenn keine Regel greift');
    expect(endet(0)?.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    expect(endet(1)?.textContent?.trim()).toBe('endet ohne Ende-Schritt');
    expect(boxen()[0].querySelector('button.ab-kasten')?.getAttribute('aria-label'))
      .toBe('Start, Schritt wahl, Verzweigung, endet hier, wenn keine Regel greift');
    expect(boxen()[1].querySelector('button.ab-kasten')?.getAttribute('aria-label'))
      .toBe('Schritt letzter, Nachricht, endet ohne Ende-Schritt');
    // ein Ende-Schritt läuft nicht aus
    expect(mount(ABLAUF).boxen()[4].querySelector('.ab-ziel-endet')).toBeNull();
  });

  it('Befund 17: „+n“ verbirgt nie den Fehlerweg', () => {
    const { ziele, boxen } = mount({ schritte: [
      { id: 'm', typ: 'modul', modul: 'ui_x', bei_fehler: 'hilfe', optionen: [
        { id: 'a', label: { de: 'A' }, ziel: 'z1' }, { id: 'b', label: { de: 'B' }, ziel: 'z2' },
        { id: 'c', label: { de: 'C' }, ziel: 'z3' }, { id: 'd', label: { de: 'D' }, ziel: 'z4' }] },
      ...['x', 'z1', 'z2', 'z3', 'z4', 'hilfe'].map((id) => ({ id, typ: 'ende' }))] });
    expect(ziele(0)).toEqual(['A → z1', 'B → z2', '+2 weitere', 'bei Fehler → hilfe']);
    expect(boxen()[0].querySelector('button.ab-ziel-fehler')).not.toBeNull();
  });
});

describe('Ablaufbild — Befund 4: die Maße folgen der Grundschrift', () => {
  it('bei 20 px Grundschrift ist jeder Kasten um ein Viertel breiter und höher', () => {
    const breite = () => parseFloat(mount(ABLAUF).boxen()[0].style.width);
    const hoehe = () => parseFloat(mount(ABLAUF).boxen()[4].style.height);
    const [b16, h16] = [breite(), hoehe()];
    document.documentElement.style.fontSize = '20px';
    try {
      expect(breite()).toBe(b16 * 1.25);
      expect(hoehe()).toBeGreaterThan(h16);
    } finally {
      document.documentElement.style.fontSize = '';
    }
  });
});
