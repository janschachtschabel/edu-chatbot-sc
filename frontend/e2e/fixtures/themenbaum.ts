/**
 * Themenbaum-Daten für die Tests: ein Baum v2 (`collection`, Angaben je `key` unter
 * `metadata.generation.boerdi.knoten`) aus einer Kurzform — für Block-Daten und nachgeladene Zweige.
 * Die Schlüssel beginnen in jeder Antwort bei `k1`, wie im Backend.
 */
export type Kurz = readonly [nodeId: string, titel: string, angaben?: Record<string, unknown>, unterthemen?: readonly Kurz[]];

export function baumV2(punkte: readonly Kurz[], titel = '', kopf: Record<string, unknown> = {}): Record<string, unknown> {
  const knoten: Record<string, unknown> = {};
  const punkt = ([nodeId, title, angaben, unter]: Kurz, key: string): Record<string, unknown> => {
    if (angaben && Object.keys(angaben).length) knoten[key] = angaben;
    return { key, title, nodeId, ...(unter ? { subcollections: unter.map((u, i) => punkt(u, `${key}-${i + 1}`)) } : {}) };
  };
  const collection = punkte.map((p, i) => punkt(p, `k${i + 1}`));
  return { metadata: { title: titel, generation: { boerdi: { quelle: 'wlo', ...kopf, knoten } } }, collection };
}
