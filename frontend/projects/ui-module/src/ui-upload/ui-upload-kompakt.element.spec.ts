// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';

import './ui-upload.element';
import {
  ANGEMELDET, ANONYM, datei, feld, fokus, host, knopf, ORTE_ANONYM, sichtbar, vor, waehle, waehleOrt, warte,
} from './upload-pruefhilfe.fixture';

/** Plan 2026-12-24: das Upload-Modul kompakt — Baum zuerst, eine Frage, ein Blick. */
afterEach(() => { document.body.innerHTML = ''; });

const zone = (w: ShadowRoot) => w.querySelector('[data-ablage]') as HTMLElement;

function ablegen(ziel: Element, eintraege: unknown[]): void {
  const e = new Event('drop', { bubbles: true, cancelable: true }) as Event & { dataTransfer: unknown };
  e.dataTransfer = { items: eintraege.map((x) => ({ kind: 'file', webkitGetAsEntry: () => x })), files: [] };
  ziel.dispatchEvent(e);
}

const eintrag = (name: string) => ({ isFile: true, isDirectory: false, name,
  file: (ok: (f: File) => void) => ok(new File([new Uint8Array(5)], name, { type: 'application/pdf' })) });

describe('UK-2: leer, Kopf, lose Dateien', () => {
  it('beide Auswahlknöpfe liegen in der Ablagefläche; „nichts hochgeladen“ steht genau einmal', async () => {
    const { wurzel } = await feld([]);
    expect(zone(wurzel).contains(knopf(wurzel, 'Ordner wählen')!)).toBe(true);
    expect(zone(wurzel).contains(knopf(wurzel, 'Dateien wählen')!)).toBe(true);
    expect(sichtbar(wurzel).match(/nichts hochgeladen/g)).toHaveLength(1);
  });

  it('Ablegen auf einem Knopf der Fläche wirkt wie auf der Fläche', async () => {
    const { wurzel, h } = await feld([]);
    ablegen(knopf(wurzel, 'Ordner wählen')!, [eintrag('x.pdf')]);
    for (let i = 0; i < 5; i++) await warte();
    expect(h.vormerken).toHaveBeenCalled();
    expect(sichtbar(wurzel)).toContain('x.pdf');
  });

  it('beim Ziehen über einen Knopf der Fläche bleibt sie hervorgehoben', async () => {
    const { wurzel } = await feld([]);
    zone(wurzel).dispatchEvent(new Event('dragover', { bubbles: true, cancelable: true }));
    const raus = (nach: Element | null) => Object.assign(new Event('dragleave', { bubbles: true, cancelable: true }), { relatedTarget: nach });
    zone(wurzel).dispatchEvent(raus(knopf(wurzel, 'Ordner wählen')!));
    expect(zone(wurzel).classList.contains('u__ablage--ueber')).toBe(true);
    zone(wurzel).dispatchEvent(raus(document.body));
    expect(zone(wurzel).classList.contains('u__ablage--ueber')).toBe(false);
  });

  it('liest: „Wird gelesen …“ in der Fläche, beide Knöpfe gesperrt, der Fokus bleibt im Modul', async () => {
    const { wurzel } = await feld([]);
    knopf(wurzel, 'Ordner wählen')!.focus();
    ablegen(zone(wurzel), [{ isFile: false, isDirectory: true, name: 'Langsam', createReader: () => ({ readEntries: () => undefined }) }]);
    await warte();
    expect(zone(wurzel).textContent).toContain('Wird gelesen …');
    expect([...zone(wurzel).querySelectorAll('button')].map((b) => b.disabled)).toEqual([true, true]);
    expect(zone(wurzel).contains(wurzel.activeElement)).toBe(true);
  });

  it('ein Fehler steht vor der Fläche und bekommt den Fokus', async () => {
    const { wurzel } = await feld([]);
    knopf(wurzel, 'Ordner wählen')!.focus();
    await waehle(wurzel, [datei('P/../x.pdf')]);
    const fehler = wurzel.querySelector('[data-fokus="s:fehler"]');
    expect(fehler?.textContent).toBe('In der Auswahl sind keine Dateien.');
    expect(vor(fehler, zone(wurzel))).toBe(true);
    expect(fokus(wurzel)).toBe('s:fehler');
  });

  it('Kopf vor dem Baum: die Zahlen mit „Andere Auswahl“ daneben, der Titel nur noch für Vorleser', async () => {
    const { wurzel } = await feld([datei('P/A/a.pdf'), datei('P/b.pdf')]);
    const kopf = wurzel.querySelector('.u__kopf') as HTMLElement;
    expect(kopf.querySelector('[data-fokus="s:befund"]')?.textContent).toBe('2 Ordner, 2 Dateien');
    expect(kopf.contains(knopf(wurzel, 'Andere Auswahl')!)).toBe(true);
    expect(vor(kopf, wurzel.querySelector('.u__baum'))).toBe(true);
    expect(wurzel.querySelector('h3')?.textContent).toBe('Ordner und Dateien');
    expect(sichtbar(wurzel)).not.toContain('Ordner und Dateien');
  });

  it('lose Dateien stehen ohne künstlichen Ordner da; die Antwort bleibt, wie sie war', async () => {
    const { wurzel, h } = await feld([datei('Lehrplan.pdf')]);
    expect(wurzel.querySelector('[data-ordner]')).toBeNull();
    expect(wurzel.querySelector('.u__baum')?.textContent).toMatch(/^Lehrplan\.pdf/);
    expect(wurzel.querySelector('[data-fokus="s:befund"]')?.textContent).toBe('1 Datei');
    expect(h.vormerken.mock.calls.at(-1)?.[0]).toMatchObject({ aktion: 'erfasst', struktur: { name: '' }, zahlen: { ordner: 0 } });
    knopf(wurzel, 'Nur die Dateinamen senden (der Inhalt bleibt auf deinem Gerät)')!.click();
    expect(h.antworten.mock.calls[0][0]).toMatchObject({ ort: 'namen', struktur: { name: '' }, zahlen: { ordner: 0 } });
  });

  it('mehrere Ordner ohne gemeinsame Wurzel stehen direkt oben', async () => {
    const { wurzel } = await feld([datei('A/a.pdf'), datei('B/b.pdf')]);
    expect([...wurzel.querySelectorAll('.u__baum > li [data-ordner]')].map((b) => (b as HTMLElement).dataset['ordner'])).toEqual(['A', 'B']);
  });

  it('auf Englisch', async () => {
    const { wurzel } = await feld([datei('a.pdf')], ANONYM, { sprache: 'en' });
    expect(wurzel.querySelector('.u__kopf')?.textContent).toContain('1 file');
    expect(wurzel.querySelector('.u__kopf')?.textContent).not.toContain('folder,');
    expect(knopf(wurzel, 'Choose again')).toBeTruthy();
  });
});

const kaestchen = (w: ShadowRoot, pfad: string) =>
  [...w.querySelectorAll<HTMLInputElement>('input[type="checkbox"][data-verwenden]')].find((x) => x.dataset['verwenden'] === pfad)!;
const stand = (k: HTMLInputElement) => (k.indeterminate ? 'teils' : k.checked ? 'an' : 'aus');
const rollen = (w: ShadowRoot) => [...w.querySelectorAll('select')].map((x) => x.value);
const auf = (w: ShadowRoot) => [...w.querySelectorAll<HTMLElement>('[data-ordner]')].map((b) => [b.dataset['ordner'], b.getAttribute('aria-expanded')]);
function stelleRolle(w: ShadowRoot, name: string, rolle: string): void {
  const feld_ = w.querySelector(`select[aria-label="Rolle von ${name}"]`) as HTMLSelectElement;
  feld_.focus();
  feld_.value = rolle;
  feld_.dispatchEvent(new Event('change', { bubbles: true }));
}

describe('UK-3: Baum', () => {
  const DREI = () => [datei('P/A/a.pdf'), datei('P/A/b.pdf'), datei('P/A/c.pdf')];

  it('Kästchen je Ordner: an, teils, aus — „2 von 3 Dateien“, wenn nicht alle dabei sind', async () => {
    const { wurzel } = await feld(DREI());
    expect(stand(kaestchen(wurzel, 'P/A'))).toBe('an');
    expect(wurzel.querySelector('.u__baum')!.textContent).not.toContain('von 3');
    stelleRolle(wurzel, 'b.pdf', 'ignorieren');
    expect(stand(kaestchen(wurzel, 'P/A'))).toBe('teils');
    expect(kaestchen(wurzel, 'P/A').closest('.u__ordner')!.textContent).toContain('2 von 3 Dateien');
    stelleRolle(wurzel, 'a.pdf', 'ignorieren');
    stelleRolle(wurzel, 'c.pdf', 'ignorieren');
    expect(stand(kaestchen(wurzel, 'P/A'))).toBe('aus');
    expect(kaestchen(wurzel, 'P/A').closest('.u__ordner')!.textContent).toContain('0 von 3 Dateien');
  });

  it('ein Klick auf „teils“ nimmt alle, auf „an“ keine, auf „aus“ wieder alle; der Fokus bleibt', async () => {
    const { wurzel } = await feld(DREI());
    stelleRolle(wurzel, 'b.pdf', 'ignorieren');
    const klick = () => { kaestchen(wurzel, 'P/A').focus(); kaestchen(wurzel, 'P/A').click(); };
    klick();
    expect(rollen(wurzel)).toEqual(['inhalt', 'inhalt', 'inhalt']);
    expect(wurzel.activeElement).toBe(kaestchen(wurzel, 'P/A'));
    klick();
    expect(rollen(wurzel)).toEqual(['ignorieren', 'ignorieren', 'ignorieren']);
    klick();
    expect(rollen(wurzel)).toEqual(['inhalt', 'inhalt', 'inhalt']);
  });

  it('ein Ordner ohne nutzbare Datei: Kästchen leer und gesperrt; leere und zu große zählen nicht mit', async () => {
    const { wurzel } = await feld([datei('P/A/leer.pdf', 0), datei('P/B/b.pdf'), datei('P/B/leer.pdf', 0)]);
    expect([kaestchen(wurzel, 'P/A').disabled, stand(kaestchen(wurzel, 'P/A'))]).toEqual([true, 'aus']);
    expect([kaestchen(wurzel, 'P/B').disabled, stand(kaestchen(wurzel, 'P/B'))]).toEqual([false, 'an']);
  });

  it('bis 8 Zeilen (Ordner und Dateien) ist alles offen, ab 9 nur die Wurzel', async () => {
    const dateien = (n: number) => Array.from({ length: n }, (_, i) => datei(`P/A/${i}.pdf`));
    const klein = (await feld([...dateien(6), datei('P/A/.DS_Store')])).wurzel;         // 2 Ordner + 6 Dateien
    expect(auf(klein)).toEqual([['P', 'true'], ['P/A', 'true']]);
    document.body.innerHTML = '';
    const gross = (await feld(dateien(7))).wurzel;
    expect(auf(gross)).toEqual([['P', 'true'], ['P/A', 'false']]);
    document.body.innerHTML = '';
    const lose = (await feld([...dateien(7), datei('x.pdf')])).wurzel;                 // ohne gemeinsame Wurzel
    expect(auf(lose)).toEqual([['P', 'false']]);
  });

  it('das Merkmal hinter der Größe folgt dem Ort; das Auswahlfeld verweist darauf', async () => {
    const { wurzel } = await feld([datei('P/folien.pptx', 2000, ''), datei('P/tool.exe', 2000, ''), datei('P/leer.pdf', 0)], ANGEMELDET);
    const zeile = (name: string) => wurzel.querySelector(`select[aria-label="Rolle von ${name}"]`)!.closest('.u__datei')!;
    const beschreibung = (name: string) => zeile(name).querySelector('select')!.getAttribute('aria-describedby')!.split(' ')
      .map((id) => wurzel.getElementById(id)?.textContent);
    expect(zeile('tool.exe').textContent).toContain('2 kB · nicht in WLO');
    expect(beschreibung('tool.exe')[0]).toBe('nicht in WLO');
    expect(zeile('folien.pptx').textContent).not.toContain('·');
    expect(zeile('leer.pdf').textContent).toContain('· leer');
    document.body.innerHTML = '';
    const chat = (await feld([datei('P/a.pdf'), datei('P/folien.pptx', 2000, '')], ANGEMELDET)).wurzel;
    expect(chat.querySelector('.u__baum')!.textContent).not.toContain('nur der Name');
    waehleOrt(chat, 'chat');
    expect(chat.querySelector('.u__baum')!.textContent).toContain('2 kB · nur der Name');
    expect(sichtbar(chat)).toContain('1 Datei kann der Chat nicht lesen – davon geht nur der Name mit.');
  });

  it('der Rollstand des Baums bleibt nach einer Änderung; eine neue Auswahl beginnt oben', async () => {
    const { wurzel } = await feld(DREI());
    wurzel.querySelector('.u__baum')!.scrollTop = 40;
    stelleRolle(wurzel, 'b.pdf', 'ignorieren');
    expect(wurzel.querySelector('.u__baum')!.scrollTop).toBe(40);
    await waehle(wurzel, DREI());
    expect(wurzel.querySelector('.u__baum')!.scrollTop).toBe(0);
  });

  it('der Pfeil ist ein gezeichnetes Symbol, für Vorleser stumm — der Knopf heißt wie der Ordner', async () => {
    const { wurzel } = await feld(DREI());
    const knopf_ = wurzel.querySelector('[data-ordner="P/A"]') as HTMLElement;
    expect(knopf_.textContent).toBe('A');
    expect(knopf_.querySelector('[aria-hidden="true"] svg path')?.getAttribute('d')).toMatch(/^M504-480/);
  });

  it('auf Englisch', async () => {
    const { wurzel } = await feld([datei('P/a.pdf'), datei('P/folien.pptx', 2000, '')], { ...ANONYM, orte: ORTE_ANONYM }, { sprache: 'en' }, host());
    expect(kaestchen(wurzel, 'P').getAttribute('aria-label')).toBe('Use files in P');
    expect(wurzel.querySelector('.u__baum')!.textContent).toContain('name only');
  });
});
