/**
 * FS-2 (Plan 2026-11-20, F0): ein Klick auf einen Chip der Begrüßung, während noch ein Zug lädt, darf
 * nicht still verfallen.
 *
 * Die Lage vom Staging: ein Wiederkehrer ohne Verlauf (Sitzung im Speicher, noch nichts gefragt)
 * sieht die Begrüßung samt Tour-Chip sofort — dahinter läuft unsichtbar der Kontext-Ping
 * (`context_open_initial`, ohne Lade-Blase). Wer in dieser Zeit den Tour-Chip drückt, bekam nichts:
 * `startTour()` und `runSendMessage()` kehrten am `isLoading`-Tor still um. Was jsdom nicht kann:
 * die echte Reihenfolge Begrüßung → Ping unterwegs → Klick → Antwort des Pings.
 *
 * Drittes Review („Warteschlange vereinfacht“) — die Regel:
 *   A  vorgemerkt wird NUR, während der Kontext-Gruß lädt; gesendet nur, wenn er gelungen ist.
 *   B  Seiten-Ping und Tour-Tick laden wie ein Zug der Person: Chips gesperrt, Klick wirkungslos.
 *   C  nach einer ungefragten Antwort bleiben die Standard-Chips eine Schonfrist lang gesperrt.
 */
import { expect, type Page, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { type ChatRequest, HOST, mount } from './fixtures/harness';

const SITZUNG = 'bb-7c9e6679-7425-40de-944b-e07fc1f90ae7';
/** Sammlungsseite: `/components/collections?id=<uuid>` wäre gleichwertig — hier die Inhaltsseite,
 *  die der Detektor sicher erkennt (wie `guide.spec.ts`). */
const SEITE = `${HOST}/edu-sharing/components/render/9f8b1c2d-4e5f-6789-abcd-ef0123456789`;
const GRUSS = 'Du bist gerade in der Sammlung „Optik“.';

/** Den Kontext-Ping aufhalten, bis der Test ihn freigibt — nach dem Harness registriert, geht vor.
 *  `status` 500: der Ping scheitert dann. */
async function pingAufhalten(
  page: Page, status = 200,
): Promise<{ unterwegs: () => number; freigeben: () => void }> {
  let los: () => void = () => undefined;
  const tor = new Promise<void>((fertig) => { los = fertig; });
  let unterwegs = 0;
  await page.route('https://api.test/api/chat', async (route) => {
    const anfrage = route.request().postDataJSON() as ChatRequest;
    if (!String(anfrage.environment?.['page_event'] ?? '').startsWith('context_open')) {
      return route.fallback();
    }
    unterwegs += 1;
    await tor;
    if (status !== 200) return route.fulfill({ status, json: { detail: 'Serverfehler' } });
    return route.fulfill({ json: chatResponse({ content: GRUSS, ui: { pattern: 'CTX:collection' } }) });
  });
  return { unterwegs: () => unterwegs, freigeben: () => los() };
}

/** Den nächsten Zug der Person (Strom) aufhalten, bis der Test ihn freigibt — danach antwortet das
 *  Harness wie sonst (aus seiner Warteschlange). */
async function zugAufhalten(page: Page): Promise<{ unterwegs: () => number; freigeben: () => void }> {
  let los: () => void = () => undefined;
  const tor = new Promise<void>((fertig) => { los = fertig; });
  let unterwegs = 0;
  await page.route('https://api.test/api/chat/stream', async (route) => {
    unterwegs += 1;
    if (unterwegs === 1) await tor;
    return route.fallback();
  });
  return { unterwegs: () => unterwegs, freigeben: () => los() };
}

/** Die Live-Region der Shell, die ansagt, was mit dem vorgemerkten Chip geschah. */
const ansage = (page: Page) => page.locator('.chip-ansage');

test('der Tour-Chip, gedrückt während der Kontext-Ping lädt, startet die Tour danach', async ({ page }) => {
  const w = await mount(page, { url: SEITE, session: SITZUNG, history: [] });
  const ping = await pingAufhalten(page);
  w.enqueue(chatResponse({
    content: 'Wir starten oben auf der Seite.', tour: { active: true, step: 'intro', group: '' },
  }));
  await w.open();
  const chip = page.locator('.qr-btn', { hasText: 'Zeig mir die Seite' });
  await expect(chip).toBeVisible();
  await expect.poll(ping.unterwegs).toBe(1);          // der Ping ist unterwegs, die Begrüßung steht

  await chip.click();
  expect(w.turnRequests()).toEqual([]);               // noch nichts gesendet: ein Zug lädt
  // … aber sichtbar vorgemerkt, nicht still weg (auch vorgelesen: gedrückt, mit Erklärung)
  await expect(chip).toHaveAttribute('aria-pressed', 'true');
  await expect(chip).toHaveAttribute('title', /Vorgemerkt/);
  // F0-Review 4: die Erklärung als Beschreibung des Knopfs und als Ansage (Live-Region)
  await expect(chip).toHaveAccessibleDescription(/Vorgemerkt – wird gesendet, sobald der Chat bereit ist/);
  await expect(ansage(page)).toHaveText(/Vorgemerkt/);
  await expect(chip).not.toHaveAttribute('aria-disabled', 'true');   // hinter dem Gruß wählbar
  ping.freigeben();

  await w.waitForTurns(1);
  expect(w.turnRequests()[0].environment['tour_action']).toBe('start');
  await expect(page.getByText(GRUSS)).toBeVisible();   // erst die Antwort des Pings …
  await expect(page.locator('.msg-bubble').last()).toContainText('Wir starten oben auf der Seite.');
  expect(w.turnRequests()).toHaveLength(1);            // … dann genau ein Start
  await expect(chip).not.toHaveAttribute('aria-pressed', 'true');
  await expect(ansage(page)).toHaveText('Vorgemerkte Antwort gesendet');
});

test('ein gewöhnlicher Chip, gedrückt während der Kontext-Ping lädt, wird danach gesendet', async ({ page }) => {
  const w = await mount(page, { url: SEITE, session: SITZUNG, history: [] });
  const ping = await pingAufhalten(page);
  w.enqueue(chatResponse({ content: 'Ich finde Lernmaterial.' }));
  await w.open();
  const chip = page.locator('.qr-btn', { hasText: 'Was kannst du?' });
  await expect(chip).toBeVisible();
  await expect.poll(ping.unterwegs).toBe(1);

  await chip.click();
  ping.freigeben();

  await w.waitForTurns(1);
  expect(w.turnRequests()[0].message).toBe('Was kannst du?');
  await expect(page.locator('.msg-bubble').last()).toContainText('Ich finde Lernmaterial.');
  await expect(page.locator('.chat-input')).toBeEnabled();
  expect(w.turnRequests()).toHaveLength(1);            // einmal, nicht noch einmal nach der Antwort
});

test('scheitert der Kontext-Ping, wird der vorgemerkte Chip NICHT gesendet (Regel A)', async ({ page }) => {
  // HTTP 500: was auf dem Server geschah, ist unbekannt — der Chip verfällt, angesagt.
  const w = await mount(page, { url: SEITE, session: SITZUNG, history: [] });
  const ping = await pingAufhalten(page, 500);
  w.enqueue(chatResponse({ content: 'Gern.' }));
  await w.open();
  const chip = page.locator('.qr-btn', { hasText: 'Was kannst du?' });
  await expect.poll(ping.unterwegs).toBe(1);

  await chip.click();
  await expect(chip).toHaveAttribute('aria-pressed', 'true');
  ping.freigeben();

  await expect(ansage(page)).toHaveText('Vormerkung aufgehoben');
  await expect(chip).not.toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.chat-input')).toBeEnabled();
  await expect(page.getByText(GRUSS)).toHaveCount(0);
  // ein vorgemerkter Chip wäre jetzt abgegangen — der nächste Zug ist aber der getippte
  await page.locator('.chat-input').fill('Hallo');
  await page.locator('.chat-input').press('Enter');
  await w.waitForTurns(1);
  expect(w.turnRequests().map((r) => r.message)).toEqual(['Hallo']);
});

// ── F0-Review (Befund 1): im Zug der Person wird nichts vorgemerkt ───────────────────────────────

test('ein alter Chip, gedrückt während der eigene Zug lädt, wird NICHT gesendet (F0-Review 1)', async ({ page }) => {
  // Vorschau A zeigt „Ja, so ausführen“; die Person tippt eine Korrektur und drückt, während
  // Vorschau B rechnet, den alten Chip. Ginge er nach der Antwort ab, gälte er als Zustimmung zu
  // einer Vorschau, die sie nie sah.
  const w = await mount(page);
  w.enqueue(
    chatResponse({ content: 'Vorschau A: Sammlung „Optik“.', quick_replies: ['Ja, so ausführen'] }),
    chatResponse({ content: 'Vorschau B: Sammlung „Optik 7“.', quick_replies: ['Ja, so ausführen'] }),
    chatResponse({ content: 'Gern.' }),
  );
  await w.open();
  await page.locator('.chat-input').fill('Leg die Sammlung an');
  await page.locator('.chat-input').press('Enter');
  const chip = page.locator('.qr-btn', { hasText: 'Ja, so ausführen' }).first();
  await expect(chip).toBeVisible();
  await expect(page.locator('.chat-input')).toBeEnabled();

  const zug = await zugAufhalten(page);
  await page.locator('.chat-input').fill('Nein, nenn sie „Optik 7“');
  await page.locator('.chat-input').press('Enter');
  await expect.poll(zug.unterwegs).toBe(1);            // die Korrektur ist unterwegs, B steht aus

  // sichtbar und vorlesbar gesperrt — aber weiter in der Tab-Folge
  await expect(chip).toHaveAttribute('aria-disabled', 'true');
  await expect(chip).toHaveAccessibleDescription('Erst wieder wählbar, wenn die Antwort da ist');
  await chip.focus();
  await expect(chip).toBeFocused();
  await page.keyboard.press('Enter');                  // Tastatur …
  await chip.click({ force: true });                   // … und Maus: beide bleiben wirkungslos
  await expect(chip).not.toHaveAttribute('aria-pressed', 'true');
  zug.freigeben();

  await expect(page.locator('.msg-bubble').last()).toContainText('Vorschau B');
  await expect(page.locator('.chat-input')).toBeEnabled();
  await expect(chip).not.toHaveAttribute('aria-disabled', 'true');
  // ein vorgemerkter Chip wäre jetzt abgegangen — der nächste Zug ist aber der getippte
  await page.locator('.chat-input').fill('Danke');
  await page.locator('.chat-input').press('Enter');
  await w.waitForTurns(3);
  expect(w.turnRequests().map((r) => r.message))
    .toEqual(['Leg die Sammlung an', 'Nein, nenn sie „Optik 7“', 'Danke']);
});

test('ein zweiter Klick auf den vorgemerkten Chip hebt die Vormerkung auf (F0-Review 4)', async ({ page }) => {
  const w = await mount(page, { url: SEITE, session: SITZUNG, history: [] });
  const ping = await pingAufhalten(page);
  w.enqueue(chatResponse({ content: 'Gern.' }));
  await w.open();
  const chip = page.locator('.qr-btn', { hasText: 'Was kannst du?' });
  await expect.poll(ping.unterwegs).toBe(1);

  await chip.click();
  await expect(chip).toHaveAttribute('aria-pressed', 'true');
  await page.waitForTimeout(800);                      // kein Doppelklick mehr (Frist 700 ms)
  await chip.click();                                  // Umschalter: noch einmal hebt auf
  await expect(chip).not.toHaveAttribute('aria-pressed', 'true');
  await expect(ansage(page)).toHaveText('Vormerkung aufgehoben');
  ping.freigeben();

  await expect(page.getByText(GRUSS)).toBeVisible();
  await expect(page.locator('.chat-input')).toBeEnabled();
  await page.locator('.chat-input').fill('Hallo');
  await page.locator('.chat-input').press('Enter');
  await w.waitForTurns(1);
  expect(w.turnRequests().map((r) => r.message)).toEqual(['Hallo']);   // der Chip ging nie ab
});

// ── Drittes Review, Regel B: Seiten-Ping und Tour-Tick sind Züge wie die der Person ──────────────
// Die Umkehr gegenüber dem ersten und zweiten Review IST der Fix: vorher wurde ein Chip während
// des Pings vorgemerkt und nach einem stillen Ping gesendet bzw. kurz vor einer gezeigten Antwort
// verworfen. Jetzt wartet er gar nicht erst — egal, wie der Ping ausgeht.

/** Ein Ablauf, der auf den Seitenwechsel wartet — mit ihm pingt das Widget nach einer Navigation. */
const WARTET = {
  id: 'probe_ablauf', titel: 'Probe-Ablauf', nr: 1, von: 2, status: 'wartet_seite',
  lauf: 'a1b2', weg: { label: 'Zur Zielseite', url: '/ziel' }, teile: [],
};
const VORSCHAU = chatResponse({
  content: 'Vorschau: Sammlung „Optik“ anlegen?', quick_replies: ['Ja, so ausführen'],
  ui: { pattern: 'ablauf', ablauf: { ...WARTET, nr: 2, status: 'wartet_freigabe', weg: undefined } },
});
const STILL = chatResponse({ content: '', quick_replies: [] });

interface Tor { unterwegs: () => number; freigeben: () => void }

/** Einen unsichtbaren Zug (`POST /api/chat`) aufhalten, den `trifft` erkennt, und dann mit `antwort`
 *  beantworten — `null`: HTTP 500. Er taucht in `turnRequests()` des Harness nicht auf. */
async function zugImHintergrundAufhalten(
  page: Page, trifft: (anfrage: ChatRequest) => boolean, antwort: Record<string, unknown> | null,
): Promise<Tor> {
  let los: () => void = () => undefined;
  const tor = new Promise<void>((fertig) => { los = fertig; });
  let unterwegs = 0;
  await page.route('https://api.test/api/chat', async (route) => {
    if (!trifft(route.request().postDataJSON() as ChatRequest)) return route.fallback();
    unterwegs += 1;
    await tor;
    return antwort ? route.fulfill({ json: antwort })
      : route.fulfill({ status: 500, json: { detail: 'Serverfehler' } });
  });
  return { unterwegs: () => unterwegs, freigeben: () => los() };
}

/** Der Chip ist gesperrt — sichtbar, vorlesbar, weiter in der Tab-Folge — und Tastatur wie Maus
 *  bleiben wirkungslos: nichts wird vorgemerkt. */
async function gesperrtUndWirkungslos(page: Page, chip: ReturnType<Page['locator']>): Promise<void> {
  await expect(chip).toHaveAttribute('aria-disabled', 'true');
  await expect(chip).toHaveAccessibleDescription('Erst wieder wählbar, wenn die Antwort da ist');
  await chip.focus();
  await expect(chip).toBeFocused();
  await page.keyboard.press('Enter');
  await chip.click({ force: true });
  await expect(chip).not.toHaveAttribute('aria-pressed', 'true');
  await expect(ansage(page)).toHaveText('');           // nichts vorgemerkt, nichts anzusagen
}

/** Nach dem Zug: kein Chip ging ab — der nächste Zug ist der getippte. */
async function naechsterZugIstGetippt(page: Page, w: Awaited<ReturnType<typeof mount>>, bisher: string[]) {
  await expect(page.locator('.chat-input')).toBeEnabled();
  await page.waitForTimeout(300);                      // ein vorgemerkter Chip wäre jetzt abgegangen
  await expect(ansage(page)).toHaveText('');
  await page.locator('.chat-input').fill('Nein, lieber nicht');
  await page.locator('.chat-input').press('Enter');
  await w.waitForTurns(bisher.length + 1);
  expect(w.turnRequests().map((r) => r.message)).toEqual([...bisher, 'Nein, lieber nicht']);
}

/** Ein Zug, dessen Antwort einen Chip und einen wartenden Ablauf trägt; danach die Navigation, die
 *  den Seiten-Ping auslöst (URL-Wächter, 1,5 s). Zurück: der alte Chip und der aufgehaltene Ping. */
async function seitenPingUnterwegs(page: Page, pingAntwort: Record<string, unknown> | null) {
  const w = await mount(page, { url: `${HOST}/start` });
  w.enqueue(chatResponse({
    content: 'Schau dir zuerst die Zielseite an.', quick_replies: ['Ja, so ausführen'], ui: { ablauf: WARTET },
  }));
  await w.open();
  await page.locator('.chat-input').fill('Los');
  await page.locator('.chat-input').press('Enter');
  const chip = page.locator('.qr-btn', { hasText: 'Ja, so ausführen' }).first();
  await expect(chip).toBeVisible();
  await expect(page.locator('.chat-input')).toBeEnabled();

  const ping = await zugImHintergrundAufhalten(
    page, (anfrage) => anfrage.environment?.['page_event'] === 'ablauf_seite', pingAntwort);
  await page.evaluate(() => history.pushState({}, '', '/ziel'));
  await expect.poll(ping.unterwegs, { timeout: 15_000 }).toBe(1);
  return { w, chip, ping };
}

for (const [fall, pingAntwort] of [
  ['zeigt er eine Vorschau', VORSCHAU], ['bleibt er still', STILL], ['scheitert er (HTTP 500)', null],
] as const) {
  test(`ein Chip während des Seiten-Pings ist gesperrt und wird nie gesendet — ${fall} (Regel B)`, async ({ page }) => {
    // Die Ankunft führt den Ablauf weiter — bis zu einer Schreib-Vorschau mit offener Freigabe.
    // Ein alter „Ja, so ausführen“ darf ihr nicht gelten, und auch nach einem stillen oder
    // gescheiterten Ping geht nichts ab, was die Person während des Wartens drückte.
    const { w, chip, ping } = await seitenPingUnterwegs(page, pingAntwort);
    await gesperrtUndWirkungslos(page, chip);
    ping.freigeben();

    if (pingAntwort === VORSCHAU) {
      await expect(page.locator('.msg-bubble').last()).toContainText('Vorschau: Sammlung „Optik“ anlegen?');
    }
    await expect(chip).not.toHaveAttribute('aria-disabled', 'true');   // danach wieder wählbar
    await naechsterZugIstGetippt(page, w, ['Los']);
  });
}

/** Wiederkehrer mit laufender Tour: nach dem Neuladen öffnet sich das Widget selbst und schickt den
 *  Tour-Tick. Erst ohne Tour laden (das Harness stellt seine Routen), dann das Tour-Flag setzen, den
 *  Tick aufhalten und neu laden — so geht die Route des Tests vor. */
async function tourTickUnterwegs(page: Page, tickAntwort: Record<string, unknown> | null) {
  const w = await mount(page, { url: `${HOST}/start`, session: SITZUNG, history: [] });
  const tick = await zugImHintergrundAufhalten(
    page, (anfrage) => anfrage.environment?.['tour_action'] === 'tick', tickAntwort);
  await page.evaluate(() => localStorage.setItem('boerdi_tour_active', '1'));
  await page.reload();
  await expect(page.locator('.chat-input')).toBeVisible();   // offen ohne Klick: die Tour läuft
  // Ein Chip der Begrüßung — welcher, ist gleich (so früh steht noch die eingebaute Begrüßung da,
  // die Studio-Fassung kommt mit der Konfiguration nach).
  const chip = page.locator('.qr-btn').first();
  await expect(chip).toBeVisible();
  await expect.poll(tick.unterwegs).toBe(1);
  return { w, chip, tick };
}

for (const [fall, tickAntwort] of [
  ['zeigt er die nächste Station', chatResponse({
    content: 'Station 2: die Suche.', quick_replies: ['Weiter'], tour: { active: true, step: 's2', group: '' },
  })],
  ['bleibt er still', chatResponse({ content: '', quick_replies: [], tour: { active: true, step: 's1', group: '' } })],
  ['scheitert er (HTTP 500)', null],
] as const) {
  test(`ein Chip während des Tour-Ticks ist gesperrt und wird nie gesendet — ${fall} (Regel B)`, async ({ page }) => {
    const { w, chip, tick } = await tourTickUnterwegs(page, tickAntwort);
    await gesperrtUndWirkungslos(page, chip);
    tick.freigeben();

    if (tickAntwort?.['content']) {
      await expect(page.locator('.msg-bubble').last()).toContainText('Station 2: die Suche.');
    }
    await expect(chip).not.toHaveAttribute('aria-disabled', 'true');
    await naechsterZugIstGetippt(page, w, []);
  });
}

// ── Drittes Review, Regel C: die Schonfrist nach einer ungefragten Antwort ──────────────────────

test('ein Klick im Augenblick, in dem die Antwort des Seiten-Pings erscheint, wird nicht gesendet (Regel C)', async ({ page }) => {
  // Das Rennen aus dem dritten Review: das Laden ist zu Ende, die Vorschau steht gerade erst da —
  // und der Klick, der schon unterwegs war, landet auf „Ja, so ausführen“ (dem alten Chip oder dem
  // neuen, der unter den Zeiger rutschte). Niemand konnte die Vorschau lesen.
  const { w, ping } = await seitenPingUnterwegs(page, VORSCHAU);
  // Im Browser, ohne Rundlauf zum Test: klicken, sobald die Blase im DOM steht (vor dem nächsten Bild).
  await page.evaluate(() => {
    const wurzel = document.querySelector('boerdi-chat')!.shadowRoot!;
    const waechter = new MutationObserver(() => {
      if (!wurzel.textContent?.includes('Vorschau: Sammlung')) return;
      waechter.disconnect();
      const chips = [...wurzel.querySelectorAll<HTMLElement>('.qr-btn')]
        .filter((knopf) => knopf.textContent?.trim() === 'Ja, so ausführen');
      for (const knopf of chips) knopf.click();
      (window as unknown as { geklickt: number }).geklickt = chips.length;
    });
    waechter.observe(wurzel, { childList: true, subtree: true, characterData: true });
  });
  ping.freigeben();

  await expect(page.locator('.msg-bubble').last()).toContainText('Vorschau: Sammlung „Optik“ anlegen?');
  await expect.poll(() => page.evaluate(() => (window as unknown as { geklickt?: number }).geklickt)).toBe(2);
  const neuerChip = page.locator('.qr-btn', { hasText: 'Ja, so ausführen' }).last();
  await page.waitForTimeout(900);                      // die Schonfrist (600 ms) ist vorbei
  expect(w.turnRequests().map((r) => r.message)).toEqual(['Los']);   // nichts ging ab
  // … danach ist der Chip wieder wählbar und gilt dem, was jetzt zu lesen war
  await expect(neuerChip).not.toHaveAttribute('aria-disabled', 'true');
  w.enqueue(chatResponse({ content: 'Angelegt.' }));
  await neuerChip.click();
  await w.waitForTurns(2);
  expect(w.turnRequests().map((r) => r.message)).toEqual(['Los', 'Ja, so ausführen']);
});
