# ui_themenbaum

Die Unterthemen eines WLO-Fachportals oder einer Sammlung als aufklappbarer Baum (Paket U1-e) —
das erste Modul mit **Datenquelle**. Die Logik stammt aus dem MCP-Widget `browse`
(`wlo-mcp-server-sc/src/apps/widgets/browse/`): statischer Baum aus den mitgelieferten Kindern,
Auf-/Zuklappen lokal, gekürzte Zweige markiert. Seit U1-h geht es **im selben Baum** tiefer:
fehlende Unterthemen lädt das Aufklappen nach (siehe „Nachladen“).

**Bestand, nicht Entwurf (Paket U2, Plan `docs/plans/2026-11-04-paket-u2-themenbaum-entwurf.md`):**
Dieses Modul zeigt nur, was es in edu-sharing gibt (Marke „Aus edu-sharing“ im Kopf). Eine **neue** Gliederung
entwirft `ui_strukturentwurf` (eigener Ordner `../ui-strukturentwurf/`). Baum, Tasten, Ansage und
Aussehen teilen beide über den gemeinsamen Kern `../_baum/` (kein Modul; das Register übergeht
ihn). Ganz unten steht für die Wurzel als leiser Textknopf **„Als Entwurf bearbeiten“** — nur, wenn die Daten
`entwurf_moeglich` tragen (das Backend setzt es, solange der Entwurf im Studio aktiv ist): Host-Aktion `alsEntwurf`
(Fähigkeit `oeffnen`) → Direktaktion `edit_collection_as_draft` → ein neuer Zug ohne KI mit einem
`ui_strukturentwurf`-Block (Quelle `wlo`). Bestandsknoten erreichen die KI auch dann erst, wenn die
Person den Entwurf übernimmt oder dazu schreibt.

- **Aufruf:** Die KI ruft `ui_themenbaum` mit `subject` (Name eines Fachportals) **oder** `nodeId`
  (Kennung einer Sammlung). Kennt der MCP-Server es (N3, 2026-11-14), geht auch `collection`
  (Titel einer Sammlung) mit `discipline` (Fach): Der Server löst den Titel streng auf, die
  Überschrift ist der Titel der gewählten Sammlung, und bei einem mehrdeutigen Titel bekommt die
  KI Kandidaten mit Kennung. Mehr sieht sie nicht: die Parameter kommen aus der Beschreibung von
  `browse_collection_tree`, `depth: 2` und `maxResults: 31` setzt das Backend fest
  (`datenquelle.vorgaben`; ein Knoten mehr, als der Baum zeigt — kommt er, gibt es oben mehr).
  Das Nachladen (U1-h) prüft dasselbe Angebot. Das Backend ruft das Werkzeug selbst
  (`backend/src/boerdi/ui_module/datenquelle.py`), formt schlanke Knoten (`themenbaum.py`) und gibt
  der KI nur eine Quittung (Zahl der Themen, gekürzt ja/nein) — **die Knoten laufen nicht durchs
  Modell**.
- **Angeboten** nur, wenn das Widget das Modul meldet und `browse_collection_tree` im Zug verfügbar
  ist (Studio-Schalter, Sperren der Sicherheit, Modus der Einbettung). Im Muster-Modus zusätzlich
  nur, wenn das Muster das Modul in `tools:` nennt (U-F4).
- **Eingabe (Block-Daten):** ein Baum v2 (`wlo.themenbaum@2`) wie beim Entwurf, nur mit dem, was die
  Anzeige braucht (Plan `docs/plans/2026-12-25-themenbaum-ein-format.md`; Typen in `../_baum/baum-format.ts`):
  - `metadata.title` (Überschrift, darf leer sein) und `metadata.generation.boerdi`: `wurzel_wlo_id?`,
    `wurzel_url?` (die Sammlung in edu-sharing), `gekuerzt?` (ein Zweig gekürzt), `wurzel_mehr?` (oben
    gekürzt), `entwurf_moeglich?`, `knoten{key → {…}}`
  - `collection[]` (≤ 30) mit `key`, `title` (≤ 200), `nodeId`, `subcollections[]` (≤ 10, eine Ebene)
  - Angaben je Punkt unter `boerdi.knoten[key]`: `inhalte_anzahl?`, `url?` (nur http/https; Themenseite vor
    Sammlung), `mehr?`, `nicht_lesbar?`

  Ein `key` gilt nur in seiner Antwort (jeder Zweig beginnt wieder bei `k1`): Das Modul bindet die Angaben
  beim Lesen an den Punkt, sein Zustand gilt je `nodeId`. Beschreibungen und übrige Felder des Servers
  bleiben draußen. Blöcke der Version 1 (alte Form) aus einem alten Verlauf zeigen ihre Textfassung.
- **Bedienung (WAI-ARIA Tree View):** `tree`/`treeitem`/`group`, Ebene, Position, `aria-expanded`,
  wandernder `tabindex`, die Auswahl folgt dem Fokus (`aria-selected` = der Knoten, für den die
  Aktionsleiste gilt — eine Antwort ist das nicht); ↑ ↓ wechseln, → öffnet bzw. springt ins erste Kind, ← schließt bzw.
  springt zum Elternknoten, Pos1/Ende, Enter/Leertaste klappen (auch Einträge, deren Unterthemen
  erst geladen werden); Enter auf einem Blatt zeigt dessen Inhalte (Standardaktion). Anzahl,
  „weitere“ und der Ladezustand über `aria-describedby`; Ebene, Position und Größe je Gruppe.
  Start zugeklappt.
- **Aktionen** stehen nicht im Baumeintrag, sondern in einer Leiste für den aktiven Knoten:
  „Inhalte anzeigen“ (`host.aktion('sammlung')` → Direktaktion `browse_collection`; gesperrt
  während eines Zugs), „In edu-sharing öffnen“ (`host.link`, Sitzungs-Kennung und Hinweis wie überall),
  nach einem Ladefehler „Erneut laden“. Den Knopf „Unterthemen öffnen“ (neuer Baum als Antwort,
  U1-e) gibt es seit U1-h nicht mehr.
- **Nachladen (U1-h):** Kinder eines Knotens sind *bekannt*, wenn er als Knoten einer Antwort kam
  (erste Ebene des Blocks oder eines Zweigs; der Server holt zwei Ebenen), sonst *unbekannt*.
  Aufklappen eines unbekannten oder gekürzten („weitere“) Knotens ruft `host.zweig(nodeId)` →
  Shell → `POST /api/ui/themenbaum/zweig` (kein Zug, keine KI, nichts gespeichert; Tiefe und
  Menge setzt das Manifest) und hängt die Antwort (Form der Block-Daten) ein. Sichtbar und
  nachgeladen wird bis Ebene 8 (auch mitgebrachte tiefere Kinder bleiben verborgen), tiefer
  bleibt „In edu-sharing öffnen“; die Einrückung je Ebene schrumpft mit der Breite (4 % der Zeile:
  20 px ab rund 500 px Baumbreite, etwa 8 px bei 320 px Fensterbreite, nie unter 6 px). Ein Vorfahr, der in einem nachgeladenen Zweig wieder auftaucht (Kreis im
  Repositorium), steht dort als Blatt. Zustände am Eintrag: „lädt …“ (`aria-busy`, Kreisel ohne
  Animation bei `prefers-reduced-motion`), „nicht geladen“ (Knopf „Erneut laden“; ein Eintrag
  ohne mitgelieferte Kinder ist danach wieder zu, →/Enter/Klick versuchen es direkt neu; bei 403
  kein neuer Versuch), bei 429 „zu viele Anfragen – bitte kurz warten“ (neuer Versuch nur auf
  Wunsch), „keine Unterthemen“ (dann ein Blatt). Eine höfliche Statuszeile sagt das Ergebnis an
  (dieselbe Meldung zweimal wird zweimal angesagt). Stand der Fokus im Baum, bleibt er am Knoten
  und folgt beim Ersetzen einer gekürzten Liste dem Thema; wer in die Aktionsleiste gewechselt
  ist, bleibt dort. Nachgeladenes gilt **bis zum Neuladen**; der Verlauf zeigt den ursprünglichen
  Baum. Das Backend nimmt als Knoten nur edu-sharing-Kennungen (UUID). Regeln in
  `themenbaum-zweige.ts`, Texte in `themenbaum-texte.ts`.
- **Stilles Prüfen (25.12.2026):** Mitgelieferte Unterthemen sagen nicht, ob sie selbst Unterthemen haben. Beim
  Aufklappen lädt der Baum deshalb still den Zweig des Knotens (ein Abruf, ohne „lädt …“). Die Titel stehen
  samt Linien und Pfeilen sofort da; nur das Auf/Zu-Zeichen kommt, sobald feststeht, wer eines trägt — ein Klick
  ändert es dann nicht mehr. Scheitert die Prüfung oder dauert sie über 4 s, gelten alle als aufklappbar wie zuvor.
- **Fähigkeiten:** `oeffnen`, `nachladen`.
- **Zustände:** leer („Hier gibt es keine Unterthemen.“, Aktionen dann für die Sammlung selbst),
  gekürzt („weitere“ am Zweig — Aufklappen lädt mehr), oben gekürzt („Mehr als 30 Themen“ im Kopf).
  Beides steht in **einem** Hinweis unter der Aktionsleiste, mit dem Link „Alle in edu-sharing
  ansehen“, wenn `wurzel_url` da ist. Ohne brauchbares Ergebnis des ersten Abrufs entsteht kein Block (die KI
  bekommt eine Fehlermeldung); Fehler beim Nachladen stehen am Eintrag (siehe „Nachladen“).
- **Textfassung** (ältere Widgets, `/api/agent`): eingerückte Markdown-Liste mit Links.
- **Barrierefrei:** Fokus sichtbar an der Zeile, aktiver Eintrag zusätzlich fett, Zielflächen
  ≥ 28 px, Knöpfe 32 px, bedienbar ab 320 px. Texte de/en über `kontext().sprache`.
- Nach jeder Manifest-Änderung: `npm run module:register`.

## Aussehen (UE-B, 2026-12-24)

Der Baum sieht aus wie der Themenbaum-Entwurf (Plan `docs/plans/2026-12-24-ui-module-einheitlich.md`):

- **Kopf:** Symbol, Marke, Titel, darunter die Zahl der Themen der ersten Ebene („14 Themen“; gibt es oben
  mehr, „Mehr als 14 Themen“). „Alles aufklappen“ wie im Entwurf gibt es hier **nicht**: Unterthemen
  laden erst beim Aufklappen; der Knopf löste je Thema einen Abruf aus und zeigte doch nie alles.
- **Zeilen:** Linien, Pfeile und Spitzen aus `_baum/_ansicht.scss` (`baumlinien`). Titel, Zahl und Zustand stehen in einer
  Spalte neben dem Pfeil (`textspalte`): Was nicht in die Zeile passt, bricht darin um.
- **Baum rollt in sich** (`rollt`, höchstens 19rem, schmal 16rem, und höchstens 60 % des Verlaufs: `$verlauf`). Darunter stehen Aktionen zum
  gewählten Thema, der eine Hinweis und zuletzt „Als Entwurf bearbeiten“.
- **Fokus** (`_baum/baum-fokus.ts`): Er rollt nie selbst; danach rückt nur die Zeile so weit ins Bild wie
  nötig. Nach dem Nachladen rollt nur der Baum, der Chat bleibt stehen.

Noch nicht: Auswahl eines Knotens („später wählen“) — dafür kommt das abfragende
`ui_themenbaum_auswahl` (Plan §13). Muster, die heute `browse_collection_tree` selbst nennen,
zeigen weiter Karten.

## Nicht lesbare Zweige (N5, 2026-11-14)

Ein Knoten kann `nicht_lesbar` tragen (`boerdi.knoten[key]`):

- `ausfall`: Der Server konnte die Unterthemen gerade nicht lesen. Am Eintrag steht „Unterthemen
  gerade nicht lesbar – Aufklappen lädt neu“; er ist aufklappbar, und das Aufklappen lädt neu.
- `gesperrt`: Das Repository gibt die Unterthemen nicht heraus (nicht freigegeben oder nicht mehr
  vorhanden). Am Eintrag steht „Unterthemen nicht zugänglich“; kein Auf/Zu, kein Abruf. Der Stand
  bleibt, bis ein neuer Baum kommt, auch nach einem Wechsel der Anmeldung.

Auf der tiefsten Ebene (8) steht kein Hinweis: Dort zeigt der Baum keine Unterthemen.

Meldet erst das Aufklappen die Ablehnung, antwortet der Endpunkt mit leerer
`collection` und `boerdi.nicht_lesbar: "gesperrt"`. Der Eintrag zeigt dann denselben Hinweis, ohne
„Erneut laden“. Die Regeln stehen in `themenbaum-zweige.ts`.
