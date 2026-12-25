/**
 * Gegenprüfung UE-E: blendet die Gastseite das Widget aus (`display: none`), misst der Verlauf 0 px. Die Module
 * begrenzen ihre Bäume nach dieser Höhe — der letzte Wert muss stehen bleiben, sonst springt der Chat beim Einblenden.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { expect, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount } from './fixtures/harness';

const M = JSON.parse(readFileSync(
  resolve(process.cwd(), 'projects/ui-module/src/ui-strukturabgleich/manifest.json'), 'utf8')) as {
  version: number; beispiele: { daten: Record<string, unknown> }[] };
// lang genug, dass der Baum an seine Grenze stößt
const DATEN = { ...M.beispiele[0].daten, zeilen: Array.from({ length: 60 }, (_, i) => (
  { id: `k${i}`, titel: `Thema ${i}`, ebene: 1, art: 'neu' })) };

/** Höhe des Baums und die gemeldete Höhe des Verlaufs, wie sie jetzt gelten. */
const messe = (page: Page) => page.evaluate(() => {
  const finde = (w: ParentNode, wahl: string): HTMLElement | null => {
    const treffer = w.querySelector<HTMLElement>(wahl);
    if (treffer) return treffer;
    for (const e of w.querySelectorAll('*')) {
      const tiefer = e.shadowRoot && finde(e.shadowRoot, wahl);
      if (tiefer) return tiefer;
    }
    return null;
  };
  const verlauf = finde(document, '.messages-area')!;
  return { baum: finde(document, '[role="tree"]')!.getBoundingClientRect().height, sichtbar: verlauf.clientHeight,
    gemeldet: getComputedStyle(verlauf).getPropertyValue('--verlauf-hoehe') };
});

for (const frameless of [false, true]) {
  test(`${frameless ? 'rahmenlos' : 'schwebend'}: nach dem Aus- und Einblenden ist der Baum gleich hoch`, async ({ page }) => {
    const w = await mount(page, { frameless });
    w.enqueue(chatResponse({ content: 'Bitte.', ui: { ui_bloecke: [{ block_id: 'a1a2a3a4a5a6a7a8', modul: 'ui_strukturabgleich',
      version: M.version, art: 'anzeigen', status: 'nur_anzeige', daten: DATEN, text: 'T', antwort: null }] } }));
    await w.open();
    await page.locator('.chat-input').fill('Hallo');
    await page.locator('.btn-send').click();
    await expect(page.getByRole('tree')).toBeVisible();
    await expect.poll(async () => { const m = await messe(page); return m.gemeldet === `${m.sichtbar}px`; }).toBe(true);
    const vorher = await messe(page);

    // ausblenden, bis der Browser die 0 gemeldet hat (nach dem zweiten Bild ist der Beobachter gelaufen)
    await page.evaluate(() => new Promise<void>((f) => {
      (document.querySelector('boerdi-chat') as HTMLElement).style.display = 'none';
      requestAnimationFrame(() => requestAnimationFrame(() => f()));
    }));
    const aus = await messe(page);
    expect(aus.sichtbar).toBe(0);
    expect(aus.gemeldet).toBe(vorher.gemeldet);

    await page.evaluate(() => { (document.querySelector('boerdi-chat') as HTMLElement).style.display = ''; });
    expect((await messe(page)).baum).toBe(vorher.baum);      // sofort, ohne auf die nächste Messung zu warten
  });
}
