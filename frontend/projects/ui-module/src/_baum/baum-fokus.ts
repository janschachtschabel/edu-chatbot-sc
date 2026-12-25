/**
 * Gemeinsamer Baum-Kern (Plan 2026-12-24, UE-B): der Fokus in einem Baum, der in sich rollt — ohne Angular,
 * für Bestand (`ui-themenbaum`), Entwurf (`ui-strukturentwurf`) und Abgleich (`ui-strukturabgleich`).
 *
 * `focus()` allein rollte den ganzen Eintrag samt offenem Zweig ins Bild, im Baum und im Chat. Darum setzt
 * hier der Fokus ohne Rollen, und danach rückt nur die Zeile des Eintrags so weit ins Bild wie nötig.
 */

/** Nur der Baum rollt, bis die Zeile des Eintrags darin zu sehen ist; der Chat bleibt stehen. */
export function rolleImBaum(eintrag: HTMLElement): void {
  const zeile = eintrag.firstElementChild;
  const baum = eintrag.closest('[role="tree"]');
  if (!zeile || !baum) return;
  const [z, b] = [zeile.getBoundingClientRect(), baum.getBoundingClientRect()];
  if (z.top < b.top) baum.scrollTop -= b.top - z.top;
  else if (z.bottom > b.bottom) baum.scrollTop += z.bottom - b.bottom;
}

/** Den Eintrag fokussieren. `ruhig` (nach dem Nachladen, ohne Zutun der Person): nur der Baum rollt, der
 *  Chat bleibt stehen. */
export function fokussiereEintrag(eintrag: HTMLElement, ruhig = false): void {
  eintrag.focus({ preventScroll: true });
  if (ruhig) rolleImBaum(eintrag);
  else eintrag.firstElementChild?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
}
