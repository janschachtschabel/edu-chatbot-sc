/**
 * Der Balken von `ui_fortschritt` zeigt seinen Stand sichtbar (Bedienungs-Review UE-E, Befund 2): gemessen an den
 * Pixeln, hell, dunkel und in erzwungenen Farben. Nur `accent-color` ließ den Stand im dunklen Schema und in
 * erzwungenen Farben verschwinden — das sieht kein Test am Stylesheet.
 */
import { expect, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount } from './fixtures/harness';

async function balken(page: Page, theme: 'light' | 'dark') {
  const w = await mount(page, { attrs: { theme } });
  await page.route('**/api/ui/auftrag/stand', (r) => r.fulfill({
    json: { stand: 'laeuft', fertig: 5, gesamt: 10 }, headers: { 'Access-Control-Allow-Origin': '*' } }));
  w.enqueue(chatResponse({ content: 'Ich lese.', ui: { ui_bloecke: [{ block_id: 'f1f2f3f4f5f6f7f8', modul: 'ui_fortschritt',
    version: 1, art: 'anzeigen', daten: { ablauf: 'lesen', kuerzel: '0123456789ab', text: 'x' }, text: 'x', antwort: null }] } }));
  await w.open();
  await page.locator('.chat-input').fill('Lies');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  const modul = page.locator('boerdi-ui-fortschritt');
  await modul.getByRole('button', { name: 'Jetzt prüfen' }).click();
  await expect(modul.locator('progress[value]')).toBeVisible();
  return modul.locator('progress');
}

/** Kontrast zweier Punkte auf der Mittellinie des Balkens: bei 25 % (erledigt) und 75 % (offen). */
async function kontrast(page: Page, bild: Buffer): Promise<number> {
  return page.evaluate(async (daten) => {
    const img = new Image();
    img.src = `data:image/png;base64,${daten}`;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.width;
    c.height = img.height;
    const ctx = c.getContext('2d')!;
    ctx.drawImage(img, 0, 0);
    const hell = (anteil: number) => {
      const [r, g, b] = [...ctx.getImageData(Math.round(img.width * anteil), Math.floor(img.height / 2), 1, 1).data]
        .map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const [a, b] = [hell(0.25), hell(0.75)].sort((x, y) => y - x);
    return (a + 0.05) / (b + 0.05);
  }, bild.toString('base64'));
}

for (const theme of ['light', 'dark'] as const) {
  for (const forcedColors of ['none', 'active'] as const) {
    test(`der Stand ist zu sehen: ${theme}, erzwungene Farben ${forcedColors}`, async ({ page }) => {
      const b = await balken(page, theme);
      await page.emulateMedia({ forcedColors, colorScheme: theme });
      const wert = await kontrast(page, await b.screenshot());
      test.info().annotations.push({ type: 'Kontrast', description: wert.toFixed(2) });
      expect(wert).toBeGreaterThanOrEqual(3);
    });
  }
}
