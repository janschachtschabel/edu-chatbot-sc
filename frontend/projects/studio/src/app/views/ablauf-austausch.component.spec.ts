// @vitest-environment jsdom
/**
 * Plan 2026-12-01 (IE-1…IE-4): Abläufe als YAML importieren, die Anleitung für die KI.
 * Der Import schreibt erst nach der Wahl der Person — über `PUT /config/file`, wie der Rohtext.
 */
import { provideHttpClient, withXhr } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideZonelessChangeDetection } from '@angular/core';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AblaufAustauschComponent } from './ablauf-austausch.component';

const VORBEREITEN = '/studio/api/config/ablauf-import-vorbereiten';
const DATEI = '/studio/api/config/file';
const YAML = 'id: probe\ntitel: {de: Probe}\naktiv: true\nschritte: []\n';

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

interface Harness {
  fixture: ComponentFixture<AblaufAustauschComponent>;
  el: HTMLElement;
  http: HttpTestingController;
  importiert: string[];
}

async function mount(gesperrt = false): Promise<Harness> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection(), provideHttpClient(withXhr()),
      provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(AblaufAustauschComponent);
  fixture.componentRef.setInput('freieKopie', (k: string) => `${k}_kopie`);
  fixture.componentRef.setInput('gesperrt', gesperrt);
  const importiert: string[] = [];
  fixture.componentInstance.importiert.subscribe((k) => importiert.push(k));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement,
    http: TestBed.inject(HttpTestingController), importiert };
}

function vorbereitet(mehr: Record<string, unknown> = {}) {
  return {
    kennung: 'probe', titel: 'Probe', pfad: '06-ablaeufe/probe.yaml',
    inhalt: 'id: probe\naktiv: false\n', vorhanden: false, version: null,
    pruefung: { befunde: [], warnungen: [], teile: [] }, ...mehr,
  };
}

async function dateiWaehlen(h: Harness, text = YAML): Promise<void> {
  const feld = h.el.querySelector<HTMLInputElement>('input[type=file]')!;
  Object.defineProperty(feld, 'files', {
    configurable: true, value: [new File([text], 'probe.yaml', { type: 'application/yaml' })],
  });
  feld.dispatchEvent(new Event('change'));
  await tick();
}

function knopf(el: HTMLElement, text: string): HTMLButtonElement {
  const treffer = Array.from(el.querySelectorAll('button'))
    .find((b) => b.textContent?.includes(text));
  if (!treffer) throw new Error(`kein Knopf „${text}“`);
  return treffer;
}

async function stabil(h: Harness): Promise<void> {
  await tick();
  await h.fixture.whenStable();
}

// Die Worker laufen nicht isoliert (`isolate: false`, vgl. `core/download.spec.ts`): was diese
// Datei an `URL` und `navigator.clipboard` ändert, wird nach jedem Test zurückgestellt — nach einem
// Tick, damit das verzögerte `revokeObjectURL` von `saveBlob` noch den Stub trifft.
const URL_STATISCH = URL as unknown as Record<string, unknown>;
const ORIGINAL_URL = {
  createObjectURL: URL_STATISCH['createObjectURL'], revokeObjectURL: URL_STATISCH['revokeObjectURL'],
};
const ORIGINAL_ABLAGE = Object.getOwnPropertyDescriptor(navigator, 'clipboard');

async function zurueckstellen(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 0));
  vi.restoreAllMocks();
  for (const [name, original] of Object.entries(ORIGINAL_URL)) {
    if (original === undefined) delete URL_STATISCH[name];
    else URL_STATISCH[name] = original;
  }
  if (ORIGINAL_ABLAGE) Object.defineProperty(navigator, 'clipboard', ORIGINAL_ABLAGE);
  else delete (navigator as unknown as Record<string, unknown>)['clipboard'];
}

afterEach(async () => {
  // zweites Review IE, Befund 11: keine unerwarteten Anfragen, Sprache nicht in andere Dateien
  TestBed.inject(HttpTestingController).verify();
  sessionStorage.removeItem(STUDIO_LOCALE_STORAGE_KEY);
  await zurueckstellen();
});

describe('AblaufAustauschComponent — Import', () => {
  it('liest die Datei, zeigt das Ergebnis und legt den Ablauf erst auf Wunsch an', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    const anfrage = h.http.expectOne(VORBEREITEN);
    expect(anfrage.request.body).toEqual({ inhalt: YAML });
    anfrage.flush(vorbereitet());
    await stabil(h);
    expect(h.el.textContent).toContain('Gelesen: „Probe“ (probe)');
    h.http.expectNone(DATEI);   // noch nichts geschrieben

    knopf(h.el, 'Importieren (ausgeschaltet)').click();
    const put = h.http.expectOne(DATEI);
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toEqual({
      path: '06-ablaeufe/probe.yaml', content: 'id: probe\naktiv: false\n', create: true });
    put.flush({ status: 'saved', version: 1 });
    await stabil(h);
    expect(h.importiert).toEqual(['06-ablaeufe/probe']);
    expect(h.el.textContent).toContain('Importiert: Probe');
  });

  it('fragt vor dem Ersetzen nach — „Nicht ersetzen“ schreibt nichts', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);
    knopf(h.el, 'Vorhandenen ersetzen').click();
    await stabil(h);
    h.http.expectNone(DATEI);
    expect(h.el.querySelector('[role=alert]')?.textContent).toContain('wirklich ersetzen');
    // der Fokus auf der harmlosen Wahl
    expect(document.activeElement?.textContent?.trim()).toBe('Nicht ersetzen');
    knopf(h.el, 'Nicht ersetzen').click();
    await stabil(h);
    h.http.expectNone(DATEI);
    expect(knopf(h.el, 'Vorhandenen ersetzen')).toBeTruthy();
  });

  it('gibt nach „Abbrechen“ den Fokus an den Import-Knopf zurück', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet());
    await stabil(h);
    knopf(h.el, 'Abbrechen').click();
    await stabil(h);
    expect(h.el.querySelector('.ax-ergebnis')).toBeNull();
    expect(document.activeElement?.textContent?.trim()).toBe('YAML importieren …');
  });

  it('meldet, wenn die Kopie-Kennung inzwischen vergeben ist, statt still umzuschalten', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);
    knopf(h.el, 'Als Kopie').click();
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({
      kennung: 'probe_kopie', pfad: '06-ablaeufe/probe_kopie.yaml', vorhanden: true, version: 2 }));
    await stabil(h);
    h.http.expectNone(DATEI);
    expect(h.el.querySelector('[role=alert]')?.textContent).toContain('inzwischen');
    expect(h.importiert).toEqual([]);
    // zweites Review IE, Befund 7: die alte Vorschau bleibt — kein „Ersetzen“ für probe_kopie
    expect(h.el.textContent).toContain('Gelesen: „Probe“ (probe)');
    expect(h.el.textContent).not.toContain('(probe_kopie)');
  });

  it('zeigt die Befunde einer Kopie und holt den Fokus aufs Ergebnis', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);
    knopf(h.el, 'Als Kopie').click();
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({
      kennung: 'probe_kopie', pfad: '06-ablaeufe/probe_kopie.yaml',
      pruefung: { befunde: [{ schritt: null, nr: null, text: 'Kennung vergeben' }],
        warnungen: [], teile: [] } }));
    await stabil(h);
    h.http.expectNone(DATEI);
    expect(h.el.textContent).toContain('Kennung vergeben');
    expect(document.activeElement?.classList.contains('ax-ergebnis')).toBe(true);
  });

  it('meldet einen Konflikt beim Ersetzen (inzwischen gespeichert)', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);
    knopf(h.el, 'Vorhandenen ersetzen').click();
    await stabil(h);
    knopf(h.el, 'Ja, ersetzen und ausschalten').click();
    h.http.expectOne(DATEI).flush({ detail: 'Version' }, { status: 409, statusText: 'Conflict' });
    await stabil(h);
    expect(h.el.querySelector('[role=alert]:last-of-type')?.textContent).toBeTruthy();
    expect(h.el.textContent).toContain('inzwischen');
    expect(h.importiert).toEqual([]);
  });

  it('schickt eine zu große Datei gar nicht erst', async () => {
    const h = await mount();
    await dateiWaehlen(h, `a: ${'x'.repeat(300_001)}`);
    await stabil(h);
    h.http.expectNone(VORBEREITEN);
    expect(h.el.querySelector('[role=alert]')?.textContent).toContain('zu groß');
  });

  it('verbindet den Grund der Sperre mit dem Import-Knopf', async () => {
    const h = await mount(true);
    h.fixture.componentRef.setInput('sperrGrund', 'Erst speichern.');
    await stabil(h);
    const importKnopf = knopf(h.el, 'YAML importieren');
    const id = importKnopf.getAttribute('aria-describedby');
    expect(id).toBeTruthy();
    expect(h.el.querySelector(`#${id}`)?.textContent).toBe('Erst speichern.');
  });

  it('ersetzt einen vorhandenen nur gegen die gelesene Version', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);
    expect(h.el.textContent).toContain('gibt es schon');

    knopf(h.el, 'Vorhandenen ersetzen').click();
    await stabil(h);
    knopf(h.el, 'Ja, ersetzen und ausschalten').click();
    const put = h.http.expectOne(DATEI);
    expect(put.request.body).toMatchObject({ expected_version: 7 });
    expect(put.request.body).not.toHaveProperty('create');
    put.flush({ status: 'saved', version: 8 });
    await stabil(h);
    expect(h.importiert).toEqual(['06-ablaeufe/probe']);
  });

  it('legt als Kopie mit der nächsten freien Kennung an — der Server setzt sie ein', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({ vorhanden: true, version: 7 }));
    await stabil(h);

    knopf(h.el, 'Als Kopie „probe_kopie“ anlegen').click();
    const zweit = h.http.expectOne(VORBEREITEN);
    expect(zweit.request.body).toEqual({ inhalt: YAML, kennung: 'probe_kopie' });
    zweit.flush(vorbereitet({ kennung: 'probe_kopie', pfad: '06-ablaeufe/probe_kopie.yaml' }));
    await stabil(h);
    const put = h.http.expectOne(DATEI);
    expect(put.request.body).toMatchObject({ path: '06-ablaeufe/probe_kopie.yaml', create: true });
    put.flush({ status: 'saved', version: 1 });
    await stabil(h);
    expect(h.importiert).toEqual(['06-ablaeufe/probe_kopie']);
  });

  it('zeigt Befunde und bietet dann kein Speichern an', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet({
      pruefung: { befunde: [{ schritt: 'a', nr: 0, text: 'Schritt a: Ziel fehlt' }],
        warnungen: [], teile: [] } }));
    await stabil(h);
    expect(h.el.textContent).toContain('Schritt a: Ziel fehlt');
    expect(h.el.textContent).toContain('einen Befund');
    expect(Array.from(h.el.querySelectorAll('button')).map((b) => b.textContent?.trim()))
      .not.toContain('Importieren (ausgeschaltet)');
  });

  it('meldet eine unlesbare Datei', async () => {
    const h = await mount();
    await dateiWaehlen(h, 'a: [');
    h.http.expectOne(VORBEREITEN).flush({ detail: 'Inhalt nicht lesbar: …' },
      { status: 400, statusText: 'Bad Request' });
    await stabil(h);
    expect(h.el.querySelector('[role=alert]')?.textContent).toContain('nicht lesbar');
  });

  it('sperrt den Import, solange die Gruppe gesperrt ist', async () => {
    const h = await mount(true);
    expect(knopf(h.el, 'YAML importieren').disabled).toBe(true);
  });

  it('meldet einen Konflikt beim Speichern verständlich', async () => {
    const h = await mount();
    await dateiWaehlen(h);
    h.http.expectOne(VORBEREITEN).flush(vorbereitet());
    await stabil(h);
    knopf(h.el, 'Importieren (ausgeschaltet)').click();
    h.http.expectOne(DATEI).flush({ detail: 'vergeben' }, { status: 409, statusText: 'Conflict' });
    await stabil(h);
    expect(h.el.querySelector('[role=alert]')?.textContent).toContain('inzwischen');
    expect(h.importiert).toEqual([]);
  });
});

describe('AblaufAustauschComponent — Anleitung für die KI', () => {
  it('lädt die Anleitung als Markdown-Datei herunter', async () => {
    const h = await mount();
    const url = vi.fn(() => 'blob:x');
    Object.assign(URL, { createObjectURL: url, revokeObjectURL: vi.fn() });
    const klick = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    knopf(h.el, 'Anleitung für KI herunterladen').click();
    h.http.expectOne('/studio/api/config/ablauf-anleitung')
      .flush(new Blob(['# Anleitung'], { type: 'text/markdown' }));
    await stabil(h);
    expect(url).toHaveBeenCalledOnce();
    expect(klick).toHaveBeenCalledOnce();
    expect(h.el.textContent).toContain('Anleitung heruntergeladen.');
  });

  it('kopiert die Anleitung in die Zwischenablage', async () => {
    const h = await mount();
    const schreiben = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, 'clipboard', { configurable: true,
      value: { writeText: schreiben } });
    knopf(h.el, 'Anleitung kopieren').click();
    h.http.expectOne('/studio/api/config/ablauf-anleitung')
      .flush(new Blob(['# Anleitung'], { type: 'text/markdown' }));
    await stabil(h);
    expect(schreiben).toHaveBeenCalledWith('# Anleitung');
    expect(h.el.textContent).toContain('Anleitung kopiert');
  });
});
