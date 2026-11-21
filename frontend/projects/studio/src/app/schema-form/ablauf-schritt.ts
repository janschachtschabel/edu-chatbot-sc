/**
 * Paket B/D (Plan 2026-11-20): was an einem Ablaufschritt hängt — das Werkzeug, das UI-Modul, der
 * Kestra-Flow, die Werkzeuge eines KI-Abschnitts oder die Zielseite — und sein Kurztext.
 *
 * Eine Stelle für alle, die es zeigen: Ablaufbild, Schrittfolge, „Verwendet“ und die Liste der
 * Schritte. Gezählt wird nur, was bei der ART des Schritts wirkt: ein liegen gebliebenes `werkzeug`
 * an einer Nachricht ist kein Anhang (das Formular zeigt es dort als Restwert). Rein, ohne Angular.
 */
import type { StudioLanguageService } from '../i18n/studio-language.service';
import { istObjekt, text as rohText } from './roh';

/** `ki`: die Werkzeuge eines KI-Abschnitts — im Bild mit der Marke der Werkzeuge. */
export type AnhangArt = 'werkzeug' | 'modul' | 'flow' | 'ki' | 'seite';

export interface SchrittAnhang {
  readonly art: AnhangArt;
  /** Kurz, für Kasten und Liste: der Flow ohne Namensraum, eine volle Adresse als Pfad; bei `ki` leer. */
  readonly name: string;
  /** Ungekürzt: der Flow mit Namensraum, die ganze Adresse, die Werkzeuge der KI mit Komma. */
  readonly voll: string;
  /** Nur `ki`: die Werkzeuge des Abschnitts. */
  readonly werkzeuge?: readonly string[];
  /** Nur `flow`: der Schritt schreibt ins Repository (`repo_schreibt`). */
  readonly schreibt?: true;
}

type Sprache = Pick<StudioLanguageService, 't' | 'plural'>;

const KURZ_ZEICHEN = 60;

/** Für die Anzeige ohne Rand-Leerzeichen. */
const text = (wert: unknown): string => rohText(wert).trim();

/** Der Rechner einer vollen Adresse, sonst `''` — ein Pfad (`/home/`) hat keinen. */
export function adressRechner(adresse: string): string {
  return volleAdresse(adresse)?.host ?? '';
}

function volleAdresse(adresse: string): URL | null {
  if (!/^https?:\/\//i.test(adresse)) return null;
  try {
    return new URL(adresse);
  } catch {
    return null;   // keine Adresse (etwa „https://“ allein) — sie steht dann als Text da, wie getippt
  }
}

/** Was am Schritt hängt, oder `null`. */
export function schrittAnhang(schritt: unknown): SchrittAnhang | null {
  if (!istObjekt(schritt)) return null;
  switch (text(schritt['typ'])) {
    case 'werkzeug':
      return einfach('werkzeug', text(schritt['werkzeug']));
    case 'modul':
      return einfach('modul', text(schritt['modul']));
    case 'auftrag': {
      const flow = text(schritt['flow']);
      if (!flow) return null;
      const kurz = flow.slice(flow.lastIndexOf('/') + 1) || flow;
      return { art: 'flow', name: kurz, voll: flow, ...(schritt['repo_schreibt'] === true ? { schreibt: true } : {}) };
    }
    case 'agent': {
      const agent = istObjekt(schritt['agent']) ? schritt['agent'] : {};
      const werkzeuge = (Array.isArray(agent['werkzeuge']) ? agent['werkzeuge'] : []).map(text).filter(Boolean);
      return { art: 'ki', name: '', voll: werkzeuge.join(', '), werkzeuge };
    }
    case 'seite': {
      const url = text(schritt['url']);
      if (!url) return null;
      const adresse = volleAdresse(url);
      const pfad = adresse ? `${adresse.pathname}${adresse.search}` : url;
      // ohne Pfad sagt der Rechner mehr als „/“
      return { art: 'seite', name: adresse && pfad === '/' ? adresse.host : pfad, voll: url };
    }
    default:
      return null;
  }
}

function einfach(art: AnhangArt, name: string): SchrittAnhang | null {
  return name ? { art, name, voll: name } : null;
}

/** Der Anhang kurz, wie er im Kasten und in der Liste der Schritte steht. */
export function anhangKurz(anhang: SchrittAnhang, lang: Sprache): string {
  return anhang.art === 'ki' ? lang.plural('ablaufBild.ki', anhang.werkzeuge?.length ?? 0) : anhang.name;
}

/** … und ausgeschrieben, für Tooltip, Screenreader und die Textliste der Schrittfolge. */
export function anhangVoll(anhang: SchrittAnhang, lang: Sprache): string {
  const name = anhang.art === 'ki'
    ? [anhangKurz(anhang, lang), anhang.voll && `(${anhang.voll})`].filter(Boolean).join(' ')
    : anhang.voll;
  return anhang.schreibt ? `${name}, ${lang.t('ablaufBild.schreibt')}` : name;
}

/**
 * Die ersten Wörter des Texts eines Schritts — Deutsch, sonst die erste Sprache (der Text ist je
 * Sprache gepflegt), Umbrüche geglättet, an der Wortgrenze gekürzt.
 */
export function kurzText(schritt: unknown): string {
  const roh = istObjekt(schritt) ? schritt['text'] : null;
  const ganz = (istObjekt(roh) ? text(roh['de']) || Object.values(roh).map(text).find(Boolean) || '' : text(roh))
    .replace(/\s+/g, ' ');
  if (ganz.length <= KURZ_ZEICHEN) return ganz;
  const schnitt = ganz.lastIndexOf(' ', KURZ_ZEICHEN);
  return `${ganz.slice(0, schnitt > 0 ? schnitt : KURZ_ZEICHEN).trimEnd()}…`;
}
