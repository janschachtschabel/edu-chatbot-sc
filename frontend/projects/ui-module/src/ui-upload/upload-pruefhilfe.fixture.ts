/** Prüfhilfe der Upload-Specs (Plan 2026-12-24): Host, Dateien, ein Feld mit Auswahl — und `sichtbar`. */
import { vi } from 'vitest';

import type { ElementHost, NachladeElement } from '../_nachladen/element-vertrag';
import type { ModulKontext } from '../_vertrag/ui-block';

type Fn = ReturnType<typeof vi.fn>;
export type PruefHost = ElementHost & { antworten: Fn; vormerken: Fn; hochladen: Fn; ablegen: Fn };

export const KONTEXT: ModulKontext = { blockId: 'b1', sprache: 'de', nurLesen: false, antwort: null, schriftSkala: 0.85, anzeigeRegeln: null };
const GRENZEN = { max_dateien: 500, max_tiefe: 8, max_mb_datei: 50, max_mb_ablage: 10,
  lokal_max_dateien: 10, lokal_max_mb_gesamt: 50, lokal_aufbewahrung_h: 24 };
export const ORTE_WLO = { vorauswahl: 'wlo', chat: { geht: true, ueber_grenze: 'ueber_grenze' }, wlo: { geht: true }, namen: { geht: true } };
export const ORTE_ANONYM = { vorauswahl: 'chat', chat: { geht: true, ueber_grenze: 'ueber_grenze_anmelden' },
  wlo: { geht: false, grund: 'nur_angemeldet' }, namen: { geht: true } };
export const ANONYM = { zweck: 'bereitstellen', grenzen: GRENZEN, orte: ORTE_ANONYM, schalter: { dokument_im_chat: true, ablage_in_wlo: false } };
export const ANGEMELDET = { zweck: 'bereitstellen', grenzen: GRENZEN, orte: ORTE_WLO, schalter: { dokument_im_chat: true, ablage_in_wlo: true } };
/** Ein Ablauf-Schritt, der das Häkchen vorsieht (`erschliessen` gesetzt). */
export const MIT_HAKEN = { ...ANGEMELDET, erschliessen: true };

export function host(): PruefHost {
  return {
    herunterladen: vi.fn(), drucken: vi.fn(), link: vi.fn((url: string) => ({ href: url, hinweis: '' })), aktion: vi.fn(),
    beschaeftigt: vi.fn(() => false), antworten: vi.fn(), vormerken: vi.fn(), zweig: vi.fn(), hochladen: vi.fn(),
    ablegen: vi.fn(),
  } as never;
}

export function datei(pfad: string, size = 100, type = 'application/pdf'): File {
  const f = new File([new Uint8Array(size)], pfad.split('/').pop() ?? pfad, { type, lastModified: 1_700_000_000_000 });
  Object.defineProperty(f, 'webkitRelativePath', { value: pfad.includes('/') ? pfad : '' });
  return f;
}

export const warte = () => new Promise((r) => setTimeout(r, 0));
export async function warteAuf(da: () => unknown): Promise<void> {
  for (let i = 0; i < 20 && !da(); i++) await warte();
}

export async function waehle(w: ShadowRoot, dateien: File[], quelle = 'ordner'): Promise<void> {
  const input = w.querySelector(`input[data-quelle="${quelle}"]`) as HTMLInputElement;
  Object.defineProperty(input, 'files', { value: dateien, configurable: true });
  input.dispatchEvent(new Event('change', { bubbles: true }));
  await warte();
}

export async function feld(dateien: File[], daten: Record<string, unknown> = ANONYM, kontext: Partial<ModulKontext> = {}, h = host()) {
  const el = document.createElement('boerdi-ui-upload') as NachladeElement;
  el.host = h;
  el.daten = daten;
  el.kontext = { ...KONTEXT, ...kontext };
  el.beschaeftigt = false;
  document.body.appendChild(el);
  const wurzel = el.shadowRoot as ShadowRoot;
  if (dateien.length) await waehle(wurzel, dateien);
  return { el, h, wurzel };
}

export const knopf = (w: ShadowRoot, text: string) =>
  [...w.querySelectorAll('button')].find((b) => b.textContent?.trim() === text) as HTMLButtonElement | undefined;

export function waehleOrt(w: ShadowRoot, ort: string): void {
  const r = w.querySelector(`input[type="radio"][data-ort="${ort}"]`) as HTMLInputElement;
  r.focus();
  r.checked = true;
  r.dispatchEvent(new Event('change', { bubbles: true }));
}

export const fokus = (w: ShadowRoot) => (w.activeElement as HTMLElement | null)?.dataset['fokus'];

/** Die vollen Sätze hinter „Genauer“ — auch zugeklappt lesbar. */
export const vollerSatz = (w: ShadowRoot) => w.getElementById('u-genauer')?.textContent;

/** Steht `a` im Dokument vor `b`? */
export const vor = (a: Element | null | undefined, b: Element | null | undefined) =>
  !!a && !!b && !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

/** Ist der Knoten zu sehen: nicht in `[hidden]`, nicht im Rumpf eines zugeklappten `details`, nicht nur für Vorleser? */
export function istSichtbar(e: Element): boolean {
  if (e.closest('[hidden], .u__unsichtbar, style')) return false;
  const zu = e.closest('details:not([open])');
  return !zu || e.closest('summary')?.parentElement === zu;
}

/** Der Text, der ohne Klick zu sehen ist — `wurzel.textContent` allein beweist keine Sichtbarkeit. */
export function sichtbar(w: ShadowRoot): string {
  const lauf = document.createTreeWalker(w, NodeFilter.SHOW_TEXT);
  let text = '';
  for (let n = lauf.nextNode(); n; n = lauf.nextNode()) if (n.parentElement && istSichtbar(n.parentElement)) text += n.textContent;
  return text;
}
