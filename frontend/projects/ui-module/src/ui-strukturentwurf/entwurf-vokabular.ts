/**
 * Vokabulare des Strukturentwurfs — Fach, Bildungsstufe, Zielgruppe (Plan 2026-12-15, RE-12).
 *
 * Die Optionen stehen in `entwurf-vokabular.generated.ts` (erzeugt aus dem Schnappschuss des
 * Backends, `backend/src/boerdi/themenbaum_v2/daten/`, per `node scripts/entwurf-vokabular.mjs`).
 * Dieselbe Regel wie `themenbaum_v2/vokabular.py`: URIs sind die Wahrheit, verglichen in der Form
 * `http://w3id.org/…` ohne `/` am Ende; Labels folgen der URI.
 */
import { ALT, FACH, ROLLE, STUFE } from './entwurf-vokabular.generated';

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

/** Das Backend kennt beim Fach auch die Hochschulfächersystematik (`vokabular._SCHEMATA`); ihre
 *  Labels reisen nicht mit (zu groß fürs Modul) — solche Werte bleiben, das Modul zeigt die URI. */
const HOCHSCHULFACH = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/';

export function kennt(feld: VokabularFeld, uri: string): boolean {
  const n = normalisiert(uri);
  return LISTEN[feld].some((o) => o.uri === n) || (feld === 'fach' && n.startsWith(HOCHSCHULFACH) && n.length > HOCHSCHULFACH.length);
}

export function label(feld: VokabularFeld, uri: string): string | null {
  const n = normalisiert(uri);
  return LISTEN[feld].find((o) => o.uri === n)?.label ?? null;
}

/** Wie Pythons `casefold()` für diese Labels (ß → ss). */
const falten = (text: string): string => text.toLowerCase().replace(/ß/g, 'ss');

/** Die URI zu einem Label oder Alternativlabel (ohne Groß-/Kleinschreibung) — für alte Entwürfe, die
 *  nur Labels tragen; wie `vokabular.uri_fuer` (die Auswahlliste gewinnt). */
export function uriFuer(feld: VokabularFeld, text: string | undefined): string | null {
  const t = falten((text ?? '').replace(/\s+/g, ' ').trim());
  if (!t) return null;
  return LISTEN[feld].find((o) => falten(o.label) === t)?.uri
    ?? ALT[feld]?.find(([a]) => falten(a) === t)?.[1] ?? null;
}
