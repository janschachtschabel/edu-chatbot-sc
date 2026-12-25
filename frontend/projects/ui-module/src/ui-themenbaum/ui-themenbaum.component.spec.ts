// @vitest-environment jsdom
import { provideZonelessChangeDetection, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MODUL_HOST, type ModulHost } from '../_vertrag/modul-host';
import type { BoerdiAngaben, PunktAngaben } from '../_baum/baum-format';
import type { ModulKontext } from '../_vertrag/ui-block';
import manifest from './manifest.json';
import { TEXTE } from './themenbaum-texte';
import { UiThemenbaum, type UiThemenbaumDaten } from './ui-themenbaum.component';

/**
 * Paket U1-e: der Themenbaum nach dem WAI-ARIA-Muster „Tree View“ — Rollen und Zustände,
 * wandernder tabindex, Tasten ↑ ↓ → ← Pos1 Ende Enter/Leertaste. Aktionen für den aktiven Knoten
 * stehen unter dem Baum (keine Bedienelemente im Baumeintrag) und gehen über den Host.
 */
const beschaeftigt = signal(false);

/** Ein Zweig, den der Test später auflöst oder ablehnt (U1-h). */
interface Offen {
  readonly nodeId: string;
  aufloesen(daten: Record<string, unknown>): Promise<void>;
  ablehnen(status: number): Promise<void>;
}

let offene: Offen[] = [];

function host() {
  return {
    link: vi.fn((url: string) => ({ href: `${url}?bsid=s1`, hinweis: url.includes('fremd') ? 'Externe Seite' : '' })),
    aktion: vi.fn(),
    beschaeftigt: vi.fn(() => beschaeftigt()),
    // U1-h: jeder Zweig bleibt offen, bis der Test ihn auflöst — so ist „lädt“ prüfbar.
    zweig: vi.fn((nodeId: string) => new Promise<Record<string, unknown>>((ok, fehler) => {
      offene.push({
        nodeId,
        aufloesen: async (daten) => { ok(daten); await Promise.resolve(); },
        ablehnen: async (status) => { fehler(Object.assign(new Error(`HTTP ${status}`), { status })); await Promise.resolve(); },
      });
    })),
  };
}

let h = host();

async function render(daten: UiThemenbaumDaten, sprache: 'de' | 'en' = 'de', nurLesen = false) {
  h = host();
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection(), { provide: MODUL_HOST, useValue: h as unknown as ModulHost }],
  });
  const f = TestBed.createComponent(UiThemenbaum);
  f.componentRef.setInput('daten', daten);
  const kontext: ModulKontext = { blockId: 'b0000001', sprache, nurLesen, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null };
  f.componentRef.setInput('kontext', kontext);
  await f.whenStable();
  const el = f.nativeElement as HTMLElement;
  document.body.appendChild(el);             // Fokus braucht ein Dokument
  return { f, el };
}

const BAUM = manifest.beispiele[0].daten as UiThemenbaumDaten;
const boerdi = (d: UiThemenbaumDaten): BoerdiAngaben => d.metadata.generation?.boerdi ?? {};

/** Testdaten in Kurzform: Kennung, Titel, Angaben, Unterthemen. */
type Kurz = readonly [nodeId: string, titel: string, angaben?: PunktAngaben, unterthemen?: readonly Kurz[]];

/** Ein Baum v2 wie vom Backend — Block-Daten oder nachgeladener Zweig. Die Schlüssel beginnen in JEDER Antwort
 *  bei `k1`: gälten sie über eine Antwort hinaus, träfen die Angaben den falschen Punkt. */
function v2(punkte: readonly Kurz[], kopf: BoerdiAngaben = {}, title = ''): UiThemenbaumDaten & Record<string, unknown> {
  const knoten: Record<string, PunktAngaben> = {};
  const punkt = ([nodeId, titel, angaben, kinder]: Kurz, key: string): UiThemenbaumDaten['collection'][number] => {
    if (angaben && Object.keys(angaben).length) knoten[key] = angaben;
    return { key, title: titel, nodeId, ...(kinder ? { subcollections: kinder.map((k, i) => punkt(k, `${key}-${i + 1}`)) } : {}) };
  };
  const collection = punkte.map((k, i) => punkt(k, `k${i + 1}`));
  return { metadata: { title, generation: { boerdi: { quelle: 'wlo', ...kopf, knoten } } }, collection };
}

function items(el: HTMLElement): HTMLElement[] {
  return [...el.querySelectorAll<HTMLElement>('[role="treeitem"]')];
}

function name(item: HTMLElement): string {
  const id = item.getAttribute('aria-labelledby') ?? '';
  return item.ownerDocument.getElementById(id)?.textContent?.trim() ?? '';
}

async function taste(f: { whenStable(): Promise<unknown> }, el: HTMLElement, key: string) {
  const ziel = (document.activeElement as HTMLElement | null) ?? el;
  ziel.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  await f.whenStable();
}

function aktiv(): string {
  return name(document.activeElement as HTMLElement);
}

function knopf(el: HTMLElement, text: string): HTMLButtonElement | undefined {
  return [...el.querySelectorAll<HTMLButtonElement>('.ui-themenbaum__aktionen button')]
    .find((b) => b.textContent?.trim() === text);
}

afterEach(() => {
  TestBed.resetTestingModule();
  document.body.innerHTML = '';
  beschaeftigt.set(false);
  offene = [];
});

describe('UiThemenbaum', () => {
  for (const beispiel of manifest.beispiele) {
    it(`rendert das Beispiel „${beispiel.titel}“`, async () => {
      const daten = beispiel.daten as UiThemenbaumDaten;
      const { el } = await render(daten);
      expect(el.textContent?.trim()).not.toBe('');
      expect(items(el).length).toBe(daten.collection.length);   // zugeklappt: nur die erste Ebene
    });
  }

  it('Baum mit Namen, Ebenen, Position und Zustand (Tree View)', async () => {
    const { el } = await render(BAUM);
    const baum = el.querySelector('[role="tree"]') as HTMLElement;
    expect(document.getElementById(baum.getAttribute('aria-labelledby') ?? '')?.textContent)
      .toContain('Mathematik');
    const [algebra, geometrie] = items(el);
    expect(name(algebra)).toBe('Algebra');
    expect(algebra.getAttribute('aria-level')).toBe('1');
    expect(algebra.getAttribute('aria-setsize')).toBe('2');
    expect(algebra.getAttribute('aria-posinset')).toBe('1');
    expect(algebra.getAttribute('aria-expanded')).toBe('false');
    // Ohne Kinder kein Auf/Zu-Zustand.
    expect(geometrie.hasAttribute('aria-expanded')).toBe(false);
    // Wandernder tabindex: genau ein Eintrag ist per Tab erreichbar.
    expect(items(el).map((i) => i.getAttribute('tabindex'))).toEqual(['0', '-1']);
  });

  it('ein Klick klappt auf; Kinder stehen in einer Gruppe auf Ebene 2', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].click();
    await f.whenStable();
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('true');
    const gruppe = items(el)[0].querySelector('[role="group"]') as HTMLElement;
    const kinder = [...gruppe.querySelectorAll<HTMLElement>('[role="treeitem"]')];
    expect(kinder.map(name)).toEqual(['Gleichungen', 'Terme']);
    expect(kinder.map((k) => k.getAttribute('aria-level'))).toEqual(['2', '2']);
    expect(kinder[1].getAttribute('aria-posinset')).toBe('2');
    // Der Name des Elternknotens enthält nicht die Kinder (aria-labelledby statt Inhalt).
    expect(name(items(el)[0])).toBe('Algebra');
  });

  it('Tastatur: ↓ ↑ → ← Pos1 Ende und Enter', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    await taste(f, el, 'ArrowDown');
    expect(aktiv()).toBe('Geometrie');
    await taste(f, el, 'ArrowUp');
    expect(aktiv()).toBe('Algebra');
    await taste(f, el, 'ArrowRight');                     // öffnet
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('true');
    expect(aktiv()).toBe('Algebra');
    await taste(f, el, 'ArrowRight');                     // in das erste Kind
    expect(aktiv()).toBe('Gleichungen');
    await taste(f, el, 'End');
    expect(aktiv()).toBe('Geometrie');
    await taste(f, el, 'ArrowUp');
    expect(aktiv()).toBe('Terme');
    await taste(f, el, 'ArrowLeft');                      // zum Elternknoten
    expect(aktiv()).toBe('Algebra');
    await taste(f, el, 'ArrowLeft');                      // schließt
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('false');
    await taste(f, el, 'Enter');                          // öffnet wieder
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('true');
    await taste(f, el, ' ');                              // Leertaste schließt
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('false');
    await taste(f, el, 'End');
    await taste(f, el, 'Home');
    expect(aktiv()).toBe('Algebra');
    expect(items(el).filter((i) => i.getAttribute('tabindex') === '0').map(name)).toEqual(['Algebra']);
  });

  it('→ → im selben Frame: der Fokus landet im eben aufgeklappten Kind (CI-Kippler)', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    const druecke = (key: string) => (document.activeElement as HTMLElement).dispatchEvent(
      new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
    druecke('ArrowRight');                                // öffnet — die Kinder sind noch nicht gezeichnet
    druecke('ArrowRight');                                // ins erste Kind
    await f.whenStable();
    expect(aktiv()).toBe('Gleichungen');
  });

  it('ein Tastendruck im Kind wirkt einmal (nicht noch einmal im Eltern-Eintrag)', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowRight');                     // Gleichungen
    await taste(f, el, 'ArrowDown');
    expect(aktiv()).toBe('Terme');                        // nicht zwei Schritte bis Geometrie
  });

  it('die Auswahl folgt dem Fokus: der aktive Eintrag ist ausgewählt (für die Aktionsleiste)', async () => {
    const { f, el } = await render(BAUM);
    expect(items(el).map((i) => i.getAttribute('aria-selected'))).toEqual(['true', 'false']);
    items(el)[0].focus();
    await taste(f, el, 'ArrowDown');
    expect(items(el).map((i) => i.getAttribute('aria-selected'))).toEqual(['false', 'true']);
  });

  it('behandelte Tasten scrollen die Seite nicht (preventDefault)', async () => {
    const { el } = await render(BAUM);
    items(el)[0].focus();
    const e = new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true });
    items(el)[0].dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
    const tab = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true });
    items(el)[0].dispatchEvent(tab);
    expect(tab.defaultPrevented).toBe(false);
    // UE-E: Alt+← (Zurück) und Strg/Cmd+Pos1/Ende gehören dem Browser
    for (const [key, mehr] of [['ArrowLeft', { altKey: true }], ['Home', { ctrlKey: true }], ['End', { metaKey: true }]] as const) {
      const fremd = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...mehr });
      items(el)[0].dispatchEvent(fremd);
      expect(fremd.defaultPrevented, key).toBe(false);
    }
  });

  it('Aktionen für den aktiven Knoten gehen über den Host', async () => {
    const { f, el } = await render(BAUM);
    const leiste = el.querySelector('.ui-themenbaum__aktionen') as HTMLElement;
    expect(leiste.getAttribute('role')).toBe('group');
    expect(leiste.getAttribute('aria-label')).toBe('Aktionen für Algebra');
    knopf(el, 'Inhalte anzeigen')!.click();
    expect(h.aktion).toHaveBeenCalledWith('sammlung', { nodeId: 'bbbb-2222', title: 'Algebra' });
    // U1-h: kein Knopf „Unterthemen öffnen“ mehr — Aufklappen lädt im selben Baum.
    expect(knopf(el, 'Unterthemen öffnen')).toBeUndefined();
    const link = leiste.querySelector('a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toBe('https://wirlernenonline.de/sammlung/algebra?bsid=s1');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');

    // Geometrie: erste Ebene ohne Kinder und ohne „mehr“ — tiefer gibt es nichts.
    items(el)[1].click();
    await f.whenStable();
    expect(leiste.getAttribute('aria-label')).toBe('Aktionen für Geometrie');
    expect(h.zweig).not.toHaveBeenCalled();
  });

  it('Knoten der zweiten Ebene ohne Adresse: kein Link; ein Klick aufs Kind klappt den Eltern nicht zu', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].click();
    await f.whenStable();
    const terme = items(el).find((i) => name(i) === 'Terme')!;
    terme.click();
    await f.whenStable();
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('true');
    expect(el.querySelector('.ui-themenbaum__aktionen a')).toBeNull();
  });

  it('Anzahl, „weitere“ und der Hinweis auf gekürzte Zweige sind sichtbar', async () => {
    const { f, el } = await render(BAUM);
    expect(items(el)[1].textContent).toContain('7 Inhalte');
    expect(items(el)[0].textContent).toContain('weitere');
    expect(el.querySelector('.ui-themenbaum__hinweis')?.textContent).toContain('Nicht alle Unterthemen');
    items(el)[0].click();
    await f.whenStable();
    expect(items(el)[1].textContent).toContain('12 Inhalte');
  });

  it('ohne Unterthemen: Leerzustand, Aktionen für die Sammlung selbst', async () => {
    const { el } = await render(manifest.beispiele[2].daten as UiThemenbaumDaten);
    expect(el.querySelector('[role="tree"]')).toBeNull();
    expect(el.querySelector('.ui-themenbaum__leer')?.textContent).toContain('keine Unterthemen');
    knopf(el, 'Inhalte anzeigen')!.click();
    expect(h.aktion).toHaveBeenCalledWith('sammlung', { nodeId: 'hhhh-8888', title: 'Optik' });
  });

  it('ohne Unterthemen und ohne Kennung: keine Aktionsleiste', async () => {
    const { el } = await render(v2([]));
    expect(el.querySelector('.ui-themenbaum__aktionen')).toBeNull();
  });

  // ── Review U1-e ────────────────────────────────────────────────────────

  const MEHR_OBEN = manifest.beispiele[3].daten as UiThemenbaumDaten;

  it('mehr Themen oben, als der Baum zeigt: Hinweis mit Link zur Sammlung in edu-sharing (Befund 2)', async () => {
    const { el } = await render(MEHR_OBEN);
    const hinweis = el.querySelector('.ui-themenbaum__hinweis--wurzel') as HTMLElement;
    expect(hinweis.textContent).toContain('Es gibt mehr Unterthemen, als hier stehen.');
    const link = hinweis.querySelector('a') as HTMLAnchorElement;
    expect(link.textContent?.trim()).toBe('Alle in edu-sharing ansehen');
    expect(link.getAttribute('href')).toBe(`${boerdi(MEHR_OBEN).wurzel_url}?bsid=s1`);
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
    // Ohne Kürzung oben kein solcher Hinweis.
    TestBed.resetTestingModule();
    const ohne = await render(BAUM);
    expect(ohne.el.querySelector('.ui-themenbaum__hinweis--wurzel')).toBeNull();
  });

  it('mehr Themen oben, ohne Adresse: Hinweis ohne Link; englisch', async () => {
    const { el } = await render(v2([['jjjj-0001', 'Mechanik']], { ...boerdi(MEHR_OBEN), wurzel_url: undefined }), 'en');
    const hinweis = el.querySelector('.ui-themenbaum__hinweis--wurzel') as HTMLElement;
    expect(hinweis.textContent).toContain('There are more subtopics than shown here.');
    expect(hinweis.querySelector('a')).toBeNull();
  });

  it('leerer Baum mit Adresse der Wurzel: „In edu-sharing öffnen“ für die Sammlung selbst', async () => {
    const { el } = await render(v2([], { ...boerdi(MEHR_OBEN), wurzel_mehr: undefined }, 'Physik'));
    const link = el.querySelector('.ui-themenbaum__aktionen a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toBe(`${boerdi(MEHR_OBEN).wurzel_url}?bsid=s1`);
  });

  it('Anzahl und „weitere“ gehören zur Beschreibung des Eintrags (Befund 4)', async () => {
    const { f, el } = await render(BAUM);
    const beschreibung = (item: HTMLElement) => (item.getAttribute('aria-describedby') ?? '')
      .split(' ').filter(Boolean).map((id) => document.getElementById(id)?.textContent?.trim());
    const [algebra, geometrie] = items(el);
    expect(beschreibung(algebra)).toEqual(['weitere']);
    expect(beschreibung(geometrie)).toEqual(['7 Inhalte']);
    items(el)[0].click();
    await f.whenStable();
    const [gleichungen, terme] = [...items(el)[0].querySelectorAll<HTMLElement>('[role="treeitem"]')];
    expect(beschreibung(gleichungen)).toEqual(['12 Inhalte']);
    expect(terme.hasAttribute('aria-describedby')).toBe(false);
  });

  it('Enter auf einem Eintrag ohne Kinder zeigt dessen Inhalte (Befund 12)', async () => {
    const { f, el } = await render(BAUM);
    items(el)[1].focus();                                  // Geometrie: ohne Kinder
    await taste(f, el, 'Enter');
    expect(h.aktion).toHaveBeenCalledWith('sammlung', { nodeId: 'eeee-5555', title: 'Geometrie' });
    // Mit Kindern klappt Enter (wie bisher) und ruft nichts.
    h.aktion.mockClear();
    items(el)[0].focus();
    await taste(f, el, 'Enter');
    expect(items(el)[0].getAttribute('aria-expanded')).toBe('true');
    expect(h.aktion).not.toHaveBeenCalled();
    // U1-h: ein Kind der zweiten Ebene hat unbekannte Unterthemen — Enter klappt es auf (lädt).
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'Enter');
    expect(h.zweig).toHaveBeenCalledWith('cccc-3333');
    expect(h.aktion).not.toHaveBeenCalled();
  });

  it('Enter auf einem Blatt während eines Zugs tut nichts', async () => {
    beschaeftigt.set(true);
    const { f, el } = await render(BAUM);
    items(el)[1].focus();
    await taste(f, el, 'Enter');
    expect(h.aktion).not.toHaveBeenCalled();
  });

  // Review U1 gesamt, Befund 6: `aria-disabled` statt `disabled` — fiel der Knopf beim Zugbeginn aus
  // der Tab-Reihenfolge, ging der Fokus verloren (WCAG 2.4.3).
  it('während eines Zugs ist „Inhalte anzeigen“ gesperrt (aria-disabled, bleibt fokussierbar) — Klick tut nichts', async () => {
    beschaeftigt.set(true);
    const { el } = await render(BAUM);
    const k = knopf(el, 'Inhalte anzeigen')!;
    expect(k.disabled).toBe(false);
    expect(k.getAttribute('aria-disabled')).toBe('true');
    k.click();
    expect(h.aktion).not.toHaveBeenCalled();
  });

  it('englische Texte', async () => {
    const { el } = await render(BAUM, 'en');
    expect(el.textContent).toContain('Subtopics of Mathematik');
    expect(knopf(el, 'Show contents')).toBeDefined();
    expect(items(el)[1].textContent).toContain('7 items');
    expect(el.querySelector('.ui-themenbaum__aktionen')?.getAttribute('aria-label')).toBe('Actions for Algebra');
  });

  it('die Element-Kennungen sind je Block eindeutig', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].click();
    await f.whenStable();
    const ids = [...el.querySelectorAll('[id]')].map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.every((id) => id.startsWith('tb-b0000001-'))).toBe(true);
  });
});

// ── U1-h: Unterthemen im selben Baum aufklappen ─────────────────────────

describe('UiThemenbaum — Nachladen im Baum (U1-h)', () => {
  /** Algebra auf, dann das Kind „Terme“ (unbekannte Unterthemen) aktiv. */
  async function termeAktiv() {
    const r = await render(BAUM);
    items(r.el)[0].focus();
    await taste(r.f, r.el, 'ArrowRight');                  // Algebra auf (lädt „weitere“)
    await taste(r.f, r.el, 'ArrowRight');                  // Gleichungen
    await taste(r.f, r.el, 'ArrowDown');                   // Terme
    return r;
  }

  function eintrag(el: HTMLElement, titel: string): HTMLElement {
    return items(el).find((i) => name(i) === titel)!;
  }

  function beschreibung(item: HTMLElement): string[] {
    return (item.getAttribute('aria-describedby') ?? '').split(' ').filter(Boolean)
      .map((id) => document.getElementById(id)?.textContent?.trim() ?? '');
  }

  function ansage(el: HTMLElement): string {
    return el.querySelector('[aria-live="polite"]')?.textContent?.trim() ?? '';
  }

  const ZWEIG = v2([
    ['x1', 'Klammern', {}, [['x2', 'Ausmultiplizieren']]],
    ['x3', 'Faktorisieren', { inhalte_anzahl: 4 }],
  ]);

  it('ein Knoten der zweiten Ebene ist aufklappbar; Aufklappen lädt über den Host, ohne Zug', async () => {
    const { f, el } = await termeAktiv();
    const terme = eintrag(el, 'Terme');
    expect(terme.getAttribute('aria-expanded')).toBe('false');
    await taste(f, el, 'ArrowRight');
    expect(h.zweig).toHaveBeenLastCalledWith('dddd-4444');
    expect(h.aktion).not.toHaveBeenCalled();
    // Lädt: busy am Eintrag, ein sichtbarer Hinweis, der Fokus bleibt.
    expect(terme.getAttribute('aria-expanded')).toBe('true');
    expect(terme.getAttribute('aria-busy')).toBe('true');
    expect(beschreibung(terme)).toContain('lädt …');
    expect(aktiv()).toBe('Terme');
  });

  it('die geladenen Unterthemen stehen im selben Baum: Ebene, Position, Größe; angesagt', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.find((o) => o.nodeId === 'dddd-4444')!.aufloesen(ZWEIG);
    await f.whenStable();

    const terme = eintrag(el, 'Terme');
    expect(terme.hasAttribute('aria-busy')).toBe(false);
    const gruppe = terme.querySelector(':scope > [role="group"]') as HTMLElement;
    const kinder = [...gruppe.querySelectorAll<HTMLElement>(':scope > [role="treeitem"]')];
    expect(kinder.map(name)).toEqual(['Klammern', 'Faktorisieren']);
    expect(kinder.map((k) => k.getAttribute('aria-level'))).toEqual(['3', '3']);
    expect(kinder.map((k) => k.getAttribute('aria-setsize'))).toEqual(['2', '2']);
    expect(kinder.map((k) => k.getAttribute('aria-posinset'))).toEqual(['1', '2']);
    expect(el.querySelectorAll('[role="tree"]').length).toBe(1);         // kein zweiter Baum
    expect(ansage(el)).toBe('2 Unterthemen von Terme geladen.');
    expect(aktiv()).toBe('Terme');
    expect(items(el).filter((i) => i.getAttribute('tabindex') === '0').map(name)).toEqual(['Terme']);
  });

  it('mitgelieferte Kinder stehen sofort da, ihr Zweig wird einmal still geprüft; ein Knoten ohne Kinder ist ein Blatt; tiefer wieder aufklappbar', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.aufloesen(ZWEIG);
    await f.whenStable();
    const aufrufe = h.zweig.mock.calls.length;

    await taste(f, el, 'ArrowRight');                      // in „Klammern“
    expect(aktiv()).toBe('Klammern');
    await taste(f, el, 'ArrowRight');                      // Klammern auf: Kinder sind bekannt
    expect(h.zweig.mock.calls.slice(aufrufe)).toEqual([['x1']]);
    const aus = eintrag(el, 'Ausmultiplizieren');
    expect(aus.getAttribute('aria-level')).toBe('4');
    expect(aus.getAttribute('aria-expanded')).toBe('false');            // unbekannt → aufklappbar
    expect(eintrag(el, 'Faktorisieren').hasAttribute('aria-expanded')).toBe(false);   // bekannt leer
  });

  // Nutzer 25.12.: ein Unterthema ohne Unterthemen sah erst aufklappbar aus und wurde beim Anklicken zum Blatt.
  describe('Pfeil und Zeichen eines Unterthemas erst, wenn feststeht, ob es aufklappbar ist', () => {
    const OPTIK = v2([['aaaa-1', 'Geometrische Optik', {}, [['bbbb-1', 'Ausbreitung'], ['bbbb-2', 'Reflexion']]]]);
    const GEPRUEFT = v2([['bbbb-1', 'Ausbreitung'], ['bbbb-2', 'Reflexion', {}, [['cccc-1', 'Spiegel']]]]);

    const ungewiss = (el: HTMLElement) => items(el).filter((i) => i.classList.contains('ui-themenbaum__eintrag--ungewiss')).map(name);

    async function geklickt() {
      const { f, el } = await render(OPTIK);
      items(el)[0].click();
      await f.whenStable();
      return { f, el };
    }

    it('die Titel stehen sofort; danach ist das Blatt von Anfang an eines und ein Klick ändert es nicht', async () => {
      const { f, el } = await geklickt();
      expect(h.zweig.mock.calls).toEqual([['aaaa-1']]);
      expect(items(el).map(name)).toEqual(['Geometrische Optik', 'Ausbreitung', 'Reflexion']);
      expect(ungewiss(el)).toEqual(['Ausbreitung', 'Reflexion']);
      expect(items(el)[0].hasAttribute('aria-busy')).toBe(false);       // still: kein „lädt …“

      await offene[0].aufloesen(GEPRUEFT);
      await f.whenStable();
      expect(ungewiss(el)).toEqual([]);
      expect(ansage(el)).toBe('');
      const blatt = eintrag(el, 'Ausbreitung');
      expect(blatt.hasAttribute('aria-expanded')).toBe(false);
      expect(eintrag(el, 'Reflexion').getAttribute('aria-expanded')).toBe('false');
      const vorher = blatt.querySelector('.ui-themenbaum__zeile')!.innerHTML;
      blatt.click();
      await f.whenStable();
      expect(eintrag(el, 'Ausbreitung').querySelector('.ui-themenbaum__zeile')!.innerHTML).toBe(vorher);
      expect(h.zweig).toHaveBeenCalledTimes(1);
    });

    for (const status of [403, 429, 502]) {
      it(`scheitert die Prüfung (${status}), gelten alle als aufklappbar — ohne Fehler, ohne neuen Versuch`, async () => {
        const { f, el } = await geklickt();
        await offene[0].ablehnen(status);
        await f.whenStable();
        expect(ungewiss(el)).toEqual([]);
        expect(eintrag(el, 'Ausbreitung').getAttribute('aria-expanded')).toBe('false');   // weiter unbekannt
        expect(el.textContent).not.toContain('nicht geladen');
        expect(knopf(el, 'Erneut laden')).toBeUndefined();
        expect(ansage(el)).toBe('');
        items(el)[0].click();
        await f.whenStable();
        items(el)[0].click();
        await f.whenStable();
        expect(h.zweig).toHaveBeenCalledTimes(1);
        expect(items(el).length).toBe(3);
      });
    }

    it('dauert es zu lange, gelten alle als aufklappbar; die späte Antwort gilt trotzdem', async () => {
      const uhr = vi.spyOn(globalThis, 'setTimeout');
      const { f, el } = await geklickt();
      const frist = uhr.mock.calls.find(([, ms]) => ms === 4000)![0] as () => void;
      uhr.mockRestore();
      expect(ungewiss(el).length).toBe(2);
      frist();
      await f.whenStable();
      expect(ungewiss(el)).toEqual([]);
      await offene[0].aufloesen(GEPRUEFT);
      await f.whenStable();
      expect(eintrag(el, 'Ausbreitung').hasAttribute('aria-expanded')).toBe(false);
    });
  });

  it('ohne Unterthemen wird der Knoten ein Blatt: Hinweis, Ansage, Enter zeigt dann die Inhalte', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.aufloesen(v2([]));
    await f.whenStable();

    const terme = eintrag(el, 'Terme');
    expect(terme.hasAttribute('aria-expanded')).toBe(false);
    expect(beschreibung(terme)).toContain('keine Unterthemen');
    expect(ansage(el)).toBe('Terme hat keine Unterthemen.');
    await taste(f, el, 'Enter');
    expect(h.aktion).toHaveBeenCalledWith('sammlung', { nodeId: 'dddd-4444', title: 'Terme' });
  });

  it('ein Fehler steht am Knoten; „Erneut laden“ und erneutes Aufklappen versuchen es noch einmal', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();

    const terme = eintrag(el, 'Terme');
    expect(terme.hasAttribute('aria-busy')).toBe(false);
    expect(beschreibung(terme)).toContain('nicht geladen');
    expect(ansage(el)).toBe('Die Unterthemen von Terme ließen sich nicht laden.');
    expect(aktiv()).toBe('Terme');

    knopf(el, 'Erneut laden')!.click();
    await f.whenStable();
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(2);
    await offene.at(-1)!.aufloesen(ZWEIG);
    await f.whenStable();
    expect(eintrag(el, 'Klammern')).toBeDefined();
    expect(knopf(el, 'Erneut laden')).toBeUndefined();

    // Erneutes Aufklappen nach einem Fehler lädt ebenso (hier ein tieferer Knoten).
    eintrag(el, 'Terme').focus();
    await taste(f, el, 'ArrowRight');                       // in Klammern
    await taste(f, el, 'ArrowRight');                       // auf
    await taste(f, el, 'ArrowRight');                       // in Ausmultiplizieren
    await taste(f, el, 'ArrowRight');                       // lädt
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    await taste(f, el, 'ArrowRight');                       // Review U1-h, 2: direkt der zweite Versuch
    expect(h.zweig.mock.calls.filter(([id]) => id === 'x2').length).toBe(2);
  });

  // Review U1-h, Befund 2: ohne bekannte Kinder schließt ein Fehler den Eintrag wieder — sonst
  // stünde aria-expanded="true" ohne Gruppe da, und Enter/Klick klappten zu statt neu zu laden.
  it('nach einem Fehler ist ein Knoten ohne bekannte Kinder zu; →, Enter und Klick versuchen es direkt neu', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    const terme = eintrag(el, 'Terme');
    expect(terme.getAttribute('aria-expanded')).toBe('false');
    expect(terme.querySelector('[role="group"]')).toBeNull();
    expect(beschreibung(terme)).toContain('nicht geladen');

    await taste(f, el, 'Enter');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(2);
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    expect(eintrag(el, 'Terme').getAttribute('aria-expanded')).toBe('false');

    eintrag(el, 'Terme').click();
    await f.whenStable();
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(3);
  });

  it('nach einem Fehler bleibt ein gekürzter Zweig mit mitgelieferten Kindern offen', async () => {
    const { f, el } = await termeAktiv();                   // Algebra („weitere“) lädt
    await offene.find((o) => o.nodeId === 'bbbb-2222')!.ablehnen(502);
    await f.whenStable();
    const algebra = eintrag(el, 'Algebra');
    expect(algebra.getAttribute('aria-expanded')).toBe('true');
    expect(eintrag(el, 'Terme')).toBeDefined();
    expect(beschreibung(algebra)).toContain('nicht geladen');
  });

  // Review U1-h, Befund 3: nur ein Fokus IM BAUM wird nach dem Laden zurückgeholt.
  it('wer während des Ladens in die Aktionsleiste geht, bleibt dort', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');                       // Terme lädt
    const knopfInhalte = knopf(el, 'Inhalte anzeigen')!;
    knopfInhalte.focus();
    await offene.at(-1)!.aufloesen(ZWEIG);
    await f.whenStable();
    expect(eintrag(el, 'Klammern')).toBeDefined();
    expect(document.activeElement).toBe(knopfInhalte);
  });

  // Review U1-h, Befund 4: ein Zweig, der einen Vorfahren wieder enthält, endet als Blatt.
  it('ein Kreis im Repositorium (Vorfahr im nachgeladenen Zweig) wird ein Blatt, kein Endlos-Baum', async () => {
    const { f, el } = await termeAktiv();
    await offene.find((o) => o.nodeId === 'bbbb-2222')!.aufloesen(v2([
      ['dddd-4444', 'Terme', { mehr: true }],
    ]));
    await f.whenStable();
    eintrag(el, 'Terme').focus();
    await taste(f, el, 'ArrowRight');                       // Terme lädt
    await offene.find((o) => o.nodeId === 'dddd-4444')!.aufloesen(v2([
      ['bbbb-2222', 'Algebra', {}, [['dddd-4444', 'Terme']]],
    ]));
    await f.whenStable();

    const wiederholt = items(el).filter((i) => name(i) === 'Algebra');
    expect(wiederholt.map((i) => i.getAttribute('aria-level'))).toEqual(['1', '3']);
    expect(wiederholt[1].hasAttribute('aria-expanded')).toBe(false);
    expect(wiederholt[1].querySelector('[role="group"]')).toBeNull();
    expect(items(el).length).toBe(4);                       // Algebra, Terme, Algebra, Geometrie
    await taste(f, el, 'ArrowRight');                       // in die Wiederholung
    expect(aktiv()).toBe('Algebra');
    const aufrufe = h.zweig.mock.calls.length;
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'Enter');                            // Blatt: zeigt die Inhalte
    expect(h.zweig.mock.calls.length).toBe(aufrufe);
    expect(h.aktion).toHaveBeenCalledWith('sammlung', { nodeId: 'bbbb-2222', title: 'Algebra' });
  });

  // Review U1-h, Befund 10: eigene Ansage bei 429; derselbe Text wird erneut angesagt.
  it('429: „zu viele Anfragen“ am Eintrag und angesagt; „Erneut laden“ bleibt', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(429);
    await f.whenStable();
    const terme = eintrag(el, 'Terme');
    expect(beschreibung(terme)).toContain('zu viele Anfragen – bitte kurz warten');
    expect(ansage(el)).toBe('Zu viele Anfragen – bitte kurz warten und die Unterthemen von Terme dann erneut laden.');
    expect(knopf(el, 'Erneut laden')).toBeDefined();
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(1);   // kein Selbstversuch
  });

  it('429 englisch', async () => {
    const { f, el } = await render(BAUM, 'en');
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(429);
    await f.whenStable();
    expect(beschreibung(eintrag(el, 'Algebra'))).toContain('too many requests – please wait a moment');
    expect(ansage(el)).toBe('Too many requests – please wait a moment, then retry loading the subtopics of Algebra.');
  });

  it('dieselbe Meldung zweimal: die Statuszeile wird dazwischen geleert (erneute Ansage)', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    const zeile = el.querySelector('[aria-live="polite"]') as HTMLElement;
    const texte: string[] = [];
    const beobachter = new MutationObserver(() => texte.push(zeile.textContent?.trim() ?? ''));
    beobachter.observe(zeile, { childList: true, characterData: true, subtree: true });

    knopf(el, 'Erneut laden')!.click();
    await f.whenStable();
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    expect(ansage(el)).toBe('');                            // erst geleert …
    await new Promise((r) => setTimeout(r, 150));           // … dann in einem eigenen Schritt gesetzt
    await f.whenStable();
    beobachter.disconnect();
    expect(texte).toEqual(['', 'Die Unterthemen von Terme ließen sich nicht laden.']);
  });

  it('403 (hier nicht angeboten): kein neuer Versuch, der Knoten bleibt ohne Auf/Zu', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(403);
    await f.whenStable();
    const terme = eintrag(el, 'Terme');
    expect(terme.hasAttribute('aria-expanded')).toBe(false);
    expect(knopf(el, 'Erneut laden')).toBeUndefined();
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(1);
  });

  for (const status of [404, 422]) {
    it(`R3-d: ${status} (Sitzung weg bzw. keine gültige Kennung): kein „Erneut laden“`, async () => {
      const { f, el } = await termeAktiv();
      await taste(f, el, 'ArrowRight');
      await offene.at(-1)!.ablehnen(status);
      await f.whenStable();
      expect(knopf(el, 'Erneut laden')).toBeUndefined();
    });
  }

  it('während des Ladens löst ein zweites Aufklappen keinen zweiten Abruf aus', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowLeft');
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(1);
  });

  it('„weitere“: die bekannten Kinder stehen sofort, die volle Liste ersetzt sie; der Fokus bleibt beim selben Thema', async () => {
    const { f, el } = await termeAktiv();                   // Algebra lädt seit dem Aufklappen
    expect(h.zweig).toHaveBeenCalledWith('bbbb-2222');
    expect(eintrag(el, 'Algebra').getAttribute('aria-busy')).toBe('true');
    expect(aktiv()).toBe('Terme');

    await offene.find((o) => o.nodeId === 'bbbb-2222')!.aufloesen(v2([
      ['zz-1', 'Bruchterme'], ['cccc-3333', 'Gleichungen', { inhalte_anzahl: 12 }],
      ['dddd-4444', 'Terme'],
    ]));
    await f.whenStable();

    const algebra = eintrag(el, 'Algebra');
    const kinder = [...algebra.querySelectorAll<HTMLElement>(':scope > [role="group"] > [role="treeitem"]')];
    expect(kinder.map(name)).toEqual(['Bruchterme', 'Gleichungen', 'Terme']);
    expect(kinder.map((k) => k.getAttribute('aria-setsize'))).toEqual(['3', '3', '3']);
    expect(beschreibung(algebra)).not.toContain('weitere');                // jetzt vollständig
    expect(aktiv()).toBe('Terme');
    expect(eintrag(el, 'Terme').getAttribute('aria-posinset')).toBe('3');
    expect(items(el).filter((i) => i.getAttribute('tabindex') === '0').map(name)).toEqual(['Terme']);
    expect(ansage(el)).toBe('3 Unterthemen von Algebra geladen.');
  });

  // Review UE-E, Befund 5: eine Sammlung kann unter zwei Themen hängen — die Auswahl sprang zur ersten
  it('dieselbe Sammlung zweimal im Baum: nach dem Nachladen bleibt die gewählte Stelle', async () => {
    const doppelt: Kurz = ['eeee-5555', 'Brüche'];
    const { f, el } = await render(v2([
      ['aaaa-0001', 'Zahlen', {}, [doppelt]],
      ['aaaa-0002', 'Rechnen', {}, [['aaaa-0003', 'Runden'], doppelt]],
    ], boerdi(BAUM), 'Mathematik'));
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');                        // Zahlen auf
    await taste(f, el, 'End');
    await taste(f, el, 'ArrowRight');                        // Rechnen auf
    await taste(f, el, 'End');                               // die zweite Stelle
    const gewaehlt = () => items(el).findIndex((i) => i.getAttribute('aria-selected') === 'true');
    expect(gewaehlt()).toBe(4);
    await taste(f, el, 'ArrowRight');                        // lädt
    await offene.at(-1)!.aufloesen(v2([]));
    await f.whenStable();
    expect(gewaehlt()).toBe(4);
    expect(document.activeElement).toBe(items(el)[4]);
  });

  it('bleibt ein Zweig nach dem Laden gekürzt, bleibt „weitere“ — ohne neuen Abruf', async () => {
    const { f, el } = await termeAktiv();
    await offene.find((o) => o.nodeId === 'bbbb-2222')!.aufloesen(v2([['cccc-3333', 'Gleichungen']], { wurzel_mehr: true }));
    await f.whenStable();
    const algebra = eintrag(el, 'Algebra');
    expect(beschreibung(algebra)).toContain('weitere');
    algebra.focus();
    await taste(f, el, 'ArrowLeft');
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'bbbb-2222').length).toBe(1);
  });

  it('Tiefe: ab Ebene 8 wird nicht mehr nachgeladen (dann bleibt „In edu-sharing öffnen“)', async () => {
    const { f, el } = await termeAktiv();
    // Jeder Zweig liefert eine Ebene mit Kind (zwei Ebenen je Abruf).
    let n = 0;
    async function naechsteEbene() {
      n += 1;
      await taste(f, el, 'ArrowRight');                    // aufklappen → lädt
      await offene.at(-1)!.aufloesen(v2([[`t${n}`, `T${n}`, {}, [[`u${n}`, `U${n}`]]]]));
      await f.whenStable();
      await taste(f, el, 'ArrowRight');                    // in T
      await taste(f, el, 'ArrowRight');                    // T auf (bekannt)
      await taste(f, el, 'ArrowRight');                    // in U
    }
    await naechsteEbene();                                  // Terme (2) → T1 (3), U1 (4)
    await naechsteEbene();                                  // U1 → T2 (5), U2 (6)
    await naechsteEbene();                                  // U2 → T3 (7), U3 (8)
    const u3 = eintrag(el, 'U3');
    expect(aktiv()).toBe('U3');
    expect(u3.getAttribute('aria-level')).toBe('8');
    expect(u3.hasAttribute('aria-expanded')).toBe(false);
    const aufrufe = h.zweig.mock.calls.length;
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.length).toBe(aufrufe);
  });

  // Review U1-h, Befund 6: ein gekürzter Knoten auf Ebene 7 lädt Kinder mit eigenen Kindern —
  // sichtbar bleibt trotzdem höchstens Ebene 8.
  it('Tiefe: höchstens Ebene 8 ist sichtbar, auch wenn ein Zweig tiefere Kinder mitbringt', async () => {
    const { f, el } = await termeAktiv();
    let n = 0;
    async function naechsteEbene(zweig?: Record<string, unknown>) {
      n += 1;
      await taste(f, el, 'ArrowRight');                    // aufklappen → lädt
      await offene.at(-1)!.aufloesen(zweig ?? v2([[`t${n}`, `T${n}`, {}, [[`u${n}`, `U${n}`]]]]));
      await f.whenStable();
      await taste(f, el, 'ArrowRight');                    // in T
    }
    await naechsteEbene();                                  // T1 (3)
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowRight');                       // U1 (4)
    await naechsteEbene();                                  // T2 (5)
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowRight');                       // U2 (6)
    await naechsteEbene(v2([['t3', 'T3', { mehr: true }, [['u3', 'U3']]]]));
    expect(aktiv()).toBe('T3');                             // Ebene 7, gekürzt
    await taste(f, el, 'ArrowRight');                       // auf: lädt die volle Liste
    expect(h.zweig).toHaveBeenLastCalledWith('t3');
    await offene.at(-1)!.aufloesen(v2([['v', 'V', {}, [['w', 'W']]]]));
    await f.whenStable();

    const v = eintrag(el, 'V');
    expect(v.getAttribute('aria-level')).toBe('8');
    expect(v.hasAttribute('aria-expanded')).toBe(false);
    await taste(f, el, 'ArrowRight');                       // in V
    expect(aktiv()).toBe('V');
    await taste(f, el, 'ArrowRight');
    expect(el.querySelector('[aria-level="9"]')).toBeNull();
    expect(eintrag(el, 'W')).toBeUndefined();
  });

  it('eine Ansage-Zeile für Vorleser ist da (höflich), anfangs leer', async () => {
    const { el } = await render(BAUM);
    const zeile = el.querySelector('[aria-live="polite"]') as HTMLElement;
    expect(zeile.getAttribute('role')).toBe('status');
    expect(zeile.textContent?.trim()).toBe('');
  });

  it('englische Texte beim Laden, Fehler und Ergebnis', async () => {
    const { f, el } = await render(BAUM, 'en');
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowDown');                        // Terme
    await taste(f, el, 'ArrowRight');
    expect(beschreibung(eintrag(el, 'Terme'))).toContain('loading …');
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();
    expect(ansage(el)).toBe('The subtopics of Terme could not be loaded.');
    knopf(el, 'Retry loading')!.click();
    await offene.at(-1)!.aufloesen(v2([['x1', 'Klammern']]));
    await f.whenStable();
    expect(ansage(el)).toBe('1 subtopic of Terme loaded.');
  });

  it('die Element-Kennungen bleiben auch tief unten je Block eindeutig', async () => {
    const { f, el } = await termeAktiv();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.aufloesen(ZWEIG);
    await f.whenStable();
    await taste(f, el, 'ArrowRight');
    await taste(f, el, 'ArrowRight');
    const ids = [...el.querySelectorAll('[id]')].map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.every((id) => id.startsWith('tb-b0000001-'))).toBe(true);
  });
});

describe('UiThemenbaum — Bestand und Entwurf (Paket U2)', () => {
  const knopf = (el: HTMLElement, text: string) =>
    [...el.querySelectorAll<HTMLButtonElement>('button')].find((b) => b.textContent?.trim() === text);

  it('sagt im Kopf „Aus edu-sharing“ — der Bestand sieht nie aus wie ein Entwurf', async () => {
    const { el } = await render(BAUM);
    expect(el.querySelector('.ui-themenbaum__marke')?.textContent).toBe('Aus edu-sharing');
    TestBed.resetTestingModule();
    const en = await render(BAUM, 'en');
    expect(en.el.querySelector('.ui-themenbaum__marke')?.textContent).toBe('From edu-sharing');
  });

  it('„Als Entwurf bearbeiten“ öffnet die Wurzel als Entwurf (Host-Aktion)', async () => {
    const { el } = await render(BAUM);
    knopf(el, 'Als Entwurf bearbeiten')!.click();
    expect(h.aktion).toHaveBeenCalledWith('alsEntwurf', { nodeId: 'aaaa-1111', title: 'Mathematik' });
  });

  it('ohne Wurzel keine Brücke; während eines Zugs gesperrt', async () => {
    const ohne = await render(manifest.beispiele[1].daten as UiThemenbaumDaten);
    expect(knopf(ohne.el, 'Als Entwurf bearbeiten')).toBeUndefined();
    // Review U2, Befund 9: ohne Erlaubnis des Backends (Entwurf im Studio aus) kein Knopf.
    TestBed.resetTestingModule();
    const aus = await render(v2([['bbbb-2222', 'Algebra']], { ...boerdi(BAUM), entwurf_moeglich: false }, 'Mathematik'));
    expect(knopf(aus.el, 'Als Entwurf bearbeiten')).toBeUndefined();
    TestBed.resetTestingModule();
    beschaeftigt.set(true);
    const { el } = await render(BAUM);
    const b = knopf(el, 'Als Entwurf bearbeiten')!;
    expect(b.getAttribute('aria-disabled')).toBe('true');
    b.click();
    expect(h.aktion).not.toHaveBeenCalled();
  });
});

// Plan 2026-12-25, EF-C: Block-Daten und Zweige sind Bäume v2
describe('UiThemenbaum — Format v2 (EF-C)', () => {
  const texte = (el: HTMLElement) => Object.fromEntries(items(el).map((i) => [name(i),
    (i.getAttribute('aria-describedby') ?? '').split(' ').filter(Boolean).map((id) => document.getElementById(id)?.textContent?.trim())]));
  const algebraAuf = async () => {
    const r = await render(v2([
      ['w1', 'Algebra', { inhalte_anzahl: 70, mehr: true }], ['w2', 'Geometrie', { inhalte_anzahl: 0, mehr: true }],
    ], {}, 'Mathematik'));
    r.el.querySelector<HTMLElement>('[role="treeitem"]')!.click();
    await r.f.whenStable();
    return r;
  };

  it('Angaben gelten je Antwort: jeder Zweig beginnt wieder bei k1 und trifft nur seine eigenen Punkte', async () => {
    const { f, el } = await algebraAuf();
    await offene.at(-1)!.aufloesen(v2([['z1', 'Terme', { inhalte_anzahl: 12 }], ['z2', 'Gleichungen']]));
    await f.whenStable();
    items(el).at(-1)!.click();                              // Geometrie: zweiter Zweig, wieder k1 und k2
    await f.whenStable();
    await offene.at(-1)!.aufloesen(v2([['z3', 'Dreiecke'], ['z4', 'Kreise', { nicht_lesbar: 'gesperrt', url: 'https://x.test/kreise' }]]));
    await f.whenStable();
    expect(texte(el)).toEqual({
      Algebra: ['70 Inhalte'], Terme: ['12 Inhalte'], Gleichungen: [],
      Geometrie: ['0 Inhalte'], Dreiecke: [], Kreise: ['Unterthemen nicht zugänglich'],
    });
    items(el).at(-1)!.click();
    await f.whenStable();
    expect(el.querySelector('.ui-themenbaum__aktionen a')?.getAttribute('href')).toBe('https://x.test/kreise?bsid=s1');
  });

  it('unbrauchbare Einträge eines Zweigs fallen weg, auch auf der zweiten Ebene', async () => {
    const { f, el } = await algebraAuf();
    const gut = { key: 'k1', title: 'Terme', nodeId: 'z1' };
    await offene.at(-1)!.aufloesen({ collection: [null, 'x', { key: 'k2', title: 'Ohne Kennung' }, { key: 'k3', title: 3, nodeId: 'z3' },
      { ...gut, subcollections: [null, { key: 'k1-1', title: 'Brüche', nodeId: 'z4' }, { title: 'Ohne Schlüssel', nodeId: 'z5' }] }] });
    await f.whenStable();
    items(el).find((i) => name(i) === 'Terme')!.click();
    await f.whenStable();
    expect(items(el).map(name)).toEqual(['Algebra', 'Terme', 'Brüche', 'Geometrie']);
  });

  for (const [was, antwort] of [['ohne Liste', { metadata: { title: '' } }], ['in der alten Form', { knoten: [{ id: 'z1', titel: 'Terme' }] }]] as const) {
    it(`eine Antwort ${was} ist ein Ladefehler, kein leerer Zweig`, async () => {
      const { f, el } = await algebraAuf();
      await offene.at(-1)!.aufloesen(antwort);
      await f.whenStable();
      expect(texte(el)['Algebra']).toContain('nicht geladen');
      expect(knopf(el, 'Erneut laden')).toBeDefined();
    });
  }
});

describe('UiThemenbaum — nicht lesbare Zweige (N5)', () => {
  const NICHT_LESBAR = manifest.beispiele.find((b) => b.titel === 'Unterthemen nicht lesbar')!.daten as UiThemenbaumDaten;

  function eintrag(el: HTMLElement, titel: string): HTMLElement {
    return items(el).find((i) => name(i) === titel)!;
  }

  function beschreibung(item: HTMLElement): string[] {
    return (item.getAttribute('aria-describedby') ?? '').split(' ').filter(Boolean)
      .map((id) => document.getElementById(id)?.textContent?.trim() ?? '');
  }

  function ansage(el: HTMLElement): string {
    return el.querySelector('[aria-live="polite"]')?.textContent?.trim() ?? '';
  }

  it('Ausfall: der Hinweis steht am Thema und gehört zu seiner Beschreibung; Aufklappen lädt erneut', async () => {
    const { f, el } = await render(NICHT_LESBAR);
    const chemie = eintrag(el, 'Organische Chemie');
    expect(beschreibung(chemie)).toContain('Unterthemen gerade nicht lesbar – Aufklappen lädt neu');
    expect(chemie.getAttribute('aria-expanded')).toBe('false');     // aufklappbar: ein neuer Versuch lohnt

    chemie.focus();
    await taste(f, el, 'ArrowRight');
    expect(h.zweig).toHaveBeenCalledWith('mmmm-0004');
    await offene.at(-1)!.aufloesen(v2([['p1', 'Alkane']]));
    await f.whenStable();
    expect(eintrag(el, 'Alkane')).toBeDefined();
    expect(beschreibung(eintrag(el, 'Organische Chemie'))).not.toContain('Unterthemen gerade nicht lesbar – Aufklappen lädt neu');
  });

  it('abgelehnt: der Hinweis steht am Thema; kein Auf/Zu, kein Abruf, kein „Erneut laden“', async () => {
    const { f, el } = await render(NICHT_LESBAR);
    const intern = eintrag(el, 'Redaktion intern');
    expect(beschreibung(intern)).toContain('Unterthemen nicht zugänglich');
    expect(intern.hasAttribute('aria-expanded')).toBe(false);

    intern.focus();
    await taste(f, el, 'ArrowRight');
    expect(h.zweig).not.toHaveBeenCalled();
    expect(knopf(el, 'Erneut laden')).toBeUndefined();
  });

  it('ein Thema ohne Kennzeichen bleibt, wie es war', async () => {
    const { el } = await render(NICHT_LESBAR);
    const saeuren = eintrag(el, 'Säuren und Basen');
    expect(saeuren.hasAttribute('aria-describedby')).toBe(false);
    expect(saeuren.hasAttribute('aria-expanded')).toBe(false);
  });

  it('beim Aufklappen abgelehnt: Hinweis und Ansage, kein „Erneut laden“, kein zweiter Abruf', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');                       // Algebra auf
    await taste(f, el, 'ArrowRight');                       // Gleichungen
    await taste(f, el, 'ArrowDown');                        // Terme
    await taste(f, el, 'ArrowRight');                       // lädt
    await offene.at(-1)!.aufloesen(v2([], { nicht_lesbar: 'gesperrt' }));
    await f.whenStable();

    const terme = eintrag(el, 'Terme');
    expect(beschreibung(terme)).toContain('Unterthemen nicht zugänglich');
    expect(terme.hasAttribute('aria-expanded')).toBe(false);
    expect(ansage(el)).toBe('Die Unterthemen von Terme sind nicht zugänglich.');
    expect(knopf(el, 'Erneut laden')).toBeUndefined();
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'dddd-4444').length).toBe(1);
  });

  it('Ausfall, und das Nachladen scheitert wieder: „nicht geladen“ mit „Erneut laden“; der nächste Versuch lädt', async () => {
    // Review N5, Befund 7: die Notiz behauptete den Pfad, kein Test belegte ihn.
    const { f, el } = await render(NICHT_LESBAR);
    eintrag(el, 'Organische Chemie').focus();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(502);
    await f.whenStable();

    const chemie = eintrag(el, 'Organische Chemie');
    expect(beschreibung(chemie)).toContain('nicht geladen');
    expect(chemie.getAttribute('aria-expanded')).toBe('false');
    expect(knopf(el, 'Erneut laden')).toBeDefined();

    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'mmmm-0004').length).toBe(2);
    await offene.at(-1)!.aufloesen(v2([['p1', 'Alkane']]));
    await f.whenStable();
    expect(eintrag(el, 'Alkane')).toBeDefined();
  });

  it('Ausfall, und das Nachladen meldet „nicht angeboten“ (403): kein weiterer Abruf', async () => {
    const { f, el } = await render(NICHT_LESBAR);
    eintrag(el, 'Organische Chemie').focus();
    await taste(f, el, 'ArrowRight');
    await offene.at(-1)!.ablehnen(403);
    await f.whenStable();
    await taste(f, el, 'ArrowRight');
    expect(h.zweig.mock.calls.filter(([id]) => id === 'mmmm-0004').length).toBe(1);
    expect(knopf(el, 'Erneut laden')).toBeUndefined();
  });

  it('eine Ablehnung ohne Liste gilt auch (Reihenfolge der Prüfung)', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');                       // Algebra auf
    await taste(f, el, 'ArrowRight');                       // Gleichungen
    await taste(f, el, 'ArrowDown');                        // Terme
    await taste(f, el, 'ArrowRight');                       // lädt
    await offene.at(-1)!.aufloesen({ metadata: v2([], { nicht_lesbar: 'gesperrt' }).metadata });
    await f.whenStable();
    expect(beschreibung(eintrag(el, 'Terme'))).toContain('Unterthemen nicht zugänglich');
    expect(knopf(el, 'Erneut laden')).toBeUndefined();
  });

  it('Kennzeichen auf der zweiten Ebene und in einem nachgeladenen Zweig', async () => {
    const zweiEbenen = v2([['q1', 'Stoffe', {}, [
      ['q2', 'Metalle', { nicht_lesbar: 'ausfall' }],
      ['q3', 'Salze', { nicht_lesbar: 'gesperrt' }],
    ]]], {}, 'Chemie');
    const { f, el } = await render(zweiEbenen);
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');                       // Stoffe auf
    expect(beschreibung(eintrag(el, 'Metalle'))).toContain('Unterthemen gerade nicht lesbar – Aufklappen lädt neu');
    expect(beschreibung(eintrag(el, 'Salze'))).toContain('Unterthemen nicht zugänglich');
    expect(eintrag(el, 'Salze').hasAttribute('aria-expanded')).toBe(false);

    await taste(f, el, 'ArrowRight');                       // Metalle
    await taste(f, el, 'ArrowRight');                       // lädt neu
    expect(h.zweig).toHaveBeenCalledWith('q2');
    await offene.at(-1)!.aufloesen(v2([['q4', 'Edelmetalle', { nicht_lesbar: 'gesperrt' }]]));
    await f.whenStable();
    expect(beschreibung(eintrag(el, 'Edelmetalle'))).toContain('Unterthemen nicht zugänglich');
  });

  it('englische Texte', async () => {
    const { el } = await render(NICHT_LESBAR, 'en');
    expect(beschreibung(eintrag(el, 'Organische Chemie'))).toContain('subtopics could not be read just now – expand to retry');
    expect(beschreibung(eintrag(el, 'Redaktion intern'))).toContain('subtopics not accessible');
  });
});

// Plan 2026-12-24, UE-B: dieselbe Optik wie der Themenbaum-Entwurf, das Repository heißt edu-sharing
describe('UiThemenbaum — wie der Entwurf (UE-B)', () => {
  const PUNKTE: Kurz[] = [['m', 'Mechanik', { inhalte_anzahl: 3 }], ['o', 'Optik']];
  const portal = (kopf: BoerdiAngaben = {}, punkte = PUNKTE) => v2(punkte, {
    wurzel_wlo_id: 'aaaa-1111', wurzel_url: 'https://wirlernenonline.de/physik', entwurf_moeglich: true, ...kopf,
  }, 'Physik');
  const angaben = (el: HTMLElement) => el.querySelector('.ui-themenbaum__angaben')?.textContent?.trim();
  const hinweise = (el: HTMLElement) => [...el.querySelectorAll('.ui-themenbaum__hinweis')]
    .map((p) => p.textContent?.replace(/\s+/g, ' ').trim());

  function alleTexte(wert: unknown): string[] {
    if (typeof wert === 'string') return [wert];
    if (typeof wert === 'function') {
      return [0, 1, 2].flatMap((n) => [wert('X', n > 1), wert(n, 'X'), wert(n > 0, n > 1)]).flatMap(alleTexte);
    }
    return wert && typeof wert === 'object' ? Object.values(wert).flatMap(alleTexte) : [];
  }

  it('UE-1: kein sichtbarer Text nennt WLO (de/en)', () => {
    for (const sprache of ['de', 'en'] as const) {
      const saetze = alleTexte(TEXTE[sprache]);
      expect(saetze.length).toBeGreaterThan(20);
      expect(saetze.filter((s) => /WLO|WirLernenOnline/.test(s))).toEqual([]);
      expect(saetze.some((s) => s.includes('edu-sharing'))).toBe(true);
    }
  });

  it('unter dem Kopf steht die Zahl der gezeigten Themen — gibt es oben mehr, sagt sie es', async () => {
    const faelle: [UiThemenbaumDaten, 'de' | 'en', string | undefined][] = [
      [portal(), 'de', '2 Themen'], [portal({}, PUNKTE.slice(1)), 'de', '1 Thema'], [portal({ wurzel_mehr: true }), 'de', 'Mehr als 2 Themen'],
      [portal(), 'en', '2 topics'], [portal({ wurzel_mehr: true }), 'en', 'More than 2 topics'], [portal({}, []), 'de', undefined],
    ];
    for (const [daten, sprache, soll] of faelle) {
      const { el } = await render(daten, sprache);
      expect(angaben(el)).toBe(soll);
      TestBed.resetTestingModule();
      el.remove();
    }
  });

  it('Reihenfolge: Baum, Aktionen zum gewählten Thema, Hinweis, zuletzt „Als Entwurf bearbeiten“', async () => {
    const { el } = await render(portal({ wurzel_mehr: true }));
    const teile = ['.ui-themenbaum__kopf', '.ui-themenbaum__angaben', '[role="tree"]', '.ui-themenbaum__aktionen',
      '.ui-themenbaum__hinweis', '.ui-themenbaum__leise'].map((s) => el.querySelector(s)!);
    for (let i = 1; i < teile.length; i += 1) {
      expect(teile[i - 1].compareDocumentPosition(teile[i]) & Node.DOCUMENT_POSITION_FOLLOWING, `Teil ${i}`).toBeTruthy();
    }
    expect(teile.at(-1)!.textContent?.trim()).toBe('Als Entwurf bearbeiten');
  });

  it('höchstens EIN Hinweis; der Link zu allen Themen steht auch bei gekürzten Zweigen', async () => {
    const LINK = 'Alle in edu-sharing ansehen';
    const faelle: [BoerdiAngaben, string[]][] = [
      [{}, []],
      [{ wurzel_mehr: true }, [`Es gibt mehr Unterthemen, als hier stehen. ${LINK}`]],
      [{ gekuerzt: true }, [`Nicht alle Unterthemen passen in diese Übersicht. Zweige mit „weitere“ laden beim Aufklappen mehr. ${LINK}`]],
      [{ wurzel_mehr: true, gekuerzt: true }, [`Es gibt mehr Unterthemen, als hier stehen. Zweige mit „weitere“ laden beim Aufklappen mehr. ${LINK}`]],
      [{ gekuerzt: true, wurzel_url: undefined }, ['Nicht alle Unterthemen passen in diese Übersicht. Zweige mit „weitere“ laden beim Aufklappen mehr.']],
    ];
    for (const [mehr, soll] of faelle) {
      const { el } = await render(portal(mehr));
      expect(hinweise(el)).toEqual(soll);
      TestBed.resetTestingModule();
      el.remove();
    }
  });

  it('nur lesen: kein „Als Entwurf bearbeiten“, der Baum bleibt bedienbar', async () => {
    const { el } = await render(portal(), 'de', true);
    expect(el.querySelector('.ui-themenbaum__leise')).toBeNull();
    expect(items(el)).toHaveLength(2);
  });

  // Der Baum rollt in sich: die Tastatur bringt die Zeile ins Bild (nur so weit wie nötig), der Fokus selbst
  // rollt nichts — der Browser rollte sonst den ganzen Zweig samt Kindern in die Mitte.
  it('Pfeiltasten: Fokus ohne Rollen, dann die Zeile (nicht der ganze Zweig) knapp ins Bild', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    const gerollt: [string, unknown][] = [];
    for (const z of el.querySelectorAll<HTMLElement>('.ui-themenbaum__zeile')) {
      z.scrollIntoView = (o) => { gerollt.push([z.className, o]); };
    }
    const fokus = vi.spyOn(items(el)[1], 'focus');
    await taste(f, el, 'ArrowDown');
    expect(fokus).toHaveBeenCalledWith({ preventScroll: true });
    expect(gerollt).toEqual([['ui-themenbaum__zeile', { block: 'nearest', inline: 'nearest' }]]);
    expect(aktiv()).toBe('Geometrie');
  });

  it('nach dem Nachladen rollt nur der Baum, nie der Chat', async () => {
    const { f, el } = await render(BAUM);
    items(el)[0].focus();
    await taste(f, el, 'ArrowRight');
    const gerollt = vi.fn();
    HTMLElement.prototype.scrollIntoView = gerollt;
    try {
      await offene.at(-1)!.aufloesen(v2([['cccc-3333', 'Gleichungen']]));
      await f.whenStable();
      expect(aktiv()).toBe('Algebra');
      expect(gerollt).not.toHaveBeenCalled();
    } finally {
      delete (HTMLElement.prototype as Partial<HTMLElement>).scrollIntoView;
    }
  });
});

describe('ui_themenbaum — Schreibrichtung fremder Titel', () => {
  it('Titel und Ziel mit dir="auto", der Name der Überschrift in <bdi>', async () => {
    const { el } = await render(v2([['n1', 'جبر']], { wurzel_wlo_id: 'w' }, 'رياضيات'));
    const titel = el.querySelector<HTMLElement>('.ui-themenbaum__titel')!;
    expect([titel.textContent, titel.dir]).toEqual(['جبر', 'auto']);
    const ziel = el.querySelector<HTMLElement>('.ui-themenbaum__ziel')!;
    expect([ziel.textContent, ziel.dir]).toEqual(['جبر', 'auto']);
    const kopf = el.querySelector('.ui-themenbaum__kopf')!;
    expect(kopf.querySelector('bdi')?.textContent).toBe('رياضيات');
    expect(kopf.textContent).toContain('Unterthemen von رياضيات');
  });

  it('ohne Titel nur „Unterthemen“, kein leeres <bdi>', async () => {
    const { el } = await render(v2([['n1', 'A']]), 'en');
    const kopf = el.querySelector('.ui-themenbaum__kopf')!;
    expect(kopf.lastElementChild?.textContent?.trim()).toBe('Subtopics');
    expect(kopf.querySelector('bdi')).toBeNull();
  });
});
