/**
 * Bearbeitungsregeln des Strukturentwurfs (Paket U2-e, Plan 2026-11-04 T-11) — ohne Angular.
 *
 * Bäume sind unveränderlich: jede Regel gibt einen neuen Baum zurück (unberührte Zweige bleiben
 * dieselben Objekte) oder eine {@link Ablehnung} mit Grund, den die Komponente ansagt. Die
 * Deckel sind die des Manifests (`eingabe`/`antwort`) und des Backends
 * (`themenbaum_v2/baum_bau.fehler`): sonst verwürfe der Server die Antwort still.
 *
 * Plan 2026-12-15, TV-5 (NV-11): der Baum ist der Baum v2 des Themenbaumgenerators — Punkte mit
 * `key`, `title`, `shorttitle`, `status`, `origin`, `confidence`, `nodeId`, `properties`
 * (`cm:title`, `ccm:collectionshorttitle`, `cm:description`, `cclom:general_keyword`, Vokabulare),
 * `contents` und `subcollections`. Jeder Punkt trägt die WIRKSAMEN Vokabularwerte (eigene oder die
 * des Rahmens `metadata.generation.frame`); „wie oben“ heißt: gleich dem Rahmen (wie
 * `baum_bau.rahmen_folgen`). In den Vokabular-Properties stehen nur Werte aus der Vokabular-Kopie
 * (Nutzer 15.12.). Jede Feldänderung an einem Punkt aus dem Bestand oder einem Vorschlag macht ihn
 * `changed`, ein bewegter unveränderter Punkt wird `moved` (TE-4, RE-13a).
 */
import { kuerze } from '../_vertrag/kuerzen';
import { kennt, normalisiert, nurBekannte, PROPERTY, VOKABULAR_FELDER, type VokabularFeld } from './entwurf-vokabular';

export const TITEL_PROP = 'cm:title';
export const KURZTITEL_PROP = 'ccm:collectionshorttitle';
export const BESCHREIBUNG_PROP = 'cm:description';
export const SCHLAGWORTE_PROP = 'cclom:general_keyword';

/** Ein Verweis auf ein Material (`contents[]` v2): `id` ist seine feste Nummer in der Auswahl, der
 *  Name steht unter `metadata.generation.boerdi.inhalte[id]`; `nodeId` setzt nur der Server.
 *  Bearbeitet wird er hier nicht — er geht mit seinem Punkt mit. */
export interface EntwurfInhalt {
  readonly id: string;
  readonly nodeId?: string;
  /** Konfidenz der Zuordnung (fehlt: 1) — nur mitgetragen. */
  readonly confidence?: number;
}

/** Ein Material ohne Punkt (`unassigned[]` v2). */
export interface EntwurfRest {
  readonly id: string;
  readonly nodeId?: string;
  readonly reason?: 'off_topic' | 'low_confidence' | 'no_matching_node' | 'excluded';
}

/** Änderungsstand wie `status` im Format v2. */
export type PunktStatus = 'new' | 'unchanged' | 'changed' | 'moved' | 'suggested';

/** Herkunft wie `origin` im Format v2 (Fundstelle: `section`, `page`) — nur mitgetragen. */
export interface EntwurfHerkunft {
  readonly type: 'topic' | 'document' | 'folder' | 'cluster' | 'feedback';
  readonly id?: string;
  readonly section?: string;
  readonly page?: number;
  readonly path?: string;
}

export type Properties = Readonly<Record<string, readonly string[]>>;

/** Der Rahmen (`metadata.generation.frame`): Vorgaben für alle Punkte ohne eigenen Wert. */
export interface Rahmen {
  readonly discipline_uri?: readonly string[];
  readonly educational_context_uri?: readonly string[];
  readonly intended_end_user_role_uri?: readonly string[];
}

/** Ein Punkt im Format v2. */
export interface EntwurfKnoten {
  readonly key: string;
  readonly title: string;
  /** Kurztitel (höchstens {@link KURZTITEL_ZEICHEN}); leer oder gleich {@link kurztitelAus}: abgeleitet. */
  readonly shorttitle?: string;
  readonly nodeId?: string;
  readonly status?: PunktStatus;
  readonly origin?: EntwurfHerkunft;
  /** Konfidenz eines Vorschlags (`status: suggested`). */
  readonly confidence?: number;
  readonly properties?: Properties;
  /** TG-3f/N3: die Inhalte des Punkts. Alle Regeln hier übernehmen sie mit dem Punkt (`...rest`);
   *  beim Löschen gehen sie nach `unassigned` ({@link verwaisteInhalte}, Review N3). */
  readonly contents?: readonly EntwurfInhalt[];
  readonly subcollections?: readonly EntwurfKnoten[];
}

export type Baum = readonly EntwurfKnoten[];

export const HOECHSTE_TIEFE = 4;
export const HOECHSTENS_OBEN = 30;
export const HOECHSTENS_KINDER = 15;
export const HOECHSTENS_KNOTEN = 250;
export const TITEL_ZEICHEN = 120;
export const BESCHREIBUNG_ZEICHEN = 300;
export const KEYWORDS = 8;
export const KEYWORD_ZEICHEN = 40;
/** TE-4 (RE-13a): wie `themenbaum_v2/pruefung.KURZTITEL_ZEICHEN`. */
export const KURZTITEL_ZEICHEN = 20;
/** Höchstens so viele Werte je Vokabular im gespeicherten Entwurf (Manifest `maxItems`,
 *  `pruefung.VOKABULAR_WERTE`; MS-E7: von Hand und vom Rückweg der Redaktion bis 500 — nur die
 *  Generierung nimmt höchstens 20, das prüft das Backend). */
export const VOKABULAR_WERTE = 500;
/** Länge einer Kennung (Manifest `key`, `pruefung.SCHLUESSEL`). */
export const KENNUNG_ZEICHEN = 64;

export type Grund = 'tiefe' | 'kinder' | 'gesamt' | 'oben' | 'unten' | 'erster' | 'oberste' | 'fehlt' | 'wert' | 'werte';
export interface Ablehnung { readonly grund: Grund }

// ── Lesen ────────────────────────────────────────────────────────────────────

export const kinder = (k: EntwurfKnoten): Baum => k.subcollections ?? [];

/** Die Texte einer Property (nur Texte). */
export function werte(k: EntwurfKnoten, prop: string): string[] {
  const w = k.properties?.[prop];
  return Array.isArray(w) ? w.filter((x): x is string => typeof x === 'string') : [];
}

export const beschreibung = (k: EntwurfKnoten): string => werte(k, BESCHREIBUNG_PROP)[0] ?? '';
export const schlagwortListe = (k: EntwurfKnoten): string[] => werte(k, SCHLAGWORTE_PROP);
const zeile = (text: string): string => text.replace(/\s+/g, ' ').trim();
/** Zeichen wie in Python (`len`): Codepunkte, nicht UTF-16-Einheiten. */
const laenge = (text: string): number => [...text].length;

/** Wie `baum_bau.kurztitel`: ganze Wörter bis 20 Zeichen, sonst hart gekürzt — Zeichen sind
 *  Codepunkte wie im Backend (TV-8, Review 2, MAJOR 1: sonst wiche der Stand nach einer Übernahme ab). */
export function kurztitelAus(titel: string): string {
  if (laenge(titel) <= KURZTITEL_ZEICHEN) return titel;
  let aus = '';
  for (const wort of titel.split(/\s+/).filter(Boolean)) {
    const mehr = `${aus} ${wort}`.trim();
    if (laenge(mehr) > KURZTITEL_ZEICHEN) break;
    aus = mehr;
  }
  return aus || kuerze(titel, KURZTITEL_ZEICHEN);
}

/** Der Kurztitel des Punkts: `shorttitle`, sonst die Property `ccm:collectionshorttitle` (TV-8, Review 2,
 *  MINOR 3 — eine Gastseite darf ihn nur dort tragen). */
function kurztitelVon(k: EntwurfKnoten): string {
  return k.shorttitle || werte(k, KURZTITEL_PROP)[0] || '';
}

/** Der eigene Kurztitel — leer, wenn der Punkt keinen trägt oder er nur aus dem Titel abgeleitet ist. */
export function eigenerKurztitel(k: EntwurfKnoten): string {
  const s = kurztitelVon(k).trim();
  return s && s !== kurztitelAus(zeile(k.title)) ? s : '';
}

export interface Fund {
  readonly knoten: EntwurfKnoten;
  readonly ebene: number;
  readonly eltern: string | null;
  readonly index: number;
  readonly geschwister: Baum;
}

export function finde(baum: Baum, key: string, ebene = 1, eltern: string | null = null): Fund | null {
  for (const [index, knoten] of baum.entries()) {
    if (knoten.key === key) return { knoten, ebene, eltern, index, geschwister: baum };
    const tiefer = finde(kinder(knoten), key, ebene + 1, knoten.key);
    if (tiefer) return tiefer;
  }
  return null;
}

export function anzahl(baum: Baum): number {
  return baum.reduce((n, k) => n + 1 + anzahl(kinder(k)), 0);
}

/** Ebenen eines Zweigs samt ihm selbst (ein Blatt: 1). */
function hoehe(k: EntwurfKnoten): number {
  return 1 + Math.max(0, ...kinder(k).map(hoehe));
}

const grenze = (ebene: number): number => (ebene === 1 ? HOECHSTENS_OBEN : HOECHSTENS_KINDER);

const mitKindern = (k: EntwurfKnoten, neu: Baum): EntwurfKnoten => ({ ...k, subcollections: neu });

/** Die Geschwisterliste, in der `key` steht, durch `f` ersetzen — der Rest bleibt gleich. */
function inListe(baum: Baum, key: string, f: (liste: Baum, i: number) => Baum): Baum | null {
  const i = baum.findIndex((k) => k.key === key);
  if (i >= 0) return f(baum, i);
  for (const [j, k] of baum.entries()) {
    const neu = k.subcollections ? inListe(k.subcollections, key, f) : null;
    if (neu) return baum.map((x, n) => (n === j ? mitKindern(x, neu) : x));
  }
  return null;
}

const ersetzt = (liste: Baum, i: number, ...neu: EntwurfKnoten[]): Baum =>
  [...liste.slice(0, i), ...neu, ...liste.slice(i + 1)];

type Offen = { -readonly [K in keyof EntwurfKnoten]: EntwurfKnoten[K] };

/** TE-4 (RE-13a): eine Feldänderung an einem Punkt aus dem Bestand oder einem Vorschlag macht ihn
 *  `changed`; ein Vorschlag verliert dabei seine Konfidenz. Neue Punkte bleiben `new`, ein
 *  bewegter bleibt `moved` — wie im Format v2 hat „Eltern geändert“ Vorrang (`status.py`). */
function geaendert(k: Offen): void {
  if (k.status === 'unchanged' || k.status === 'suggested') {
    if (k.status === 'suggested') delete k.confidence;
    k.status = 'changed';
  }
}

/** Ein Punkt aus dem Bestand mit neuem Elternpunkt wird `moved` (Format v2: „Eltern geändert“, mit
 *  Vorrang vor `changed`). Umsortieren unter Geschwistern ändert den Status nicht (Review TE). */
function bewegt(baum: Baum, key: string): Baum {
  return inListe(baum, key, (liste, i) =>
    liste[i].status === 'unchanged' || liste[i].status === 'changed'
      ? ersetzt(liste, i, { ...liste[i], status: 'moved' }) : liste) ?? baum;
}

/** Eine Property setzen (leere Liste: entfernen). */
function setzeProp(props: Record<string, readonly string[]>, prop: string, liste: readonly string[]): void {
  if (liste.length) props[prop] = [...liste];
  else delete props[prop];
}

export interface Felder {
  readonly titel?: string;
  readonly kurztitel?: string;
  readonly beschreibung?: string;
  readonly keywords?: readonly string[];
  /** TV-8 (Review 2, MINOR 2): ob der Kurztitel beim Betreten des Titelfelds abgeleitet war — gilt
   *  für die ganze Feldsitzung (sonst ginge „Bio“ beim Neutippen B→Bi→Bio→Bioc verloren). Fehlt:
   *  der Stand vor dieser Änderung entscheidet. */
  readonly kurztitelAbgeleitet?: boolean;
}

/** Felder setzen — gedeckelt wie im Manifest; leere Beschreibung und leere Schlagworte fallen weg.
 *  Der Titel darf beim Tippen leer sein (Feldfehler, {@link leereTitel}). Ein abgeleiteter Kurztitel
 *  folgt dem Titel; ein leerer eigener Kurztitel heißt wieder „abgeleitet“. `cm:title` und
 *  `ccm:collectionshorttitle` folgen `title` und `shorttitle`, wo der Punkt sie trägt.
 *
 *  TV-8 (Review, MAJOR 1): ein kurz leerer Titel verliert nichts — ein leerer Kurztitel gilt als
 *  abgeleitet (er folgt dem nächsten Titel wieder), und die beiden Properties bleiben stehen (leer bis
 *  zum nächsten Titel; {@link bereinigt} füllt sie für die Antwort). */
export function setzeFelder(baum: Baum, key: string, felder: Felder): Baum | Ablehnung {
  const neu = inListe(baum, key, (liste, i) => {
    const alt = liste[i];
    const k: Offen = { ...alt };
    const props: Record<string, readonly string[]> = { ...(alt.properties ?? {}) };
    if (typeof felder.titel === 'string') {
      k.title = kuerze(felder.titel, TITEL_ZEICHEN);
      const abgeleitet = felder.kurztitelAbgeleitet ?? !eigenerKurztitel(alt);
      if (!abgeleitet) k.shorttitle = kurztitelVon(alt) || alt.shorttitle;
      else if (alt.shorttitle !== undefined) k.shorttitle = kurztitelAus(zeile(k.title));
    }
    if (typeof felder.kurztitel === 'string') {
      const kurz = kuerze(felder.kurztitel.replace(/\s+/g, ' ').trimStart(), KURZTITEL_ZEICHEN);
      k.shorttitle = kurz.trim() ? kurz : kurztitelAus(zeile(k.title));
    }
    if (typeof felder.beschreibung === 'string') {
      const text = kuerze(felder.beschreibung, BESCHREIBUNG_ZEICHEN);
      setzeProp(props, BESCHREIBUNG_PROP, text ? [text] : []);
    }
    if (felder.keywords) setzeProp(props, SCHLAGWORTE_PROP, felder.keywords);
    if (TITEL_PROP in props) props[TITEL_PROP] = [k.title];
    if (KURZTITEL_PROP in props || felder.kurztitel !== undefined) props[KURZTITEL_PROP] = [k.shorttitle ?? ''];
    k.properties = props;
    geaendert(k);
    return ersetzt(liste, i, k);
  });
  return neu ?? { grund: 'fehlt' };
}

/** Kennungen der Punkte ohne Titel (nur Leerzeichen zählt als leer) — sperren „Übernehmen“. */
export function leereTitel(baum: Baum): string[] {
  return baum.flatMap((k) => [...(k.title.trim() ? [] : [k.key]), ...leereTitel(kinder(k))]);
}

// ── Vokabular (RE-12/RE-13) ───────────────────────────────────────────────────

/** Die Angaben der Wurzel, die das Modul bearbeitet (Vorgaben-Kopf, Übernahme aus der Redaktion). */
export interface Wurzel {
  readonly title: string;
  readonly description?: string;
  readonly version?: string;
  readonly frame?: Rahmen;
}

const FRAME_FELD = {
  fach: 'discipline_uri', stufe: 'educational_context_uri', rolle: 'intended_end_user_role_uri',
} as const;

/** Gleiche Werte, gleich welche Reihenfolge (wie das Backend: `sorted(...) == sorted(...)`). */
export const gleich = (a: readonly string[], b: readonly string[]): boolean =>
  a.length === b.length && [...a].sort().every((x, i) => x === [...b].sort()[i]);

/** MS-1: eine gewählte Liste — normalisiert, ohne Doppel; ein unbekannter Wert lehnt ab (`wert`), mehr als
 *  {@link VOKABULAR_WERTE} auch (`werte`). Bekannt heißt: aus der Vokabular-Kopie oder ein Hochschulfach
 *  des Schnappschusses (`kennt`) — sonst fiele ein solches Fach beim nächsten Ändern still weg. */
function werteListe(feld: VokabularFeld, uris: readonly string[]): string[] | Ablehnung {
  const liste = [...new Set(uris.map(normalisiert))];
  if (liste.some((u) => !kennt(feld, u))) return { grund: 'wert' };
  return liste.length > VOKABULAR_WERTE ? { grund: 'werte' } : liste;
}

/** Der Rahmen eines Felds (nur bekannte Werte; leer, wo keiner gesetzt ist). */
export function rahmenWerte(w: Wurzel, feld: VokabularFeld): string[] {
  return nurBekannte(feld, w.frame?.[FRAME_FELD[feld]]);
}

/** Die Werte am Punkt (nur bekannte). */
export function punktWerte(k: EntwurfKnoten, feld: VokabularFeld): string[] {
  return nurBekannte(feld, k.properties?.[PROPERTY[feld]]);
}

/** Die eigenen Werte eines Punkts — leer heißt „wie oben“ (keine oder dieselben wie der Rahmen). */
export function eigeneWerte(k: EntwurfKnoten, w: Wurzel, feld: VokabularFeld): string[] {
  const p = punktWerte(k, feld);
  return p.length && !gleich(p, rahmenWerte(w, feld)) ? p : [];
}

/** Die wirksamen Werte eines Punkts: seine, sonst der Rahmen. */
export function wirksameWerte(k: EntwurfKnoten, w: Wurzel, feld: VokabularFeld): string[] {
  const p = punktWerte(k, feld);
  return p.length ? p : rahmenWerte(w, feld);
}

/** Die Werte eines Punkts setzen (MS-1: eine Liste); leer heißt „wie oben“ (der Punkt trägt den Rahmen).
 *  Nur bekannte Werte, höchstens {@link VOKABULAR_WERTE} — sonst lehnt die Regel ab. */
export function setzeVokabular(
  baum: Baum, key: string, feld: VokabularFeld, uris: readonly string[], w: Wurzel,
): Baum | Ablehnung {
  const werte = werteListe(feld, uris);
  if ('grund' in werte) return werte;
  const liste = werte.length ? werte : rahmenWerte(w, feld);
  const neu = inListe(baum, key, (l, i) => {
    const k: Offen = { ...l[i] };
    const props: Record<string, readonly string[]> = { ...(k.properties ?? {}) };
    setzeProp(props, PROPERTY[feld], liste);
    k.properties = props;
    geaendert(k);
    return ersetzt(l, i, k);
  });
  return neu ?? { grund: 'fehlt' };
}

/** Den Rahmen eines Felds setzen (MS-1: eine Liste; leer = keine Vorgabe). Punkte „wie oben“ (ohne Wert oder mit
 *  genau dem alten Rahmen) folgen ihm — wie `baum_bau.rahmen_folgen`; ändert sich so ihr wirksamer
 *  Wert, ist das eine Feldänderung wie in {@link setzeFelder}: Bestand und Vorschläge werden `changed`,
 *  `moved` und `new` bleiben (TV-8, Review NIT 7). */
export function setzeRahmen(
  baum: Baum, w: Wurzel, feld: VokabularFeld, uris: readonly string[],
): { readonly baum: Baum; readonly wurzel: Wurzel } | Ablehnung {
  const neu = werteListe(feld, uris);
  if ('grund' in neu) return neu;
  const vorher = rahmenWerte(w, feld);
  const frame: Record<string, readonly string[]> = {};
  for (const f of VOKABULAR_FELDER) frame[FRAME_FELD[f]] = f === feld ? neu : rahmenWerte(w, f);
  const wurzel: Wurzel = { ...w, frame: frame as Rahmen };
  if (gleich(vorher, neu)) return { baum, wurzel };
  const punkt = (k: EntwurfKnoten): EntwurfKnoten => {
    const p = punktWerte(k, feld);
    let n = k;
    if (!p.length || gleich(p, vorher)) {
      const props: Record<string, readonly string[]> = { ...(k.properties ?? {}) };
      setzeProp(props, PROPERTY[feld], neu);
      const o: Offen = { ...k, properties: props };
      geaendert(o);
      n = o;
    }
    const unten = k.subcollections?.map(punkt);
    return unten && unten.some((c, i) => c !== k.subcollections?.[i]) ? { ...n, subcollections: unten } : n;
  };
  return { baum: baum.map(punkt), wurzel };
}

// ── Struktur ─────────────────────────────────────────────────────────────────

/** Ein neuer Punkt: Titel, abgeleiteter Kurztitel und die Werte des Rahmens (wie `baum_bau.punkt`). */
export function neuerPunkt(key: string, titel: string, w: Wurzel): EntwurfKnoten {
  const kurz = kurztitelAus(titel);
  const props: Record<string, readonly string[]> = { [TITEL_PROP]: [titel], [KURZTITEL_PROP]: [kurz] };
  for (const f of VOKABULAR_FELDER) setzeProp(props, PROPERTY[f], rahmenWerte(w, f));
  return { key, title: titel, shorttitle: kurz, status: 'new', properties: props, contents: [], subcollections: [] };
}

/** Einen Punkt einfügen: als letzten Unterpunkt von `key` (`kind`) oder direkt nach `key`
 *  (`danach`); `key: null` hängt ihn oben an. */
export function hinzufuegen(
  baum: Baum, key: string | null, wo: 'kind' | 'danach', neu: EntwurfKnoten,
): { readonly baum: Baum; readonly key: string } | Ablehnung {
  if (anzahl(baum) >= HOECHSTENS_KNOTEN) return { grund: 'gesamt' };
  if (key === null) return baum.length >= HOECHSTENS_OBEN ? { grund: 'kinder' } : { baum: [...baum, neu], key: neu.key };
  const fund = finde(baum, key);
  if (!fund) return { grund: 'fehlt' };
  if (wo === 'kind') {
    if (fund.ebene >= HOECHSTE_TIEFE) return { grund: 'tiefe' };
    if (kinder(fund.knoten).length >= HOECHSTENS_KINDER) return { grund: 'kinder' };
    const ergebnis = inListe(baum, key, (liste, i) =>
      ersetzt(liste, i, mitKindern(liste[i], [...kinder(liste[i]), neu])));
    return { baum: ergebnis ?? baum, key: neu.key };
  }
  if (fund.geschwister.length >= grenze(fund.ebene)) return { grund: 'kinder' };
  const ergebnis = inListe(baum, key, (liste, i) => ersetzt(liste, i, liste[i], neu));
  return { baum: ergebnis ?? baum, key: neu.key };
}

/** Einen Punkt samt Unterpunkten löschen; `fokus`: der nächste, sonst der vorige Geschwister,
 *  sonst der Elternpunkt. */
export function loeschen(baum: Baum, key: string): { readonly baum: Baum; readonly fokus: string | null } | Ablehnung {
  const fund = finde(baum, key);
  if (!fund) return { grund: 'fehlt' };
  const g = fund.geschwister;
  const fokus = g[fund.index + 1]?.key ?? g[fund.index - 1]?.key ?? fund.eltern;
  return { baum: inListe(baum, key, (liste, i) => ersetzt(liste, i)) ?? baum, fokus };
}

/** Review N3, MINOR 9: die Inhalte, die nach dem Löschen eines Punkts (samt Unterpunkten) an
 *  keinem Punkt mehr hängen — angehängt an `rest` (die schon nicht zugeordneten), ohne Doppel nach
 *  `id`. Abgeleitet aus Ausgangs- und jetzigem Stand: so holt „Rückgängig“ sie von selbst zurück. */
export function verwaisteInhalte(ausgang: Baum, rest: readonly EntwurfRest[], jetzt: Baum): readonly EntwurfRest[] {
  const alle = (baum: Baum): EntwurfInhalt[] => baum.flatMap((k) => [...(k.contents ?? []), ...alle(kinder(k))]);
  const imBaum = new Set(alle(jetzt).map((e) => e.id));
  // zweites Review, MINOR 3: was wieder im Baum hängt (etwa nach „Rückgängig“), nicht doppelt
  const bleibt = rest.filter((e) => !imBaum.has(e.id));
  const vergeben = new Set([...imBaum, ...bleibt.map((e) => e.id)]);
  const neu: EntwurfRest[] = [];
  for (const e of alle(ausgang)) {
    if (!vergeben.has(e.id)) {
      vergeben.add(e.id);
      neu.push({ id: e.id, ...(e.nodeId ? { nodeId: e.nodeId } : {}), reason: 'no_matching_node' });
    }
  }
  return neu.length || bleibt.length !== rest.length ? [...bleibt, ...neu] : rest;
}

export function verschieben(baum: Baum, key: string, richtung: -1 | 1): Baum | Ablehnung {
  const fund = finde(baum, key);
  if (!fund) return { grund: 'fehlt' };
  const ziel = fund.index + richtung;
  if (ziel < 0) return { grund: 'oben' };
  if (ziel >= fund.geschwister.length) return { grund: 'unten' };
  return inListe(baum, key, (liste, i) => {
    const neu = [...liste];
    [neu[i], neu[ziel]] = [neu[ziel], neu[i]];
    return neu;
  }) ?? baum;
}

/** Zum letzten Unterpunkt des Punkts davor machen — der ganze Zweig muss in die Tiefe passen. */
export function einruecken(baum: Baum, key: string): Baum | Ablehnung {
  const fund = finde(baum, key);
  if (!fund) return { grund: 'fehlt' };
  if (fund.index === 0) return { grund: 'erster' };
  if (fund.ebene + hoehe(fund.knoten) > HOECHSTE_TIEFE) return { grund: 'tiefe' };
  const davor = fund.geschwister[fund.index - 1];
  if (kinder(davor).length >= HOECHSTENS_KINDER) return { grund: 'kinder' };
  return bewegt(inListe(baum, key, (liste, i) => [
    ...liste.slice(0, i - 1),
    mitKindern(davor, [...kinder(davor), liste[i]]),
    ...liste.slice(i + 1),
  ]) ?? baum, key);
}

/** Zum Geschwister direkt nach seinem Elternpunkt machen. */
export function ausruecken(baum: Baum, key: string): Baum | Ablehnung {
  const fund = finde(baum, key);
  if (!fund) return { grund: 'fehlt' };
  if (fund.eltern === null) return { grund: 'oberste' };
  const eltern = finde(baum, fund.eltern) as Fund;
  if (eltern.geschwister.length >= grenze(eltern.ebene)) return { grund: 'kinder' };
  return bewegt(inListe(baum, eltern.knoten.key, (liste, i) => {
    const elternNeu = mitKindern(liste[i], kinder(liste[i]).filter((k) => k.key !== key));
    return ersetzt(liste, i, elternNeu, fund.knoten);
  }) ?? baum, key);
}

let zaehler = 0;

/** Eine neue Kennung, die im Baum noch nicht vorkommt (Form wie im Manifest). */
export function neueKennung(baum: Baum): string {
  const vergeben = new Set<string>();
  const sammeln = (b: Baum): void => b.forEach((k) => { vergeben.add(k.key); sammeln(kinder(k)); });
  sammeln(baum);
  let kennung: string;
  do {
    zaehler += 1;
    kennung = `n${Date.now().toString(36)}${zaehler.toString(36)}`;
  } while (vergeben.has(kennung));
  return kennung;
}

/** Für die Antwort: Titel ohne überzählige Leerzeichen und nie leer (das Schema verlangt einen —
 *  sonst verwürfe der Server die Antwort still), Kurztitel und Beschreibungen ohne Rand, in den
 *  Vokabular-Properties nur bekannte Werte (Nutzer 15.12.). Ein leerer Kurztitel eines Punkts, der
 *  einen trägt, wird aus dem Titel abgeleitet (TV-8, Review MAJOR 1). */
export function bereinigt(baum: Baum, ersatz: string): Baum {
  return baum.map((k) => {
    const title = kuerze(zeile(k.title), TITEL_ZEICHEN) || ersatz;
    const kurz = kuerze(kurztitelVon(k).trim(), KURZTITEL_ZEICHEN);
    const props: Record<string, readonly string[]> = { ...(k.properties ?? {}) };
    const traegt = k.shorttitle !== undefined || KURZTITEL_PROP in props;
    const shorttitle = kurz && kurz !== kurztitelAus(zeile(k.title)) ? kurz : kurz || traegt ? kurztitelAus(title) : '';
    if (TITEL_PROP in props) setzeProp(props, TITEL_PROP, [title]);
    if (KURZTITEL_PROP in props) setzeProp(props, KURZTITEL_PROP, shorttitle ? [shorttitle] : []);
    const text = kuerze(beschreibung(k).trim(), BESCHREIBUNG_ZEICHEN);
    if (BESCHREIBUNG_PROP in props) setzeProp(props, BESCHREIBUNG_PROP, text ? [text] : []);
    for (const f of VOKABULAR_FELDER) {
      if (PROPERTY[f] in props) setzeProp(props, PROPERTY[f], punktWerte(k, f));
    }
    return {
      ...k, title, ...(k.shorttitle !== undefined || shorttitle ? { shorttitle } : {}), properties: props,
      subcollections: bereinigt(kinder(k), ersatz),
    };
  });
}
