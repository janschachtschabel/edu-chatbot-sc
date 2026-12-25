/**
 * Abnahme des kompakten Upload-Moduls (Plan 2026-12-24, §6) im gebauten Widget: Höhen je Zustand, kein
 * seitlicher Überlauf, Zielgrößen, Baumlinien, rechts-nach-links, dunkles Schema, erzwungene Farben,
 * Beschreibung der Rollenfelder und ein Durchlauf nur mit der Tastatur.
 *
 * Warum e2e: nur der echte Browser kennt Maße, Container-Abfragen und berechnete Farben. Die Obergrenzen
 * sind die Zielhöhen aus §6 plus 20 %: die CI (Linux) setzt andere Schriften, die Zeilen brechen anders um —
 * mit Verdana (so breit wie DejaVu Sans) gemessen bis 13 % über dem Ziel.
 */
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { expect, type Locator, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount, verlaufRuht } from './fixtures/harness';

const GRENZEN = {
  max_dateien: 500, max_tiefe: 8, max_mb_datei: 50, max_mb_ablage: 50,
  lokal_max_dateien: 10, lokal_max_mb_gesamt: 50, lokal_max_mb_datei: 50, lokal_aufbewahrung_h: 24,
};
const ANONYM = {
  vorauswahl: 'chat', chat: { geht: true, ueber_grenze: 'ueber_grenze_anmelden' },
  wlo: { geht: false, grund: 'nur_angemeldet' }, namen: { geht: true },
};
const ANGEMELDET = {
  vorauswahl: 'wlo', chat: { geht: true, ueber_grenze: 'ueber_grenze' }, wlo: { geht: true }, namen: { geht: true },
};
const CORS = { 'Access-Control-Allow-Origin': '*' };

const ANGELEGT: string[] = [];

/** „Physik 7“ mit Lehrplan und `mechanik` (4 Dateien); `gross`: dazu drei Ordner mit 21 weiteren. */
function ordner(gross = false): string {
  const wurzel = mkdtempSync(join(tmpdir(), 'uk6-'));
  ANGELEGT.push(wurzel);
  const physik = join(wurzel, 'Physik 7');
  const datei = (...teile: string[]) => {
    mkdirSync(join(physik, ...teile.slice(0, -1)), { recursive: true });
    writeFileSync(join(physik, ...teile), 'x'.repeat(2000));
  };
  datei('Lehrplan_Physik.pdf');
  datei('mechanik', 'hebel.pdf');
  datei('mechanik', 'kraft.docx');
  datei('mechanik', 'folien.pptx');
  if (gross) {
    for (const o of ['optik', 'waermelehre', 'elektrizitaet']) {
      for (let i = 1; i <= 7; i++) datei(o, i > 5 ? 'arbeitsblaetter' : '.', `${o}_arbeitsblatt_${i}_mit_langem_namen.pdf`);
    }
  }
  return physik;
}

const LOSE_DATEI = { name: 'Lehrplan_Physik.pdf', mimeType: 'application/pdf', buffer: Buffer.from('x'.repeat(2000)) };

/** Das Feld im Chat; `weiter()` lässt das hängende Hochladen (Chat bzw. jede Datei nach WLO) zu Ende gehen. */
async function feld(page: Page, orte: typeof ANONYM | typeof ANGEMELDET) {
  const w = await mount(page);
  let weiter: () => void = () => undefined;
  const tor = new Promise<void>((r) => { weiter = r; });
  await page.route('**/api/ui/dokumente', () => new Promise<void>(() => undefined));
  await page.route('**/api/ui/ablage/*', async (route) => {
    const schritt = new URL(route.request().url()).pathname.split('/').pop();
    if (schritt === 'datei') {
      const index = Number(/name="index"\r\n\r\n(\d+)/.exec(route.request().postDataBuffer()?.toString('latin1') ?? '')?.[1]);
      await tor;
      return route.fulfill({ json: { index, stand: 'stored', node_id: `n${index}`, link: null,
        ordner_verweigert: false, bereits: false }, headers: CORS });
    }
    if (schritt === 'abschluss') return route.fulfill({ json: { stand: 'stored', bereits: false }, headers: CORS });
    const json = route.request().postDataJSON() as {
      ordner: string; erschliessen: boolean; eintraege: { titel: string; art: string; groesse: number }[];
    };
    return route.fulfill({ json: { batch_token: 'tok-1234567890', layout: 'folder', ordner: json.ordner, gesamt: 1,
      erschliessen: json.erschliessen,
      eintraege: json.eintraege.map((e, index) => ({ index, ...e, name: `${e.titel}.${e.art}` })) }, headers: CORS });
  });
  w.enqueue(chatResponse({ content: 'Wähle deinen Ordner aus.', ui: { ui_bloecke: [{
    block_id: 'u1u2u3u4u5u6u7u8', modul: 'ui_upload', version: 1, art: 'abfragen', status: 'offen',
    daten: { zweck: 'bereitstellen', grenzen: GRENZEN, orte, erschliessen: true,
      schalter: { dokument_im_chat: true, ablage_in_wlo: orte === ANGEMELDET } },
    text: 'Hier würde ein Auswahlfeld für einen Ordner erscheinen.', antwort: null,
  }] } }), chatResponse({ content: 'Danke, ich sehe deine Dateien.' }));
  await w.open();
  await page.locator('.chat-input').fill('Ich habe Materialien');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  const modul = page.locator('boerdi-ui-upload');
  await modul.locator('input[webkitdirectory]').waitFor({ state: 'attached' });
  return { w, modul, weiter: () => weiter() };
}

/** Wie `feld`, der Verlauf rollt danach nicht mehr von selbst (`verlaufRuht`). */
async function feldRuhig(page: Page, orte: typeof ANONYM | typeof ANGEMELDET) {
  await page.clock.install();
  const f = await feld(page, orte);
  await verlaufRuht(page);
  return f;
}

async function waehle(modul: Locator, pfad: string) {
  await modul.locator('input[webkitdirectory]').setInputFiles(pfad);
  await expect(modul.getByRole('radio').first()).toBeVisible();
}

/**
 * Ziele unter 24 × 24 px (WCAG 2.5.8) — ohne die Textknöpfe im Satz („Erklären“, „Genauer“).
 */
function kleineZiele(modul: Locator): Promise<string[]> {
  return modul.evaluate((host) => {
    const wurzel = host.shadowRoot!;
    // Beim Kästchen und Radioknopf ist das Label das Ziel (beim Radioknopf deckt es die ganze Karte).
    const ziele = wurzel.querySelectorAll<HTMLElement>(
      'button:not(.u__mehr), select, summary, label.u__verwenden, label.u__haken, .u__ort, a');
    return [...ziele].filter((z) => z.checkVisibility()).flatMap((z) => {
      const r = z.getBoundingClientRect();
      if (r.height >= 24 && r.width >= 24) return [];
      const name = z.getAttribute('aria-label') ?? z.textContent?.trim().slice(0, 30) ?? z.className;
      return [`${z.tagName} „${name}“ ${Math.round(r.width)}×${Math.round(r.height)}`];
    });
  });
}

/** Kein seitlicher Überlauf, die Zielgrößen und — wenn genannt — die Obergrenze der Höhe (§6 + 20 %). */
async function abnahme(modul: Locator, zustand: string, ziel?: number) {
  const ueber = await modul.evaluate((host) => {
    const u = host.shadowRoot!.querySelector<HTMLElement>('.u')!;
    return u.scrollWidth - u.clientWidth;
  });
  expect(ueber, `${zustand}: seitlicher Überlauf`).toBeLessThanOrEqual(1);
  expect(await kleineZiele(modul), `${zustand}: Ziele unter 24 px`).toEqual([]);
  if (ziel === undefined) return;
  const hoehe = (await modul.boundingBox())!.height;
  expect(hoehe, `${zustand}: Höhe (Ziel ${ziel} px + 20 %)`).toBeLessThanOrEqual(ziel * 1.2);
}

/** Zielhöhen aus Plan §6; 1100 und 640 × 400 zeigen das Modul bei 315 px wie das Fenster 900 dort. */
const FENSTER = [
  { name: '460 px', width: 460, height: 1000, leer: 180, eine: 490, auswahl: 650, anonym: 630, gross: 660,
    laedt: 300, vorschau: 470, sendet: 410 },
  { name: '320 px', width: 320, height: 1000, leer: 255, eine: 675, auswahl: 920, anonym: 900, gross: 885,
    laedt: 395, vorschau: 640, sendet: 505 },
  { name: '1100 px', width: 1100, height: 1000, auswahl: 690, anonym: 655, gross: 680 },
  { name: '200 % Zoom (640 × 400)', width: 640, height: 400, auswahl: 690, anonym: 655, gross: 680 },
] as const satisfies readonly ({ name: string; width: number; height: number } & Partial<Record<
  'leer' | 'eine' | 'auswahl' | 'anonym' | 'gross' | 'laedt' | 'vorschau' | 'sendet', number>>)[];

type Fenster = { [k in 'leer' | 'eine' | 'auswahl' | 'anonym' | 'gross' | 'laedt' | 'vorschau' | 'sendet']?: number };

test.afterAll(() => { for (const d of ANGELEGT.splice(0)) rmSync(d, { recursive: true, force: true }); });

test.describe('ui_upload kompakt: Höhen, Breite, Zielgrößen (§6)', () => {
  for (const f of FENSTER) {
    const z: Fenster = f;

    test(`${f.name}, angemeldet: leer → eine Datei → Auswahl → Vorschau → Ablegen läuft`, async ({ page }) => {
      await page.setViewportSize({ width: f.width, height: f.height });
      const { modul } = await feld(page, ANGEMELDET);
      await abnahme(modul, 'leer', z.leer);

      await modul.locator('input[type=file]:not([webkitdirectory])').setInputFiles([LOSE_DATEI]);
      await expect(modul.getByRole('radio').first()).toBeVisible();
      await abnahme(modul, 'eine Datei', z.eine);
      await modul.getByRole('button', { name: 'Andere Auswahl' }).click();

      await waehle(modul, ordner());
      // UK-E3: eine kleine Auswahl steht ganz offen — vorher war eine Datei zu sehen
      await expect(modul.getByLabel(/^Rolle von /)).toHaveCount(4);
      await abnahme(modul, 'Auswahl angemeldet', z.auswahl);

      await modul.getByRole('button', { name: 'Zur Vorschau' }).click();
      const los = modul.getByRole('button', { name: 'In edu-sharing ablegen und erschließen' });
      await expect(los).toBeVisible();
      await abnahme(modul, 'Vorschau WLO', z.vorschau);
      // UK-E12: der volle Satz steht ohne Klick über dem Knopf, der ablegt
      const satz = modul.getByText('„In edu-sharing ablegen und erschließen“ legt', { exact: false });
      await expect(satz).toBeVisible();
      // beide Lagen in einem Zug gemessen: dazwischen kann der Verlauf rollen
      const knopf = await los.elementHandle();
      expect(await satz.evaluate((s, k) => s.getBoundingClientRect().bottom <= k!.getBoundingClientRect().top, knopf)).toBe(true);

      await los.click();
      await expect(modul.getByRole('button', { name: 'Nach dieser Datei anhalten' })).toBeVisible();
      await abnahme(modul, 'Ablegen läuft', z.sendet);
    });

    test(`${f.name}, ohne Anmeldung: Auswahl → „Dateien lesen“ läuft`, async ({ page }) => {
      await page.setViewportSize({ width: f.width, height: f.height });
      const { modul } = await feld(page, ANONYM);
      await waehle(modul, ordner());
      await abnahme(modul, 'Auswahl anonym', z.anonym);
      // §4: vor dem Senden sagt der kurze Satz ohne Klick, was wohin geht und wie lange
      await expect(modul.getByText('24 Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht', { exact: false }).first()).toBeVisible();
      await modul.getByRole('button', { name: 'Dateien lesen' }).click();
      await expect(modul.getByRole('button', { name: 'Nach dieser Datei anhalten' })).toBeVisible();
      await abnahme(modul, '„Dateien lesen“ läuft', z.laedt);
    });

    test(`${f.name}, großer Ordner: der Baum rollt in sich, Frage und Knöpfe bleiben nah`, async ({ page }) => {
      await page.setViewportSize({ width: f.width, height: f.height });
      const { modul } = await feld(page, ANGEMELDET);
      await waehle(modul, ordner(true));
      // UK-E3: über 8 Zeilen ist nur die Wurzel offen
      await expect(modul.getByRole('button', { name: 'mechanik', exact: true })).toHaveAttribute('aria-expanded', 'false');
      await abnahme(modul, 'großer Ordner', z.gross);
      for (const name of ['mechanik', 'optik', 'waermelehre']) {
        await modul.getByRole('button', { name, exact: true }).click();
      }
      const baum = await modul.evaluate((host) => {
        const b = host.shadowRoot!.querySelector<HTMLElement>('.u__baum')!;
        return { sicht: b.clientHeight, inhalt: b.scrollHeight };
      });
      expect(baum.inhalt).toBeGreaterThan(baum.sicht);
      expect(baum.sicht).toBeLessThanOrEqual(Math.min(320, f.height / 2) + 1);
      await abnahme(modul, 'großer Ordner, aufgeklappt');
    });
  }
});

/** Lage der Linien je Punkt einer Gruppe, waagerecht in Leserichtung (rtl: von rechts) — wie in
 *  `strukturentwurf.spec.ts`: Senkrechte unter dem Eltern-Pfeil, Ast von dort bis knapp vor den Inhalt
 *  das Zeichen des Ordners, bei der Datei gleich weit. */
async function linienPruefen(modul: Locator) {
  const lage = await modul.evaluate((host) => {
    const wurzel = host.shadowRoot!.querySelector('.u__baum')!;
    const rtl = getComputedStyle(wurzel).direction === 'rtl';
    const rand = wurzel.getBoundingClientRect();
    const x = (v: number) => (rtl ? rand.right - v : v - rand.left);
    const px = (v: string) => parseFloat(v) || 0;
    const pseudo = (el: Element, art: '::before' | '::after') => {
      const c = getComputedStyle(el, art);
      const links = el.getBoundingClientRect().left + px(c.left);
      const rechts = links + px(c.borderLeftWidth) + px(c.width) + px(c.borderRightWidth);
      return { von: Math.min(x(links), x(rechts)), bis: Math.max(x(links), x(rechts)) };
    };
    return [...wurzel.querySelectorAll<HTMLElement>('.u__gruppe > .u__knoten')].map((li) => {
      const eltern = li.parentElement!.closest('.u__knoten')!;
      const ep = eltern.querySelector(':scope > .u__zeile .u__pfeil')!.getBoundingClientRect();
      const zeile = li.querySelector(':scope > .u__zeile')!;
      const pfad = zeile.querySelector('.u__pfeil path');
      // bei der Datei der Name: auch von rechts nach links beginnt die Zeile mit ihm, dann kommt die Größe
      const ziel = (pfad ?? zeile.querySelector('.u__name')!).getBoundingClientRect();
      const senk = pseudo(li, '::before');
      const ast = pseudo(li, '::after');
      const spitze = pseudo(zeile, '::before');
      return {
        name: zeile.querySelector('.u__name')!.textContent!, ordner: !!pfad,
        elternPfeil: (x(ep.left) + x(ep.right)) / 2, senkrecht: (senk.von + senk.bis) / 2,
        astVon: ast.von, astBis: ast.bis, spitzeVon: spitze.von, spitzeBis: spitze.bis,
        inhalt: rtl ? x(ziel.right) : x(ziel.left),
      };
    });
  });
  expect(lage.some((l) => l.ordner) && lage.some((l) => !l.ordner)).toBe(true);
  for (const l of lage) {
    const wo = `Punkt „${l.name}“`;
    expect(Math.abs(l.senkrecht - l.elternPfeil), `${wo}: Senkrechte unter dem Eltern-Pfeil`).toBeLessThanOrEqual(1);
    expect(Math.abs(l.astVon - l.senkrecht), `${wo}: Ast beginnt an der Senkrechten`).toBeLessThanOrEqual(1);
    expect(l.astBis, `${wo}: Ast läuft in die Spitze`).toBeGreaterThan(l.spitzeVon);
    expect(l.astBis, `${wo}: Ast ragt nicht über die Spitze`).toBeLessThanOrEqual(l.spitzeBis + .5);
    expect(l.inhalt - l.spitzeBis, `${wo}: Spitze vor dem Inhalt`).toBeGreaterThanOrEqual(0);
    if (l.ordner) expect(l.inhalt - l.spitzeBis, `${wo}: Spitze knapp vor dem Zeichen`).toBeLessThanOrEqual(3);
    expect(Math.abs((l.spitzeBis - l.senkrecht) - (lage[0]!.spitzeBis - lage[0]!.senkrecht)), `${wo}: gleich lang`).toBeLessThanOrEqual(1);
  }
}

/** Kontrast zweier CSS-Farben (auch `color(srgb …)` aus `color-mix`): über eine Zeichenfläche in sRGB. */
function kontrast(element: Locator): Promise<number> {
  return element.evaluate((karte) => {
    const flaeche = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
    const lum = (farbe: string) => {
      flaeche.clearRect(0, 0, 1, 1);
      flaeche.fillStyle = farbe;
      flaeche.fillRect(0, 0, 1, 1);
      const [r, g, b] = [...flaeche.getImageData(0, 0, 1, 1).data].map((v) => {
        const c = v / 255;
        return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
      });
      return .2126 * r! + .7152 * g! + .0722 * b!;
    };
    const zeile = karte.querySelector('.u__erklaer')!;
    const [hell, dunkel] = [lum(getComputedStyle(zeile).color), lum(getComputedStyle(karte).backgroundColor)]
      .sort((a, b) => b - a);
    return (hell! + .05) / (dunkel! + .05);
  });
}

test.describe('ui_upload kompakt: Gestalt und Bedienung (§6)', () => {
  for (const richtung of ['ltr', 'rtl'] as const) {
    test(`Baumlinien und Breite bei 320 px (${richtung})`, async ({ page }) => {
      await page.setViewportSize({ width: 320, height: 1000 });
      const { modul } = await feld(page, ANGEMELDET);
      if (richtung === 'rtl') await page.evaluate(() => { document.documentElement.dir = 'rtl'; });
      await waehle(modul, ordner());
      await linienPruefen(modul);
      await abnahme(modul, `Auswahl ${richtung}`);
    });
  }

  for (const schema of ['light', 'dark'] as const) {
    test(`die kurze Zeile auf der gewählten Karte ist lesbar (${schema})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: schema });
      const { modul } = await feld(page, ANGEMELDET);
      await page.evaluate((s) => { document.documentElement.style.colorScheme = s; }, schema);
      await waehle(modul, ordner());
      expect(await kontrast(modul.locator('.u__ort--an'))).toBeGreaterThanOrEqual(4.5);
    });
  }

  test('erzwungene Farben: gewählte Karte, Ränder und Linien bleiben unterscheidbar', async ({ page }) => {
    await page.emulateMedia({ forcedColors: 'active', colorScheme: 'dark' });
    const { modul } = await feld(page, ANGEMELDET);
    await waehle(modul, ordner());
    const stil = await modul.evaluate((host) => {
      const q = (s: string) => host.shadowRoot!.querySelector(s)!;
      const karte = (s: string) => {
        const c = getComputedStyle(q(s));
        return { breite: c.borderTopWidth, rand: c.borderTopColor, flaeche: c.backgroundColor };
      };
      const linie = getComputedStyle(q('.u__gruppe > .u__knoten'), '::before');
      return { an: karte('.u__ort--an'), andere: karte('.u__ort:not(.u__ort--an)'),
        linie: linie.borderInlineStartColor, text: getComputedStyle(q('.u')).color };
    });
    // die Wahl trägt nicht allein die Farbe: Umrandung doppelt so breit, dazu der Radiokreis
    expect(stil.an.breite).toBe('2px');
    expect(stil.andere.breite).toBe('1px');
    for (const k of [stil.an, stil.andere]) {
      expect(k.rand).not.toBe(k.flaeche);
      expect(k.rand).not.toBe('rgba(0, 0, 0, 0)');
    }
    expect(stil.linie).toBe(stil.text);
    await expect(modul.getByRole('radio', { name: /^Lesen und erschließen/ })).toBeChecked();
  });

  for (const [width, height] of [[1280, 720], [460, 480]] as const) {
    test(`Fehler vor dem Ablegen: die Fehlerzeile steht im Bild (${width} × ${height})`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      const { modul } = await feldRuhig(page, ANGEMELDET);
      await page.route('**/api/ui/ablage/vorbereiten', (route) => route.fulfill({
        status: 503, json: { detail: 'nicht_erreichbar' }, headers: CORS }));
      await waehle(modul, ordner());
      await modul.getByRole('button', { name: 'Zur Vorschau' }).click();
      const fehler = modul.locator('.u__fehler');
      await expect(fehler).toBeFocused();
      // zählt auch, was der rollende Chat-Bereich abschneidet
      await expect(fehler).toBeInViewport({ ratio: 1, timeout: 1000 });
    });
  }

  // Jede Datei zeichnet neu, der Fokus liegt auf der Zustandszeile: wer hochgerollt hat und liest, bleibt dort
  for (const weg of ['Ablegen', 'Dateien lesen'] as const) {
    test(`${weg} läuft, die Person rollt weg: die nächste Datei holt den Chat nicht zurück`, async ({ page }) => {
      await page.setViewportSize({ width: 460, height: 480 });
      const { modul } = await feldRuhig(page, weg === 'Ablegen' ? ANGEMELDET : ANONYM);
      const wartend: (() => void)[] = [];
      await page.route(weg === 'Ablegen' ? '**/api/ui/ablage/datei' : '**/api/ui/dokumente', async (route) => {
        await new Promise<void>((r) => { wartend.push(r); });
        return route.fulfill({ headers: CORS, json: weg === 'Ablegen'
          ? { index: wartend.length - 1, stand: 'stored', node_id: 'n', link: null, ordner_verweigert: false, bereits: false }
          : { upload_id: `11111111-2222-4333-8444-55555555555${wartend.length}`, name: 'x.pdf', format: 'pdf', rolle: 'inhalt',
            befund: { seiten: 1, woerter: 100, abschnitte: 2, gliederung_art: 'teile', warnungen: [] }, ueberschriften_vorschau: [] } });
      });
      await waehle(modul, ordner());
      if (weg === 'Ablegen') await modul.getByRole('button', { name: 'Zur Vorschau' }).click();
      await modul.getByRole('button', { name: weg === 'Ablegen' ? 'In edu-sharing ablegen und erschließen' : 'Dateien lesen' }).click();
      await expect.poll(() => wartend.length).toBe(1);
      const zeile = modul.locator(`[data-fokus="${weg === 'Ablegen' ? 's:ablage' : 's:chat'}"]`);
      await expect(zeile).toBeFocused();
      const rollstand = (auf?: number) => modul.evaluate((host, y) => {
        const liste = host.closest<HTMLElement>('.messages-area')!;
        if (y !== undefined) liste.scrollTop = y;
        return liste.scrollTop;
      }, auf);
      await rollstand(0);
      await expect(zeile).not.toBeInViewport();
      wartend[0]!();
      await expect.poll(() => wartend.length).toBe(2);
      await expect(zeile).toContainText(/2 von \d/);
      expect(await rollstand()).toBe(0);
    });
  }

  for (const width of [460, 400]) test(`Rolle im gerollten Baum ändern: Chat-Liste und Zeile bleiben stehen (${width} px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 480 });
    const { modul } = await feldRuhig(page, ANGEMELDET);
    await waehle(modul, ordner(true));
    for (const name of ['optik', 'waermelehre']) await modul.getByRole('button', { name, exact: true }).click();
    const feldNr = modul.getByLabel('Rolle von optik_arbeitsblatt_4_mit_langem_namen.pdf');
    // wie im Alltag: der untere Teil des Baums liegt unter dem Bildrand, die Zeile steht nur halb im Bild —
    // so rollte schon ein `focus()` ohne `preventScroll`
    await feldNr.evaluate((select) => {
      const baum = select.closest<HTMLElement>('.u__baum')!;
      baum.scrollTop += select.getBoundingClientRect().top - baum.getBoundingClientRect().top - baum.clientHeight / 4;
      const liste = (select.getRootNode() as ShadowRoot).host.closest<HTMLElement>('.messages-area')!;
      (select as HTMLSelectElement).focus();
      const r = select.getBoundingClientRect();
      liste.scrollTop += r.top + r.height / 2 - liste.getBoundingClientRect().bottom;
    });
    // Die Zahlen im Kopf werden mit „1 nicht verwendet“ länger und brechen je nach Breite und Schrift um (immer bei 400 px):
    // die eine Textzeile darf der Baum tiefer rücken, darum zählt die Lage ohne die Höhe des Kopfs
    const lage = () => feldNr.evaluate((select) => ({
      chat: Math.round((select.getRootNode() as ShadowRoot).host.closest('.messages-area')!.scrollTop),
      baum: Math.round(select.closest('.u__baum')!.scrollTop),
      zeile: Math.round(select.getBoundingClientRect().top
        - (select.getRootNode() as ShadowRoot).querySelector('.u__kopf')!.getBoundingClientRect().height),
      fokus: (select.getRootNode() as ShadowRoot).activeElement === select,
    }));
    const vorher = await lage();
    expect(vorher.baum).toBeGreaterThan(0);
    expect(vorher.fokus).toBe(true);
    await feldNr.selectOption('ignorieren');
    await expect(feldNr).toHaveValue('ignorieren');
    expect(await lage()).toEqual(vorher);
  });

  test('das Rollenfeld nennt die Legende, auch wenn sie zugeklappt ist', async ({ page }) => {
    const { modul } = await feld(page, ANONYM);
    await waehle(modul, ordner());
    await expect(modul.getByRole('button', { name: 'Erklären' })).toHaveAttribute('aria-expanded', 'false');
    await expect(modul.locator('#u-legende')).toBeHidden();
    await expect(modul.getByLabel('Rolle von Lehrplan_Physik.pdf'))
      .toHaveAccessibleDescription(/^Gliederung: liefert die Struktur/);
    // UK-E5: erst das Merkmal der Datei, dann die Legende
    await expect(modul.getByLabel('Rolle von folien.pptx'))
      .toHaveAccessibleDescription(/^nur der Name Gliederung: liefert die Struktur/);
  });

  test('nur mit der Tastatur: wählen, Ordner aus und ein, „Erklären“, „Genauer“, Vorschau, ablegen, weiter', async ({ page }) => {
    const { w, modul, weiter } = await feld(page, ANGEMELDET);
    /** Tabt, bis `ziel` den Fokus hat — so ist es ohne Maus erreichbar. */
    const tabBis = async (ziel: Locator) => {
      for (let i = 0; i < 30; i++) {
        if (await ziel.evaluate((e) => (e.getRootNode() as ShadowRoot).activeElement === e)) return;
        await page.keyboard.press('Tab');
      }
      await expect(ziel).toBeFocused();
    };
    /** Der Fokus liegt im Modul, nie auf `body`. */
    const imModul = () => expect.poll(() => modul.evaluate((host) => !!host.shadowRoot!.activeElement)).toBe(true);

    await modul.getByRole('button', { name: 'Ordner wählen' }).focus();
    const dialog = page.waitForEvent('filechooser');
    await page.keyboard.press('Enter');
    await (await dialog).setFiles(ordner());
    await expect(modul.getByText('2 Ordner, 4 Dateien').first()).toBeVisible();
    await imModul();

    const kaestchen = modul.getByRole('checkbox', { name: 'Dateien in mechanik verwenden' });
    await tabBis(kaestchen);
    await page.keyboard.press('Space');
    await expect(kaestchen).not.toBeChecked();
    await expect(kaestchen).toBeFocused();
    await page.keyboard.press('Space');
    await expect(kaestchen).toBeChecked();

    for (const name of ['Erklären', 'Genauer: was mit den Dateien geschieht']) {
      const knopf = modul.getByRole('button', { name });
      await tabBis(knopf);
      await page.keyboard.press('Enter');
      await expect(knopf).toHaveAttribute('aria-expanded', 'true');
      await expect(knopf).toBeFocused();
    }

    await tabBis(modul.getByRole('button', { name: 'Zur Vorschau' }));
    await page.keyboard.press('Enter');
    const los = modul.getByRole('button', { name: 'In edu-sharing ablegen und erschließen' });
    await expect(los).toBeVisible();
    await imModul();
    await tabBis(los);
    await page.keyboard.press('Enter');
    await expect(modul.getByRole('button', { name: 'Nach dieser Datei anhalten' })).toBeVisible();
    await imModul();
    weiter();
    const fertig = modul.getByRole('button', { name: 'Im Chat weitermachen' });
    await expect(fertig).toBeEnabled();
    await imModul();
    await tabBis(fertig);
    await page.keyboard.press('Enter');
    await w.waitForTurns(2);
  });
});
