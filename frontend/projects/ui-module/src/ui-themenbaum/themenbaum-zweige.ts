/**
 * Regeln des Themenbaums für Kinder und Nachladen (Paket U1-h, Plan §18 H-11) — ohne Angular,
 * damit die Komponente nur Darstellung und Bedienung trägt.
 *
 * **Format (Plan 2026-12-25, EF-C):** Block-Daten und Zweige sind Bäume v2 (`_baum/baum-format.ts`).
 * {@link lies} bindet die Angaben (`boerdi.knoten[key]`) gleich an ihren Punkt: ein `key` gilt nur in
 * SEINER Antwort, jeder Zweig beginnt wieder bei `k1`. Der Zustand gilt deshalb je `nodeId`.
 *
 * **Bekannt oder unbekannt.** Der Server holt je Abruf zwei Ebenen (`depth: 2`): Ein Knoten, der
 * als Knoten einer Antwort kam (erste Ebene des Blocks oder eines nachgeladenen Zweigs), bringt
 * seine Kinder mit — fehlen sie, hat er keine. Ein Kind dieser Knoten (zweite Ebene) kam ohne
 * eigene Kinder: ob es Unterthemen hat, weiß erst ein neuer Abruf. Gekürzte Zweige (`mehr`)
 * zeigen die mitgelieferten Kinder und laden beim Aufklappen die volle Liste.
 *
 * **Erst prüfen, dann zeichnen (Nutzer 25.12.2026).** Mitgelieferte Kinder sagen nicht, ob sie selbst Kinder
 * haben. Alle bekamen deshalb ein Auf/Zu-Zeichen, und ein Blatt verriet sich erst beim Anklicken: das Zeichen
 * verschwand, der Pfeil wurde länger. Jetzt lädt auch ein Knoten mit bekannten Kindern beim Aufklappen still
 * seinen Zweig (`prueft`). Die Kinder stehen sofort da und sind bedienbar; Ast, Pfeil und Zeichen fehlen
 * ihnen (`ungewiss`), bis feststeht, welche Form stimmt. Dauert das zu lange (`zeigen`) oder scheitert es
 * (`ungeprueft`, ohne Meldung: es fehlt ja nichts), gelten alle als aufklappbar.
 *
 * **Grenze:** bis {@link HOECHSTE_EBENE}; tiefer lädt und zeigt der Baum nichts (Einrückung bei
 * 320 px), „In edu-sharing öffnen“ zeigt dann alles. Auch mitgelieferte Kinder eines Knotens auf dieser
 * Ebene bleiben verborgen (Review U1-h, Befund 6).
 *
 * **Nicht lesbar (N5):** Der Server kennzeichnet einen Knoten, dessen Unterthemen er gerade nicht
 * lesen konnte (`nicht_lesbar: "ausfall"`) oder mit dieser Anmeldung nicht lesen durfte
 * (`"gesperrt"`). Ohne das Kennzeichen sähe er aus wie ein Thema ohne Unterthemen. Bei einem Ausfall
 * lädt das Aufklappen neu — auch auf der ersten Ebene, deren Kinder sonst als bekannt gelten.
 * Abgelehnt bleibt abgelehnt: kein Auf/Zu, kein Abruf — bis ein neuer Baum kommt, auch nach einem
 * Wechsel der Anmeldung. Dasselbe gilt, wenn erst das Aufklappen die Ablehnung meldet
 * (leere `collection`, `boerdi.nicht_lesbar: "gesperrt"`). Auf der tiefsten Ebene steht kein Hinweis: dort
 * zeigt der Baum ohnehin keine Unterthemen.
 *
 * **Kreise:** Kommt in einem nachgeladenen Zweig ein Vorfahr wieder vor (Sammlungen können sich
 * im Repositorium gegenseitig enthalten), steht er dort als Blatt — sonst wüchse der Baum ohne
 * Ende, weil der Zustand je Kennung gilt (Review U1-h, Befund 4).
 */

import type { BoerdiAngaben, EntwurfDaten, PunktAngaben } from '../_baum/baum-format';

/** Ein gelesener Punkt: Kennung und Titel aus dem Baum v2, dazu die Angaben zu seinem `key`. */
export interface ThemenbaumPunkt {
  readonly nodeId: string;
  readonly title: string;
  readonly angaben: PunktAngaben;
  /** Nur mitgelieferte Unterthemen (erste Ebene einer Antwort). */
  readonly subcollections?: readonly ThemenbaumPunkt[];
}

/** Tiefste sichtbare Ebene; bis zu ihr wird nachgeladen. */
export const HOECHSTE_EBENE = 8;

/** Zustand eines Zweigs je Knoten-Kennung. `nochmal: false` nach 403 (hier nicht angeboten);
 *  `gedrosselt` nach 429 (zu viele Anfragen — eigener Text, neuer Versuch erlaubt); `gesperrt`,
 *  wenn das Aufklappen meldet, dass das Repository den Zweig mit dieser Anmeldung nicht herausgibt;
 *  `ungeprueft`, wenn nur das Prüfen vollständig mitgelieferter Kinder scheiterte. */
export type ZweigZustand =
  | { readonly status: 'laedt'; readonly zeigen?: boolean }
  | { readonly status: 'prueft'; readonly zeigen?: boolean }
  | { readonly status: 'ungeprueft' }
  | { readonly status: 'gesperrt' }
  | { readonly status: 'fehler'; readonly nochmal: boolean; readonly gedrosselt?: boolean }
  | { readonly status: 'fertig'; readonly knoten: readonly ThemenbaumPunkt[]; readonly mehr: boolean };

/** Ein sichtbarer Eintrag. `pfad` = Positionen ab der Wurzel (`"0"`, `"0-1"`, `"0-1-2"` …). */
export interface Eintrag {
  readonly pfad: string;
  readonly knoten: ThemenbaumPunkt;
  readonly ebene: number;
  readonly eltern: string | null;
  readonly posinset: number;
  readonly setsize: number;
  /** Hat Kinder oder kann sie laden — dann trägt der Eintrag `aria-expanded`. */
  readonly aufklappbar: boolean;
  /** Aufklappen lädt (noch nicht geladen, lädt gerade nicht, nicht gesperrt, nicht zu tief). */
  readonly ladbar: boolean;
  /** Das Laden prüft nur: die Kinder sind vollständig mitgeliefert, offen ist, welche selbst Kinder haben. */
  readonly nurPruefen: boolean;
  readonly zustand: 'laedt' | 'fehler' | 'gedrosselt' | 'leer' | 'ungelesen' | 'gesperrt' | null;
  readonly nochmal: boolean;
  /** „weitere“: der Zweig ist gekürzt. */
  readonly mehr: boolean;
  /** Ob er selbst Unterthemen hat, wird gerade geprüft — noch ohne Ast, Pfeil und Zeichen zeichnen. */
  readonly ungewiss: boolean;
  /** Nur bei offenen Einträgen gefüllt. */
  readonly kinder: readonly Eintrag[];
}

/** Die Kinder eines Knotens: nachgeladen, mitgeliefert (nur bei bekannten) oder keine; dazu,
 *  ob deren eigene Kinder bekannt sind. */
export function kinderVon(
  knoten: ThemenbaumPunkt, bekannt: boolean, zweig: ZweigZustand | undefined,
): { readonly liste: readonly ThemenbaumPunkt[]; readonly bekannt: boolean } {
  if (zweig?.status === 'fertig') return { liste: zweig.knoten, bekannt: true };
  return { liste: bekannt ? knoten.subcollections ?? [] : [], bekannt: false };
}

/** Wo eine Liste im Baum steht: Ebene, Pfad des Elternknotens, ob die Kinder ihrer Knoten
 *  bekannt sind, und die Kennungen der Vorfahren (Kreise). */
interface Ort {
  readonly ebene: number;
  readonly eltern: string | null;
  readonly bekannt: boolean;
  readonly vorfahren: ReadonlySet<string>;
  readonly ungewiss?: boolean;
}

const WURZEL: Ort = { ebene: 1, eltern: null, bekannt: true, vorfahren: new Set() };

function zustandVon(
  zweig: ZweigZustand | undefined, leer: boolean, knoten: ThemenbaumPunkt, tiefer: boolean,
): Eintrag['zustand'] {
  if (zweig?.status === 'laedt') return 'laedt';
  if (zweig?.status === 'fehler') return zweig.gedrosselt ? 'gedrosselt' : 'fehler';
  if (zweig?.status === 'gesperrt') return 'gesperrt';
  if (zweig?.status === 'fertig') return leer ? 'leer' : null;
  // Noch nichts nachgeladen: es gilt, was der Server am Knoten gemeldet hat (N5) — nur, wo der
  // Baum Unterthemen zeigen könnte („Aufklappen lädt neu“ wäre auf der tiefsten Ebene falsch).
  if (!tiefer) return null;
  const { nicht_lesbar } = knoten.angaben;
  if (nicht_lesbar === 'gesperrt') return 'gesperrt';
  return nicht_lesbar === 'ausfall' ? 'ungelesen' : null;
}

/** Der sichtbare Baum ab einer Liste. */
export function ebenen(
  liste: readonly ThemenbaumPunkt[], offen: ReadonlySet<string>, zweige: ReadonlyMap<string, ZweigZustand>,
  ort: Ort = WURZEL,
): Eintrag[] {
  const { ebene, eltern, bekannt, vorfahren, ungewiss = false } = ort;
  return liste.map((knoten, i) => {
    const pfad = eltern === null ? `${i}` : `${eltern}-${i}`;
    const lage = { pfad, knoten, ebene, eltern, posinset: i + 1, setsize: liste.length, ungewiss };
    if (vorfahren.has(knoten.nodeId)) {
      // Ein Vorfahr im eigenen Zweig: ein Blatt, sonst klappte er sich selbst endlos auf.
      return { ...lage, aufklappbar: false, ladbar: false, nurPruefen: false, zustand: null, nochmal: false, mehr: false, kinder: [] };
    }
    const zweig = zweige.get(knoten.nodeId);
    const geladen = zweig?.status === 'fertig' ? zweig : null;
    const kinder = kinderVon(knoten, bekannt, zweig);
    const mehr = geladen ? geladen.mehr : knoten.angaben.mehr === true;
    // Kein Abruf: hier nicht angeboten (403 u. a.) oder nicht zugänglich (N5).
    const gesperrt = (zweig?.status === 'fehler' && !zweig.nochmal) || zweig?.status === 'gesperrt'
      || (!zweig && knoten.angaben.nicht_lesbar === 'gesperrt');
    const tiefer = ebene < HOECHSTE_EBENE;
    // N5: nach einem Ausfall lohnt ein neuer Versuch, auch wenn die Kinder sonst als bekannt gelten.
    const unvollstaendig = !bekannt || mehr || knoten.angaben.nicht_lesbar === 'ausfall';
    const nurPruefen = !unvollstaendig && kinder.liste.length > 0 && ebene + 1 < HOECHSTE_EBENE;
    const kannLaden = !geladen && !gesperrt && tiefer && zweig?.status !== 'ungeprueft' && (unvollstaendig || nurPruefen);
    const laeuft = zweig?.status === 'laedt' || zweig?.status === 'prueft';
    const aufklappbar = tiefer && (kinder.liste.length > 0 || kannLaden);
    return {
      ...lage,
      aufklappbar,
      ladbar: kannLaden && !laeuft,
      nurPruefen,
      zustand: zustandVon(zweig, !kinder.liste.length, knoten, tiefer),
      nochmal: zweig?.status === 'fehler' && zweig.nochmal,
      mehr,
      kinder: aufklappbar && offen.has(knoten.nodeId)
        ? ebenen(kinder.liste, offen, zweige, {
          ebene: ebene + 1, eltern: pfad, bekannt: kinder.bekannt, vorfahren: new Set(vorfahren).add(knoten.nodeId),
          ungewiss: laeuft && !zweig.zeigen && ebene + 1 < HOECHSTE_EBENE,
        })
        : [],
    };
  });
}

/** Alle sichtbaren Einträge in Lesereihenfolge — seit U2 aus dem gemeinsamen Baum-Kern. */
export { flach } from '../_baum/baum-tasten';

/** Block-Daten oder ein nachgeladener Zweig: die Angaben im Kopf (`boerdi`) und die Punkte mit ihren
 *  Angaben — `punkte: null`, wenn die Antwort keine Liste trägt. Unbrauchbare Einträge fallen weg,
 *  Unterthemen ebenso. */
export function lies(roh: object): { readonly kopf: BoerdiAngaben; readonly punkte: ThemenbaumPunkt[] | null } {
  const { metadata, collection } = roh as Partial<EntwurfDaten>;
  const kopf = metadata?.generation?.boerdi ?? {};
  const punkte = (liste: readonly unknown[]): ThemenbaumPunkt[] => liste.flatMap((wert) => {
    const { key, title, nodeId, subcollections } = (wert ?? {}) as Partial<EntwurfDaten['collection'][number]>;
    if (typeof key !== 'string' || typeof title !== 'string' || typeof nodeId !== 'string') return [];
    return [{
      nodeId, title, angaben: kopf.knoten?.[key] ?? {},
      ...(Array.isArray(subcollections) ? { subcollections: punkte(subcollections) } : {}),
    }];
  });
  return { kopf, punkte: Array.isArray(collection) ? punkte(collection) : null };
}
