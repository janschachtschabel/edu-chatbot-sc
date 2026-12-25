# ui_strukturentwurf

Eine **neue** Gliederung (Themenbaum), die es so in WLO noch nicht gibt — von der KI entworfen
oder aus einer WLO-Sammlung übernommen —, die die Person im Chat bearbeitet, herunterlädt und
übernimmt (Paket U2, Plan [`docs/plans/2026-11-04-paket-u2-themenbaum-entwurf.md`](../../../../../docs/plans/2026-11-04-paket-u2-themenbaum-entwurf.md)).
Den **Bestand** zeigt `ui_themenbaum` (`../ui-themenbaum/`); beide teilen Baum, Tasten, Ansage und
Aussehen über `../_baum/`. Der Kopf sagt „Entwurf (KI)“ bzw. „Entwurf (aus edu-sharing)“ — ein Entwurf
sieht nie aus wie Bestand.

**Seit Paket BU-2 nachgeladen** (`laden: "bei_bedarf"`): ein rahmenloses Custom Element
`boerdi-ui-strukturentwurf` in einem eigenen Bündel statt einer Angular-Komponente im Widget
(−8 kB gzip im Haupt-Bündel). Aufteilung: `entwurf-zustand.ts` (Zustand und Bearbeitung, ohne DOM),
`entwurf-zeichnen.ts` (die Teile als DOM; der Baum wird je Knoten abgeglichen, nicht neu gebaut),
`ui-strukturentwurf.element.ts` (Eigenschaften, Ereignisse, Fokus, Vormerken). Der Stil kommt aus
`ui-strukturentwurf.element.scss` (erzeugt nach `ui-strukturentwurf.stil.generated.ts`), die
Symbole aus `entwurf-symbole.ts` (gleich `ICONS`, per Spec geprüft). Das Verhalten ist unverändert;
die Spec der Komponente gilt am Element weiter (`ui-strukturentwurf.element.spec.ts`).

- **Art:** abfragend (`antworten`, `herunterladen`). Erstes Modul mit **Dienst**
  (`dienst: {name: strukturentwurf, parameter}`): die KI nennt nur den Auftrag — `thema`, `fach?`,
  `bildungsstufe?`, `anzahl_oben` (5–20, sonst 10), `tiefe` (1–3, sonst 2), `hinweise?`,
  `vorlage?`, `vertiefen?`, `erneut_zeigen?` —, das Backend erzeugt den Baum über das Verfahren v2
  (`backend/src/boerdi/services/strukturentwurf_v2.py`, Anfrage aus
  `backend/src/boerdi/themenbaum_v2/anfrage_bau.py`; seit TV-6 gibt es kein anderes Verfahren).
  Das Feld `ausstehend` („Unterthemen fehlen noch“) des alten Verfahrens ist seit TV-7 entfernt.
- **Eingabe — Baum v2** (`wlo.themenbaum@2`, Manifest-Version 2; Plan 2026-12-15, TV-5/NV-1):
  `metadata{title, description?, version?, vocab_labels?, generation{frame{discipline_uri[],
  educational_context_uri[], intended_end_user_role_uri[]}, boerdi{…}}}`, `collection[]`,
  `unassigned[]?`. Je Knoten `key`, `title` (≤ 120), `shorttitle?` (≤ 20), `nodeId?`, `status?`,
  `origin?`, `confidence?`, `properties{cm:title, ccm:collectionshorttitle, cm:description,
  cclom:general_keyword, ccm:taxonid, ccm:educationalcontext, ccm:educationalintendedenduserrole}?`,
  `contents[{id, nodeId?, confidence?}]?`, `subcollections[]?`. Deckel: oben ≤ 30, Kinder ≤ 15,
  Tiefe ≤ 4, gesamt ≤ 250 (Backend und `entwurf-regeln.ts`). Was nur der Chatbot braucht, steht unter
  `metadata.generation.boerdi` (NV-2): `quelle` (`ki`/`wlo`/`ordner`/`dokument`),
  `quelle_block?`, `thema?`, `wurzel_wlo_id?`, `gekuerzt?`, `fach?`/`bildungsstufe?` (Freitext des
  Auftrags), `inhalte{id → Name}` (Namen der Dateien/Materialien), `knoten{key → {fundstelle?,
  abschnitte?, fach?, inhalte_anzahl?, url?, mehr?, nicht_lesbar?}}`, `ohne_texte?`, dazu die Systemfelder `gelesen` und
  `uebernahme` (`x-nur-system`). Alte Blöcke (`wlo.sammlungsstruktur@1`, Version 1) verarbeitet das
  Modul nicht: im Verlauf zeigt das Widget nur ihre Textfassung (Nutzer 15.12.).
  Dateien und Materialien eines Knotens stehen in `contents` (höchstens 500 im Entwurf); der Baum
  zeigt nur ihre Zahl („3 Dateien“, als Beschreibung des Eintrags), die Namen aufklappbar
  (`<details>`, Höhe begrenzt) beim gewählten Knoten und unter dem Baum („Nicht zugeordnet:
  n Inhalte“, `unassigned`) — ein Inhalt ohne Namen heißt nach seiner Nummer. Bearbeitet
  werden sie nicht; sie bleiben beim Umbenennen und Verschieben am Knoten, Löschen schiebt sie nach
  `unassigned` (`reason: no_matching_node`, „Rückgängig“ holt sie zurück).
  Plan 2026-12-25: `inhalte_anzahl` (Inhalte des Knotens in edu-sharing) steht als „70 Inhalte“ neben dem
  Titel und in der Beschreibung des Eintrags, getrennt von der Zahl aus `contents`; `0` steht da, ohne
  Angabe nichts. Sie bleibt am Knoten, geht mit Antwort und Download zurück und fällt mit ihm weg. Das
  Format beschreibt `../_baum/baum-format.ts`, gemeinsam mit `ui_themenbaum`.
  Plan 2026-11-19, A6: mit `quelle: dokument` steht unter `boerdi.gelesen[]` (höchstens 10) je
  Dokument `name`, `zeichen`, `weg` (`ganz`/`gekuerzt`/`gliederung`), `anfang` (≤ 2000) und `abschnitte`
  (≤ 30 Titel). Nur Anzeige (`entwurf-gelesen.ts`): je Dokument ein eingeklapptes `<details>` unter
  dem Kopf, „Gelesener Text (Name, n Zeichen)“ (Name in `<bdi>`), aufgeklappt Weg, Abschnitte und
  Anfang (benannter, rollbarer Bereich `role="region"`, `tabindex=0`); Fokus und Aufgeklappt-Zustand
  überstehen das Neuzeichnen. `gelesen` geht nicht in Antwort, Vormerkung oder Download.
- **Aufbau (Gestaltung 2026-12-17):** Kopf (Herkunft, Titel, Zahl der Knoten) → „Alles aufklappen“ und
  Baum → Umbau-Leiste → zugeklappte Bereiche „Knoten bearbeiten: <Titel>“ und „Vorgaben für alle Knoten:
  <Zusammenfassung>“ (z. B. „Physik · Sekundarstufe I“, gekürzt „Physik, Chemie +2“, sonst „keine“) →
  nicht zugeordnete Inhalte und „Hinweise zur Struktur“ → Abschluss. Beide Bereiche sind ab Werk zu;
  einmal aufgeklappt bleiben sie es (je Entwurf, auch beim Wechsel der Auswahl — „Knoten bearbeiten“
  folgt dem markierten Knoten). Nur lesend gibt es weder Leiste noch Bereiche.
- **Bearbeiten:** Baum nach APG „Tree View“ wie der Bestand; die Umbau-Leiste gilt dem markierten Knoten
  und ist breit EINE Zeile, sonst zwei Gruppen untereinander: „Unterknoten“ und „Auf gleicher Ebene“ immer mit Symbol und Wort
  (Nutzer 25.12.: das „+“ allein wurde für „Unterknoten“ gehalten), dann Hoch, Runter, Einrücken, Ausrücken, Löschen, Rückgängig
  (20 Schritte) als Symbolknöpfe. Jeder Knopf trägt seinen Namen als `aria-label` und zeigt ihn als
  Hinweis bei Hover und Tastaturfokus (`data-hinweis`, CSS `::after`). Esc blendet nur einen sichtbaren
  Hinweis aus (auch einen Hover-Hinweis bei Fokus anderswo; ein Feld hat Vorrang), sonst und beim zweiten
  Esc geht es an das Widget. Gruppenname der Leiste „Umbauen: <Titel>“; Strg+Z wirkt auch in der Leiste. Größe 24–32 px je nach Breite (Container-Abfrage auf die Leiste), Ein-/Ausrücken,
  Unterknoten und Rückgängig von rechts nach links gespiegelt; erst wenn sechs Knöpfe zu 24 px nicht mehr passen, brechen die Symbole um.
  Geht ein Schritt nicht (etwa eine fünfte Ebene), steht der Grund sichtbar unter der Leiste.
  „Knoten bearbeiten“ enthält Titel, Kurztitel, Beschreibung, Schlagworte (durch Komma), darunter
  zugeklappt „Fach, Bildungsstufe, Zielgruppe: wie Vorgabe“ bzw. „… eigene Wahl bei …“ und die Inhalte des
  Knotens; am Ende führt „Fertig“ zurück in den Baum und klappt den Bereich zu — gespeichert wird dabei nichts, jede
  Eingabe gilt sofort. Nach „Unterknoten“/„Auf gleicher Ebene“ und mit F2 klappt der Bereich auf, der Fokus geht ins
  Titelfeld. Keine Eingabefelder im Baumeintrag. Tasten im Baum: F2 oder Enter (Blatt) → Titelfeld, Enter/Esc dort → zurück
  (Esc schließt nicht das Chat-Fenster), Entf oder Rücktaste löschen, Alt+Umschalt+↑/↓
  verschieben, Alt+Umschalt+→/← ein-/ausrücken, Strg+Z rückgängig. Jede Aktion sagt die
  Statuszeile an, ein unmöglicher Schritt seinen Grund. Aus der Leiste bleibt der Fokus am Knopf,
  nach Rückgängig am Knoten (oder seinem Geschwister/Elternpunkt), nach „Übernehmen“ auf der
  Statuszeile. Scheitert der Zug, bleibt der bearbeitete Stand.
- **Vokabular (Plan 2026-12-15, TE-4/TV-5):** Knoten tragen ihre wirksamen Werte in `properties`
  (`ccm:taxonid`, `ccm:educationalcontext`, `ccm:educationalintendedenduserrole`); ein Wert gleich
  dem Rahmen (als Menge, Reihenfolge egal) heißt „wie Vorgabe“. Kurztitel, `nodeId`, Rolle und alle Properties gehen unverändert mit
  Antwort, Vormerkung und Download (Nutzer 15.12.). In `properties` und `frame` stehen nur URIs aus
  der Vokabular-Kopie — Freitext oder fremde URIs fallen beim Bereinigen weg (Modul) bzw. beim
  Prüfen (Backend `baum_bau.normalisiert`). **Mehrfachauswahl (MS-1, Plan 2026-12-16):** Fach,
  Bildungsstufe und Zielgruppe sind Listen — je Feld ein `<details>` (Zusammenfassung der gewählten
  Werte als `<summary>`), darin ein `<fieldset>` mit Legende und Kästchen; beim Fach (lange Liste) ein
  Filterfeld (ohne Treffer: „Keine Treffer“). Ein Kästchen nimmt seinen Wert hinzu oder heraus; höchstens 500 Werte je Feld (sonst
  Ansage, nichts geändert; MS-E7: nur die Generierung nimmt höchstens 20). Aufklappen, Filter (je Knoten), Rollposition und Fokus bleiben beim
  Neuzeichnen — die Rollposition auch, wenn ein Klick keinen Fokus gibt (Safari); Esc klappt die Liste
  zu (Fokus auf die Zusammenfassung) und schließt nicht das Chat-Fenster. **Vorgaben-Kopf** (RE-13):
  `rahmen.*_uri` = die gewählte Liste (leer = „keine Vorgabe“); Knoten ohne Wert oder mit genau dem
  alten Rahmen folgen dem neuen, Knoten `unchanged`/`suggested` werden dabei `changed` (wie bei jeder
  Feldänderung; `moved` bleibt). **Detailfeld** („Knoten bearbeiten“): Kurztitel (Platzhalter = abgeleiteter Kurztitel) und
  je Vokabular eine Mehrfachauswahl: ohne eigene Wahl „wie Vorgabe (…)“ — die Vorgaben sind gewählt und
  tragen „(wie Vorgabe)“, ein Hinweis am Feld (`aria-describedby`) sagt es; wer die einzige Vorgabe abwählt,
  ändert nichts (kein Schritt) und hört den Grund („… ist die Vorgabe. Ohne eigene Wahl gilt sie; wähle andere Werte …“); mit eigener Wahl setzt „Wie die Vorgaben“ zurück (leere Liste = „wie Vorgabe“). Die
  Optionen kommen aus `entwurf-vokabular.generated.ts` (`node scripts/entwurf-vokabular.mjs`, in CI mit
  `--pruefen`) — nur Werte aus der Liste; ein gewähltes Hochschulfach des Schnappschusses steht als
  eigener Eintrag und bleibt wählbar, auch abgewählt. Leseansicht, Markdown (Rahmen im Kopf, eigene Werte am Knoten) und
  JSON zeigen alle Werte. **Prüfung** (RE-13a): Titel leer → Feldfehler am Feld (`aria-invalid`)
  und „Übernehmen“ `aria-disabled` mit sichtbarem Grund; Texte gedeckelt (`entwurf-regeln.ts`, per
  Spec gegen das Manifest geprüft); Feldänderung an `unchanged`/`suggested` → `changed`
  (Vorschlag ohne `confidence`; `moved` bleibt `moved`), Bewegen eines `unchanged` → `moved`, neue Knoten `new`.
  **Übernahme aus der Redaktion:** steigt `boerdi.uebernahme.zaehler` (Systemfeld), gilt der neue Stand als
  Bearbeitung (Rückgängig-Schritt samt Angaben je Knoten, Ansage, Hinweise als Liste bis zur nächsten
  Bearbeitung) und wird vorgemerkt; auch zurückgenommen gilt der Stand als `bearbeitet`. `uebernahme` und
  `gelesen` gehen nie hinaus. **„In großer Ansicht bearbeiten“** nur,
  wenn `host.grosseAnsichtMoeglich()` — gibt den Stand an `host.grosseAnsicht`.
- **Antwort:** „Ganzen Entwurf übernehmen“ (kurz „Übernehmen“) → `host.antworten({…Stand, uebernommen: true, bearbeitet})`, Blase
  „Entwurf „…“ übernommen (N Knoten).“ Außerdem merkt das Modul den Stand bei jeder Änderung vor
  (`host.vormerken`): tippt die Person eine Nachricht, solange der Entwurf offen ist, geht er mit
  (`uebernommen: false`) und der Block wird `beantwortet` statt `veraltet`. Leere Titel werden vor
  der Vormerkung „Neuer Knoten“ (das Schema verlangt einen); „Übernehmen“ sperren sie (TE-4). Über
  1 000 000 Bytes ist „Übernehmen“ ebenso gesperrt (Grund sichtbar), und es gibt keine Vormerkung;
  Herunterladen geht weiter.
- **An die KI:** im Zug, der den Entwurf zeigt, nur eine Quittung (Zahlen und erste Ebene); im
  Folgezug der mitgeschickte Stand **kompakt** (Titel und Einrückung, ≤ 6000 Zeichen), gerahmt
  `[ENTWURF DER PERSON …]`; genau diese Kompaktfassung liest auch die Sicherheitsprüfung, vor der Nachricht. Beschreibungen und Schlagworte der Person gehen an kein Modell (beim Vertiefen nur Titel aus dem sichtbaren Teil).
- **Später im Gespräch:** die Sitzung merkt sich den letzten Entwurf (nach der
  Sicherheitsprüfung: die Antwort der Person oder ein erzeugter Entwurf; nie ein Brücken-Entwurf,
  den die Person nicht zurückgeschickt hat — die Brücke vergisst sogar einen älteren) für die fünf
  Züge nach dem Antwort-Zug — als `vorlage` und als Rahmen `[DEIN LETZTER ENTWURF]`;
  `erneut_zeigen` zeigt ihn unverändert wieder zum Bearbeiten. Ein sehr großer Entwurf (über
  60 000 Zeichen) wird ohne Beschreibungen und Schlagworte gemerkt; dann lehnt `erneut_zeigen` ab
  (Vertiefen geht weiter).
- **Herunterladen:** JSON (`{"typ": "wlo.themenbaum@2", metadata, collection, unassigned}`, ohne
  `uebernahme`/`gelesen`) und Markdown — auch nur lesend.
- **Aussehen des Baums** (EF-10, 2026-12-25) wie bei `ui_themenbaum`: Er rollt in sich (`rollt`, höchstens
  19rem, schmal 16rem, und höchstens 60 % des Verlaufs), Titel und Zahlen stehen in einer Spalte neben dem
  Pfeil (`textspalte`). Er rollt nach, wenn der gewählte Knoten wechselt oder wandert, bei einem Klick und bei
  „Alles auf-/zuklappen“ — nicht beim Tippen.
- **Baumlinien** (TV-5, NV-11; 2026-12-17): wie in einem Dateibaum — Senkrechte unter der Mitte des
  Eltern-Pfeils, je Knoten ein gleich langer Ast mit Pfeilspitze (Auf/Zu-Zeichen dahinter nur, wo es Unterknoten gibt), └ beim letzten;
  nur Zeichnung (Pseudo-Elemente, `--mat-sys-outline`, keine Box verschiebt sich; Maß-Test in
  `e2e/strukturentwurf.spec.ts`).
- **Nur lesend** (`beantwortet`/`veraltet`): zeigt die Antwort der Person bzw. den ursprünglichen
  Entwurf mit „Entwurf übernommen. Er lässt sich hier nicht mehr ändern.“, „Mit deiner Nachricht gesendet.“ oder „nicht mehr offen“. Wird ein
  **bearbeiteter** Entwurf veraltet (etwa durch „Inhalte anzeigen“ an einer Karte), bleibt der Stand der
  Person stehen, nur lesend und herunterladbar („Du siehst deinen bearbeiteten Stand.“). Er geht nicht mit
  (T-10); nach dem Neuladen gilt wieder der ursprüngliche Entwurf.
- **Grenzen / offen:** keine Übergabe an Kestra/B-API (die Datei ist die Übergabe), kein Drag &
  Drop, kein „Unterthemen vorschlagen“ je Knoten ohne Zug (Sicherheitsprüfung), Wurzel-Titel nicht
  bearbeitbar (nur über die Übernahme aus der Redaktion), Vokabular-Labels nur deutsch.

Beispiel (Block-Daten):

```json
{ "metadata": { "title": "Optik in Klasse 8",
                "generation": { "frame": { "discipline_uri": ["http://w3id.org/openeduhub/vocabs/discipline/460"] },
                                "boerdi": { "quelle": "ki", "knoten": { "k2": { "fundstelle": "S. 3" } } } } },
  "collection": [ { "key": "k1", "title": "Ausbreitung des Lichts",
                    "properties": { "cclom:general_keyword": ["Lichtstrahl"] },
                    "subcollections": [ { "key": "k1-1", "title": "Lichtquellen" } ] },
                  { "key": "k2", "title": "Reflexion" } ] }
```
