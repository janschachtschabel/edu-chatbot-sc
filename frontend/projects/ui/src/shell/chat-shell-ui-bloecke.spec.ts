import { provideZonelessChangeDetection } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { UiBlock } from '@boerdi/ui-module';

import { ChatMessage, UiInfo } from '../grouping/message-types';
import { DE } from '../i18n/de';
import { EN } from '../i18n/en';
import { createTranslator } from '../i18n/dictionary';
import { ChatShellComponent } from './chat-shell.component';

/**
 * Paket U1-a: Die Shell zeigt die UI-Blöcke einer Antwort über den einen Platzhalter — live wie
 * nach dem Neuladen steht `ui.ui_bloecke` an der Nachricht. Ohne registriertes Modul erscheint
 * die Textfassung (`ui_noch_nicht_da`); seit U1-b steht der Inhaltsrahmen im Register.
 */
const DE_T = createTranslator(DE, DE);

function make(): { c: ChatShellComponent; f: ComponentFixture<ChatShellComponent>; el: HTMLElement } {
  const f = TestBed.createComponent(ChatShellComponent);
  const c = f.componentInstance;
  f.componentRef.setInput('translate', DE_T);
  f.detectChanges();
  store(c).set([]);
  f.detectChanges();
  return { c, f, el: f.nativeElement as HTMLElement };
}

function store(c: ChatShellComponent) {
  return (c as unknown as {
    _store: { addBotMessage: (...args: unknown[]) => string; set: (m: ChatMessage[]) => void };
  })._store;
}

const BLOCK: UiBlock = {
  block_id: 'b0000001', modul: 'ui_noch_nicht_da', version: 1, art: 'anzeigen',
  daten: {}, text: 'Die Textfassung des Blocks', status: 'nur_anzeige',
};

describe('ChatShellComponent — UI-Blöcke', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  it('zeigt die Blöcke einer Antwort (hier als Textfassung)', () => {
    const { c, f, el } = make();
    const ui: UiInfo = { ui_bloecke: [BLOCK] };
    store(c).addBotMessage('Antwort', false, [], undefined, ui);
    f.detectChanges();
    expect(el.querySelector('boerdi-ui-bloecke')).not.toBeNull();
    expect(el.querySelector('.ui-block')?.textContent).toContain('Die Textfassung des Blocks');
  });

  it('ohne Blöcke kein Platzhalter', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [], undefined, {});
    f.detectChanges();
    expect(el.querySelector('boerdi-ui-bloecke')).toBeNull();
  });
});

describe('ChatShellComponent — Inhaltsrahmen (U1-b)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  it('zeigt das echte Modul aus dem Register und keine zweite Druckleiste', () => {
    const { c, f, el } = make();
    const rahmen: UiBlock = {
      block_id: 'b0000002', modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen',
      daten: { titel: 'Lernpfad Brüche', art: 'lernpfad', markdown: '### Schritt 1\nErkennen' },
      text: '### Schritt 1\nErkennen', status: 'nur_anzeige',
    };
    store(c).addBotMessage('> **Lernpfad: Brüche', false, [], undefined, { ui_bloecke: [rahmen] });
    f.detectChanges();
    expect(el.querySelector('.inline-document__title')?.textContent?.trim()).toBe('Lernpfad Brüche');
    expect(el.querySelector('.lp-print-bar')).toBeNull();
  });
});

describe('ChatShellComponent — Linkbox (U1-c1)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  const LINKS = [{ title: 'WLO', url: 'https://wirlernenonline.de/' }];
  const LINKBOX: UiBlock = {
    block_id: 'b0000003', modul: 'ui_linkbox', version: 1, art: 'anzeigen',
    daten: { links: [{ titel: 'WLO', url: 'https://wirlernenonline.de/' }] },
    text: '- [WLO](https://wirlernenonline.de/)', status: 'nur_anzeige',
  };
  const KARTE = { node_id: 'c1', title: 'Sammlung Optik', node_type: 'collection' } as never;

  it('mit Linkbox-Block genau EINE Webseiten-Box — nach den Trefferboxen', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE], undefined, { ui_bloecke: [LINKBOX] },
      null, undefined, LINKS);
    f.detectChanges();
    const boxen = el.querySelectorAll('.result-group--web');
    expect(boxen.length).toBe(1);
    expect(boxen[0].closest('ui-linkbox')).not.toBeNull();
    const gruppen = el.querySelector('boerdi-result-groups')!;
    const linkbox = el.querySelector('ui-linkbox')!;
    expect(gruppen.compareDocumentPosition(linkbox) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('auch unter den Kacheln (show-cards="always") genau EINE Webseiten-Box', () => {
    const { c, f, el } = make();
    f.componentRef.setInput('showCards', 'always');
    store(c).addBotMessage('Antwort', false, [KARTE], undefined, { ui_bloecke: [LINKBOX] },
      null, undefined, LINKS);
    f.detectChanges();
    expect(el.querySelector('boerdi-card-list')).not.toBeNull();
    expect(el.querySelectorAll('.result-group--web').length).toBe(1);
    expect(el.querySelector('ui-linkbox')).not.toBeNull();
  });

  it('ohne Block bleibt die bisherige Box', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE], undefined, {}, null, undefined, LINKS);
    f.detectChanges();
    expect(el.querySelectorAll('.result-group--web').length).toBe(1);
    expect(el.querySelector('ui-linkbox')).toBeNull();
  });
});

describe('ChatShellComponent — Module rendern nach Sprachwechsel und neuen vertrauten Seiten neu (Review U1 gesamt, Befund 2)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  const PARTNER = 'https://partner.example/x';
  const BLOECKE: UiBlock[] = [
    { block_id: 'b0000051', modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen', status: 'nur_anzeige',
      daten: { titel: 'Plan', art: 'lernpfad', markdown: `[Partner](${PARTNER})` }, text: '' },
    { block_id: 'b0000052', modul: 'ui_linkbox', version: 1, art: 'anzeigen', status: 'nur_anzeige',
      daten: { links: [{ titel: 'Partner', url: PARTNER }] }, text: '' },
    { block_id: 'b0000053', modul: 'ui_themenbaum', version: 2, art: 'anzeigen', status: 'nur_anzeige',
      daten: { metadata: { title: 'Mathe', generation: { boerdi: { quelle: 'wlo', wurzel_wlo_id: 'aaaa-1111',
                 wurzel_url: PARTNER, wurzel_mehr: true } } },
               collection: [{ key: 'k1', title: 'Algebra', nodeId: 'bbbb-2222' }] }, text: '' },
  ];
  // Je Modul die Titel aller Vorkommen: dieselben Daten in zwei Antworten — das zweite Modul trifft
  // beim ersten Zeichnen den Markdown-Cache und liest dabei kein Signal (der eigentliche Fehlerfall).
  const alle = (el: HTMLElement, sel: string) => [...el.querySelectorAll(sel)].map((a) => a.getAttribute('title'));
  const titel = (el: HTMLElement) => {
    const rahmen = alle(el, 'ui-inhaltsrahmen .inline-document__body a');
    const linkbox = alle(el, 'ui-linkbox a');
    const baum = alle(el, 'ui-themenbaum .ui-themenbaum__hinweis-link');
    expect([rahmen.length, linkbox.length, baum.length]).toEqual([2, 2, 2]);
    expect(rahmen[1]).toBe(rahmen[0]);
    expect(linkbox[1]).toBe(linkbox[0]);
    expect(baum[1]).toBe(baum[0]);
    return { rahmen: rahmen[0], linkbox: linkbox[0], baum: baum[0] };
  };
  const zweiAntworten = (c: ChatShellComponent) => {
    store(c).addBotMessage('Antwort', false, [], undefined, { ui_bloecke: BLOECKE });
    store(c).addBotMessage('Noch einmal', false, [], undefined, { ui_bloecke: BLOECKE });
  };

  it('EF-C: ein Themenbaum der Version 1 aus einem alten Verlauf zeigt seine Textfassung, nicht das Modul', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [], undefined, { ui_bloecke: [{
      block_id: 'b0000054', modul: 'ui_themenbaum', version: 1, art: 'anzeigen', status: 'nur_anzeige',
      daten: { titel: 'Mathe', wurzel_id: 'aaaa-1111', knoten: [{ id: 'bbbb-2222', titel: 'Algebra', anzahl: 70 }] },
      text: 'Themen in Mathe: Algebra',
    }] });
    f.detectChanges();
    expect(el.querySelector('ui-themenbaum')).toBeNull();
    expect(el.querySelector('.ui-block')?.textContent).toContain('Themen in Mathe: Algebra');
  });

  it('neue vertraute Seiten: Inhaltsrahmen, Linkbox und Themenbaum ohne Fremd-Warnung', () => {
    const { c, f, el } = make();
    zweiAntworten(c);
    f.detectChanges();
    expect(titel(el)).toEqual({
      rahmen: DE['link.external'], linkbox: expect.stringContaining('—'), baum: expect.any(String) });
    f.componentRef.setInput('trustedHosts', ['partner.example']);
    f.detectChanges();
    expect(titel(el)).toEqual({ rahmen: null, linkbox: 'Partner (Webseite)', baum: null });
  });

  it('Sprachwechsel: der Inhaltsrahmen rendert seinen Markdown in der neuen Sprache', () => {
    const { c, f, el } = make();
    zweiAntworten(c);
    f.detectChanges();
    expect(titel(el).rahmen).toBe(DE['link.external']);
    f.componentRef.setInput('translate', createTranslator(EN, DE));
    f.componentRef.setInput('locale', 'en');
    f.detectChanges();
    expect(titel(el).rahmen).toBe(EN['link.external']);
  });
});

describe('ChatShellComponent — Trefferliste (U1-c2a)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  const KARTE = { node_id: 'c1', title: 'Sammlung Optik', node_type: 'collection', url: 'https://wirlernenonline.de/c1' };
  const TREFFERLISTE: UiBlock = {
    block_id: 'b0000005', modul: 'ui_trefferliste', version: 1, art: 'anzeigen',
    daten: { karten: [KARTE], such_metas: [], seiten: null, typ_fokus: '' },
    text: '- [Sammlung Optik](https://wirlernenonline.de/c1)', status: 'nur_anzeige',
  };

  it('Trefferboxen genau einmal — aus dem Modul', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined, { ui_bloecke: [TREFFERLISTE] });
    f.detectChanges();
    expect(el.querySelectorAll('boerdi-result-groups').length).toBe(1);
    expect(el.querySelector('ui-trefferliste boerdi-result-groups')).not.toBeNull();
    expect(el.textContent).toContain('Sammlung Optik');
  });

  it('Kacheln mit Trefferliste: die Kachelliste genau einmal (aus dem Modul), Web-Links danach', () => {
    const { c, f, el } = make();
    f.componentRef.setInput('showCards', 'always');
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined, { ui_bloecke: [TREFFERLISTE] },
      null, undefined, [{ title: 'WLO', url: 'https://wirlernenonline.de/' }]);
    f.detectChanges();
    expect(el.querySelectorAll('boerdi-card-list').length).toBe(1);
    expect(el.querySelector('ui-trefferliste boerdi-card-list')).not.toBeNull();
    const web = el.querySelectorAll('.result-group--web');
    expect(web.length).toBe(1);
    expect(el.querySelector('ui-trefferliste')!.compareDocumentPosition(web[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('wechselt zur Laufzeit zwischen Boxen und Kacheln', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined, { ui_bloecke: [TREFFERLISTE] });
    f.detectChanges();
    expect(el.querySelector('ui-trefferliste boerdi-result-groups')).not.toBeNull();
    f.componentRef.setInput('showCards', 'always');
    f.detectChanges();
    expect(el.querySelector('ui-trefferliste boerdi-result-groups')).toBeNull();
    expect(el.querySelector('ui-trefferliste boerdi-card-list')).not.toBeNull();
    f.componentRef.setInput('showCards', 'never');
    f.detectChanges();
    expect(el.querySelector('ui-trefferliste boerdi-result-groups')).not.toBeNull();
  });

  it('Trefferliste ohne Linkbox: die Web-Links gehen nicht verloren', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined, { ui_bloecke: [TREFFERLISTE] },
      null, undefined, [{ title: 'WLO', url: 'https://wirlernenonline.de/' }]);
    f.detectChanges();
    const boxen = el.querySelectorAll('.result-group--web');
    expect(boxen.length).toBe(1);
    const liste = el.querySelector('ui-trefferliste')!;
    expect(liste.compareDocumentPosition(boxen[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('ohne Block bleiben die bisherigen Boxen', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined, {});
    f.detectChanges();
    expect(el.querySelector('ui-trefferliste')).toBeNull();
    expect(el.querySelectorAll('boerdi-result-groups').length).toBe(1);
  });
});

describe('ChatShellComponent — Tore prüfen, ob das Modul den Block zeigt (Review U1 gesamt, Befund 5)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  // Eine Hauptversion, die dieses Widget nicht kennt: das Modul zeigt nur die Textfassung — also
  // müssen die bisherigen Boxen bleiben.
  const fremd = (modul: string, daten: Record<string, unknown>, text: string): UiBlock => ({
    block_id: `b00000${modul.length}9`, modul, version: 99, art: 'anzeigen', status: 'nur_anzeige', daten, text,
  });
  const KARTE = { node_id: 'c1', title: 'Sammlung Optik', node_type: 'collection', url: 'https://wirlernenonline.de/c1' };
  const LINKS = [{ title: 'WLO', url: 'https://wirlernenonline.de/' }];

  it('Trefferliste fremder Version: die bisherigen Trefferboxen bleiben', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [KARTE as never], undefined,
      { ui_bloecke: [fremd('ui_trefferliste', { karten: [KARTE] }, 'Textfassung Treffer')] });
    f.detectChanges();
    expect(el.querySelector('ui-trefferliste')).toBeNull();
    expect(el.querySelectorAll('boerdi-result-groups').length).toBe(1);
  });

  it('Linkbox fremder Version: die bisherige Webseiten-Box bleibt', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('Antwort', false, [], undefined,
      { ui_bloecke: [fremd('ui_linkbox', { links: [{ titel: 'WLO', url: LINKS[0].url }] }, 'Textfassung Links')] },
      null, undefined, LINKS);
    f.detectChanges();
    expect(el.querySelector('ui-linkbox')).toBeNull();
    expect(el.querySelectorAll('.result-group--web').length).toBe(1);
  });

  it('Inhaltsrahmen fremder Version: die Druckleiste des Lernpfads bleibt', () => {
    const { c, f, el } = make();
    store(c).addBotMessage('> **Lernpfad: Brüche**\n### Schritt 1', false, [], undefined,
      { ui_bloecke: [fremd('ui_inhaltsrahmen', { titel: 'L', art: 'lernpfad', markdown: 'x' }, 'Textfassung')] });
    f.detectChanges();
    expect(el.querySelector('ui-inhaltsrahmen')).toBeNull();
    expect(el.querySelector('.lp-print-bar')).not.toBeNull();
  });
});

describe('ChatShellComponent — „mehr laden“ trifft die richtige Nachricht (Review U1-c2b)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  it('gleiche Block-Kennung in zwei Antworten: der Klick in der zweiten lädt für die zweite', () => {
    const { c, f, el } = make();
    f.componentRef.setInput('showCards', 'always');
    const karten = Array.from({ length: 5 }, (_, i) => ({
      node_id: `k${i}`, title: `Karte ${i}`, node_type: 'content', url: `https://wirlernenonline.de/k${i}`,
    }));
    const seiten = { total_count: 12, skip_count: 0, page_size: 5, has_more: true, collection_id: 'c1', collection_title: 'Mathe' };
    const block: UiBlock = {
      block_id: 'b0000009', modul: 'ui_trefferliste', version: 1, art: 'anzeigen', status: 'nur_anzeige',
      daten: { karten, such_metas: [], seiten, typ_fokus: '' }, text: '',
    };
    const erste = store(c).addBotMessage('Erste', false, karten as never, undefined, { ui_bloecke: [block] }, seiten);
    const zweite = store(c).addBotMessage('Zweite', false, karten as never, undefined, { ui_bloecke: [block] }, seiten);
    f.detectChanges();
    const laden = vi.spyOn(c, 'loadMoreCards').mockResolvedValue();
    const listen = el.querySelectorAll('ui-trefferliste');
    expect(listen.length).toBe(2);
    (listen[1].querySelector('.pagination-bar button') as HTMLButtonElement).click();
    expect(laden).toHaveBeenCalledWith(zweite);
    expect(laden).not.toHaveBeenCalledWith(erste);
  });
});

describe('ChatShellComponent — Entscheidung (U1-d1)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ChatShellComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });

  const frage = (block_id: string): UiBlock => ({
    block_id, modul: 'ui_entscheidung', version: 1, art: 'abfragen', status: 'offen',
    daten: { frage: 'Welche Klasse?', optionen: [{ id: 'a', label: 'Klasse 5' }, { id: 'b', label: 'Klasse 6' }] },
    text: 'Welche Klasse?',
  });
  const ANTWORT = { session_id: 's', content: 'Gut, Klasse 6.', cards: [], quick_replies: [], ui: {} } as never;

  function haengenderStrom(c: ChatShellComponent) {
    let fertig: (r: unknown) => void = () => undefined;
    const stream = vi.fn(() => new Promise((r) => { fertig = r; }));
    (c as unknown as { _api: { stream: unknown } })._api.stream = stream;
    return { stream, fertig: (r: unknown) => fertig(r) };
  }

  const status = (c: ChatShellComponent) =>
    c.messages().flatMap((m) => m.ui?.ui_bloecke ?? []).map((b) => [b.block_id, b.status]);

  it('die Antwort geht als nächster Zug mit ui_antwort; danach nur lesend, ältere offene veraltet', async () => {
    const { c, f, el } = make();
    const { stream, fertig } = haengenderStrom(c);
    store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000021')] });
    store(c).addBotMessage('Kurz nachgefragt:', false, [], undefined, { ui_bloecke: [frage('b0000022')] });
    f.detectChanges();
    const jung = el.querySelectorAll('ui-entscheidung')[1];
    (jung.querySelector('input[value="b"]') as HTMLInputElement).click();
    f.detectChanges();
    (jung.querySelector('button[type="submit"]') as HTMLButtonElement).click();
    f.detectChanges();

    expect(stream).toHaveBeenCalledTimes(1);
    const args = stream.mock.calls[0] as unknown[];
    expect(args[1]).toBe('Klasse 6');                                  // Nutzerblase = lesbare Fassung
    expect(args[4]).toBeUndefined();                                    // keine action
    expect(args[6]).toEqual({ block_id: 'b0000022', daten: { gewaehlt: ['b'] } });
    expect(c.messages().some((m) => m.sender === 'user' && m.content === 'Klasse 6')).toBe(true);
    expect(status(c)).toEqual([['b0000021', 'veraltet'], ['b0000022', 'beantwortet']]);
    const texte = [...el.querySelectorAll('.ui-entscheidung__status')].map((p) => p.textContent?.trim());
    expect(texte).toEqual(['Diese Frage ist nicht mehr offen.', 'Deine Antwort: Klasse 6']);
    expect(el.querySelector('ui-entscheidung button[type="submit"]')).toBeNull();

    fertig(ANTWORT);
    await new Promise((weiter) => setTimeout(weiter));
    expect(c.messages().some((m) => m.sender === 'bot' && m.content === 'Gut, Klasse 6.')).toBe(true);
  });

  it('eine getippte Nachricht schließt offene Fragen ebenfalls', async () => {
    const { c, f } = make();
    const { fertig } = haengenderStrom(c);
    store(c).addBotMessage('Kurz nachgefragt:', false, [], undefined, { ui_bloecke: [frage('b0000023')] });
    f.detectChanges();
    void c.sendMessage('lieber etwas anderes');
    expect(status(c)).toEqual([['b0000023', 'veraltet']]);
    fertig(ANTWORT);
    await f.whenStable();
  });

  it('während eines Zugs nimmt die Shell keine Antwort an', () => {
    const { c } = make();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const senden = vi.fn();
    (c as unknown as { _api: { stream: unknown } })._api.stream = senden;
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000024')] });
    const id = c.messages()[0].id;
    c.isLoading.set(true);
    (c as unknown as { modulAntworten: (a: object) => void })
      .modulAntworten({ nachrichtId: id, blockId: 'b0000024', daten: { gewaehlt: ['a'] }, text: 'Klasse 5' });
    expect(senden).not.toHaveBeenCalled();
    expect(status(c)).toEqual([['b0000024', 'offen']]);
    expect(warn).toHaveBeenCalled();
  });

  it('Querschnitts-Review FE-2: für einen nicht mehr offenen Block geht keine Antwort hin', () => {
    const { c } = make();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const senden = vi.fn();
    (c as unknown as { _api: { stream: unknown; post: unknown } })._api.stream = senden;
    (c as unknown as { _api: { stream: unknown; post: unknown } })._api.post = senden;
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [{ ...frage('b0000027'), status: 'veraltet' }] });
    const id = c.messages()[0].id;
    (c as unknown as { modulAntworten: (a: object) => void })
      .modulAntworten({ nachrichtId: id, blockId: 'b0000027', daten: { gewaehlt: ['a'] }, text: 'Klasse 5' });
    expect(senden).not.toHaveBeenCalled();
    expect(c.messages().some((m) => m.sender === 'user')).toBe(false);
    expect(warn).toHaveBeenCalled();
  });

  it('ein bearbeiteter, aber zu großer Stand zählt bei der Übernahme als Änderung; eine Rücknahme nicht', () => {
    const { c } = make();
    const shell = c as unknown as { modulVormerken: (a: object) => void; _themenbaum: { geaendert: () => void } };
    const geaendert = vi.spyOn(shell._themenbaum, 'geaendert');
    shell.modulVormerken({ nachrichtId: 'm1', blockId: 'b1', daten: null });
    expect(geaendert).not.toHaveBeenCalled();
    shell.modulVormerken({ nachrichtId: 'm1', blockId: 'b1', daten: null, zuGross: { collection: [] } });
    expect(geaendert).toHaveBeenCalledExactlyOnceWith('b1', { collection: [] });
  });

  it('meldet dem Backend die Module seines Registers (Review U1-d1, Befund 8)', () => {
    const { c } = make();
    const env = (c as unknown as { _api: { buildEnvironment: () => Record<string, unknown> } })._api.buildEnvironment();
    expect(env['ui_module']).toEqual(expect.arrayContaining(['ui_entscheidung', 'ui_inhaltsrahmen']));
  });

  // Review U1-d1, Befund 7: lokal `beantwortet` nur, wenn der Server den Zug angenommen hat.
  function antworten(c: ChatShellComponent, blockId: string) {
    const nachrichtId = c.messages().find((m) => m.ui?.ui_bloecke?.some((b) => b.block_id === blockId))!.id;
    (c as unknown as { modulAntworten: (a: object) => void })
      .modulAntworten({ nachrichtId, blockId, daten: { gewaehlt: ['a'] }, text: 'Klasse 5' });
  }

  function api(c: ChatShellComponent) {
    return (c as unknown as { _api: { stream: unknown; post: unknown } })._api;
  }

  it('scheitert der Zug, bevor der Server ihn hat, ist die Frage wieder offen (Fehlerblase)', async () => {
    const { c, f } = make();
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    api(c).stream = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    api(c).post = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000025')] });
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000026')] });

    antworten(c, 'b0000026');
    expect(status(c)).toEqual([['b0000025', 'veraltet'], ['b0000026', 'beantwortet']]);
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await f.whenStable();

    expect(c.messages().some((m) => m.sender === 'bot' && m.content === DE['error.generic'])).toBe(true);
    // Beide sind wieder offen: ein Netzfehler auf beiden Wegen gilt als „nie angekommen“ (`frageNochOffen`). Blieb es
    // ungewiss (Frist, 5xx …), öffnete nur die eigene Antwort — siehe „ungewiss“ unten.
    expect(status(c)).toEqual([['b0000025', 'offen'], ['b0000026', 'offen']]);
    const block = c.messages().flatMap((m) => m.ui?.ui_bloecke ?? []).find((b) => b.block_id === 'b0000026');
    expect(block?.antwort ?? null).toBeNull();
  });

  it('Server beschäftigt (session_busy nach connected): alle Fragen sind wieder offen, die Antwort lässt sich neu senden', async () => {
    const { c, f, el } = make();
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const stream = vi.fn((_s: string, _m: string, onEvent: (e: unknown) => void) => {
      onEvent({ event: 'connected', data: { history: true, after_id: 3 } });
      return Promise.reject(Object.assign(new Error('x'), { name: 'StreamServerError', code: 'session_busy' }));
    });
    api(c).stream = stream;
    store(c).addBotMessage('Zu', false, [], undefined, { ui_bloecke: [{ ...frage('b0000050'), status: 'veraltet' }] });
    store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000051')] });
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000052')] });

    antworten(c, 'b0000052');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await f.whenStable();
    f.detectChanges();

    // nur, was dieser Zug schloss: der schon vorher veraltete Block bleibt es
    expect(status(c)).toEqual([['b0000050', 'veraltet'], ['b0000051', 'offen'], ['b0000052', 'offen']]);
    expect(el.querySelectorAll('ui-entscheidung button[type="submit"]')).toHaveLength(2);
    antworten(c, 'b0000052');
    expect(stream).toHaveBeenCalledTimes(2);
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
  });

  it('abgewiesener Zug (`ui.frage_wieder_offen`): genau diese Frage ist wieder offen', async () => {
    const { c } = make();
    api(c).stream = vi.fn(() => Promise.resolve({
      session_id: 's', content: 'Versuch es gleich noch einmal.', ui: { frage_wieder_offen: 'b0000055' } }));
    store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000054')] });
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000055')] });
    antworten(c, 'b0000055');
    expect(status(c)).toEqual([['b0000054', 'veraltet'], ['b0000055', 'beantwortet']]);
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    expect(status(c)).toEqual([['b0000054', 'veraltet'], ['b0000055', 'offen']]);
  });

  it('getippte Nachricht, die nie ankam: die offene Frage ist wieder offen', async () => {
    const { c, f } = make();
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    api(c).stream = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    api(c).post = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000053')] });
    const zug = c.sendMessage('etwas anderes');
    expect(status(c)).toEqual([['b0000053', 'veraltet']]);
    await zug;
    await f.whenStable();
    expect(status(c)).toEqual([['b0000053', 'offen']]);
  });

  describe('ungewiss, ob der Server den Zug hat', () => {
    const fehler = (mehr: object) => () => Object.assign(new Error('x'), mehr);
    const netz = () => new TypeError('Failed to fetch');
    const frist = fehler({ name: 'StreamStaleError' });
    for (const [name, strom, post] of [
      ['Strom 502, POST 504', fehler({ status: 502 }), fehler({ status: 504 })],
      ['Strom Netz, POST Frist', netz, frist],
      ['Strom Netz, POST 409 (der erste Versuch kann laufen)', netz, fehler({ status: 409 })],
      ['Strom Frist ohne `connected`', frist, netz],
    ] as const) {
      it(`${name}: die übrigen Fragen bleiben zu, die eigene Antwort lässt sich noch einmal senden`, async () => {
        const { c, f } = make();
        vi.spyOn(console, 'warn').mockImplementation(() => undefined);
        api(c).stream = vi.fn(() => Promise.reject(strom()));
        api(c).post = vi.fn(() => Promise.reject(post()));
        store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000061')] });
        store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000062')] });
        antworten(c, 'b0000062');
        await vi.waitFor(() => expect(c.isLoading()).toBe(false));
        await f.whenStable();
        expect(status(c)).toEqual([['b0000061', 'veraltet'], ['b0000062', 'offen']]);
        await c.sendMessage('etwas anderes');
        await f.whenStable();
        expect(status(c)).toEqual([['b0000061', 'veraltet'], ['b0000062', 'veraltet']]);
      });
    }
  });

  it('nach einem Sitzungswechsel öffnet der alte Zug nichts mehr', async () => {
    const { c, f } = make();
    let scheitern: (e: unknown) => void = () => undefined;
    api(c).stream = vi.fn(() => new Promise((_r, ab) => { scheitern = ab; }));
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000054')] });
    const zug = c.sendMessage('etwas anderes');
    c.sessionId = 'bb-andere';
    scheitern(new TypeError('Failed to fetch'));
    await zug;
    await f.whenStable();
    expect(status(c)).toEqual([['b0000054', 'veraltet']]);
  });

  it('hatte der Server den Zug (connected), bleibt die Antwort stehen — auch wenn er danach scheitert', async () => {
    const { c, f } = make();
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    api(c).stream = vi.fn((_s: string, _m: string, onEvent: (e: unknown) => void) => {
      onEvent({ event: 'connected', data: { history: false } });
      return Promise.reject(Object.assign(new Error('kaputt'), { name: 'StreamServerError' }));
    });
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000027')] });

    antworten(c, 'b0000027');
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await f.whenStable();

    expect(status(c)).toEqual([['b0000027', 'beantwortet']]);
  });

  // Review U1 gesamt, Befund 7: die Frage aus dem gespeicherten Verlauf (Neuladen der Seite).
  describe('aus dem Verlauf wiederhergestellt', () => {
    async function ausVerlauf(c: ChatShellComponent, f: ComponentFixture<ChatShellComponent>, verlauf: unknown[]) {
      (c as unknown as { _api: { loadHistory: unknown } })._api.loadHistory = vi.fn(async () => verlauf);
      await (c as unknown as { _lifecycle: { _restoreHistory: () => Promise<boolean> } })._lifecycle._restoreHistory();
      f.detectChanges();
      await f.whenStable();
    }

    it('offen: lässt sich nach dem Neuladen beantworten (ui_antwort geht mit)', async () => {
      const { c, f, el } = make();
      const { stream, fertig } = haengenderStrom(c);
      await ausVerlauf(c, f, [
        { role: 'user', content: 'Ich suche Material' },
        { role: 'assistant', content: 'Kurz nachgefragt:', ui: { ui_bloecke: [frage('b0000041')] } },
      ]);
      const block = el.querySelector('ui-entscheidung')!;
      expect(block).not.toBeNull();
      (block.querySelector('input[value="a"]') as HTMLInputElement).click();
      f.detectChanges();
      (block.querySelector('button[type="submit"]') as HTMLButtonElement).click();
      f.detectChanges();
      expect((stream.mock.calls[0] as unknown[])[6]).toEqual({ block_id: 'b0000041', daten: { gewaehlt: ['a'] } });
      expect(status(c)).toEqual([['b0000041', 'beantwortet']]);
      fertig(ANTWORT);
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    });

    it('beantwortet: zeigt die Antwort des Servers nur lesend', async () => {
      const { c, f, el } = make();
      const beantwortet = { ...frage('b0000042'), status: 'beantwortet' as const, antwort: { gewaehlt: ['b'] } };
      await ausVerlauf(c, f, [
        { role: 'assistant', content: 'Kurz nachgefragt:', ui: { ui_bloecke: [beantwortet] } },
        { role: 'user', content: 'Klasse 6' },
      ]);
      expect(el.querySelector('ui-entscheidung button[type="submit"]')).toBeNull();
      expect(el.querySelectorAll('ui-entscheidung input')).toHaveLength(0);          // UE-D: nur Frage und Antwort
      expect(el.querySelector('ui-entscheidung')?.textContent).toContain('Welche Klasse?');
      expect(el.querySelector('.ui-entscheidung__status')?.textContent?.trim()).toBe('Deine Antwort: Klasse 6');
    });
  });

  // Review U1 gesamt, Befund 1: das Backend schließt die offene Frage mit JEDEM Zug im Vordergrund
  // (`services/ui_antwort`) — nur Kontext- und Seiten-Ping sind Hintergrund (`domain/hintergrund_zug`).
  describe('Vordergrund-Züge ohne Eingabefeld schließen offene Fragen', () => {
    const SEITEN = {
      total_count: 12, skip_count: 0, page_size: 5, has_more: true, collection_id: 'c1', collection_title: 'Mathe',
    };
    const LEER = { session_id: 's', content: '', cards: [], quick_replies: [], ui: {} } as never;

    function mitFrage(blockId: string) {
      const { c, f } = make();
      api(c).post = vi.fn(() => Promise.resolve(LEER));
      store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage(blockId)] });
      return { c, f };
    }

    const kartenAktionen: [string, (c: ChatShellComponent) => Promise<void>][] = [
      ['browseCollection', (c) => c.browseCollection('c1', 'Mathe')],
      ['showContentText', (c) => c.showContentText('n1', 'Text')],
      ['generateLearningPath', (c) => c.generateLearningPath('c1', 'Mathe')],
    ];
    for (const [name, ausloesen] of kartenAktionen) {
      it(`${name} → veraltet`, async () => {
        const { c } = mitFrage('b0000031');
        const zug = ausloesen(c);
        expect(status(c)).toEqual([['b0000031', 'veraltet']]);
        await zug;
      });
    }

    // Der Server führt die Frage noch offen, wenn er den POST sicher nicht verarbeitet hat.
    const mitStatus = (s: number) => Object.assign(new Error('x'), { status: s });
    for (const [was, fehler, danach] of [
      ['409', mitStatus(409), 'offen'], ['429', mitStatus(429), 'offen'],
      ['Netzfehler', new TypeError('Failed to fetch'), 'offen'],
      ['504', mitStatus(504), 'veraltet'], ['408', mitStatus(408), 'veraltet'],
      ['Frist', Object.assign(new Error('x'), { name: 'StreamStaleError' }), 'veraltet'],
    ] as const) {
      it(`Karten-Aktion scheitert (${was}) → ${danach}`, async () => {
        const { c } = mitFrage('b0000037');
        vi.spyOn(console, 'warn').mockImplementation(() => undefined);
        api(c).post = vi.fn(() => Promise.reject(fehler));
        const zug = c.browseCollection('c1', 'Mathe');
        expect(status(c)).toEqual([['b0000037', 'veraltet']]);
        await zug;
        expect(status(c)).toEqual([['b0000037', danach]]);
      });
    }

    it('„Inhalte anzeigen“ im Themenbaum (Karten-Aktion sammlung) → veraltet', async () => {
      const { c } = mitFrage('b0000032');
      (c as unknown as { modulTreffer: { sammlung: (id: string, t: string) => void } }).modulTreffer.sammlung('c1', 'Mathe');
      expect(status(c)).toEqual([['b0000032', 'veraltet']]);
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    });

    it('„Weitere laden“ → veraltet', async () => {
      const { c } = mitFrage('b0000033');
      const id = store(c).addBotMessage('Treffer', false, [], undefined, {}, SEITEN);
      const zug = c.loadMoreCards(id);
      expect(status(c)).toEqual([['b0000033', 'veraltet']]);
      await zug;
    });

    it('Führung starten (Eulen-Kopf) → veraltet', async () => {
      const { c } = mitFrage('b0000034');
      api(c).stream = vi.fn(() => Promise.resolve(LEER));
      c.startFuehrung();
      expect(status(c)).toEqual([['b0000034', 'veraltet']]);
      await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    });

    it('Seiten-Ping und Kontext-Ping (Hintergrund) → bleibt offen', async () => {
      const { c } = mitFrage('b0000035');
      const intern = c as unknown as {
        _seitenPing: { senden: () => Promise<boolean> };
        _contextGreeting: { sendContextPing: () => Promise<boolean> };
      };
      await intern._seitenPing.senden();
      await intern._contextGreeting.sendContextPing();
      expect(api(c).post).toHaveBeenCalledTimes(2);
      expect(status(c)).toEqual([['b0000035', 'offen']]);
    });

    it('ein laufender Zweig endet mit dem Widget (Abbruch beim Entfernen, Review U1 gesamt)', async () => {
      const { c } = make();
      let signal: AbortSignal | undefined;
      (c as unknown as { _api: { themenbaumZweig: unknown } })._api.themenbaumZweig =
        vi.fn((_s: string, _n: string, sig?: AbortSignal) => { signal = sig; return new Promise(() => undefined); });
      void (c as unknown as { modulTreffer: { zweig: (id: string) => Promise<unknown> } }).modulTreffer.zweig('aaaa-1111');
      expect(signal?.aborted).toBe(false);
      c.ngOnDestroy();
      expect(signal?.aborted).toBe(true);
    });

    it('Unterthemen nachladen (zweig) ist kein Zug → bleibt offen', async () => {
      const { c } = mitFrage('b0000036');
      const zweig = vi.fn(() => Promise.resolve({ collection: [] }));
      (c as unknown as { _api: { themenbaumZweig: unknown } })._api.themenbaumZweig = zweig;
      await (c as unknown as { modulTreffer: { zweig: (id: string) => Promise<unknown> } }).modulTreffer.zweig('aaaa-1111');
      expect(zweig).toHaveBeenCalled();
      expect(status(c)).toEqual([['b0000036', 'offen']]);
    });
  });

  // Review UE-E, Befund 1: die Freigabe-Box war nach einem gescheiterten POST ohne Knöpfe
  describe('Freigabe-Box: das Senden der Entscheidung scheitert', () => {
    const box = (block_id: string, id: string): UiBlock => ({
      block_id, modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen', status: 'nur_anzeige', text: 'Vorschau',
      daten: { titel: 'Freigeben', art: 'schreib_vorschau', markdown: 'Vorschau', freigabe: {
        ablauf: 'themenbaum', id, anzahl: 1, eintraege: [{ titel: 'A', ordner: '' }], probleme: [],
        flow: 'f', metadaten: true,
      } },
    });
    const knopf = (el: HTMLElement, name: string) =>
      [...el.querySelectorAll<HTMLButtonElement>('ui-freigabe-liste button')].find((b) => b.textContent?.trim() === name);

    for (const [was, fehler, satz, uebrige] of [
      ['kam sicher nicht an (409)', Object.assign(new Error('x'), { status: 409 }), 'error.auftragFreigabe', ['offen', 'nur_anzeige']],
      ['unklar (504)', Object.assign(new Error('x'), { status: 504 }), 'error.auftragFreigabeUnklar', ['veraltet', 'veraltet']],
    ] as const) {
      it(`${was}: diese Box ist wieder offen (die übrigen nur, wenn sicher nichts ankam), der zweite Klick trägt dieselbe Kennung`, async () => {
        const { c, f, el } = make();
        vi.spyOn(console, 'warn').mockImplementation(() => undefined);
        const post = vi.fn().mockRejectedValueOnce(fehler).mockResolvedValue(ANTWORT);
        api(c).post = post;
        store(c).addBotMessage('Alt', false, [], undefined, { ui_bloecke: [frage('b0000041'), box('b0000042', 'f0')] });
        store(c).addBotMessage('Neu', false, [], undefined, { ui_bloecke: [box('b0000043', 'f1')] });
        f.detectChanges();
        const letzte = () => [...el.querySelectorAll<HTMLElement>('ui-inhaltsrahmen')].at(-1)!;
        knopf(letzte(), 'Freigeben')!.click();
        expect(status(c)).toEqual([['b0000041', 'veraltet'], ['b0000042', 'veraltet'], ['b0000043', 'veraltet']]);
        await vi.waitFor(() => expect(c.isLoading()).toBe(false));
        await f.whenStable();

        expect(status(c)).toEqual([['b0000041', uebrige[0]], ['b0000042', uebrige[1]], ['b0000043', 'nur_anzeige']]);
        expect(c.messages().filter((m) => m.content === DE[satz])).toHaveLength(1);
        await vi.waitFor(() => { f.detectChanges(); expect(knopf(letzte(), 'Freigeben')?.disabled).toBe(false); });
        knopf(letzte(), 'Freigeben')!.click();
        await vi.waitFor(() => expect(post).toHaveBeenCalledTimes(2));
        expect(post.mock.calls[1].slice(3, 5)).toEqual(['ablauf_auftrag_freigeben', { ablauf: 'themenbaum', id: 'f1' }]);
        await vi.waitFor(() => expect(c.isLoading()).toBe(false));
        expect(status(c).at(-1)).toEqual(['b0000043', 'veraltet']);
      });
    }

    it('wechselt das Gespräch währenddessen, öffnet nichts wieder', async () => {
      const { c } = make();
      let scheitern: (e: unknown) => void = () => undefined;
      api(c).post = vi.fn(() => new Promise((_r, nein) => { scheitern = nein; }));
      store(c).addBotMessage('Neu', false, [], undefined, { ui_bloecke: [box('b0000044', 'f1')] });
      const zug = (c as unknown as { modulTreffer: { auftrag: (s: object) => Promise<unknown> } }).modulTreffer
        .auftrag({ schritt: 'freigeben', ablauf: 'themenbaum', freigabe: 'f1' });
      (c as unknown as { sessionId: string }).sessionId = 'bb-andere';
      scheitern(new TypeError('x'));
      await expect(zug).resolves.toEqual({ gesendet: false });
      expect(status(c)).toEqual([['b0000044', 'veraltet']]);
    });
  });

  it('mit Antwort des Servers bleibt der Block beantwortet', async () => {
    const { c, f } = make();
    const { fertig } = haengenderStrom(c);
    store(c).addBotMessage('F', false, [], undefined, { ui_bloecke: [frage('b0000028')] });

    antworten(c, 'b0000028');
    fertig(ANTWORT);
    await vi.waitFor(() => expect(c.isLoading()).toBe(false));
    await f.whenStable();

    expect(status(c)).toEqual([['b0000028', 'beantwortet']]);
  });
});
