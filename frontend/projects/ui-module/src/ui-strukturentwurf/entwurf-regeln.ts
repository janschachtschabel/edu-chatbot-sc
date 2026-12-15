/**
 * Bearbeitungsregeln des Strukturentwurfs (Paket U2-e, Plan 2026-11-04 T-11) — ohne Angular.
 *
 * Bäume sind unveränderlich: jede Regel gibt einen neuen Baum zurück (unberührte Zweige bleiben
 * dieselben Objekte) oder eine {@link Ablehnung} mit Grund, den die Komponente ansagt. Die
 * Deckel sind die des Manifests (`eingabe`/`antwort`) und des Backends
 * (`ui_module/strukturentwurf.py`): sonst verwürfe der Server die Antwort still.
 *
 * Plan 2026-12-15, TE-4 (RE-13/RE-13a): Format v2 — Kurztitel, Vokabular-URIs am Punkt und im
 * Rahmen der Wurzel, `status`. Dieselbe Semantik wie `themenbaum_v2/umwandlung.py`: URIs sind die
 * Wahrheit, die Labels `fach`/`bildungsstufe` folgen der ersten; ein Punktwert gleich dem Rahmen
 * wird nicht gespeichert („wie oben“). Jede Feldänderung an einem Punkt aus dem Bestand oder einem
 * Vorschlag macht ihn `changed`, ein bewegter unveränderter Punkt wird `moved`.
 */
import {
  kennt, LABEL_FELD, label as vokabularLabel, normalisiert, uriFuer, URI_FELD, VOKABULAR_FELDER, type VokabularFeld,
} from './entwurf-vokabular';

/** Plan 2026-11-16, TG-3f: eine Datei des Ordners als Verweis — `i` ist ihre feste Nummer in der
 *  Auswahl, `node_id` steht da, sobald sie nach WLO übertragen ist. Nur angezeigt wird ihre Zahl;
 *  bearbeitet wird sie hier nicht. */
export interface EntwurfInhalt {
  readonly i: number;
  readonly name: string;
  readonly node_id?: string;
  /** TE-4: Konfidenz der Zuordnung (fehlt: 1) — nur mitgetragen. */
  readonly konfidenz?: number;
}

/** Änderungsstand wie `status` im Format v2 (fehlt: neu). */
export type PunktStatus = 'unchanged' | 'changed' | 'moved' | 'suggested';

/** Herkunft wie `origin` im Format v2 — nur mitgetragen. */
export interface EntwurfHerkunft {
  readonly typ: 'topic' | 'document' | 'folder' | 'cluster' | 'feedback';
  readonly id?: string;
  readonly section?: string;
  readonly page?: number;
  readonly path?: string;
}

/** Die Vorgaben der Wurzel für alle Punkte ohne eigenen Wert (`frame` im Format v2). */
export interface Rahmen {
  readonly fach_uri?: readonly string[];
  readonly stufe_uri?: readonly string[];
  readonly rolle_uri?: readonly string[];
}

export interface EntwurfKnoten {
  readonly id: string;
  readonly titel: string;
  /** TE-4: höchstens {@link KURZTITEL_ZEICHEN}; fehlt er, gilt {@link kurztitelAus}. */
  readonly kurztitel?: string;
  readonly beschreibung?: string;
  readonly keywords?: readonly string[];
  readonly fach?: string;
  readonly bildungsstufe?: string;
  /** TE-4: eigene Vokabularwerte, nur wenn vom Rahmen abweichend. */
  readonly fach_uri?: readonly string[];
  readonly stufe_uri?: readonly string[];
  readonly rolle_uri?: readonly string[];
  readonly status?: PunktStatus;
  readonly herkunft?: EntwurfHerkunft;
  /** Konfidenz eines Vorschlags (`status: suggested`). */
  readonly konfidenz?: number;
  readonly wlo_id?: string;
  readonly ausstehend?: boolean;
  /** U3-2b, `quelle: dokument`: Titel und Kennungen der Abschnitte, aus denen der Punkt stammt. */
  readonly fundstelle?: string;
  readonly abschnitte?: readonly string[];
  /** TG-3f, `quelle: ordner`: die Dateien des Ordners (N3: auch die zugeordneten Materialien).
   *  Alle Regeln hier übernehmen sie mit dem Punkt (`...rest`): umbenennen, verschieben, ein- und
   *  ausrücken lassen sie am Punkt; beim Löschen gehen sie nach `nicht_zugeordnet`
   *  ({@link verwaisteInhalte}, Review N3). */
  readonly inhalte?: readonly EntwurfInhalt[];
  readonly kinder?: readonly EntwurfKnoten[];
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
/** Höchstens so viele Werte je Vokabular (Manifest `maxItems`, `pruefung.VOKABULAR_WERTE`). */
export const VOKABULAR_WERTE = 20;
/** Länge einer Kennung (Manifest `id`, `pruefung.SCHLUESSEL`). */
export const KENNUNG_ZEICHEN = 64;

export type Grund = 'tiefe' | 'kinder' | 'gesamt' | 'oben' | 'unten' | 'erster' | 'oberste' | 'fehlt' | 'wert';
export interface Ablehnung { readonly grund: Grund }

export interface Fund {
  readonly knoten: EntwurfKnoten;
  readonly ebene: number;
  readonly eltern: string | null;
  readonly index: number;
  readonly geschwister: Baum;
}

export function finde(baum: Baum, id: string, ebene = 1, eltern: string | null = null): Fund | null {
  for (const [index, knoten] of baum.entries()) {
    if (knoten.id === id) return { knoten, ebene, eltern, index, geschwister: baum };
    const tiefer = finde(knoten.kinder ?? [], id, ebene + 1, knoten.id);
    if (tiefer) return tiefer;
  }
  return null;
}

export function anzahl(baum: Baum): number {
  return baum.reduce((n, k) => n + 1 + anzahl(k.kinder ?? []), 0);
}

/** Ebenen eines Zweigs samt ihm selbst (ein Blatt: 1). */
function hoehe(k: EntwurfKnoten): number {
  return 1 + Math.max(0, ...(k.kinder ?? []).map(hoehe));
}

const grenze = (ebene: number): number => (ebene === 1 ? HOECHSTENS_OBEN : HOECHSTENS_KINDER);

function mitKindern(k: EntwurfKnoten, kinder: Baum): EntwurfKnoten {
  const { kinder: _alt, ausstehend: _offen, ...rest } = k;
  return kinder.length ? { ...rest, kinder } : rest;
}

/** Die Geschwisterliste, in der `id` steht, durch `f` ersetzen — der Rest bleibt gleich. */
function inListe(baum: Baum, id: string, f: (liste: Baum, i: number) => Baum): Baum | null {
  const i = baum.findIndex((k) => k.id === id);
  if (i >= 0) return f(baum, i);
  for (const [j, k] of baum.entries()) {
    const neu = k.kinder ? inListe(k.kinder, id, f) : null;
    if (neu) return baum.map((x, n) => (n === j ? mitKindern(x, neu) : x));
  }
  return null;
}

const ersetzt = (liste: Baum, i: number, ...neu: EntwurfKnoten[]): Baum =>
  [...liste.slice(0, i), ...neu, ...liste.slice(i + 1)];

/** TE-4 (RE-13a): eine Feldänderung an einem Punkt aus dem Bestand oder einem Vorschlag macht ihn
 *  `changed`; ein Vorschlag verliert dabei seine Konfidenz. Neue Punkte bleiben ohne Status, ein
 *  bewegter bleibt `moved` — wie im Format v2 hat „Eltern geändert“ Vorrang (`status.py`). */
function geaendert(k: Record<string, unknown>): void {
  const status = k['status'];
  if (status === 'unchanged' || status === 'suggested') {
    k['status'] = 'changed';
    if (status === 'suggested') delete k['konfidenz'];
  }
}

/** Ein Punkt aus dem Bestand mit neuem Elternpunkt wird `moved` (Format v2: „Eltern geändert“, mit
 *  Vorrang vor `changed`). Umsortieren unter Geschwistern ändert den Status nicht (Review TE). */
function bewegt(baum: Baum, id: string): Baum {
  return inListe(baum, id, (liste, i) =>
    liste[i].status === 'unchanged' || liste[i].status === 'changed'
      ? ersetzt(liste, i, { ...liste[i], status: 'moved' }) : liste) ?? baum;
}

export interface Felder {
  readonly titel?: string;
  readonly kurztitel?: string;
  readonly beschreibung?: string;
  readonly keywords?: readonly string[];
}

/** Felder setzen — gedeckelt wie im Manifest; leere Beschreibung, leerer Kurztitel und leere
 *  Schlagworte fallen weg. Der Titel darf beim Tippen leer sein (Feldfehler, {@link leereTitel}). */
export function setzeFelder(baum: Baum, id: string, felder: Felder): Baum | Ablehnung {
  const neu = inListe(baum, id, (liste, i) => {
    const k: Record<string, unknown> = { ...liste[i], ...felder };
    if (typeof felder.titel === 'string') k['titel'] = felder.titel.slice(0, TITEL_ZEICHEN);
    if (typeof felder.beschreibung === 'string') k['beschreibung'] = felder.beschreibung.slice(0, BESCHREIBUNG_ZEICHEN);
    if (typeof felder.kurztitel === 'string') k['kurztitel'] = felder.kurztitel.replace(/\s+/g, ' ').trimStart().slice(0, KURZTITEL_ZEICHEN);
    if (k['beschreibung'] === '') delete k['beschreibung'];
    if (typeof k['kurztitel'] === 'string' && !(k['kurztitel'] as string).trim()) delete k['kurztitel'];
    if (Array.isArray(k['keywords']) && !(k['keywords'] as unknown[]).length) delete k['keywords'];
    geaendert(k);
    return ersetzt(liste, i, k as unknown as EntwurfKnoten);
  });
  return neu ?? { grund: 'fehlt' };
}

/** Wie `umwandlung.kurztitel`: ganze Wörter bis 20 Zeichen, sonst hart gekürzt. */
export function kurztitelAus(titel: string): string {
  if (titel.length <= KURZTITEL_ZEICHEN) return titel;
  let aus = '';
  for (const wort of titel.split(/\s+/).filter(Boolean)) {
    const mehr = `${aus} ${wort}`.trim();
    if (mehr.length > KURZTITEL_ZEICHEN) break;
    aus = mehr;
  }
  return aus || titel.slice(0, KURZTITEL_ZEICHEN);
}

/** Kennungen der Punkte ohne Titel (nur Leerzeichen zählt als leer) — sperren „Übernehmen“. */
export function leereTitel(baum: Baum): string[] {
  return baum.flatMap((k) => [...(k.titel.trim() ? [] : [k.id]), ...leereTitel(k.kinder ?? [])]);
}

// ── Vokabular (RE-12/RE-13) ───────────────────────────────────────────────────

/** Die Angaben der Wurzel, die das Modul bearbeitet (Vorgaben-Kopf, Übernahme aus der Redaktion). */
export interface Wurzel {
  readonly titel: string;
  readonly beschreibung?: string;
  readonly fach?: string;
  readonly bildungsstufe?: string;
  readonly rahmen?: Rahmen;
  readonly version?: string;
}

const gleich = (a: readonly string[], b: readonly string[]): boolean =>
  a.length === b.length && a.every((x, i) => x === b[i]);

/** Die URIs an einem Ort (Wurzel: `rahmen` samt Labels, Punkt: eigene Felder); aus einem alten
 *  Entwurf, der nur das Label trägt, aus dem Label erschlossen — wie `umwandlung._uris`. */
function uris(uriListe: readonly string[] | undefined, labelText: string | undefined, feld: VokabularFeld): string[] {
  // nur bekannte Werte, wie `umwandlung._uris` (Review TE, MINOR 7)
  if (Array.isArray(uriListe)) return [...new Set(uriListe.filter((u) => typeof u === 'string' && kennt(feld, u)).map(normalisiert))];
  const uri = LABEL_FELD[feld] ? uriFuer(feld, labelText) : null;
  return uri ? [uri] : [];
}

/** Der wirksame Rahmen der Wurzel je Feld (leer, wo keiner gesetzt ist). */
export function rahmenWerte(w: Wurzel, feld: VokabularFeld): string[] {
  const l = LABEL_FELD[feld];
  return uris(w.rahmen?.[URI_FELD[feld]], l ? w[l] : undefined, feld);
}

/** Die eigenen Werte eines Punkts je Feld (leer: „wie oben“). */
export function eigeneWerte(k: EntwurfKnoten, feld: VokabularFeld): string[] {
  const l = LABEL_FELD[feld];
  return uris(k[URI_FELD[feld]], l ? k[l] : undefined, feld);
}

/** Die wirksamen Werte eines Punkts: eigene, sonst der Rahmen. */
export function wirksameWerte(k: EntwurfKnoten, w: Wurzel, feld: VokabularFeld): string[] {
  const eigene = eigeneWerte(k, feld);
  return eigene.length ? eigene : rahmenWerte(w, feld);
}

/** URIs an einen Ort schreiben; das Label folgt der ersten (wie `umwandlung._setze`), ohne URIs
 *  fallen URIs und Label weg (`_entfernen` — sonst erschlösse das Backend das Label neu). */
function setzeOrt(ort: Record<string, unknown>, feld: VokabularFeld, liste: readonly string[]): void {
  const l = LABEL_FELD[feld];
  if (liste.length) ort[URI_FELD[feld]] = [...liste];
  else delete ort[URI_FELD[feld]];
  if (!l) return;
  const erstes = liste.length ? vokabularLabel(feld, liste[0]) : null;
  if (erstes) ort[l] = erstes;
  else if (!liste.length) delete ort[l];
}

/** Den eigenen Wert eines Punkts setzen: `uri: null` oder gleich dem Rahmen heißt „wie oben“ (nichts
 *  gespeichert). Nur Werte aus der Liste. */
export function setzeVokabular(
  baum: Baum, id: string, feld: VokabularFeld, uri: string | null, w: Wurzel,
): Baum | Ablehnung {
  const wert = uri === null ? null : normalisiert(uri);
  if (wert !== null && !vokabularLabel(feld, wert)) return { grund: 'wert' };
  const liste = wert === null || gleich([wert], rahmenWerte(w, feld)) ? [] : [wert];
  const neu = inListe(baum, id, (l, i) => {
    const k: Record<string, unknown> = { ...l[i] };
    setzeOrt(k, feld, liste);
    geaendert(k);
    return ersetzt(l, i, k as unknown as EntwurfKnoten);
  });
  return neu ?? { grund: 'fehlt' };
}

/** Den Rahmen eines Felds setzen (`uri: null` = keine Vorgabe): `rahmen.*_uri = [uri]`, die Labels
 *  der Wurzel folgen. Punkte, deren eigener Wert jetzt gleich dem Rahmen ist, verlieren ihn (wie
 *  `umwandlung.vokabular_angleichen`). Punkte aus dem Bestand ohne eigenen Wert ändern damit ihren
 *  wirksamen Wert — sie werden `changed` (Vorschläge bleiben, sie sind ohnehin neu). */
export function setzeRahmen(
  baum: Baum, w: Wurzel, feld: VokabularFeld, uri: string | null,
): { readonly baum: Baum; readonly wurzel: Wurzel } | Ablehnung {
  const wert = uri === null ? null : normalisiert(uri);
  if (wert !== null && !vokabularLabel(feld, wert)) return { grund: 'wert' };
  const liste = wert === null ? [] : [wert];
  const rahmen: Record<string, unknown> = {};
  for (const f of VOKABULAR_FELDER) {
    const werte = f === feld ? liste : rahmenWerte(w, f);
    if (werte.length) rahmen[URI_FELD[f]] = werte;
  }
  const wurzel: Record<string, unknown> = { ...w };
  setzeOrt(wurzel, feld, liste);
  delete wurzel[URI_FELD[feld]];                      // an der Wurzel stehen URIs nur im Rahmen
  if (Object.keys(rahmen).length) wurzel['rahmen'] = rahmen;
  else delete wurzel['rahmen'];
  const vorher = rahmenWerte(w, feld);
  const punkt = (k: EntwurfKnoten): EntwurfKnoten => {
    const eigene = eigeneWerte(k, feld);
    let neu: EntwurfKnoten = k;
    if (eigene.length && gleich(eigene, liste)) {
      const o: Record<string, unknown> = { ...k };
      setzeOrt(o, feld, []);
      neu = o as unknown as EntwurfKnoten;
    } else if (!eigene.length && !gleich(vorher, liste) && k.status === 'unchanged') {
      neu = { ...k, status: 'changed' };
    }
    const kinder = k.kinder?.map(punkt);
    return kinder && kinder.some((c, i) => c !== k.kinder?.[i]) ? { ...neu, kinder } : neu;
  };
  return { baum: baum.map(punkt), wurzel: wurzel as unknown as Wurzel };
}

/** Einen Punkt einfügen: als letzten Unterpunkt von `id` (`kind`) oder direkt nach `id`
 *  (`danach`); `id: null` hängt ihn oben an. */
export function hinzufuegen(
  baum: Baum, id: string | null, wo: 'kind' | 'danach', neu: EntwurfKnoten,
): { readonly baum: Baum; readonly id: string } | Ablehnung {
  if (anzahl(baum) >= HOECHSTENS_KNOTEN) return { grund: 'gesamt' };
  if (id === null) return baum.length >= HOECHSTENS_OBEN ? { grund: 'kinder' } : { baum: [...baum, neu], id: neu.id };
  const fund = finde(baum, id);
  if (!fund) return { grund: 'fehlt' };
  if (wo === 'kind') {
    if (fund.ebene >= HOECHSTE_TIEFE) return { grund: 'tiefe' };
    if ((fund.knoten.kinder?.length ?? 0) >= HOECHSTENS_KINDER) return { grund: 'kinder' };
    const ergebnis = inListe(baum, id, (liste, i) =>
      ersetzt(liste, i, mitKindern(liste[i], [...(liste[i].kinder ?? []), neu])));
    return { baum: ergebnis ?? baum, id: neu.id };
  }
  if (fund.geschwister.length >= grenze(fund.ebene)) return { grund: 'kinder' };
  const ergebnis = inListe(baum, id, (liste, i) => ersetzt(liste, i, liste[i], neu));
  return { baum: ergebnis ?? baum, id: neu.id };
}

/** Einen Punkt samt Unterpunkten löschen; `fokus`: der nächste, sonst der vorige Geschwister,
 *  sonst der Elternpunkt. */
export function loeschen(baum: Baum, id: string): { readonly baum: Baum; readonly fokus: string | null } | Ablehnung {
  const fund = finde(baum, id);
  if (!fund) return { grund: 'fehlt' };
  const g = fund.geschwister;
  const fokus = g[fund.index + 1]?.id ?? g[fund.index - 1]?.id ?? fund.eltern;
  return { baum: inListe(baum, id, (liste, i) => ersetzt(liste, i)) ?? baum, fokus };
}

/** Review N3, MINOR 9: die Inhalte, die nach dem Löschen eines Punkts (samt Unterpunkten) an
 *  keinem Punkt mehr hängen — angehängt an `rest` (die schon nicht zugeordneten), ohne Doppel nach
 *  `i`. Abgeleitet aus Ausgangs- und jetzigem Stand: so holt „Rückgängig“ sie von selbst zurück. */
export function verwaisteInhalte(ausgang: Baum, rest: readonly EntwurfInhalt[], jetzt: Baum): readonly EntwurfInhalt[] {
  const nummern = (baum: Baum): number[] => baum.flatMap((k) => [...(k.inhalte ?? []).map((e) => e.i), ...nummern(k.kinder ?? [])]);
  const alle = (baum: Baum): EntwurfInhalt[] => baum.flatMap((k) => [...(k.inhalte ?? []), ...alle(k.kinder ?? [])]);
  const imBaum = new Set(nummern(jetzt));
  // zweites Review, MINOR 3: was wieder im Baum hängt (etwa nach „Rückgängig“), nicht doppelt
  const bleibt = rest.filter((e) => !imBaum.has(e.i));
  const vergeben = new Set([...imBaum, ...bleibt.map((e) => e.i)]);
  const neu: EntwurfInhalt[] = [];
  for (const e of alle(ausgang)) {
    if (!vergeben.has(e.i)) {
      vergeben.add(e.i);
      neu.push(e);
    }
  }
  return neu.length || bleibt.length !== rest.length ? [...bleibt, ...neu] : rest;
}

export function verschieben(baum: Baum, id: string, richtung: -1 | 1): Baum | Ablehnung {
  const fund = finde(baum, id);
  if (!fund) return { grund: 'fehlt' };
  const ziel = fund.index + richtung;
  if (ziel < 0) return { grund: 'oben' };
  if (ziel >= fund.geschwister.length) return { grund: 'unten' };
  return inListe(baum, id, (liste, i) => {
    const neu = [...liste];
    [neu[i], neu[ziel]] = [neu[ziel], neu[i]];
    return neu;
  }) ?? baum;
}

/** Zum letzten Unterpunkt des Punkts davor machen — der ganze Zweig muss in die Tiefe passen. */
export function einruecken(baum: Baum, id: string): Baum | Ablehnung {
  const fund = finde(baum, id);
  if (!fund) return { grund: 'fehlt' };
  if (fund.index === 0) return { grund: 'erster' };
  if (fund.ebene + hoehe(fund.knoten) > HOECHSTE_TIEFE) return { grund: 'tiefe' };
  const davor = fund.geschwister[fund.index - 1];
  if ((davor.kinder?.length ?? 0) >= HOECHSTENS_KINDER) return { grund: 'kinder' };
  return bewegt(inListe(baum, id, (liste, i) => [
    ...liste.slice(0, i - 1),
    mitKindern(davor, [...(davor.kinder ?? []), liste[i]]),
    ...liste.slice(i + 1),
  ]) ?? baum, id);
}

/** Zum Geschwister direkt nach seinem Elternpunkt machen. */
export function ausruecken(baum: Baum, id: string): Baum | Ablehnung {
  const fund = finde(baum, id);
  if (!fund) return { grund: 'fehlt' };
  if (fund.eltern === null) return { grund: 'oberste' };
  const eltern = finde(baum, fund.eltern) as Fund;
  if (eltern.geschwister.length >= grenze(eltern.ebene)) return { grund: 'kinder' };
  return bewegt(inListe(baum, eltern.knoten.id, (liste, i) => {
    const ohne = (liste[i].kinder ?? []).filter((k) => k.id !== id);
    const elternNeu = ohne.length ? { ...liste[i], kinder: ohne } : (({ kinder: _k, ...rest }) => rest)(liste[i]);
    return ersetzt(liste, i, elternNeu, fund.knoten);
  }) ?? baum, id);
}

let zaehler = 0;

/** Eine neue Kennung, die im Baum noch nicht vorkommt (Form wie im Manifest). */
export function neueKennung(baum: Baum): string {
  const vergeben = new Set<string>();
  const sammeln = (b: Baum): void => b.forEach((k) => { vergeben.add(k.id); sammeln(k.kinder ?? []); });
  sammeln(baum);
  let kennung: string;
  do {
    zaehler += 1;
    kennung = `n${Date.now().toString(36)}${zaehler.toString(36)}`;
  } while (vergeben.has(kennung));
  return kennung;
}

/** Für die Antwort: Titel ohne überzählige Leerzeichen und nie leer (das Schema verlangt einen —
 *  sonst verwürfe der Server die Antwort still), Beschreibungen ohne Rand. */
export function bereinigt(baum: Baum, ersatz: string): Baum {
  return baum.map((k) => {
    const titel = k.titel.replace(/\s+/g, ' ').trim().slice(0, TITEL_ZEICHEN) || ersatz;
    const beschreibung = k.beschreibung?.trim().slice(0, BESCHREIBUNG_ZEICHEN);
    const kurztitel = k.kurztitel?.trim().slice(0, KURZTITEL_ZEICHEN);
    const { beschreibung: _b, kurztitel: _kt, kinder, ...rest } = k;
    return {
      ...rest, titel,
      ...(kurztitel ? { kurztitel } : {}),
      ...(beschreibung ? { beschreibung } : {}),
      ...(kinder?.length ? { kinder: bereinigt(kinder, ersatz) } : {}),
    };
  });
}
