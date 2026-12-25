/**
 * Was die Module gemeinsam haben (Bedienungs-Review UE-E), im gebauten Widget: ein Titel als `h3`, Kästen und Knöpfe
 * im selben Maß, eine Form je Art von Klappbereich, sichtbarer Fokus, rollende Bäume höchstens 60 % des Verlaufs.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { expect, type Locator, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount } from './fixtures/harness';
import { baumV2, type Kurz } from './fixtures/themenbaum';

const manifest = (ordner: string) => JSON.parse(readFileSync(
  resolve(process.cwd(), `projects/ui-module/src/${ordner}/manifest.json`), 'utf8')) as
  { version: number; beispiele: { daten: Record<string, unknown> }[] };
const beispiel = (ordner: string, nr = 0) => manifest(ordner).beispiele[nr].daten;

const FREIGABE = {
  titel: 'Erschließung freigeben', art: 'schreib_vorschau', markdown: 'Textfassung',
  freigabe: { ablauf: 'themenbaum', id: 'f1', anzahl: 3, flow: 'a/b', metadaten: true, probleme: [],
    eintraege: [1, 2, 3].map((n) => ({ titel: `Blatt ${n}`, ordner: '' })) },
};
const LINKS = { links: [1, 2, 3].map((n) => ({ titel: `Seite ${n}`, url: `https://wirlernenonline.de/${n}` })) };
const FRAGE = { frage: 'Welche Stufe?', optionen: [{ id: 'a', label: 'Grundschule' }, { id: 'b', label: 'Sekundarstufe I' }] };
const viele = (titel: string) => baumV2(
  Array.from({ length: 30 }, (_, i): Kurz => [`t${i}`, `Thema ${i + 1}`, { url: '', inhalte_anzahl: i }]), titel,
  { wurzel_wlo_id: 'w', wurzel_url: 'https://wirlernenonline.de/', wurzel_mehr: false, gekuerzt: false });
const FO = { ablauf: 'lesen', kuerzel: '0123456789ab', text: 'Ich lasse das Dokument lesen.' };

type Fall = [modul: string, element: string, daten: Record<string, unknown>, offen?: boolean];
const FAELLE: Fall[] = [
  ['ui_entscheidung', '.ui-entscheidung', FRAGE, true],
  ['ui_inhaltsrahmen', '.inline-document', FREIGABE],
  ['ui_linkbox', '.result-group', LINKS],
  ['ui_themenbaum', '.ui-themenbaum', viele('Physik')],
  ['ui_fortschritt', '.f', FO],
  ['ui_strukturabgleich', '.a', beispiel('ui-strukturabgleich', 1)],
  ['ui_strukturentwurf', '.ui-strukturentwurf', beispiel('ui-strukturentwurf'), true],
  ['ui_upload', '.u', beispiel('ui-upload'), true],
];

async function zeige(page: Page, [modul, element, daten, offen]: Fall, hoehe = 900): Promise<Locator> {
  await page.setViewportSize({ width: 460, height: hoehe });
  const w = await mount(page);
  await page.route('**/api/ui/auftrag/stand', (r) =>
    r.fulfill({ json: { stand: 'laeuft' }, headers: { 'Access-Control-Allow-Origin': '*' } }));
  w.enqueue(chatResponse({ content: 'Bitte sehr.', ui: { ui_bloecke: [{
    block_id: 'a1a2a3a4a5a6a7a8', modul, version: manifest(modul.replace('_', '-')).version, art: offen ? 'abfragen' : 'anzeigen',
    status: offen ? 'offen' : 'nur_anzeige', daten, text: 'Textfassung', antwort: null,
  }] } }));
  await w.open();
  await page.locator('.chat-input').fill('Hallo');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  const kasten = page.locator('.ui-block').locator(element).first();
  await expect(kasten).toBeVisible();
  return kasten;
}

test('alle Module: ein Titel als h3 im selben Aussehen, Kasten und Knöpfe im selben Maß', async ({ page }) => {
  const gemessen: Record<string, unknown>[] = [];
  for (const fall of FAELLE) {
    const kasten = await zeige(page, fall);
    gemessen.push(await kasten.evaluate((k, modul) => {
      const stil = (e: Element, ...was: string[]) => was.map((w) => getComputedStyle(e).getPropertyValue(w)).join(' ');
      const titel = [...k.querySelectorAll('h3')];
      const knoepfe = [...k.querySelectorAll('button')].filter((b) => b.checkVisibility()
        && getComputedStyle(b).borderTopColor !== 'rgba(0, 0, 0, 0)' && getComputedStyle(b).borderTopWidth !== '0px'
        && !b.matches('[data-hinweis], .inline-document__btn'));
      return {
        modul, titel: titel.length, aussehen: titel[0] && stil(titel[0], 'font-size', 'font-weight', 'margin-top'),
        kasten: stil(k, 'border-top-width', 'border-top-left-radius', 'padding-top', 'padding-left'),
        knoepfe: [...new Set(knoepfe.map((b) => stil(b, 'border-top-left-radius', 'padding-left', 'min-height', 'font-weight')))],
      };
    }, fall[0]));
  }
  test.info().annotations.push({ type: 'Maße', description: JSON.stringify(gemessen) });
  const soll = gemessen.find((g) => g['modul'] === 'ui_strukturentwurf')!;
  for (const g of gemessen) {
    expect.soft(g['titel'], `${g['modul']}: Titel`).toBe(1);
    expect.soft(g['aussehen'], `${g['modul']}: Aussehen des Titels`).toBe(soll['aussehen']);
    expect.soft(g['kasten'], `${g['modul']}: Kasten`).toBe(soll['kasten']);
    for (const k of g['knoepfe'] as string[]) expect.soft(soll['knoepfe'], `${g['modul']}: Knopf`).toContain(k);
  }
});

for (const hoehe of [900, 420]) {
  test(`Fenster ${hoehe} px hoch: ein langer Baum rollt in sich und nimmt höchstens 60 % des Verlaufs`, async ({ page }) => {
    const kasten = await zeige(page, FAELLE[3], hoehe);
    const mass = () => kasten.locator('.ui-themenbaum__rollt').evaluate((b) => ({
      anteil: b.clientHeight / b.closest('.messages-area')!.clientHeight, rollt: b.scrollHeight > b.clientHeight }));
    await expect.poll(async () => (await mass()).anteil).toBeLessThanOrEqual(0.61);
    expect((await mass()).rollt).toBe(true);
  });
}

test('Kopf bei großer Schrift: der Titel steht unter der Marke, nichts läuft über', async ({ page }) => {
  await page.addInitScript(() => addEventListener('DOMContentLoaded', () => { document.documentElement.style.fontSize = '32px'; }));
  const kasten = await zeige(page, ['ui_themenbaum', '.ui-themenbaum', viele('Naturwissenschaften und Technik')]);
  const kopf = kasten.locator('.ui-themenbaum__kopf');
  const lage = await kopf.evaluate((k) => {
    const [, marke, titel] = [...k.children].map((e) => e.getBoundingClientRect());
    return { unter: titel.top >= marke.bottom - 1, ueber: k.scrollWidth - k.clientWidth };
  });
  expect(lage).toEqual({ unter: true, ueber: 0 });
});

test('Fokusring an Linkzeilen und Augen-Knopf: 2 px in der Primärfarbe', async ({ page }) => {
  const treffer = await zeige(page, ['ui_trefferliste', 'ui-trefferliste .result-group--material', beispiel('ui-trefferliste')]);
  for (const l of [treffer.locator('a').first(), treffer.locator('.result-group__item-btn').first()]) {
    await page.keyboard.press('Shift+Tab');               // Tastatur: sonst gilt `:focus-visible` nicht
    await l.focus();
    expect(await l.evaluate((e) => {
      const probe = document.createElement('i');
      probe.style.color = 'var(--mat-sys-primary)';
      e.append(probe);
      const c = getComputedStyle(e);
      return [c.outlineStyle, c.outlineWidth, c.outlineColor === getComputedStyle(probe).color];
    })).toEqual(['solid', '2px', true]);
  }
});

test('Klappbereiche: Abschnitte mit dem Dreieck davor, „Genauer“ als Zusatztext mit Pfeil dahinter', async ({ page }) => {
  const freigabe = await zeige(page, FAELLE[1]);
  const auf = freigabe.getByRole('button', { name: 'Liste zeigen (3)' });
  const marke = (l: Locator) => l.locator('span').evaluate((s) => [getComputedStyle(s).display, getComputedStyle(s).listStyleType]);
  expect(await marke(auf)).toEqual(['list-item', 'disclosure-closed']);
  await auf.click();
  expect(await marke(freigabe.getByRole('button', { name: 'Liste ausblenden' }))).toEqual(['list-item', 'disclosure-open']);

  const abgleich = await zeige(page, FAELLE[5]);
  const genauer = abgleich.locator('summary', { hasText: 'Genauer' });
  expect(await genauer.evaluate((s) => [getComputedStyle(s).display, !!s.querySelector('svg'), getComputedStyle(s).textDecorationLine]))
    .toEqual(['flex', true, 'underline']);
});

test('Laden und Ladefehler stehen im selben Kasten wie das Modul', async ({ page }) => {
  let weiter: () => void = () => undefined;
  const tor = new Promise<void>((r) => { weiter = r; });
  await page.setViewportSize({ width: 460, height: 900 });
  const w = await mount(page);
  await page.route('**/widget/module/**', async (r) => { await tor; await r.fulfill({ status: 404, body: '' }); });
  w.enqueue(chatResponse({ content: 'x', ui: { ui_bloecke: [{ block_id: 'a1a2a3a4a5a6a7a8', modul: 'ui_fortschritt', version: 1,
    art: 'anzeigen', status: 'nur_anzeige', daten: FO, text: 'Ich lasse das Dokument lesen.', antwort: null }] } }));
  await w.open();
  await page.locator('.chat-input').fill('Hallo');
  await page.locator('.btn-send').click();
  const stil = (l: Locator) => l.evaluate((e) => [getComputedStyle(e).borderTopWidth, getComputedStyle(e).paddingLeft]);
  const laedt = page.locator('.nachladen__stand');
  await expect(laedt).toHaveText('Wird geladen …');
  expect(await stil(laedt)).toEqual(['1px', '10px']);
  weiter();
  const fehler = page.locator('.nachladen__text');
  await expect(fehler).toContainText('Ich lasse das Dokument lesen.');
  expect(await stil(fehler)).toEqual(['1px', '10px']);
  // „Erneut versuchen“: scheitert noch einmal, dann ist der Server wieder da
  const nochmal = page.getByRole('button', { name: 'Erneut versuchen' });
  await expect(page.locator('.chat-input')).toBeFocused();
  await nochmal.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('.nachladen__fehler [role="status"]')).toContainText('Lade die Seite neu');
  await expect(nochmal).toBeFocused();
  await page.unroute('**/widget/module/**');
  await page.keyboard.press('Enter');
  await expect(page.locator('boerdi-ui-fortschritt')).toBeVisible();
  await expect(fehler).toHaveCount(0);
  await expect(page.locator('.nachladen__ort')).toBeFocused();
});
