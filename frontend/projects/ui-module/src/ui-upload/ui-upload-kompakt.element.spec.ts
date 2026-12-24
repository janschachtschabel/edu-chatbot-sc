// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';

import './ui-upload.element';
import {
  ANONYM, datei, feld, fokus, knopf, sichtbar, vor, waehle, warte,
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
