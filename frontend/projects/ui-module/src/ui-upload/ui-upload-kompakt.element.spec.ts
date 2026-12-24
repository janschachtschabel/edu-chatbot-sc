// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import './ui-upload.element';
import {
  ANGEMELDET, ANONYM, datei, feld, fokus, host, istSichtbar, knopf, MIT_HAKEN, ORTE_ANONYM, ORTE_WLO, sichtbar, vor, waehle, waehleOrt, warte, warteAuf,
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
    knopf(wurzel, 'Nur Namen lesen (Inhalte bleiben auf deinem Gerät)')!.click();
    expect(h.antworten.mock.calls[0][0]).toMatchObject({ ort: 'namen', struktur: { name: '' }, zahlen: { ordner: 0 } });
  });

  it('mehrere Ordner ohne gemeinsame Wurzel stehen direkt oben', async () => {
    const { wurzel } = await feld([datei('A/a.pdf'), datei('B/b.pdf')]);
    expect([...wurzel.querySelectorAll('.u__baum > li [data-ordner]')].map((b) => (b as HTMLElement).dataset['ordner'])).toEqual(['A', 'B']);
  });

  it('lose Dateien ohne „0 Ordner“ auch in der Blase und in der Nur-lesen-Zeile', async () => {
    const { wurzel, h, el } = await feld([datei('a.pdf'), datei('b.pdf')]);
    knopf(wurzel, 'Nur Namen lesen (Inhalte bleiben auf deinem Gerät)')!.click();
    expect(h.antworten.mock.calls[0][1]).toBe('Nur die Namen gesendet – „Auswahl“: 2 Dateien.');
    const antwort = h.antworten.mock.calls[0][0];
    const zeile = () => wurzel.querySelector('[data-fokus="s:nurlesen"]')?.textContent;
    el.kontext = { ...el.kontext, nurLesen: true, antwort };
    expect(zeile()).toBe('Nur Namen gesendet: 2 Dateien.');
    el.kontext = { ...el.kontext, antwort: { ...antwort, aktion: 'erfasst', ort: undefined } };
    expect(zeile()).toBe('Erfasst: 2 Dateien.');
  });

  it('Dateinamen stehen in `bdi`: von rechts nach links rutscht die Größe sonst vor den Namen', async () => {
    const { wurzel } = await feld([datei('P/a.pdf')]);
    expect([...wurzel.querySelectorAll('.u__baum .u__name')].map((n) => [n.textContent, n.firstElementChild?.tagName]))
      .toEqual([['P', 'BDI'], ['a.pdf', 'BDI']]);
  });

  it('ein Baum ohne ein bedienbares Element ist mit der Tastatur zu erreichen — und nur der', async () => {
    const leere = (await feld([datei('a.pdf', 0), datei('b.pdf', 0)])).wurzel;
    const baum = leere.querySelector<HTMLElement>('.u__baum')!;
    expect([baum.tabIndex, baum.getAttribute('aria-label')]).toEqual([0, 'Ausgewählte Dateien und Rollen']);
    document.body.innerHTML = '';
    const mitFeld = (await feld([datei('a.pdf'), datei('b.pdf', 0)])).wurzel;
    expect(mitFeld.querySelector('.u__baum')!.hasAttribute('tabindex')).toBe(false);
    document.body.innerHTML = '';
    const mitOrdner = (await feld([datei('P/a.pdf', 0)])).wurzel;
    expect(mitOrdner.querySelector('.u__baum')!.hasAttribute('tabindex')).toBe(false);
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

  it('aus und wieder an: jede Datei bekommt ihre letzte Rolle zurück, auch nach „teils“', async () => {
    const { wurzel } = await feld(DREI());
    const klick = () => kaestchen(wurzel, 'P/A').click();
    stelleRolle(wurzel, 'a.pdf', 'struktur');
    stelleRolle(wurzel, 'b.pdf', 'beides');
    klick();
    expect(rollen(wurzel)).toEqual(['ignorieren', 'ignorieren', 'ignorieren']);
    klick();
    expect(rollen(wurzel)).toEqual(['struktur', 'beides', 'inhalt']);
    stelleRolle(wurzel, 'b.pdf', 'ignorieren');
    stelleRolle(wurzel, 'c.pdf', 'beides');
    klick();                                             // teils → alle
    expect(rollen(wurzel)).toEqual(['struktur', 'beides', 'beides']);
  });

  it('Material nur wegen der Fünfergrenze: ist wieder Platz, kommt die gemerkte Gliederung zurück', async () => {
    const { wurzel } = await feld([datei('P/A/a.pdf'), ...['v', 'w', 'x', 'y', 'z'].map((n) => datei(`P/${n}.pdf`))]);
    const klick = () => kaestchen(wurzel, 'P/A').click();
    const rolleVon = (name: string) => wurzel.querySelector<HTMLSelectElement>(`select[aria-label="Rolle von ${name}"]`)!.value;
    stelleRolle(wurzel, 'a.pdf', 'struktur');
    klick();
    for (const n of ['v', 'w', 'x', 'y', 'z']) stelleRolle(wurzel, `${n}.pdf`, 'struktur');
    klick();
    expect(rolleVon('a.pdf')).toBe('inhalt');
    stelleRolle(wurzel, 'z.pdf', 'inhalt');
    klick();
    klick();
    expect(rolleVon('a.pdf')).toBe('struktur');
  });

  it('eine neue Auswahl fängt ohne gemerkte Rollen an', async () => {
    const { wurzel } = await feld(DREI());
    stelleRolle(wurzel, 'a.pdf', 'struktur');
    await waehle(wurzel, DREI());
    kaestchen(wurzel, 'P/A').click();
    kaestchen(wurzel, 'P/A').click();
    expect(rollen(wurzel)).toEqual(['inhalt', 'inhalt', 'inhalt']);
  });

  it('die Ansage nennt nach jeder Änderung auch die Rollen', async () => {
    const { wurzel } = await feld(DREI());
    const ansage = () => wurzel.querySelector('[aria-live]')?.textContent;
    expect(ansage()).toBe('2 Ordner, 3 Dateien. Rollen: 3 Material');
    stelleRolle(wurzel, 'a.pdf', 'struktur');
    expect(ansage()).toBe('2 Ordner, 3 Dateien. Rollen: 1 Gliederung · 2 Material');
    kaestchen(wurzel, 'P/A').click();
    expect(ansage()).toContain('Rollen: keine');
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
    expect(zeile('tool.exe').textContent).toContain('2 kB · nicht in edu-sharing');
    expect(beschreibung('tool.exe')[0]).toBe('nicht in edu-sharing');
    expect(zeile('folien.pptx').textContent).not.toContain('·');
    expect(zeile('leer.pdf').querySelector('.u__zahl')!.textContent).toBe('leer');        // nicht „1 kB“
    expect(beschreibung('leer.pdf')[0]).toBe('leer');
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

const KURZ_CHAT = 'Der Chat und sein KI-Modell lesen Ordner- und Dateinamen und den Text; die Dateien selbst speichert er nicht. 24 Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht, ein Entwurf daraus bleibt.';
const KURZ_WLO = 'Die Vorschau legt noch nichts ab. Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.';
const OHNE_META = 'Metadaten entstehen dabei nicht.';
const OCR = 'Gescannte Seiten gehen als Bild an das KI-Modell.';
const VOLL_WLO = '„In edu-sharing ablegen und erschließen“ legt die Dateien in deinem Bereich in edu-sharing ab; dort bleiben sie, bis du sie löschst. Eine KI liest ihren Text und setzt Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu.';
const LIEST_META = ' Für einen Entwurf liest das Chat-Modell danach auch die Metadaten.';
const LIEST_TEXT = ' Für einen Entwurf liest das Chat-Modell danach auch den Text der Gliederung.';
const LIEST_BEIDES = ' Für einen Entwurf liest das Chat-Modell danach auch die Metadaten und den Text der Gliederung.';
const PDFS = () => [datei('P/a.pdf'), datei('P/b.pdf')];
const mehr = (w: ShadowRoot, was: string) => w.querySelector(`button[data-mehr="${was}"]`) as HTMLButtonElement;
const karte = (w: ShadowRoot, ort: string) => w.querySelector(`input[data-ort="${ort}"]`)!.closest('.u__ort') as HTMLElement;

describe('UK-4: Rollenzeile, Frage, Texte, Knöpfe', () => {
  it('Chat: kurze Zeile, kurzer Satz mit Frist und KI — das Ausführliche erst unter „Genauer“', async () => {
    const { wurzel } = await feld(PDFS(), ANGEMELDET);
    waehleOrt(wurzel, 'chat');
    const text = sichtbar(wurzel);
    expect(karte(wurzel, 'chat').textContent).toBe('Nur lesenNichts wird in edu-sharing abgelegt. Bis 10 Dateien.');
    expect(text).toContain(KURZ_CHAT);
    expect(text).not.toContain('Alle anderen Dateien bleiben auf deinem Gerät.');
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel)).toContain('Der Chat liest den Text. 24 Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht. Bis 10');
    expect(sichtbar(wurzel)).toContain('Alle anderen Dateien bleiben auf deinem Gerät.');
  });

  it('WLO mit Häkchen: die Folge des Häkchens und der Verbleib stehen da, die Aufzählung nur einmal', async () => {
    const { wurzel } = await feld(PDFS(), MIT_HAKEN);
    const text = sichtbar(wurzel);
    expect(text).toContain('Die Dateien bleiben in deinem Bereich in edu-sharing, bis du sie löschst.');
    expect(text).toContain('Eine KI liest den Text und setzt Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu.');
    expect(text).toContain(KURZ_WLO);
    expect(text).not.toContain(OHNE_META);
    expect(text.match(/Zielgruppe, Typ und Sprache/g)).toHaveLength(1);
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel)).toContain(VOLL_WLO);
    expect(sichtbar(wurzel)).toContain('Das dauert ein paar Minuten.');
  });

  it('WLO ohne Häkchen im Schritt: sagt, dass WLO keine Metadaten erzeugt', async () => {
    const { wurzel } = await feld(PDFS(), ANGEMELDET);
    expect(sichtbar(wurzel)).toContain(`${KURZ_WLO} ${OHNE_META}`);
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel)).toContain('„In edu-sharing ablegen“ legt die Dateien');
  });

  it('WLO ohne Metadaten-Flow: die Einschränkung mit Grund steht ohne Klick da', async () => {
    const orte = { ...ORTE_WLO, wlo: { geht: true, hinweis: 'ohne_erschliessung', grund_erschliessung: 'dienst_nicht_erreichbar' } };
    const { wurzel } = await feld(PDFS(), { ...MIT_HAKEN, orte });
    expect(sichtbar(wurzel)).toContain('Die Dateien bleiben in deinem Bereich in edu-sharing, bis du sie löschst. Metadaten lassen sich gerade nicht erzeugen (der Dienst dafür ist gerade nicht erreichbar).');
  });

  it('gesperrter Ort: der Grund steht ohne Klick auf der Karte und beschreibt den Radioknopf', async () => {
    const { wurzel } = await feld(PDFS(), ANONYM);
    expect(sichtbar(wurzel)).toContain('nicht wählbar – melde dich über den Konto-Knopf unten an');
    expect(karte(wurzel, 'wlo').classList.contains('u__ort--aus')).toBe(true);
    const radio = wurzel.querySelector('input[data-ort="wlo"]')!;
    expect(wurzel.getElementById(radio.getAttribute('aria-describedby')!)?.textContent).toContain('nicht wählbar');
  });

  it('gehen nur die Namen: der Satz ist schon kurz, ohne „Genauer“', async () => {
    const orte = { vorauswahl: 'namen', chat: { geht: false, grund: 'aus' }, wlo: { geht: false, grund: 'aus' }, namen: { geht: true } };
    const { wurzel } = await feld(PDFS(), { ...ANONYM, orte });
    expect(sichtbar(wurzel)).toContain('Ordner- und Dateinamen gehen an den Chat und sein KI-Modell; alle Inhalte bleiben auf deinem Gerät.');
    expect(mehr(wurzel, 'genauer')).toBeNull();
    expect(wurzel.querySelector('.u__haupt')?.textContent).toBe('Nur Namen lesen (Inhalte bleiben auf deinem Gerät)');
  });

  it('der OCR-Satz steht ohne Klick da und unter „Genauer“ nicht noch einmal', async () => {
    const orte = { ...ORTE_ANONYM, chat: { ...ORTE_ANONYM.chat, texterkennung: true } };
    const { wurzel } = await feld(PDFS(), { ...ANONYM, orte });
    expect(sichtbar(wurzel)).toContain(`${KURZ_CHAT} ${OCR}`);
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel).split(OCR)).toHaveLength(2);
  });

  it.each([['chat', 'de'], ['wlo', 'de'], ['chat', 'en'], ['wlo', 'en']] as const)(
    '„Genauer“ wiederholt den Satz direkt darüber nicht (%s, %s)', async (ort, sprache) => {
      const { wurzel } = await feld(PDFS(), MIT_HAKEN, { sprache });
      waehleOrt(wurzel, ort);
      mehr(wurzel, 'genauer').click();
      const satz = sprache === 'de' ? 'Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.' : 'Folder and file names go to the chat and its AI model.';
      // beim Chat sagt schon der kurze Satz, dass er Ordner- und Dateinamen liest — der volle fällt ganz weg
      expect(sichtbar(wurzel).split(satz)).toHaveLength(ort === 'chat' ? 1 : 2);
      if (ort === 'chat') expect(sichtbar(wurzel)).toMatch(/lesen Ordner- und Dateinamen|read folder and file names/);
    });

  it('„Genauer“: benannt, `aria-expanded`, bleibt nach dem Ortswechsel offen, der Fokus bleibt', async () => {
    const { wurzel } = await feld(PDFS(), MIT_HAKEN);
    const zu = mehr(wurzel, 'genauer');
    expect(zu.textContent).toBe('Genauer');
    expect(zu.getAttribute('aria-label')).toBe('Genauer: was mit den Dateien geschieht');
    expect(zu.getAttribute('aria-expanded')).toBe('false');
    expect(istSichtbar(wurzel.getElementById(zu.getAttribute('aria-controls')!)!)).toBe(false);
    zu.focus();
    zu.click();
    expect(mehr(wurzel, 'genauer').getAttribute('aria-expanded')).toBe('true');
    expect(wurzel.activeElement).toBe(mehr(wurzel, 'genauer'));
    waehleOrt(wurzel, 'chat');
    expect(mehr(wurzel, 'genauer').getAttribute('aria-expanded')).toBe('true');
    expect(sichtbar(wurzel)).toContain('Alle anderen Dateien bleiben auf deinem Gerät.');
  });

  it('Rollenzeile: nur Werte über null; die Legende steckt hinter „Erklären“ und beschreibt die Felder weiter', async () => {
    const { wurzel } = await feld([datei('P/Lehrplan.pdf'), ...PDFS(), datei('P/c.pdf')], ANGEMELDET);
    const zeile = () => wurzel.querySelector('.u__rollen')!.textContent;
    stelleRolle(wurzel, 'Lehrplan.pdf', 'struktur');
    expect(zeile()).toBe('Rollen: 1 Gliederung · 3 Material Erklären');
    stelleRolle(wurzel, 'a.pdf', 'beides');
    expect(zeile()).toBe('Rollen: 1 Gliederung · 2 Material · 1 Gliederung und Material Erklären');
    kaestchen(wurzel, 'P').click();
    expect(zeile()).toBe('Rollen: keine Erklären');
    const legende = wurzel.getElementById('u-legende')!;
    expect(istSichtbar(legende)).toBe(false);
    expect(wurzel.querySelector('select')!.getAttribute('aria-describedby')).toBe('u-legende');
    mehr(wurzel, 'rollen').click();
    expect(istSichtbar(wurzel.getElementById('u-legende')!)).toBe(true);
    expect(mehr(wurzel, 'rollen').getAttribute('aria-expanded')).toBe('true');
  });

  it('„Nur Namen lesen …“ steht zweizeilig neben dem Hauptknopf, der Text bleibt', async () => {
    const { wurzel } = await feld(PDFS(), ANONYM);
    const namen = knopf(wurzel, 'Nur Namen lesen (Inhalte bleiben auf deinem Gerät)')!;
    expect(namen.classList.contains('u__haupt')).toBe(false);
    expect([...namen.children].map((x) => x.textContent)).toEqual(['Nur Namen lesen', '(Inhalte bleiben auf deinem Gerät)']);
    expect(vor(knopf(wurzel, 'Dateien lesen'), namen)).toBe(true);
  });

  it('die gewählte Karte trägt die Auszeichnung; der Name des Radioknopfs ist nur der Ort', async () => {
    const { wurzel } = await feld(PDFS(), MIT_HAKEN);
    expect(karte(wurzel, 'wlo').classList.contains('u__ort--an')).toBe(true);
    expect(karte(wurzel, 'chat').classList.contains('u__ort--an')).toBe(false);
    expect(wurzel.querySelector('input[data-ort="wlo"]')!.closest('label')?.textContent).toBe('Lesen und erschließen');
  });

  it('auf Englisch', async () => {
    const { wurzel } = await feld(PDFS(), ANGEMELDET, { sprache: 'en' });
    expect(sichtbar(wurzel)).toContain('Roles: 2 material Explain');
    expect(sichtbar(wurzel)).toContain('The files stay in your area in edu-sharing until you delete them.');
    expect(sichtbar(wurzel)).toContain('The preview does not store anything yet. Folder and file names go to the chat and its AI model. No metadata is created.');
    expect(sichtbar(wurzel)).toContain('Nothing is stored in edu-sharing. Up to 10 files.');
    waehleOrt(wurzel, 'chat');
    expect(sichtbar(wurzel)).toContain('The chat and its AI model read folder and file names and the text; the files themselves are not kept. 24 hours after last use the text is no longer available and will be deleted, a draft made from it stays. More');
  });
});

const plan = (erschliessen: boolean) => ({
  batch_token: 'tok-1234567890', layout: 'folder', ordner: 'P', gesamt: 2, erschliessen,
  eintraege: [{ index: 0, titel: 'a', art: 'pdf', groesse: 2000, name: 'a.pdf' }, { index: 1, titel: 'b', art: 'pdf', groesse: 5000, name: 'b.pdf' }],
});
/** Bis zur Vorschau; das Senden einer Datei hängt, bis `weiter` gerufen wird. */
async function vorschau(daten: Record<string, unknown> = MIT_HAKEN, server = plan(true), kontext = {}) {
  const h = host();
  let weiter: () => void = () => undefined;
  const tor = new Promise<void>((r) => { weiter = r; });
  h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => {
    if (s.schritt === 'vorbereiten') return server;
    if (s.schritt === 'abschluss') return { stand: 'stored', bereits: false };
    await tor;
    return { index: s.index, stand: 'stored', link: `https://repo.test/n-${s.index}` };
  });
  const r = await feld([datei('P/a.pdf', 2000), datei('P/b.pdf', 5000)], daten, kontext, h);
  return { ...r, weiter };
}
const los = (w: ShadowRoot) => w.querySelector('button[data-uebertragen="los"]') as HTMLButtonElement | null;
const zurVorschau = async (w: ShadowRoot) => { knopf(w, 'Zur Vorschau')!.click(); await warteAuf(() => los(w)); };
const klappe = (w: ShadowRoot) => w.querySelector('details.u__auswahl') as HTMLDetailsElement | null;
const NUR_NAMEN = 'Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.';
const VERBLEIB = `${NUR_NAMEN} Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst.`;
const satzMit = (w: ShadowRoot, text: string) => [...w.querySelectorAll('p')].find((p) => p.textContent?.includes(text) && istSichtbar(p));

describe('UK-5: Läufe und Vorschau', () => {
  it('Vorschau: Baum und Rollen zugeklappt; nach „Abbrechen“ steht der Baum wieder offen da', async () => {
    const { wurzel } = await vorschau();
    expect(klappe(wurzel)).toBeNull();
    await zurVorschau(wurzel);
    expect(klappe(wurzel)!.open).toBe(false);
    expect(klappe(wurzel)!.querySelector('summary')?.textContent).toBe('Ausgewählte Dateien und Rollen');
    expect(istSichtbar(wurzel.querySelector('.u__baum')!)).toBe(false);
    expect(istSichtbar(wurzel.querySelector('.u__rollen')!)).toBe(false);
    klappe(wurzel)!.open = true;
    klappe(wurzel)!.dispatchEvent(new Event('toggle'));
    knopf(wurzel, 'Abbrechen')!.click();
    expect(klappe(wurzel)).toBeNull();
    expect(istSichtbar(wurzel.querySelector('.u__baum')!)).toBe(true);
    await zurVorschau(wurzel);
    expect(klappe(wurzel)!.open).toBe(false);          // ein neuer Lauf beginnt zugeklappt
  });

  it('aufgeklappt bleibt die Auswahl offen, wenn das Modul neu zeichnet', async () => {
    const { el, wurzel } = await vorschau();
    await zurVorschau(wurzel);
    klappe(wurzel)!.open = true;
    klappe(wurzel)!.dispatchEvent(new Event('toggle'));
    el.beschaeftigt = true;
    expect(klappe(wurzel)!.open).toBe(true);
  });

  it('der volle Satz steht vor dem Knopf, der ablegt — ohne Klick, ohne „Genauer“ (UO-3)', async () => {
    const { wurzel } = await vorschau();
    await zurVorschau(wurzel);
    const satz = satzMit(wurzel, VOLL_WLO)!;
    expect(satz.textContent).toBe(`Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. ${VOLL_WLO}${LIEST_META}`);
    expect(vor(satz, los(wurzel))).toBe(true);
    expect(satz.nextElementSibling?.contains(los(wurzel))).toBe(true);
    expect(mehr(wurzel, 'genauer')).toBeNull();
  });

  it('der Satz folgt dem Wert des Servers, nicht dem Häkchen', async () => {
    const { wurzel } = await vorschau(MIT_HAKEN, plan(false));
    await zurVorschau(wurzel);
    expect(vor(satzMit(wurzel, `„In edu-sharing ablegen“ legt die Dateien`), los(wurzel))).toBe(true);
    expect(sichtbar(wurzel)).toContain(OHNE_META);
    expect(sichtbar(wurzel)).not.toContain('Eine KI liest ihren Text');
  });

  it('auch beim Prüfen und beim Senden steht ein Satz zum Verbleib da; die Größe nur in der Vorschau', async () => {
    const { wurzel, weiter } = await vorschau();
    knopf(wurzel, 'Zur Vorschau')!.click();
    expect(sichtbar(wurzel)).toContain('bis du sie löschst');
    await warteAuf(() => los(wurzel));
    const staende = () => [...wurzel.querySelectorAll('.u__eintrag > .u__zahl')].map((x) => x.textContent);
    expect(staende()).toEqual(['2 kB', '5 kB']);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nach dieser Datei anhalten'));
    expect(staende()).toEqual(['wird übertragen', 'wartet']);
    expect(klappe(wurzel)!.open).toBe(false);
    // die Zustimmung ist gegeben: kein „Erst …“ mehr, der Verbleib und die Metadaten bleiben stehen
    const lauf = 'Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst. Metadaten entstehen erst im nächsten Schritt.' + LIEST_META;
    expect(vor(satzMit(wurzel, lauf), knopf(wurzel, 'Nach dieser Datei anhalten'))).toBe(true);
    weiter();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(staende()).toEqual(['abgelegt', 'abgelegt']);
    expect(vor(satzMit(wurzel, lauf), knopf(wurzel, 'Im Chat weitermachen'))).toBe(true);
  });

  it('nur abgelegt: der Satz ab dem Senden sagt, dass WLO keine Metadaten erzeugt', async () => {
    const { wurzel } = await vorschau(ANGEMELDET, plan(false));
    await zurVorschau(wurzel);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nach dieser Datei anhalten'));
    expect(sichtbar(wurzel)).toContain('Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst; Metadaten entstehen dabei nicht.');
  });

  it.each([
    ['nichts abgelegt', () => ({ stand: 'failed' }), NUR_NAMEN],
    ['abgewiesen', () => { throw Object.assign(new Error('x'), { code: 'passt_nicht' }); }, NUR_NAMEN],
    // kann trotzdem in WLO liegen — der Verbleib bleibt stehen, zu Metadaten lässt sich nichts sagen
    ['unklar', () => ({ stand: 'unverified' }), VERBLEIB],
    ['ohne Netz', () => { throw Object.assign(new Error('x'), { code: 'netz' }); }, VERBLEIB],
    ['allgemeiner Fehler', () => { throw new Error('x'); }, VERBLEIB],
  ])('Ergebnis, %s: der Satz verspricht nur, was stimmt', async (_, ergebnis, satz) => {
    const { h, wurzel } = await vorschau();
    await zurVorschau(wurzel);
    h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => (s.schritt === 'datei'
      ? { index: s.index, ...ergebnis() } : { stand: 'stored', bereits: false }));
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(satzMit(wurzel, 'Ordner- und Dateinamen gehen')?.textContent).toBe(satz);
  });

  it('unklar, dann hält ein zweiter Versuch anders an: der Verbleib bleibt stehen', async () => {
    const { h, wurzel } = await vorschau();
    await zurVorschau(wurzel);
    const antworten = (codes: string[]) => h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => {
      if (s.schritt !== 'datei') return { stand: 'stored', bereits: false };
      throw Object.assign(new Error('x'), { code: codes[s.index!] });
    });
    antworten(['zu_langsam', 'passt_nicht']);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nicht übertragene noch einmal senden'));
    antworten(['nur_angemeldet', 'nur_angemeldet']);
    knopf(wurzel, 'Nicht übertragene noch einmal senden')!.click();
    await warteAuf(() => wurzel.querySelector('.u__fehler'));
    expect(satzMit(wurzel, 'Ordner- und Dateinamen gehen')?.textContent).toBe(VERBLEIB);
    // eine neue Auswahl weiß davon nichts mehr
    await waehle(wurzel, [datei('P/a.pdf', 2000), datei('P/b.pdf', 5000)]);
    h.ablegen.mockImplementation(async (s: { schritt: string }) => {
      if (s.schritt === 'vorbereiten') return plan(true);
      throw Object.assign(new Error('x'), { code: 'passt_nicht' });
    });
    await zurVorschau(wurzel);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(satzMit(wurzel, 'Ordner- und Dateinamen gehen')?.textContent).toBe(NUR_NAMEN);
  });

  it('Vorschau und Ablegen nennen, was nicht mitgeht — in der Vorschau über dem Knopf', async () => {
    const r = await vorschau();
    await waehle(r.wurzel, [datei('P/a.pdf', 2000), datei('P/b.pdf', 5000), datei('P/tool.exe', 10, ''), datei('P/gross.pdf', 11 * 1024 * 1024)]);
    const fehlt = '1 Datei hat eine Art, die edu-sharing hier nicht annimmt. 1 Datei ist größer als 10 MB.';
    await zurVorschau(r.wurzel);
    expect(vor(satzMit(r.wurzel, fehlt), los(r.wurzel))).toBe(true);
    los(r.wurzel)!.click();
    await warteAuf(() => knopf(r.wurzel, 'Nach dieser Datei anhalten'));
    expect(satzMit(r.wurzel, fehlt)).toBeTruthy();
  });

  it('geht alles mit, steht nichts von ausgelassenen Dateien da', async () => {
    const { wurzel } = await vorschau();
    await zurVorschau(wurzel);
    expect(sichtbar(wurzel)).not.toContain('edu-sharing hier nicht annimmt');
  });

  it('ein Fehler vor dem Senden bringt den offenen Baum zurück', async () => {
    const { h, wurzel } = await vorschau();
    h.ablegen.mockRejectedValue(Object.assign(new Error('x'), { status: 503, code: 'nicht_erreichbar' }));
    knopf(wurzel, 'Zur Vorschau')!.click();
    expect(klappe(wurzel)).toBeTruthy();
    await warteAuf(() => wurzel.querySelector('.u__fehler'));
    expect(klappe(wurzel)).toBeNull();
    expect(knopf(wurzel, 'Zur Vorschau')).toBeTruthy();
  });

  it('ein Bedienelement behält den Fokus, ohne zu rollen; die Fehlerzeile holt der Browser ins Bild', async () => {
    const { h, wurzel } = await vorschau();
    const ruf = vi.spyOn(HTMLElement.prototype, 'focus');
    const rollt = () => ruf.mock.calls.at(-1)?.[0]?.preventScroll !== true;
    try {
      stelleRolle(wurzel, 'a.pdf', 'beides');
      expect([fokus(wurzel), rollt()]).toEqual(['d:0', false]);
      h.ablegen.mockRejectedValue(Object.assign(new Error('x'), { status: 503, code: 'nicht_erreichbar' }));
      knopf(wurzel, 'Zur Vorschau')!.focus();
      knopf(wurzel, 'Zur Vorschau')!.click();
      await warteAuf(() => wurzel.querySelector('.u__fehler'));
      // derselbe Schlüssel wie der Fortschritt davor, aber darüber klappte der Baum wieder auf
      expect(wurzel.activeElement).toBe(wurzel.querySelector('.u__fehler'));
      expect(rollt()).toBe(true);
    } finally {
      ruf.mockRestore();
    }
  });

  it('„Dateien lesen“ läuft: zugeklappte Auswahl, kurzer Satz mit „Genauer“ vor dem Knopf', async () => {
    const h = host();
    h.hochladen.mockImplementation(() => new Promise(() => undefined));
    const { wurzel } = await feld(PDFS(), ANONYM, {}, h);
    knopf(wurzel, 'Dateien lesen')!.click();
    await warteAuf(() => knopf(wurzel, 'Nach dieser Datei anhalten'));
    expect(klappe(wurzel)!.open).toBe(false);
    expect(vor(satzMit(wurzel, KURZ_CHAT), knopf(wurzel, 'Nach dieser Datei anhalten'))).toBe(true);
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel)).toContain('Alle anderen Dateien bleiben auf deinem Gerät.');
  });

  it('der Fokus fällt nie auf `body` — auch nicht, wenn er im jetzt zugeklappten Baum lag', async () => {
    const { wurzel } = await vorschau();
    knopf(wurzel, 'Zur Vorschau')!.click();
    await warteAuf(() => los(wurzel));
    klappe(wurzel)!.open = true;
    klappe(wurzel)!.dispatchEvent(new Event('toggle'));
    (wurzel.querySelector('[data-ordner="P"]') as HTMLElement).focus();
    klappe(wurzel)!.open = false;
    klappe(wurzel)!.dispatchEvent(new Event('toggle'));
    wurzel.querySelector<HTMLElement>('[data-ordner="P"]')!.click();      // zeichnet neu, der Baum ist zu
    expect(fokus(wurzel)).toBe('s:ablage');
  });

  it('„nur lesen“ mitten im Stapel: Titel und Stapel wie bisher, ohne Auswahl und Satz', async () => {
    const { el, wurzel } = await vorschau();
    await zurVorschau(wurzel);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nach dieser Datei anhalten'));
    el.kontext = { ...el.kontext, nurLesen: true };
    expect(sichtbar(wurzel)).toContain('Ordner und Dateien');
    expect(klappe(wurzel)).toBeNull();
    expect(sichtbar(wurzel)).not.toContain('gehen an den Chat');
    expect(knopf(wurzel, 'Nach dieser Datei anhalten')).toBeTruthy();
  });

  it('auf Englisch', async () => {
    const { wurzel } = await vorschau(MIT_HAKEN, plan(true), { sprache: 'en' });
    knopf(wurzel, 'Go to preview')!.click();
    await warteAuf(() => los(wurzel));
    expect(klappe(wurzel)!.querySelector('summary')?.textContent).toBe('Selected files and roles');
    expect(vor(satzMit(wurzel, '“Store in edu-sharing and enrich” stores the files in your area in edu-sharing;'), los(wurzel))).toBe(true);
  });
});

// Review 24.12.: der Chat liest nach dem Ablegen die Metadaten und den Volltext einer Gliederung für seinen Entwurf —
// auch ohne Häkchen. Das steht vor beiden Klicks.
describe('eine Gliederung in der Auswahl: der Chat liest ihren Text mit seinem KI-Modell', () => {
  const rolle = (w: ShadowRoot, name: string, wert: string) => {
    const wahl = [...w.querySelectorAll('select')].find((s) => s.getAttribute('aria-label') === `Rolle von ${name}`)!;
    wahl.value = wert;
    wahl.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const abwaehlen = (w: ShadowRoot) => {
    const h = w.querySelector('input[data-erschliessen]') as HTMLInputElement;
    h.checked = false;
    h.dispatchEvent(new Event('change', { bubbles: true }));
  };

  it.each(['struktur', 'beides'])('Rolle %s, mit und ohne Häkchen, vor „Zur Vorschau“', async (wert) => {
    const { wurzel } = await feld(PDFS(), MIT_HAKEN);
    expect(sichtbar(wurzel)).toContain(KURZ_WLO + LIEST_META);
    rolle(wurzel, 'a.pdf', wert);
    expect(vor(satzMit(wurzel, KURZ_WLO + LIEST_BEIDES), knopf(wurzel, 'Zur Vorschau'))).toBe(true);
    abwaehlen(wurzel);
    expect(vor(satzMit(wurzel, KURZ_WLO + LIEST_TEXT), knopf(wurzel, 'Zur Vorschau'))).toBe(true);
    // unter „Genauer“ nicht noch einmal
    mehr(wurzel, 'genauer').click();
    expect(sichtbar(wurzel).match(/Chat-Modell/g)).toHaveLength(1);
    rolle(wurzel, 'a.pdf', 'inhalt');
    expect(sichtbar(wurzel)).not.toContain('Chat-Modell');
  });

  it('im Schritt ohne Häkchen (freier Chat) ebenso', async () => {
    const { wurzel } = await feld(PDFS(), ANGEMELDET);
    rolle(wurzel, 'a.pdf', 'struktur');
    expect(sichtbar(wurzel)).toContain(`${KURZ_WLO} ${OHNE_META}${LIEST_TEXT}`);
  });

  it('eine Gliederung, die edu-sharing nicht annimmt, liest der Chat dort nicht', async () => {
    const { wurzel } = await feld([datei('P/a.pdf'), datei('P/plan.xyz')], ANGEMELDET);
    rolle(wurzel, 'plan.xyz', 'struktur');
    expect(sichtbar(wurzel)).toContain(KURZ_WLO);
    expect(sichtbar(wurzel)).not.toContain('Chat-Modell');
  });

  it.each([[true, LIEST_BEIDES], [false, LIEST_TEXT]])('in der Vorschau über dem Knopf und ab dem Senden (Häkchen %s)', async (an, satz) => {
    const { wurzel, weiter } = await vorschau(MIT_HAKEN, plan(an));
    rolle(wurzel, 'a.pdf', 'struktur');
    if (!an) abwaehlen(wurzel);
    await zurVorschau(wurzel);
    expect(vor(satzMit(wurzel, `neu.${satz}`) ?? satzMit(wurzel, `${OHNE_META}${satz}`), los(wurzel))).toBe(true);
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nach dieser Datei anhalten'));
    expect(satzMit(wurzel, 'bis du sie löschst')?.textContent).toContain(satz);
    weiter();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(satzMit(wurzel, 'bis du sie löschst')?.textContent).toContain(satz);
  });

  it('kam die Gliederung nicht an, verspricht das Ergebnis ihren Text nicht', async () => {
    const { h, wurzel } = await vorschau();
    rolle(wurzel, 'a.pdf', 'struktur');
    await zurVorschau(wurzel);
    h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => (s.schritt === 'datei'
      ? { index: s.index, stand: s.index ? 'stored' : 'failed' } : { stand: 'stored', bereits: false }));
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(satzMit(wurzel, 'bis du sie löschst')?.textContent).toContain(LIEST_META);
    expect(satzMit(wurzel, 'bis du sie löschst')?.textContent).not.toContain('Gliederung');
  });

  // solange „Nicht übertragene noch einmal senden“ dasteht, kann die Gliederung noch ankommen — auch dieser Klick braucht den Satz
  it.each([
    ['heilbar gescheitert, die andere liegt dort', 'erneut', true, 'bis du sie löschst'],
    ['unklar, die andere liegt dort', 'zu_langsam', true, 'bis du sie löschst'],
    ['heilbar gescheitert, nichts abgelegt', 'erneut', false, NUR_NAMEN],
    ['ohne Netz angehalten', 'netz', false, VERBLEIB],
  ])('Gliederung %s: das Ergebnis nennt ihren Text, solange der Knopf zum Nachsenden dasteht', async (_, code, andere, stelle) => {
    const { h, wurzel } = await vorschau();
    rolle(wurzel, 'a.pdf', 'struktur');
    await zurVorschau(wurzel);
    h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => {
      if (s.schritt !== 'datei') return { stand: 'stored', bereits: false };
      if (s.index === 0) throw Object.assign(new Error('x'), { code });
      if (andere) return { index: s.index, stand: 'stored' };
      throw Object.assign(new Error('x'), { code: 'passt_nicht' });
    });
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Nicht übertragene noch einmal senden'));
    const satz = satzMit(wurzel, stelle);
    expect(satz?.textContent).toContain(andere ? LIEST_BEIDES : LIEST_TEXT);
    expect(vor(satz, knopf(wurzel, 'Nicht übertragene noch einmal senden'))).toBe(true);
  });

  it('hält der Stapel ohne Nachsenden an, verspricht das Ergebnis den Text der Gliederung nicht', async () => {
    const { h, wurzel } = await vorschau();
    rolle(wurzel, 'b.pdf', 'struktur');
    await zurVorschau(wurzel);
    h.ablegen.mockImplementation(async (s: { schritt: string; index?: number }) => {
      if (s.schritt !== 'datei') return { stand: 'stored', bereits: false };
      if (s.index === 0) return { index: 0, stand: 'stored' };
      throw Object.assign(new Error('x'), { code: 'nur_angemeldet' });
    });
    los(wurzel)!.click();
    await warteAuf(() => knopf(wurzel, 'Im Chat weitermachen'));
    expect(knopf(wurzel, 'Nicht übertragene noch einmal senden')).toBeFalsy();
    expect(satzMit(wurzel, 'bis du sie löschst')?.textContent).not.toContain('Gliederung');
  });
});
