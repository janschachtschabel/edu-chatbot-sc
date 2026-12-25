/** Die Texte des Strukturentwurfs, de und en (Plan U1 §3.5: eigene Texte im Modul). */
import { type Hinweis, KINDER_MAX, OBEN_MAX, OBEN_MIN } from './entwurf-pruefung';
import type { Grund } from './entwurf-regeln';

const zahl = (n: number, eins: string, viele: string, ort: string) =>
  n === 1 ? `1 ${eins}` : `${n.toLocaleString(ort)} ${viele}`;

export const TEXTE = {
  de: {
    marke: { ki: 'Entwurf (KI)', wlo: 'Entwurf (aus edu-sharing)', ordner: 'Entwurf (aus Ordnern)', dokument: 'Entwurf (aus Dokument)' },
    punkte: (n: number) => zahl(n, 'Knoten', 'Knoten', 'de-DE'),
    gekuerzt: 'Die Sammlung in edu-sharing hat mehr Knoten, als der Entwurf übernommen hat.',
    // R4: Hinweise nach dem Leitfaden — Richtwerte, keine Sperre
    hinweiseTitel: (n: number) => `Hinweise zur Struktur (${n.toLocaleString('de-DE')})`,
    strukturHinweis: (h: Hinweis): string => {
      switch (h.code) {
        case 'oben': return `Oben ${h.anzahl === 1 ? 'steht' : 'stehen'} ${h.anzahl} Knoten – üblich sind ${OBEN_MIN} bis ${OBEN_MAX}.`;
        case 'tief': return `Der Baum geht ${h.anzahl} Ebenen tief – flacher ist übersichtlicher.`;
        case 'einzelkind': return `„${h.titel}“ hat genau einen Unterknoten – fasse ihn mit dem übergeordneten Knoten zusammen oder ergänze weitere.`;
        case 'breit': return `„${h.titel}“ hat ${h.anzahl} Unterknoten – üblich sind höchstens ${KINDER_MAX}.`;
        case 'name': return `„${h.titel}“: Jahreszahl, Klasse, Format oder Sammelbegriff im Namen – das beschreibt Inhalte, ist aber kein Thema.`;
        case 'doppelt': return `„${h.titel}“ steht mehrfach auf derselben Ebene.`;
        case 'weitere': return `… und ${h.anzahl} weitere.`;
      }
    },
    gekuerztOrdner: 'Der Ordner hat mehr Ebenen oder Unterordner, als der Entwurf übernommen hat.',
    // Plan 2026-11-19, A6: die Rückkontrolle „Gelesener Text“
    // Review A, NIT 14: [vor, nach] um den Namen (der steht als <bdi> dazwischen)
    gelesenTitel: (n: number): [string, string] => ['Gelesener Text (', `, ${n.toLocaleString('de-DE')} Zeichen)`],
    gelesenWeg: {
      ganz: 'Gelesen: der ganze Text.',
      gekuerzt: 'Gelesen: der Anfang des Texts – das Dokument ist für das KI-Modell zu lang.',
      gliederung: 'Gelesen: nur die Überschriften – der ganze Text ließ sich nicht rechtzeitig prüfen.',
    } as Record<string, string>,
    gelesenAbschnitte: 'Erkannte Abschnitte',
    gelesenAnfang: (name: string) => `Anfang des gelesenen Texts (${name})`,
    leer: 'Der Entwurf ist leer.',
    // Plan 2026-11-16, TG-3f: die Dateien des Ordners am Punkt — nur ihre Zahl
    dateien: (n: number) => zahl(n, 'Datei', 'Dateien', 'de-DE'),
    // Paket N3: aus Materialien (nicht aus Ordnern) zählt der Baum Materialien; aufklappbar die
    // Titel — beim gewählten Punkt und die ohne Punkt; was in edu-sharing liegt, heißt „Inhalt“ (UE-E)
    materialien: (n: number) => zahl(n, 'Inhalt', 'Inhalte', 'de-DE'),
    // neben der Zahl aus edu-sharing: zwei Zahlen, zwei Namen (EF-6)
    zugeordnet: (n: number) => `${n} zugeordnet`,
    // zweites Review, NIT 6: aus Ordnern heißen sie „Dateien“ (wie im Baum)
    inhalteTitel: (n: number, dateien = false) =>
      `An diesem Knoten: ${dateien ? zahl(n, 'Datei', 'Dateien', 'de-DE') : zahl(n, 'Inhalt', 'Inhalte', 'de-DE')}`,
    nichtZugeordnet: (n: number, dateien = false) =>
      `Nicht zugeordnet: ${dateien ? zahl(n, 'Datei', 'Dateien', 'de-DE') : zahl(n, 'Inhalt', 'Inhalte', 'de-DE')}`,
    // TV-5: ein Material ohne Namen in den Angaben (Baum v2 trägt nur die Nummer); TV-8: aus Ordnern „Datei“
    material: (id: string, datei = false) => `${datei ? 'Datei' : 'Inhalt'} ${id}`,
    gekuerztInhalte: 'Es gibt mehr Inhalte, als der Entwurf aufnehmen kann (höchstens 500); die übrigen fehlen hier.',
    allesAuf: 'Alles aufklappen',
    allesZu: 'Alles zuklappen',
    // Review-Befund 6: der Gruppenname der Leiste klingt nicht wie „Knoten bearbeiten“
    bearbeiten: (t: string) => `Umbauen: ${t}`,
    // Gestaltung 2026-12-17: die zugeklappten Bereiche unter dem Baum (der Titel folgt als eigener Text)
    knotenBearbeiten: 'Knoten bearbeiten: ',
    fertig: 'Fertig',
    giltSofort: 'Deine Änderungen am Knoten gelten sofort.',
    vorgabenKeine: 'keine',
    vokabularGruppe: 'Fach, Bildungsstufe, Zielgruppe',
    eigeneWahl: (felder: string) => `eigene Wahl bei ${felder}`,
    unterpunkt: 'Unterknoten',
    danach: 'Auf gleicher Ebene',
    ersterPunkt: 'Knoten hinzufügen',
    hoch: 'Hoch',
    runter: 'Runter',
    ein: 'Einrücken',
    aus: 'Ausrücken',
    loeschen: 'Löschen',
    rueckgaengig: 'Rückgängig',
    details: (t: string) => `Angaben zu ${t}`,
    titel: 'Titel',
    beschreibung: 'Beschreibung',
    keywords: 'Schlagworte (durch Komma getrennt)',
    schlagworte: 'Schlagworte',
    fach: 'Fach',
    stufe: 'Bildungsstufe',
    // Plan 2026-12-15, TE-4: Vorgaben-Kopf (RE-13), Vokabular je Punkt, Kurztitel, Eingabeprüfung (RE-13a)
    vokabular: { fach: 'Fach', stufe: 'Bildungsstufe', rolle: 'Zielgruppe' },
    vorgaben: 'Vorgaben für alle Knoten',
    keineVorgabe: 'keine Vorgabe',
    wieOben: 'wie Vorgabe',
    wieObenMit: (l: string) => `wie Vorgabe (${l})`,
    // MS-1: Mehrfachauswahl je Feld; am Punkt „wie Vorgabe“ = ohne eigene Wahl
    wieDieVorgaben: 'Wie die Vorgaben',
    wieObenHinweis: 'Ohne eigene Wahl gilt die Vorgabe.',
    filter: (f: string) => `${f} filtern`,
    // MS-Fix (Review NIT 8): der Filter trifft nichts
    keineTreffer: 'Keine Treffer',
    treffer: (n: number) => `${n} Treffer`,
    kurztitel: 'Kurztitel',
    kurztitelHinweis: 'Höchstens 20 Zeichen. Leer: der Titel, gekürzt (steht grau im Feld).',
    titelFehlt: 'Der Titel fehlt.',
    gesperrt: (n: number) => n === 1
      ? 'Ein Knoten hat keinen Titel. Ergänze ihn, dann kannst du übernehmen.'
      : `${n.toLocaleString('de-DE')} Knoten haben keinen Titel. Ergänze sie, dann kannst du übernehmen.`,
    grosseAnsicht: 'In großer Ansicht bearbeiten',
    zuGross: 'Der Entwurf ist zu groß (über 1 000 000 Bytes): So geht er weder an die große Ansicht noch in den Chat. Kürze Beschreibungen oder Schlagworte, oder entferne Knoten.',
    uebernahmeHinweise: 'Hinweise zur Übernahme',
    keineBeschreibung: 'Keine Beschreibung.',
    neuerPunkt: 'Neuer Knoten',
    uebernehmen: 'Ganzen Entwurf übernehmen',
    json: 'Als JSON herunterladen',
    markdown: 'Als Markdown herunterladen',
    hinweis: 'Ändere den Entwurf hier. Mit „Ganzen Entwurf übernehmen“ oder deiner nächsten Nachricht geht er an den Chat – danach lässt er sich hier nicht mehr ändern. Tasten im Baum: F2 umbenennen, Entf löschen, Alt+Umschalt+Pfeile verschieben und einrücken, Strg+Z rückgängig.',
    kwHinweis: 'Höchstens 8 Schlagworte, je bis 40 Zeichen.',
    kwGekuerzt: 'Höchstens 8 Schlagworte, je bis 40 Zeichen — der Rest fällt weg.',
    uebernommenText: (t: string, n: number) => `Entwurf „${t}“ übernommen (${zahl(n, 'Knoten', 'Knoten', 'de-DE')}).`,
    status: {
      uebernommen: 'Entwurf übernommen. Er lässt sich hier nicht mehr ändern.',
      mitgeschickt: 'Mit deiner Nachricht gesendet.',
      veraltet: 'Dieser Entwurf ist nicht mehr offen.',
      eigener: ' Du siehst deinen bearbeiteten Stand.',
      // TV-8 (Review, NIT 11): Daten, die kein Baum v2 sind
      ungueltig: 'Dieser Entwurf lässt sich nicht lesen.',
    },
    getan: {
      neu: (t: string) => `Neuer Knoten unter „${t}“. Titel eingeben.`,
      neuOben: 'Neuer Knoten. Titel eingeben.',
      geloescht: (t: string) => `„${t}“ gelöscht. Rückgängig mit Strg+Z.`,
      hoch: (t: string) => `„${t}“ nach oben verschoben.`,
      runter: (t: string) => `„${t}“ nach unten verschoben.`,
      ein: (t: string, e: number) => `„${t}“ eingerückt, Ebene ${e}.`,
      aus: (t: string, e: number) => `„${t}“ ausgerückt, Ebene ${e}.`,
      rueckgaengig: 'Rückgängig gemacht.',
      nichtsZuruecknehmen: 'Nichts zum Rückgängigmachen.',
      uebernahmeRedaktion: 'Aus der Bearbeitungsansicht übernommen.',
      vorgabe: (f: string, l: string) => `Vorgabe ${f}: ${l}. Gilt für alle Knoten ohne eigenen Wert.`,
      vorgabeLeer: (f: string) => `Keine Vorgabe mehr für ${f}.`,
      vokabular: (t: string, f: string, w: string) => `${f} von „${t}“: ${w}.`,
      // MS-Fix (Review MINOR 3): die geerbte Vorgabe abgewählt — sie bleibt, und warum
      vorgabeGilt: (l: string) => `„${l}“ ist die Vorgabe. Ohne eigene Wahl gilt sie; wähle andere Werte, um sie zu ersetzen.`,
    },
    grund: {
      tiefe: 'Tiefer als vier Ebenen geht nicht.',
      kinder: 'Hier ist kein Platz mehr (höchstens 15 Unterknoten, oben 30).',
      gesamt: 'Höchstens 250 Knoten je Entwurf.',
      oben: 'Schon ganz oben.',
      unten: 'Schon ganz unten.',
      erster: 'Der erste Knoten lässt sich nicht einrücken.',
      oberste: 'Schon auf der obersten Ebene.',
      fehlt: 'Dieser Knoten fehlt.',
      wert: 'Diesen Wert gibt es in der Liste nicht.',
      werte: 'Höchstens 500 Werte je Feld.',
    } satisfies Record<Grund, string>,
  },
  en: {
    marke: { ki: 'Draft (AI)', wlo: 'Draft (from edu-sharing)', ordner: 'Draft (from folders)', dokument: 'Draft (from document)' },
    punkte: (n: number) => zahl(n, 'node', 'nodes', 'en-GB'),
    gekuerzt: 'The collection in edu-sharing has more nodes than the draft took over.',
    hinweiseTitel: (n: number) => `Notes on the structure (${n.toLocaleString('en-GB')})`,
    strukturHinweis: (h: Hinweis): string => {
      switch (h.code) {
        case 'oben': return `There ${h.anzahl === 1 ? 'is 1 node' : `are ${h.anzahl} nodes`} at the top – ${OBEN_MIN} to ${OBEN_MAX} is usual.`;
        case 'tief': return `The tree is ${h.anzahl} levels deep – flatter is clearer.`;
        case 'einzelkind': return `“${h.titel}” has exactly one child node – merge it with its parent or add more.`;
        case 'breit': return `“${h.titel}” has ${h.anzahl} child nodes – at most ${KINDER_MAX} is usual.`;
        case 'name': return `“${h.titel}”: year, grade, format or catch-all in the name – that describes content, not a topic.`;
        case 'doppelt': return `“${h.titel}” appears more than once on the same level.`;
        case 'weitere': return `… and ${h.anzahl} more.`;
      }
    },
    gekuerztOrdner: 'The folder has more levels or subfolders than the draft took over.',
    gelesenTitel: (n: number): [string, string] => ['Text read (', `, ${n.toLocaleString('en-GB')} characters)`],
    gelesenWeg: {
      ganz: 'Read: the whole text.',
      gekuerzt: 'Read: the beginning of the text – the document is too long for the AI model.',
      gliederung: 'Read: the headings only – the whole text could not be checked in time.',
    } as Record<string, string>,
    gelesenAbschnitte: 'Sections found',
    gelesenAnfang: (name: string) => `Beginning of the text read (${name})`,
    leer: 'The draft is empty.',
    dateien: (n: number) => zahl(n, 'file', 'files', 'en'),
    materialien: (n: number) => zahl(n, 'item', 'items', 'en'),
    zugeordnet: (n: number) => `${n} assigned`,
    inhalteTitel: (n: number, dateien = false) =>
      `At this node: ${dateien ? zahl(n, 'file', 'files', 'en') : zahl(n, 'item', 'items', 'en')}`,
    nichtZugeordnet: (n: number, dateien = false) =>
      `Not assigned: ${dateien ? zahl(n, 'file', 'files', 'en') : zahl(n, 'item', 'items', 'en')}`,
    material: (id: string, datei = false) => `${datei ? 'File' : 'Item'} ${id}`,
    gekuerztInhalte: 'There are more items than the draft can hold (at most 500); the rest is missing here.',
    allesAuf: 'Expand all',
    allesZu: 'Collapse all',
    bearbeiten: (t: string) => `Restructure: ${t}`,
    knotenBearbeiten: 'Edit node: ',
    fertig: 'Done',
    giltSofort: 'Your changes to the node apply at once.',
    vorgabenKeine: 'none',
    vokabularGruppe: 'Subject, educational level, target group',
    eigeneWahl: (felder: string) => `own choice for ${felder}`,
    unterpunkt: 'Child node',
    danach: 'On the same level',
    ersterPunkt: 'Add node',
    hoch: 'Up',
    runter: 'Down',
    ein: 'Indent',
    aus: 'Outdent',
    loeschen: 'Delete',
    rueckgaengig: 'Undo',
    details: (t: string) => `Details of ${t}`,
    titel: 'Title',
    beschreibung: 'Description',
    keywords: 'Keywords (comma-separated)',
    schlagworte: 'Keywords',
    fach: 'Subject',
    stufe: 'Educational level',
    vokabular: { fach: 'Subject', stufe: 'Educational level', rolle: 'Target group' },
    vorgaben: 'Defaults for all nodes',
    keineVorgabe: 'no default',
    wieOben: 'as default',
    wieObenMit: (l: string) => `as default (${l})`,
    wieDieVorgaben: 'Same as defaults',
    wieObenHinweis: 'Without a choice of its own, the default applies.',
    filter: (f: string) => `Filter: ${f}`,
    keineTreffer: 'No matches',
    treffer: (n: number) => (n === 1 ? '1 match' : `${n} matches`),
    kurztitel: 'Short title',
    kurztitelHinweis: 'At most 20 characters. Empty: the title, shortened (shown greyed out in the field).',
    titelFehlt: 'The title is missing.',
    gesperrt: (n: number) => n === 1
      ? 'One node has no title. Add it, then you can accept.'
      : `${n.toLocaleString('en-GB')} nodes have no title. Add them, then you can accept.`,
    grosseAnsicht: 'Edit in large view',
    zuGross: 'The draft is too large (over 1,000,000 bytes): it cannot go to the large view or to the chat like this. Shorten descriptions or keywords, or remove nodes.',
    uebernahmeHinweise: 'Notes on the transfer',
    keineBeschreibung: 'No description.',
    neuerPunkt: 'New node',
    uebernehmen: 'Accept whole draft',
    json: 'Download as JSON',
    markdown: 'Download as Markdown',
    hinweis: 'Edit the draft here. “Accept whole draft” or your next message sends it to the chat – after that it can no longer be edited here. Keys in the tree: F2 rename, Delete remove, Alt+Shift+arrows move and indent, Ctrl+Z undo.',
    kwHinweis: 'At most 8 keywords, up to 40 characters each.',
    kwGekuerzt: 'At most 8 keywords, up to 40 characters each — the rest is dropped.',
    uebernommenText: (t: string, n: number) => `Draft “${t}” accepted (${zahl(n, 'node', 'nodes', 'en-GB')}).`,
    status: {
      uebernommen: 'Draft accepted. It can no longer be edited here.',
      mitgeschickt: 'Sent with your message.',
      veraltet: 'This draft is no longer open.',
      eigener: ' You see your edited version.',
      ungueltig: 'This draft cannot be read.',
    },
    getan: {
      neu: (t: string) => `New node under “${t}”. Enter a title.`,
      neuOben: 'New node. Enter a title.',
      geloescht: (t: string) => `“${t}” deleted. Undo with Ctrl+Z.`,
      hoch: (t: string) => `“${t}” moved up.`,
      runter: (t: string) => `“${t}” moved down.`,
      ein: (t: string, e: number) => `“${t}” indented, level ${e}.`,
      aus: (t: string, e: number) => `“${t}” outdented, level ${e}.`,
      rueckgaengig: 'Undone.',
      nichtsZuruecknehmen: 'Nothing to undo.',
      uebernahmeRedaktion: 'Taken over from the editing view.',
      vorgabe: (f: string, l: string) => `Default ${f}: ${l}. Applies to all nodes without their own value.`,
      vorgabeLeer: (f: string) => `No default for ${f} any more.`,
      vokabular: (t: string, f: string, w: string) => `${f} of “${t}”: ${w}.`,
      vorgabeGilt: (l: string) => `“${l}” is the default. Without a choice of its own it applies; pick other values to replace it.`,
    },
    grund: {
      tiefe: 'No deeper than four levels.',
      kinder: 'No more room here (at most 15 child nodes, 30 at the top).',
      gesamt: 'At most 250 nodes per draft.',
      oben: 'Already at the top.',
      unten: 'Already at the bottom.',
      erster: 'The first node cannot be indented.',
      oberste: 'Already on the top level.',
      fehlt: 'This node is missing.',
      wert: 'This value is not in the list.',
      werte: 'At most 500 values per field.',
    } satisfies Record<Grund, string>,
  },
} as const;
