/**
 * Inhaltsrahmen (Paket U1-b): das erste UI-Modul im gebauten Widget — Box, Drucken, Download.
 *
 * Warum e2e: Der Download (Blob, `a.download`) und das Druckfenster (`window.open`) wirken erst
 * im echten Browser; Unit-Tests belegen nur, dass der Host gerufen wird.
 */
import { readFileSync } from 'node:fs';

import { expect, test } from '@playwright/test';

import { luecke, textkante, TOLERANZ_PX } from './fixtures/abstaende';
import { chatResponse } from './fixtures/backend-payloads';
import { mount } from './fixtures/harness';

const DATEN = {
  titel: 'Lernpfad Bruchrechnung',
  art: 'lernpfad',
  markdown: '1. Brüche erkennen\n2. Brüche kürzen\n3. Brüche addieren',
};

function rahmenBlock(blockId = 'b0000001') {
  return {
    block_id: blockId, modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen',
    daten: DATEN, text: DATEN.markdown, status: 'nur_anzeige',
  };
}

async function frage(page: import('@playwright/test').Page, w: Awaited<ReturnType<typeof mount>>, n: number) {
  await page.locator('.chat-input').fill(`Frage ${n}`);
  await page.locator('.btn-send').click();
  await w.waitForTurns(n);
}

test('der Inhaltsrahmen zeigt Titel und Inhalt, Download liefert die Markdown-Datei', async ({ page }) => {
  const w = await mount(page);
  w.enqueue(chatResponse({ content: 'Hier ist der Lernpfad.', ui: { ui_bloecke: [rahmenBlock()] } }));
  await w.open();
  await frage(page, w, 1);

  const box = page.locator('ui-inhaltsrahmen .inline-document');
  await expect(box).toHaveCount(1);
  await expect(box.locator('.inline-document__title')).toHaveText(DATEN.titel);
  await expect(box.locator('.inline-document__body li')).toHaveCount(3);

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    box.getByRole('button', { name: 'Als Markdown herunterladen' }).click(),
  ]);
  expect(download.suggestedFilename()).toBe('lernpfad-bruchrechnung.md');
  const inhalt = readFileSync(await download.path(), 'utf8');
  expect(inhalt).toBe(`# ${DATEN.titel}\n\n${DATEN.markdown}\n`);
});

// Plan 2026-12-24, UE-D: ein langer Titel bricht um statt gekappt zu werden, die Knöpfe bleiben oben
for (const breite of [1280, 320]) {
  test(`langer Titel (${breite} px): ganz lesbar, Knöpfe und Symbol an der ersten Zeile`, async ({ page }) => {
    await page.setViewportSize({ width: breite, height: 800 });
    const titel = 'Arbeitsblatt Optik: Licht, Schatten, Spiegel und Linsen mit Unterrichtsverlaufsplan für die Klasse 8 und 9';
    const w = await mount(page);
    w.enqueue(chatResponse({ content: 'Bitte.', ui: { ui_bloecke: [{ ...rahmenBlock(), daten: { ...DATEN, titel } }] } }));
    await w.open();
    await frage(page, w, 1);
    const box = page.locator('ui-inhaltsrahmen .inline-document');
    const ort = box.locator('.inline-document__title');
    await expect(ort).toHaveText(titel);
    const m = await ort.evaluate((el) => ({ innen: el.scrollWidth, platz: el.clientWidth, umbruch: getComputedStyle(el).whiteSpace }));
    expect(m.umbruch).toBe('normal');
    expect(m.innen, JSON.stringify(m)).toBeLessThanOrEqual(m.platz);
    const kopf = (await box.locator('.inline-document__heading').boundingBox())!;
    for (const knopf of await box.locator('.inline-document__btn').all()) {
      const k = (await knopf.boundingBox())!;
      expect(Math.abs(k.y - kopf.y)).toBeLessThanOrEqual(1);
      expect(k.x + k.width).toBeLessThanOrEqual(kopf.x + kopf.width + 1);
    }
  });
}

test('Drucken öffnet die Druckansicht mit dem Titel', async ({ page }) => {
  const w = await mount(page);
  w.enqueue(chatResponse({ content: 'Hier ist der Lernpfad.', ui: { ui_bloecke: [rahmenBlock()] } }));
  await w.open();
  await frage(page, w, 1);

  const [fenster] = await Promise.all([
    page.waitForEvent('popup'),
    page.getByRole('button', { name: 'Als PDF drucken / speichern' }).click(),
  ]);
  await expect(fenster.locator('h1')).toHaveText(DATEN.titel);
  await expect(fenster.locator('body')).toContainText('Brüche kürzen');
  await fenster.close();
});

test('Drucken und Herunterladen gehen per Tastatur', async ({ page }) => {
  const w = await mount(page);
  w.enqueue(chatResponse({ content: 'Hier ist der Lernpfad.', ui: { ui_bloecke: [rahmenBlock()] } }));
  await w.open();
  await frage(page, w, 1);

  const drucken = page.getByRole('button', { name: 'Als PDF drucken / speichern' });
  const laden = page.getByRole('button', { name: 'Als Markdown herunterladen' });
  // Nach jedem Zug holt das Widget den Fokus ins Eingabefeld (nach 100 ms) — erst abwarten.
  await expect(page.locator('.chat-input')).toBeFocused();
  await drucken.focus();
  await expect(drucken).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(laden).toBeFocused();
  const [download] = await Promise.all([page.waitForEvent('download'), page.keyboard.press('Enter')]);
  expect(download.suggestedFilename()).toBe('lernpfad-bruchrechnung.md');
});

// ── Senkrechter Rhythmus (2026-11-03) ──────────────────────────────────────────────────────────
// Gleicher Rahmen wie die Linkbox (Überschrift mit Symbol, 4 px darunter): der Inhalt beginnt so
// weit unter dem Titel wie dort der erste Link unter der Überschrift — die Knöpfe in der Kopfzeile
// dürfen ihn nicht wegdrücken. Sichtbarer Weißraum zwischen Textzeilen (fixtures/abstaende.ts).
test('Rhythmus: Titel → Inhalt wie Überschrift → erster Link in der Linkbox', async ({ page }) => {
  const w = await mount(page);
  w.enqueue(chatResponse({
    content: 'Hier ist der Lernpfad.',
    web_links: [{ title: 'WirLernenOnline', url: 'https://wirlernenonline.de/' }],
    ui: { ui_bloecke: [rahmenBlock(), {
      block_id: 'b0000004', modul: 'ui_linkbox', version: 1, art: 'anzeigen', status: 'nur_anzeige',
      daten: { links: [{ titel: 'WirLernenOnline', url: 'https://wirlernenonline.de/' }] }, text: '',
    }] },
  }));
  await w.open();
  await frage(page, w, 1);

  const box = page.locator('ui-inhaltsrahmen .inline-document');
  const titel = await textkante(box.locator('.inline-document__title'));
  const erste = await textkante(box.locator('.inline-document__body li').first());
  const link = page.locator('ui-linkbox .result-group');
  const linkKopf = await textkante(link.locator('.result-group__heading'));
  const linkErster = await textkante(link.locator('.result-group__item-title').first());
  const m = { titelZuInhalt: luecke(titel, erste), linkboxKopfZuEintrag: luecke(linkKopf, linkErster) };
  test.info().annotations.push({ type: 'abstaende', description: JSON.stringify(m) });
  expect(Math.abs(m.titelZuInhalt - m.linkboxKopfZuEintrag), JSON.stringify(m)).toBeLessThanOrEqual(TOLERANZ_PX);
});
