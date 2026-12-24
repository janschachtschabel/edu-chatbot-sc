/**
 * Die Block-Daten von `ui_strukturabgleich`, defensiv gelesen, und daraus der Baum (Plan 2026-12-24, UE-C) —
 * reine Regeln ohne DOM.
 */
import type { Art } from './abgleich-texte';

export interface Wlo { nodeId: string; titel: string; anzahl?: number; url?: string; ebene?: number; eltern_titel?: string }
export interface Treffer { nodeId: string; titel: string; url?: string }
export interface Abdeckung { total: number; luecke: boolean; top?: Treffer[]; geraten?: string[] }
export interface Zeile {
  id: string; titel: string; ebene: number; art: Art; ungewiss?: boolean; wlo?: Wlo;
  abdeckung?: Abdeckung; abdeckung_fehlt?: string;
}
/** Ein Knoten des Baums; `pfad` = Positionen ab der Wurzel. */
export interface Knoten { readonly pfad: string; readonly eltern: string | null; readonly zeile: Zeile; readonly kinder: Knoten[] }

/** So tief reicht der Abgleich höchstens (wie das Anlegen eines Sammlungsbaums). */
const TIEFE = 4;

/** Die Ebene einer Zeile oder Sammlung: 1 bis {@link TIEFE}; alles andere (kaputte Daten) ist 1. */
export function ebeneVon(wert: unknown): number {
  return typeof wert === 'number' && Number.isInteger(wert) && wert >= 1 && wert <= TIEFE ? wert : 1;
}

/** Eine Liste ohne leere Einträge (kaputte Daten). */
export function liste<T>(wert: unknown): T[] {
  return Array.isArray(wert) ? wert.filter(Boolean) as T[] : [];
}

export function zahl(wert: unknown): number {
  return typeof wert === 'number' && Number.isFinite(wert) && wert >= 0 ? wert : 0;
}

export function text(wert: unknown): string {
  return typeof wert === 'string' ? wert : '';
}

/**
 * R3-c: der Titel des Punkts (Ebene 1) über jeder Zeile der Ebene 2. Lücken gibt es nur auf Ebene 1 und 2
 * (der Dienst zählt nicht tiefer); tiefere Zeilen dazwischen ändern den Punkt nicht.
 */
export function elternTitel(zeilen: Zeile[]): Map<Zeile, string> {
  const eltern = new Map<Zeile, string>();
  let punkt: Zeile | null = null;
  for (const z of zeilen) {
    if (z.ebene === 1) punkt = z;
    else if (z.ebene === 2 && punkt && text(punkt.titel)) eltern.set(z, text(punkt.titel));
  }
  return eltern;
}

/**
 * Die Zeilen als Baum; ohne Punkt davor (kaputte Daten) steht eine Zeile oben. `offen[k]` ist der letzte Knoten
 * der Ebene k+1. Überspringen die Daten eine Ebene, rückt die Zeile nur eine Stufe ein.
 */
export function baumAus(zeilen: Zeile[]): Knoten[] {
  const wurzeln: Knoten[] = [];
  const offen: Knoten[] = [];
  for (const zeile of zeilen) {
    offen.length = Math.min(offen.length, ebeneVon(zeile.ebene) - 1);   // ein Punkt schließt alles, was tiefer liegt
    const eltern = offen[offen.length - 1];
    const geschwister = eltern?.kinder ?? wurzeln;
    const pfad = `${eltern ? `${eltern.pfad}-` : ''}${geschwister.length}`;
    const knoten: Knoten = { pfad, eltern: eltern?.pfad ?? null, zeile, kinder: [] };
    geschwister.push(knoten);
    offen.push(knoten);
  }
  return wurzeln;
}

/** Was unter einem Knoten steckt, auf allen Ebenen — für die Summe am zugeklappten Zweig. */
export function summe(k: Knoten, z = { neu: 0, ungewiss: 0, aehnlich: 0, luecken: 0 }): typeof z {
  for (const kind of k.kinder) {
    if (kind.zeile.art === 'aehnlich') z.aehnlich += 1;
    else if (istUngewiss(kind.zeile)) z.ungewiss += 1;
    else if (kind.zeile.art === 'neu') z.neu += 1;
    if (kind.zeile.abdeckung?.luecke === true) z.luecken += 1;
    summe(kind, z);
  }
  return z;
}

/** „Nicht gefunden“ statt „neu“: die Sammlung ist dort gekürzt oder nicht vollständig gelesen. */
export function istUngewiss(z: Zeile): boolean {
  return z.art === 'neu' && z.ungewiss === true;
}

/** Heißt die Sammlung wie der Punkt? Dann steht ihr Name nicht noch einmal da. */
export function heisstGleich(z: Zeile): boolean {
  const kern = (t: unknown) => text(t).replace(/\s+/g, ' ').trim().toLowerCase();
  return kern(z.titel) === kern(z.wlo?.titel);
}
