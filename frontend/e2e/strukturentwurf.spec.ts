/**
 * Strukturentwurf (Paket U2, Plan 2026-11-04): eine neue Gliederung im gebauten Widget.
 *
 * Warum e2e: Der Weg geht über Modul (Baum, Tastatur, Bearbeiten), den Host des Blocks (`antworten`,
 * `vormerken`) und den Sendeweg der Shell — „Übernehmen“ wie beim Auswahlfeld, und eine GETIPPTE
 * Nachricht nimmt den Stand mit (T-10). Dazu die Brücke aus dem Bestand („Als Entwurf bearbeiten“).
 */
import { expect, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount, verlaufRuht } from './fixtures/harness';
import { baumV2 } from './fixtures/themenbaum';

// Plan 2026-12-15, TV-5: der Entwurf ist der Baum v2 (`wlo.themenbaum@2`, Manifest-Version 2)
const ENTWURF = {
  metadata: {
    title: 'Optik in Klasse 8',
    generation: { boerdi: { quelle: 'ki', fach: 'Physik' } },
  },
  collection: [
    { key: 'k1', title: 'Ausbreitung des Lichts', subcollections: [{ key: 'k1-1', title: 'Lichtquellen' }] },
    { key: 'k2', title: 'Reflexion' },
    { key: 'k3', title: 'Brechung' },
  ],
};

function entwurfBlock(blockId = 'e1e2e3e4e5e6e7e8', daten: Record<string, unknown> = ENTWURF) {
  return {
    block_id: blockId, modul: 'ui_strukturentwurf', version: 2, art: 'abfragen', status: 'offen',
    daten, text: '**Entwurf (KI): Optik in Klasse 8**', antwort: null,
  };
}

async function entwurfZeigen(page: import('@playwright/test').Page, daten: Record<string, unknown> = ENTWURF) {
  const w = await mount(page);
  w.enqueue(
    chatResponse({ content: 'Hier ist ein Entwurf zur Optik.', ui: { ui_bloecke: [entwurfBlock(undefined, daten)] } }),
    chatResponse({ content: 'Gut, damit arbeite ich weiter.' }),
  );
  await w.open();
  await page.locator('.chat-input').fill('Entwirf eine Gliederung zur Optik');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  return w;
}

/** Gestaltung 2026-12-17: „Vorgaben“, „Knoten bearbeiten“ und Fach/Stufe/Zielgruppe am Knoten sind ab Werk
 *  zugeklappt — aufklappen über die Zusammenfassung (Anfang des Texts). */
async function aufklappen(page: import('@playwright/test').Page, anfang: string) {
  const summary = page.locator('.ui-strukturentwurf summary').filter({ hasText: new RegExp(`^${anfang}`) }).first();
  const details = summary.locator('xpath=..');
  if (!(await details.evaluate((d) => (d as HTMLDetailsElement).open))) await summary.click();
  await expect.poll(() => details.evaluate((d) => (d as HTMLDetailsElement).open)).toBe(true);
}
const VORGABEN = 'Vorgaben für alle Knoten:';
const BEARBEITEN = 'Knoten bearbeiten:';
const VOKABULAR = 'Fach, Bildungsstufe, Zielgruppe:';

test('bearbeiten per Tastatur, dann übernehmen: der Stand geht als ui_antwort mit', async ({ page }) => {
  const w = await entwurfZeigen(page);
  await expect(page.locator('.ui-strukturentwurf__marke')).toHaveText('Entwurf (KI)');
  const baum = page.getByRole('tree', { name: /Optik in Klasse 8/ });
  await expect(baum.getByRole('treeitem')).toHaveCount(3);
  await expect(page.locator('.chat-input')).toBeFocused();       // Fokus nach dem Zug abwarten

  await baum.getByRole('treeitem', { name: 'Ausbreitung des Lichts' }).focus();
  await page.keyboard.press('Alt+Shift+ArrowDown');
  await expect(page.getByRole('status').filter({ hasText: 'nach unten verschoben' })).toHaveCount(1);
  await expect(baum.getByRole('treeitem', { name: 'Ausbreitung des Lichts' })).toBeFocused();
  await page.keyboard.press('F2');
  const titelFeld = page.getByRole('textbox', { name: 'Titel', exact: true });
  await expect(titelFeld).toBeFocused();
  // Review BU-2, Befund 5: Taste für Taste mit dem Cursor in der Mitte — das Element zeichnet bei jeder
  // Eingabe neu; Feld, Wert und Cursor müssen stehen bleiben.
  await titelFeld.fill('Licht Schatten');
  await page.keyboard.press('Home');
  for (let i = 0; i < 5; i++) await page.keyboard.press('ArrowRight');
  await titelFeld.pressSequentially(' und');
  await expect(titelFeld).toHaveValue('Licht und Schatten');
  await expect(baum.getByRole('treeitem', { name: 'Licht und Schatten' })).toHaveCount(1);
  await page.keyboard.press('Enter');
  await expect(baum.getByRole('treeitem', { name: 'Licht und Schatten' })).toBeFocused();

  // CI-Kippler 2026-12-01: kommt die Antwort auf „Übernehmen“ schnell, holt die Shell den Fokus nach
  // dem Zug ins Eingabefeld (`focusInput`, der Fokus lag im Chat). Ein Endzustand hinge am Tempo —
  // darum werden die Fokuswechsel aufgezeichnet (auch im Shadow DOM: `composedPath()[0]`).
  await page.evaluate(() => {
    const w = window as unknown as { __fokus: string[] };
    w.__fokus = [];
    document.addEventListener('focusin', (e) => {
      const el = e.composedPath()[0] as HTMLElement | undefined;
      w.__fokus.push(el?.dataset?.['fokus'] ?? el?.className ?? '');
    }, true);
  });
  await page.getByRole('button', { name: 'Übernehmen' }).click();
  await w.waitForTurns(2);
  const zug = w.turnRequests()[1];
  expect(zug.message).toBe('Entwurf „Optik in Klasse 8“ übernommen (4 Knoten).');
  expect(zug.ui_antwort.block_id).toBe('e1e2e3e4e5e6e7e8');
  expect(zug.ui_antwort.daten).toMatchObject({ uebernommen: true, bearbeitet: true });
  expect(zug.ui_antwort.daten.collection.map((k: { title: string }) => k.title))
    .toEqual(['Reflexion', 'Licht und Schatten', 'Brechung']);
  expect(w.turnRequests()[0].environment.ui_module).toContain('ui_strukturentwurf');

  await expect(page.locator('.ui-strukturentwurf__status')).toHaveText('Entwurf übernommen. Er lässt sich hier nicht mehr ändern.');
  await expect(page.getByRole('button', { name: 'Übernehmen' })).toHaveCount(0);
  // Review U2, Befund 4, im echten Browser (Review BU-2, Befund 5): der Knopf verschwindet, die
  // Statuszeile bekommt den Fokus — er fällt nicht ins Leere. Danach darf ihn die Antwort ins
  // Eingabefeld holen; auf der Seite (body) landet er nie.
  await expect.poll(() => page.evaluate(() => (window as unknown as { __fokus: string[] }).__fokus))
    .toContain('status');
  await expect(page.locator('.ui-strukturentwurf__status:focus, .chat-input:focus')).toHaveCount(1);
});

test('Esc im Titelfeld führt in den Baum und schließt das Chat-Fenster nicht (Review U2, Befund 2)', async ({ page }) => {
  await entwurfZeigen(page);
  await expect(page.locator('.chat-input')).toBeFocused();
  const reflexion = page.getByRole('treeitem', { name: 'Reflexion' });
  await reflexion.focus();
  await page.keyboard.press('F2');
  await expect(page.getByRole('textbox', { name: 'Titel', exact: true })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(reflexion).toBeFocused();
  await expect(page.locator('.chat-input')).toBeVisible();
});

test('eine getippte Nachricht nimmt den offenen Entwurf mit (T-10)', async ({ page }) => {
  const w = await entwurfZeigen(page);
  await page.getByRole('button', { name: 'Löschen' }).click();
  await page.locator('.chat-input').fill('Bitte die Brechung vertiefen');
  await page.locator('.btn-send').click();
  await w.waitForTurns(2);
  const zug = w.turnRequests()[1];
  expect(zug.message).toBe('Bitte die Brechung vertiefen');
  expect(zug.ui_antwort.daten).toMatchObject({ uebernommen: false, bearbeitet: true });
  expect(zug.ui_antwort.daten.collection).toHaveLength(2);
  await expect(page.locator('.ui-strukturentwurf__status')).toHaveText('Mit deiner Nachricht gesendet.');
});

test('aus dem Bestand: „Als Entwurf bearbeiten“ schickt die Direktaktion', async ({ page }) => {
  const w = await mount(page);
  const wurzel = 'aaaa1111-0000-4000-8000-000000000000';
  w.enqueue(
    chatResponse({ content: 'Hier sind die Themen.', ui: { ui_bloecke: [{
      block_id: 'a0a0a0a0a0a0a0a0', modul: 'ui_themenbaum', version: 2, art: 'anzeigen', status: 'nur_anzeige',
      daten: baumV2([['bbbb-1', 'Algebra']], 'Mathematik', { wurzel_wlo_id: wurzel, entwurf_moeglich: true }),
      text: '- Algebra', antwort: null,
    }] } }),
    chatResponse({ content: 'Die Gliederung als Entwurf.', ui: { ui_bloecke: [entwurfBlock('f1f2f3f4f5f6f7f8')] } }),
  );
  await w.open();
  await page.locator('.chat-input').fill('Themen in Mathe');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  await expect(page.locator('.ui-themenbaum__marke')).toHaveText('Aus edu-sharing');
  await page.getByRole('button', { name: 'Als Entwurf bearbeiten' }).click();
  await w.waitForTurns(2);
  const zug = w.turnRequests()[1];
  expect(zug.action).toBe('edit_collection_as_draft');
  expect(zug.action_params).toEqual({ collection_id: wurzel, title: 'Mathematik' });
  await expect(page.locator('.ui-strukturentwurf__marke')).toHaveText('Entwurf (KI)');
});

test('Zahl der Inhalte in edu-sharing: neben dem Titel, getrennt von den Dateien, auch bei 320 px (EF-C)', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await entwurfZeigen(page, baumV2([['n-1', 'Ausbreitung des Lichts', { inhalte_anzahl: 1204 }], ['n-2', 'Reflexion']], 'Optik'));
  const licht = page.getByRole('treeitem', { name: 'Ausbreitung des Lichts', exact: true });
  await expect(licht).toHaveAccessibleDescription('1.204 Inhalte');
  await expect(licht.getByText('1.204 Inhalte')).toBeVisible();
  await expect(page.getByRole('treeitem', { name: 'Reflexion' })).toHaveAccessibleDescription('');
  const ueber = await page.locator('.ui-strukturentwurf').evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(ueber).toBeLessThanOrEqual(1);
});

test('320 px: kein waagerechtes Scrollen, Felder und Knöpfe bleiben erreichbar', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await entwurfZeigen(page);
  const box = page.locator('.ui-strukturentwurf');
  await expect(box).toBeVisible();
  const ueber = await box.evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(ueber).toBeLessThanOrEqual(1);
  const seite = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(seite).toBeLessThanOrEqual(1);
  await aufklappen(page, BEARBEITEN);
  await expect(page.getByRole('textbox', { name: 'Titel', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Übernehmen' })).toBeVisible();
});

// MS-1 (Plan 2026-12-16): Fach, Bildungsstufe und Zielgruppe sind Mehrfachauswahl — per Tastatur
// bedienbar, auch bei 320 px und von rechts nach links, ohne waagerechtes Scrollen
const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
const BIO = 'http://w3id.org/openeduhub/vocabs/discipline/080';
const LEHRER = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';

for (const richtung of ['ltr', 'rtl'] as const) {
  test(`Mehrfachauswahl per Tastatur bei 320 px (${richtung}): Vorgaben und Punkt, Esc schließt nur die Liste`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 720 });
    const w = await entwurfZeigen(page);
    if (richtung === 'rtl') await page.evaluate(() => { document.documentElement.dir = 'rtl'; });
    await expect(page.locator('.chat-input')).toBeFocused();
    await aufklappen(page, VORGABEN);
    const vorgaben = page.getByRole('group', { name: 'Vorgaben für alle Knoten' });
    const fach = vorgaben.locator('summary', { hasText: 'Fach:' });
    await expect(fach).toHaveText('Fach: keine Vorgabe');
    await fach.focus();
    await page.keyboard.press('Enter');                               // aufklappen
    const liste = vorgaben.getByRole('group', { name: 'Fach' });
    await expect(liste).toBeVisible();
    await page.keyboard.press('Tab');
    const filter = liste.getByRole('searchbox', { name: 'Fach filtern' });
    await expect(filter).toBeFocused();
    await page.keyboard.type('Chemie');
    await page.keyboard.press('Tab');
    const chemie = liste.getByRole('checkbox', { name: 'Chemie', exact: true });
    await expect(chemie).toBeFocused();
    await page.keyboard.press('Space');
    await expect(fach).toHaveText('Fach: Chemie');
    await expect(page.getByRole('status').filter({ hasText: 'Vorgabe Fach: Chemie.' })).toHaveCount(1);
    // das Element zeichnet neu — Fokus, Aufklappen und Filter bleiben
    await expect(liste.getByRole('checkbox', { name: 'Chemie', exact: true })).toBeFocused();
    await expect(filter).toHaveValue('Chemie');
    await page.keyboard.press('Shift+Tab');
    await expect(filter).toBeFocused();
    await filter.fill('Biologie');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Space');
    await expect(fach).toHaveText('Fach: Chemie, Biologie');
    // kein waagerechtes Scrollen mit offener Liste
    const ueber = await page.locator('.ui-strukturentwurf').evaluate((el) => el.scrollWidth - el.clientWidth);
    expect(ueber).toBeLessThanOrEqual(1);
    const seite = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(seite).toBeLessThanOrEqual(1);
    // Esc klappt die Liste zu, der Fokus geht auf die Zusammenfassung, das Chat-Fenster bleibt offen
    await page.keyboard.press('Escape');
    await expect(fach).toBeFocused();
    await expect(liste).toBeHidden();
    await expect(page.locator('.chat-input')).toBeVisible();

    // am Punkt: „wie Vorgabe“, eigene Wahl, „Wie die Vorgaben“
    await aufklappen(page, BEARBEITEN);
    await aufklappen(page, VOKABULAR);
    const angaben = page.getByRole('group', { name: 'Angaben zu Ausbreitung des Lichts' });
    const rolle = angaben.locator('summary', { hasText: /^Zielgruppe:/ });
    await expect(rolle).toHaveText('Zielgruppe: wie Vorgabe (keine)');
    await expect(angaben.locator('summary', { hasText: /^Fach:/ })).toHaveText('Fach: wie Vorgabe (Chemie, Biologie)');
    await rolle.focus();
    await page.keyboard.press('Space');
    const rollen = angaben.getByRole('group', { name: 'Zielgruppe' });
    await expect(rollen.getByText('Ohne eigene Wahl gilt die Vorgabe.')).toBeVisible();
    await rollen.getByRole('checkbox', { name: 'Lehrer/in' }).focus();
    await page.keyboard.press('Space');
    await expect(rolle).toHaveText('Zielgruppe: Lehrer/in');
    const zurueck = rollen.getByRole('button', { name: 'Wie die Vorgaben' });
    await zurueck.focus();
    await page.keyboard.press('Enter');
    await expect(rolle).toHaveText('Zielgruppe: wie Vorgabe (keine)');
    await rollen.getByRole('checkbox', { name: 'Lehrer/in' }).focus();
    await page.keyboard.press('Space');

    await page.getByRole('button', { name: 'Übernehmen' }).click();
    await w.waitForTurns(2);
    const daten = w.turnRequests()[1].ui_antwort.daten;
    expect(daten.metadata.generation.frame.discipline_uri).toEqual([CHEMIE, BIO]);
    expect(daten.collection[0].properties['ccm:taxonid']).toEqual([CHEMIE, BIO]);
    expect(daten.collection[0].properties['ccm:educationalintendedenduserrole']).toEqual([LEHRER]);
    expect(daten.collection[1].properties).not.toHaveProperty('ccm:educationalintendedenduserrole');
  });
}

// MS-Fix (Review MAJOR 1): jedes Kästchen zeichnet neu — die rollende Liste bleibt, wo sie war, auch wenn
// ein Klick keinen Fokus gibt (Safari, Firefox macOS)
test('Mehrfachauswahl: ein Klick tief in der Liste lässt sie stehen (Vorgaben und Punkt)', async ({ page }) => {
  await page.clock.install();
  await entwurfZeigen(page);
  // Rollt der Verlauf noch von selbst ans Ende, während Playwright klickt, rückt Playwright das Kästchen neu ins
  // Bild und verstellt dabei die Liste (in der CI 93 px) — das wäre nicht das Modul
  await verlaufRuht(page);
  await aufklappen(page, VORGABEN);
  await aufklappen(page, BEARBEITEN);
  await aufklappen(page, VOKABULAR);
  for (const name of ['Vorgaben für alle Knoten', 'Angaben zu Ausbreitung des Lichts']) {
    const bereich = page.getByRole('group', { name });
    await bereich.locator('summary', { hasText: 'Fach:' }).click();
    const liste = bereich.getByRole('group', { name: 'Fach', exact: true });
    await liste.scrollIntoViewIfNeeded();                               // die ganze Liste im Fenster
    await liste.evaluate((e) => { e.scrollTop = e.scrollHeight / 2; });
    const oben = await liste.evaluate((e) => e.scrollTop);
    expect(oben).toBeGreaterThan(100);
    // die nächsten nicht gewählten Kästchen unterhalb der Mitte (am Punkt sind die Vorgaben gewählt)
    const [ziel, danach] = await liste.evaluate((e) => {
      const mitte = e.getBoundingClientRect().top + e.clientHeight / 2;
      return [...e.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].flatMap((k, i) =>
        !k.checked && k.getBoundingClientRect().top > mitte ? [i] : []).slice(0, 2);
    });
    const kaestchen = (i: number) => liste.getByRole('checkbox').nth(i);
    await kaestchen(ziel).click();                                      // per Maus
    await expect(kaestchen(ziel)).toBeChecked();
    expect(Math.abs(await liste.evaluate((e) => e.scrollTop) - oben)).toBeLessThanOrEqual(1);
    // ohne Fokus (wie ein Klick in Safari): auch dann nicht nach oben
    await kaestchen(danach).evaluate((k: HTMLElement) => {
      ((k.getRootNode() as ShadowRoot).activeElement as HTMLElement | null)?.blur();
      k.click();                                                        // `click()` gibt keinen Fokus
    });
    await expect(kaestchen(danach)).toBeChecked();
    expect(Math.abs(await liste.evaluate((e) => e.scrollTop) - oben)).toBeLessThanOrEqual(1);
  }
});

test('Mehrfachauswahl: erzwungene Farben und dunkles Schema — Rand sichtbar, Kästchen sichtbar', async ({ page }) => {
  await page.emulateMedia({ forcedColors: 'active', colorScheme: 'dark' });
  await entwurfZeigen(page);
  await aufklappen(page, VORGABEN);
  const fach = page.getByRole('group', { name: 'Vorgaben für alle Knoten' }).locator('summary', { hasText: 'Fach:' });
  await fach.click();
  const chemie = page.getByRole('group', { name: 'Fach', exact: true }).getByRole('checkbox', { name: 'Chemie', exact: true });
  await expect(chemie).toBeVisible();
  const stil = await fach.evaluate((s) => {
    const c = getComputedStyle(s);
    return { rand: c.borderTopWidth, randFarbe: c.borderTopColor, flaeche: c.backgroundColor };
  });
  // der Rand bleibt sichtbar: eine Systemfarbe, nicht die Fläche und nicht durchsichtig
  expect(stil.rand).toBe('1px');
  expect(stil.randFarbe).not.toBe(stil.flaeche);
  expect(stil.randFarbe).not.toBe('rgba(0, 0, 0, 0)');
});

// Plan 2026-12-15, TV-5 (NV-11): Baumlinien nur in der vorhandenen Einrückung — mit und ohne Linien
// stehen alle Zeilen, Pfeile und Titel an derselben Stelle, auch auf Ebene 3; bei 320 px und bei
// 200 % Zoom (1280 × 720 Fenster = 640 × 360 CSS-Pixel bei doppelter Pixeldichte).
const TIEF = {
  ...ENTWURF,
  collection: [
    { key: 'k1', title: 'Ausbreitung des Lichts', subcollections: [
      { key: 'k1-1', title: 'Lichtquellen', subcollections: [
        { key: 'k1-1-1', title: 'Selbstleuchtende Körper und beleuchtete Körper im Alltag' },
        { key: 'k1-1-2', title: 'Sonne' },
      ] },
      { key: 'k1-2', title: 'Schatten' },
    ] },
    { key: 'k2', title: 'Reflexion' },
  ],
};

/** Lage und Größe je Zeile, Pfeil und Titel — relativ zur Baumwurzel (TV-8, Review MAJOR 2: scrollt
 *  der Verlauf zwischen zwei Messungen, wichen Viewport-Koordinaten um die Scrollweite ab). */
async function einmalMessen(page: import('@playwright/test').Page) {
  return page.locator('.ui-strukturentwurf__eintrag').evaluateAll((lis) => lis.map((li) => {
    const wurzel = li.closest('.ui-strukturentwurf__baum')!.getBoundingClientRect();
    const box = (s: string) => {
      const r = li.querySelector(`:scope > .ui-strukturentwurf__zeile ${s}`)?.getBoundingClientRect()
        ?? li.querySelector(':scope > .ui-strukturentwurf__zeile')!.getBoundingClientRect();
      return [r.x - wurzel.x, r.y - wurzel.y, r.width, r.height].map((v) => Math.round(v * 100) / 100);
    };
    return { ebene: li.getAttribute('aria-level'), zeile: box(''), pfeil: box('.ui-strukturentwurf__pfeil'),
      titel: box('.ui-strukturentwurf__titel') };
  }));
}

/** Erst messen, wenn das Layout steht: zwei Messungen über zwei Bildwechsel hinweg sind gleich. */
async function masse(page: import('@playwright/test').Page) {
  let vorher = '';
  let jetzt = '';
  await expect.poll(async () => {
    vorher = jetzt;
    await page.evaluate(() => new Promise((fertig) => requestAnimationFrame(() => requestAnimationFrame(fertig))));
    jetzt = JSON.stringify(await einmalMessen(page));
    return jetzt === vorher;
  }).toBe(true);
  return JSON.parse(jetzt) as Awaited<ReturnType<typeof einmalMessen>>;
}

/** Plan 2026-12-17 (Themenbaum-Linien): Lage der Linien je Punkt einer Gruppe, waagerecht in der
 *  Leserichtung gemessen (rtl: von rechts) — Senkrechte unter der Mitte des Eltern-Pfeils, Ast von dort
 *  bis knapp vor das Auf/Zu-Zeichen, bei Blättern gleich weit; Pfeilspitze am Ende, └ beim letzten. */
async function linienLage(page: import('@playwright/test').Page) {
  const lage = await page.locator('.ui-strukturentwurf__gruppe > .ui-strukturentwurf__eintrag').evaluateAll((lis) => {
    const rtl = getComputedStyle(lis[0]!).direction === 'rtl';
    // Abstand ab der Anfangskante (links bzw. rechts) des Baums
    const wurzel = lis[0]!.closest('.ui-strukturentwurf__baum')!.getBoundingClientRect();
    const x = (v: number) => (rtl ? wurzel.right - v : v - wurzel.left);
    const px = (v: string) => parseFloat(v) || 0;
    /** Anfang und Ende eines absolut gesetzten Pseudo-Elements in Leserichtung (inklusive Rand). */
    const pseudo = (el: Element, bezug: Element, art: '::before' | '::after') => {
      const c = getComputedStyle(el, art);
      const b = bezug.getBoundingClientRect();
      const links = b.left + px(c.left);
      const rechts = links + px(c.borderLeftWidth) + px(c.width) + px(c.borderRightWidth);
      return { von: Math.min(x(links), x(rechts)), bis: Math.max(x(links), x(rechts)),
        oben: b.top + px(c.top), hoehe: px(c.borderTopWidth) + px(c.height) + px(c.borderBottomWidth),
        spitze: rtl ? px(c.borderRightWidth) : px(c.borderLeftWidth), inhalt: c.content };
    };
    return lis.map((li) => {
      const eltern = li.parentElement!.closest('.ui-strukturentwurf__eintrag')!;
      const ep = eltern.querySelector(':scope > .ui-strukturentwurf__zeile .ui-strukturentwurf__pfeil')!
        .getBoundingClientRect();
      const zeile = li.querySelector(':scope > .ui-strukturentwurf__zeile')!;
      const pfad = zeile.querySelector('.ui-strukturentwurf__pfeil path');
      const ziel = (pfad ?? zeile.querySelector('.ui-strukturentwurf__titel')!).getBoundingClientRect();
      const platz = zeile.querySelector('.ui-strukturentwurf__pfeil')!.getBoundingClientRect();
      const senk = pseudo(li, li, '::before');
      const ast = pseudo(li, li, '::after');
      const spitze = pseudo(zeile, li, '::before');
      return {
        name: zeile.querySelector('.ui-strukturentwurf__titel')!.textContent,
        blatt: !pfad,
        pfeilMitte: x((platz.left + platz.right) / 2),
        letzter: !li.nextElementSibling,
        senkrechtMitte: (senk.von + senk.bis) / 2,
        elternPfeilMitte: x((ep.left + ep.right) / 2),
        astVon: ast.von,
        astBis: ast.bis,
        spitzeVon: spitze.von,
        spitzeBis: spitze.bis,
        spitzeLaenge: spitze.spitze,
        spitzeInhalt: spitze.inhalt,
        inhalt: rtl ? x(ziel.right) : x(ziel.left),
        senkrechtEnde: senk.oben + senk.hoehe,
        astUnten: ast.oben + ast.hoehe,
      };
    });
  });
  expect(lage.length).toBeGreaterThan(0);
  for (const l of lage) {
    const wo = `Punkt „${l.name}“`;
    expect(Math.abs(l.senkrechtMitte - l.elternPfeilMitte), `${wo}: Senkrechte unter dem Eltern-Pfeil`).toBeLessThanOrEqual(1);
    expect(Math.abs(l.astVon - l.senkrechtMitte), `${wo}: Ast beginnt an der Senkrechten`).toBeLessThanOrEqual(1);
    expect(l.spitzeInhalt, `${wo}: Pfeilspitze`).toBe('""');
    expect(l.spitzeLaenge, `${wo}: Pfeilspitze 4–5 px`).toBeGreaterThanOrEqual(4);
    expect(l.spitzeLaenge, `${wo}: Pfeilspitze 4–5 px`).toBeLessThanOrEqual(5);
    expect(l.astBis, `${wo}: Ast läuft bis in die Spitze`).toBeGreaterThan(l.spitzeVon);
    expect(l.astBis, `${wo}: Ast ragt nicht über die Spitze`).toBeLessThanOrEqual(l.spitzeBis + .5);
    const luecke = l.inhalt - l.spitzeBis;
    expect(luecke, `${wo}: Spitze vor dem Inhalt`).toBeGreaterThanOrEqual(0);
    if (!l.blatt) expect(luecke, `${wo}: Spitze höchstens 3 px vor dem Zeichen`).toBeLessThanOrEqual(3);
    // alle Pfeile enden gleich weit vor der Mitte des Zeichens, ob aufklappbar oder nicht
    expect(Math.abs((l.pfeilMitte - l.spitzeBis) - (lage[0]!.pfeilMitte - lage[0]!.spitzeBis)), `${wo}: gleich lang`).toBeLessThanOrEqual(.5);
    if (l.letzter) expect(Math.abs(l.senkrechtEnde - l.astUnten), `${wo}: └ endet am Ast`).toBeLessThanOrEqual(1);
  }
  return lage;
}

async function linienPruefen(page: import('@playwright/test').Page,
                             vorbereiten: () => Promise<unknown> = async () => undefined) {
  await entwurfZeigen(page, TIEF);
  await vorbereiten();
  await page.getByRole('button', { name: 'Alles aufklappen' }).click();
  await expect(page.getByRole('treeitem', { name: 'Sonne' })).toBeVisible();
  // die Linien sind da: Senkrechte je Punkt, Ast mit Pfeilspitze, └ beim letzten (Geometrie: linienLage)
  const linie = await page.locator('.ui-strukturentwurf__gruppe').first().evaluate((g) => {
    const li = g.querySelector('.ui-strukturentwurf__eintrag')!;
    const s = getComputedStyle(li, '::before');
    const ast = getComputedStyle(li, '::after');
    const spitze = getComputedStyle(li.querySelector('.ui-strukturentwurf__zeile')!, '::before');
    return { senkrecht: s.borderInlineStartWidth, ast: ast.borderBlockStartWidth, spitze: spitze.content };
  });
  expect(linie).toEqual({ senkrecht: '1px', ast: '1px', spitze: '""' });
  await linienLage(page);
  const mit = await masse(page);
  expect(mit.some((m) => m.ebene === '3')).toBe(true);
  // dieselbe Seite ohne die Linien
  await page.locator('.ui-strukturentwurf').evaluate((el) => {
    const s = document.createElement('style');
    s.id = 'ohne-linien';
    s.textContent = `.ui-strukturentwurf__gruppe, .ui-strukturentwurf__eintrag { position: static !important;
      overflow: visible !important; } .ui-strukturentwurf__gruppe::before,
      .ui-strukturentwurf__eintrag::before, .ui-strukturentwurf__eintrag::after,
      .ui-strukturentwurf__zeile::before { content: none !important; }`;
    (el.getRootNode() as ShadowRoot | Document).appendChild(s);
  });
  await expect.poll(() => page.locator('.ui-strukturentwurf__gruppe .ui-strukturentwurf__eintrag').first()
    .evaluate((li) => getComputedStyle(li, '::before').content)).toBe('none');
  expect(await masse(page)).toEqual(mit);
  // kein waagerechtes Scrollen
  const ueber = await page.locator('.ui-strukturentwurf').evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(ueber).toBeLessThanOrEqual(1);
  return mit;
}

test('Baumlinien: 320 px — kein Platzverlust, Ebene 3 steht wie ohne Linien', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  const mit = await linienPruefen(page);
  test.info().annotations.push({ type: 'masse-320', description: JSON.stringify(mit) });
});

test('Baumlinien: 200 % Zoom — kein Platzverlust, Ebene 3 steht wie ohne Linien', async ({ browser }) => {
  const kontext = await browser.newContext({ viewport: { width: 640, height: 360 }, deviceScaleFactor: 2,
    baseURL: 'https://host.test' });
  const page = await kontext.newPage();
  try {
    const mit = await linienPruefen(page);
    test.info().annotations.push({ type: 'masse-200', description: JSON.stringify(mit) });
  } finally {
    await kontext.close();
  }
});

// Plan 2026-12-17: zugeklappt steht das Zeichen › schmaler als ⌄ — die Spitze endet trotzdem knapp davor
test('Baumlinien: zugeklappter Punkt — die Spitze steht knapp vor dem Zeichen ›', async ({ page }) => {
  await page.setViewportSize({ width: 520, height: 720 });
  await entwurfZeigen(page, TIEF);
  await page.getByRole('button', { name: 'Alles aufklappen' }).click();
  const punkt = page.getByRole('treeitem', { name: 'Lichtquellen' });
  await punkt.focus();
  await page.keyboard.press('ArrowLeft');
  await expect(punkt).toHaveAttribute('aria-expanded', 'false');
  const lage = await linienLage(page);
  expect(lage.find((l) => l.name === 'Lichtquellen')).toBeTruthy();
});

// TV-8 (Review, MINOR 5): die Linien unter `dir="rtl"`, erzwungenen Farben und dunklem Farbschema
async function gruppenStil(page: import('@playwright/test').Page) {
  return page.locator('.ui-strukturentwurf__gruppe').first().evaluate((g) => {
    const probe = (wert: string, eigenschaft: 'color' | 'backgroundColor') => {
      const p = document.createElement('span');
      p.style[eigenschaft] = wert;
      g.append(p);
      const aus = getComputedStyle(p)[eigenschaft];
      p.remove();
      return aus;
    };
    const li = g.querySelector<HTMLElement>('.ui-strukturentwurf__eintrag')!;
    const senkrecht = getComputedStyle(li, '::before');
    const ast = getComputedStyle(li, '::after');
    const spitze = getComputedStyle(li.querySelector('.ui-strukturentwurf__zeile')!, '::before');
    const flaeche = getComputedStyle(g.closest('.ui-strukturentwurf')!).backgroundColor;
    return {
      links: senkrecht.borderLeftWidth, rechts: senkrecht.borderRightWidth,
      spitzeLinks: spitze.borderLeftWidth, spitzeRechts: spitze.borderRightWidth,
      linie: senkrecht.borderLeftWidth === '0px' ? senkrecht.borderRightColor : senkrecht.borderLeftColor,
      astFarbe: ast.borderTopColor,
      spitzeFarbe: spitze.borderLeftWidth === '0px' ? spitze.borderRightColor : spitze.borderLeftColor,
      flaeche, outline: probe('var(--mat-sys-outline)', 'color'),
      canvasText: probe('CanvasText', 'color'), canvas: probe('Canvas', 'backgroundColor'),
    };
  });
}

test('Baumlinien: dir="rtl" — gespiegelt, kein Platzverlust, kein waagerechtes Scrollen', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await linienPruefen(page, () => page.evaluate(() => { document.documentElement.dir = 'rtl'; }));
  await page.locator('.ui-strukturentwurf').evaluate((el) => (el.getRootNode() as ShadowRoot).getElementById('ohne-linien')?.remove());
  await expect.poll(() => page.locator('.ui-strukturentwurf__gruppe .ui-strukturentwurf__eintrag').first()
    .evaluate((li) => getComputedStyle(li, '::before').content)).toBe('""');
  const stil = await gruppenStil(page);
  expect({ links: stil.links, rechts: stil.rechts }).toEqual({ links: '0px', rechts: '1px' });
  // die Spitze zeigt nach links (Rand rechts), die Lage misst linienLage in Leserichtung
  expect(stil.spitzeLinks).toBe('0px');
  expect(parseFloat(stil.spitzeRechts)).toBeGreaterThanOrEqual(4);
  const seite = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(seite).toBeLessThanOrEqual(1);
});

test('Baumlinien: erzwungene Farben — Linien und Spitze in CanvasText', async ({ page }) => {
  await page.emulateMedia({ forcedColors: 'active' });
  await linienPruefen(page);
  await page.locator('.ui-strukturentwurf').evaluate((el) => (el.getRootNode() as ShadowRoot).getElementById('ohne-linien')?.remove());
  await expect.poll(() => page.locator('.ui-strukturentwurf__gruppe .ui-strukturentwurf__eintrag').first()
    .evaluate((li) => getComputedStyle(li, '::before').content)).toBe('""');
  const stil = await gruppenStil(page);
  expect(stil.linie).toBe(stil.canvasText);
  expect(stil.astFarbe).toBe(stil.canvasText);
  expect(stil.spitzeFarbe).toBe(stil.canvasText);
});

test('Baumlinien: dunkles Farbschema — Linien und Spitze in outline auf dunkler Fläche', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await linienPruefen(page, () => page.evaluate(() => { document.documentElement.style.colorScheme = 'dark'; }));
  await page.locator('.ui-strukturentwurf').evaluate((el) => (el.getRootNode() as ShadowRoot).getElementById('ohne-linien')?.remove());
  await expect.poll(() => page.locator('.ui-strukturentwurf__gruppe .ui-strukturentwurf__eintrag').first()
    .evaluate((li) => getComputedStyle(li, '::before').content)).toBe('""');
  const stil = await gruppenStil(page);
  expect(stil.linie).toBe(stil.outline);
  expect(stil.astFarbe).toBe(stil.outline);
  expect(stil.spitzeFarbe).toBe(stil.outline);
  const [r, gr, b] = stil.flaeche.match(/\d+/g)!.map(Number);
  expect(r + gr + b, 'die Fläche ist dunkel').toBeLessThan(3 * 100);
});

// TV-8 (Review, NIT 6): der Ast trifft die Mitte der ersten Zeile auch bei vergrößertem Text
test('Baumlinien: größerer Text — der Ast bleibt mittig an der ersten Zeile', async ({ page }) => {
  await entwurfZeigen(page, TIEF);
  await page.getByRole('button', { name: 'Alles aufklappen' }).click();
  await expect(page.getByRole('treeitem', { name: 'Sonne' })).toBeVisible();
  const abstand = (skala: string) => page.locator('.ui-strukturentwurf').evaluate((box, s) => {
    (box as HTMLElement).style.fontSize = s;
    // einzeilige Titel (ein umbrechender Titel macht die Zeile höher — dann zielt der Ast weiter auf
    // die erste Zeile, nur die Mitte des Titels liegt tiefer)
    return [...box.querySelectorAll('.ui-strukturentwurf__gruppe > .ui-strukturentwurf__eintrag')].flatMap((li) => {
      const titel = li.querySelector(':scope > .ui-strukturentwurf__zeile .ui-strukturentwurf__titel')!;
      const zeile = parseFloat(getComputedStyle(titel).lineHeight);
      const r = titel.getBoundingClientRect();
      if (r.height > zeile * 1.5) return [];
      const mitte = r.top - li.getBoundingClientRect().top + zeile / 2;
      return [Math.abs(parseFloat(getComputedStyle(li, '::after').top) - mitte)];
    });
  }, skala);
  for (const skala of ['.82rem', '1.6rem', '2.4rem']) {
    const ab = await abstand(skala);
    expect(ab.length).toBeGreaterThan(0);
    expect(Math.max(...ab), `Ast bei ${skala}`).toBeLessThanOrEqual(1.5);
  }
});

// Plan 2026-12-17 (Seitenleiste): die Vorgaben stehen immer untereinander, je volle Breite; in der
// aufgeklappten Kästchenliste wachsen die Zeilen mit zweizeiligen Beschriftungen, nichts überlappt, und
// ein Wort bricht nicht mitten durch. 460 px rahmenlos wie eine Seitenleiste, 660 px rahmenlos (dort
// standen vorher drei Felder nebeneinander, die Liste rund 140 px schmal) und 320 px schwebend.
for (const [name, breite, rahmenlos] of [['460', 460, true], ['660', 660, true], ['320', 320, false]] as const) {
  test(`Vorgaben (${name} px): untereinander, Kästchenliste ohne Überlappen und ohne Wortbruch`, async ({ page }) => {
    await page.setViewportSize({ width: breite, height: 900 });
    const w = await mount(page, { frameless: rahmenlos });
    w.enqueue(chatResponse({ content: 'Hier ist ein Entwurf zur Optik.', ui: { ui_bloecke: [entwurfBlock()] } }));
    await w.open();
    await page.locator('.chat-input').fill('Entwirf eine Gliederung zur Optik');
    await page.locator('.btn-send').click();
    await w.waitForTurns(1);
    await aufklappen(page, VORGABEN);
    const vorgaben = page.getByRole('group', { name: 'Vorgaben für alle Knoten' });
    const felder = vorgaben.locator('.ui-strukturentwurf__mehrfach');
    await expect(felder).toHaveCount(3);
    await vorgaben.locator('summary', { hasText: 'Bildungsstufe:' }).click();
    const kasten = await felder.evaluateAll((ds) => ds.map((d) => {
      const r = d.getBoundingClientRect();
      return { x: r.left, oben: r.top, unten: r.bottom, breite: r.width };
    }));
    const gesamt = await vorgaben.evaluate((v) => v.getBoundingClientRect().width);
    for (let i = 1; i < kasten.length; i += 1) {
      expect(Math.abs(kasten[i]!.x - kasten[0]!.x), 'gleiche Flucht').toBeLessThanOrEqual(.5);
      expect(kasten[i]!.oben, 'untereinander').toBeGreaterThanOrEqual(kasten[i - 1]!.unten);
    }
    for (const k of kasten) expect(k.breite, 'volle Breite').toBeGreaterThanOrEqual(gesamt - 1);

    const zeilen = await felder.nth(1).locator('.ui-strukturentwurf__wahl').evaluateAll((ls) => ls.map((l) => {
      const r = l.getBoundingClientRect();
      const text = [...l.childNodes].find((n) => n.nodeType === Node.TEXT_NODE)!;
      const bereich = document.createRange();
      bereich.selectNodeContents(text);
      const t = bereich.getBoundingClientRect();
      const ersteZeile = bereich.getClientRects()[0]!;
      // je Wort ein Bereich: über zwei Zeilen gebrochen hätte es zwei Rechtecke
      const gebrochen: string[] = [];
      const inhalt = text.textContent ?? '';
      for (const m of inhalt.matchAll(/\S+/g)) {
        const wort = document.createRange();
        wort.setStart(text, m.index);
        wort.setEnd(text, m.index + m[0].length);
        if (wort.getClientRects().length > 1) gebrochen.push(m[0]);
      }
      const k = l.querySelector('input')!.getBoundingClientRect();
      return { name: inhalt, oben: r.top, unten: r.bottom, hoehe: r.height, textOben: t.top, textUnten: t.bottom,
        gebrochen, kaestchenMitte: (k.top + k.bottom) / 2, ersteZeileMitte: (ersteZeile.top + ersteZeile.bottom) / 2 };
    }));
    expect(zeilen.length).toBeGreaterThan(5);
    for (const [i, z] of zeilen.entries()) {
      const wo = `„${z.name}“`;
      expect(z.gebrochen, `${wo}: kein Wort mitten getrennt`).toEqual([]);
      expect(z.hoehe, `${wo}: Ziel mindestens 24 px`).toBeGreaterThanOrEqual(24);
      expect(z.textOben, `${wo}: Text in der Zeile`).toBeGreaterThanOrEqual(z.oben - .5);
      expect(z.textUnten, `${wo}: Text in der Zeile`).toBeLessThanOrEqual(z.unten + .5);
      expect(Math.abs(z.kaestchenMitte - z.ersteZeileMitte), `${wo}: Kästchen an der ersten Zeile`).toBeLessThanOrEqual(2);
      const naechste = zeilen[i + 1];
      if (naechste) expect(naechste.oben, `${wo}: kein Überlappen`).toBeGreaterThanOrEqual(z.unten - .5);
    }
    // die Liste rollt weiter in ihrer Höhe, die oberste Zeile steht ganz darin
    const liste = await felder.nth(1).locator('fieldset').evaluate((f) => {
      const r = f.getBoundingClientRect();
      const erste = f.querySelector('.ui-strukturentwurf__wahl')!.getBoundingClientRect();
      const c = getComputedStyle(f);
      const rand = ['borderTopWidth', 'borderBottomWidth', 'paddingTop', 'paddingBottom']
        .reduce((s, k) => s + parseFloat(c[k as 'paddingTop']), 0);
      return { hoehe: r.height, max: parseFloat(c.maxBlockSize) + rand, oben: r.top, ersteOben: erste.top };
    });
    expect(liste.hoehe).toBeLessThanOrEqual(liste.max + .5);
    expect(liste.ersteOben).toBeGreaterThanOrEqual(liste.oben);
  });
}

// Gestaltung 2026-12-17 (Nutzer-Entscheide A–E): Kopf → Baum → Umbau-Leiste → zugeklappte Bereiche. Die
// Symbole sind EINE Zeile (bei 320 px, in der 460-px-Seitenleiste, bei 200 % Zoom, von rechts nach links), davor
// die beiden Hinzufügen-Knöpfe mit Wort (Nutzer 25.12.); Symbolknöpfe haben einen Namen und zeigen ihn bei Hover und Tastaturfokus.
async function leisteMessen(page: import('@playwright/test').Page) {
  return page.locator('.ui-strukturentwurf__aktionen').evaluate((leiste) => {
    const box = leiste.closest('.ui-strukturentwurf')!;
    const knoepfe = [...leiste.querySelectorAll('button')].map((b) => {
      const r = b.getBoundingClientRect();
      const wort = b.querySelector('.ui-strukturentwurf__wort')?.getBoundingClientRect();
      return { tat: b.dataset['tat'], oben: r.top, links: r.left, rechts: r.right, breite: r.width, hoehe: r.height,
        wort: wort ? wort.width : -1,
        passt: !wort || (wort.top >= r.top - .5 && wort.bottom <= r.bottom + .5 && wort.left >= r.left && wort.right <= r.right) };
    });
    const l = leiste.getBoundingClientRect();
    return { knoepfe, links: l.left, rechts: l.right, ueber: box.scrollWidth - box.clientWidth,
      seite: document.documentElement.scrollWidth - window.innerWidth };
  });
}

function einzeilig(m: Awaited<ReturnType<typeof leisteMessen>>) {
  expect(m.knoepfe.map((k) => k.tat)).toEqual(['kind', 'danach', 'hoch', 'runter', 'ein', 'aus', 'loeschen', 'rueckgaengig']);
  for (const k of m.knoepfe) {
    if (k.wort < 0) expect(Math.abs(k.oben - m.knoepfe[2]!.oben), `${k.tat}: in einer Zeile`).toBeLessThanOrEqual(1);
    else {
      expect(k.wort, `${k.tat}: das Wort ist zu sehen`).toBeGreaterThan(20);
      expect(k.passt, `${k.tat}: das Wort passt in den Knopf`).toBe(true);
    }
    expect(k.breite, `${k.tat}: mindestens 24 px breit`).toBeGreaterThanOrEqual(24);
    expect(k.hoehe, `${k.tat}: mindestens 24 px hoch`).toBeGreaterThanOrEqual(24);
    expect(k.links, `${k.tat}: in der Leiste`).toBeGreaterThanOrEqual(m.links - .5);
    expect(k.rechts, `${k.tat}: in der Leiste`).toBeLessThanOrEqual(m.rechts + .5);
  }
  expect(m.ueber, 'kein waagerechtes Scrollen im Modul').toBeLessThanOrEqual(1);
  expect(m.seite, 'kein waagerechtes Scrollen der Seite').toBeLessThanOrEqual(1);
}

async function entwurfIn(page: import('@playwright/test').Page, breite: number, rahmenlos: boolean, hoehe = 900) {
  await page.setViewportSize({ width: breite, height: hoehe });
  const w = await mount(page, { frameless: rahmenlos });
  w.enqueue(chatResponse({ content: 'Hier ist ein Entwurf zur Optik.', ui: { ui_bloecke: [entwurfBlock()] } }));
  await w.open();
  await page.locator('.chat-input').fill('Entwirf eine Gliederung zur Optik');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  await expect(page.locator('.chat-input')).toBeFocused();
  return w;
}

test('Gestaltung: Reihenfolge Kopf, Baum, Leiste, Bearbeiten, Vorgaben — beide ab Werk zugeklappt', async ({ page }) => {
  await entwurfIn(page, 460, true);
  const oben = (s: string) => page.locator(s).first().evaluate((e) => e.getBoundingClientRect().top);
  const folge = [await oben('.ui-strukturentwurf__kopf'), await oben('[role="tree"]'), await oben('.ui-strukturentwurf__aktionen'),
    await oben('.ui-strukturentwurf__bearbeiten'), await oben('.ui-strukturentwurf__vorgaben-box'),
    await oben('.ui-strukturentwurf__abschluss')];
  for (let i = 1; i < folge.length; i += 1) expect(folge[i]!).toBeGreaterThan(folge[i - 1]!);
  await expect(page.getByRole('textbox', { name: 'Titel', exact: true })).toBeHidden();
  await expect(page.getByRole('group', { name: 'Vorgaben für alle Knoten' })).toBeHidden();
  await expect(page.locator('.ui-strukturentwurf__bearbeiten > summary')).toHaveText('Knoten bearbeiten: Ausbreitung des Lichts');
  await expect(page.locator('.ui-strukturentwurf__vorgaben-box > summary')).toHaveText('Vorgaben für alle Knoten: keine');
  // einmal aufgeklappt bleibt Bearbeiten offen und folgt der Auswahl
  await aufklappen(page, BEARBEITEN);
  await page.getByRole('treeitem', { name: 'Reflexion' }).click();
  await expect(page.locator('.ui-strukturentwurf__bearbeiten > summary')).toHaveText('Knoten bearbeiten: Reflexion');
  await expect(page.getByRole('textbox', { name: 'Titel', exact: true })).toHaveValue('Reflexion');
});

for (const [name, breite, rahmenlos] of [['320', 320, false], ['460', 460, true], ['1100', 1100, true]] as const) {
  test(`Gestaltung: Umbau-Leiste (${name} px), Hinzufügen immer mit Wort`, async ({ page }) => {
    await entwurfIn(page, breite, rahmenlos);
    const m = await leisteMessen(page);
    einzeilig(m);
    for (const n of ['Unterknoten', 'Auf gleicher Ebene', 'Hoch', 'Runter', 'Einrücken', 'Ausrücken', 'Löschen', 'Rückgängig']) {
      await expect(page.getByRole('group', { name: /^Umbauen:/ }).getByRole('button', { name: n, exact: true })).toBeVisible();
    }
  });
}

test('Gestaltung: Umbau-Leiste einzeilig bei 200 % Zoom und von rechts nach links', async ({ browser }) => {
  const kontext = await browser.newContext({ viewport: { width: 640, height: 720 }, deviceScaleFactor: 2,
    baseURL: 'https://host.test' });
  const page = await kontext.newPage();
  try {
    await entwurfIn(page, 640, false, 720);
    einzeilig(await leisteMessen(page));
    await page.evaluate(() => { document.documentElement.dir = 'rtl'; });
    const m = await leisteMessen(page);
    einzeilig(m);
    // von rechts nach links: der erste Knopf steht rechts, Ein-/Ausrücken und Rückgängig gespiegelt
    expect(m.knoepfe[0]!.links).toBeGreaterThan(m.knoepfe[7]!.links);
    const gespiegelt = await page.locator('.ui-strukturentwurf__aktionen [data-tat="ein"] .bb-icon')
      .evaluate((s) => getComputedStyle(s).transform);
    expect(gespiegelt).toMatch(/^matrix\(-1/);
  } finally {
    await kontext.close();
  }
});

test('Gestaltung: Symbolknopf zeigt seinen Namen bei Tastaturfokus und Hover, im Modul, lesbar im dunklen Schema', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await entwurfIn(page, 320, false);
  await page.evaluate(() => { document.documentElement.style.colorScheme = 'dark'; });
  const hinweis = (tat: string) => page.locator(`.ui-strukturentwurf__aktionen [data-tat="${tat}"]`).evaluate((b) => {
    const c = getComputedStyle(b, '::after');
    const r = b.getBoundingClientRect();
    const box = b.closest('.ui-strukturentwurf')!.getBoundingClientRect();
    // die Lage des Hinweises aus seinem berechneten Versatz (absolut zum Knopf)
    const links = r.left + parseFloat(c.left);
    const breite = parseFloat(c.width) + parseFloat(c.paddingLeft) + parseFloat(c.paddingRight);
    return { inhalt: c.content, sichtbar: c.visibility === 'visible' && c.opacity === '1', farbe: c.color,
      flaeche: c.backgroundColor, links, rechts: links + breite, boxLinks: box.left, boxRechts: box.right };
  });
  expect((await hinweis('hoch')).sichtbar).toBe(false);
  // nur Tastatur: vom Baum mit Tab in die Leiste
  await page.getByRole('treeitem', { name: 'Ausbreitung des Lichts' }).focus();
  for (const tat of ['kind', 'danach', 'hoch']) {
    await page.keyboard.press('Tab');
    await expect(page.locator(`.ui-strukturentwurf__aktionen [data-tat="${tat}"]`)).toBeFocused();
  }
  const h = await hinweis('hoch');
  expect(h.inhalt).toBe('"Hoch"');
  expect(h.sichtbar).toBe(true);
  // lesbar: Kontrast Text zu Fläche mindestens 4,5:1
  const kanal = (v: number) => { const c = v / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; };
  const lum = (rgb: string) => { const [r, g, b] = rgb.match(/[\d.]+/g)!.map(Number); return .2126 * kanal(r!) + .7152 * kanal(g!) + .0722 * kanal(b!); };
  const [hell, dunkel] = [lum(h.farbe), lum(h.flaeche)].sort((a, b) => b - a);
  expect((hell! + .05) / (dunkel! + .05)).toBeGreaterThanOrEqual(4.5);
  // Esc blendet den Hinweis aus, das Chat-Fenster bleibt offen
  await page.keyboard.press('Escape');
  expect((await hinweis('hoch')).sichtbar).toBe(false);
  await expect(page.locator('.chat-input')).toBeVisible();
  // die Hinweise am Rand bleiben im Modul (kein Überstand, kein waagerechtes Scrollen)
  for (const tat of ['runter', 'rueckgaengig']) {
    await page.locator(`.ui-strukturentwurf__aktionen [data-tat="${tat}"]`).hover();
    const r = await hinweis(tat);
    expect(r.sichtbar, `${tat}: Hinweis bei Hover`).toBe(true);
    expect(r.links, `${tat}: im Modul`).toBeGreaterThanOrEqual(r.boxLinks - .5);
    expect(r.rechts, `${tat}: im Modul`).toBeLessThanOrEqual(r.boxRechts + .5);
  }
  const ueber = await page.locator('.ui-strukturentwurf').evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(ueber).toBeLessThanOrEqual(1);
});

test('Gestaltung: nur Tastatur — Unterknoten anlegen, benennen, zurück in den Baum, übernehmen', async ({ page }) => {
  const w = await entwurfIn(page, 460, true);
  await page.getByRole('treeitem', { name: 'Reflexion' }).focus();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Unterknoten', exact: true })).toBeFocused();
  await page.keyboard.press('Enter');
  const titel = page.getByRole('textbox', { name: 'Titel', exact: true });
  await expect(titel).toBeFocused();
  await expect(page.locator('.ui-strukturentwurf__bearbeiten')).toHaveAttribute('open', '');
  await page.keyboard.type('Spiegel');
  await expect(page.locator('.ui-strukturentwurf__bearbeiten > summary')).toHaveText('Knoten bearbeiten: Spiegel');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('treeitem', { name: 'Spiegel' })).toBeFocused();
  // F2 → Titel, Tab → Kurztitel (Reihenfolge der Felder)
  await page.keyboard.press('F2');
  await expect(titel).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('textbox', { name: 'Kurztitel' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('treeitem', { name: 'Spiegel' })).toBeFocused();
  await page.getByRole('button', { name: 'Übernehmen' }).focus();
  await page.keyboard.press('Enter');
  await w.waitForTurns(2);
  const daten = w.turnRequests()[1].ui_antwort.daten;
  expect(daten.collection[1].subcollections.map((k: { title: string }) => k.title)).toEqual(['Spiegel']);
});

// Review-Befunde 1–3 (WCAG 1.4.13): Esc blendet nur einen SICHTBAREN Hinweis aus — sonst geht es wie bisher
// an das Widget (schließt das Fenster). Ein Hover-Hinweis lässt sich auch ausblenden, wenn der Fokus woanders ist.
const fensterOffen = (page: import('@playwright/test').Page) => page.locator('.chat-input');

test('Review: Mausklick auf „Hoch“, Maus weg, Esc — das Widget schließt', async ({ page }) => {
  await entwurfIn(page, 320, false);
  await page.getByRole('button', { name: 'Hoch', exact: true }).click();
  await page.mouse.move(1, 1);
  await page.keyboard.press('Escape');
  await expect(fensterOffen(page)).toBeHidden();
});

test('Review: Hover-Hinweis bei Fokus im Eingabefeld — Esc blendet ihn aus, das zweite Esc schließt', async ({ page }) => {
  await entwurfIn(page, 320, false);
  const hoch = page.locator('.ui-strukturentwurf__aktionen [data-tat="hoch"]');
  await hoch.hover();
  const sichtbar = () => hoch.evaluate((b) => getComputedStyle(b, '::after').visibility === 'visible');
  expect(await sichtbar()).toBe(true);
  await expect(page.locator('.chat-input')).toBeFocused();
  await page.keyboard.press('Escape');
  expect(await sichtbar()).toBe(false);
  await expect(fensterOffen(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(fensterOffen(page)).toBeHidden();
});

// Nutzer 25.12.: „+“ für „Unterknoten“ und „Übernehmen“ für den Abschluss am Knoten gehalten
test('Knoten bearbeiten endet mit „Fertig“; der ganze Entwurf bleibt offen, ein Hindernis ist zu sehen', async ({ page }, info) => {
  const w = await entwurfIn(page, 460, true);
  const modul = page.locator('.ui-strukturentwurf');
  const titel = page.getByRole('textbox', { name: 'Titel', exact: true });
  await page.getByRole('treeitem', { name: 'Reflexion' }).click();
  for (const [i, name] of ['Zwei', 'Drei', 'Vier'].entries()) {
    await page.getByRole('button', { name: 'Unterknoten', exact: true }).click();
    await titel.fill(name);
    if (name === 'Vier') await modul.screenshot({ path: info.outputPath('bearbeiten.png') });
    await page.getByRole('button', { name: 'Fertig', exact: true }).click();
    const punkt = page.getByRole('treeitem', { name, exact: true });
    await expect(punkt).toBeFocused();
    await expect(punkt).toHaveAttribute('aria-level', String(i + 2));
    await expect(titel).toBeHidden();
  }
  await page.getByRole('button', { name: 'Unterknoten', exact: true }).click();
  const grund = modul.locator('.ui-strukturentwurf__umbau').getByText('Tiefer als vier Ebenen geht nicht.');
  await expect(grund).toBeVisible();
  await modul.screenshot({ path: info.outputPath('leiste.png') });
  await page.getByRole('button', { name: 'Auf gleicher Ebene' }).click();       // der Schritt allein löscht ihn
  await expect(grund).toHaveCount(0);
  expect(w.turnRequests()).toHaveLength(1);                     // nichts übernommen
  await expect(page.getByRole('button', { name: 'Ganzen Entwurf übernehmen' })).toBeVisible();
});

// Review 25.12.: der Hinweis der unteren Zeile lag auf den Hinzufügen-Knöpfen — ein Klick dort löschte den Knoten
test('Von „Löschen“ hinauf zu „Auf gleicher Ebene“: der Klick trifft den Knopf, nicht den Hinweis', async ({ page }) => {
  await entwurfIn(page, 460, true);
  const mitte = async (tat: string) => {
    const b = (await page.locator(`.ui-strukturentwurf__aktionen [data-tat="${tat}"]`).boundingBox())!;
    return [b.x + b.width / 2, b.y + b.height / 2] as const;
  };
  await page.locator('.ui-strukturentwurf__aktionen [data-tat="loeschen"]').scrollIntoViewIfNeeded();
  for (const [von, nach] of [['loeschen', 'danach'], ['rueckgaengig', 'danach'], ['hoch', 'kind'], ['ein', 'kind']] as const) {
    for (const steps of [1, 3, 5]) {
      await page.mouse.move(...await mitte(von));
      const ziel = await mitte(nach);
      await page.mouse.move(...ziel, { steps });
      const trifft = await page.locator('.ui-strukturentwurf__aktionen').evaluate((l, [x, y]) =>
        (l.getRootNode() as ShadowRoot).elementFromPoint(x!, y!)?.closest<HTMLElement>('[data-tat]')?.dataset['tat'], [...ziel]);
      expect(trifft, `${von} → ${nach}, ${steps} Schritte`).toBe(nach);
    }
  }
});

test('Große Schrift (200 %): die Wörter der Hinzufügen-Knöpfe bleiben im Knopf', async ({ page }) => {
  await entwurfIn(page, 320, false);
  await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  const m = await leisteMessen(page);
  expect(m.knoepfe.filter((k) => !k.passt)).toEqual([]);
});

test('Review: breiter Hinzufügen-Knopf (mit Wort, ohne Hinweis) — Esc geht an das Widget', async ({ page }) => {
  await entwurfIn(page, 1100, true);
  await page.getByRole('treeitem', { name: 'Ausbreitung des Lichts' }).focus();
  await page.keyboard.press('Tab');
  const kind = page.locator('.ui-strukturentwurf__aktionen [data-tat="kind"]');
  await expect(kind).toBeFocused();
  expect(await kind.evaluate((b) => getComputedStyle(b, '::after').content)).toBe('none');
  // kommt Esc unverändert bis zum Fenster (Blasenphase)? Geschluckt käme es nie an
  await page.evaluate(() => {
    const w = window as unknown as { __esc?: boolean };
    window.addEventListener('keydown', (e) => { if (e.key === 'Escape') w.__esc = !e.defaultPrevented; });
  });
  await page.keyboard.press('Escape');
  await expect.poll(() => page.evaluate(() => (window as unknown as { __esc?: boolean }).__esc)).toBe(true);
  await expect(kind).not.toHaveAttribute('data-still', '');
});

// Plan 2026-12-25 (EF-10): der Entwurf stellt den Baum dar wie der Sammlungsbaum — er rollt in sich, Titel und
// Zahl teilen sich eine Spalte neben dem Pfeil.
const LANG = {
  metadata: { title: 'Physik', generation: { boerdi: { quelle: 'wlo',
    knoten: Object.fromEntries(Array.from({ length: 20 }, (_, i) => [`k${i + 1}`, { inhalte_anzahl: 1204 }])) } } },
  collection: Array.from({ length: 20 }, (_, i) => ({ key: `k${i + 1}`,
    title: i === 1 ? 'Experimentieren im Physikunterricht der Oberstufe' : `Thema ${i + 1}` })),
};
const zeileSichtbar = (punkt: import('@playwright/test').Locator) => punkt.evaluate((li) => {
  const z = li.firstElementChild!.getBoundingClientRect();
  const b = li.closest('[role="tree"]')!.getBoundingClientRect();
  return z.top >= b.top - 1 && z.bottom <= b.bottom + 1;
});

for (const breite of [460, 320]) {
  test(`EF-10 (${breite} px): der Baum rollt in sich wie der Sammlungsbaum, nichts steht unter dem Pfeil`, async ({ page }) => {
    await page.setViewportSize({ width: breite, height: 900 });
    await entwurfZeigen(page, LANG);
    const baum = page.locator('.ui-strukturentwurf').getByRole('tree');
    await expect(baum.getByRole('treeitem')).toHaveCount(20);
    const m = await baum.evaluate((e) => ({ sicht: e.clientHeight, inhalt: e.scrollHeight, ueber: e.scrollWidth - e.clientWidth }));
    expect(m.sicht).toBeLessThanOrEqual(320);
    expect(m.inhalt).toBeGreaterThan(m.sicht);
    expect(m.ueber).toBeLessThanOrEqual(0);
    const links = await baum.locator('.ui-strukturentwurf__zeile').evaluateAll((zs) => zs.map((z) =>
      Math.min(...[...z.querySelectorAll('.ui-strukturentwurf__titel, .ui-strukturentwurf__neben')]
        .map((t) => t.getBoundingClientRect().left)) - z.querySelector('.ui-strukturentwurf__pfeil')!.getBoundingClientRect().right));
    expect(links.filter((l) => l < 0)).toEqual([]);
  });
}

test('EF-10: der gewählte Punkt bleibt im rollenden Baum sichtbar — Tasten, Leiste, neuer Punkt', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  await entwurfZeigen(page, LANG);
  const modul = page.locator('.ui-strukturentwurf');
  const punkt = (name: string) => modul.getByRole('treeitem', { name, exact: true });
  await punkt('Thema 1').focus();
  await page.keyboard.press('End');
  await expect(punkt('Thema 20')).toBeFocused();
  expect(await zeileSichtbar(punkt('Thema 20'))).toBe(true);
  await page.keyboard.press('Home');
  await expect(punkt('Thema 1')).toBeFocused();
  expect(await zeileSichtbar(punkt('Thema 1'))).toBe(true);
  // verschieben über die Leiste: der Fokus bleibt am Knopf, der Baum folgt dem Punkt
  for (let i = 0; i < 14; i += 1) await modul.locator('[data-tat="runter"]').click();
  await expect(punkt('Thema 1')).toHaveAttribute('aria-posinset', '15');
  expect(await zeileSichtbar(punkt('Thema 1'))).toBe(true);
  // neuer Punkt: der Fokus geht ins Titelfeld, der Baum zeigt ihn
  await punkt('Thema 1').focus();
  await page.keyboard.press('End');
  await modul.getByRole('button', { name: 'Auf gleicher Ebene' }).click();
  await expect(modul.getByRole('treeitem')).toHaveCount(21);
  expect(await zeileSichtbar(modul.getByRole('treeitem').nth(20))).toBe(true);
});

test('Review 25.12.: nach dem Wechsel per Taste rollt der Baum beim Tippen im Titelfeld nicht zurück', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  await entwurfZeigen(page, LANG);
  await expect(page.locator('.chat-input')).toBeFocused();
  const modul = page.locator('.ui-strukturentwurf');
  const baum = modul.getByRole('tree');
  await modul.getByRole('treeitem', { name: 'Thema 1', exact: true }).focus();
  await page.keyboard.press('End');
  await expect(modul.getByRole('treeitem', { name: 'Thema 20', exact: true })).toBeFocused();
  await page.keyboard.press('F2');
  await expect(page.getByRole('textbox', { name: 'Titel', exact: true })).toBeFocused();
  await baum.evaluate((e) => { e.scrollTop = 0; });
  await page.keyboard.type('Neu');
  await expect(modul.getByRole('treeitem', { name: 'Neu', exact: true })).toHaveCount(1);
  expect(await baum.evaluate((e) => e.scrollTop)).toBe(0);
});

test('Review 25.12.: „Alles auf-/zuklappen“ lässt den gewählten Knoten im Bild', async ({ page }) => {
  await page.setViewportSize({ width: 460, height: 900 });
  await entwurfZeigen(page, { ...LANG, collection: LANG.collection.map((k) => ({ ...k,
    subcollections: [1, 2, 3].map((n) => ({ key: `${k.key}-${n}`, title: `${k.title}, Teil ${n}` })) })) });
  await expect(page.locator('.chat-input')).toBeFocused();
  const modul = page.locator('.ui-strukturentwurf');
  const punkt = modul.getByRole('treeitem', { name: 'Thema 8', exact: true });
  await punkt.focus();
  await modul.getByRole('button', { name: 'Alles aufklappen' }).click();
  await expect(modul.getByRole('treeitem')).toHaveCount(80);
  expect(await zeileSichtbar(punkt)).toBe(true);
  await modul.getByRole('button', { name: 'Alles zuklappen' }).click();
  await expect(modul.getByRole('treeitem')).toHaveCount(20);
  expect(await zeileSichtbar(punkt)).toBe(true);
});

test('Review 25.12.: nach dem Löschen des letzten Knotens holt „Rückgängig“ ihn zurück', async ({ page }) => {
  await entwurfZeigen(page);
  await expect(page.locator('.chat-input')).toBeFocused();
  const modul = page.locator('.ui-strukturentwurf');
  for (const uebrig of [2, 1, 0]) {
    await modul.getByRole('button', { name: 'Löschen' }).click();
    await expect(modul.getByRole('treeitem')).toHaveCount(uebrig);
  }
  await expect(modul.getByRole('button', { name: 'Knoten hinzufügen' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(modul.getByRole('button', { name: 'Rückgängig' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(modul.getByRole('treeitem')).toHaveCount(1);
  await expect(modul.getByRole('button', { name: 'Rückgängig' })).toBeFocused();
});
