// @vitest-environment jsdom
import { provideZonelessChangeDetection, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { MODUL_HOST, type ModulHost } from '../_vertrag/modul-host';
import type { ModulKontext } from '../_vertrag/ui-block';
import { NACHLADE_ZIEL, type NachladeElement, type NachladeZiel } from './element-vertrag';
import { NachladePlatzhalter } from './nachlade-platzhalter.component';

/** Ein Probe-Element, wie es ein nachgeladenes Bündel definieren würde. */
class ProbeElement extends HTMLElement implements NachladeElement {
  daten: Record<string, unknown> = {};
  kontext!: ModulKontext;
  host!: NachladeElement['host'];
  beschaeftigt = false;
}

/** Zählt Zuweisungen und liest beim „Zeichnen“ ein fremdes Signal — wie ein Element, das über die
 *  Host-Brücke `link()` aufruft (dahinter Signale der Shell). */
const FREMD = signal(0);
class ZaehlElement extends HTMLElement {
  hostSetzungen = 0;
  datenSetzungen = 0;
  kontext!: ModulKontext;
  beschaeftigt = false;
  private _host!: NachladeElement['host'];
  set host(h: NachladeElement['host']) { this.hostSetzungen++; this._host = h; }
  get host(): NachladeElement['host'] { return this._host; }
  set daten(_d: Record<string, unknown>) { this.datenSetzungen++; FREMD(); }
  get daten(): Record<string, unknown> { return {}; }
}

/** Zeichnet wie die echten Module einen Satz zum Stand (`data-stand`), sobald es nur noch lesend ist. */
class SatzElement extends HTMLElement {
  daten = {};
  beschaeftigt = false;
  host!: NachladeElement['host'];
  fokus = false;
  private _k!: ModulKontext;
  private readonly wurzel = this.attachShadow({ mode: 'open' });
  get kontext(): ModulKontext { return this._k; }
  set kontext(k: ModulKontext) {
    this._k = k;
    this.wurzel.innerHTML = k.nurLesen ? '<h3>Titel</h3><p tabindex="-1" data-stand>Nicht mehr offen.</p>' : '<h3>Titel</h3>';
    if (this.fokus) this.wurzel.querySelector<HTMLElement>('[data-stand]')?.focus();
  }
}

beforeAll(() => {
  if (!customElements.get('boerdi-ui-satz')) customElements.define('boerdi-ui-satz', SatzElement);
  if (!customElements.get('boerdi-ui-probe')) customElements.define('boerdi-ui-probe', ProbeElement);
  if (!customElements.get('boerdi-ui-zaehl')) customElements.define('boerdi-ui-zaehl', ZaehlElement);
});

function host(): ModulHost {
  return {
    herunterladen: vi.fn(), drucken: vi.fn(), link: vi.fn(), aktion: vi.fn(), antworten: vi.fn(),
    vormerken: vi.fn(), zweig: vi.fn(), treffer: vi.fn(), beschaeftigt: vi.fn(() => false),
    markdown: vi.fn((text: string) => `<p>${text}</p>`),
  } as unknown as ModulHost;
}

const KONTEXT: ModulKontext = {
  blockId: 'b1', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null,
};

async function render(ziel: NachladeZiel, h: ModulHost = host()) {
  TestBed.configureTestingModule({
    providers: [
      provideZonelessChangeDetection(),
      { provide: MODUL_HOST, useValue: h },
      { provide: NACHLADE_ZIEL, useValue: ziel },
    ],
  });
  const f = TestBed.createComponent(NachladePlatzhalter);
  f.componentRef.setInput('daten', { titel: 'Probe' });
  f.componentRef.setInput('kontext', KONTEXT);
  await f.whenStable();
  return f;
}

afterEach(() => TestBed.resetTestingModule());

describe('NachladePlatzhalter (U3-0)', () => {
  it('zeigt „Wird geladen“ mit aria-busy, solange das Bündel lädt', async () => {
    const f = await render({ element: 'boerdi-ui-probe', text: 'Textfassung', laden: () => new Promise(() => {}) });
    const el = f.nativeElement as HTMLElement;
    const lade = el.querySelector('[aria-busy="true"]');
    expect(lade?.textContent).toContain('Wird geladen');
    expect(el.querySelector('boerdi-ui-probe')).toBeNull();
  });

  it('erzeugt nach dem Laden das Element und setzt Daten, Kontext und Host-Brücke', async () => {
    const h = host();
    const f = await render({ element: 'boerdi-ui-probe', text: 'Textfassung', laden: async () => {} }, h);
    await f.whenStable();
    const el = (f.nativeElement as HTMLElement).querySelector('boerdi-ui-probe') as ProbeElement;
    expect(el).toBeTruthy();
    expect(el.daten).toEqual({ titel: 'Probe' });
    expect(el.kontext.blockId).toBe('b1');
    el.host.antworten({ x: 1 }, 'ok');
    expect(h.antworten).toHaveBeenCalledWith({ x: 1 }, 'ok');
    expect((f.nativeElement as HTMLElement).querySelector('[aria-busy="true"]')).toBeNull();
  });

  describe('Statuswechsel (Gegenprüfung UE-E)', () => {
    const satz = { element: 'boerdi-ui-satz', text: 'T', laden: async () => {} };
    const setze = async (f: Awaited<ReturnType<typeof render>>, nurLesen: boolean) => {
      f.componentRef.setInput('kontext', { ...KONTEXT, nurLesen });
      await f.whenStable();
    };
    const ansage = (f: Awaited<ReturnType<typeof render>>) =>
      (f.nativeElement as HTMLElement).querySelector('.nachladen__ansage')!;

    it('sagt den Satz des Moduls an, nicht das Modul, in einer Zeile, die schon vorher dastand', async () => {
      const f = await render(satz);
      await f.whenStable();
      const zeile = ansage(f);
      expect(zeile.getAttribute('role')).toBe('status');
      expect(zeile.textContent).toBe('');
      await setze(f, true);
      expect(ansage(f)).toBe(zeile);
      expect(zeile.textContent).toBe('Nicht mehr offen.');
    });

    it('sagt eine wieder offene Frage einmal an; die erste Anzeige und „beschäftigt“ sagen nichts', async () => {
      const laeuft = signal(false);
      const f = await render(satz, { ...host(), beschaeftigt: laeuft } as unknown as ModulHost);
      await f.whenStable();
      const zeile = ansage(f);
      await setze(f, false);
      expect(zeile.textContent).toBe('');
      await setze(f, true);
      await setze(f, false);                       // die Antwort kam nicht an
      expect(zeile.textContent).toBe('Die Frage ist wieder offen.');
      const aenderungen: unknown[] = [];
      const beobachter = new MutationObserver((e) => aenderungen.push(...e));
      beobachter.observe(zeile, { childList: true, characterData: true, subtree: true });
      laeuft.set(true);
      await f.whenStable();
      laeuft.set(false);
      await f.whenStable();
      await Promise.resolve();
      beobachter.disconnect();
      expect(aenderungen).toEqual([]);
    });

    it('schweigt, wenn der Fokus schon auf dem Satz steht (sonst läse ein Vorleser ihn zweimal)', async () => {
      const f = await render(satz);
      await f.whenStable();
      document.body.append(f.nativeElement as HTMLElement);
      ((f.nativeElement as HTMLElement).querySelector('boerdi-ui-satz') as SatzElement).fokus = true;
      await setze(f, true);
      expect(ansage(f).textContent).toBe('');
    });

    it('schweigt bei der ersten Anzeige (die gehört zum Verlauf)', async () => {
      TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection(),
        { provide: MODUL_HOST, useValue: host() }, { provide: NACHLADE_ZIEL, useValue: satz }] });
      const f = TestBed.createComponent(NachladePlatzhalter);
      f.componentRef.setInput('daten', {});
      f.componentRef.setInput('kontext', { ...KONTEXT, nurLesen: true });
      await f.whenStable();
      await f.whenStable();
      expect(ansage(f).textContent).toBe('');
    });
  });

  it('gibt neue Daten und neuen Kontext an dasselbe Element weiter (kein Neuaufbau)', async () => {
    const f = await render({ element: 'boerdi-ui-probe', text: 'T', laden: async () => {} });
    await f.whenStable();
    const vorher = (f.nativeElement as HTMLElement).querySelector('boerdi-ui-probe') as ProbeElement;
    f.componentRef.setInput('daten', { titel: 'Neu' });
    f.componentRef.setInput('kontext', { ...KONTEXT, nurLesen: true });
    await f.whenStable();
    const nachher = (f.nativeElement as HTMLElement).querySelector('boerdi-ui-probe') as ProbeElement;
    expect(nachher).toBe(vorher);
    expect(nachher.daten).toEqual({ titel: 'Neu' });
    expect(nachher.kontext.nurLesen).toBe(true);
  });

  it('setzt beschaeftigt aus dem Host und den Host nur einmal', async () => {
    const h = host();
    (h.beschaeftigt as ReturnType<typeof vi.fn>).mockReturnValue(true);
    const f = await render({ element: 'boerdi-ui-zaehl', text: 'T', laden: async () => {} }, h);
    await f.whenStable();
    f.componentRef.setInput('daten', { neu: 1 });
    await f.whenStable();
    const el = (f.nativeElement as HTMLElement).querySelector('boerdi-ui-zaehl') as ZaehlElement;
    expect(el.beschaeftigt).toBe(true);
    expect(el.hostSetzungen).toBe(1);
    expect(el.datenSetzungen).toBe(2);
  });

  it('Signale, die das Element beim Zeichnen liest, lösen keine neue Zuweisung aus', async () => {
    const f = await render({ element: 'boerdi-ui-zaehl', text: 'T', laden: async () => {} });
    await f.whenStable();
    const el = (f.nativeElement as HTMLElement).querySelector('boerdi-ui-zaehl') as ZaehlElement;
    const vorher = el.datenSetzungen;
    FREMD.update((n) => n + 1);
    await f.whenStable();
    expect(el.datenSetzungen).toBe(vorher);
  });

  it('zeigt die Textfassung, wenn das Laden scheitert', async () => {
    const f = await render({ element: 'boerdi-ui-nie', text: 'Bitte neu laden', laden: () => Promise.reject(new Error('SRI')) });
    await f.whenStable();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Bitte neu laden');
    expect(el.querySelector('boerdi-ui-nie')).toBeNull();
    expect(el.querySelector('[aria-busy="true"]')).toBeNull();
  });

  it('zeigt die Textfassung, wenn nach dem Laden kein Element definiert ist', async () => {
    const f = await render({ element: 'boerdi-ui-fehlt', text: 'Rueckfall', laden: async () => {} });
    await f.whenStable();
    expect((f.nativeElement as HTMLElement).textContent).toContain('Rueckfall');
  });

  describe('erneut versuchen nach einem Ladefehler', () => {
    const teile = (f: Awaited<ReturnType<typeof render>>) => {
      const el = f.nativeElement as HTMLElement;
      return { el, knopf: () => el.querySelector<HTMLButtonElement>('.nachladen__nochmal'),
        satz: () => el.querySelector('.nachladen__fehler [role="status"]')?.textContent?.trim() };
    };

    it('unter der Textfassung ein Satz und der Knopf; er lädt neu und hält den Fokus', async () => {
      let ab: (e: Error) => void = () => undefined;
      const laden = vi.fn().mockRejectedValueOnce(new Error('404'))
        .mockImplementation(() => new Promise<void>((_ok, nein) => { ab = nein; }));
      const f = await render({ element: 'boerdi-ui-nie', text: 'Textfassung', laden });
      await f.whenStable();
      const { el, knopf, satz } = teile(f);
      document.body.append(el);
      expect(el.textContent).toContain('Textfassung');
      expect(satz()).toBe('Die interaktive Ansicht ließ sich nicht laden.');
      const vorher = knopf()!;
      const zeile = el.querySelector('.nachladen__fehler [role="status"]');
      expect(vorher.textContent?.trim()).toBe('Erneut versuchen');
      vorher.focus();
      vorher.click();
      await f.whenStable();
      expect(satz()).toBe('Wird geladen …');
      expect(vorher.getAttribute('aria-disabled')).toBe('true');
      vorher.click();                                   // während des Ladens kein zweites
      expect(laden).toHaveBeenCalledTimes(2);
      expect(el.textContent).toContain('Textfassung');
      ab(new Error('404'));
      await Promise.resolve();
      await f.whenStable();
      expect(satz()).toBe('Die interaktive Ansicht ließ sich wieder nicht laden. Lade die Seite neu, wenn es dabei bleibt.');
      expect(knopf()).toBe(vorher);
      expect(document.activeElement).toBe(vorher);
      expect(vorher.getAttribute('aria-disabled')).toBeNull();
      expect(el.querySelector('.nachladen__fehler [role="status"]')).toBe(zeile);
    });

    it('gelingt der neue Versuch, steht das Modul da und der Fokus geht nicht verloren', async () => {
      const laden = vi.fn().mockRejectedValueOnce(new Error('404')).mockImplementation(async () => {
        customElements.define('boerdi-ui-zweiter', class extends ProbeElement {});
      });
      const f = await render({ element: 'boerdi-ui-zweiter', text: 'Textfassung', laden });
      await f.whenStable();
      const { el, knopf } = teile(f);
      document.body.append(el);
      knopf()!.focus();
      knopf()!.click();
      await vi.waitFor(() => expect(el.querySelector('boerdi-ui-zweiter')).toBeTruthy());
      await f.whenStable();
      expect(el.textContent).not.toContain('Textfassung');
      expect(knopf()).toBeNull();
      expect(document.activeElement).toBe(el.querySelector('.nachladen__ort'));
    });

    it('kommt das Bündel nach der Frist doch noch an, erscheint das Modul', async () => {
      const f = await render({ element: 'boerdi-ui-verspaetet', text: 'Textfassung', laden: () => Promise.reject(new Error('Frist')) });
      await f.whenStable();
      const { el } = teile(f);
      expect(el.querySelector('boerdi-ui-verspaetet')).toBeNull();
      customElements.define('boerdi-ui-verspaetet', class extends ProbeElement {});
      await vi.waitFor(() => expect(el.querySelector('boerdi-ui-verspaetet')).toBeTruthy());
      expect(el.textContent).not.toContain('Textfassung');
    });

    it('erscheint es, während der Fokus auf einem Link der Textfassung steht, geht er nicht verloren', async () => {
      const h = host();
      (h.markdown as ReturnType<typeof vi.fn>).mockReturnValue('<p><a href="https://x.test/">Quelle</a></p>');
      const f = await render({ element: 'boerdi-ui-spaet-link', text: 'T', laden: () => Promise.reject(new Error('Frist')) }, h);
      await f.whenStable();
      const { el } = teile(f);
      document.body.append(el);
      const link = el.querySelector('a')!;
      link.focus();
      expect(document.activeElement).toBe(link);
      customElements.define('boerdi-ui-spaet-link', class extends ProbeElement {});
      await vi.waitFor(() => expect(el.querySelector('boerdi-ui-spaet-link')).toBeTruthy());
      expect(document.activeElement).toBe(el.querySelector('.nachladen__ort'));
    });

    it('spricht Englisch', async () => {
      const f = await render({ element: 'boerdi-ui-nie', text: 'T', laden: () => Promise.reject(new Error('x')) });
      f.componentRef.setInput('kontext', { ...KONTEXT, sprache: 'en' });
      await f.whenStable();
      expect(teile(f).satz()).toBe('The interactive view could not be loaded.');
      expect(teile(f).knopf()?.textContent?.trim()).toBe('Try again');
    });
  });

  it('spricht Englisch, wenn der Kontext es sagt', async () => {
    TestBed.configureTestingModule({
      providers: [provideZonelessChangeDetection(), { provide: MODUL_HOST, useValue: host() },
        { provide: NACHLADE_ZIEL, useValue: { element: 'boerdi-ui-probe', text: 'T', laden: () => new Promise(() => {}) } }],
    });
    const f = TestBed.createComponent(NachladePlatzhalter);
    f.componentRef.setInput('daten', {});
    f.componentRef.setInput('kontext', { ...KONTEXT, sprache: 'en' });
    await f.whenStable();
    expect((f.nativeElement as HTMLElement).textContent).toContain('Loading');
  });
});
