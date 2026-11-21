/**
 * Review Studio, Befund 13 (Plan 2026-11-20): was Verschieben, Einfügen und Entfernen an den WEGEN
 * eines Ablaufs ändern.
 *
 * Ein Schritt ohne „weiter“ fällt zum folgenden durch. Wer einen Schritt verschiebt, ändert damit
 * still, wohin sein Nachbar führt — die Liste sah danach aus wie vorher, nur der Ablauf lief anders.
 * Hier wird die Schrittfolge vor und nach der Änderung verglichen (`ablauf-folge.ts`, also nach dem
 * Treiber) und genannt, bei welchen Schritten sich der durchfallende Weg geändert hat. Ein Schritt
 * mit ausdrücklichem „weiter“, mit Schnellantworten oder Regeln ändert sich nie: seine Ziele stehen
 * als Kennungen da. Rein, ohne Angular.
 */
import { type FolgeZeile, schrittFolge } from './ablauf-folge';
import { istObjekt, text } from './roh';

export interface DurchfallAenderung {
  /** Die Kennung des Schritts, dessen Weg sich geändert hat. */
  readonly id: string;
  /** Wohin er jetzt führt — `''` mit `neu` oder `endet`. */
  readonly ziel: string;
  /** Der folgende Schritt hat (noch) keine Kennung: ein eben angelegter. */
  readonly neu?: true;
  /** Es folgt kein Schritt mehr: der Lauf endet hier ohne Ende-Schritt. */
  readonly endet?: true;
}

/** Je Kennung das Ziel des durchfallenden Wegs — nur für Schritte, die durchfallen. Bei doppelten
 *  Kennungen zählt die erste (die Prüfung meldet sie). */
function durchfall(schritte: readonly unknown[]): Map<string, { ziel: string; letzter: boolean }> {
  const folge: FolgeZeile[] = schrittFolge({ schritte });
  const aus = new Map<string, { ziel: string; letzter: boolean }>();
  folge.forEach((zeile, nr) => {
    const roh = schritte[nr];
    // ein ausdrückliches „weiter“ (ein Text) ist kein Durchfallen — sein Ziel ändert kein Verschieben
    if (!zeile.id || aus.has(zeile.id) || (istObjekt(roh) && text(roh['weiter']) !== '')) return;
    const weiter = zeile.pfeile.find((p) => p.art === 'weiter');
    if (weiter) aus.set(zeile.id, { ziel: weiter.ziel, letzter: nr === folge.length - 1 });
  });
  return aus;
}

/**
 * Die Schritte (mit Kennung), die es vorher schon gab und deren durchfallender Weg jetzt woanders
 * hinführt — in der Reihenfolge der neuen Liste.
 */
export function durchfallAenderungen(
  vorher: readonly unknown[], nachher: readonly unknown[],
): DurchfallAenderung[] {
  const alt = durchfall(vorher);
  const aus: DurchfallAenderung[] = [];
  for (const [id, { ziel, letzter }] of durchfall(nachher)) {
    const davor = alt.get(id);
    if (!davor || (davor.ziel === ziel && davor.letzter === letzter)) continue;
    aus.push({ id, ziel, ...(ziel === '' ? (letzter ? { endet: true as const } : { neu: true as const }) : {}) });
  }
  return aus;
}
