/**
 * Paket D (Plan 2026-11-20): die ART eines Listeneintrags — für das Etikett in der Seitenliste und
 * für „Neu“, das zuerst nach der Art fragt.
 *
 * Erkannt an der Form des Modells, nicht am Namen der Liste: das Art-Feld ist eine Auswahl
 * (`Choices`), an der Geschwister per `x-nur-bei` hängen — so zeigt ein Ablaufschritt nur die Felder
 * seines Typs (Paket K2c-2). Ein frischer Eintrag ohne Art zeigte ALLE Felder aller Arten; mit der
 * Art von Anfang an zeigt er nur die seinen. Listen ohne ein solches Feld bleiben, wie sie sind.
 */
import type { StudioLanguageService } from '../i18n/studio-language.service';
import { anhangKurz, kurzText, schrittAnhang } from './ablauf-schritt';
import type { SchemaField } from './schema-to-fields';

type Sprache = Pick<StudioLanguageService, 't' | 'has' | 'plural'>;

/** Eine Art zur Auswahl: ihr Wert, ihr Klartext und — wo der Katalog einen hat — ein Satz dazu. */
export interface ArtWahl {
  readonly wert: string;
  readonly label: string;
  readonly hinweis: string;
}

/** Das Feld, das die Art eines Eintrags bestimmt, oder `null`. */
export function artFeld(item: SchemaField | undefined): SchemaField | null {
  const kinder = item?.children ?? [];
  return kinder.find((kind) => kind.kind === 'select' && (kind.choices?.length ?? 0) > 0
    && kinder.some((geschwister) => geschwister.nurBei?.feld === kind.key)) ?? null;
}

/** Der Klartext eines Werts der Art (`<choiceKey>.wahl.<wert>`), sonst der Wert selbst. */
export function artLabel(art: SchemaField, wert: string, lang: Sprache): string {
  const key = `${art.choiceKey}.wahl.${wert}`;
  return art.choiceKey && lang.has(key) ? lang.t(key) : wert;
}

/** Wie das Art-Feld im Formular heißt („Art“) — für die Überschrift der Auswahl. */
export function artFeldName(art: SchemaField | null, lang: Sprache): string {
  const key = `${art?.textKey}.label`;
  return art?.textKey && lang.has(key) ? lang.t(key) : art?.key ?? '';
}

/** Die Arten zur Auswahl bei „Neu“, in der Reihenfolge des Modells. */
export function artenZurWahl(art: SchemaField, lang: Sprache): readonly ArtWahl[] {
  return (art.choices ?? []).map((wert) => {
    const hinweis = `artWahl.${art.choiceKey}.${wert}`;
    return { wert, label: artLabel(art, wert, lang), hinweis: art.choiceKey && lang.has(hinweis) ? lang.t(hinweis) : '' };
  });
}

/**
 * Was die Seitenliste neben dem Titel zeigt: die Art als Etikett und — bei den Schritten eines
 * Ablaufs — einen Kurztext: die ersten Wörter des Texts, sonst was am Schritt hängt.
 */
export function eintragZusatz(
  liste: SchemaField, art: SchemaField, eintrag: unknown, lang: Sprache,
): { readonly badge?: string; readonly kurz?: string } {
  const roh = typeof eintrag === 'object' && eintrag !== null ? (eintrag as Record<string, unknown>)[art.key] : '';
  const wert = typeof roh === 'string' ? roh.trim() : '';
  const badge = wert ? { badge: artLabel(art, wert, lang) } : {};
  if (liste.widget !== 'ablauf-schritte') return badge;
  const anhang = schrittAnhang(eintrag);
  const kurz = kurzText(eintrag) || (anhang ? anhangKurz(anhang, lang) : '');
  return kurz ? { ...badge, kurz } : badge;
}
