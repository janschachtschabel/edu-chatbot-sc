/**
 * Herunterladen des Strukturentwurfs (Paket U2-e, Plan 2026-11-04 T-12) — ohne Angular.
 *
 * JSON und Markdown (eingerückte Liste mit Beschreibung und Schlagworten). Die Übergabe an andere
 * Dienste (Kestra, B-API) bleibt offen; bis dahin ist die Datei die Übergabe.
 *
 * Plan 2026-12-15, TV-5 (NV-1/NV-11): die Blockdaten SIND der Baum v2 des Themenbaumgenerators
 * (`metadata`, `collection`, `unassigned`); die Angaben, die nur der Chatbot braucht, stehen unter
 * `metadata.generation.boerdi` (NV-2). Das JSON trägt den Dokumenttyp `wlo.themenbaum@2` — wie der
 * Vorgangsteil `draft` (`services/ablauf/typen.py`) und die Anzeige-Art im Studio.
 */
import type { Baum, EntwurfKnoten, EntwurfRest, Rahmen } from './entwurf-regeln';

/** Je Punkt, was nur der Chatbot braucht (`boerdi.knoten[key]`). */
export interface PunktAngaben {
  /** Fundstelle im Dokument (Anzeige), etwa „S. 3“. */
  readonly fundstelle?: string;
  readonly abschnitte?: readonly string[];
  /** Fach als Freitext ohne Vokabular-URI (nur Anzeige). */
  readonly fach?: string;
}

/** Was nur der Chatbot braucht (`metadata.generation.boerdi`, NV-2). */
export interface BoerdiAngaben {
  readonly quelle?: 'ki' | 'wlo' | 'ordner' | 'dokument';
  /** Nachprüfung TG-3d–f, MINOR 2: die block_id der Auswahl (`quelle: ordner`). */
  readonly quelle_block?: string;
  readonly thema?: string;
  readonly wurzel_wlo_id?: string;
  readonly gekuerzt?: boolean;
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

export const DOKUMENTTYP = 'wlo.themenbaum@2';

/** Die Chatbot-Angaben eines Entwurfs (leer, wenn er keine trägt). */
export const angaben = (d: EntwurfDaten): BoerdiAngaben => d.metadata?.generation?.boerdi ?? {};

/** MS-Nachzug: der Freitext eines Felds — eine Liste mit „, “ verbunden. */
export function freitext(a: BoerdiAngaben, feld: 'fach' | 'stufe' | 'rolle'): string | undefined {
  const v = feld === 'fach' ? a.fach : feld === 'stufe' ? a.bildungsstufe : a.zielgruppe;
  return (typeof v === 'string' ? v : v?.join(', ')) || undefined;
}

/** Die Metadaten ohne die Systemfelder (`uebernahme`, `gelesen`) — für Antwort und Download. */
export function ohneSystem(m: EntwurfMetadaten): EntwurfMetadaten {
  const gen = m.generation;
  if (!gen?.boerdi) return m;
  const { uebernahme: _u, gelesen: _g, ...boerdi } = gen.boerdi;
  return { ...m, generation: { ...gen, boerdi } };
}

export function alsJson(daten: EntwurfDaten): string {
  // Paket N3: die Verweise (`contents` je Punkt, `unassigned`) reisen mit — so sind die Inhalte in
  // edu-sharing wiederzufinden. TE-4: `uebernahme` und `gelesen` nie
  const { metadata, collection, unassigned } = daten;
  const dokument = { typ: DOKUMENTTYP, metadata: ohneSystem(metadata), collection, unassigned: unassigned ?? [] };
  return `${JSON.stringify(dokument, null, 2)}\n`;
}

/** Ein Text als Markdown-Inhalt (Review U2, Befund 7): eine Zeile, Auszeichnungs- und
 *  HTML-Zeichen maskiert — Titel der Person bauen die Liste nicht um. */
function md(text: string): string {
  return text.replace(/\s+/g, ' ').trim().replace(/[\\`*_[\]<>|~]/g, '\\$&');
}

/** MS-1: `punkt` beschreibt die eigenen Vokabularwerte eines Punkts als Zeile (leer: keine). */
type PunktZeile = (k: EntwurfKnoten) => string;

function zeilen(baum: Baum, einzug: string, schlagworte: string, punkt?: PunktZeile): string[] {
  return baum.flatMap((k) => {
    const beschreibung = k.properties?.['cm:description']?.[0] ?? '';
    const kw = k.properties?.['cclom:general_keyword'] ?? [];
    const werte = punkt?.(k);
    return [
      `${einzug}- **${md(k.title)}**${beschreibung ? ` — ${md(beschreibung)}` : ''}`,
      ...(kw.length ? [`${einzug}  ${schlagworte}: ${kw.map(md).join(', ')}`] : []),
      ...(werte ? [`${einzug}  ${md(werte)}`] : []),
      ...zeilen(k.subcollections ?? [], `${einzug}  `, schlagworte, punkt),
    ];
  });
}

/** `beschriftung`: die Wörter der Sprache („Fach“, „Bildungsstufe“, „Zielgruppe“, „Schlagworte“);
 *  `werte`: die Labels des Rahmens, je Feld alle (sonst die Freitexte der Chatbot-Angaben); `punkt`: die
 *  eigenen Werte eines Punkts als Zeile (MS-1). */
export function alsMarkdown(
  daten: EntwurfDaten,
  beschriftung: { readonly fach: string; readonly stufe: string; readonly rolle?: string; readonly schlagworte: string },
  werte: { readonly fach?: string; readonly stufe?: string; readonly rolle?: string } = {},
  punkt?: PunktZeile,
): string {
  const a = angaben(daten);
  const fach = werte.fach || freitext(a, 'fach');
  const stufe = werte.stufe || freitext(a, 'stufe');
  const rolle = werte.rolle || freitext(a, 'rolle');
  const zeile = [
    fach ? `${beschriftung.fach}: ${md(fach)}` : '',
    stufe ? `${beschriftung.stufe}: ${md(stufe)}` : '',
    rolle && beschriftung.rolle ? `${beschriftung.rolle}: ${md(rolle)}` : '',
  ].filter(Boolean).join(' · ');
  return [`# ${md(daten.metadata.title)}`, ...(zeile ? ['', zeile] : []), '',
    ...zeilen(daten.collection, '', beschriftung.schlagworte, punkt), ''].join('\n');
}

const UMLAUTE: Readonly<Record<string, string>> = { ä: 'ae', ö: 'oe', ü: 'ue', ß: 'ss' };

/** `Optik in Klasse 8` → `optik-in-klasse-8.json`. Wie `ui-inhaltsrahmen/inhaltsrahmen.dateiname`
 *  (Module importieren einander nicht — eigene Kopie der acht Zeilen). */
export function dateiname(titel: string, endung: 'json' | 'md'): string {
  const stamm = (titel || '')
    .toLowerCase()
    .replace(/[äöüß]/g, (z) => UMLAUTE[z])
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .slice(0, 60)
    .replace(/^-+|-+$/g, '');
  return `${stamm || 'entwurf'}.${endung}`;
}
