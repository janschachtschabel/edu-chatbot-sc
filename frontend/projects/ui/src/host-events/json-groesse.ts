/**
 * Größe eines Strukturentwurfs, wie das Backend sie misst (TV-8, Review 2, MINOR 5).
 *
 * `api/ui_strukturentwurf._groesse` und `domain/ui_bloecke.daten_bytes` zählen die UTF-8-Bytes von
 * `json.dumps(…, ensure_ascii=False)` — mit den Trennern `", "` und `": "` (je ein Byte mehr als
 * `JSON.stringify`). Ohne Angular; das Modul (Hinweis) und die Brücke (nicht senden, Frist) nutzen es.
 */

/** Deckel je Teil der Anfrage und je Block (`ui_bloecke.DATEN_DECKEL_BYTES_JE_MODUL`). */
export const STRUKTUR_HOECHSTENS_BYTES = 1_000_000;

/** Frist für `/vorschlag` und `/redaktion`: 20 s, dazu 10 s je angefangene 250 kB, höchstens 60 s. */
export function strukturFristMs(bytes: number): number {
  return Math.min(60_000, 20_000 + 10_000 * Math.ceil(Math.max(0, bytes) / 250_000));
}

/** Die Bytes wie `len(json.dumps(wert, ensure_ascii=False).encode())` in Python. */
export function jsonBytes(wert: unknown): number {
  const text = JSON.stringify(wert) ?? '';
  return new TextEncoder().encode(text).length + trenner(wert);
}

const mitWert = (w: unknown): boolean => w !== undefined && typeof w !== 'function' && typeof w !== 'symbol';

/** Je Trenner zwischen Elementen und je Doppelpunkt ein Leerzeichen mehr als bei `JSON.stringify`. */
function trenner(wert: unknown): number {
  if (Array.isArray(wert)) return Math.max(0, wert.length - 1) + wert.reduce((n: number, w) => n + trenner(w), 0);
  if (!wert || typeof wert !== 'object') return 0;
  const eintraege = Object.values(wert as Record<string, unknown>).filter(mitWert);
  return eintraege.length + Math.max(0, eintraege.length - 1) + eintraege.reduce((n: number, w) => n + trenner(w), 0);
}
