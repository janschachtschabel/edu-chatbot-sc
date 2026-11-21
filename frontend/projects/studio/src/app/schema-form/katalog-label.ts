/**
 * Review Studio, Befund 9 (Plan 2026-11-20): die Beschriftung eines Katalog-Eintrags — im Studio je
 * Sprache gesetzt, nicht als deutscher Satz vom Server.
 *
 * `GET /api/config/choices` kennt keine Sprache; es liefert für die Kataloge eines Ablaufs die
 * Angaben einzeln (`art`, `schreibt`, `titel` je Sprache). Daraus wird hier:
 *
 * - ein UI-Modul: sein Titel in der Sprache des Studios, der Name dahinter („Ordner und Dateien
 *   (ui_upload)“) — wie eine Auswahl ihre Werte zeigt („Muster-Maschine (pattern)“);
 * - ein Kestra-Flow: der kurze Name (nach dem letzten `/`), bei gleichem Kurznamen der volle, dazu
 *   „schreibt ins Repository“;
 * - ein Werkzeug: der Name mit seiner Art dahinter — in einer Gruppe (`eintragGruppen`) ohne, dort
 *   sagt es die Überschrift.
 *
 * Ein Eintrag ohne `art` (Muster, Personas, ein älterer Server) behält die Beschriftung des Servers.
 * Rein, ohne Angular.
 */
import type { ChoiceEntry } from '../core/choices-api.service';

/** Was die Beschriftung von der Sprache braucht. */
export interface KatalogSprache {
  readonly t: (key: string) => string;
  /** Die Sprache des Studios (`de`, `en`). */
  readonly sprache: string;
}

type Art = NonNullable<ChoiceEntry['art']>;

const kurz = (flow: string): string => flow.slice(flow.lastIndexOf('/') + 1) || flow;

/**
 * Die Beschriftung eines Eintrags. `alle`: die Einträge seines Katalogs (für den Kurznamen eines
 * Flows); `inGruppe`: der Eintrag steht unter der Überschrift seiner Art.
 */
export function eintragLabel(
  eintrag: ChoiceEntry, lang: KatalogSprache, alle: readonly ChoiceEntry[] = [], inGruppe = false,
): string {
  switch (eintrag.art) {
    case 'modul': {
      const titel = eintrag.titel?.[lang.sprache] || eintrag.titel?.['de'] || '';
      return titel ? `${titel} (${eintrag.value})` : eintrag.value;
    }
    case 'flow': {
      const name = kurz(eintrag.value);
      const eindeutig = alle.filter((e) => kurz(e.value) === name).length <= 1;
      const anzeige = eindeutig ? name : eintrag.value;
      return eintrag.schreibt ? `${anzeige} – ${lang.t('katalog.schreibt')}` : anzeige;
    }
    case 'dienst':
    case 'lesend':
    case 'schreibend':
      return inGruppe ? eintrag.value : `${eintrag.value} (${lang.t(`katalog.art.${eintrag.art}`)})`;
    default:
      return eintrag.label;
  }
}

export interface OptionsGruppe {
  /** Die Überschrift der Gruppe (`<optgroup label>`) — `null`: die Optionen stehen ohne Gruppe. */
  readonly label: string | null;
  readonly optionen: readonly { readonly value: string; readonly label: string }[];
}

/** Die Reihenfolge der Gruppen — vom Harmlosen zum Schreibenden. */
const ARTEN: readonly Art[] = ['dienst', 'lesend', 'schreibend', 'modul', 'flow'];

/**
 * Die Einträge als Optionen — in Gruppen nach ihrer Art, sobald der Katalog mehr als eine Art
 * führt (33 Werkzeuge in einer flachen Liste: Dienste, lesende, schreibende mit Freigabe). Mit nur
 * einer Art (oder ohne) eine einzige Gruppe ohne Überschrift, in der Reihenfolge des Katalogs.
 */
export function eintragGruppen(eintraege: readonly ChoiceEntry[], lang: KatalogSprache): readonly OptionsGruppe[] {
  const arten = ARTEN.filter((art) => eintraege.some((e) => e.art === art));
  const option = (e: ChoiceEntry, inGruppe: boolean) => ({ value: e.value, label: eintragLabel(e, lang, eintraege, inGruppe) });
  if (arten.length < 2) return eintraege.length ? [{ label: null, optionen: eintraege.map((e) => option(e, false)) }] : [];
  const ohne = eintraege.filter((e) => !e.art);
  return [
    ...(ohne.length ? [{ label: null, optionen: ohne.map((e) => option(e, false)) }] : []),
    ...arten.map((art) => ({
      label: lang.t(`katalog.gruppe.${art}`),
      optionen: eintraege.filter((e) => e.art === art).map((e) => option(e, true)),
    })),
  ];
}
