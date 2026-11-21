/**
 * Bedienbarkeit U3 (Plan 2026-11-20): der Auftragsschritt und sein Vermerk „Flow schreibt ins
 * Repository“.
 *
 * Die Freigabe der Kestra-Flows kennzeichnet, welcher Flow ins Repository schreibt; der Katalog
 * `ablauf_flows` reicht es als `schreibt` durch. Startet ein Schritt einen solchen Flow OHNE den
 * Vermerk `repo_schreibt`, weist ihn erst die Prüfung ab — das Formular sagt es darum gleich am
 * Schalter und bietet „Vermerk setzen“. Rein, ohne Angular.
 *
 * Erkannt wird das Feld an seinem Katalog-Schlüssel (Modell `Schritt`, Feld `repo_schreibt`): das
 * Schema zeichnet den Zusammenhang nicht aus, und er gilt nur hier.
 */
import type { ChoiceEntry } from '../core/choices-api.service';
import { getAt, type ValuePath } from './form-value';
import type { SchemaField } from './schema-to-fields';

const VERMERK_FELD = 'feld.Schritt.repo_schreibt';
const FLOW_FELD = 'flow';

/**
 * Der Vermerk fehlt: das Feld ist `repo_schreibt` eines Schritts, sein Nachbarfeld `flow` nennt
 * einen Flow, den der geladene Katalog als schreibend führt, und der Vermerk ist nicht gesetzt.
 * Ohne geladenen Katalog (`null`) nie — niemand soll auf Verdacht gewarnt werden.
 */
export function vermerkFehlt(
  field: Pick<SchemaField, 'textKey'>, dokument: unknown, pfad: ValuePath, wert: unknown,
  flows: readonly ChoiceEntry[] | null,
): boolean {
  if (field.textKey !== VERMERK_FELD || wert === true || !flows || pfad.length === 0) return false;
  const flow = getAt(dokument, [...pfad.slice(0, -1), FLOW_FELD]);
  return typeof flow === 'string' && flows.some((eintrag) => eintrag.value === flow && eintrag.schreibt === true);
}
