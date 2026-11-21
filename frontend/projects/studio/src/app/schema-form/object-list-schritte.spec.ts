// @vitest-environment jsdom
import { provideZonelessChangeDetection } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { AREA_SCHEMAS } from './area-schemas.fixture';
import { filterEntries } from './entry-list.component';
import type { JsonSchema } from './json-schema';
import { ObjectListComponent } from './object-list.component';
import type { FormEdit } from './schema-field.component';
import { rootField, type SchemaField } from './schema-to-fields';

/**
 * Paket D (Plan 2026-11-20): die Liste der Schritte — je Eintrag Kennung, Art-Etikett und Kurztext
 * (auch für die Suche), Verschieben nach oben und unten, und „Neu“ fragt zuerst die Art. Listen ohne
 * Art-Feld (die Gold-Flows) bleiben, wie sie waren — bis auf das Verschieben, das jede Liste kann.
 */
const SCHRITTE = [
  { id: 'frage', typ: 'nachricht', text: { de: 'Worum soll es gehen?' } },
  { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
  { id: 'ki', typ: 'agent', agent: { werkzeuge: ['a', 'b'] } },
  { id: 'ende', typ: 'ende' },
];

const FLOWS: JsonSchema = {
  type: 'object', properties: { flows: { type: 'array', items: { $ref: '#/$defs/Flow' } } },
  $defs: { Flow: { type: 'object', title: 'Flow', properties: { id: { type: 'string' }, title: { type: 'string' } } } },
};

interface Harness {
  fixture: ComponentFixture<ObjectListComponent>;
  el: HTMLElement;
  emitted: FormEdit[];
  aktuell: (number | string | null)[];
}

const schritteFeld = (): SchemaField =>
  rootField(AREA_SCHEMAS['06-ablaeufe']).children!.find((c) => c.key === 'schritte')!;

async function mount(field: SchemaField, value: unknown, sprache = 'de'): Promise<Harness> {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const fixture = TestBed.createComponent(ObjectListComponent);
  fixture.componentRef.setInput('field', field);
  fixture.componentRef.setInput('path', [field.key]);
  fixture.componentRef.setInput('value', value);
  fixture.componentRef.setInput('label', 'Schritte');
  fixture.componentRef.setInput('idPrefix', 'test');
  const emitted: FormEdit[] = [];
  const aktuell: (number | string | null)[] = [];
  fixture.componentInstance.edit.subscribe((edit) => emitted.push(edit));
  fixture.componentInstance.currentChange.subscribe((id) => aktuell.push(id));
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, emitted, aktuell };
}

const eintraege = (h: Harness): HTMLButtonElement[] => [...h.el.querySelectorAll<HTMLButtonElement>('.ol-entry')];

function knopf(h: Harness, name: string): HTMLButtonElement {
  const found = [...h.el.querySelectorAll('button')].find(
    (b) => b.textContent?.trim() === name || b.getAttribute('aria-label') === name);
  if (!found) throw new Error(`kein Knopf „${name}“`);
  return found;
}

async function neuerWert(h: Harness, value: unknown): Promise<void> {
  h.fixture.componentRef.setInput('value', value);
  await h.fixture.whenStable();
}

describe('Liste der Schritte — Eintrag (Paket D)', () => {
  it('zeigt Kennung, Art als Etikett und einen Kurztext (Text oder Anhang)', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    const zeile = (e: HTMLElement) => [
      e.querySelector('.ol-title')?.textContent?.trim(), e.querySelector('.ol-badge')?.textContent?.trim(),
      e.querySelector('.ol-kurz')?.textContent?.trim() ?? null];
    expect(eintraege(h).map(zeile)).toEqual([
      ['frage', 'Nachricht', 'Worum soll es gehen?'],
      ['suche', 'Werkzeug', 'search_wlo_content'],
      ['ki', 'KI-Abschnitt', 'KI: 2 Werkzeuge'],
      ['ende', 'Ende', null],
    ]);
  });

  it('ein Schritt ohne Art trägt kein Etikett; eine unbekannte Art steht roh da', async () => {
    const h = await mount(schritteFeld(), [{ id: 'neu', typ: '' }, { id: 'alt', typ: 'gibtsnicht' }]);
    expect(eintraege(h)[0].querySelector('.ol-badge')).toBeNull();
    expect(eintraege(h)[1].querySelector('.ol-badge')?.textContent?.trim()).toBe('gibtsnicht');
  });

  it('die Suche trifft auch Art und Kurztext', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    const suche = h.el.querySelector<HTMLInputElement>('input[type="search"]')!;
    const suchen = async (text: string): Promise<string[]> => {
      suche.value = text;
      suche.dispatchEvent(new Event('input'));
      await h.fixture.whenStable();
      return eintraege(h).map((e) => e.querySelector('.ol-title')!.textContent!.trim());
    };
    expect(await suchen('werkzeug')).toEqual(['suche', 'ki']);
    expect(await suchen('worum soll')).toEqual(['frage']);
    expect(await suchen('search_wlo')).toEqual(['suche']);
  });

  it('eine Liste ohne Art-Feld zeigt weiter nur den Titel', async () => {
    const h = await mount(rootField(FLOWS).children![0], [{ id: 'GV-1', title: 'Erster' }]);
    expect(eintraege(h)[0].querySelector('.ol-badge')).toBeNull();
    expect(eintraege(h)[0].querySelector('.ol-kurz')).toBeNull();
  });

  it('filterEntries sucht in Titel, Zusatz, Etikett und Kurztext', () => {
    const liste = [{ id: 0, title: 'a', badge: 'Werkzeug', kurz: 'suche im Bestand' }, { id: 1, title: 'b', note: 'x' }];
    expect(filterEntries(liste, 'WERK').map((e) => e.id)).toEqual([0]);
    expect(filterEntries(liste, 'bestand').map((e) => e.id)).toEqual([0]);
    expect(filterEntries(liste, 'x').map((e) => e.id)).toEqual([1]);
  });

  it('meldet, welcher Eintrag offen ist — für die Markierung im Ablaufbild', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    expect(h.aktuell.at(-1)).toBe(0);
    eintraege(h)[2].click();
    await h.fixture.whenStable();
    expect(h.aktuell.at(-1)).toBe(2);
  });
});

describe('Liste — Verschieben (Paket D)', () => {
  it('„Nach unten“ tauscht den gewählten Schritt mit dem folgenden und bleibt bei ihm', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    knopf(h, 'frage nach unten verschieben').click();
    const edit = h.emitted.at(-1) as { kind: string; path: unknown; value: { id: string }[] };
    expect([edit.kind, edit.path]).toEqual(['set', ['schritte']]);
    expect(edit.value.map((s) => s.id)).toEqual(['suche', 'frage', 'ki', 'ende']);
    await neuerWert(h, edit.value);
    expect(eintraege(h)[1].getAttribute('aria-current')).toBe('true');
    expect(eintraege(h)[1].textContent).toContain('frage');
    // die neue Stelle wird angesagt
    expect(h.el.querySelector('.ol-moved[role="status"]')?.textContent).toContain('frage: jetzt Stelle 2 von 4');
  });

  it('„Nach oben“ tauscht mit dem Vorgänger', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    eintraege(h)[2].click();
    await h.fixture.whenStable();
    knopf(h, 'ki nach oben verschieben').click();
    const edit = h.emitted.at(-1) as { value: { id: string }[] };
    expect(edit.value.map((s) => s.id)).toEqual(['frage', 'ki', 'suche', 'ende']);
  });

  it('am Rand bleibt der Knopf im Fokus erreichbar, wirkt aber nicht (aria-disabled)', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    const hoch = knopf(h, 'frage nach oben verschieben');
    expect(hoch.getAttribute('aria-disabled')).toBe('true');
    expect(hoch.disabled).toBe(false);
    const vorher = h.emitted.length;
    hoch.click();
    expect(h.emitted.length).toBe(vorher);
    expect(knopf(h, 'frage nach unten verschieben').getAttribute('aria-disabled')).toBeNull();
    eintraege(h)[3].click();
    await h.fixture.whenStable();
    expect(knopf(h, 'ende nach unten verschieben').getAttribute('aria-disabled')).toBe('true');
  });

  it('jede Liste kann verschieben, eine Map nicht (ihre Reihenfolge trägt nichts)', async () => {
    const liste = await mount(rootField(FLOWS).children![0], [{ id: 'GV-1' }, { id: 'GV-2' }]);
    knopf(liste, 'GV-1 nach unten verschieben').click();
    expect((liste.emitted.at(-1) as { value: { id: string }[] }).value.map((f) => f.id)).toEqual(['GV-2', 'GV-1']);
    const karte = await mount(rootField({
      type: 'object',
      properties: { rules: { type: 'object', additionalProperties: { type: 'object', properties: { a: { type: 'string' } } } } },
    }).children![0], { alpha: { a: '1' }, beta: { a: '2' } });
    expect([...karte.el.querySelectorAll('button')].some((b) => b.textContent?.includes('Nach oben'))).toBe(false);
  });
});

describe('Liste der Schritte — „Neu“ fragt zuerst die Art (Paket D)', () => {
  it('öffnet die Auswahl mit den acht Arten und je einem Satz dazu — angelegt ist noch nichts', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    document.body.appendChild(h.el);
    try {
      const neu = knopf(h, 'Neu');
      expect(neu.getAttribute('aria-expanded')).toBe('false');
      neu.click();
      await h.fixture.whenStable();
      await new Promise((r) => setTimeout(r, 0));
      expect(h.emitted).toEqual([]);
      expect(neu.getAttribute('aria-expanded')).toBe('true');
      const wahl = h.el.querySelector('.ol-artwahl')!;
      expect(wahl.getAttribute('role')).toBe('group');
      // Befund 19: benannt über die sichtbare Überschrift — kein zweiter, gleichlautender Name
      expect(wahl.getAttribute('aria-label')).toBeNull();
      const titel = h.el.querySelector(`[id="${wahl.getAttribute('aria-labelledby')}"]`);
      expect(titel?.textContent?.trim()).toBe('Neu in Schritte: Art wählen');
      const arten = [...wahl.querySelectorAll<HTMLButtonElement>('button.ol-art')];
      expect(arten.map((a) => a.querySelector('.ol-art-name')?.textContent?.trim())).toEqual([
        'Nachricht', 'Modul', 'Werkzeug', 'Verzweigung', 'KI-Abschnitt', 'Auftrag (b-api)', 'Seite (Führung)', 'Ende']);
      expect(arten.every((a) => (a.querySelector('.ol-art-hinweis')?.textContent?.trim().length ?? 0) > 10)).toBe(true);
      // der Fokus steht auf der ersten Art
      expect(document.activeElement).toBe(arten[0]);
    } finally {
      h.el.remove();
    }
  });

  it('die Wahl legt den Schritt mit dieser Art ans Ende und wählt ihn — wenn der letzte Schritt gewählt ist', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    eintraege(h)[3].click();
    await h.fixture.whenStable();
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    [...h.el.querySelectorAll<HTMLButtonElement>('button.ol-art')][2].click();
    const edit = h.emitted.at(-1) as { kind: string; path: unknown; value: Record<string, unknown>[] };
    expect([edit.kind, edit.path]).toEqual(['set', ['schritte']]);
    expect(edit.value).toHaveLength(5);
    expect(edit.value[4]['typ']).toBe('werkzeug');
    expect(edit.value.slice(0, 4)).toEqual(SCHRITTE);
    await neuerWert(h, edit.value);
    expect(h.el.querySelector('.ol-artwahl')).toBeNull();
    expect(eintraege(h)[4].getAttribute('aria-current')).toBe('true');
    // nur die Felder dieser Art: das Werkzeug ja, der Flow des Auftrags nicht
    expect(h.el.querySelector('.ol-editor [id$="werkzeug"]')).not.toBeNull();
    expect(h.el.querySelector('.ol-editor [id$="flow"]')).toBeNull();
  });

  it('„Abbrechen“ und Escape schließen die Auswahl, ohne etwas anzulegen; der Fokus geht zu „Neu“ zurück', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    document.body.appendChild(h.el);
    try {
      knopf(h, 'Neu').click();
      await h.fixture.whenStable();
      knopf(h, 'Abbrechen').click();
      await h.fixture.whenStable();
      expect(h.el.querySelector('.ol-artwahl')).toBeNull();
      expect(document.activeElement).toBe(knopf(h, 'Neu'));
      knopf(h, 'Neu').click();
      await h.fixture.whenStable();
      h.el.querySelector<HTMLButtonElement>('button.ol-art')!
        .dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      await h.fixture.whenStable();
      expect(h.el.querySelector('.ol-artwahl')).toBeNull();
      expect(h.emitted).toEqual([]);
    } finally {
      h.el.remove();
    }
  });

  it('Paket C: der neue Schritt steht hinter dem gewählten, nicht am Ende — die Reihenfolge zählt', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    eintraege(h)[1].click();
    await h.fixture.whenStable();
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    [...h.el.querySelectorAll<HTMLButtonElement>('button.ol-art')][0].click();
    const edit = h.emitted.at(-1) as { kind: string; path: unknown; value: Record<string, unknown>[] };
    expect([edit.kind, edit.path]).toEqual(['set', ['schritte']]);
    expect(edit.value.map((s) => s['id'] || `neu:${String(s['typ'])}`))
      .toEqual(['frage', 'suche', 'neu:nachricht', 'ki', 'ende']);
    await neuerWert(h, edit.value);
    // gewählt ist der neue Schritt, an seiner Stelle
    expect(eintraege(h)[2].getAttribute('aria-current')).toBe('true');
    expect(h.aktuell.at(-1)).toBe(2);
  });

  it('Paket C: ohne eigene Wahl ist der erste Schritt offen — der neue steht hinter ihm', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    [...h.el.querySelectorAll<HTMLButtonElement>('button.ol-art')][7].click();
    const edit = h.emitted.at(-1) as { value: Record<string, unknown>[] };
    expect(edit.value.map((s) => s['id'] || `neu:${String(s['typ'])}`))
      .toEqual(['frage', 'neu:ende', 'suche', 'ki', 'ende']);
  });

  it('auch in einer leeren Liste: erst die Art, dann der erste Schritt', async () => {
    const h = await mount(schritteFeld(), []);
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    h.el.querySelector<HTMLButtonElement>('button.ol-art')!.click();
    const edit = h.emitted.at(-1) as { value: Record<string, unknown>[] };
    expect(edit.value.map((s) => s['typ'])).toEqual(['nachricht']);
  });

  it('eine Liste ohne Art-Feld legt wie bisher sofort an — am Ende', async () => {
    const h = await mount(rootField(FLOWS).children![0], [{ id: 'GV-1' }, { id: 'GV-2' }]);
    const neu = knopf(h, 'Neu');
    expect(neu.getAttribute('aria-expanded')).toBeNull();
    neu.click();
    const liste = (h.emitted.at(-1) as { value: Record<string, unknown>[] }).value;
    expect(liste).toHaveLength(3);
    expect(liste.slice(0, 2)).toEqual([{ id: 'GV-1' }, { id: 'GV-2' }]);
    expect(h.el.querySelector('.ol-artwahl')).toBeNull();
  });
});

// ── Review Studio (Plan 2026-11-20) ─────────────────────────────────────────────────────────────
async function suche(h: Harness, text: string): Promise<void> {
  const feld = h.el.querySelector<HTMLInputElement>('input[type="search"]')!;
  feld.value = text;
  feld.dispatchEvent(new Event('input'));
  await h.fixture.whenStable();
}
const kennungen = (edit: FormEdit | undefined): string[] =>
  ((edit as { value: Record<string, unknown>[] }).value).map((s) => String(s['id'] || `neu:${String(s['typ'])}`));
const arten = (h: Harness) => [...h.el.querySelectorAll<HTMLButtonElement>('button.ol-art')];
const wege = (h: Harness) => [...h.el.querySelectorAll('.ol-wege li')].map((li) => li.textContent?.trim());

describe('Liste der Schritte — Review Studio', () => {
  it('Befund 1: Suche aktiv, nichts angeklickt — der neue Schritt steht hinter dem SICHTBAREN Schritt', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    await suche(h, 'KI-Abschnitt');
    // sichtbar und im Editor offen ist „ki“ (Stelle 2) — ohne dass ihn jemand angeklickt hat
    expect(eintraege(h).map((e) => e.querySelector('.ol-title')?.textContent?.trim())).toEqual(['ki']);
    expect(h.aktuell.at(-1)).toBe(2);
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    arten(h)[0].click();
    // vorher: hinter Schritt 0 („frage“) — eine stille Änderung der Reihenfolge, also des Ablaufs
    expect(kennungen(h.emitted.at(-1))).toEqual(['frage', 'suche', 'ki', 'neu:nachricht', 'ende']);
    await neuerWert(h, (h.emitted.at(-1) as { value: unknown }).value);
    expect(h.aktuell.at(-1)).toBe(3);
    // die Suche ist aufgehoben — sie verbärge den neuen Schritt
    expect(h.el.querySelector<HTMLInputElement>('input[type="search"]')!.value).toBe('');
  });

  it('Befund 20: Verschieben bei aktiver Suche hebt die Suche auf und sagt es an', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    await suche(h, 'KI-Abschnitt');
    knopf(h, 'ki nach oben verschieben').click();
    // getauscht wird mit dem wirklichen Nachbarn („suche“), den die Suche verbarg
    expect(kennungen(h.emitted.at(-1))).toEqual(['frage', 'ki', 'suche', 'ende']);
    await neuerWert(h, (h.emitted.at(-1) as { value: unknown }).value);
    expect(h.el.querySelector<HTMLInputElement>('input[type="search"]')!.value).toBe('');
    expect(eintraege(h)).toHaveLength(4);
    expect(eintraege(h)[1].getAttribute('aria-current')).toBe('true');
    const ansage = h.el.querySelector('.ol-moved[role="status"]')?.textContent ?? '';
    expect(ansage).toContain('ki: jetzt Stelle 2 von 4');
    expect(ansage).toContain('Die Suche ist aufgehoben');
  });

  it('Befund 13: Verschieben sagt, wessen Weg sich dadurch geändert hat — sichtbar und als Statusmeldung', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    expect(wege(h)).toEqual([]);
    // die Meldefläche steht von Anfang an da (eine Live-Region muss vor ihrem Inhalt existieren)
    const flaeche = h.el.querySelector('.ol-wege')!;
    expect(flaeche.getAttribute('role')).toBe('status');
    knopf(h, 'frage nach unten verschieben').click();
    await neuerWert(h, (h.emitted.at(-1) as { value: unknown }).value);
    // frage → suche → ki   wird   suche → frage → ki
    expect(wege(h)).toEqual(['„suche“ führt jetzt zu „frage“.', '„frage“ führt jetzt zu „ki“.']);
    expect(flaeche.textContent).toContain('Geänderte Wege');
  });

  it('Befund 13: auch Einfügen, Kopieren und Entfernen ändern Wege — und sagen es', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    eintraege(h)[1].click();
    await h.fixture.whenStable();
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    arten(h)[0].click();
    await h.fixture.whenStable();
    expect(wege(h)).toEqual(['„suche“ führt jetzt zum neuen Schritt.']);
    // Entfernen: der Schritt davor fällt jetzt zum übernächsten durch
    const g = await mount(schritteFeld(), SCHRITTE);
    eintraege(g)[2].click();
    await g.fixture.whenStable();
    knopf(g, 'Löschen: ki').click();
    await g.fixture.whenStable();
    expect(wege(g)).toEqual(['„suche“ führt jetzt zu „ende“.']);
    // wer ans Ende rückt, läuft aus
    const e = await mount(schritteFeld(), [SCHRITTE[0], SCHRITTE[3]]);
    eintraege(e)[1].click();
    await e.fixture.whenStable();
    knopf(e, 'ende nach oben verschieben').click();
    await e.fixture.whenStable();
    expect(wege(e)).toEqual(['„frage“ ist jetzt der letzte Schritt — der Ablauf endet dort ohne Ende-Schritt.']);
  });

  it('Befund 13: ohne geänderten Weg keine Meldung; andere Listen haben die Meldefläche nicht', async () => {
    const h = await mount(schritteFeld(), [
      { id: 'a', typ: 'nachricht', weiter: 'c' }, { id: 'b', typ: 'nachricht', weiter: 'c' }, { id: 'c', typ: 'ende' }]);
    knopf(h, 'a nach unten verschieben').click();
    await h.fixture.whenStable();
    expect(wege(h)).toEqual([]);
    const flows = await mount(rootField(FLOWS).children![0], [{ id: 'GV-1', title: 'Erster' }, { id: 'GV-2', title: 'Zweiter' }]);
    expect(flows.el.querySelector('.ol-wege')).toBeNull();
  });

  it('Befund 19: „Neu“ schaltet die Auswahl — ein zweiter Klick schließt sie wieder', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    const neu = knopf(h, 'Neu');
    neu.click();
    await h.fixture.whenStable();
    expect(h.el.querySelector('.ol-artwahl')).not.toBeNull();
    neu.click();
    await h.fixture.whenStable();
    expect(h.el.querySelector('.ol-artwahl')).toBeNull();
    expect(neu.getAttribute('aria-expanded')).toBe('false');
    expect(h.emitted).toEqual([]);
  });

  it('Befund 19: wer einen anderen Eintrag wählt, schließt die Auswahl', async () => {
    const h = await mount(schritteFeld(), SCHRITTE);
    knopf(h, 'Neu').click();
    await h.fixture.whenStable();
    eintraege(h)[2].click();
    await h.fixture.whenStable();
    expect(h.el.querySelector('.ol-artwahl')).toBeNull();
    expect(eintraege(h)[2].getAttribute('aria-current')).toBe('true');
    expect(h.emitted).toEqual([]);
  });
});
