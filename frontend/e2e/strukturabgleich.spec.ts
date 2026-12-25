/**
 * `ui_strukturabgleich` im gebauten Widget (Plan 2026-12-24, UE-C): der Abgleich als Baum mit einer Zeile je
 * Thema, große Abgleiche zugeklappt und in sich rollend.
 *
 * Warum e2e: Höhen, Linien, Rollstände und der Fokus im Shadow Root des nachgeladenen Elements gibt es in jsdom
 * nicht. Keine festen Umbrüche prüfen: die CI setzt breitere Schriften.
 */
import { expect, type Locator, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { bericht, textkontraste, verstoesse } from './fixtures/contrast';
import { mount, verlaufRuht } from './fixtures/harness';

const BASIS = 'https://redaktion.openeduhub.net/edu-sharing/components/collections?id=';
const THEMEN = ['Mechanik', 'Optik', 'Wärmelehre', 'Elektrizität und Magnetismus', 'Akustik', 'Atom- und Kernphysik',
  'Schwingungen und Wellen', 'Astronomie und Astrophysik', 'Relativitätstheorie', 'Quantenphysik', 'Energieversorgung', 'Physik im Alltag'];
const UNTER = ['Grundlagen', 'Kräfte und ihre Wirkungen', 'Gleichförmige und beschleunigte Bewegungen', 'Hebel'];
const ARTEN = ['vorhanden', 'aehnlich', 'neu'];

/** 12 Themen mit je vier Unterthemen (60 Knoten), mit Abdeckung. */
function gross() {
  let n = 0;
  const zeile = (titel: string, ebene: number) => {
    const art = ARTEN[n % 3];
    const luecke = art === 'neu' && n % 2 === 0;
    n += 1;
    return { id: `k${n}`, titel, ebene, art, abdeckung: { total: luecke ? 1 : 12 + n, luecke,
      ...(luecke ? { top: [{ nodeId: 't', titel: 'Linsen im Alltag', url: `${BASIS}t` }] } : {}) },
      ...(art === 'neu' ? {} : { wlo: { nodeId: `w${n}`, titel: art === 'vorhanden' ? titel : `${titel} und Verwandtes`, url: `${BASIS}w${n}`, anzahl: 7 * n } }) };
  };
  const zeilen = THEMEN.flatMap((t) => [zeile(t, 1), ...UNTER.map((u) => zeile(u, 2))]);
  const zahlen = Object.fromEntries(ARTEN.map((a) => [a, zeilen.filter((z) => z.art === a).length]));
  return {
    titel: 'Physik Sekundarstufe I', sammlung: { nodeId: 's', titel: 'Physik', url: `${BASIS}s` }, zeilen,
    nur_in_wlo: Array.from({ length: 40 }, (_, i) => ({ nodeId: `n${i}`, titel: `Archiv ${i}`, url: `${BASIS}n${i}`, ebene: 2, eltern_titel: 'Physik im Alltag', anzahl: i })),
    zahlen: { ...zahlen, nur_in_wlo: 40 }, gekuerzt: false,
    abdeckung: { gezaehlt: 60, luecken: 10, ungezaehlt: 0, filter_unaufgeloest: false, luecke_bis: 2 },
  };
}

async function zeigen(page: Page, bloecke = 1): Promise<Locator> {
  await page.clock.install();
  const w = await mount(page);
  w.enqueue(chatResponse({ content: 'Hier der Abgleich.', ui: { ui_bloecke: Array.from({ length: bloecke }, (_, i) => ({
    block_id: `b7c6d5e4f3a2200${i}`, modul: 'ui_strukturabgleich', version: 1, art: 'anzeigen', status: 'nur_anzeige',
    daten: gross(), text: 'Abgleich', antwort: null })) } }));
  await w.open();
  await page.locator('.chat-input').fill('Was davon gibt es schon?');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  const modul = page.locator('boerdi-ui-strukturabgleich').first();
  await expect(modul.getByRole('tree')).toBeVisible();
  await verlaufRuht(page);
  return modul;
}

const knoten = (modul: Locator, name: string) => modul.getByRole('treeitem', { name, exact: true }).first();

/** Klickt und wartet auf den gezeichneten Zustand, bevor ein Test misst. */
async function allesAufklappen(modul: Locator) {
  await modul.getByRole('button', { name: 'Alles aufklappen' }).click();
  await expect(modul.getByRole('treeitem', { expanded: true })).toHaveCount(THEMEN.length);
}

/** Review: die Höhe eines Links im Fließtext hängt an der Schrift (system-ui 25 px, Arial 23 px) — die CI setzt andere. */
for (const schrift of ['Arial', 'DejaVu Sans', 'Verdana']) {
  test(`Links mindestens 24 px hoch, Zeilen gleich hoch (${schrift})`, async ({ page }) => {
    await page.setViewportSize({ width: 460, height: 900 });
    const modul = await zeigen(page);
    await allesAufklappen(modul);
    const m = await modul.evaluate((host, familie) => {
      const w = host.shadowRoot!;
      const stil = document.createElement('style');
      stil.textContent = `* { font-family: "${familie}" !important; }`;
      w.append(stil);
      const hoch = (s: string) => [...w.querySelectorAll(s)].map((e) => e.getBoundingClientRect().height).filter(Boolean);
      const links = Math.min(...hoch('.a__unter a, .a__zeile a'));
      const zeilen = hoch('.a__zeile');
      const ohne = document.createElement('style');
      ohne.textContent = '.a__unter a, .a__zeile a { padding-block: 0 !important; }';
      w.append(ohne);
      return { links, zeilen, zeilenOhne: hoch('.a__zeile') };
    }, schrift);
    expect(m.links).toBeGreaterThanOrEqual(24);
    // nur die Trefferfläche wächst, nicht die Zeile
    expect(m.zeilen).toEqual(m.zeilenOhne);
  });
}

for (const breite of [460, 320]) {
  test(`60 Themen mit Abdeckung (${breite} px): kurz, kein seitliches Rollen, Ziele groß genug`, async ({ page }) => {
    await page.setViewportSize({ width: breite, height: 900 });
    const modul = await zeigen(page);
    const hoehe = () => modul.evaluate((m) => m.getBoundingClientRect().height);
    expect(await hoehe()).toBeLessThan(650);           // vorher 6497 px (460) bzw. 7985 px (320)
    await allesAufklappen(modul);
    expect(await hoehe()).toBeLessThan(650);
    await modul.locator('summary').evaluateAll((s) => s.forEach((x) => (x as HTMLElement).click()));
    await expect(modul.locator('details:not([open])')).toHaveCount(0);
    const masse = await modul.evaluate((m) => {
      const w = m.shadowRoot!;
      return {
        ueber: [w.querySelector('.a')!, ...w.querySelectorAll('.a__rollt')].filter((e) => e.scrollWidth > e.clientWidth).length,
        klein: [...w.querySelectorAll('a, button, summary, .a__zeile')].filter((e) => e.getBoundingClientRect().height < 24).map((e) => e.textContent),
        pfeil: [...w.querySelectorAll('.a__zeile')].filter((z) => [...z.querySelectorAll('.a__titel, .a__angaben > *')]
          .some((t) => t.getClientRects().length && t.getBoundingClientRect().left < z.querySelector('.a__pfeil')!.getBoundingClientRect().right)).length,
      };
    });
    expect(masse).toEqual({ ueber: 0, klein: [], pfeil: 0 });
  });
}

test('Tastatur: Pfeile, Klappen, Tab zum Link des Themas; der Chat springt nicht', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  const modul = await zeigen(page);
  await modul.getByRole('tree').scrollIntoViewIfNeeded();
  await knoten(modul, 'Mechanik').focus();
  const chat = () => page.locator('.messages-area').evaluate((e) => e.scrollTop);
  const vorher = await chat();
  await page.keyboard.press('End');
  await expect(knoten(modul, 'Physik im Alltag')).toBeFocused();
  const sichtbar = await knoten(modul, 'Physik im Alltag').evaluate((li) => {
    const [z, b] = [li.firstElementChild!.getBoundingClientRect(), li.closest('[role="tree"]')!.getBoundingClientRect()];
    return z.top >= b.top - 1 && z.bottom <= b.bottom + 1;
  });
  expect(sichtbar).toBe(true);
  await page.keyboard.press('Home');
  await page.keyboard.press('ArrowRight');
  await expect(knoten(modul, 'Mechanik')).toHaveAttribute('aria-expanded', 'true');
  expect(await chat()).toBe(vorher);
  await page.keyboard.press('Tab');
  await expect(knoten(modul, 'Mechanik').getByRole('link').first()).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(knoten(modul, 'Grundlagen')).toBeFocused();
});

test('„Alles auf-/zuklappen“ lässt das gewählte Thema im Bild', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  const modul = await zeigen(page);
  await knoten(modul, 'Quantenphysik').locator('.a__zeile').first().click();
  await modul.getByRole('button', { name: 'Alles aufklappen' }).click();
  await expect(modul.getByRole('treeitem', { expanded: true })).toHaveCount(THEMEN.length);
  const sichtbar = () => knoten(modul, 'Quantenphysik').evaluate((li) => {
    const [z, b] = [li.firstElementChild!.getBoundingClientRect(), li.closest('[role="tree"]')!.getBoundingClientRect()];
    return z.top >= b.top - 1 && z.bottom <= b.bottom + 1;
  });
  expect(await sichtbar()).toBe(true);
  await modul.getByRole('button', { name: 'Alles zuklappen' }).click();
  await expect(modul.getByRole('treeitem', { expanded: true })).toHaveCount(0);
  expect(await sichtbar()).toBe(true);
});

test('zwei Abgleiche im Verlauf klappen unabhängig', async ({ page }) => {
  await zeigen(page, 2);
  const zwei = page.locator('boerdi-ui-strukturabgleich');
  await expect(zwei).toHaveCount(2);
  await knoten(zwei.nth(1), 'Optik').locator('.a__zeile').first().click();
  await expect(knoten(zwei.nth(1), 'Optik')).toHaveAttribute('aria-expanded', 'true');
  await expect(knoten(zwei.nth(0), 'Optik')).toHaveAttribute('aria-expanded', 'false');
});

for (const schema of ['light', 'dark'] as const) {
  test(`Kontrast (${schema})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: schema });
    const modul = await zeigen(page);
    await page.evaluate((s) => { document.documentElement.style.colorScheme = s; }, schema);
    await knoten(modul, 'Optik').locator('.a__zeile').first().click();
    await expect(knoten(modul, 'Optik')).toHaveAttribute('aria-expanded', 'true');
    const werte = await textkontraste(page);
    for (const klasse of ['a__art--neu', 'a__art--luecke', 'a__art--aehnlich', 'a__summe', 'a__anders']) {
      expect(werte.some((b) => b.sel.includes(klasse)), `${klasse} nicht gemessen`).toBe(true);
    }
    expect(verstoesse(werte), bericht(verstoesse(werte))).toEqual([]);
  });
}
