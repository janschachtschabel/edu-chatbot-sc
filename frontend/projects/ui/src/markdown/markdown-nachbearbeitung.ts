/**
 * Nachbearbeitung des bereinigten Markdown-HTML (Audit 2026-11-25) — ohne Angular.
 *
 * - `alsCodeWennLeer`: Besteht eine Antwort nur aus Tags, die DOMPurify verwirft (etwa
 *   `<iframe …>`), blieb eine leere Blase. Dann steht der Text als Code da — ehrlich, und als Text
 *   nie ausführbar (`textContent`).
 * - `markiereExtern`: Der Hinweis auf eine fremde Adresse war nur ein `title` — auf Touch-Geräten
 *   und für die Tastatur unsichtbar. Dazu kommt ein sichtbares ↗ mit eigenem Namen für Vorleser
 *   (`role="img"` + `aria-label`): kein versteckter Text, der ohne passendes Stylesheet sichtbar
 *   würde (der Renderer läuft auch im Inhaltsrahmen und in den Studio-Vorschauen).
 */

/** Die Klasse des Markers. Kommt sie aus dem Modelltext, wird sie entfernt (Review A6, m6). */
export const EXTERN_KLASSE = 'bb-extern';

/** Hat das HTML etwas Sichtbares — Text oder ein Bild-/Formel-Element? */
function hatSichtbares(html: string): boolean {
  const tmp = document.createElement('div');
  tmp.innerHTML = html;
  return !!(tmp.textContent || '').trim() || !!tmp.querySelector('svg, math, img');
}

/** Der Text als `<pre><code>`, wenn `html` nach der Bereinigung leer ist — sonst `null`. */
export function alsCodeWennLeer(html: string, text: string): string | null {
  if (!text.trim() || hatSichtbares(html)) return null;
  const pre = document.createElement('pre');
  const code = document.createElement('code');
  code.textContent = text.trim();
  pre.appendChild(code);
  return pre.outerHTML;
}

/** Packt Marker aus, die schon im (Modell-)HTML stehen — nur dieser Code setzt sie. Der Inhalt
 *  bleibt (zweites Review A6, NIT 2: ein darin stehender Linktext ging sonst verloren). */
export function ohneFremdeMarker(root: ParentNode): void {
  root.querySelectorAll(`.${EXTERN_KLASSE}`).forEach(el => el.replaceWith(...el.childNodes));
}

/** Hängt an einen fremden Link ein sichtbares ↗ mit Vorlesernamen. */
export function markiereExtern(a: Element, vorleserName: string): void {
  const zeichen = document.createElement('span');
  zeichen.className = EXTERN_KLASSE;
  zeichen.setAttribute('role', 'img');
  zeichen.setAttribute('aria-label', vorleserName);
  zeichen.textContent = '↗';
  a.append(zeichen);
}
