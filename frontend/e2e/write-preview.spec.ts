/**
 * Schreib-Abnahme (Plan 2026-08-11, S2/S3): der Kasten, der zeigt, WAS in WLO
 * geschrieben würde.
 *
 * Warum e2e und nicht nur Unit-Tests: Der ganze Zweck dieser Scheibe ist, dass
 * der Nutzer den Text des MCP-Servers **selbst sieht** statt der Nacherzählung
 * des Modells. Unit-Tests belegen, dass das Backend das richtige Feld füllt —
 * ob es beim Menschen ankommt, belegt nur die gerenderte Seite.
 */
import { expect, test } from '@playwright/test';

import { chatResponse } from './fixtures/backend-payloads';
import { mount } from './fixtures/harness';

/** Wortlaut des Servers (``previewReply``/``renderChangeSet``), gekürzt. */
const VORSCHAU = [
  'Bitte prüfen — bisher wurde nichts geändert:',
  'Legt die Sammlung „Bruchrechnung Klasse 6" an',
  'Titel: (leer) → „Bruchrechnung Klasse 6"',
  'Fach: „Mathematik" → „Mathematik, Physik"',
  '',
  'Soll ich das so ausführen? Wenn etwas nicht stimmt, sag mir, was anders sein soll.',
].join('\n');

/**
 * S1 (Plan 2026-11-20): der Bestätigungs-Chip ist eine Direkt-Aktion mit der Kennung der
 * Abnahme, zu der er gezeigt wurde — kein gewöhnlicher Text mehr. So baut ihn das Backend
 * (`domain/abnahme_chip.knopf`).
 */
const KENNUNG = 'Kennung-0123456x';
const CHIP = `__action__|Ja, so ausführen|abnahme_bestaetigen|{"id": "${KENNUNG}"}`;

/** Seit U1-b2 reist die Vorschau als Inhaltsrahmen-Block (Art `schreib_vorschau`). */
function vorschauUi() {
  return {
    ui_bloecke: [{
      block_id: 'b0000001', modul: 'ui_inhaltsrahmen', version: 1, art: 'anzeigen',
      daten: { titel: 'Änderung zur Abnahme', art: 'schreib_vorschau', markdown: VORSCHAU },
      text: VORSCHAU, status: 'nur_anzeige',
    }],
  };
}

test('die Vorschau erreicht den Nutzer wörtlich, nicht nacherzählt', async ({ page }) => {
  const w = await mount(page);
  w.enqueue(chatResponse({
    // Was das Modell sagt: EIN einordnender Satz — mehr soll es seit S4 nicht.
    content: 'Ich würde folgendes anlegen:',
    ui: vorschauUi(),
    quick_replies: [CHIP],
  }));
  await w.open();

  await page.locator('.chat-input').fill('Leg eine Sammlung Bruchrechnung Klasse 6 an');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);

  const kasten = page.locator('.inline-document');
  await expect(kasten).toHaveCount(1);
  await expect(kasten.locator('.inline-document__title')).toHaveText('Änderung zur Abnahme');

  // Der Kern: JEDE Änderungszeile steht da — nicht eine Auswahl, die ein
  // Zusammenfasser getroffen hat. Genau die Vollständigkeit war der Auftrag.
  await expect(kasten).toContainText('bisher wurde nichts geändert');
  await expect(kasten).toContainText('Titel: (leer) → „Bruchrechnung Klasse 6"');
  await expect(kasten).toContainText('Fach: „Mathematik" → „Mathematik, Physik"');

  // Die Frage hat zwei Ausgänge, und beide sind erreichbar: der Satz im Fuß
  // lädt zum Ändern ein, der Chip ist die kürzeste Zustimmung.
  await expect(kasten).toContainText('sag mir, was anders sein soll');
  // Auf dem Chip steht nur das Label — nie die rohe Aktion mit der Kennung.
  const chip = page.locator('.qr-btn', { hasText: 'Ja, so ausführen' });
  await expect(chip).toBeVisible();
  await expect(chip).not.toContainText('__action__');
  await expect(chip).not.toContainText(KENNUNG);

  // Und der Begleittext bleibt daneben stehen — der Kasten ERSETZT die Worte
  // des Bots nicht, er belegt sie (Nutzer-Entscheid 2026-08-11).
  await expect(page.locator('.msg-bubble').last()).toContainText('Ich würde folgendes anlegen:');
});

test('der Zustimmungs-Chip sendet die Aktion mit der Kennung seiner Vorschau', async ({ page }) => {
  // Die zweite Hälfte des Wegs (S1): Der Klick kommt als Direkt-Aktion mit der Kennung
  // der Abnahme an, unter der der Chip stand — der Server löst nur diese ein. Bis S1 ging
  // er als gewöhnlicher Text „Ja, so ausführen“ hinaus und galt jeder Vorschau, die im
  // Folgezug gerade offen war (auch einer neueren, die die Person nie sah).
  const w = await mount(page);
  w.enqueue(chatResponse({
    content: 'Ich würde folgendes anlegen:',
    ui: vorschauUi(),
    quick_replies: [CHIP],
  }));
  w.enqueue(chatResponse({ content: 'Die Sammlung ist angelegt.' }));
  await w.open();

  await page.locator('.chat-input').fill('Leg eine Sammlung an');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);

  await page.locator('.qr-btn', { hasText: 'Ja, so ausführen' }).click();
  await w.waitForTurns(2);

  const zug = w.turnRequests()[1];
  expect(zug.action).toBe('abnahme_bestaetigen');
  expect(zug.action_params).toEqual({ id: KENNUNG });
  // S1-Review 5: jeder Chip-Klick trägt das Merkmal; den einen, der bestätigt, erkennt der Server
  // an Aktion und Kennung
  expect(zug.environment['eingabe']).toBe('chip');
  // Die Nachricht ist das Label: es steht als Blase der Person im Verlauf — nicht die Aktion.
  expect(zug.message).toBe('Ja, so ausführen');
  await expect(page.locator('.user-bubble').last()).toHaveText('Ja, so ausführen');
  const blasen = page.locator('.msg-bubble');
  await expect(blasen.filter({ hasText: '__action__' })).toHaveCount(0);
  await expect(blasen.filter({ hasText: KENNUNG })).toHaveCount(0);
});

test('ein Text-Chip sagt dem Server, dass er per Klick kam — getippter Text nicht', async ({ page }) => {
  // S1-Review (Befund 5): „Ja, bitte“ per Klick ging als gewöhnlicher Text hinaus und löste auf dem
  // Server ein, was gerade offen war. Jetzt trägt der Zug `environment.eingabe: 'chip'`; der Server
  // nimmt solchen Text nie als Zustimmung. Dieselben Worte getippt bleiben der bewusste Weg.
  const w = await mount(page);
  w.enqueue(chatResponse({ content: 'Soll ich dir mehr zeigen?', quick_replies: ['Ja, bitte'] }));
  w.enqueue(chatResponse({ content: 'Hier ist mehr.' }));
  w.enqueue(chatResponse({ content: 'Gern.' }));
  await w.open();

  await page.locator('.chat-input').fill('Zeig mir etwas zu Brüchen');
  await page.locator('.btn-send').click();
  await w.waitForTurns(1);
  await page.locator('.qr-btn', { hasText: 'Ja, bitte' }).click();
  await w.waitForTurns(2);
  // CI-Kippler 2026-12-01: `waitForTurns` sieht den Zug, sobald er abgeschickt ist — das Widget hat
  // das Eingabefeld dann noch nicht gesperrt gezeichnet. Ein `fill` in diesem Frame ging verloren,
  // und „Senden“ blieb gesperrt. Erst die Antwort abwarten, wie ein Mensch.
  await expect(page.locator('.msg-bubble', { hasText: 'Hier ist mehr.' })).toBeVisible();
  await page.locator('.chat-input').fill('Ja, bitte');
  await expect(page.locator('.btn-send')).toBeEnabled();
  await page.locator('.btn-send').click();
  await w.waitForTurns(3);

  const [getippt, geklickt, wiederGetippt] = w.turnRequests();
  expect(geklickt.message).toBe('Ja, bitte');
  expect(geklickt.action).toBeUndefined();
  expect(geklickt.environment['eingabe']).toBe('chip');
  expect('eingabe' in getippt.environment).toBe(false);
  expect(wiederGetippt.message).toBe('Ja, bitte');
  expect('eingabe' in wiederGetippt.environment).toBe(false);
});
