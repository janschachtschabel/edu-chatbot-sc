/**
 * Ein Textknopf, der einen versteckten Bereich aufklappt — „Erklären“ (Legende der Rollen) und „Genauer“
 * (die vollen Sätze zum Ort; Plan 2026-12-24, UK-E6/E8). Der Bereich bleibt mit `hidden` im DOM, damit
 * `aria-describedby` weiter auf ihn zeigen kann. Was offen ist, merkt sich das Element (`mehr`).
 */
import { PFEIL, svgSymbol } from '../_baum/pfeil';

/** Der Knopf und sein Bereich: `was` ist der Merker im Element, `name` (für Vorleser) enthält den Text. */
export function mehrKnopf(was: string, text: string, offen: boolean, bereich: HTMLElement, name?: string): HTMLButtonElement {
  bereich.hidden = !offen;
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'u__leise u__mehr';
  b.dataset['mehr'] = was;
  b.dataset['fokus'] = `k:mehr=${was}`;
  b.setAttribute('aria-expanded', String(offen));
  b.setAttribute('aria-controls', bereich.id);
  if (name) b.setAttribute('aria-label', name);
  const pfeil = svgSymbol(PFEIL);
  pfeil.setAttribute('aria-hidden', 'true');
  b.append(text, pfeil);
  return b;
}
