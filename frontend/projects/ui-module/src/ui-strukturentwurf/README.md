# ui_strukturentwurf

Eine **neue** Gliederung (Themenbaum), die es so in WLO noch nicht gibt — von der KI entworfen
oder aus einer WLO-Sammlung übernommen —, die die Person im Chat bearbeitet, herunterlädt und
übernimmt (Paket U2, Plan [`docs/plans/2026-11-04-paket-u2-themenbaum-entwurf.md`](../../../../../docs/plans/2026-11-04-paket-u2-themenbaum-entwurf.md)).
Den **Bestand** zeigt `ui_themenbaum` (`../ui-themenbaum/`); beide teilen Baum, Tasten, Ansage und
Aussehen über `../_baum/`. Der Kopf sagt „Entwurf (KI)“ bzw. „Entwurf (aus WLO)“ — ein Entwurf
sieht nie aus wie Bestand.

**Seit Paket BU-2 nachgeladen** (`laden: "bei_bedarf"`): ein rahmenloses Custom Element
`boerdi-ui-strukturentwurf` in einem eigenen Bündel statt einer Angular-Komponente im Widget
(−8 kB gzip im Haupt-Bündel). Aufteilung: `entwurf-zustand.ts` (Zustand und Bearbeitung, ohne DOM),
`entwurf-zeichnen.ts` (die Teile als DOM; der Baum wird je Punkt abgeglichen, nicht neu gebaut),
`ui-strukturentwurf.element.ts` (Eigenschaften, Ereignisse, Fokus, Vormerken). Der Stil kommt aus
`ui-strukturentwurf.element.scss` (erzeugt nach `ui-strukturentwurf.stil.generated.ts`), die
Symbole aus `entwurf-symbole.ts` (gleich `ICONS`, per Spec geprüft). Das Verhalten ist unverändert;
die Spec der Komponente gilt am Element weiter (`ui-strukturentwurf.element.spec.ts`).

- **Art:** abfragend (`antworten`, `herunterladen`). Erstes Modul mit **Dienst**
  (`dienst: {name: strukturentwurf, parameter}`): die KI nennt nur den Auftrag — `thema`, `fach?`,
  `bildungsstufe?`, `anzahl_oben` (5–20, sonst 10), `tiefe` (1–3, sonst 2), `hinweise?`,
  `vorlage?`, `vertiefen?`, `erneut_zeigen?` —, das Backend erzeugt die Ebenen von oben nach unten
  (`backend/src/boerdi/services/strukturentwurf_dienst.py`): Ebene 1 in einem Aufruf, Ebene 2 je
  Punkt parallel (höchstens die Hälfte des Anbieter-Deckels, höchstens 5 zugleich), Ebene 3 nur bei `tiefe: 3` und nur, wo das Modell sie
  vorsieht. Was die Frist nicht schafft, steht als `ausstehend` („Unterthemen fehlen noch“).
- **Eingabe** (`wlo.sammlungsstruktur@1`, Teilmenge): `titel`, `quelle` (`ki`/`wlo`), `thema?`,
  `fach?`, `bildungsstufe?` (WLO-Label), `wurzel_wlo_id?`, `gekuerzt?`, `knoten[]` — je Punkt
  `id`, `titel` (≤ 120), `beschreibung?` (≤ 300), `keywords[]?` (≤ 8 × ≤ 40), `fach?`,
  `bildungsstufe?`, `wlo_id?`, `ausstehend?`, `kinder[]`. Deckel: oben ≤ 30, Kinder ≤ 15, Tiefe ≤ 4
  (im Schema als `ebene1` … `ebene4`), gesamt ≤ 250 (Backend und `entwurf-regeln.ts`).
  Plan 2026-11-16, TG-3f: je Punkt optional `inhalte[]` (`i`, `name` ≤ 120, `node_id?`) — die
  Dateien des Ordners (`quelle: ordner`), höchstens 500 im Entwurf. Der Baum zeigt nur ihre Zahl
  („3 Dateien“, als Beschreibung des Eintrags); bearbeitet werden sie nicht, sie bleiben beim
  Umbenennen und Verschieben am Punkt und gehen beim Löschen mit. TG-3e: `abschnitte` aus mehreren
  Dokumenten tragen den Präfix des Dokuments (`d1-a3`).
  Paket N3 (2026-11-19): auch der Entwurf aus Materialien (`aus_inhalten`) trägt `inhalte` (die
  zugeordneten, `name` = Titel, `node_id` wenn in WLO), dazu in der Wurzel `nicht_zugeordnet[]`
  (dasselbe Format, geht unverändert mit der Antwort und im JSON-Export zurück). Die Titel stehen
  aufklappbar (`<details>`, Höhe begrenzt): beim gewählten Punkt („Inhalte dieses Punkts:
  n Materialien“) und unter dem Baum („Nicht zugeordnet: n Materialien“) — nie im Baumeintrag selbst.
  Review N3: Löschen eines Punkts schiebt seine Inhalte (samt Unterpunkten) nach `nicht_zugeordnet`
  (`verwaisteInhalte`, abgeleitet — „Rückgängig“ holt sie zurück); vorher gingen sie mit.
  Plan 2026-11-19, A6: mit `quelle: dokument` in der Wurzel `gelesen[]` (`x-nur-system`, höchstens
  10): je Dokument `name`, `zeichen`, `weg` (`ganz`/`gliederung`), `anfang` (≤ 2000) und
  `abschnitte` (≤ 30 Titel). Nur Anzeige (`entwurf-gelesen.ts`): je Dokument ein eingeklapptes
  `<details>` unter dem Kopf, „Gelesener Text (Name, n Zeichen)“ (Name in `<bdi>`), aufgeklappt Weg,
  Abschnitte und Anfang (benannter, rollbarer Bereich `role="region"`, `tabindex=0`); Fokus und
  Aufgeklappt-Zustand überstehen das Neuzeichnen (`data-fokus`, Zustand). `gelesen` geht nicht in
  Antwort, Vormerkung oder Download; über dem Datendeckel lässt das Backend es weg.
- **Bearbeiten:** Baum nach APG „Tree View“ wie der Bestand; Leiste für den aktiven Punkt
  (Unterpunkt, Punkt danach, Hoch, Runter, Einrücken, Ausrücken, Löschen, Rückgängig mit 20
  Schritten) und Detailfeld (Titel, Beschreibung, Schlagworte durch Komma). Keine Eingabefelder im
  Baumeintrag. Tasten im Baum: F2 oder Enter (Blatt) → Titelfeld, Enter/Esc dort → zurück
  (Esc schließt nicht das Chat-Fenster), Entf oder Rücktaste löschen, Alt+Umschalt+↑/↓
  verschieben, Alt+Umschalt+→/← ein-/ausrücken, Strg+Z rückgängig. Jede Aktion sagt die
  Statuszeile an, ein unmöglicher Schritt seinen Grund. Aus der Leiste bleibt der Fokus am Knopf,
  nach Rückgängig am Punkt (oder seinem Geschwister/Elternpunkt), nach „Übernehmen“ auf der
  Statuszeile. Scheitert der Zug, bleibt der bearbeitete Stand.
- **Format v2 (Plan 2026-12-15, TE-4):** Wurzel `beschreibung?`, `rahmen{fach_uri,stufe_uri,rolle_uri}?`,
  `version?`; je Punkt `kurztitel?` (≤ 20), `fach_uri[]?`/`stufe_uri[]?`/`rolle_uri[]?`, `status?`,
  `herkunft?`, `konfidenz?` — alles geht unverändert mit Antwort, Vormerkung und Download. Semantik wie
  `backend/src/boerdi/themenbaum_v2/umwandlung.py`: URIs sind die Wahrheit, `fach`/`bildungsstufe`
  folgen der ersten; ein Punktwert gleich dem Rahmen wird nicht gespeichert („wie oben“); alte
  Entwürfe mit nur Labels werden über das Label erschlossen. **Vorgaben-Kopf** (RE-13): Auswahl Fach,
  Bildungsstufe, Zielgruppe („keine Vorgabe“ zuerst) — `rahmen.*_uri = [uri]`, mehrere Werte bleiben,
  bis neu gewählt wird; Punkte mit eigenem Wert gleich dem neuen Rahmen verlieren ihn, Bestandspunkte
  (`unchanged`/`moved`) ohne eigenen Wert werden `changed`. **Detailfeld:** Kurztitel (Platzhalter =
  abgeleiteter Kurztitel) und je Vokabular „wie oben (…)“ oder ein eigener Wert. Die Optionen kommen
  aus `entwurf-vokabular.generated.ts` (`node scripts/entwurf-vokabular.mjs`, in CI mit `--pruefen`)
  — nur Werte aus der Liste. **Prüfung** (RE-13a): Titel leer → Feldfehler am Feld (`aria-invalid`)
  und „Übernehmen“ `aria-disabled` mit sichtbarem Grund; Texte gedeckelt (`entwurf-regeln.ts`, per
  Spec gegen das Manifest geprüft); Feldänderung an `unchanged`/`moved`/`suggested` → `changed`
  (Vorschlag ohne `konfidenz`), Bewegen eines `unchanged` → `moved`, neue Punkte ohne Status.
  **Übernahme aus der Redaktion:** steigt `uebernahme.zaehler` (Systemfeld), gilt der neue Stand als
  Bearbeitung (Rückgängig-Schritt, Ansage, Hinweise als Liste bis zur nächsten Bearbeitung) und wird
  vorgemerkt; `uebernahme` und `gelesen` gehen nie hinaus. **„In großer Ansicht bearbeiten“** nur,
  wenn `host.grosseAnsichtMoeglich()` — gibt den Stand an `host.grosseAnsicht`.
- **Antwort:** „Übernehmen“ → `host.antworten({…Stand, uebernommen: true, bearbeitet})`, Blase
  „Entwurf „…“ übernommen (N Punkte).“ Außerdem merkt das Modul den Stand bei jeder Änderung vor
  (`host.vormerken`): tippt die Person eine Nachricht, solange der Entwurf offen ist, geht er mit
  (`uebernommen: false`) und der Block wird `beantwortet` statt `veraltet`. Leere Titel werden vor
  der Vormerkung „Neuer Punkt“ (das Schema verlangt einen); „Übernehmen“ sperren sie (TE-4).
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
- **Herunterladen:** JSON (`{"typ": "wlo.sammlungsstruktur@1", …}`) und Markdown — auch nur lesend.
- **Nur lesend** (`beantwortet`/`veraltet`): zeigt die Antwort der Person bzw. den ursprünglichen
  Entwurf mit „Übernommen.“, „Mit deiner Nachricht gesendet.“ oder „nicht mehr offen“.
- **Grenzen / offen:** keine Übergabe an Kestra/B-API (die Datei ist die Übergabe), kein Drag &
  Drop, kein „Unterthemen vorschlagen“ je Punkt ohne Zug (Sicherheitsprüfung), Wurzel-Titel nicht
  bearbeitbar (nur über die Übernahme aus der Redaktion), Vokabular-Labels nur deutsch.

Beispiel (Block-Daten):

```json
{ "titel": "Optik in Klasse 8", "quelle": "ki", "fach": "Physik", "bildungsstufe": "Sekundarstufe I",
  "knoten": [ { "id": "k1", "titel": "Ausbreitung des Lichts", "keywords": ["Lichtstrahl"],
                "kinder": [ { "id": "k1-1", "titel": "Lichtquellen" } ] },
              { "id": "k2", "titel": "Reflexion", "ausstehend": true } ] }
```
