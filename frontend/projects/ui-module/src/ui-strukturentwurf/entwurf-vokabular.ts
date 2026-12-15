/**
 * Vokabulare des Strukturentwurfs — Fach, Bildungsstufe, Zielgruppe (Plan 2026-12-15, RE-12).
 *
 * Die Optionen stehen in `entwurf-vokabular.generated.ts` (erzeugt aus dem Schnappschuss des
 * Backends, `backend/src/boerdi/themenbaum_v2/daten/`, per `node scripts/entwurf-vokabular.mjs`).
 * Dieselbe Regel wie `themenbaum_v2/vokabular.py`: URIs sind die Wahrheit, verglichen in der Form
 * `http://w3id.org/…` ohne `/` am Ende; Labels folgen der URI.
 */
import { FACH, ROLLE, STUFE } from './entwurf-vokabular.generated';

export interface VokabularOption {
  readonly uri: string;
  readonly label: string;
}

export type VokabularFeld = 'fach' | 'stufe' | 'rolle';
export const VOKABULAR_FELDER: readonly VokabularFeld[] = ['fach', 'stufe', 'rolle'];

/** Entwurfsfeld der URIs je Vokabular (Wurzel: im `rahmen`, Punkt: am Punkt). */
export const URI_FELD = { fach: 'fach_uri', stufe: 'stufe_uri', rolle: 'rolle_uri' } as const;
/** Das Label-Feld (nur Fach und Bildungsstufe haben eins). */
export const LABEL_FELD: Readonly<Partial<Record<VokabularFeld, 'fach' | 'bildungsstufe'>>> = {
  fach: 'fach', stufe: 'bildungsstufe',
};

const LISTEN: Readonly<Record<VokabularFeld, readonly VokabularOption[]>> = { fach: FACH, stufe: STUFE, rolle: ROLLE };

export function optionen(feld: VokabularFeld): readonly VokabularOption[] {
  return LISTEN[feld];
}

/** Wie `vokabular.normalisiert`: `http://w3id.org/…`, ohne `/` am Ende. */
export function normalisiert(uri: string): string {
  const u = uri.trim().replace(/\/+$/, '');
  return u.startsWith('https://w3id.org/') ? `http://${u.slice('https://'.length)}` : u;
}

export function kennt(feld: VokabularFeld, uri: string): boolean {
  const n = normalisiert(uri);
  return LISTEN[feld].some((o) => o.uri === n);
}

export function label(feld: VokabularFeld, uri: string): string | null {
  const n = normalisiert(uri);
  return LISTEN[feld].find((o) => o.uri === n)?.label ?? null;
}

/** Die URI zu einem Label (ohne Groß-/Kleinschreibung) — für alte Entwürfe, die nur Labels tragen. */
export function uriFuer(feld: VokabularFeld, text: string | undefined): string | null {
  const t = (text ?? '').replace(/\s+/g, ' ').trim().toLowerCase();
  return t ? LISTEN[feld].find((o) => o.label.toLowerCase() === t)?.uri ?? null : null;
}
