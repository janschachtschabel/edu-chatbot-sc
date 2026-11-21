/**
 * AS-2b (Plan 2026-11-09): die Geometrie des Ablaufbilds aus der Schrittfolge (`ablauf-folge.ts`).
 *
 * Je Schritt ein Kasten untereinander, in der Reihenfolge der Liste. Der Weg zum folgenden Schritt
 * ist eine gerade Linie; Sprünge, Regeln einer Verzweigung und „bei Fehler“ sind Bögen rechts
 * daneben. Ein Pfeil auf ein Ziel, das es nicht gibt, hat keinen Bogen — sein Kasten ist markiert.
 * Rein, ohne Angular; die Komponente zeichnet nur.
 *
 * Paket B (Plan 2026-11-20): der Kasten trägt zwei Zeilen — die Kennung, darunter die Art und was am
 * Schritt hängt. Bögen, die sich in der Höhe nicht berühren, teilen sich eine Spur.
 *
 * Bild-Nachtrag (Plan 2026-11-20): alle Bögen zugleich waren bei 40 Schritten eine Wand aus Linien.
 * Jetzt trägt der Kasten seine Ziele selbst (`ablauf-wege.ts`) und die Zahl der Schritte, die
 * hierher springen; `linien` (alle Bögen) zeichnet die Komponente nur noch auf Wunsch, sonst die
 * Wege EINES Schritts (`wegeVon`). Gerade ist der Weg zum folgenden Schritt auch dann, wenn eine
 * Schnellantwort oder Regel dorthin führt — der Ablauf liest sich von oben nach unten. Ein Schritt,
 * den nur Sprünge erreichen, beginnt einen Zweig: vor ihm ist mehr Abstand.
 *
 * Review Studio (Plan 2026-11-20), Befund 4: die Maße standen in Pixeln, die Schrift der Kästen in
 * `rem` — wer die Grundschrift des Browsers größer stellt, sah Text aus den Kästen laufen (SC 1.4.4).
 * Jetzt rechnet `masse(faktor)` alle Längen aus der Grundschrift; die Komponente liest sie einmal.
 * Dazu trägt der Kasten, was die Person am Schritt liest (`kurz`), ob er der Start oder ein Ende
 * ist und ob der Lauf hier ausläuft (`endet`, Befund 5).
 */
import type { FolgeZeile } from './ablauf-folge';
import type { SchrittAnhang } from './ablauf-schritt';
import { type Endet, type KastenZiel, schrittZiele, zielPlan, type ZielWeg } from './ablauf-wege';

export const KASTEN_B = 320;
/** Die Höhe des Kopfs (was man liest, darunter Art, Kennung, Anhang) — ein Kasten ohne Ziele ist genau so hoch. */
export const KASTEN_H = 50;
/** Eine Zeile Ziele im Kasten: der Knopf (24 px, SC 2.5.8) und sein Abstand. */
export const ZIEL_H = 28;
/** Zusätzlicher Abstand vor dem Beginn eines Zweigs. */
export const ZWEIG = 14;
export const RAND = 8;
export const SPUR = 14;

/** Alle Längen des Bilds — bei 16 px Grundschrift die Grundmaße, sonst im selben Verhältnis. */
export interface Masse {
  readonly kastenB: number;
  readonly kastenH: number;
  readonly zielH: number;
  /** Der Abstand zwischen zwei Zeilen Ziele — `zielH` ist Knopf und Abstand zusammen. */
  readonly zielAbstand: number;
  readonly zielFuss: number;
  readonly abstand: number;
  readonly zweig: number;
  readonly rand: number;
  readonly spur: number;
  /** Platz für die Beschriftungen rechts der Bögen. */
  readonly beschriftung: number;
  /** Ein Bogen verlässt den Kasten über der Mitte und kommt unter ihr an — Anfang und Pfeilspitze
   *  lägen sonst aufeinander. */
  readonly versatz: number;
  /** Zeilenhöhe der Beschriftungen an den Bögen. */
  readonly zeile: number;
}

const GRUND: Masse = {
  kastenB: KASTEN_B, kastenH: KASTEN_H, zielH: ZIEL_H, zielAbstand: 4, zielFuss: 2, abstand: 20, zweig: ZWEIG,
  rand: RAND, spur: SPUR, beschriftung: 190, versatz: 7, zeile: 13,
};

/** Die Maße für eine Grundschrift von `faktor` × 16 px — auf ganze Pixel gerundet. */
export function masse(faktor = 1): Masse {
  if (faktor === 1) return GRUND;
  return Object.fromEntries(
    Object.entries(GRUND).map(([name, wert]) => [name, Math.round(wert * faktor)])) as unknown as Masse;
}

/** Der Faktor aus der Schriftgröße der Wurzel (`getComputedStyle(…).fontSize`, „20px“); was sich
 *  nicht lesen lässt, zählt als 16 px. */
export function schriftFaktor(schriftgroesse: string): number {
  const px = Number.parseFloat(schriftgroesse);
  return Number.isFinite(px) && px > 0 ? px / 16 : 1;
}

export interface Kasten {
  readonly nr: number;
  readonly id: string;
  readonly typ: string;
  /** U1: die ersten Wörter des Texts am Schritt — `''` ohne Text. */
  readonly kurz: string;
  /** U2: der erste Schritt — dort beginnt jeder Lauf. */
  readonly start: boolean;
  /** U2: ein `ende`-Schritt. */
  readonly ende: boolean;
  /** Befund 5: der Lauf kann hier auslaufen, ohne ein Ende zu erreichen. */
  readonly endet: Endet | null;
  readonly x: number;
  readonly y: number;
  readonly breite: number;
  readonly hoehe: number;
  /** Ein Pfeil des Schritts zeigt auf ein Ziel, das es nicht gibt. */
  readonly unbekannt: boolean;
  /** Paket B: was am Schritt hängt (Werkzeug, UI-Modul, Flow, Werkzeuge der KI, Seite). */
  readonly anhang: SchrittAnhang | null;
  /** Der gerade Weg zum folgenden Schritt, mit den Pfeilen, die ihn gehen; sonst `null`. */
  readonly naechster: KastenZiel | null;
  /** Alle übrigen Ziele des Schritts — „bei Fehler“ zuletzt. */
  readonly ziele: readonly KastenZiel[];
  /** Was davon im Kasten steht: die gewöhnlichen Ziele, der Fehlerweg, und wie viele „+n“ verbirgt. */
  readonly sichtbar: readonly KastenZiel[];
  readonly fehlerZiel: KastenZiel | null;
  readonly mehr: number;
  readonly aufklappbar: boolean;
  /** Die Stellen der Schritte, die hierher SPRINGEN — ohne den geraden Weg von oben. */
  readonly von: readonly number[];
  /** Nur Sprünge führen hierher (oder nichts): der Schritt beginnt einen Zweig. */
  readonly zweig: boolean;
}

export interface Linie {
  readonly von: number;
  readonly nach: number;
  readonly art: ZielWeg['art'];
  /** Der Weg zum folgenden Schritt — eine gerade Linie statt eines Bogens. */
  readonly gerade: boolean;
  /** Die Spur eines Bogens (0…); bei geraden Linien 0. Zwei Bögen teilen eine Spur nur, wenn
   *  zwischen ihnen mindestens ein Kasten liegt — sie überdecken sich also nie. */
  readonly spur: number;
  readonly bedingung?: ZielWeg['bedingung'];
  /** Der Wert der Bedingung (Wahl oder Teil) des ERSTEN Pfeils dieses Wegs; sonst leer. */
  readonly beschriftung: string;
}

/** Ein Weg des Schritts, dessen Wege das Bild gerade zeigt. */
export interface Weg {
  readonly von: number;
  readonly nach: number;
  /** `aus`: vom Schritt weg; `ein`: ein anderer Schritt springt hierher. */
  readonly richtung: 'aus' | 'ein';
  readonly fehler: boolean;
  readonly gerade: boolean;
  readonly spur: number;
}

export interface Bild {
  readonly kaesten: readonly Kasten[];
  /** Je Schritt und Ziel EINE Linie (der Fehlerweg für sich) — alle Wege des Ablaufs. */
  readonly linien: readonly Linie[];
  /** Die Spuren aller Bögen zusammen. */
  readonly spuren: number;
  /** Die Breite mit allen Bögen … */
  readonly breite: number;
  /** … und die für die Wege eines einzelnen Schritts (der mit den meisten Wegen gibt das Maß). */
  readonly breiteWege: number;
  readonly hoehe: number;
  /** Die Maße, mit denen gerechnet wurde — die Komponente zeichnet mit denselben. */
  readonly masse: Masse;
}

const KEINE: ReadonlySet<number> = new Set();

/** `offen`: die Stellen der Kästen, deren Ziele aufgeklappt sind („+n“); `m`: die Maße (Befund 4). */
export function bildAus(folge: readonly FolgeZeile[], offen: ReadonlySet<number> = KEINE, m: Masse = GRUND): Bild {
  const index = new Map<string, number>();
  // wie der Treiber (`{s.id: i …}`): bei doppelten Kennungen gilt die letzte — die Prüfung meldet sie
  for (const z of folge) if (z.id) index.set(z.id, z.nr);
  const ziele = folge.map((z) => schrittZiele(z, index));
  const von: number[][] = folge.map(() => []);
  ziele.forEach((s, nr) => {
    for (const z of s.ziele) if (z.nach !== null && z.nach !== nr && !von[z.nach].includes(nr)) von[z.nach].push(nr);
  });

  let y = m.rand;
  const kaesten: Kasten[] = folge.map((z, nr) => {
    const s = ziele[nr];
    const fehler = s.ziele.find((ziel) => ziel.fehler) ?? null;
    const normale = s.ziele.filter((ziel) => !ziel.fehler);
    const plan = zielPlan(normale.length, fehler !== null, offen.has(nr), s.endet !== null);
    const zweig = nr > 0 && ziele[nr - 1].naechster === null;
    if (zweig) y += m.zweig;
    const hoehe = m.kastenH + (plan.zeilen ? plan.zeilen * m.zielH + m.zielFuss : 0);
    const kasten: Kasten = {
      nr: z.nr, id: z.id, typ: z.typ, kurz: z.kurz ?? '', start: nr === 0, ende: z.typ === 'ende', endet: s.endet,
      x: m.rand, y, breite: m.kastenB, hoehe,
      unbekannt: z.pfeile.some((p) => p.ziel !== '' && !p.bekannt),
      anhang: z.anhang ?? null,
      naechster: s.naechster, ziele: s.ziele,
      sichtbar: normale.slice(0, plan.zeigen), fehlerZiel: plan.fehler ? fehler : null,
      mehr: plan.mehr, aufklappbar: plan.aufklappbar,
      von: von[nr], zweig,
    };
    y += hoehe + m.abstand;
    return kasten;
  });

  const linien: Linie[] = [];
  // je Spur die belegten Abschnitte (oberster, unterster Kasten)
  const belegt: [number, number][][] = [];
  const spurFuer = (a: number, b: number): number => {
    const [oben, unten] = a < b ? [a, b] : [b, a];
    let spur = belegt.findIndex((abschnitte) => abschnitte.every(([o, u]) => unten < o || oben > u));
    if (spur < 0) spur = belegt.push([]) - 1;
    belegt[spur].push([oben, unten]);
    return spur;
  };
  ziele.forEach((s, nr) => {
    if (s.naechster) linien.push(linie(nr, s.naechster, true, 0));
    for (const z of s.ziele) if (z.nach !== null) linien.push(linie(nr, z, false, spurFuer(nr, z.nach)));
  });

  const breiteMit = (spuren: number): number => m.rand + m.kastenB + (spuren + 1) * m.spur + m.beschriftung;
  return {
    kaesten, linien, spuren: belegt.length,
    breite: breiteMit(belegt.length),
    breiteWege: breiteMit(Math.max(0, ...kaesten.map(spurenVon))),
    hoehe: Math.max(y - m.abstand, m.rand + m.kastenH) + m.rand,
    masse: m,
  };
}

function linie(von: number, ziel: KastenZiel, gerade: boolean, spur: number): Linie {
  const [erster] = ziel.wege;
  return { von, nach: ziel.nach!, art: erster.art, gerade, spur,
           ...(erster.bedingung ? { bedingung: erster.bedingung } : {}), beschriftung: erster.beschriftung };
}

/** Die Spuren der Wege eines Schritts: innen die Wege herein, daneben die hinaus, außen der Fehlerweg. */
function spurPlan(kasten: Kasten): { hinaus: number; fehler: number; anzahl: number } {
  const bekannt = kasten.ziele.filter((z) => z.nach !== null);
  const herein = kasten.von.length ? 1 : 0;
  const hinaus = bekannt.some((z) => !z.fehler) ? 1 : 0;
  const fehler = bekannt.some((z) => z.fehler) ? 1 : 0;
  return { hinaus: herein, fehler: herein + hinaus, anzahl: herein + hinaus + fehler };
}

/** So viele Spuren brauchen die Wege dieses Schritts — höchstens drei. */
export function spurenVon(kasten: Kasten): number {
  return spurPlan(kasten).anzahl;
}

/**
 * Die Wege EINES Schritts: hinaus der gerade Weg und je Ziel ein Bogen, herein je Schritt, der
 * hierher springt. Wege, die am selben Kasten enden oder beginnen, teilen sich eine Spur und lesen
 * sich als ein Stamm mit Ästen: alle herein die innerste, alle hinaus die daneben — elf Sprünge aus
 * einer Verzweigung wären sonst elf Linien nebeneinander. Der Fehlerweg (gestrichelt) hat seine
 * eigene, damit seine Strichelung nicht im Stamm verschwindet.
 */
export function wegeVon(bild: Bild, nr: number): Weg[] {
  const kasten = bild.kaesten[nr];
  if (!kasten) return [];
  const plan = spurPlan(kasten);
  return [
    ...(kasten.naechster ? [{ von: nr, nach: nr + 1, richtung: 'aus' as const, fehler: false, gerade: true, spur: 0 }] : []),
    ...kasten.ziele.filter((z) => z.nach !== null).map((z) => ({
      von: nr, nach: z.nach!, richtung: 'aus' as const, fehler: z.fehler, gerade: false,
      spur: z.fehler ? plan.fehler : plan.hinaus })),
    ...kasten.von.map((quelle) => (
      { von: quelle, nach: nr, richtung: 'ein' as const, fehler: false, gerade: false, spur: 0 })),
  ];
}
