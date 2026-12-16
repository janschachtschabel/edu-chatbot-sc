/**
 * Vokabulare des Strukturentwurfs — Fach, Bildungsstufe, Zielgruppe (Plan 2026-12-15, RE-12).
 *
 * Die Optionen stehen in `entwurf-vokabular.generated.ts` (erzeugt aus dem Schnappschuss des
 * Backends, `backend/src/boerdi/themenbaum_v2/daten/`, per `node scripts/entwurf-vokabular.mjs`).
 * Dieselbe Regel wie `themenbaum_v2/vokabular.py`: URIs sind die Wahrheit, verglichen in der Form
 * `http://w3id.org/…` ohne `/` am Ende; Labels folgen der URI. Seit TV-5 (Format v2) stehen die
 * Werte in `properties` des Punkts bzw. im Rahmen `metadata.generation.frame`; Labels alter
 * Entwürfe werden nicht mehr erschlossen.
 */
import { FACH, HOCHSCHULFAECHER, ROLLE, STUFE } from './entwurf-vokabular.generated';

export interface VokabularOption {
  readonly uri: string;
  readonly label: string;
}

export type VokabularFeld = 'fach' | 'stufe' | 'rolle';
export const VOKABULAR_FELDER: readonly VokabularFeld[] = ['fach', 'stufe', 'rolle'];

/** TV-5 (Format v2): die Property je Vokabular am Punkt … */
export const PROPERTY = {
  fach: 'ccm:taxonid', stufe: 'ccm:educationalcontext', rolle: 'ccm:educationalintendedenduserrole',
} as const;
/** … und das Feld im Rahmen (`metadata.generation.frame`). */
export const FRAME = {
  fach: 'discipline_uri', stufe: 'educational_context_uri', rolle: 'intended_end_user_role_uri',
} as const;

const LISTEN: Readonly<Record<VokabularFeld, readonly VokabularOption[]>> = { fach: FACH, stufe: STUFE, rolle: ROLLE };

export function optionen(feld: VokabularFeld): readonly VokabularOption[] {
  return LISTEN[feld];
}

/** Wie `vokabular.normalisiert`: `http://w3id.org/…`, ohne `/` am Ende. */
export function normalisiert(uri: string): string {
  const u = uri.trim().replace(/\/+$/, '');
  return u.startsWith('https://w3id.org/') ? `http://${u.slice('https://'.length)}` : u;
}

/** Das Backend kennt beim Fach auch die Hochschulfächersystematik (`vokabular._SCHEMATA`). TV-8
 *  (Review, MINOR 3): nur genau ihre URIs aus dem Schnappschuss; ihre Labels reisen nicht mit (zu
 *  groß fürs Modul-Budget) — das Modul zeigt `vocab_labels` oder die URI. */
const HOCHSCHULFACH = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/';
let hochschule: ReadonlySet<string> | null = null;

export function istHochschulfach(uri: string): boolean {
  const n = normalisiert(uri);
  if (!n.startsWith(HOCHSCHULFACH)) return false;
  hochschule ??= new Set(HOCHSCHULFAECHER.split(' '));
  return hochschule.has(n.slice(HOCHSCHULFACH.length));
}

export function kennt(feld: VokabularFeld, uri: string): boolean {
  const n = normalisiert(uri);
  return LISTEN[feld].some((o) => o.uri === n) || (feld === 'fach' && istHochschulfach(n));
}

export function label(feld: VokabularFeld, uri: string): string | null {
  const n = normalisiert(uri);
  return LISTEN[feld].find((o) => o.uri === n)?.label ?? null;
}

/** Nur bekannte Werte, normalisiert und ohne Doppel (Nutzer 15.12.: in `properties` stehen nie
 *  Freitext oder fremde URIs). */
export function nurBekannte(feld: VokabularFeld, werte: readonly unknown[] | undefined): string[] {
  const aus = (werte ?? []).filter((u): u is string => typeof u === 'string' && kennt(feld, u)).map(normalisiert);
  return [...new Set(aus)];
}
