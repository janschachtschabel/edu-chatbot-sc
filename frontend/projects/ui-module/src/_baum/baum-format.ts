/**
 * Der Baum v2 des Themenbaumgenerators (`wlo.themenbaum@2`) als Typen — die EINE Beschreibung für beide
 * Themenbaum-Module (Plan 2026-12-25, EF-1/EF-2): der Bestand (`ui-themenbaum`) liest daraus nur, was die
 * Anzeige braucht, der Entwurf (`ui-strukturentwurf`) bearbeitet ihn. Verbindlich sind die Manifeste.
 *
 * Nur Typen, kein Laufzeitcode: der Bestand steckt im Haupt-Widget, der Entwurf wird nachgeladen.
 */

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
  /** Eindeutig nur in SEINEM Baum — jeder nachgeladene Zweig zählt neu. */
  readonly key: string;
  readonly title: string;
  /** Kurztitel (höchstens `KURZTITEL_ZEICHEN`); leer oder gleich `kurztitelAus`: abgeleitet. */
  readonly shorttitle?: string;
  readonly nodeId?: string;
  readonly status?: PunktStatus;
  readonly origin?: EntwurfHerkunft;
  /** Konfidenz eines Vorschlags (`status: suggested`). */
  readonly confidence?: number;
  readonly properties?: Properties;
  /** TG-3f/N3: die Inhalte des Punkts. Alle Bearbeitungsregeln übernehmen sie mit dem Punkt (`...rest`);
   *  beim Löschen gehen sie nach `unassigned` (`verwaisteInhalte`, Review N3). */
  readonly contents?: readonly EntwurfInhalt[];
  readonly subcollections?: readonly EntwurfKnoten[];
}

export type Baum = readonly EntwurfKnoten[];

/** Je Punkt, was nur der Chatbot braucht (`boerdi.knoten[key]`). */
export interface PunktAngaben {
  /** Fundstelle im Dokument (Anzeige), etwa „S. 3“. */
  readonly fundstelle?: string;
  readonly abschnitte?: readonly string[];
  /** Fach als Freitext ohne Vokabular-URI (nur Anzeige). */
  readonly fach?: string;
  /** EF-5: Zahl der Inhalte in edu-sharing einschließlich der Unterthemen; fehlt, wenn unbekannt. */
  readonly inhalte_anzahl?: number;
  /** Themenseite oder Sammlung in edu-sharing. */
  readonly url?: string;
  /** In edu-sharing gibt es mehr Unterthemen, als hier stehen. */
  readonly mehr?: boolean;
  /** N5: die Unterthemen ließen sich gerade nicht lesen (`ausfall`) bzw. das Repository gibt sie
   *  nicht heraus (`gesperrt`). */
  readonly nicht_lesbar?: 'ausfall' | 'gesperrt';
}

/** Was nur der Chatbot braucht (`metadata.generation.boerdi`, NV-2). */
export interface BoerdiAngaben {
  readonly quelle?: 'ki' | 'wlo' | 'ordner' | 'dokument';
  /** Nachprüfung TG-3d–f, MINOR 2: die block_id der Auswahl (`quelle: ordner`). */
  readonly quelle_block?: string;
  readonly thema?: string;
  readonly wurzel_wlo_id?: string;
  readonly gekuerzt?: boolean;
  /** Die Sammlung der Wurzel in edu-sharing. */
  readonly wurzel_url?: string;
  /** Die erste Ebene hat in edu-sharing mehr Unterthemen, als hier stehen. */
  readonly wurzel_mehr?: boolean;
  /** U2 (Review, Befund 9): das Backend erlaubt „Als Entwurf bearbeiten“ (Entwurf im Studio aktiv). */
  readonly entwurf_moeglich?: boolean;
  /** Nur am nachgeladenen Zweig: das Repository gibt ihn nicht heraus. */
  readonly nicht_lesbar?: 'gesperrt';
  /** Fach, Bildungsstufe und Zielgruppe als Freitext (ohne Vokabular-URI) — seit MS-2 auch als Liste. */
  readonly fach?: string | readonly string[];
  readonly bildungsstufe?: string | readonly string[];
  readonly zielgruppe?: string | readonly string[];
  /** Paket N3: Name je Material-Nummer (`contents[].id`, `unassigned[].id`). */
  readonly inhalte?: Readonly<Record<string, string>>;
  readonly knoten?: Readonly<Record<string, PunktAngaben>>;
  readonly ohne_texte?: boolean;
  /** Plan 2026-11-19, A6: was der Entwurf aus dem Dokument gelesen hat — nur Anzeige, nie in Antwort
   *  oder Download. */
  readonly gelesen?: readonly EntwurfGelesen[];
  /** Plan 2026-12-15 (TE-3/TE-4): nur das System — der Stand kam aus der Bearbeitungsansicht der
   *  Redaktion. Steigt `zaehler`, übernimmt das Modul ihn. Nie in Antwort oder Download. */
  readonly uebernahme?: EntwurfUebernahme;
}

export interface EntwurfGeneration {
  readonly frame?: Rahmen;
  readonly boerdi?: BoerdiAngaben;
}

export interface EntwurfMetadaten {
  readonly title: string;
  readonly description?: string;
  readonly target_audience?: string;
  readonly created_at?: string;
  readonly author?: string;
  readonly schema_version?: string;
  readonly version?: string;
  readonly based_on?: string | null;
  /** URI → Label für alle genutzten URIs. */
  readonly vocab_labels?: Readonly<Record<string, string>>;
  readonly generation?: EntwurfGeneration;
}

/** Die Blockdaten: ein Baum v2. */
export interface EntwurfDaten {
  readonly metadata: EntwurfMetadaten;
  readonly collection: Baum;
  /** Paket N3: Materialien, die keinem Punkt zugeordnet sind. */
  readonly unassigned?: readonly EntwurfRest[];
}

export interface EntwurfUebernahme {
  readonly quelle: 'redaktion';
  readonly zaehler: number;
  readonly hinweise?: readonly string[];
}

/** Plan 2026-11-19, A6: je Dokument Name, Zeichen, Weg, Anfang und Abschnittstitel (Manifest). */
export interface EntwurfGelesen {
  readonly name: string;
  readonly zeichen: number;
  readonly weg: 'ganz' | 'gekuerzt' | 'gliederung';
  readonly anfang: string;
  readonly abschnitte: readonly string[];
}
