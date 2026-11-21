/**
 * Paket K2c-4: die Schrittfolge eines Ablaufs als Liste — Schritt → nächster, bei Fehler → …
 *
 * Live aus dem Entwurf, ohne Server, nach dem **Treiber** (`treiber._rechne`, `_waehle`):
 * - `ende` hat keinen Nachfolger, auch kein `bei_fehler`;
 * - eine **Verzweigung** geht nach ihren Regeln (`sonst` springt vor allem anderen); greift keine —
 *   oder hat sie keine Liste —, läuft der Lauf aus (Review K2c-4, Befund 2). Nach der ersten Regel
 *   mit `sonst` liest der Treiber nicht weiter: was dahinter steht, ist kein Weg (Review Studio,
 *   Befund 16);
 * - jeder andere Schritt: `weiter` als Text, leer (oder eine Liste — die Prüfung meldet sie,
 *   der Treiber nimmt sie wie leer) der folgende Schritt, nach dem letzten: läuft aus (`''`);
 * - `bei_fehler` zuletzt, nur bei `modul`, `werkzeug`, `agent` und `auftrag` (`pruefung.MIT_BEI_FEHLER`
 *   — dieselben Arten nennt das Schema am Feld, `x-nur-bei`; der Wächter in `ablauf-folge.spec.ts`
 *   hält beide beieinander).
 *
 * Bewusste Abweichung von `pruefung._normal`: eine Regel mit `sonst` UND `dann` (die Prüfung meldet
 * sie) zeigt das Ziel des Treibers, `sonst`; die Prüfung vergleicht `dann` (Befund 4).
 *
 * Nur lesend; ein Entwurf mit falscher Form (kein Objekt, keine Liste) gibt eine leere oder
 * kürzere Liste statt eines Fehlers — das Formular zeigt die Form ohnehin am Feld.
 */
import { kurzText, type SchrittAnhang, schrittAnhang } from './ablauf-schritt';
import { istObjekt, type Roh, text } from './roh';

/** Ein Pfeil zum nächsten Schritt. `ziel` `''`: der Lauf endet hier ohne `ende`-Schritt. */
export interface FolgePfeil {
  readonly ziel: string;
  /** `weiter` (regulär), `regel` (eine Regel der Verzweigung), `fehler` (`bei_fehler`), seit AS-3a
   *  `wahl` (eine Schnellantwort) und `freitext` (getippter Text). */
  readonly art: 'weiter' | 'regel' | 'fehler' | 'wahl' | 'freitext';
  /** Nur `wahl`: die Beschriftung der Schnellantwort (Deutsch, sonst ihre Kennung). */
  readonly label?: string;
  /** Nur `regel`: die Bedingungen, wie der Treiber sie liest (`sonst` gilt vor allem anderen). */
  readonly sonst?: boolean;
  readonly wennTeil?: string;
  readonly wennGewaehlt?: string;
  /** AS-3c: die Bedingung `wenn_wert` — übersetzt zusammengesetzt erst in der Anzeige. */
  readonly wennWert?: { readonly quelle: string; readonly vergleich: string; readonly wert: string };
  /** AS-7b: die Bedingung `wenn_seite` — die Muster, mit Komma verbunden. */
  readonly wennSeite?: string;
  /** Nur `regel` einer Verzweigung: keine Regel greift (oder es gibt keine) — der Lauf läuft aus. */
  readonly keineGreift?: boolean;
  /** Das Ziel ist ein Schritt dieses Ablaufs (oder `''`). */
  readonly bekannt: boolean;
}

export interface FolgeZeile {
  /** Die Stelle in `schritte` (0…) — eindeutig auch bei doppelten Kennungen. */
  readonly nr: number;
  readonly id: string;
  readonly typ: string;
  /** AS-2c: das UI-Modul eines `modul`-Schritts (für den Verweis auf seine Seite); sonst leer. */
  readonly modul: string;
  /** Paket B (Plan 2026-11-20): was am Schritt hängt — Werkzeug, UI-Modul, Flow, die Werkzeuge der
   *  KI, die Zielseite (`ablauf-schritt.ts`). Fehlt, wo nichts hängt. */
  readonly anhang?: SchrittAnhang;
  /** U1 (Review Studio): die ersten Wörter des Texts — was die Person an diesem Schritt liest. Fehlt
   *  ohne Text. */
  readonly kurz?: string;
  readonly pfeile: readonly FolgePfeil[];
}

/** Wo der Treiber `bei_fehler` nimmt — wie `pruefung.MIT_BEI_FEHLER` und `x-nur-bei` am Feld. */
const MIT_BEI_FEHLER: ReadonlySet<string> = new Set(['modul', 'werkzeug', 'agent', 'auftrag']);

/** Die Zeilen der Schrittfolge eines Ablaufs (`AblaufArea`) im Entwurf. */
export function schrittFolge(ablauf: unknown): FolgeZeile[] {
  const roh = istObjekt(ablauf) ? ablauf['schritte'] : null;
  if (!Array.isArray(roh)) return [];
  const schritte = roh.map((s) => (istObjekt(s) ? s : {}));
  const ids = new Set(schritte.map((s) => text(s['id'])));
  const bekannt = (ziel: string): boolean => ziel === '' || ids.has(ziel);
  return schritte.map((s, nr) => {
    const typ = text(s['typ']);
    const pfeile: FolgePfeil[] = [];
    if (typ !== 'ende') {
      pfeile.push(...regulaer(s, typ, schritte[nr + 1]).map((p) => ({ ...p, bekannt: bekannt(p.ziel) })));
      const fehler = text(s['bei_fehler']);
      if (fehler && MIT_BEI_FEHLER.has(typ)) pfeile.push({ ziel: fehler, art: 'fehler', bekannt: bekannt(fehler) });
    }
    const anhang = schrittAnhang(s);
    const kurz = kurzText(s);
    return { nr, id: text(s['id']), typ, modul: typ === 'modul' ? text(s['modul']) : '',
             ...(anhang ? { anhang } : {}), ...(kurz ? { kurz } : {}), pfeile };
  });
}

function wertText(w: Roh): { quelle: string; vergleich: string; wert: string } {
  return { quelle: text(w['quelle']), vergleich: text(w['vergleich']), wert: text(w['wert']) };
}

/** AS-3a: wie `pruefung.mit_wahl` — an `nachricht` und `modul` entscheidet die Wahl. */
function wahlPfeile(s: Roh, typ: string): Omit<FolgePfeil, 'bekannt'>[] | null {
  if (typ !== 'nachricht' && typ !== 'modul') return null;
  const optionen = Array.isArray(s['optionen']) ? s['optionen'].filter(istObjekt) : [];
  const freitext = istObjekt(s['freitext']) ? s['freitext'] : null;
  if (!optionen.length && !freitext) return null;
  const pfeile: Omit<FolgePfeil, 'bekannt'>[] = optionen.map((o) => {
    const label = istObjekt(o['label']) ? text(o['label']['de']) : '';
    return { ziel: text(o['ziel']), art: 'wahl' as const, label: label || text(o['id']) };
  });
  if (freitext) pfeile.push({ ziel: text(freitext['ziel']), art: 'freitext' });
  return pfeile;
}

function regulaer(s: Roh, typ: string, folgender: Roh | undefined): Omit<FolgePfeil, 'bekannt'>[] {
  const wahl = wahlPfeile(s, typ);
  if (wahl) return wahl;
  const weiter = s['weiter'];
  if (typ === 'verzweigung') {
    const liste: readonly unknown[] = Array.isArray(weiter) ? weiter : [];
    // Befund 16: wie `treiber._waehle` — die erste Regel mit `sonst` springt, dahinter liest niemand
    const erstesSonst = liste.findIndex((r) => istObjekt(r) && text(r['sonst']) !== '');
    const gelesen = erstesSonst < 0 ? liste : liste.slice(0, erstesSonst + 1);
    const regeln: Omit<FolgePfeil, 'bekannt'>[] = gelesen.map((r: unknown) => {
      const regel = istObjekt(r) ? r : {};
      const sonst = text(regel['sonst']);
      return {
        // wie `treiber._waehle`: eine `sonst`-Regel springt dorthin, auch wenn sie (falsch,
        // die Prüfung meldet es) zusätzlich `dann` trägt
        ziel: sonst || text(regel['dann']),
        art: 'regel' as const,
        ...(sonst ? { sonst: true } : {}),
        ...(text(regel['wenn_teil']) ? { wennTeil: text(regel['wenn_teil']) } : {}),
        ...(text(regel['wenn_gewaehlt']) ? { wennGewaehlt: text(regel['wenn_gewaehlt']) } : {}),
        ...(istObjekt(regel['wenn_wert']) ? { wennWert: wertText(regel['wenn_wert']) } : {}),
        ...(Array.isArray(regel['wenn_seite']) && regel['wenn_seite'].length
          ? { wennSeite: regel['wenn_seite'].map(text).filter(Boolean).join(', ') } : {}),
      };
    });
    // Eine Verzweigung, bei der keine Regel greift, läuft aus (`_waehle(...) or ""`).
    if (typ === 'verzweigung' && !regeln.some((r) => r.sonst)) {
      regeln.push({ ziel: '', art: 'regel', keineGreift: true });
    }
    return regeln;
  }
  return [{ ziel: (Array.isArray(weiter) ? '' : text(weiter)) || text(folgender?.['id']), art: 'weiter' }];
}
