/**
 * Das Aussehen des Themenbaums (Plan 2026-12-24, UE-B): wie der Themenbaum-Entwurf, rollt in sich, die Aktionen
 * bleiben nah. Bedienung und Nachladen prüft `themenbaum.spec.ts`.
 *
 * Warum e2e: Maße, Umbrüche, Linien und Rollstände gibt es in jsdom nicht. Keine festen Umbrüche prüfen: die CI
 * setzt breitere Schriften.
 */
import { expect, type Locator, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount, verlaufRuht } from './fixtures/harness';
import { baumV2, type Kurz } from './fixtures/themenbaum';

const TITEL = ['Mechanik', 'Optik', 'Wärmelehre', 'Elektrizität und Magnetismus', 'Akustik', 'Atom- und Kernphysik',
  'Schwingungen und Wellen', 'Astronomie und Astrophysik', 'Relativitätstheorie', 'Quantenphysik',
  'Energie und Energieversorgung', 'Physik im Alltag', 'Experimentieren im Physikunterricht', 'Geschichte der Physik'];

/** Klappt ein Thema auf und wartet, bis seine sechs Unterthemen dastehen: Angular zeichnet erst nach dem Klick (im
 *  nächsten Takt) — wer sofort misst, sieht auf der langsameren CI noch den alten Baum (14 statt 20 Zeilen). */
async function aufklappen(modul: Locator, name: string) {
  await modul.getByRole('treeitem', { name, exact: true }).click();
  await expect(modul.getByRole('treeitem')).toHaveCount(TITEL.length + 6);
}

/** Ein großes Fachportal: 14 Themen mit je sechs Unterthemen; der Verlauf rollt danach nicht mehr von selbst. */
async function portalZeigen(page: import('@playwright/test').Page, bloecke = 1) {
  await page.clock.install();
  const w = await mount(page);
  const daten = baumV2(TITEL.map((titel, i): Kurz => [`t${i}`, titel, { inhalte_anzahl: 1204, url: 'https://wirlernenonline.de/t' },
    ['Grundlagen', 'Kräfte und ihre Wirkungen', 'Gleichförmige und beschleunigte Bewegungen', 'Hebel', 'Energieerhaltung', 'Reibung']
      .map((u, j): Kurz => [`t${i}-${j}`, u, { inhalte_anzahl: 10 * j }])]), 'Physik', {
    wurzel_wlo_id: 'aaaa-1111', wurzel_url: 'https://wirlernenonline.de/physik', wurzel_mehr: true, gekuerzt: true, entwurf_moeglich: true,
  });
  w.enqueue(chatResponse({ content: 'Hier die Themen in Physik.', ui: { ui_bloecke: Array.from({ length: bloecke }, (_, i) => (
    { block_id: `b7c6d5e4f3a2100${i}`, modul: 'ui_themenbaum', version: 2, art: 'anzeigen', status: 'nur_anzeige',
      daten, text: '**Physik**', antwort: null })) } }));
  await w.open();
  await page.locator('.chat-input').fill('Welche Themen gibt es in Physik?');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  const modul = page.locator('ui-themenbaum').first();
  await expect(modul.getByRole('treeitem')).toHaveCount(TITEL.length);
  await verlaufRuht(page);
  return modul;
}

const rollstand = (page: import('@playwright/test').Page) => page.locator('.messages-area').evaluate((e) => e.scrollTop);

for (const breite of [460, 320]) {
  test(`UE-B (${breite} px): der Baum rollt in sich, die Aktionen bleiben nah, nichts steht unter dem Pfeil`, async ({ page }) => {
    await page.setViewportSize({ width: breite, height: 900 });
    const modul = await portalZeigen(page);
    const baum = modul.getByRole('tree');
    const masse = await baum.evaluate((e) => ({ sicht: e.clientHeight, inhalt: e.scrollHeight, ueber: e.scrollWidth - e.clientWidth }));
    expect(masse.inhalt).toBeGreaterThan(masse.sicht);
    expect(masse.sicht).toBeLessThanOrEqual(320);
    expect(masse.ueber).toBeLessThanOrEqual(0);
    await aufklappen(modul, 'Optik');
    // Titel, Zahl und „weitere“ beginnen jede ihre Zeile rechts vom Pfeil; Pfeil und erste Textzeile auf einer Höhe
    const zeilen = await modul.locator('.ui-themenbaum__zeile').evaluateAll((zs) => zs.map((z) => {
      const pfeil = z.querySelector('.ui-themenbaum__pfeil')!.getBoundingClientRect();
      const titel = z.querySelector('.ui-themenbaum__titel')!;
      const teile = [...z.querySelectorAll('.ui-themenbaum__text > *')].map((t) => t.getBoundingClientRect().left);
      const erste = titel.getClientRects()[0]!;
      const hoehe = parseFloat(getComputedStyle(titel).lineHeight) || erste.height;
      return { name: titel.textContent, links: Math.min(...teile) - pfeil.right,
        versatz: Math.abs((pfeil.top + pfeil.bottom) / 2 - (erste.top + hoehe / 2)) };
    }));
    expect(zeilen.length).toBe(20);
    expect(zeilen.filter((z) => z.links < 0 || z.versatz > 2)).toEqual([]);
    // die Aktionen stehen direkt unter dem Baum
    const abstand = await modul.evaluate((m) => m.querySelector('.ui-themenbaum__aktionen')!.getBoundingClientRect().top
      - m.querySelector('[role="tree"]')!.getBoundingClientRect().bottom);
    expect(abstand).toBeGreaterThanOrEqual(0);
    expect(abstand).toBeLessThanOrEqual(16);
    const klein = await modul.evaluate((m) => [...m.querySelectorAll('button, a, .ui-themenbaum__zeile')]
      .filter((e) => e.getClientRects()[0]!.height < 24).length);
    expect(klein).toBe(0);
  });
}

test('UE-B: Tastatur im rollenden Baum — die Zeile bleibt sichtbar, der Chat springt nicht', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  const modul = await portalZeigen(page);
  const baum = modul.getByRole('tree');
  await baum.scrollIntoViewIfNeeded();
  await baum.getByRole('treeitem', { name: 'Mechanik', exact: true }).focus();
  const chat = await rollstand(page);
  const sichtbar = (name: string) => baum.getByRole('treeitem', { name, exact: true }).evaluate((li) => {
    const z = li.firstElementChild!.getBoundingClientRect();
    const b = li.closest('[role="tree"]')!.getBoundingClientRect();
    return z.top >= b.top - 1 && z.bottom <= b.bottom + 1;
  });
  await page.keyboard.press('End');
  await expect(baum.getByRole('treeitem', { name: 'Geschichte der Physik' })).toBeFocused();
  expect(await sichtbar('Geschichte der Physik')).toBe(true);
  expect(await rollstand(page)).toBe(chat);
  await page.keyboard.press('Home');
  const thema = (name: string) => baum.getByRole('treeitem', { name, exact: true });
  await expect(thema('Mechanik')).toBeFocused();
  expect(await sichtbar('Mechanik')).toBe(true);
  // ein offener Zweig ist höher als der Baum: trotzdem steht die Zeile selbst im Bild
  await page.keyboard.press('ArrowRight');
  await expect(baum.getByRole('treeitem')).toHaveCount(TITEL.length + 6);
  for (let i = 0; i < 7; i += 1) await page.keyboard.press('ArrowDown');
  await expect(thema('Optik')).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(baum.getByRole('treeitem')).toHaveCount(TITEL.length + 12);
  for (const taste of ['ArrowUp', 'ArrowDown']) await page.keyboard.press(taste);
  await expect(thema('Optik')).toBeFocused();
  expect(await sichtbar('Optik')).toBe(true);
  expect(await rollstand(page)).toBe(chat);
});

test('UE-B: zwei Bäume im Verlauf — eigene Kennungen, eigener Zustand', async ({ page }) => {
  await portalZeigen(page, 2);
  const zwei = page.locator('ui-themenbaum');
  await expect(zwei).toHaveCount(2);
  await zwei.nth(1).getByRole('treeitem', { name: 'Optik', exact: true }).click();
  await expect(zwei.nth(0).getByRole('treeitem', { name: 'Optik', exact: true })).toHaveAttribute('aria-expanded', 'false');
  await expect(zwei.nth(1).getByRole('group', { name: 'Aktionen für Optik' })).toBeVisible();
  const ids = await page.locator('ui-themenbaum [id]').evaluateAll((e) => e.map((x) => x.id));
  expect(new Set(ids).size).toBe(ids.length);
});

/** Lage der Linien je Punkt einer Gruppe (Leserichtung): Senkrechte unter dem Eltern-Pfeil, Spitze knapp vor dem
 *  Inhalt — dieselbe Regel wie in `strukturentwurf.spec.ts`. */
for (const richtung of ['ltr', 'rtl'] as const) {
  test(`UE-B: Baumlinien wie im Entwurf (${richtung})`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 900 });
    const modul = await portalZeigen(page);
    if (richtung === 'rtl') await page.evaluate(() => { document.documentElement.dir = 'rtl'; });
    await aufklappen(modul, 'Optik');
    const lage = await modul.locator('.ui-themenbaum__gruppe > .ui-themenbaum__eintrag').evaluateAll((lis) => {
      const rtl = getComputedStyle(lis[0]!).direction === 'rtl';
      const px = (v: string) => parseFloat(v) || 0;
      return lis.map((li) => {
        const zeile = li.querySelector('.ui-themenbaum__zeile')!;
        const eltern = li.parentElement!.closest('.ui-themenbaum__eintrag')!;
        const ep = eltern.querySelector('.ui-themenbaum__pfeil')!.getBoundingClientRect();
        const pfad = zeile.querySelector('.ui-themenbaum__pfeil path')!.getBoundingClientRect();
        const kasten = li.getBoundingClientRect();
        const senk = getComputedStyle(li, '::before');
        const spitze = getComputedStyle(zeile, '::before');
        const breite = px(spitze.borderLeftWidth) + px(spitze.borderRightWidth);
        const ende = rtl ? kasten.left + px(spitze.left) - pfad.right : pfad.left - (kasten.left + px(spitze.left) + breite);
        return { senkrecht: Math.abs(kasten.left + px(senk.left) + .5 - (ep.left + ep.right) / 2), ende };
      });
    });
    expect(lage).toHaveLength(6);
    for (const l of lage) {
      expect(l.senkrecht).toBeLessThanOrEqual(1);
      expect(l.ende).toBeGreaterThanOrEqual(0);
      expect(l.ende).toBeLessThanOrEqual(3);
    }
  });
}
