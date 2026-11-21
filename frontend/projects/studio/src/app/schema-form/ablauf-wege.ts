/**
 * Bild-Nachtrag (Plan 2026-11-20): wohin ein Schritt führt — als Liste seiner Ziele.
 *
 * Mit 40 Schritten standen alle Sprünge, Regeln und Fehlerwege zugleich als Bögen neben den Kästen:
 * eine Wand aus Linien, kein Ablauf. Das Bild zeichnet darum nur noch den geraden Weg zum folgenden
 * Schritt; alles andere steht als Ziel IM Kasten („→ grundlage“, „bei Fehler → hilfe“). Hier wird
 * aus den Pfeilen eines Schritts (`ablauf-folge.ts`) diese Liste: je Ziel ein Eintrag (drei
 * Schnellantworten mit demselben Ziel sind EIN Ziel), der Fehlerweg getrennt und zuletzt.
 *
 * Review Studio (Plan 2026-11-20): ein Lauf, der an einem Schritt AUSLÄUFT — eine Verzweigung ohne
 * `sonst`, ein letzter Schritt, der kein `ende` ist —, steht da (`endet`, Befund 5): eine Sackgasse
 * war sonst unsichtbar. Je Ziel eine Zeile (U1: „Ja → grundlage“ braucht die Breite des Kastens),
 * und „+n“ verbirgt nie den Fehlerweg (Befund 17).
 * Rein, ohne Angular.
 */
import type { FolgePfeil, FolgeZeile } from './ablauf-folge';

/** Ein Pfeil, wie ihn Tooltip und Beschriftung nennen. */
export interface ZielWeg {
  readonly art: FolgePfeil['art'];
  /** Nur `regel`: welche Bedingung (Review AS-2, Befund 11 — kein Zauberwert `sonst`). */
  readonly bedingung?: 'sonst' | 'teil' | 'gewaehlt' | 'wert' | 'seite';
  /** Der Wert der Bedingung (Wahl oder Teil) bzw. das Label der Schnellantwort; sonst leer. */
  readonly beschriftung: string;
  /** Nur `wert`: der ganze Vergleich — die Anzeige setzt ihn übersetzt zusammen. */
  readonly wert?: { readonly quelle: string; readonly vergleich: string; readonly wert: string };
}

export interface KastenZiel {
  /** Die Kennung des Ziels, wie sie am Schritt steht. */
  readonly ziel: string;
  /** Die Stelle des Ziels in `schritte`; `null`: das Ziel gibt es nicht. */
  readonly nach: number | null;
  /** Der Weg „bei Fehler“ — er steht für sich, auch wenn ein anderer Weg dasselbe Ziel hat. */
  readonly fehler: boolean;
  /** Alle Pfeile des Schritts zu diesem Ziel. */
  readonly wege: readonly ZielWeg[];
}

export function zielWeg(p: FolgePfeil): ZielWeg {
  const bedingung = p.art !== 'regel' ? undefined : p.sonst ? 'sonst' : p.wennTeil ? 'teil'
    : p.wennWert ? 'wert' : p.wennSeite ? 'seite' : 'gewaehlt';
  const beschriftung = bedingung === 'teil' ? (p.wennTeil ?? '') : bedingung === 'wert' ? (p.wennWert?.quelle ?? '')
    : bedingung === 'seite' ? (p.wennSeite ?? '')
    : bedingung === 'gewaehlt' ? (p.wennGewaehlt ?? '') : p.art === 'wahl' ? (p.label ?? '') : '';
  return { art: p.art, ...(bedingung ? { bedingung } : {}), beschriftung,
           ...(bedingung === 'wert' && p.wennWert ? { wert: p.wennWert } : {}) };
}

export interface SchrittZiele {
  /** Der gerade Weg: ein Pfeil (nicht „bei Fehler“) führt zum folgenden Schritt. */
  readonly naechster: KastenZiel | null;
  /** Alle übrigen Ziele — „bei Fehler“ zuletzt. Ein Lauf, der ausläuft (`''`), hat kein Ziel. */
  readonly ziele: readonly KastenZiel[];
  /** Befund 5: der Lauf kann hier enden, ohne einen `ende`-Schritt zu erreichen — `keine-regel`: an
   *  einer Verzweigung greift keine Regel (kein `sonst`); `ohne-ende`: es folgt kein Schritt mehr. */
  readonly endet: Endet | null;
}

export type Endet = 'keine-regel' | 'ohne-ende';

/** Die Ziele eines Schritts; `index`: Kennung → Stelle (bei doppelten Kennungen die letzte). */
export function schrittZiele(zeile: FolgeZeile, index: ReadonlyMap<string, number>): SchrittZiele {
  const je = new Map<string, { ziel: string; nach: number | null; fehler: boolean; wege: ZielWeg[] }>();
  let endet: Endet | null = null;
  for (const p of zeile.pfeile) {
    if (p.ziel === '') {
      // „bei Fehler“ ohne Ziel gibt es nicht (`schrittFolge` lässt ihn weg) — alles andere läuft aus
      endet = p.keineGreift ? 'keine-regel' : (endet ?? 'ohne-ende');
      continue;
    }
    const nach = p.bekannt ? (index.get(p.ziel) ?? null) : null;
    const fehler = p.art === 'fehler';
    const schluessel = `${fehler ? 'f' : 'w'} ${p.ziel}`;
    const da = je.get(schluessel) ?? { ziel: p.ziel, nach, fehler, wege: [] };
    da.wege.push(zielWeg(p));
    je.set(schluessel, da);
  }
  const alle = [...je.values()];
  const naechster = alle.find((z) => !z.fehler && z.nach === zeile.nr + 1) ?? null;
  return {
    naechster,
    ziele: [...alle.filter((z) => z !== naechster && !z.fehler), ...alle.filter((z) => z.fehler)],
    endet,
  };
}

export interface ZielPlan {
  /** So viele der gewöhnlichen Ziele stehen da (von vorn). */
  readonly zeigen: number;
  /** Der Fehlerweg steht da. */
  readonly fehler: boolean;
  /** So viele Ziele verbirgt „+n“. */
  readonly mehr: number;
  /** Der Kasten hat den Knopf zum Auf- und Zuklappen. */
  readonly aufklappbar: boolean;
  /** Zeilen der Ziele im Kasten — danach richtet sich seine Höhe. */
  readonly zeilen: number;
}

/** Bis zu so vielen gewöhnlichen Zielen steht alles da; darüber die ersten zwei und „+n“. */
const ZIELE_OFFEN_BIS = 3;
const ZIELE_ZU = 2;

/**
 * Wie viele Ziele ein Kasten zeigt: je Ziel eine Zeile, der Fehlerweg und „endet hier“ in eigenen.
 * Bis drei gewöhnliche Ziele steht alles da (ein „+1“ nähme denselben Platz wie das dritte); darüber
 * die ersten zwei und „+n“ — aufgeklappt alle, mit „weniger“ dahinter. Der Fehlerweg und „endet
 * hier“ stehen IMMER da: sie sind, was man beim Prüfen eines Ablaufs sucht (Befund 17).
 */
export function zielPlan(normale: number, fehler: boolean, offen: boolean, endet = false): ZielPlan {
  const fest = (fehler ? 1 : 0) + (endet ? 1 : 0);
  if (normale <= ZIELE_OFFEN_BIS) return { zeigen: normale, fehler, mehr: 0, aufklappbar: false, zeilen: normale + fest };
  if (!offen) return { zeigen: ZIELE_ZU, fehler, mehr: normale - ZIELE_ZU, aufklappbar: true, zeilen: ZIELE_ZU + 1 + fest };
  return { zeigen: normale, fehler, mehr: 0, aufklappbar: true, zeilen: normale + 1 + fest };
}
