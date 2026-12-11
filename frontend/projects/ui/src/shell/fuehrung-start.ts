/**
 * Der Start der Führung über die Webseite (Tour-Rückbau, Plan 2026-12-11) — eine Quelle für den
 * Eulen-Kopf (`ChatShellComponent.startFuehrung`) und den eingebauten Rückfall-Chip der festen
 * Startnachricht (`welcome-message.ts`, wenn `/guide-mode` scheitert). Eigenes Modul, damit die
 * Startnachricht nicht die Shell importieren muss (die über `lifecycle.ts` wiederum sie).
 */
import { buildActionQuickReply } from '../chips/action-qr';

/** Die Kennung des Ablaufs „Führung über die Webseite“. Dieselbe Kennung nutzt der Altpfad des
 *  Backends, der alte Tour-Chips in Ablauf-Chips umschreibt (`domain/startchips.py`, `FUEHRUNG`;
 *  Seed `06-ablaeufe/fuehrung.yaml`). */
export const FUEHRUNG_ABLAUF = 'fuehrung';

/** Die Direktaktion, die die Führung startet — `chip: true` wie ein Startchip der Begrüßung
 *  (`startchips.chip_zeichenkette`): der Server startet per Chip jeden per Knopf startbaren
 *  Ablauf, sonst antwortet sein gewöhnlicher Start ehrlich (etwa „Anmeldung fehlt“). */
export function fuehrungsStartChip(label: string): string {
  return buildActionQuickReply(label, 'ablauf_starten', { ablauf: FUEHRUNG_ABLAUF, chip: true });
}
