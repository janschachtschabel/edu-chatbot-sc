/**
 * Review Studio, Befund 21 (Plan 2026-11-20): die zwei Leser eines rohen Entwurfs — einmal statt je
 * Datei (`ablauf-folge`, `ablauf-schritt`, `ablauf-verwendet`, `weiter-regeln`). Ein Entwurf darf
 * jede Form haben; wer ihn liest, fragt hier nach.
 */
export type Roh = Record<string, unknown>;

/** Ein Objekt mit Schlüsseln — keine Liste, nicht `null`. */
export function istObjekt(wert: unknown): wert is Roh {
  return typeof wert === 'object' && wert !== null && !Array.isArray(wert);
}

/** Der Wert als Text, wie er dasteht (ohne zu kürzen — Kennungen vergleicht der Treiber roh); sonst `''`. */
export function text(wert: unknown): string {
  return typeof wert === 'string' ? wert : '';
}
