/**
 * Was Vorleser beim Bedienen der UI-Module hören (Bedienungs-Review UE-E, Befund 1), im gebauten Widget.
 *
 * Die Module stehen im Verlauf (`role="log"`, `aria-live="polite"`). Zeichnet ein Modul nach einem Klick Teile neu,
 * landeten sie dort als „neue Nachricht“: ein Kästchen im Upload las 260 Wörter vor. Gemessen wird, wie viele Wörter
 * je Handlung in eine wirksame Live-Region kommen — über den Verlauf (soll: keine) und über die eigenen
 * Statuszeilen (soll: der eine Satz). Die erste Anzeige eines Moduls und ein Statuswechsel sagen weiter an.
 */
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

import { expect, type Locator, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { type Harness, mount } from './fixtures/harness';
import { baumV2, type Kurz } from './fixtures/themenbaum';

interface Gehoert { verlauf: string[]; status: string[] }
type MitProtokoll = Window & { __gehoert: Gehoert };

const CORS = { 'Access-Control-Allow-Origin': '*' };

/** Beobachtet das Dokument und jeden Shadow Root: jeder eingefügte Text mit der Region, die für ihn gilt. */
function protokolliere() {
  const fenster = window as unknown as MitProtokoll;
  fenster.__gehoert = { verlauf: [], status: [] };
  const IMPLIZIT: Record<string, string> = { log: 'polite', status: 'polite', alert: 'assertive' };
  const region = (knoten: Node): 'verlauf' | 'status' | null => {
    for (let k: Node | null = knoten; k; k = k.parentNode ?? (k as ShadowRoot).host ?? null) {
      if (!(k instanceof Element)) continue;
      const rolle = k.getAttribute('role') ?? '';
      const wert = k.getAttribute('aria-live') ?? IMPLIZIT[rolle];
      if (wert === 'off') return null;
      if (wert) return rolle === 'log' ? 'verlauf' : 'status';
    }
    return null;
  };
  /** Der Text, wie ein Vorleser ihn bekommt: ohne Stile und verborgene Teile, mit dem Inhalt der Shadow Roots. */
  const text = (k: Node): string => {
    if (k instanceof Text) return k.data;
    if (k instanceof Element && (k.matches('style, script, [aria-hidden="true"], [hidden]'))) return '';
    return [...((k as Element).shadowRoot ?? k).childNodes].map(text).join(' ');
  };
  const merke = (k: Node) => {
    const worte = text(k).split(/\s+/).filter(Boolean);
    const wo = worte.length ? region(k) : null;
    if (wo) fenster.__gehoert[wo].push(...worte);
  };
  const beobachter = new MutationObserver((eintraege) => {
    const neu = new Set(eintraege.flatMap((e) => (e.type === 'childList' ? [...e.addedNodes] : [e.target])));
    for (const k of neu) if (k.isConnected) merke(k);
  });
  const WAS = { childList: true, characterData: true, subtree: true };
  beobachter.observe(document, WAS);
  const original = Element.prototype.attachShadow;
  Element.prototype.attachShadow = function anhaengen(init: ShadowRootInit) {
    const wurzel = original.call(this, init);
    beobachter.observe(wurzel, WAS);
    return wurzel;
  };
}

const manifest = (ordner: string) => JSON.parse(readFileSync(
  resolve(process.cwd(), `projects/ui-module/src/${ordner}/manifest.json`), 'utf8')) as
  { version: number; beispiele: { daten: Record<string, unknown> }[] };

function block(modul: string, daten: Record<string, unknown>, mehr: Record<string, unknown> = {}) {
  return { block_id: 'a1a2a3a4a5a6a7a8', modul, version: 1, art: 'anzeigen', status: 'nur_anzeige', daten,
    text: 'Textfassung', antwort: null, ...mehr };
}

async function zeige(page: Page, b: ReturnType<typeof block>, extra: Record<string, unknown> = {},
  attrs: Record<string, string> = {}): Promise<{ w: Harness; kasten: Locator }> {
  await page.addInitScript(protokolliere);
  const w = await mount(page, { attrs });
  await page.route('**/api/ui/auftrag/stand', (r) =>
    r.fulfill({ json: { stand: 'laeuft', fertig: 3, gesamt: 9 }, headers: CORS }));
  w.enqueue(chatResponse({ content: 'Bitte sehr.', ui: { ui_bloecke: [b] }, ...extra }),
    chatResponse({ content: 'Danke.' }));
  await w.open();
  await page.locator('.chat-input').fill('Hallo');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  return { w, kasten: page.locator('.ui-block') };
}

const gehoert = (page: Page) => page.evaluate(() => (window as unknown as MitProtokoll).__gehoert);

/** Wartet, bis das Modul nach der ersten Anzeige still ist, und zählt ab da neu. */
async function abJetzt(page: Page, kasten: Locator) {
  await expect(kasten).toHaveAttribute('aria-live', 'off');
  await page.evaluate(() => { (window as unknown as MitProtokoll).__gehoert = { verlauf: [], status: [] }; });
}

/** Nichts über den Verlauf; über die Statuszeilen ein kurzer Satz (mit `satz`: dieser). */
async function nurStatus(page: Page, handlung: string, satz?: RegExp) {
  if (satz) await expect.poll(async () => (await gehoert(page)).status.join(' '), { message: handlung }).toMatch(satz);
  const { verlauf, status } = await gehoert(page);
  test.info().annotations.push({ type: 'Wörter', description: `${handlung}: Verlauf ${verlauf.length}, Status ${status.length}` });
  expect(verlauf, `${handlung}: über den Verlauf`).toEqual([]);
  expect(status.length, `${handlung}: ${status.join(' ')}`).toBeLessThanOrEqual(30);
}

const ORDNER: string[] = [];
test.afterAll(() => { for (const o of ORDNER) rmSync(o, { recursive: true, force: true }); });

function ordner(): string {
  const wurzel = mkdtempSync(join(tmpdir(), 'ansage-'));
  ORDNER.push(wurzel);
  for (const o of ['mechanik', 'optik', 'akustik']) {
    mkdirSync(join(wurzel, 'Physik', o), { recursive: true });
    for (let i = 1; i <= 5; i++) writeFileSync(join(wurzel, 'Physik', o, `${o}_blatt_${i}.pdf`), 'x');
  }
  return join(wurzel, 'Physik');
}

test('Upload: Dateien wählen und eine Rolle abwählen liest nicht das ganze Modul vor', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_upload', {
    zweck: 'bereitstellen', erschliessen: true, schalter: { dokument_im_chat: true, ablage_in_wlo: true },
    grenzen: { max_dateien: 500, max_tiefe: 8, max_mb_datei: 50, max_mb_ablage: 50, lokal_max_dateien: 10,
      lokal_max_mb_gesamt: 50, lokal_max_mb_datei: 50, lokal_aufbewahrung_h: 24 },
    orte: { vorauswahl: 'wlo', chat: { geht: true, ueber_grenze: 'ueber_grenze' }, wlo: { geht: true }, namen: { geht: true } },
  }, { art: 'abfragen', status: 'offen' }));
  await kasten.locator('input[webkitdirectory]').waitFor({ state: 'attached' });
  await abJetzt(page, kasten);
  await kasten.locator('input[webkitdirectory]').setInputFiles(ordner());
  await expect(kasten.getByRole('radio').first()).toBeVisible();
  await nurStatus(page, 'Upload, Ordner gewählt', /15/);
  await abJetzt(page, kasten);
  await kasten.getByRole('checkbox').first().click();
  await expect(kasten.getByRole('checkbox').first()).not.toBeChecked();
  await nurStatus(page, 'Upload, Kästchen');
});

test('Themen: Aufklappen', async ({ page }) => {
  const kinder = ['Hebel', 'Kräfte', 'Reibung'].map((titel, i): Kurz => [`h${i}`, titel, { inhalte_anzahl: 3 }]);
  const { kasten } = await zeige(page, block('ui_themenbaum', baumV2(
    ['Mechanik', 'Optik'].map((titel, i): Kurz => [`t${i}`, titel, { inhalte_anzahl: 5 }, kinder]), 'Physik',
    { wurzel_wlo_id: 'w', wurzel_url: 'https://x.test/' }), { version: 2 }));
  await abJetzt(page, kasten);
  await kasten.getByRole('treeitem', { name: 'Mechanik' }).click();
  await expect(kasten.getByRole('treeitem', { name: 'Hebel' })).toBeVisible();
  await nurStatus(page, 'Themen, aufgeklappt');
});

test('Abgleich: Abschnitt und Zweig', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_strukturabgleich', manifest('ui-strukturabgleich').beispiele[1].daten));
  await expect(kasten.getByRole('tree')).toBeVisible();
  await abJetzt(page, kasten);
  await kasten.locator('summary').first().click();
  await kasten.getByRole('treeitem').first().click();
  await nurStatus(page, 'Abgleich, geklappt');
});

test('Entwurf: ein neuer Knoten sagt einen Satz an, nicht den Baum', async ({ page }) => {
  const m = manifest('ui-strukturentwurf');
  const { kasten } = await zeige(page, block('ui_strukturentwurf', m.beispiele[0].daten,
    { version: m.version, art: 'abfragen', status: 'offen' }));
  await expect(kasten.getByRole('tree')).toBeVisible();
  await abJetzt(page, kasten);
  await kasten.getByRole('treeitem').first().focus();
  await page.keyboard.press('Alt+Shift+ArrowDown');
  await nurStatus(page, 'Entwurf, verschoben', /nach unten verschoben/);
});

test('Freigabe: Liste zeigen bleibt still, die Quittung nach „Freigeben“ wird angesagt', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_inhaltsrahmen', { titel: 'Freigabe', art: 'schreib_vorschau', markdown: 'x',
    freigabe: { ablauf: 'a', id: 'f', anzahl: 30, metadaten: true, probleme: [],
      eintraege: Array.from({ length: 30 }, (_, i) => ({ titel: `Blatt ${i}`, ordner: '' })) } }));
  await abJetzt(page, kasten);
  await kasten.getByRole('button', { name: /Liste zeigen/ }).click();
  await expect(kasten.getByText('Blatt 3', { exact: true })).toBeVisible();
  await nurStatus(page, 'Freigabe, Liste');
  await kasten.getByRole('button', { name: 'Freigeben' }).click();
  await expect.poll(async () => (await gehoert(page)).status.join(' ')).toContain('Entscheidung gesendet: Freigeben');
});

test('Kacheln: „Mehr anzeigen“ sagt die neue Zahl an', async ({ page }) => {
  const karten = Array.from({ length: 12 }, (_, i) => ({ node_id: `n${i}`, title: `Material ${i}`, node_type: 'content',
    url: `https://x.test/${i}`, description: 'Text', disciplines: [], educational_contexts: [], keywords: [],
    learning_resource_types: [], license: '', publisher: '', topic_pages: [] }));
  const { kasten } = await zeige(page, block('ui_trefferliste', { karten, such_metas: [], seiten: null, typ_fokus: '' }),
    { cards: karten }, { 'show-cards': 'always' });
  await abJetzt(page, kasten);
  await kasten.getByRole('button', { name: 'Mehr anzeigen' }).click();
  await nurStatus(page, 'Kacheln, mehr', /10 von 12/);
});

test('Fortschritt: ein neuer Stand sagt sich einmal an', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_fortschritt', { ablauf: 'lesen', kuerzel: '0123456789ab', text: 'Ich lese.' }));
  await expect(kasten.getByRole('button', { name: 'Jetzt prüfen' })).toBeVisible();
  await abJetzt(page, kasten);
  await kasten.getByRole('button', { name: 'Jetzt prüfen' }).click();
  await nurStatus(page, 'Fortschritt, geprüft', /3 von 9/);
});

test('die erste Anzeige und ein Statuswechsel sagen weiter über den Verlauf an', async ({ page }) => {
  const { w, kasten } = await zeige(page, block('ui_entscheidung', { frage: 'Welche Stufe?',
    optionen: [{ id: 'a', label: 'Grundschule' }, { id: 'b', label: 'Hochschule' }] }, { art: 'abfragen', status: 'offen' }));
  await expect(kasten.getByRole('radio').first()).toBeVisible();
  expect((await gehoert(page)).verlauf.join(' ')).toContain('Welche Stufe? Grundschule Hochschule');
  await abJetzt(page, kasten);
  await kasten.getByRole('radio', { name: 'Hochschule' }).check();
  await nurStatus(page, 'Rückfrage, Wahl');
  await kasten.getByRole('button', { name: 'Antworten' }).click();
  await w.waitForTurns(2);
  await expect.poll(async () => (await gehoert(page)).verlauf.join(' ')).toContain('Deine Antwort: Hochschule');
});

/** Gegenprüfung UE-E: der Satz zum neuen Stand steht genau einmal in einer Statuszeile, sonst sagt das Modul nichts. */
async function einmal(page: Page, satz: string, titel: string) {
  const zahl = (worte: string[], teil: string) => worte.join(' ').split(teil).length - 1;
  await expect.poll(async () => zahl((await gehoert(page)).status, satz), { message: satz }).toBe(1);
  // auch nicht nachträglich: noch zweimal zeichnen lassen und länger als die Pause der Ansagen (100 ms) warten
  await page.evaluate(() => new Promise<void>((f) => setTimeout(() => requestAnimationFrame(() => f()), 300)));
  const { verlauf, status } = await gehoert(page);
  expect(zahl(status, satz)).toBe(1);
  expect(zahl(verlauf, satz)).toBe(0);
  expect([...verlauf, ...status].join(' ')).not.toContain(titel);
}

for (const [ordner, daten, satz] of [
  // ein unveränderter Entwurf geht mit der getippten Nachricht mit
  ['ui-strukturentwurf', manifest('ui-strukturentwurf').beispiele[0].daten, 'Mit deiner Nachricht gesendet.'],
  ['ui-upload', { zweck: 'bereitstellen' }, 'Nicht verwendet.'],
] as const) {
  test(`${ordner}: schließt ein anderer Zug die Frage, sagt das genau ein Satz`, async ({ page }) => {
    const { w, kasten } = await zeige(page, block(ordner.replace('-', '_'), daten,
      { version: manifest(ordner).version, art: 'abfragen', status: 'offen' }));
    const titel = await kasten.getByRole('heading', { level: 3 }).first().innerText();
    await abJetzt(page, kasten);
    await page.locator('.chat-input').fill('Etwas anderes');
    await page.locator('.btn-send').click();
    await w.waitForTurns(2);
    await einmal(page, satz, titel);
  });
}

test('Entwurf: kam die Antwort nicht an, sagt genau ein Satz, dass die Frage wieder offen ist', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_strukturentwurf', manifest('ui-strukturentwurf').beispiele[0].daten,
    { version: manifest('ui-strukturentwurf').version, art: 'abfragen', status: 'offen' }));
  const titel = await kasten.getByRole('heading', { level: 3 }).first().innerText();
  await abJetzt(page, kasten);
  await page.route('**/api/chat**', (r) => r.abort('failed'));
  await kasten.locator('[data-tat="uebernehmen"]').click();
  await einmal(page, 'Die Frage ist wieder offen.', titel);
});

test('Fortschritt: fertig und abgeholt wird je genau einmal angesagt', async ({ page }) => {
  const { w, kasten } = await zeige(page, block('ui_fortschritt', { ablauf: 'lesen', kuerzel: '0123456789ab', text: 'Ich lese.' }));
  await expect(kasten.getByRole('button', { name: 'Jetzt prüfen' })).toBeVisible();
  await abJetzt(page, kasten);
  await page.route('**/api/ui/auftrag/stand', (r) => r.fulfill({ json: { stand: 'fertig' }, headers: CORS }));
  await kasten.getByRole('button', { name: 'Jetzt prüfen' }).click();
  await w.waitForTurns(2);
  await einmal(page, 'Erledigt – die Antwort steht im Chat.', 'Auftrag im Hintergrund');
});

test('ein nachgeladenes Modul sagt sich an, wenn es da ist', async ({ page }) => {
  const { kasten } = await zeige(page, block('ui_strukturabgleich', manifest('ui-strukturabgleich').beispiele[0].daten));
  await expect(kasten.getByRole('tree')).toBeVisible();
  const { verlauf } = await gehoert(page);
  expect(verlauf.join(' ')).toContain((await kasten.getByRole('treeitem').first().locator('span[dir], bdi, a').first().innerText()).trim());
});
