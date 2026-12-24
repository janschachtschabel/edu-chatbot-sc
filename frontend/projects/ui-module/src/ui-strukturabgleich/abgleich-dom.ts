/** Kleine Bauhilfen für den Abgleich: Fremdtext steht immer als `textContent`, Links nur über den Host. */
import type { ElementHost } from '../_nachladen/element-vertrag';
import type { texte } from './abgleich-texte';

/** Was die Teile zum Zeichnen brauchen. */
export interface Umfeld { readonly t: ReturnType<typeof texte>; readonly host: ElementHost | undefined }

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, klasse = '', ...inhalt: (string | Node)[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  e.append(...inhalt);
  return e;
}

/** Fremdtext mit eigener Leserichtung. */
export function fremd(titel: string, klasse = ''): HTMLSpanElement {
  const s = el('span', klasse, titel);
  s.dir = 'auto';
  return s;
}

/** Ein Link nur über den Host (geprüfte Ziele) — sonst der Titel als Text. */
export function link(u: Umfeld, titel: string, url: string | undefined): HTMLElement {
  const ziel = url && u.host ? u.host.link(url) : null;
  if (!ziel?.href) return fremd(titel);
  const a = el('a', '', titel);
  a.dir = 'auto';
  a.href = ziel.href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  a.setAttribute('aria-label', `${titel} (${ziel.hinweis || u.t.oeffnet})`);
  return a;
}
