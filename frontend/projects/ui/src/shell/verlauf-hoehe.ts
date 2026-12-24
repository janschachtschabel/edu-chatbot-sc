/**
 * Hält die sichtbare Höhe des Verlaufs als `--verlauf-hoehe` am Element. CSS-Variablen erben auch in Shadow
 * Roots: die Module begrenzen damit ihre rollenden Bäume (`ui-module/src/_baum/_bausteine.scss`).
 * Liefert das Aufräumen.
 */
export function verlaufHoeheMelden(verlauf: HTMLElement | undefined): () => void {
  if (!verlauf || typeof ResizeObserver === 'undefined') return () => undefined;
  const beobachter = new ResizeObserver(() => {
    // 0 heißt: die Gastseite blendet das Widget aus. Der letzte Wert bleibt, sonst springt der Chat beim Einblenden.
    if (verlauf.clientHeight) verlauf.style.setProperty('--verlauf-hoehe', `${verlauf.clientHeight}px`);
  });
  beobachter.observe(verlauf);
  return () => beobachter.disconnect();
}
