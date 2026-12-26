/**
 * Zustand und Bearbeitung des Strukturentwurfs — ohne Angular und ohne DOM (Paket BU-2; bis dahin
 * in der Angular-Komponente `UiStrukturentwurf`, Verhalten unverändert). Das Element zeichnet daraus und
 * führt die Fokuswünsche aus, die die Bearbeitungen zurückgeben.
 *
 * Die Review-Festlegungen aus U2 stehen an ihren Stellen: der gesendete Stand bleibt nach
 * „wieder offen“ (Befund 1), „bearbeitet“ ist ein eigener Merker (Gegenreview, Befund 2),
 * Rückgängig hält den aktiven Punkt (Befund 3), die Leiste gilt einem sichtbaren Punkt (drittes
 * Review, Befund 4), zu viele Schlagworte werden einmal angesagt (Befund 8).
 *
 * Plan 2026-12-15, TE-4: neben dem Baum bearbeitet die Person die Wurzel (Vorgaben-Kopf, RE-13) —
 * Rückgängig nimmt beides zurück ({@link Stand}). Ein neuer Stand aus der Bearbeitungsansicht der
 * Redaktion (`uebernahme.zaehler` steigt) wird wie eine Bearbeitung übernommen.
 *
 * Plan 2026-12-15, TV-5 (NV-11): Daten, Antwort und Download sind der Baum v2 (`metadata`,
 * `collection`, `unassigned`); die Chatbot-Angaben (`metadata.generation.boerdi`) gehen ohne die
 * Systemfelder `uebernahme`/`gelesen` zurück. Kurztitel, `nodeId` und alle Properties der Punkte
 * bleiben über jede Bearbeitung erhalten (Nutzer 15.12.).
 */
import { flach } from '../_baum/baum-tasten';
import type { ModulKontext } from '../_vertrag/ui-block';
import { alleMitKindern, ansicht, type EntwurfEintrag, schlagworte, vorfahren } from './entwurf-ansicht';
import { angaben, type EntwurfDaten, type EntwurfMetadaten, type PunktAngaben } from './entwurf-export';
import {
  type Ablehnung, anzahl, ausruecken, type Baum, bereinigt, eigeneWerte, eigenerKurztitel, einruecken, type EntwurfRest, type Grund,
  finde, gleich, hinzufuegen, KEYWORD_ZEICHEN, KEYWORDS, kinder, leereTitel, loeschen, neueKennung, neuerPunkt, punktWerte, rahmenWerte,
  schlagwortListe, setzeFelder, setzeRahmen, setzeVokabular, verschieben, verwaisteInhalte, wirksameWerte, type Wurzel,
} from './entwurf-regeln';
import { TEXTE } from './entwurf-texte';
import { FRAME, label as vokabularLabel, optionen, VOKABULAR_FELDER, type VokabularFeld } from './entwurf-vokabular';

/** Die bekannten Angaben je Punkt (`boerdi.knoten`) — sie gehen mit Antwort und Download zurück (EF-C). */
const ANGABEN = ['fundstelle', 'abschnitte', 'fach', 'inhalte_anzahl', 'url', 'mehr', 'nicht_lesbar'] as const satisfies
  readonly (keyof PunktAngaben)[];

/** So viele Schritte nimmt „Rückgängig“ zurück. */
const RUECK_HOECHSTENS = 20;

export type Bewegung = 'hoch' | 'runter' | 'ein' | 'aus';
export type Feld = 'titel' | 'kurztitel' | 'beschreibung' | 'keywords';

/** Angaben je Knoten (`boerdi.knoten`: Zahl der Inhalte, Adresse …), nach Kennung. */
type KnotenAngaben = Readonly<Record<string, PunktAngaben>>;

/** Ein Rückgängig-Schritt: Baum, Wurzelangaben (TE-4: der Vorgaben-Kopf ändert die Wurzel) und die Angaben
 *  je Knoten (eine Übernahme bringt eigene mit). */
interface Stand {
  readonly struktur: Baum;
  readonly wurzel: Wurzel;
  readonly knoten: KnotenAngaben;
}

/** Die bearbeitbaren Wurzelangaben eines Entwurfs. */
function wurzelAus(d: EntwurfDaten): Wurzel {
  const { title, description, version } = d.metadata;
  return { title, description, version, frame: d.metadata.generation?.frame };
}

/** Ist es ein Baum v2? (Alte Entwürfe @1 verarbeitet das Modul nicht — Nutzer 15.12.) */
const istV2 = (d: Record<string, unknown> | null | undefined): boolean =>
  !!d && Array.isArray(d['collection']) && typeof d['metadata'] === 'object' && d['metadata'] !== null;

/** MS-Fix2 (Review NIT 10): die Fächer der Wurzeln und Punkte, die nicht in der Liste stehen. */
function fremdeFaecher(staende: readonly Stand[]): Set<string> {
  const liste = new Set(optionen('fach').map((o) => o.uri));
  const aus = new Set<string>();
  const nimm = (werte: readonly string[]): void => { for (const u of werte) if (!liste.has(u)) aus.add(u); };
  const durch = (baum: Baum): void => { for (const k of baum) { nimm(punktWerte(k, 'fach')); durch(kinder(k)); } };
  for (const s of staende) {
    nimm(rahmenWerte(s.wurzel, 'fach'));
    durch(s.struktur);
  }
  return aus;
}

/** Alle Kennungen eines Baums samt der Punkte ohne Unterpunkte. */
function kennungen(baum: Baum, aus = new Map<string, boolean>()): Map<string, boolean> {
  for (const k of baum) {
    aus.set(k.key, kinder(k).length > 0);
    kennungen(kinder(k), aus);
  }
  return aus;
}
/** Wohin der Fokus nach einer Bearbeitung soll: ins Titelfeld (markiert), auf den aktiven Punkt
 *  im Baum, auf „Punkt hinzufügen“ — oder er bleibt, wo er ist. */
export type Fokus = 'titel' | 'baum' | 'erster' | null;

const LEER: EntwurfDaten = { metadata: { title: '' }, collection: [], unassigned: [] };

export class EntwurfZustand {
  daten: EntwurfDaten = LEER;
  kontext: ModulKontext | null = null;
  /** Der Stand der Person. */
  struktur: Baum = [];
  /** TE-4: Titel, Beschreibung, Fach/Bildungsstufe und Rahmen der Wurzel — Stand der Person. */
  wurzel: Wurzel = wurzelAus(LEER);
  /** Die Angaben je Knoten zum Stand der Person. */
  knoten: KnotenAngaben = {};
  /** TE-4: die Hinweise der letzten Übernahme aus der Redaktion — bis zur nächsten Bearbeitung. */
  uebernahmeHinweise: readonly string[] = [];
  offen: ReadonlySet<string> = new Set();
  /** R4: ist der Abschnitt „Hinweise zur Struktur“ aufgeklappt? (das Element zeichnet neu) */
  hinweiseOffen = false;
  /** Gestaltung 2026-12-17: sind „Knoten bearbeiten“, „Vorgaben für alle Knoten“ und Fach/Stufe/Zielgruppe
   *  am Knoten aufgeklappt? Ab Werk zu; einmal offen, bleibt es beim Wechsel der Auswahl offen. */
  bearbeitenOffen = false;
  vorgabenOffen = false;
  vokabularOffen = false;
  /** MS-1: welche Mehrfachauswahl aufgeklappt ist und was im Filter steht (je `vorgabe-fach` …) — das
   *  Element zeichnet neu. */
  auswahlOffen: ReadonlySet<string> = new Set();
  readonly auswahlFilter = new Map<string, string>();
  /** MS-Fix (Review MINOR 5): Fächer außerhalb der Liste (Hochschulfächer, nur aus den Daten) — abgewählt
   *  bleiben sie wählbar. MS-Fix2 (Review NIT 10): je `eingaben()` neu aus den Daten gebildet. */
  fremdeFaecher: ReadonlySet<string> = new Set();
  /** Paket N3: sind die Inhalte des Punkts bzw. die nicht zugeordneten aufgeklappt? */
  inhalteOffen = false;
  resteOffen = false;
  /** Plan 2026-11-19, A6: welche Abschnitte „Gelesener Text“ aufgeklappt sind (Nummer je Dokument). */
  gelesenOffen: ReadonlySet<number> = new Set();
  /** Das Schlagwort-Feld, solange es bearbeitet wird (sonst sprängen Komma und Leerzeichen weg). */
  kwText: string | null = null;
  /** TV-8 (Review 2, MINOR 5): liegt die Antwort über dem Deckel (1 000 000 Bytes)? Misst das Element. */
  zuGross = false;
  /** Nutzer 25.12.: warum der letzte Schritt nicht ging, und an welchem Knoten ({@link ablehnung}). */
  private abgelehnt: { readonly grund: Grund | 'nichts'; readonly key: string | null } | null = null;
  private aktivId: string | null = null;
  private rueck: readonly Stand[] = [];
  /** Der zuletzt gesehene `uebernahme.zaehler`. */
  private uebernahmeZaehler = 0;
  /** Hat die Person etwas geändert? Rückgängig bis zum Anfang macht ihn wieder falsch — außer der Anfang
   *  ist nicht mehr der Stand des Blocks (`bleibtGeaendert`): ältere Schritte fielen aus dem Stapel, oder
   *  die Redaktion ersetzte die Daten. */
  private geaendert = false;
  private bleibtGeaendert = false;
  private vorFeld: Stand | null = null;
  private kwGekuerzt = false;
  /** TV-8 (Review 2, MINOR 2): war der Kurztitel beim Betreten des Titelfelds abgeleitet? Gilt für die
   *  Feldsitzung (Punkt-Kennung → ja/nein). */
  private titelSitzung: { readonly key: string; readonly abgeleitet: boolean } | null = null;
  private bereit = false;
  /** TV-8 (Review, NIT 11): die Daten sind kein Baum v2 — dann nur lesend, mit Grund. */
  private _ungueltig = false;

  /** `sagen`: die Statuszeile (eine Ansage je Bearbeitung, eine unmögliche mit ihrem Grund). */
  constructor(readonly sagen: (text: string) => void) {}

  get texte(): (typeof TEXTE)[keyof typeof TEXTE] {
    return TEXTE[this.kontext?.sprache === 'en' ? 'en' : 'de'];
  }

  /** Der Grund zum Zeigen unter der Leiste („Tiefer als vier Ebenen …“) — nur solange sein Knoten der aktive
   *  ist, bis zum nächsten Schritt oder zur nächsten Auswahl. */
  get ablehnung(): string {
    const a = this.abgelehnt;
    return a && !this.nurLesen && a.key === (this.aktiv?.knoten.key ?? null) ? this.grundText(a.grund) : '';
  }

  get nurLesen(): boolean {
    return this.kontext?.nurLesen === true || this._ungueltig;
  }

  /** Die Daten sind kein Baum v2 (dann nur lesend, mit Grund, ohne Herunterladen). */
  get ungueltig(): boolean {
    return this._ungueltig && !istV2(this.kontext?.antwort);
  }

  /** Veraltet, aber von der Person bearbeitet: gezeigt wird ihr Stand, nicht die Quelle. */
  private get eigenerStand(): boolean {
    return this.geaendert && !this._ungueltig && this.kontext?.nurLesen === true && !this.kontext.antwort;
  }

  /** Neue Daten oder neuer Kontext. Wird der Block nach dem Senden wieder offen (der Zug kam nicht
   *  an), bleibt der gesendete Stand — sonst gingen alle Bearbeitungen still verloren. Nur lesend
   *  zeigt er die Quelle: beantwortet die Antwort der Person, sonst die Daten des Blocks. Ausnahme (Review
   *  UE-E, Befund 3): wurde der bearbeitete Entwurf veraltet, bleibt der Stand der Person stehen, solange es
   *  dieses Element gibt ({@link eigenerStand}) — er geht nicht mit (T-10), lässt sich aber herunterladen. */
  eingaben(daten: Record<string, unknown>, kontext: ModulKontext): void {
    this._ungueltig = !istV2(daten);
    this.daten = this._ungueltig ? LEER : (daten as unknown as EntwurfDaten);
    this.kontext = kontext;
    if (this.nurLesen) this.abgelehnt = null;
    const zaehler = angaben(this.daten).uebernahme?.zaehler;
    const neueUebernahme = typeof zaehler === 'number' && zaehler > this.uebernahmeZaehler;
    if (typeof zaehler === 'number') this.uebernahmeZaehler = Math.max(this.uebernahmeZaehler, zaehler);
    if (!this.bereit || (this.nurLesen && (neueUebernahme || !this.eigenerStand))) {
      const q = this.quelle();
      this.struktur = q.collection;
      this.wurzel = wurzelAus(q);
      this.knoten = angaben(q).knoten ?? {};
    } else if (neueUebernahme) {
      this.uebernehmeRedaktion();
    }
    const q = this.quelle();
    this.fremdeFaecher = fremdeFaecher([{ struktur: q.collection, wurzel: wurzelAus(q), knoten: {} }, this.stand()]);
    this.bereit = true;
  }

  /** TE-4: der Stand aus der Bearbeitungsansicht der Redaktion — wie eine Bearbeitung (ein
   *  Rückgängig-Schritt, `bearbeitet`); der aktive Punkt bleibt, wenn es ihn noch gibt. */
  private uebernehmeRedaktion(): void {
    this.merkeSchritt(this.stand());
    this.bleibtGeaendert = true;
    this.struktur = this.daten.collection;
    this.wurzel = wurzelAus(this.daten);
    this.knoten = angaben(this.daten).knoten ?? {};
    // Review TE, NIT: ein offenes Feld beginnt beim übernommenen Stand — sonst legte das nächste
    // Tippen den Stand vor der Übernahme ein zweites Mal ab, und Rückgängig übersprünge ihn
    if (this.vorFeld) this.vorFeld = this.stand();
    if (this.kwText !== null) this.kwText = this.aktiv ? schlagwortListe(this.aktiv.knoten).join(', ') : '';
    if (this.aktivId && !finde(this.struktur, this.aktivId)) this.aktivId = null;
    this.uebernahmeHinweise = [...(angaben(this.daten).uebernahme?.hinweise ?? [])];
    this.sagen(this.texte.getan.uebernahmeRedaktion);
  }

  private grundText(grund: Grund | 'nichts'): string {
    return grund === 'nichts' ? this.texte.getan.nichtsZuruecknehmen : this.texte.grund[grund];
  }

  /** Ein Schritt geht nicht: den Grund merken (sichtbar) und ansagen. */
  private ablehnen(grund: Grund | 'nichts'): void {
    this.abgelehnt = { grund, key: this.aktiv?.knoten.key ?? null };
    this.sagen(this.grundText(grund));
  }

  private stand(): Stand {
    return { struktur: this.struktur, wurzel: this.wurzel, knoten: this.knoten };
  }

  private quelle(): EntwurfDaten {
    const a = this.kontext?.antwort;
    return a && istV2(a) ? { ...this.daten, ...(a as Partial<EntwurfDaten>) } as EntwurfDaten : this.daten;
  }

  // ── Ansicht ───────────────────────────────────────────────────────────────

  /** TV-8 (Review 2, MINOR 4): Ansicht, sichtbare Einträge und aktiver Punkt einmal je Stand — ein
   *  Zeichnen fragt sie vielfach ab (Baum, Leiste, Detailfeld). Bäume und `offen` sind unveränderlich:
   *  gleiche Objekte, gleiches Ergebnis. */
  private ansichtFuer: { struktur: Baum; offen: ReadonlySet<string>; baum: EntwurfEintrag[]; sichtbar?: EntwurfEintrag[];
    aktivId?: string | null; aktiv?: EntwurfEintrag | null } | null = null;

  private ansichtJetzt(): NonNullable<EntwurfZustand['ansichtFuer']> {
    const a = this.ansichtFuer;
    if (a && a.struktur === this.struktur && a.offen === this.offen) return a;
    this.ansichtFuer = { struktur: this.struktur, offen: this.offen, baum: ansicht(this.struktur, this.offen) };
    return this.ansichtFuer;
  }

  get baum(): EntwurfEintrag[] {
    return this.ansichtJetzt().baum;
  }

  get sichtbar(): EntwurfEintrag[] {
    const a = this.ansichtJetzt();
    return (a.sichtbar ??= flach(a.baum));
  }

  /** Der aktive Punkt; ist er zugeklappt verborgen, sein nächster sichtbarer Vorfahr — nie still
   *  der erste Punkt, sonst träfe die Leiste etwas anderes. */
  get aktiv(): EntwurfEintrag | null {
    const a = this.ansichtJetzt();
    if (a.aktiv !== undefined && a.aktivId === this.aktivId) return a.aktiv;
    const sichtbar = this.sichtbar;
    const id = this.aktivId;
    const kette = id ? [id, ...[...(vorfahren(this.struktur, id) ?? [])].reverse()] : [];
    a.aktivId = id;
    for (const k of kette) {
      const e = sichtbar.find((s) => s.knoten.key === k);
      if (e) return (a.aktiv = e);
    }
    return (a.aktiv = sichtbar[0] ?? null);
  }

  get zahl(): number {
    return anzahl(this.struktur);
  }

  get hatKinder(): boolean {
    return alleMitKindern(this.struktur).length > 0;
  }

  get allesOffen(): boolean {
    return alleMitKindern(this.struktur).every((id) => this.offen.has(id));
  }

  /** Die Statuszeile eines nur lesenden Blocks (leer, solange er offen ist). */
  get status(): string {
    const k = this.kontext;
    if (this._ungueltig && !istV2(k?.antwort)) return this.texte.status.ungueltig;
    if (!k?.nurLesen) return '';
    if (!k.antwort) return this.texte.status.veraltet + (this.eigenerStand ? this.texte.status.eigener : '');
    return this.texte.status[k.antwort['uebernommen'] === true ? 'uebernommen' : 'mitgeschickt'];
  }

  istOffen(e: EntwurfEintrag): boolean {
    return this.offen.has(e.knoten.key);
  }

  setzeOffen(ids: readonly string[], auf: boolean): void {
    const neu = new Set(this.offen);
    ids.forEach((id) => (auf ? neu.add(id) : neu.delete(id)));
    this.offen = neu;
  }

  aktivieren(id: string): void {
    this.abgelehnt = null;
    this.aktivId = id;
  }

  allesUmschalten(): void {
    if (this.allesOffen) this.offen = new Set();
    else this.setzeOffen(alleMitKindern(this.struktur), true);
  }

  /** Die Metadaten aus dem Stand der Person: Wurzel (Vorgaben-Kopf, Übernahme), Labels der genutzten
   *  URIs ergänzt; die Chatbot-Angaben ohne `uebernahme`/`gelesen` (nie hinaus, TE-4), die Angaben je
   *  Punkt nur für Punkte, die es noch gibt. */
  private metadaten(struktur: Baum): EntwurfMetadaten {
    const meta = this.daten.metadata;
    const gen = meta.generation ?? {};
    const { uebernahme: _u, gelesen: _g, knoten: _k, ...boerdi } = gen.boerdi ?? {};
    const da = kennungen(struktur);
    const jeKnoten: Record<string, PunktAngaben> = {};
    for (const [key, eintrag] of Object.entries(this.knoten)) {
      if (!da.has(key)) continue;
      // TV-7: nur die bekannten Angaben (ein alter Merker wie `ausstehend` fiele sonst in der Antwort
      // durch die Schema-Prüfung)
      const neu = ANGABEN.flatMap((f) => (eintrag[f] === undefined ? [] : [[f, eintrag[f]]]));
      if (neu.length) jeKnoten[key] = Object.fromEntries(neu);
    }
    const labels: Record<string, string> = { ...(meta.vocab_labels ?? {}) };
    const merke = (feld: VokabularFeld, uris: readonly string[]): void => {
      for (const u of uris) if (!labels[u]) labels[u] = vokabularLabel(feld, u) ?? u;
    };
    const punkte = (b: Baum): void => b.forEach((k) => {
      VOKABULAR_FELDER.forEach((f) => merke(f, punktWerte(k, f)));
      punkte(kinder(k));
    });
    VOKABULAR_FELDER.forEach((f) => merke(f, rahmenWerte(this.wurzel, f)));
    punkte(struktur);
    const { title, description, version, frame: roh } = this.wurzel;
    // TV-8 (Review, MINOR 3): auch der Rahmen nur mit bekannten URIs — wie die Punkte (`bereinigt`)
    const frame = roh ? Object.fromEntries(VOKABULAR_FELDER.filter((f) => roh[FRAME[f]] !== undefined)
      .map((f) => [FRAME[f], rahmenWerte(this.wurzel, f)])) : undefined;
    return {
      ...meta, title, description, version, vocab_labels: labels,
      generation: {
        ...gen, ...(frame ? { frame } : {}),
        ...(gen.boerdi ? { boerdi: { ...boerdi, ...(Object.keys(jeKnoten).length ? { knoten: jeKnoten } : {}) } } : {}),
      },
    };
  }

  antwortDaten(uebernommen: boolean): Record<string, unknown> {
    // Nachprüfung TG-3d–f, MINOR 2: `quelle_block` (die Auswahl, aus der der Entwurf stammt) geht
    // unverändert zurück — der Server verknüpft damit Inhalte und Ablage
    // Paket N3: `unassigned` ebenso — samt den Inhalten gelöschter Punkte (Review, MINOR 9)
    const struktur = bereinigt(this.struktur, this.texte.neuerPunkt);
    return {
      metadata: this.metadaten(struktur), collection: struktur, unassigned: this.reste,
      uebernommen, bearbeitet: this.geaendert,
    };
  }

  /** Daten zum Herunterladen: der bereinigte Stand (ohne `uebernahme` und `gelesen`). */
  herunterladDaten(): EntwurfDaten {
    const struktur = bereinigt(this.struktur, this.texte.neuerPunkt);
    return { metadata: this.metadaten(struktur), collection: struktur, unassigned: this.reste };
  }

  /** TE-4 (RE-13a): Punkte ohne Titel sperren „Übernehmen“. */
  get leereTitel(): string[] {
    return leereTitel(this.struktur);
  }

  /** Die Labels einer Liste von URIs: aus der Vokabular-Kopie, sonst aus `vocab_labels` der Daten
   *  (Hochschulfächer, TV-8), sonst die URI. */
  labels(feld: VokabularFeld, uris: readonly string[]): string[] {
    const mit = this.daten.metadata.vocab_labels ?? {};
    return uris.map((u) => vokabularLabel(feld, u) ?? (typeof mit[u] === 'string' && mit[u] ? mit[u] : u));
  }

  /** „Übernehmen“ ist gesperrt: ein Titel fehlt, oder der Entwurf ist zu groß für den Chat. */
  get gesperrt(): boolean {
    return this.zuGross || this.leereTitel.length > 0;
  }

  get kannZurueck(): boolean {
    return this.rueck.length > 0;
  }

  /** Review N3, MINOR 9: die nicht zugeordneten Inhalte — dazu die gelöschter Punkte. */
  get reste(): readonly EntwurfRest[] {
    const ausgang = this.quelle();
    return verwaisteInhalte(ausgang.collection, ausgang.unassigned ?? [], this.struktur);
  }

  // ── Bearbeiten ───────────────────────────────────────────────────────────

  /** Einen neuen Stand übernehmen (mit Rückgängig-Schritt) oder den Grund der Ablehnung ansagen. */
  private uebernehmeStand(neu: Baum | Ablehnung, meldung: string): boolean {
    if ('grund' in neu) {
      this.ablehnen(neu.grund);
      return false;
    }
    this.merkeSchritt(this.stand());
    this.struktur = neu;
    this.sagen(meldung);
    return true;
  }

  private merkeSchritt(vorher: Stand): void {
    if (this.rueck.length >= RUECK_HOECHSTENS) this.bleibtGeaendert = true;
    this.rueck = [...this.rueck, vorher].slice(-RUECK_HOECHSTENS);
    this.geaendert = true;
    this.abgelehnt = null;
    // gelten bis zur nächsten Bearbeitung; dieselbe leere Liste bleibt (das Element zeichnet sonst neu)
    if (this.uebernahmeHinweise.length) this.uebernahmeHinweise = [];
  }

  /** TE-4 (RE-13), MS-1: die Vorgaben eines Felds setzen (leer = keine Vorgabe) — ein Rückgängig-Schritt,
   *  angesagt. Dieselben Werte wie bisher ändern nichts. */
  vorgabeSetzen(feld: VokabularFeld, uris: readonly string[]): void {
    if (this.nurLesen) return;
    const r = setzeRahmen(this.struktur, this.wurzel, feld, uris);
    if ('grund' in r) {
      this.ablehnen(r.grund);
      return;
    }
    const neu = rahmenWerte(r.wurzel, feld);
    if (gleich(neu, rahmenWerte(this.wurzel, feld))) return;
    this.merkeSchritt(this.stand());
    this.struktur = r.baum;
    this.wurzel = r.wurzel;
    const t = this.texte;
    this.sagen(neu.length ? t.getan.vorgabe(t.vokabular[feld], this.labels(feld, neu).join(', '))
      : t.getan.vorgabeLeer(t.vokabular[feld]));
  }

  /** TE-4, MS-1: die eigenen Werte des aktiven Punkts setzen (leer = „wie Vorgabe“). Bleiben die Werte des
   *  Punkts gleich, ist es kein Schritt (der Status bliebe sonst grundlos `changed`). */
  vokabularSetzen(feld: VokabularFeld, uris: readonly string[]): void {
    const a = this.aktiv;
    if (!a || this.nurLesen) return;
    const t = this.texte;
    const neu = setzeVokabular(this.struktur, a.knoten.key, feld, uris, this.wurzel);
    const k = 'grund' in neu ? null : finde(neu, a.knoten.key)?.knoten;
    const eigen = k ? eigeneWerte(k, this.wurzel, feld) : [];
    const meldung = t.getan.vokabular(a.knoten.title, t.vokabular[feld], eigen.length ? this.labels(feld, eigen).join(', ') : t.wieOben);
    // MS-Fix (Review MINOR 2/3): verglichen wird, was gilt — [] und der Rahmen sind dasselbe „wie Vorgabe“
    if (k && gleich(wirksameWerte(k, this.wurzel, feld), wirksameWerte(a.knoten, this.wurzel, feld))) {
      return this.sagen(t.getan.vorgabeGilt(this.labels(feld, rahmenWerte(this.wurzel, feld)).join(', ')));
    }
    this.uebernehmeStand(neu, meldung);
  }

  hinzufuegen(wo: 'kind' | 'danach'): Fokus {
    if (this.nurLesen) return null;
    const a = this.aktiv;
    const neu = neuerPunkt(neueKennung(this.struktur), this.texte.neuerPunkt, this.wurzel);
    const r = hinzufuegen(this.struktur, a?.knoten.key ?? null, a ? wo : 'danach', neu);
    const eltern = wo === 'kind' ? a?.knoten.title : null;
    const meldung = eltern ? this.texte.getan.neu(eltern) : this.texte.getan.neuOben;
    if (!this.uebernehmeStand('grund' in r ? r : r.baum, meldung)) return null;
    if (wo === 'kind' && a) this.setzeOffen([a.knoten.key], true);
    this.aktivId = neu.key;
    return 'titel';
  }

  /** `ausLeiste`: der Knopf behält den Fokus (Review U2, Befund 10) — aus dem Baum der Punkt. */
  loeschen(ausLeiste: boolean): Fokus {
    const a = this.aktiv;
    if (!a || this.nurLesen) return null;
    const r = loeschen(this.struktur, a.knoten.key);
    if (!this.uebernehmeStand('grund' in r ? r : r.baum, this.texte.getan.geloescht(a.knoten.title))) return null;
    if (!('grund' in r)) this.aktivId = r.fokus;
    // Befund 15: ohne Punkte bleibt nur „Punkt hinzufügen“ — dorthin.
    if (!this.struktur.length) return 'erster';
    return ausLeiste ? null : 'baum';
  }

  bewegen(art: Bewegung, ausLeiste: boolean): Fokus {
    const a = this.aktiv;
    if (!a || this.nurLesen) return null;
    const id = a.knoten.key;
    const s = this.struktur;
    const neu = art === 'hoch' ? verschieben(s, id, -1) : art === 'runter' ? verschieben(s, id, 1)
      : art === 'ein' ? einruecken(s, id) : ausruecken(s, id);
    const ebene = 'grund' in neu ? 0 : finde(neu, id)?.ebene ?? 0;
    const t = this.texte.getan;
    const meldung = art === 'ein' || art === 'aus' ? t[art](a.knoten.title, ebene) : t[art](a.knoten.title);
    if (!this.uebernehmeStand(neu, meldung)) return null;
    this.setzeOffen(vorfahren(this.struktur, id) ?? [], true);   // der Punkt bleibt sichtbar
    return ausLeiste ? null : 'baum';
  }

  /** Der aktive Punkt bleibt — fehlt er im alten Stand, sein Geschwister oder Elternpunkt; seine
   *  Vorfahren werden aufgeklappt. `imBaum`: stand der Fokus im Baum, bleibt er dort. */
  rueckgaengig(imBaum: boolean): Fokus {
    if (this.nurLesen) return null;
    const r = this.rueck;
    if (!r.length) {
      this.ablehnen('nichts');
      return null;
    }
    const jetzt = this.struktur;
    const { struktur: alt, wurzel, knoten } = r[r.length - 1];
    const id = this.aktiv?.knoten.key ?? null;
    const fund = id ? finde(jetzt, id) : null;
    const kandidaten = [id, fund?.geschwister[fund.index - 1]?.key, fund?.geschwister[fund.index + 1]?.key, fund?.eltern];
    const ziel = kandidaten.find((k): k is string => !!k && !!finde(alt, k)) ?? alt[0]?.key ?? null;
    this.struktur = alt;
    this.wurzel = wurzel;
    this.knoten = knoten;
    this.uebernahmeHinweise = [];
    this.abgelehnt = null;
    this.rueck = r.slice(0, -1);
    this.geaendert = r.length > 1 || this.bleibtGeaendert;
    this.aktivId = ziel;
    if (ziel) this.setzeOffen(vorfahren(alt, ziel) ?? [], true);
    this.sagen(this.texte.getan.rueckgaengig);
    return imBaum ? 'baum' : null;
  }

  /** Beim Betreten eines Felds den Stand merken: die erste Änderung darin wird EIN Rückgängig-Schritt. */
  feldBetreten(feld: Feld): void {
    this.vorFeld = this.stand();
    const a = this.aktiv;
    this.titelSitzung = feld === 'titel' && a ? { key: a.knoten.key, abgeleitet: !eigenerKurztitel(a.knoten) } : null;
    if (feld === 'keywords') this.kwText = this.aktiv ? schlagwortListe(this.aktiv.knoten).join(', ') : '';
  }

  feldAendern(feld: Feld, wert: string): void {
    const a = this.aktiv;
    if (!a || this.nurLesen) return;
    if (this.vorFeld) {
      this.merkeSchritt(this.vorFeld);
      this.vorFeld = null;
    }
    let felder: { titel?: string; kurztitel?: string; beschreibung?: string; keywords?: readonly string[]; kurztitelAbgeleitet?: boolean } = { [feld]: wert };
    if (feld === 'titel' && this.titelSitzung?.key === a.knoten.key) felder = { ...felder, kurztitelAbgeleitet: this.titelSitzung.abgeleitet };
    if (feld === 'keywords') {
      this.kwText = wert;
      felder = { keywords: schlagworte(wert, KEYWORDS, KEYWORD_ZEICHEN) };
      // Review U2, Befund 8: was wegfällt, wird gesagt — einmal je Überschreiten, nicht je Taste.
      const roh = wert.split(',').map((w) => w.trim()).filter(Boolean);
      const gekuerzt = roh.length > KEYWORDS || roh.some((w) => w.length > KEYWORD_ZEICHEN);
      if (gekuerzt && !this.kwGekuerzt) this.sagen(this.texte.kwGekuerzt);
      this.kwGekuerzt = gekuerzt;
    }
    const neu = setzeFelder(this.struktur, a.knoten.key, felder);
    if (!('grund' in neu)) this.struktur = neu;
  }

  feldGeschlossen(): void {
    this.kwText = null;
    this.vorFeld = null;
    this.kwGekuerzt = false;
    this.titelSitzung = null;
  }
}
