/**
 * Das Merkmal je Datei (Plan 2026-12-24, UK-E5) — reine Regel: welche Datei am gewählten Ort nur mit dem
 * Namen mitgeht bzw. nicht nach WLO kommt, und warum eine Datei von vornherein nicht dabei ist (leer, zu
 * groß). Dieselben Regeln wie die Sammelsätze (`lokaleAuswahl`, `auswahl`) — die Specs vergleichen die Zahlen.
 */
import type { Erfassung } from './upload-erfassen';
import { kannStrukturSein } from './upload-rollen';
import { artVon } from './upload-uebertragen';

export type Merkmal = 'nur_name' | 'nicht_in_wlo' | 'leer' | 'zu_gross';

export interface MerkmalGrenzen {
  /** Größte Datei „Hier im Chat“ (`lokaleGrenzen`). */
  readonly maxBytesDatei: number;
  /** Größte Datei nach WLO (`maxBytesAblage`). */
  readonly maxBytesAblage: number;
}

/** Nummer der Datei → Merkmal; `wahl` ist der Ort, der gerade gilt (`null`: nur die Namen gehen). */
export function merkmale<T>(e: Erfassung<T>, wahl: 'chat' | 'wlo' | null, g: MerkmalGrenzen): Map<number, Merkmal> {
  const m = new Map<number, Merkmal>();
  e.dateien.forEach((d, i) => {
    if (d.grund === 'leer' || d.grund === 'zu_gross') m.set(i, d.grund);
    else if (d.rolle === 'ignorieren') return;
    else if (wahl === 'chat' && (!kannStrukturSein(d) || d.groesse > g.maxBytesDatei)) m.set(i, 'nur_name');
    else if (wahl === 'wlo' && (!artVon(d.name) || d.groesse > g.maxBytesAblage)) m.set(i, 'nicht_in_wlo');
  });
  return m;
}
