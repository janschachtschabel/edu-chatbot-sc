/**
 * Review Studio, Befund 15 (Plan 2026-11-20): die Listen-Operationen der Objektliste — rein, ohne
 * Angular. Die Komponente (`object-list.component.ts`) wählt, sagt an und meldet die Änderung;
 * WAS dabei aus der Liste wird, steht hier und ist ohne Formular prüfbar.
 *
 * Keine der Funktionen ändert ihre Eingabe: das Formular reicht den Wert als unveränderlich herein.
 */

/** Der Eintrag an `von` tauscht mit seinem Nachbarn (`delta` -1: nach oben, +1: nach unten). Über
 *  den Rand hinaus bleibt die Liste dieselbe. */
export function verschoben<T>(items: readonly T[], von: number, delta: -1 | 1): readonly T[] {
  const nach = von + delta;
  if (von < 0 || von >= items.length || nach < 0 || nach >= items.length) return items;
  const aus = [...items];
  [aus[von], aus[nach]] = [aus[nach], aus[von]];
  return aus;
}

/** `wert` steht danach an der Stelle `at`; was dort stand, rückt nach hinten. */
export function eingefuegt<T>(items: readonly T[], at: number, wert: T): readonly T[] {
  const aus = [...items];
  aus.splice(at, 0, wert);
  return aus;
}

/**
 * Wo ein neuer Eintrag hinkommt: hinter dem offenen (`hinterOffenem` — in den Schritten eines
 * Ablaufs trägt die Reihenfolge Bedeutung), sonst und ohne offenen Eintrag (`stelle` -1) ans Ende.
 */
export function einfuegeStelle(hinterOffenem: boolean, stelle: number, laenge: number): number {
  return hinterOffenem && stelle >= 0 ? stelle + 1 : laenge;
}
