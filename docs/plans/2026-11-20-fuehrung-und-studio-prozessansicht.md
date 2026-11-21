# Plan 2026-11-20 (abends): Führung als Ablauf richtigstellen, Abläufe im Studio verständlich machen

Stand: vom Nutzer freigegeben („die anderen dinge bitte wie empfohlen anpassen“, 20.11. abends).
Grundlage: Rückmeldung nach dem Deploy von PR #93 und die Bestandsaufnahme des Studio-Editors
(Datei:Zeile im Verlauf; Kurzfassung in §2).

## 1 Rückmeldung und Entscheide

| Nr | Beobachtung (Nutzer) | Entscheid |
|---|---|---|
| FS-1 | Führung als Ablauf: „Zur Startseite“ springt auf die Chatbot-Domain statt auf die Zielseite der alten Tour | Fehler. Ursache belegt: der Erzeuger streicht `base_host` (`scripts/fuehrung_aus_tour.py:38-40`), die Tour baut `{base_host}{path}`. **Entscheid Nutzer 20.11. abends: volle Adressen je Schritt, kein Basis-Feld** — der Erzeuger behält `base_host`; jeder `seite`-Schritt und jeder Link in den Texten trägt die volle Adresse wie die Tour, im Studio je Schritt frei änderbar (auch auf eine andere Domain: Webseite ↔ Repositorium). Relative Pfade bleiben erlaubt (Einbettung auf der Zielseite); `ankunft` und Umschau-Muster bleiben Pfade. (Zuerst geplant und verworfen: ein Ablauf-Feld `seiten_basis` mit Verbinden zur Laufzeit.) |
| FS-2 | Tour-Chip der Begrüßung startet „teilweise gar nicht“ | Erst nachstellen (Debug Phase 1), dann beheben. Verdacht: `tour.controller.startTour` bricht still ab, solange ein Zug lädt (Seiten-Begrüßung). |
| FS-3 | Den Ablauf zu aktivieren überschreibt die alte Tour nicht; nirgends sichtbar, welche Führung gilt | **Vorrang umdrehen:** ein aktiver Ablauf mit `tour_chip` (startbar: Knopf-Auslöser, Voraussetzungen erfüllt) übernimmt Tour-Chip **und** getippte Phrasen; die eingebaute Tour tritt zurück, solange er aktiv ist. Beide Studio-Seiten sagen, welche Führung gilt; die Übersicht zeigt es. Die eingebaute Tour bleibt vorerst als Rückfall (Ablauf aus → Tour). |
| FS-4 | Abläufe im Studio wirken nicht generisch und schwer verständlich; Werkzeuge, UI-Module, Kestra-Flows sollen wählbar und im Ablauf sichtbar sein; Prozess visualisieren | Pakete B–F (§3). |
| FS-5 | „Startdaten start(0)“ liest sich wie gesetzt | Leerzustand „optional – nichts eingetragen“ (Paket E). |
| FS-6 | Kestra-Flows: im Chatbot freigegebene Flows sollen in Abläufen wählbar sein; was ist noch zu definieren? | Feste Auswahl der freigegebenen Flows am Auftragsschritt (C). Welche Flows ins Repository schreiben, steht heute im Code (`SCHREIBENDE_FLOWS`): die Freigabe im Studio bekommt je Flow „schreibt ins Repository“ (G); die Code-Liste bleibt Mindestmenge. MCP: `WLO_BAPI_FLOWS` braucht heute jeden Flow einzeln — Wunsch `*` an den MCP-Entwickler (Rückmeldung, §4). |

## 2 Bestandsaufnahme Studio (Kurzfassung)

- Formular generisch aus dem Modell; Schrittliste zeigt nur die Kennung, kein Verschieben; ein neuer
  Schritt zeigt alle Felder, bis die Art gewählt ist.
- `werkzeug`, `flow`: Textfeld mit Vorschlägen (`Catalog`), keine feste Auswahl; `modul`,
  `bei_fehler`, `schreibt`, `agent.werkzeuge`, `agent.ausgabe`: Freitext.
- Ablaufbild (SVG, Klick springt zum Schritt) steht ganz unten, ab 13 Schritten zugeklappt; Kästen
  zeigen nur die Kennung — keine Art, kein Werkzeug/Modul/Flow.
- Sprachfelder: „+ Eintrag“ erzeugt `neuer_eintrag`, von Hand in `de`/`en` umzubenennen.
- Leere optionale Bereiche zeigen Zähler `(0)` und langen Erklärtext, kein „leer“-Zustand.
- Übersicht: Auslöser-Arten, aber kein „startet durch …“ (Tour-Chip, Wendungen, Seiten fehlen).
- Einziger Hinweis auf den Vorrang Tour ↔ Ablauf: Feldhinweis `tour_chip`.

## 3 Pakete

Je Paket: Schritt 0 `/better-coding-workflow` (+ `/better-coding-frontend` bei UI; FS-1/FS-2 zuerst
`/better-coding-debug`), Tests zuerst, Review mit Behebung; ab 2 MAJOR zweites Review.

### F0 — Führung richtigstellen (FS-1, FS-2)
- FS-1 (Entscheid 20.11. abends, siehe §1): der Erzeuger rendert die Tour **mit** `base_host` —
  `url`, Umschau-Chips und Markdown-Links in den Texten sind volle Adressen; kein neues Feld, kein
  Verbinden zur Laufzeit. `ankunft`/Umschau-Muster bleiben pfadbasiert. Seed neu;
  `test_fuehrung_wie_tour` und `test_fuehrung_durchspiel` vergleichen mit der Tour **mit**
  `base_host` (1:1 auch bei den Adressen).
- FS-2: Reproduktion (Spec/E2E), Ursache, dann Fix an der Wurzel (kein stilles Verwerfen).

### A — Vorrang und Sichtbarkeit (FS-3)
- `graph/nodes/tour.py`: tritt zurück, wenn ein startbarer Ablauf mit `tour_chip` aktiv ist (Chip,
  Phrasen, Tick). Prüfung: Hinweis statt stiller Regel; `website-tour`-Seite und `tour_chip`-Feld
  sagen, welche Führung gilt (Studio-Texte, öffentlicher Zustand für die Seite „Tour & Lotse“).

### B — Prozessansicht (FS-4)
- Ablaufbild oben im Bereich „Schritte“, immer sichtbar (auch > 12 Schritte, scrollbar); Kasten:
  Kennung, Art (Text + Symbol), Anhang (Werkzeug / Modul / Flow / „KI: n Werkzeuge“ / Seite);
  Klick öffnet den Schritt; Tastaturbedienung und Textalternative (die Schrittfolge-Liste bleibt).

### C — Auswahl statt Freitext (FS-4, FS-6)
- Feste Auswahl: `modul` (Katalog der UI-Module), `werkzeug`, `flow` (nur freigegebene), `bei_fehler`
  (Schritte), `agent.werkzeuge` (Chips aus dem Katalog), Vorschläge für `schreibt`/`agent.ausgabe`
  (bekannte Teile). Unbekannter gespeicherter Wert bleibt sichtbar und markiert.

### D — Schrittliste (FS-4)
- Eintrag: Kennung + Art-Etikett + Kurztext; Verschieben ↑ ↓; „Neu“ fragt zuerst die Art (danach nur
  deren Felder).

### E — Leerzustände und Sprachen (FS-5)
- Optionale leere Bereiche: „optional – nichts eingetragen“, Erklärtext erst beim Aufklappen kurz;
  Sprachfelder mit festen Zeilen Deutsch/Englisch statt freiem Schlüssel.

### F — Übersicht
- Je Ablauf „Startet durch: Knopf · Tour-Chip · Wendungen (n) · KI · Seite …“; Führung: „ersetzt die
  eingebaute Tour“ bzw. „eingebaute Tour gilt“.

### G — Kestra-Freigabe: „schreibt ins Repository“ (FS-6)
- `01-base/kestra-flows`: je freigegebenem Flow ein Schalter; `SCHREIBENDE_FLOWS` = Code-Liste ∪
  Studio; Prüfung `auftrag_repo_schreibt` nutzt es. Die Zustimmung durch den Upload bleibt auf
  `node-metadata-write` begrenzt.

## 4 Rückmeldung an den MCP-Entwickler
`WLO_BAPI_FLOWS=*` („alle Flows, die die b-api dieser Person freigibt“) als Option; heute braucht
jeder neue Flow einen Eintrag (`services/bapi/jobs.ts`).

## 5 Abnahme
Backend-Suite, Frontend-Tests, CI-Schritte, E2E grün; Durchtest Wegwerf-DB: Führung als Ablauf gegen
die Tour mit `base_host` (Adressen gleich), Vorrang, Tour-Chip am Gesprächsanfang; Studio im Browser
(Prozessansicht, Auswahlfelder, Leerzustände) — Sichtprüfung mit Bildschirmfotos.

## 6 Nachtrag des Nutzers (20.11. abends)

- **FS-1 geändert:** kein Basis-Feld `seiten_basis`. Jeder `seite`-Schritt trägt die **volle Adresse**,
  frei editierbar (das Feld `url` nimmt `https://…` schon; relative Pfade bleiben für die Einbettung
  auf demselben Host). Der Erzeuger rendert mit dem `base_host` der Tour (derzeit
  `https://wp-test.wirlernenonline.de`) — Chips, Umschau-Chips und Links in den Texten wie die Tour.
  Grund: wenige Adressen sind so gut zu pflegen wie Pfade, und volle Adressen erlauben den Wechsel
  zwischen Domains (Webseite ↔ Repository).
- **B ergänzt:** Zusammenfassung „Verwendet“ oben im Ablauf (Werkzeuge, UI-Module, Kestra-Flows mit
  „schreibt ins Repository“, Seiten mit Hosts; Klick führt zum Schritt) und Marken je Art im
  Ablaufbild mit Legende.

## 7 F0 und A umgesetzt (20.11. nachts)

Schritt 0: `/better-coding-debug` (FS-1, FS-2: Ursache mit Beleg vor dem Fix), `/better-coding-workflow`,
`/better-coding-frontend`. Tests zuerst (rot gesehen), dann der Fix. Nicht committet.

### FS-1 — Adressen wie die Tour

- **Ursache (belegt):** `scripts/fuehrung_aus_tour.py` `tour_config()` setzte `base_host: ""`; die
  Führung trug `url: /home/`, die Tour baut `{base_host}{path}` (`domain/tour._full_url`). Roter
  Test: `test_fs1_adressen_wie_die_tour_mit_base_host` (`'' == 'https://wp-test…'`).
- **Fix (Entscheid §6):** der Erzeuger behält `base_host`; Seed neu erzeugt (38 Schritte). `url`,
  Umschau-Chips und Links in den Texten sind volle Adressen; `ankunft`/Umschau-Muster bleiben Pfade.
  Kein neues Feld: Modell, Fassung, Bereichs-Schemas unverändert (`export_area_schemas.py --check`:
  unverändert).
- **Geprüft statt geändert:** die Prüfung vergleicht bei einer vollen Adresse den Pfad mit der
  `ankunft` (`seiten_muster.normalisiert` streicht den Host; Test ergänzt). Das Widget behandelt
  `__fuehrung__` mit voller Adresse auf einer anderen Herkunft wie `__guide__`: gleiche
  Vertrauensliste, gleiche Übergabe (`bsid`, `bgm`), selber Tab (`resolveGuideNavUrl`) — Spec
  (`link-handoff.spec.ts`) und E2E (`e2e/fuehrung.spec.ts`, beide Präfixe) halten es fest.
- **Tests:** `test_fuehrung_wie_tour.py` und `test_fuehrung_durchspiel.py` vergleichen jetzt gegen
  die Tour mit `base_host` (Chips samt Ziel, Texte samt Links); `test_fuehrung_graph_pg.py` erwartet
  den Chip mit voller Adresse.
- **Studio/Doku:** Feldhinweis `url` (de/en), `docs/ablaeufe.md` (Schritt „Seite“, Beispiel),
  Kopf-Kommentar des Seeds.

### FS-2 — Tour-Chip am Gesprächsanfang

- **Nachgestellt (Phase 1):** `frontend/e2e/chip-waehrend-laden.spec.ts` gegen das gebaute Bündel —
  Wiederkehrer ohne Verlauf (Sitzung im Speicher, nichts gefragt), Kontext-Ping aufgehalten, Klick
  auf den Tour-Chip bzw. einen gewöhnlichen Chip: **0 Züge**, auch nach der Antwort des Pings
  (beide Fälle rot).
- **Ursache:** ein Chip-Klick während `isLoading` verfällt still — `TourController.startTour()`
  (`tour.controller.ts:124`) und `runSendMessage()` (`send-message.ts:166`) kehren um, die Chips
  sind dabei nicht gesperrt. Beim Wiederkehrer ohne Verlauf steht die Begrüßung samt Chips sofort
  (`history-restore.ts`: leerer Verlauf → `showGreeting`), danach lädt der Kontext-Ping
  **ohne Lade-Blase** (`context-greeting.controller.ts`, `_afterResume` → `_maybeSendContextPing`) —
  die zweite Blase („Du bist gerade in …“) kommt erst mit seiner Antwort. Dasselbe Fenster öffnen
  Tour-Tick, Seiten-Ping und der Neugruß nach einem Sprachwechsel.
- **Serverseite ausgeschlossen:** `test_fs2_nach_dem_kontext_gruss_startet_der_tour_chip_die_fuehrung`
  (echter Graph, Postgres): Kontext-Gruß, dann Tour-Chip mit Seitenkontext → die Führung startet.
  Dieser Test war von Anfang an grün; er bleibt als Wächter.
- **Fix an der Wurzel (ein Ort für alle Chips):** `ChatShellComponent.onQuickReply` merkt den Klick
  vor (`vorgemerkterChip`, Eintrag in `_wartendeAuftraege` — das Muster von `startTask`, H-2) und
  löst ihn ein, wenn das Laden endet (`_nachDemLaden`). Ein Zug je Wartezeit: der letzte Klick gilt.
  Wechselt das Gespräch (Neustart, Wiederkehr), verfällt er. Der Anmelde-Chip wartet nicht (das
  Anmeldefenster braucht den Klick). Ein Doppelklick bleibt ein Zug (Frist 700 ms). Sichtbar: der
  Chip steht als gedrückt da (`aria-pressed`, gestrichelter Rahmen, Titel „Vorgemerkt – wird
  gesendet, sobald die laufende Antwort da ist“, de/en) — nicht nur Farbe.
- **Tests rot → grün:** E2E 2/2; `chat-shell-turn.spec.ts` (+7: vorgemerkt und gesendet, Tour-Chip,
  letzter Klick gilt, Doppelklick, später erneut, Neustart, Anmelde-Chip),
  `quick-replies.component.spec.ts` (+1).
- **Bündel:** roh 697,12 kB von 700 kB (vorher 696,04), gzip 202,62 kB.

### A — Vorrang und Sichtbarkeit (FS-3)

- **Regel (`ausloeser.ersetzt_tour`):** der aktive Ablauf mit `tour_chip`, wenn er startbar ist
  (Auslöser `knopf`/`agent`/`seite`, Voraussetzungen erfüllt, keine Pflichtfelder) — dieselbe
  Bedingung wie `zug.tour_chip`, jetzt an einer Stelle.
- **`graph/nodes/tour`:** gibt es ihn, gehört jeder **neue** Start ihm — der Tour-Chip
  (`tour_action: start`) und die getippte Bitte ohne laufende Tour; der Knoten antwortet nicht, der
  Vorlauf startet den Ablauf (`zug.tour_chip` bzw. seine Wendung). Auch wenn
  `website_tour.enabled` an ist. Ohne ihn alles wie bisher.
- **Entscheide:**
  1. *Eine schon laufende Tour läuft zu Ende* (Tick, Gruppenantwort, Bitte mitten in der Tour) —
     sie bricht nicht mitten im Weg ab, wenn die Redaktion den Ablauf einschaltet.
  2. *Der Chip in einer laufenden Tour* ist ein neuer Start: der Ablauf beginnt, die Tour endet
     (`tour_state.active = false`) — sonst liefen zwei Führungen, und ihr Tick beantwortete weiter
     jeden Seitenaufruf.
  3. *Getippte Bitten gehen an die Wendungen des Ablaufs* (Auslöser `text`), nicht an die Phrasen
     der Tour: eine getippte Nachricht bleibt getippter Text (Wendungsregeln an wartenden Fragen,
     Sicherheitsprüfung). Die erzeugte Führung trägt die Phrasen der Tour. Fehlt der Text-Auslöser,
     warnt die Prüfung (`tour_chip_ohne_wendung`).
  4. *Nicht startbar für diese Person* (etwa ohne Anmeldung): die eingebaute Tour gilt für sie.
- **Sichtbar:** Prüfung-Hinweise `tour_chip_ersetzt`, `tour_chip_inaktiv`, `tour_chip_ohne_wendung`
  (de/en, sperren nicht); Studio-Texte `tour_chip`, „Tour aktiv“, „Tour-Chip“ der Begrüßung (de/en);
  Liste der Abläufe: `AblaufZeile.tour_chip` (OpenAPI neu erzeugt) und der Zusatz „Tour-Chip (ersetzt
  die eingebaute Tour)“ bei einem aktiven Ablauf. Die größere Zeile „Startet durch“ bleibt Paket F.
- **Tests rot → grün:** `test_tour_node.py` (+9: Chip, getippte Bitte, fünf Fälle „nicht startbar“,
  laufende Tour, Chip in laufender Tour), `test_fuehrung_graph_pg.py` (+2 durch den ganzen Zug: Tour
  an + Führung an → Ablauf; Führung aus → Tour), `test_ablauf_g2_fuehrung.py` (Hinweise),
  `test_ablauf_dokumente.py` (Liste), `ablaeufe-seite.spec.ts` (+2). `test_fuehrung_durchspiel.py`
  lässt die Tour als Vergleichsmaschine laufen (dort ersetzt sie nichts).

### Offen

- Andere stille Abweisungen während eines Zugs bleiben: Karten-Aktionen
  (`collection-actions.ts`, `isLoading` → nichts), Modul-Antworten (Konsolenwarnung) und
  „Abbrechen“ in der Ablauf-Leiste. Nicht Teil von FS-2 (Chips); eigenes kleines Paket.
- Betrieb: die Führung auf dem Staging trägt noch relative Pfade — Werksabgleich bzw. im Studio auf
  die Werksfassung umschalten (eine eigene Fassung bleibt sonst); wartende Läufe der alten Fassung
  enden. Die Adressen zeigen auf `wp-test`; für die Produktion `base_host` im Tour-Seed setzen und
  das Skript neu laufen lassen oder die Adressen im Studio ändern.
- Zwei E2E-Tests kippen unter Parallelität (8 Arbeiter): `auth-button.spec.ts:119` (einmal; einzeln
  3× grün) und `strukturentwurf.spec.ts:42` (Fokus der Statuszeile nach „Übernehmen“). Gegenprobe
  für den zweiten: mit dem Bündel OHNE die Änderungen dieses Pakets 2 von 10 rot, mit ihnen parallel
  5 von 10 rot, nacheinander (`--workers=1`) 20 von 20 grün; die ganze Suite mit 3 Arbeitern
  136/136 grün. Ein Wettlauf im Bestand (die Antwort der Attrappe kommt sofort: `focusInput` nimmt
  der Statuszeile den Fokus, wenn sie ihn schon vor dem Zugende hatte) — eigenes kleines Paket.

## 8 B und D umgesetzt (20.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der
Code. Nur Studio (`frontend/projects/studio`), keine neue Abhängigkeit, kein Server-Aufruf: alles
rechnet aus dem offenen Entwurf. Nicht committet.

### B — Prozessansicht

- **Ort:** „Verwendet“ und das Ablaufbild stehen oben im Abschnitt „Schritte“, über Liste│Editor
  (`ablauf-uebersicht.component.ts`, vom Listenfeld gerendert). Erkannt am Ablauf: `schema-to-fields`
  zeichnet die Liste `schritte` eines `x-widget: ablauf` als `ablauf-schritte` aus — eine gleichnamige
  Liste in einem anderen Modell bleibt gewöhnlich. Der Abschnitt startet bei einem Ablauf offen
  (zusätzlich zum ersten; `alleZu` hält auch ihn zu), andere Dokumente unverändert.
- **Immer sichtbar:** keine Schwelle mehr (`BILD_OFFEN_BIS` entfällt); das Bild steht in einer
  rollbaren Fläche (höchstens 60 % der Fensterhöhe). Wird in der Liste ein Schritt geöffnet, rollt
  die Fläche seinen Kasten in Sicht — nur die Fläche, nie die Seite.
- **Kasten:** Kennung, Art als Wort mit eigenem Zeichen je Art (acht Umrissformen, `ablauf-symbole.ts`
  — Form statt Farbe), dazu ein Schild mit dem Anhang und der Marke seiner Sorte: Werkzeug, UI-Modul,
  Flow (kurz: nach dem letzten `/`, ✎ bei `repo_schreibt`), „KI: n Werkzeuge“, Zielseite (eine volle
  Adresse zeigt ihren Pfad). Die Art steht immer ganz da, gekürzt wird der Anhang; ungekürzt stehen
  Name und Tooltip („Schritt {id}, {Art}, {Anhang}“). Eine Quelle für alle Anzeigen: `ablauf-schritt.ts`.
- **Bedienung:** Kästen sind Knöpfe in einer benannten Liste (HTML über der Zeichnung statt
  SVG-Gruppen: Fokus, Tastatur und Auslassungspunkte kommen vom Knopf). Tab, Enter/Leertaste öffnen
  den Schritt; Pfeiltasten, Pos1, Ende tragen den Fokus. „Bild überspringen“ setzt den Fokus hinter
  das Bild (40 Kästen sind 40 Tab-Stopps). Der geöffnete Schritt ist markiert (`aria-current`, breiter
  Rand und Fläche) — die Liste meldet ihn über `currentChange`.
- **Bögen (Entscheid nach der Sichtprüfung mit 40 Schritten):** Bögen, die sich in der Höhe nicht
  berühren, teilen sich eine Spur (das Bild der Themenbaum-Vorlage passt ohne seitliches Rollen in
  1440 px, vorher 1912 px breit). Ist ein Schritt geöffnet, sind seine Wege kräftiger gezeichnet,
  und nur sie tragen ihre Beschriftung (bis 30 Zeichen; gleiche Ziele untereinander versetzt) — die
  Texte aller Bögen überdeckten sich sonst. Ohne geöffneten Schritt stehen alle Beschriftungen da.
  Die Bögen bleiben Schmuck (`aria-hidden`); die vollständige Textalternative ist die Schrittfolge.
- **„Verwendet“** (`ablauf-verwendet.ts`, `.component.ts`): Werkzeuge (aus Werkzeug-Schritten und aus
  `agent.werkzeuge`, je Schritt einmal), UI-Module, Kestra-Flows (voller Name, „schreibt ins
  Repository“ als Text), Seiten („33 Seiten · wp-test.wirlernenonline.de“, Knopf zur ersten Seite).
  Je Eintrag die Zahl der Schritte und je Schritt ein Knopf dorthin (statt Durchschalten: man sieht,
  WO etwas benutzt wird). Leere Gruppen fehlen, ohne alles steht nichts da. Die Rechner kommen aus
  den vollen Adressen (§6: kein `seiten_basis`); ein Pfad nennt keinen.
- **Legende:** nur die Marken, die im Ablauf vorkommen, dazu „gestrichelt: bei Fehler“.
- **Unten:** „Prüfen und Schrittfolge“ behält Knöpfe und Textliste, zeichnet das Bild nicht mehr und
  sagt, wo es steht. Die Textliste nennt jetzt auch Werkzeug, Flow, die Werkzeuge der KI und die
  Zielseite (bisher nur das Modul).

### D — Schrittliste

- **Eintrag:** Kennung, Art als Etikett, darunter ein Kurztext (erste Wörter von `text.de`, sonst der
  Anhang); die Suche trifft alle drei. Das Etikett gibt es für jede Liste mit Art-Feld, den Kurztext
  für die Schritte eines Ablaufs.
- **Art-Feld nach der Form, nicht nach dem Namen** (`entry-art.ts`): eine Auswahl (`Choices`), an der
  Geschwister per `x-nur-bei` hängen.
- **„Neu“ fragt zuerst die Art** (`art-wahl.component.ts`): acht Knöpfe mit Name und einem Satz
  (`artWahl.feld.Schritt.typ.*`, Wächter `ablauf-prozess.spec.ts`), Fokus auf der ersten Art, Escape
  und „Abbrechen“ führen zu „Neu“ zurück. Der Schritt entsteht mit gesetzter Art und zeigt nur ihre
  Felder; der Fokus geht auf den neuen Eintrag. Listen ohne Art-Feld legen wie bisher sofort an.
  Angelegt wird weiter am Ende.
- **Verschieben ↑ ↓** für den gewählten Eintrag jeder Liste (nicht für Maps): `aria-disabled` am Rand
  (der Knopf behält den Fokus), die neue Stelle wird angesagt. Die Regeln in `weiter` sind unberührt.
- **Fund der Sichtprüfung:** die Seitenliste wuchs auf die Breite des längsten Kurztexts (Raster ohne
  `minmax(0, …)`), das Etikett stand außerhalb des Sichtbaren — behoben in `entry-list.component.scss`.

### Texte

Neuer Teilkatalog `i18n/catalogue/ablauf-prozess.ts` (de/en, in `parts.ts` eingehängt). Die Dateien
des anderen Pakets (`fields-ablaeufe.ts`, `fields-tour.ts`, `fields-begruessung.ts`,
`views/ablauf-notiz.ts`) sind unberührt.

### Tests rot → grün

- Rot 1 (Übersetzung): fehlende Module und Felder (`ablauf-schritt`, `ablauf-verwendet`,
  `ablauf-symbole`, `entry-art`, `Kasten.anhang`, `currentChange` …).
- Rot 2 (Verhalten, gegen den alten Stand): 7 von 102 rot — Bild im Abschnitt „Schritte“, Abschnitt
  offen, „Verwendet“, Klick und Markierung, Auszeichnung `ablauf-schritte`, Textliste mit Anhang,
  kein Bild unter „Prüfen“.
- Rot 3 (nach der Sichtprüfung): 2 von 18 rot — geteilte Spuren, Wege des geöffneten Schritts.
- Grün: `npx ng test studio --watch=false` 187 Dateien, 2260 Tests (vorher 179 / 2186).
  Neu: `ablauf-schritt.spec.ts`, `ablauf-verwendet.spec.ts`, `ablauf-verwendet.component.spec.ts`,
  `ablauf-uebersicht.component.spec.ts`, `entry-art.spec.ts`, `object-list-schritte.spec.ts`,
  `schema-form-ablauf.spec.ts`, `i18n/catalogue/ablauf-prozess.spec.ts`; erweitert:
  `ablauf-bild.spec.ts`, `ablauf-folge.spec.ts`, `ablauf-schrittfolge.component.spec.ts`,
  `schema-to-fields.spec.ts`.
- `npm run lint`, `check:tokens`, `check:a11y`, `check:contrast`, `check:radii`, `build:studio`: grün.
- Sichtprüfung ohne Backend: der gebaute Studio-Stand in Chromium (Playwright), alle Anfragen als
  Attrappe beantwortet, mit den Seeds `themenbaum` (40 Schritte) und `fuehrung` (38). Kein Server.

### Offen

- Prüfung im echten Studio (Browser, mit Backend): Screenreader, Zoom 200 %, dunkles Schema.
- `ablaufBild.nurGrafik` (`ablaeufe-seite.ts`) wird nicht mehr gelesen — kann weg.
- „Neu“ legt am Ende an; bei 40 Schritten wäre „nach dem gewählten Schritt“ der kürzere Weg.
- `schema-field.component.ts` und `schema-form.component.ts` lagen schon über 300 Zeilen und sind um
  rund 15 Zeilen gewachsen; `object-list.component.ts` steht bei 300 (die Kopier-Hilfe
  `mitFreierKennung` zog nach `field-ids.ts`).
- Ein `ui_*`-Name in `agent.werkzeuge` zählt unter „Werkzeuge“ (so steht er im Ablauf), nicht unter
  „UI-Module“.

## 9 F und G umgesetzt (20.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der
Code. Nicht committet. Die Dateien des parallelen Pakets (`schema-form/*`, `area-editor.ts`,
`ablauf-prozess.ts`) sind unberührt; nur die erzeugte Fixture `area-schemas.fixture.ts` ist neu.

### F — Übersicht „Startet durch“ und „Verwendet“

- **Server:** `GET /api/config/ablaeufe` trägt je Ablauf dazu `wendungen`, `wendung_beispiel` (erste
  Wendung, höchstens 40 Zeichen), `seiten_muster`, `start_module`, `tour_stand`, `werkzeuge`,
  `ui_module`, `flows`, `flow_schreibt`. Gerechnet in `services/ablauf/uebersicht.py` aus dem
  geprüften Ablauf, ohne Zugriff auf Konfiguration: welcher Ablauf die Tour ersetzt
  (`ausloeser.ersetzt_tour`) und welche Flows schreiben (`client.schreibende_flows`), liest der
  Endpunkt einmal je Liste. Die Dokumente gehen nicht mit. `module` (Querverweise am UI-Modul)
  bleibt, jetzt aus derselben Rechnung.
- **Entscheid `tour_stand`:** drei Werte statt eines Schalters — `ersetzt`, `eingebaut` (Ablauf aus
  oder nicht startbar), `anderer` (ein anderer Ablauf mit Tour-Chip geht vor). Mit nur „ersetzt
  ja/nein“ stünde beim zweiten Ablauf mit Tour-Chip „eingebaute Tour gilt“, obwohl der erste gilt.
  Gilt aus Sicht einer nicht angemeldeten Person (das Studio hat keine).
- **Entscheid UI-Module:** ein UI-Modul unter den Werkzeugen eines KI-Schritts zählt hier als
  UI-Modul (der Server kennt den Katalog). „Verwendet“ im Editor (Paket B) zählt es noch als
  Werkzeug — dort als offen notiert.
- **Studio:** `views/ablauf-notiz.ts` liefert je Zeile Etikett (`an`/`aus`), Kennzeile und zweite
  Zeile:
  - „fuehrung · Startet durch: Knopf · Tour-Chip (ersetzt die eingebaute Tour) · getippt (12
    Wendungen, z. B. „…“) · KI schlägt vor · Modul-Antwort (ui_x) · Gastseite · Seite (3 Muster)“;
    ausgeschaltet „Startet nicht (aus) – eingerichtet: …“; Befunde stehen vor dem Satz.
  - „Verwendet: 1 Kestra-Flow (schreibt ins Repository) · 3 Werkzeuge · 2 UI-Module (Namen)“.
- **Entscheid Reihenfolge und Namen:** die Flows stehen vorn, weil die zweite Zeile in der
  Seitenliste einzeilig gekürzt wird (`.ol-kurz`) und „schreibt ins Repository“ nicht als Erstes
  wegfallen soll. Die UI-Module stehen mit Namen da: die Suche der Liste führt so weiter vom Modul
  zu seinen Abläufen (Review AS-0, Befund 8).
- **Texte:** `ablaeufe.start.*`, `ablaeufe.verwendet.*` (de/en) in `ablaeufe-seite.ts`; die
  abgelösten Schlüssel `ablaeufe.ausloeser.*`, `ablaeufe.notiz.module`, `ablaeufe.notiz.tourChip`
  sind entfernt.

### G — Kestra-Freigabe: „schreibt ins Repository“

- **Entscheid Form:** eine zweite Liste `kestra.schreibende_flows` (Teilmenge von `kestra.flows`),
  nicht Einträge `{flow, repo_schreibt}`. Grund: `flows` behält seine Form — Bestand, Seed,
  Wächter, Katalog und Lader lesen Zeichenketten —, ein Bestand ohne das Feld bleibt gültig, und
  das Formular zeigt eine zweite Textliste mit denselben Vorschlägen statt einer Objektliste. Keine
  Migration.
- **Wirksame Menge:** `client.schreibende_flows()` = `SCHREIBENDE_FLOWS` (Code, Mindestmenge) ∪
  Studio. Die Prüfung nutzt sie an beiden Stellen (`auftrag_repo_schreibt`, nichtssagende Knöpfe
  vor einem schreibenden Schritt), einmal je Prüfung gelesen. `METADATEN_FLOW` in `treiber`,
  `zug_basis`, `upload_orte`, `auftrag_freigabe`, `auftrag_teile` bleibt, wie er ist.
- **Zustimmung durch den Upload:** unverändert nur `node-metadata-write` (`upload_zustimmung.passt`,
  `pruefung.upload_zustimmung_passt`); zwei Tests halten es für einen gekennzeichneten anderen Flow
  fest.
- **Dazu, nicht im Auftrag genannt:** ein Wächter beim Speichern der Freigabe
  (`_assert_schreibende_flows_tragen_den_vermerk`, Meldung `kestra.ohne_vermerk` de/en). Startet
  ein eingeschalteter Ablauf den Flow ohne `repo_schreibt`, wird die Kennzeichnung abgewiesen — sonst
  liefe er weiter den Direktweg ohne Rückfrage, bis jemand ihn öffnet und prüft. Nur beim einzelnen
  Speichern, nicht beim Werksabgleich (wie der Wächter aus Review TW-6).
- **Lader:** `load_schreibende_flows()`; ein Bestand am Validator vorbei behält seine gültigen
  Kennzeichnungen (sie schützen).
- **Studio:** Feld „Davon: schreiben ins Repository“ mit Hinweis (de/en) in `ablaeufe-seite.ts`;
  Bereichs-Schemas und OpenAPI neu erzeugt (`--check`: unverändert).
- **Doku:** `docs/ablaeufe.md` (Liste der Abläufe, „Kestra-Flows freigeben“, Kette für einen neuen
  Flow), `docs/uebergabe-betrieb.md` (Kette in vier Stellen),
  `docs/mcp-rueckmeldung-2026-11-20-flows-freigabe.md` (Wunsch `WLO_BAPI_FLOWS=*` mit Abwägung).

### Tests rot → grün

- Rot G: 6 Fehler und 8 Abbrüche von 14 (`test_g_schreibende_flows.py`: Feld, Lader, wirksame
  Menge, Prüfung, Wächter fehlten). Rot F: Import von `uebersicht` fehlte; danach 3 von 15 rot an
  der Liste (`test_ablauf_dokumente.py`). Rot Studio: `ablauf-notiz.spec.ts` übersetzte nicht
  (Felder und `ablaufZusatz` fehlten).
- Grün Backend: die Auswahl des Auftrags (22 Dateien) mit den drei neuen bzw. erweiterten Dateien
  522 bestanden; eine breitere Auswahl rund um Abläufe, Seeds, Wächter, Werksabgleich (125 Dateien)
  2416 bestanden. `ruff check`: sauber. Die ganze Suite lief nicht (Auftrag).
- Grün Studio: `ablauf-notiz.spec.ts` (16), `ablaeufe-seite.spec.ts`, `group-section`, `ui-module`
  und alle `i18n/**`-Specs: 15 Dateien, 140 Tests. `eslint` auf den geänderten Dateien: sauber.
  `ng build studio` und `npm run lint` über alles liefen nicht durch bzw. nicht (Dateien des
  parallelen Pakets in Arbeit).

### Offen

- **Die Liste ist noch nicht „zwei kurze Zeilen“.** Gesehen an einem Nachbau der Seitenliste
  (statische Seite mit den Stilen von `entry-list` und den Studio-Tokens, 20rem und 15rem,
  Chromium über Playwright) — nicht am echten Studio: `ng build studio` scheiterte zweimal an
  einer Datei des parallelen Pakets in Arbeit (`schema-form/sprach-map.component.ts`).
  - Die Kennzeile („Startet durch“) bricht bei 20rem auf drei, bei 15rem auf vier bis fünf Zeilen
    um, in der Schreibmaschinenschrift der Kennungen (`.ol-note`). Nichts geht verloren, ruhig
    ist es nicht.
  - Die zweite Zeile („Verwendet“) ist einzeilig (`.ol-kurz`): bei 20rem bleibt „schreibt ins
    Repository“ lesbar, bei 15rem wird es abgeschnitten („schreibt in…“).
  - Das Warnzeichen steht nach einer langen Kennzeile in einer eigenen Zeile (das war bei langen
    Zusätzen schon so; jetzt ist der Zusatz immer lang).
  - Abhilfe liegt in `entry-list` (Datei des parallelen Pakets, hier nicht geändert): eigene
    Zeilen für einen Eintrag in Fließschrift mit Umbruch, das Warnzeichen neben dem Etikett.
- Sichtprüfung im echten Studio (Browser, mit Backend) steht aus.
- „Davon: schreiben ins Repository“ schlägt die Flows der b-api vor, nicht nur die der Liste
  darüber; ein Eintrag außerhalb weist das Speichern ab (Meldung des Modells).

## 10 F0-Review: Widget-Befunde behoben (20.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der
Fix. Nur `frontend/projects/ui` und `frontend/e2e`. Nicht committet. Ersetzt in §7 (FS-2) die
Aussagen „jeder laufende Zug merkt vor“, „Frist 700 ms gegen den Doppelklick“ und den Titel-Text.

### Befund 1 (MAJOR, sicherheitsrelevant) — vorgemerkt wurde in JEDEM ladenden Zug

- **Schaden:** Vorschau A zeigt „Ja, so ausführen“; die Person tippt eine Korrektur und drückt,
  während Vorschau B rechnet, den alten Chip — nach der Antwort ging er ab und löste die Freigabe
  für B ein, das sie nie sah. Ebenso wurde ein Text-Chip zur Freitext-Antwort auf eine eben erst
  geöffnete Frage eines Ablaufs.
- **Fix:** ein ausdrückliches Signal statt einer Vermutung. Wer das Laden setzt, sagt „Hintergrund“
  dazu: `setLoading(true, true)` in `ContextGreetingController.sendContextPing` (Kontext-Gruß, auch
  der Neugruß nach dem Sprachwechsel), `SeitenPing.senden`, `TourController.sendTourTick` und
  `ShellLifecycle.wechseln` (Verlauf eines Gesprächswechsels). Die Shell hält es in `_hintergrund`
  (`_laden(an, hintergrund)`). **Im Zweifel zu:** jedes Laden ohne die Angabe gilt als Zug der Person
  (getippt, Chip, Tour-Start, Karten-Aktion, Auftrag der Gastseite, Wiederkehr-Abfrage).
  `onQuickReply` merkt nur noch vor, wenn `_hintergrund` steht; sonst bleibt der Klick wirkungslos
  wie vor FS-2 — aber sichtbar: `chipsGesperrt` → die Standard-Chips tragen `aria-disabled="true"`
  (Material `disabledInteractive`: gedämpft, weiter in der Tab-Folge, kein `disabled`), Zeiger
  `not-allowed`, Beschreibung „Erst wieder wählbar, wenn die Antwort da ist“ (`aria-describedby`
  auf ein verstecktes Element, dazu `title`). Anmelde- und Lotsen-Chip bleiben bedienbar (sie senden
  keinen Zug).
- **Zweiter Weg desselben Schadens (beim Umsetzen gefunden):** wartete in der Reihe schon ein
  anderer Auftrag (Gastseite `startTask`, „Stand prüfen“), lief nach dem Ping erst ER — und der Chip
  ging nach DESSEN Antwort ab. Jetzt verfällt ein vorgemerkter Chip, sobald ein Zug der Person
  beginnt (`_laden`); angesagt, nicht still.
- **Tests rot → grün:** `chat-shell-turn.spec.ts` — Chip im Zug der Person nicht vorgemerkt und nie
  gesendet; auch nicht im Auftrag der Gastseite / Tour-Start; unbekanntes Laden sperrt; Chip
  verfällt, wenn vor ihm ein anderer Zug startet; Kontext-Ping, Tour-Tick, Seiten-Ping merken vor
  und senden EINMAL (echte Controller statt `isLoading.set(true)`). `quick-replies.component.spec.ts`
  (gesperrt: `aria-disabled`, Tab-Folge, Beschreibung, kein Emit), `chat-shell-template.spec.ts`
  (Bindung), `shell-contexts.spec.ts` (nur Tour und Pings reichen „Hintergrund“ durch). E2E
  `chip-waehrend-laden.spec.ts`: „ein alter Chip, gedrückt während der eigene Zug lädt, wird NICHT
  gesendet“ (Tastatur und Maus; die Zugfolge danach ist genau die getippte).

### Befund 2 (MINOR) — Doppelklick-Schutz war nur ein 700-ms-Fenster

- **Fix:** entfällt durch Befund 1 — ein Klick im eigenen Zug wird nie vorgemerkt, egal wann
  (auch der Knopf aus `ui.direkt_start`, den das Widget selbst drückt). Das Zeitfenster
  (`_chipKlick`) ist weg. `CHIP_DOPPELKLICK_MS` bleibt für genau einen Zweck: im Hintergrund-Zug
  hebt der zweite Klick auf den vorgemerkten Chip die Vormerkung auf (Befund 4) — ein Doppelklick
  (< 700 ms) soll das nicht. Ein vorgemerkter Chip hat immer genau einen Eintrag in der Reihe.
- **Tests rot → grün:** `chat-shell-turn.spec.ts` (derselbe Chip 5 s später, während SEIN Zug lädt:
  ein Zug; Doppelklick im Hintergrund-Zug: ein Eintrag, ein Zug), `chat-shell-direkt-start.spec.ts`
  (Direktstart-Knopf noch einmal gedrückt: ein `ablauf_starten`).

### Befund 3 (MINOR) — der Eintrag behielt das Gespräch des ersten Klicks

- **Fix:** der vorgemerkte Chip hängt an seinem Eintrag (`_chip.eintrag.sid`). Wechselt das Gespräch
  (`setSessionId` des Lebenszyklus: Neustart, `wechseln`, `resetSession`), verfällt er sofort samt
  Eintrag — er steht im neuen Gespräch nicht mehr als gedrückt da; ein Klick dort legt einen neuen
  Eintrag mit der neuen Kennung an. Zusätzlich prüft `_chipVormerken` die Kennung beim Klick.
- **Tests rot → grün:** `chat-shell-turn.spec.ts` „nach einem Gesprächswechsel gilt ein neuer
  Chip-Klick dem neuen Gespräch“ (`wechseln`, Verlauf aufgehalten); der Neustart-Test bleibt.

### Befund 4 (MINOR) — Barrierefreiheit des Zustands „vorgemerkt“

- **Fix:** die Erklärung ist die Beschreibung des Knopfs (`aria-describedby` → verstecktes Element
  je Chip-Reihe mit eigener Kennung; versteckt, damit `role="log"` des Verlaufs es nicht mit ansagt)
  — der `title` bleibt für die Maus. Eine Live-Region der Shell (`.chip-ansage`, `role="status"`,
  immer im DOM, außerhalb des Verlaufs, nur für Screenreader) sagt an: „Vorgemerkt – wird gesendet,
  sobald der Chat bereit ist. Erneut wählen hebt es auf.“, „Vorgemerkte Antwort gesendet“,
  „Vormerkung aufgehoben“ (de/en: `chips.vorgemerkt`, `chips.gesendet`, `chips.verworfen`,
  `chips.gesperrt`). Ein zweiter Klick auf den vorgemerkten Chip hebt auf — `aria-pressed` ist damit
  ein echter Umschalter. Der Eintrag verlässt dabei die Reihe (ein toter Eintrag nähme dem nächsten
  wartenden Auftrag das Ladeende).
- **Tests rot → grün:** `chat-shell-turn.spec.ts` (aufheben, Ansagen für vorgemerkt / gesendet /
  verfallen), `quick-replies.component.spec.ts` (Beschreibung, eigene Kennung je Reihe),
  `chat-shell-template.spec.ts` (Live-Region steht leer im DOM, nicht im Verlauf), E2E „ein zweiter
  Klick auf den vorgemerkten Chip hebt die Vormerkung auf“ und die Beschreibung/Ansage im
  Tour-Chip-Test.

### Läufe

- Rot (vor dem Fix): `ng test ui` auf die vier Spec-Dateien 13 rot / 88 grün; der zweite Weg aus
  Befund 1 danach 1 rot / 45 grün; E2E `chip-waehrend-laden.spec.ts` gegen das alte Bündel 3 rot /
  1 grün.
- Grün: `npx ng test ui --watch=false` 124 Dateien, 1615 Tests; `npx ng test widget --watch=false`
  4 Dateien, 98 Tests; eslint auf die geänderten Dateien ohne Befund; `check:a11y`,
  `check:contrast`, `check:tokens` grün; E2E `chip-waehrend-laden` + `fuehrung` + `write-preview`
  10/10, die ganze Suite mit 3 Arbeitern 138/138.
- **Bündel:** roh 698,91 kB von 700 kB (vorher 697,12), gzip 203,21 kB von 210 kB (vorher 202,62).
  Es bleiben 1,09 kB — die nächste Widget-Änderung braucht voraussichtlich Platz (etwas nachladen
  statt die Grenze heben).

### Offen

- Während der Wiederkehr-Abfrage (`vorgangFortsetzen`) sind die Chips gesperrt statt vorgemerkt —
  bewusst (nicht in der Liste der Hintergrund-Züge, im Zweifel zu).
- Wartet schon ein Auftrag der Gastseite in der Reihe, verfällt ein danach vorgemerkter Chip, wenn
  der Auftrag startet (sichtbar und angesagt). Den Chip stattdessen vor den Auftrag zu stellen wäre
  eine Entscheidung über die Reihenfolge („der Auftrag ist der erste Zug“) — nicht hier getroffen.
- Sichtprüfung nur in Chromium (Playwright, Bildschirmfoto: gesperrte Chips gedämpft, Fokus
  sichtbar); ein echter Screenreader (NVDA/VoiceOver) steht aus.

## 11 E und Bild-Nachtrag umgesetzt (20.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der
Code. Nur Studio (`frontend/projects/studio/src/app`), keine neue Abhängigkeit, kein Server-Aufruf.
Nicht committet. Die Dateien des anderen Pakets (`fields-ablaeufe.ts`, `fields-tour.ts`,
`fields-begruessung.ts`, `views/ablauf-notiz.ts`), Backend, Seeds und Widget sind unberührt.

### Bild-Nachtrag (zu Paket B) — das Ablaufbild liest sich als Ablauf

Anlass: mit 40 Schritten standen alle Sprünge, Regeln und Fehlerwege zugleich als Bögen neben den
Kästen — eine Wand aus grauen Linien.

- **Grundansicht:** gezeichnet ist nur der gerade Weg zum folgenden Schritt. Gerade ist er auch, wenn
  eine Schnellantwort oder Regel dorthin führt (vorher nur bei „weiter“) — und je Schritt nur einmal
  (zehn Schnellantworten mit demselben Ziel waren zehn Bögen).
- **Ziele im Kasten** (`ablauf-wege.ts`): je Ziel ein Knopf unter der Art-Zeile („→ grundlage“), der
  Fehlerweg als „bei Fehler → x“ mit gestricheltem Rand in einer eigenen Zeile. Gleiche Ziele sind
  zusammengefasst; Name und Tooltip nennen, welche Wahl oder Regel dorthin führt („Zum Schritt ende –
  Nein · Text“). Der Klick öffnet das Ziel (wie ein Klick auf dessen Kasten). Ein Ziel, das es nicht
  gibt, steht als markierter Text da (⚠), kein Knopf. Der gerade Weg ist kein Ziel im Kasten — er
  ist gezeichnet.
- **„+n weitere“:** zwei Ziele je Zeile; passt alles in zwei Zeilen, steht alles da, sonst die ersten
  drei und „+n weitere“ (`aria-expanded`, aufgeklappt „weniger“). *Abweichung vom Auftrag:* vier Ziele
  stehen ganz da — ein „+1“ nähme denselben Platz wie das vierte Ziel. Der Kasten wächst mit
  (`bildAus(folge, offen)`), alles darunter rückt nach.
- **„← 4“:** so viele Schritte SPRINGEN hierher (ohne den geraden Weg von oben — er ist gezeichnet);
  ihre Kennungen stehen im Tooltip und im Namen des Kastens für Screenreader.
- **Bögen nur für EINEN Schritt:** den geöffneten — oder als Vorschau den unter Zeiger oder Fokus
  (die Vorschau ersetzt die Wege des geöffneten, statt sich dazuzulegen). Hinaus kräftig und
  beschriftet, herein fein gepunktet. Wege, die am selben Kasten beginnen oder enden, teilen sich
  eine Spur und lesen sich als ein Stamm mit Ästen (elf Sprünge aus der Verzweigung `wo` der Führung
  waren sonst elf Linien nebeneinander); der Fehlerweg hat seine eigene Spur, damit seine Strichelung
  bleibt. Höchstens drei Spuren — beim Themenbaum ist das Bild 574 px breit, mit allen Wegen 952 px.
- **Beschriftung:** am Ziel, rechts der Bögen (keine Linie läuft darüber); am geraden Weg daneben.
  Eine Regel „Wert vergleichen“ nennt am Bogen den verglichenen Wert („Meine Ordner“), im Tooltip
  den ganzen Vergleich — vorher stand an jedem Bogen dieselbe Quelle (`teil.grundlage`).
- **„Alle Wege zeigen“:** zwei Knöpfe „Nur Wege des gewählten Schritts“ │ „Alle Wege zeigen“ in einer
  benannten Gruppe, je mit `aria-pressed`. *Entscheid:* zwei Knöpfe statt eines Knopfs, der seinen
  Namen wechselt — ein gedrückter Knopf mit wechselndem Namen sagt einem Screenreader nicht, was
  gilt. Die Gruppe fehlt, wo es keine Sprünge gibt. Mit „Alle Wege“ steht die bisherige Ansicht da
  (je Sprung ein Bogen, je Schritt und Ziel einer); die Wege des gezeigten Schritts sind darin
  hervorgehoben.
- **Zweige (d):** ein Schritt, den nur Sprünge erreichen (vom Schritt darüber führt kein Weg zu ihm),
  beginnt einen Zweig — davor mehr Abstand und ein feiner Trennstrich. Ohne neues Modellfeld: aus
  den Wegen gerechnet. Kein Etikett am Strich (Themenbaum: 15 Zweige — ein Wort an jedem wäre wieder
  Unruhe); „← n“ nennt, woher man kommt.
- **Tastatur:** die Ziel-Knöpfe sind per Tab nur in dem Kasten erreichbar, der den Fokus hat oder
  geöffnet ist (Themenbaum: 103 Knöpfe im Bild, davon 41 Tab-Stopps); Pfeiltasten, Pos1,
  Ende wie bisher. Der Fokus auf einem Kasten zeigt dessen Wege wie der Zeiger.
- **Legende und Hinweis:** „gepunktet: führt zum gewählten Schritt“ neben „gestrichelt: bei Fehler“;
  der Hinweis erklärt „→ Ziel“ und „← 4“.
- **Maße:** Kasten 320 px breit (vorher 264), mit Zielen höher (28 px je Zeile); Bögen verlassen den
  Kasten über der Mitte und kommen unter ihr an (Anfang und Pfeilspitze lagen aufeinander).

### E — Leerzustände und Sprachen

- **Stand statt Zähler** (`leer-stand.ts`, für jeden Bereich gleich, aus dem Schema): die Kopfzeile
  eines Abschnitts mit einer Liste, einer Map oder einem Block sagt „optional – nichts eingetragen“,
  „Pflicht – noch nichts eingetragen“ (das Feld steht in `required`), „nicht gesetzt – es gilt die
  Vorgabe“ (`x-vorgabe`) oder die Anzahl („3 Einträge“). Fehlt der Schlüssel, zählt die Vorgabe des
  Schemas — das Formular zeigt sie ja. Ein Block gilt als leer, wenn nichts eingetragen ist UND keine
  Vorgabe seiner Felder etwas sagt; mit Inhalt trägt er keinen Stand (eine Zahl der Felder sagte
  nichts).
- **In der leeren Liste:** eine kurze Zeile (derselbe Stand) und der Knopf; kein „(0)“ mehr in der
  Legende. Der Hilfetext steht hinter „Wozu dient das?“ (`<details>`, bleibt die Beschreibung der
  Liste für Screenreader) und mit dem ersten Eintrag wieder offen da. Gilt für Listen, Chip-Listen,
  Maps und Listen von Objekten; dort entfallen leer auch Suchfeld und „0 Einträge“ (`entry-list`).
  Unverändert: eine Liste mit Vorgabe, ausdrücklich geleert, heißt weiter „Noch keine Einträge.“ mit
  „(0)“ — dort heißt 0 „keine“.
- **Text je Sprache** (`sprach-map.ts`, `sprach-map.component.ts`): feste Zeilen „Deutsch (de)“ und
  „Englisch (en)“ statt Schlüssel │ Wert mit „+ Eintrag“ → `neuer_eintrag`. Eine geleerte Zeile ist
  nicht gesetzt (der Schlüssel geht aus dem Dokument). Andere vorhandene Schlüssel bleiben als eigene
  Zeilen mit „Entfernen“ (auch ein liegen gebliebenes `neuer_eintrag`; eine weitere Sprache mit ihrem
  Namen aus `Intl.DisplayNames`). „Weitere Sprache“ ist ein Nebenweg hinter einem Aufklapper, mit
  Sprachkürzel (`fr`, `pt-br`) statt freiem Schlüssel. Mehrzeilige Texte behalten ihre Textfläche
  (das Bedienelement des Eintrags). Kein Zähler, der Hilfetext steht offen da — die Zeilen sind das
  Formular.
- **Erkennung:** die Modelle zeichnen Sprach-Maps nicht aus (geprüft: `_shared.py`, Fixture — kein
  `x-sprachen`, kein `propertyNames`). Das Studio liest `x-sprachen` (an der Eigenschaft oder am
  Objekt) und vermutet bis dahin vorsichtig: der Hilfetext spricht von Sprachen („je Sprache“,
  „per language“), oder alle vorhandenen Schlüssel sind `de`/`en`. Eine leere Map ohne solchen
  Hilfetext bleibt die Tabelle. Wer die letzte Sprache leert, behält die Zeilen (je Pfad gemerkt).
  **Vorschlag ans Backend (nicht umgesetzt):** `Sprachen()` in `_shared.py`
  (`Field(json_schema_extra={"x-sprachen": True})`) an den `dict[str, str]`-Feldern je Sprache, mit
  Wächter-Test und neu erzeugter Fixture — dann entfällt die Vermutung.

### Texte

`i18n/catalogue/ablauf-prozess.ts` (Bild: Ziele, Wege, Umschaltung, Legende; Hinweis neu gefasst) und
`i18n/catalogue/area-editor.ts` (`schemaField.stand.*`, `schemaField.wozu`, `sprachMap.*`), je
Deutsch und Englisch.

### Tests rot → grün

- Bild, Rot 1 (Übersetzung): fehlendes Modul `ablauf-wege`, fehlende Felder (`breiteWege`, `wegeVon`).
  Rot 2 (Verhalten): „Wert vergleichen“ am Bogen 1 von 16; ein Stamm je Richtung und „+n weitere“
  2 von 28.
- E, Rot: 17 von 20 (`schema-form-leerstand.spec.ts` 9 von 11, `sprach-map.component.spec.ts` 8 von
  9; grün blieben die drei Wächter des Bestands). Die gemerkten Zeilen: Gegenprobe ohne die Regel 1
  von 10 rot.
- Angepasste Bestands-Tests (neues Verhalten, nichts abgeschwächt): `ablauf-bild.spec.ts` (Bögen nur
  mit „Alle Wege“; Beschriftung am geöffneten Schritt), `ablauf-uebersicht.component.spec.ts`
  (Legende), `schema-form.component.spec.ts` (vier Stellen: „optional – nichts eingetragen“ statt
  „Noch keine Einträge.“ an Listen ohne Vorgabe; Kopfzeile leerer Blöcke).
- Neu: `ablauf-wege.spec.ts`, `ablauf-bild-wege.component.spec.ts`, `leer-stand.spec.ts`,
  `sprach-map.spec.ts`, `sprach-map.component.spec.ts`, `schema-form-leerstand.spec.ts`.
- Grün: `npx ng test studio --watch=false` 194 Dateien, 2337 Tests (darin auch die Tests des
  parallelen Pakets). `npm run lint`, `check:tokens`, `check:a11y`, `check:contrast`, `check:radii`,
  `build:studio`: grün.
- Sichtprüfung ohne Backend (gebauter Stand in Chromium, Anfragen als Attrappe, Seeds `themenbaum`
  und `fuehrung`): Grundansicht, geöffneter Schritt, Vorschau, „Alle Wege“, Abschnittsköpfe, leere
  Liste, Sprachzeilen — nach der ersten Runde nachgebessert (ein Stamm je Richtung statt je Sprung
  eine Spur; verglichener Wert am Bogen; „+n weitere“ als Wort statt blassem Feld).

### Offen

- Prüfung im echten Studio (Browser, mit Backend): Screenreader, Zoom 200 %, dunkles Schema.
- Beim Laden ist der erste Schritt geöffnet (die Liste wählt immer einen Eintrag) — seine Wege sind
  also von Anfang an gezeichnet.
- Ein Klick auf ein Ziel öffnet den Schritt wie ein Klick auf dessen Kasten: der Fokus geht in die
  Liste darunter (Bestand, `FORM_LISTENWAHL`). Wer Wege im Bild verfolgen will, bleibt mit der
  Vorschau (Zeiger, Fokus) im Bild.
- Aufgeklappte Ziele („+n“) merkt sich das Bild je Stelle — nach dem Verschieben eines Schritts
  gehört der Zustand dem Schritt, der jetzt dort steht.
- `x-sprachen` im Backend (siehe Vorschlag). Bis dahin: eine leere Sprach-Map, deren Hilfetext nicht
  „je Sprache“ sagt, erscheint als Tabelle.
- `ablauf-bild.component.scss` (449 Zeilen) trägt die Stile dreier Komponenten — „Verwendet“ ließe
  sich herauslösen. `schema-field.component.ts`/`.html` (444/449) und `schema-form.component.ts`
  (435) lagen schon über 300 Zeilen; die neuen Regeln stehen in eigenen Dateien
  (`sammlung-anzeige.ts`, `leer-stand.ts`, `sprach-map*.ts`).

## Paket H — „Gliederungsdatei in WLO behalten?“ (Antwort des MCP-Entwicklers, 20.11. nachts)

Grundlage: `docs/mcp-antwort-2026-11-20-eigene-inhalte-loeschen.md` — der MCP hat
`wlo_delete_own_content` (Release 1.6.0): löscht nur eigene, unbenutzte, nicht öffentliche Datensätze
im persönlichen Bereich, zweistufig (Vorschau, `confirmToken`), Ergebnis je Knoten. Mit UO-7 (Plan
Upload-Ort) war vereinbart: anbieten, sobald der MCP es kann.

Entwurf (vor dem Bau im Review zu prüfen, sicherheitsrelevant — zweites Review):
- Nur wenn der MCP das Werkzeug kennt (`faehigkeiten.kennt_werkzeug`) und dieser Lauf **reine
  Gliederungsdateien** (`rolle: struktur`, nicht `beides`/Material) frisch in WLO abgelegt hat
  (`ablage` dieses Upload-Blocks, `stored`, `neu`, derselbe Aufrufer — dieselbe Bindung wie
  `upload_zustimmung`).
- Am Ende des Ablaufs die Frage „Die Gliederungsdatei „…“ liegt in deinem persönlichen Bereich in
  WLO. Behalten?“ — Knöpfe „In WLO behalten“ / „Aus WLO löschen (nicht rückgängig)“.
- „Löschen“ zeigt die Vorschau des MCP in der Freigabe-Box (je Knoten, was geschieht); gelöscht wird
  erst nach „Freigeben“ dort — **nie** über die Zustimmung des Uploads. Ergebnis je Knoten in Worten
  (`deleted` / `kept` mit Grund wie „wird verwendet“, „nicht von dir angelegt“).
- Werkzeug-Freigabe nach Namen: `wlo_delete_own_content` in Abläufen erlaubt, `wlo_delete_content`
  bleibt gesperrt (`werkzeuge._NICHT_IM_ABLAUF`, R-E1); nicht für den freien KI-Zug.
- Offen für den Bau: der Themenbaum steht an der Obergrenze von 40 Schritten (`MAX_SCHRITTE`) — Frage
  und Werkzeugschritt brauchen Platz (Schritte zusammenlegen oder die Grenze begründet anheben).

## 12 F0/A-Review: Backend-Befunde behoben (20.11. nachts)

Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Fix. Backend, Skript,
Studio-Texte (`fields-tour.ts`, `fields-ablaeufe.ts`) und Doku. Nicht committet. Die Dateien der
parallelen Aufträge (`frontend/projects/ui`, `schema-form/*`, `area-editor.ts`,
`ablauf-prozess.ts`, `views/ablauf-notiz*`) sind unberührt. Ergänzt in §7 (A) die Aussage „getippte
Bitten gehen an die Wendungen des Ablaufs“: nur noch, wenn er die Phrase selbst trägt.

### Befund 5 (MINOR) — getippte Tour-Bitte startete weder Tour noch Ablauf

- **Geprüft:** stimmt. `graph/nodes/tour` trat für jede Phrase aus `website_tour.trigger_phrases`
  zurück, der Vorlauf startet den Ablauf aber nur auf dessen Wendungen (`ausloeser.per_text`).
- **Fix:** die Tour tritt für eine getippte Phrase nur zurück, wenn der ersetzende Ablauf sie
  selbst trägt (`ausloeser.trifft_text(ersetzt, req.message)`); sonst nimmt die eingebaute Tour sie
  wie bisher (sofern eingeschaltet). Der Chip (`tour_action: start`) geht unverändert an den Ablauf.
- **Folge in den Texten:** `tour_chip_ohne_wendung` sagte „obwohl die eingebaute Tour zurücktritt“
  — das stimmt nun nicht mehr und heißt jetzt „sie gehen weiter an die eingebaute Tour, solange sie
  eingeschaltet ist, sonst an den normalen Chat“. Ebenso `docs/ablaeufe.md` (`tour_chip`) und der
  Studio-Hinweis „Startet über den Tour-Chip“ (de/en).
- **Tests rot → grün:** `test_tour_node.py` (+2): eine Phrase nur der Tour → `TOUR:group`, eine
  Phrase beider → Ablauf; der Chip ohne passende Wendung → Ablauf. Rot: `early_response` war `None`.

### Befund 6 (MINOR) — `ablauf-notiz.ts` und `tour_stand`

- **Geprüft, keine Änderung:** `tourText` liest `zeile.tour_stand` (`ersetzt`/`eingebaut`/`anderer`),
  nicht `aktiv && tour_chip`; `ablauf-notiz.spec.ts` deckt alle drei Stände ab.

### Befund 7 (MINOR) — „Tour aktiv“: „in jedem Fall“

- **Fix (de/en):** „… übernimmt den Tour-Chip, auch wenn die Tour hier an ist. Ausnahmen: Eine schon
  laufende Tour läuft zu Ende; wer den Ablauf nicht starten kann (etwa ohne Anmeldung), bekommt die
  Tour; getippte Bitten gehen nur an den Ablauf, wenn er sie als eigene Wendung trägt, sonst an die
  Tour. Abläufe → Liste zeigt, welche Führung gilt.“
- **Test rot → grün:** `i18n/catalogue/fields-tour.spec.ts` (neu, 3 Tests; rot 3 von 3 über
  `ng test studio`).

### Befund 8 (MINOR) — die Werks-Führung zeigt auf die Testseite

- **Geprüft:** `https://wp-test.wirlernenonline.de` steht 359-mal im Seed (299 Zeilen).
- **(a) Skript:** `fuehrung_aus_tour.py --base-host https://…` — geprüft in `basis_host` (nur eine
  `https`-Herkunft: kein Pfad, keine Anfrage, keine Zugangsdaten, kein Leerraum; klein, ohne
  Schrägstrich am Ende), Vorgabe der `base_host` des Tour-Seeds. Ein ungültiger Wert endet mit
  Code 2 und schreibt nichts. Am Ende nennt das Skript die Hosts („Hosts: wp-test.wirlernenonline.de
  (34 Schritte)“). Der Seed im Repository bleibt unverändert (`test_der_seed_ist_der_frisch_erzeugte_stand`).
- **(b) Hinweis von „Prüfen“** (`services/ablauf/seiten_hosts.py`, neu): „Seiten führen zu:
  wp-test.wirlernenonline.de (34 Schritte)“ — Hosts der `seite`-Chips und der vollen Adressen in den
  Texten (Text, erneuter Text, `kein_treffer`, `abweichung`, Umschau), je Schritt einmal, die
  häufigsten zuerst; de/en. Ein Ablauf nur mit Pfaden bekommt ihn nicht. Sperrt nicht.
- **(c) Doku:** `docs/uebergabe-betrieb.md` §15 (Deploy-Eintrag mit beiden Wegen),
  `docs/ablaeufe.md` (Schritt „Seite“, Beispiel).
- **Entscheid:** eigenes Modul statt weiterer Zeilen in `pruefung.py` (1288 Zeilen) — es liest
  Konfiguration (vertraute Domains), die Prüfung der Form nicht.
- **Tests rot → grün:** `test_fuehrung_wie_tour.py` (+16; rot 16 von 143),
  `test_ablauf_seiten_hosts.py` (neu, 16 Tests; rot: Modul fehlte).

### Befund 9 (MINOR) — `url_ok` nimmt jeden Host, das Widget nicht

- **Gelesen (nicht geändert):** `trusted-host.ts` — vertraut sind `CORE_TRUSTED_DOMAINS`
  (`openeduhub.net`, `wirlernenonline.de`, `openeduhub.de`, `wissenlebtonline.de`, je mit
  Unterdomains), dazu die Liste des Backends (`guide_mode.trusted_domains`, Studio „Vertraute
  Domains“ bzw. `GUIDE_TRUSTED_DOMAINS`) und additiv das Attribut `trusted-domains` der Einbettung.
  `resolveGuideNavUrl` gibt für jeden anderen Host `null` zurück (kein Sprung, keine Meldung);
  dieselbe Herkunft geht bei einem Führungs-Chip immer.
- **Fix:** Hinweis je Host eines `seite`-Chips außerhalb von Kernliste und „Vertrauten Domains“:
  „Der Host … (an: Schritte) … kann vom Widget blockiert werden, wenn die Einbettung den Host nicht
  freigibt (Attribut trusted-domains)“, de/en; höchstens drei Schritte beim Namen. Links in den
  Texten bekommen ihn nicht (sie öffnet der Browser). Kein Befund: das Attribut der Einbettung kennt
  das Backend nicht.
- **Entscheid:** die „Vertrauten Domains“ des Studios zählen mit — sonst bekäme ein dort
  eingetragener Host einen falschen Hinweis.
- **Eine Stelle:** `seiten_hosts.KERN_DOMAINS` mit Verweis auf die TS-Datei;
  `test_die_kern_domains_sind_die_des_widgets` liest `trusted-host.ts` und vergleicht.

### Befunde 11–13 (NIT)

- **11:** Kommentar an `AblaufArea.tour_chip` berichtigt („seit Paket A auch, wenn die eingebaute
  Tour eingeschaltet ist“). `export_area_schemas.py --check`: unverändert.
- **12:** `tour_chip_inaktiv` nennt die eingebaute Tour nur, wenn sie an ist
  (`load_website_tour_config`); sonst `tour_chip_inaktiv_ohne_tour` („keine Führung aktiv“).
  `tour_chip_ersetzt` gilt dem Chip („der Chip startet ihn … Getippte Bitten starten ihn nur über
  seine eigenen Wendungen“). Nur der erste Ablauf mit Tour-Chip (kleinste Kennung, aktiv, ohne
  Pflichtfelder — wie `per_tour_chip`) bekommt „ersetzt“; der andere bekommt `tour_chip_doppelt`.
  Tests: `test_ablauf_g2_fuehrung.py` (+3, rot 4 mit dem angepassten Bestandstest).
- **13:** eine Konstante `KNOPF_ARTEN` für `ausloeser.per_knopf` und beide Stellen der Prüfung.
  **Abweichung vom Auftrag:** sie steht in `pruefung`, nicht in `ausloeser` — `ausloeser` führt
  `pruefung` ein (wie `VORAUSSETZUNGEN`), umgekehrt wäre es ein Import-Kreis.

### Befund 14 — Änderungsnotiz

`docs/aenderungen/2026-11-20-fuehrung-und-studio-prozessansicht.md` (F0, A, B, D, F, G und die
Review-Runde; E, C und Befund 10 fehlen dort noch).

### Läufe

- Backend: `ls tests | grep -iE "tour|fuehrung|ablauf_g2|pruefung|ablauf_uebersicht|area_schema|openapi|seite"`
  (22 Dateien) mit `test_ablauf_dokumente.py`, `test_ablauf_studio_k2c1.py`,
  `test_ablauf_datensicht.py`: 564 bestanden. Breiter (63 Dateien: alle `test_ablauf*`, Seed-Wächter,
  i18n, Lotse, Vorlauf, `test_g_schreibende_flows`): 1203 bestanden, 1 übersprungen.
- `ruff check src tests scripts`: sauber. `export_openapi.py --check`: unverändert.
  `export_area_schemas.py --check`: unverändert.
- Studio: `fields-tour.spec.ts` über `ng test studio` rot (3/3). Danach brach der Build zweimal an
  Dateien der parallelen Aufträge ab (`schema-form/area-schemas.fixture.ts`: `x-catalog-fest` fehlte
  im Typ `JsonSchema`); ohne Angular-Build (`npx vitest run projects/studio/src/app/i18n/catalogue`)
  7 Dateien, 23 Tests grün. Letzter Lauf `npx ng test studio --watch=false --include
  "**/i18n/**/*.spec.ts" --include "**/views/ablauf-notiz.spec.ts"` (23:57): 13 Dateien, 12
  bestanden — alle i18n-Specs, darunter `fields-tour.spec.ts`; `views/ablauf-notiz.spec.ts` 16 von
  17 rot (63 von 79 Tests grün). Diese Datei ist gerade in fremder Arbeit (Spec 23:51 und
  `ablauf-notiz.ts` 23:54 geändert: der Typ nennt `zeilen`, die Funktion liefert sie noch nicht) —
  nicht angefasst.
- Nicht gelaufen: die ganze Suite.

### Offen

- `ablaeufe.start.tour.aus` („eingebaute Tour gilt: Ablauf aus“) nennt die Tour auch, wenn sie aus
  ist — die Liste kennt `website_tour.enabled` nicht (`uebersicht` rechnet ohne Konfiguration).
- Der Erzeuger schreibt immer nach `seeds/06-ablaeufe/fuehrung.yaml`; ein Ziel-Argument ersparte
  das Zurücksetzen der Arbeitskopie nach `--base-host`.
- Der Host-Hinweis zählt Schritte, nicht Adressen; ein Ablauf mit zwei Hosts in einem Schritt zählt
  den Schritt bei beiden.

## 13 C, Sprachen und Listenlayout umgesetzt (21.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der
Code. Backend nur Auszeichnungen, Kataloge und Tests; Studio nur `frontend/projects/studio`. Keine neue
Abhängigkeit. Nicht committet. Unberührt: Widget, `graph/nodes/tour.py`, `pruefung*.py`,
`ausloeser.py`, `fields-tour.ts`; in `ablauf.py` nur Feld-Auszeichnungen (der Kommentar an
`tour_chip` steht, wie das andere Paket ihn schrieb).

### C — Auswahl statt Freitext

- **Auszeichnung:** `Catalog("name", fest=True)` → `x-catalog-fest: true` (`_shared.py`). Wie
  `Choices` keine Speichersperre: der Typ bleibt `str`, ein Ablauf mit Werten außerhalb der Kataloge
  lädt und speichert unverändert (Test), und was nicht geht, meldet weiter nur die Prüfung
  (`modul`, `werkzeug`, `agent_werkzeug`, `ausloeser`, `auftrag_frei` — nichts verdoppelt).
- **Geschlossen:** `Schritt.modul` und `Ausloeser.modul` (neuer Katalog `ablauf_module`: jedes
  UI-Modul des Katalogs, „name: Titel“), `Schritt.werkzeug` (`ablauf_werkzeuge`, Beschriftungen wie
  bisher), `Schritt.flow` (`ablauf_flows`), `AgentSchritt.werkzeuge` (neuer Katalog `agent_werkzeuge`).
- **Entscheid `agent_werkzeuge`:** eine Quelle mit der Prüfung — genau die Namen, für die
  `pruefung.agent_werkzeug` ja sagt (lesende WLO-Werkzeuge, UI-Module mit Agent-Freigabe; nie ein
  schreibendes, kein Dienst). Die Auswahl bietet so nichts an, was „Prüfen“ danach abweist.
- **Entscheid Flow-Beschriftung:** der kurze Name (nach dem letzten `/`), dazu „– schreibt ins
  Repository“ aus `client.schreibende_flows()`. Teilen sich zwei freigegebene Flows den kurzen Namen,
  stehen beide mit dem vollen da (sonst nicht zu unterscheiden). Der Wert bleibt der volle Name.
- **Offen (Vorschläge, Freitext bleibt):** `schreibt`, `agent.ausgabe`, `freitext.schreibt`,
  `Schnellantwort.verwirft` (jetzt Chips), `Ausloeser.wenn_teil` — Katalog `vorgang_teile`. Das
  Formular eines Ablaufs stellt die Teile davor, die seine eigenen Schritte schreiben
  (`teil-werte.alleTeile`, aus `vorigeTeile` — alle Schritte, weil ein Ablauf zurückspringen kann),
  mit dem Vermerk „aus diesem Ablauf“.
- **Schritt-Auswahl (`SchrittZiel`):** `bei_fehler`, `TestEingabe.bei`, `AblaufTest.ab`. Ein
  optionales Ziel behält „— keiner —“ auch mit Wert und schreibt dann `null` (ein leerer Text
  scheiterte am Muster der Kennung). Im Testfall steht kein `schritte` im Pfad — der Ablauf ist dann
  das nächste Objekt darüber, das Schritte trägt.
- **Studio, ein Wert** (`katalog-auswahl.ts`, `field-control`): bis 50 Einträge ein echtes
  `<select>` mit den Beschriftungen des Katalogs und der leeren Option („nicht gesetzt“ = `null` an
  einem optionalen Feld); darüber das Feld mit Vorschlägen (zum Filtern) und einem Hinweis, wenn der
  Wert nicht im Katalog steht. Ein gespeicherter Wert außerhalb bleibt gewählt, als Option
  „… — nicht (mehr) in der Auswahl“ und mit einem Satz darunter (`aria-describedby`; Zeichen und
  Text, nicht nur Farbe; kein roter Rand — der gehört den Meldungen des Servers). Ohne geladenen
  Katalog bleibt es Freitext: eine Auswahl ohne Optionen wäre nicht bedienbar, und ein gescheiterter
  Abruf darf keinen Bestandswert als fremd ausweisen.
- **Entscheid Schwelle 50 statt 30:** der größte Katalog im Bestand (`ablauf_werkzeuge`) hat 33
  Einträge und soll eine echte Auswahl sein; eine native Auswahl rollt und springt beim Tippen.
- **Studio, Chips** (`list-items`): ein Wert außerhalb steht als markierter Chip da (gestrichelt, ⚠,
  „nicht (mehr) in der Auswahl“) und lässt sich entfernen. Hinzugefügt wird aus einer Auswahl der
  noch nicht gewählten Einträge, mit Knopf (die Wahl allein schreibt nichts — Pfeiltasten wechseln
  sie); bei einem langen Katalog bleibt das Feld mit Vorschlägen und weist fremde Namen ab.

### Sprachen

- `Sprachen()` (`x-sprachen: true`) an den 14 Feldern „Text je Sprache“ — alle in `ablauf.py`
  (`titel`, `text`, `label`, `freigabe`, `kein_treffer`, `abweichung`, `text_erneut`, `hinweis`,
  `vorgaben`, `startknopf`, `Umsehen.text`, zwei `label` der Antworten, `StartFeld.beschreibung`).
  In den übrigen Bereichen gibt es keine: die acht anderen Maps Text → Text haben Seitenart,
  Muster-ID, Persona … als Schlüssel.
- **Wächter** `tests/test_config_sprachen_hint.py`: genau diese Felder tragen sie; jede Map
  Text → Text aller Bereichsmodelle ist Sprach-Map oder steht ausdrücklich als etwas anderes da (ein
  neues `dict[str, str]` muss sich entscheiden); `feste_argumente`, `daten`, `argumente` und die
  Testdaten tragen sie nicht; jeder Seed-Wert einer ausgezeichneten Map hat nur `de`/`en`.
- Studio: nichts entfernt — `sprach-map.ts` liest die Auszeichnung schon, die Vermutung bleibt für
  Schemas ohne sie. Mit der neuen Fixture geprüft (`schema-form-katalog-fest.spec.ts`).

### Listenlayout der Übersicht (Rest aus F) und „Neu“

- `ListEntry.zeilen` (`entry-list`): ganze Sätze unter dem Titel, in der Schrift der Oberfläche, je
  Satz höchstens zwei Zeilen mit Auslassungspunkten, der ganze Satz im `title` (und für
  Screenreader ohnehin im Text). Ein Eintrag mit Fließzeilen stellt das Warnzeichen neben das
  Etikett (`order`, nur die Anordnung — die Lesefolge bleibt). Andere Listen: unverändert.
- `ablaufZusatz`: die Kennung allein als Zusatz, „Startet durch: …“ (Befunde davor) und
  „Verwendet: …“ als Fließzeilen; ein unlesbares Dokument trägt seinen Satz als Zeile. Die Suche
  trifft die Zeilen.
- „Neu“ in den Schritten eines Ablaufs legt hinter dem offenen Schritt an (`object-list`, nur
  `ablauf-schritte`); andere Listen hängen weiter an.

### Tests rot → grün

- Backend, rot: `ImportError: cannot import name 'Sprachen'` (die zweite neue Datei wurde dabei
  nicht mehr gesammelt). Grün: `test_c_auswahl_im_ablauf.py` und `test_config_sprachen_hint.py`
  26 bestanden; die Auswahl des Auftrags samt Nachbarn (39 Dateien) 546 bestanden; `ruff check`
  sauber; `export_area_schemas.py --check` und `export_openapi.py --check` nach dem Neu-Erzeugen
  unverändert (die Unterschiede in OpenAPI sind nur die neuen `x-`-Schlüssel).
- Studio, Rot 1 (Übersetzung): `x-catalog-fest`, `zeilen`, `catalogFest`, `katalog-auswahl` fehlten.
  Rot 2 (Verhalten, nur Typen ergänzt): 39 rot / 2331 grün in 7 Dateien — darunter der Wächter der
  JSON-Felder (`schema-to-fields.spec.ts`: drei neue Zielauswahlen, Liste ergänzt).
- Angepasste Bestands-Tests (neues Verhalten, nichts abgeschwächt): `ablauf-notiz.spec.ts` und
  `ablaeufe-seite.spec.ts` (Sätze als Fließzeilen), `object-list-schritte.spec.ts` („ans Ende“ gilt,
  wenn der letzte Schritt gewählt ist; Listen ohne Art-Feld hängen an).
- Neu: `schema-form-katalog-fest.spec.ts` (20), `entry-list.component.spec.ts` (4); erweitert
  `schritt-ziel.component.spec.ts` (+4), `object-list-schritte.spec.ts` (+2). Der Test „langer
  Katalog weist fremde Namen ab“ kam nach dem Code; Gegenprobe ohne die Regel: 1 von 20 rot.
- Grün: `npx ng test studio --watch=false` 197 Dateien, 2371 Tests. `npm run lint`,
  `check:tokens`, `check:a11y`, `check:contrast`, `check:radii`, `build:studio`: grün.
- Sichtprüfung ohne Backend (gebauter Stand in Chromium, Anfragen als Attrappe — jetzt auch
  `config/choices`, `config/ui-module`, `config/ablaeufe`, aus dem Backend-Code erzeugt): Werkzeug-,
  Modul-, Auftrags- und KI-Schritt des Themenbaums, dieselben mit Werten außerhalb der Kataloge, die
  Liste der Abläufe in zwei Breiten (mit Befunden und einem unlesbaren Dokument). Keine Seitenfehler.

### Offen

- Die Beschriftungen der Kataloge sind deutsch („(lesend)“, „schreibt ins Repository“, Titel der
  Module) — wie die bestehenden; `GET /api/config/choices` kennt keine Sprache.
- Sichtbar ist der gekürzte Satz der Übersicht nur mit dem Zeiger ganz (Tooltip); mit der Tastatur
  steht er im geöffneten Dokument (Auslöser, „Verwendet“).
- Die Auswahl „Werkzeug“ ist eine flache Liste von 33 Einträgen; Gruppen (Dienst / lesend /
  schreibend) bräuchten eine Gruppe am Katalog-Eintrag.
- `schema-field.component.html` (473) und `.ts` (447) sind weiter gewachsen; der Chip-Block wäre
  eine eigene Komponente.
- Prüfung im echten Studio (Browser, mit Backend): Screenreader, Zoom 200 %, dunkles Schema.
- `ablauf-prozess`/„Verwendet“ im Editor zählt ein UI-Modul unter den Werkzeugen der KI weiter als
  Werkzeug (aus §8, unverändert).

## 14 Zweites F0/A-Review behoben (21.11. nachts)

Ergebnis des zweiten, unabhängigen Reviews von F0 und A: **0 CRITICAL, 1 MAJOR, 1 MINOR, 3 NIT** —
alle behoben (erstes Review: 0 CRITICAL, 1 MAJOR, 9 MINOR, 4 NIT, §10 und §12). Schritt 0:
`/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot gesehen), dann der Fix.
Widget (`frontend/projects/ui`, `frontend/e2e`), Backend (`services/ablauf/zug.py`,
`scripts/fuehrung_aus_tour.py`) und Doku. Nicht committet. Die Dateien der parallelen Aufträge
(`treiber.py`, `werkzeuge.py`, `themenbaum.yaml`, `tool_defs_curation.py`, Studio) sind unberührt.
Ersetzt in §10 die Aussage, der Verlauf eines Gesprächswechsels sei ein Hintergrund-Zug, und
ergänzt „Kontext-Ping, Tour-Tick, Seiten-Ping merken vor und senden“: gesendet wird nur noch nach
einem Hintergrund-Zug, der nichts Neues öffnen konnte.

### Befund 1 (MAJOR, sicherheitsrelevant) — der Hintergrund-Zug kann selbst etwas Neues öffnen

- **Geprüft:** stimmt. Der Seiten-Ping ist ein Hintergrund-Zug; ein währenddessen gedrückter Chip
  ging nach seiner Antwort ab. Diese Antwort führt aber den Ablauf weiter
  (`services/ablauf/seite_zug.py:196-210`) — bis zu einer Schreib-Vorschau mit offener Freigabe
  (`WARTET_FREIGABE`) oder einer frisch geöffneten Frage. Ein alter Text-Chip „Ja, so ausführen“
  löste so die Freigabe für eine Vorschau ein, die die Person nie sah. Ebenso ein Tour-Tick, der
  die Tour weiterführt.
- **Fix (kleinste Stelle, kein neuer Weg):** zeigt ein Seiten-Ping (`SeitenPing.senden`) oder ein
  Tour-Tick (`TourController.sendTourTick`) eine Antwort, nimmt er „Hintergrund“ zurück —
  `setLoading(true)` ohne die Angabe, unmittelbar vor der Blase. Die Shell behandelt das wie jeden
  Beginn eines Zugs der Person (`_laden`): der vorgemerkte Chip verfällt samt seinem Eintrag in der
  Reihe, angesagt („Vormerkung aufgehoben“). „Gezeigt“ ist genau die Bedingung, unter der der
  Controller eine Blase anlegt (Ping: Inhalt; Tick: Inhalt oder Chips).
- **Bleibt:** nach einem STILLEN Ping oder Tick geht der Chip ab — und nach dem Kontext-Gruß
  (`ContextGreetingController`, der Ursprungsfall FS-2: die zweite Blase „Du bist gerade in …“
  kommt, dann wird der Chip der Begrüßung gesendet). Der Gruß öffnet nichts; ein sichtbarer Gruß
  lässt auf dem Server eine offene Freigabe fallen.
- **Kommentar berichtigt:** `onQuickReply` sagte „an jedem Zugwechsel steht ein Mensch, der die
  Antwort gesehen hat“ — das galt für Hintergrund-Züge nicht. Jetzt steht dort, wann gesendet wird
  und wann der Chip verfällt.
- **Tests rot → grün:** `chat-shell-turn.spec.ts` (Ping mit Vorschau, Tick mit Text, Tick nur mit
  Chips: nichts gesendet, Ansage, kein Eintrag in der Reihe; stiller Ping/Tick: gesendet;
  Kontext-Gruß MIT Antwort: gesendet), `seiten-ping.spec.ts` und `tour.controller.spec.ts`
  (`setLoading`-Folge `[true, true] → [true] → [false]`, vor der Blase; still:
  `[true, true] → [false]`). E2E `chip-waehrend-laden.spec.ts` (+2): der Ablauf wartet auf die
  Seite, Navigation, Ping aufgehalten, alter Chip gedrückt — Antwort mit Vorschau und
  Bestätigungs-Chip: nichts gesendet, „Vormerkung aufgehoben“, der nächste Zug ist der getippte;
  stiller Ping: der Chip geht ab.

### Befund 2 (MINOR) — nach einem Ausstieg startete die getippte Tour-Bitte nichts

- **Geprüft:** stimmt. Für eine Phrase, die der ersetzende Ablauf trägt, tritt die Tour zurück
  (`graph/nodes/tour.py`); der Vorlauf ließ aber den eben verlassenen Ablauf aus
  (`zug.text_ausloeser(…, ohne=abgelehnt)`, Marke für `AUSSTIEG_ZUEGE` = 3 Züge). Drei Züge lang
  ging „starte die Tour“ an den normalen Chat.
- **Entscheid (Auftrag):** die getippte Wendung des Ablaufs, der die Tour ersetzt
  (`ausloeser.ersetzt_tour`), startet ihn trotz Ausstiegs-Marke — ausdrücklich wie der Tour-Chip.
- **Fix:** in `zug.text_ausloeser` (der Helfer des Vorlaufs, einziger Aufrufer
  `preflight_ablauf.bestimmen`): ist der Treffer der eben verlassene Ablauf, gilt die Sperre nur,
  wenn er nicht der Tour-Ersatz ist. Jeder andere Ablauf behält die Regel; Modul-Antwort und
  Werkzeug der KI bleiben auch für den Tour-Ersatz gesperrt. Hängt am Merkmal (`tour_chip`,
  startbar), nicht an der Wendung.
- **Tests rot → grün:** `test_tw4_ausstieg.py` (+2: Tour-Ersatz startet, anderer Ablauf nicht; ohne
  `tour_chip` bzw. ohne Knopf gilt die Sperre), `test_preflight_node.py` (+2, der Vorlauf mit dem
  echten `text_ausloeser`), `test_fuehrung_graph_pg.py` (+1 durch den ganzen Zug, Tour AN: Chip →
  „Abbrechen“ → „Kannst du die Tour starten?“ → die Führung beginnt; der Knoten nach dem Vorlauf
  wirft im Test, damit ein Rückfall nicht still an ein LLM geht).
- **Studio-Hinweis `tour_chip`:** keine Änderung nötig — er nennt den Ausstieg nicht und stimmt
  weiter. `docs/ablaeufe.md`: „Ausstieg“ und `tour_chip` ergänzt.

### Befund 3 (NIT) — `wechseln` galt als Hintergrund

- **Fix:** `ShellLifecycle.wechseln` setzt das Laden als Zug der Person (`setLoading(true)`): der
  Verlauf, der kommt, ist per Definition ungesehen. Die Angabe „Hintergrund“ ist aus dem Kontext
  des Lebenszyklus entfernt (`LifecycleContext.setLoading: (v) => void`) — der Typ lässt sie dort
  nicht mehr zu. Chips sind während des Wechsels gesperrt statt vorgemerkt.
- **Tests:** `lifecycle.spec.ts` (kein „Hintergrund“ beim Wechsel), `chat-shell-turn.spec.ts`
  „F0-Review 3“ angepasst: ein Klick während des Verlaufs bleibt wirkungslos; der Klick im neuen
  Gespräch (stiller Seiten-Ping) geht mit der neuen Kennung ab.

### Befund 4 (NIT) — der zweite vorgemerkte Chip wurde nicht angesagt

- **Fix:** die Ansage nennt den Chip — „Zeig mir Mathe: Vorgemerkt – wird gesendet, sobald der Chat
  bereit ist. Erneut wählen hebt es auf.“ (Beschriftung des Chips, bei einer Aktions-Pille ihr
  Label; kein neuer Textschlüssel, de/en unverändert). Ersetzt ein zweiter Chip den vorgemerkten,
  wechselt der Text der Live-Region und wird vorgelesen. Die Beschreibung am Knopf bleibt ohne Namen.
- **Tests rot → grün:** `chat-shell-turn.spec.ts` (Ansage mit Namen; nach dem Ersetzen ein anderer
  Text).

### Befund 5 (NIT) — `basis_host` nahm fremde Zeichen im Host-Teil

- **Geprüft:** stimmt. `urlsplit` ließ `https://host\evil.de` (für Browser Host `host`),
  `https://host|x`, `https://host:` und Zeichen ohne Breite durch — der Wert stünde danach in jeder
  Adresse der erzeugten Führung.
- **Fix:** der Host-Teil muss `_HOST_TEIL` ganz treffen: ein Name aus Buchstaben, Ziffern, Punkt
  und Bindestrich oder eine IPv6-Adresse in eckigen Klammern, dazu höchstens ein Port aus Ziffern.
  ASCII-genau (`re.ASCII`: das Kelvin-Zeichen zählt nicht als `k`). Umlaut-Domains als Punycode.
  Ersetzt die Einzelprüfungen „Host vorhanden“ und „kein @“.
- **Tests rot → grün:** `test_fuehrung_wie_tour.py` (+15: 13 abgewiesene Werte, 2 angenommene —
  Punycode, IPv6 mit Port; rot 12).

### Offener Punkt aufgenommen (Auftrag 6)

`docs/offene-befunde-und-todo.md` §1, „Sicherheit — Schreib-Freigabe an die gezeigte Vorschau
binden“: eine Abnahme wird heute durch einen kurzen Zustimmungstext im Folgezug eingelöst, nicht
gebunden an die gezeigte Vorschau; ein Bestätigungs-Chip mit der Kennung der Vorschau schlösse die
ganze Klasse auf dem Server. Dazu: Wahl-Chips sind an Ablauf und Schritt gebunden, nicht an den
Lauf. **Empfohlen als nächstes kleines Sicherheitspaket.**

### Läufe

- Rot (vor dem Fix): `ng test ui` auf die vier Spec-Dateien 7 rot / 112 grün; E2E
  `chip-waehrend-laden.spec.ts` gegen das alte Bündel 1 rot / 5 grün (der alte Chip ging nach der
  Vorschau ab). Backend: `test_tw4_ausstieg.py` + `test_preflight_node.py` 2 rot / 74 grün;
  `test_fuehrung_wie_tour.py` 12 rot. Gegenproben (Fix kurz zurückgenommen): der Shell-Test zu
  Befund 1 und der Graph-Test zu Befund 2 je rot.
- Grün: `npx ng test ui --watch=false` 124 Dateien, 1619 Tests (vorher 1615);
  `npx ng test widget --watch=false` 4 Dateien, 98 Tests; eslint auf die geänderten Dateien ohne
  Befund; `npm run check:a11y` grün; E2E `chip-waehrend-laden` + `write-preview` + `fuehrung`
  12/12.
- Backend: `test_tour_node.py`, `test_fuehrung_graph_pg.py`, `test_ablauf_g2_fuehrung.py`,
  `test_preflight_node.py`, `test_fuehrung_wie_tour.py`, `test_ablauf_zug.py`,
  `test_tw4_ausstieg.py`, `test_tw4_seeds.py`: 365 bestanden; dazu `test_ablauf_ausloeser.py`,
  `test_querschnitt_ablaeufe.py`, `test_fuehrung_durchspiel.py`, `test_ablauf_seite_zug.py`,
  `test_ablauf_leiste.py`: 140 bestanden. `ruff check` auf die geänderten Dateien: sauber.
- **Bündel:** roh 698,97 kB von 700 kB (698 968 B; vorher 698 912 B), gzip 203,23 kB von 210 kB
  (vorher 203,21). Nichts nachgeladen — die Änderung kostete 56 B. Es bleiben 1,03 kB.
- Nicht gelaufen: die ganze Backend-Suite, die ganze E2E-Suite.

### Offen

- Der Tour-Tick ist im Browser-Test nicht eigens nachgestellt (Spec mit echtem Controller und
  echter Shell; E2E für Seiten-Ping und Kontext-Gruß).
- Nach einer gezeigten Antwort des Pings sind alte Text-Chips wieder wählbar — die Person hat die
  Antwort dann gesehen. Dass ein „Ja“ nur der gezeigten Vorschau gilt, sichert erst die Bindung auf
  dem Server (offener Punkt oben).
- Ein echter Screenreader (NVDA/VoiceOver) für die Ansage mit Chip-Namen steht aus.

## 15 H umgesetzt (21.11. nachts)

Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Backend, Seeds, ein
Sperrgrund im Studio (`views/agent-tools.ts` und Katalog, nicht `schema-form/*`), Doku. Nicht
committet, nichts bereitgestellt, kein Aufruf am echten MCP oder Repositorium (nur Attrappen). Das
MCP-Repository wurde nur gelesen (`src/tools/curation-delete-own.ts`). Sicherheitsrelevant und nicht
umkehrbar — **zweites, unabhängiges Review steht aus.**

### Entwurf, wie gebaut

- **Werkzeug** `wlo_delete_own_content` (MCP ab 1.6.0; `nodeIds` 1–10, zweistufig, beim MCP ein Plan
  mit `continuationToken`): im Katalog der Kuratier-Werkzeuge (`write_confirm.CURATION_TOOLS`,
  `PLAN_TOOLS`, Definition, Argumentmodell `OwnContentDeleteArgs`, Registry-Seed) — damit greifen
  Bestätigung, Plan, Cache-Sperre und die Wächter-Tests von selbst. Neu `write_confirm.NUR_IM_ABLAUF`:
  kein Zug der KI bekommt es (Agent-Schleife `agent_tools._mcp_werkzeuge`, Muster
  `response_tool_selection._nameable_tools`; ein KI-Schritt eines Ablaufs ohnehin nicht). In Abläufen
  ist es freigebbar; `wlo_delete_content`, `wlo_delete_collection(s)` bleiben gesperrt (R-E1).
- **Bindung** (`services/ablauf/gliederung_loeschen.py`, neu): löschbar sind nur Einträge des
  gespeicherten Teils `ablage` mit Rolle genau `struktur` **und** `rolle_bestaetigt`, `stand: stored`,
  `neu: true`, nicht in `frueher`, deren Kennung in keinem anderen Eintrag steht — wenn der MCP das
  Werkzeug führt, die Person persönlich angemeldet ist, die Marke `aufrufer` die dieses Zugs ist und
  `ablage.block_id` der Block ist, den **dieser Lauf** mit einer fertigen WLO-Ablage beantwortet hat.
  Dafür merkt `treiber.weiter` den Block als `lauf["wlo_upload_block"]` (an derselben Stelle wie
  `upload_zustimmung.bindet`); anders als `upload_block` wird er vom Flow-Start nicht verbraucht.
- **Ablauf** (`06-ablaeufe/themenbaum`, 44 Schritte): die vier `entwurf_*` und „So lassen“ führen zu
  `gliederung_wlo` (Dienst `gliederung_in_wlo`, liest nur, sagt den Satz mit den Dateinamen;
  `bei_fehler: ende` = keine Frage) → `gliederung_frage` („In WLO behalten“ → `ende`, „Aus WLO löschen
  (nicht rückgängig)“) → `gliederung_loeschen` (`werkzeug` mit `freigabe`, Paket S: Vorschau des MCP
  in der Box, „Freigeben“ löst mit dem `confirmToken` ein) → `gliederung_bericht` (je Datei ein Satz,
  de/en, die zehn Codes des Servers) → `ende`.
- **Wache zur Aufrufzeit, in drei Schichten:** (1) der Treiber legt nur vor, wenn die `nodeIds` des
  Schritts löschbare Knoten des Laufs sind (`beim_vorlegen`) — sonst `bei_fehler`, ohne Aufruf; (2)
  beim „Freigeben“ und bei „Plan fortsetzen“ prüft der Vorlauf die Bindung **neu** (Lauf wartet in
  diesem Gespräch auf genau diese Freigabe, Ablage und Anmeldung frisch gelesen:
  `knoten_der_abnahme`, eingehängt in `preflight` und `preflight_ablauf` über `mit_erlaubnis`); (3)
  der MCP-Client sendet `wlo_delete_own_content` nur, solange eine Erlaubnis für genau diese Knoten
  offen ist (`services/mcp/eigene_loeschung.py`, über `angebot.lokale_ablehnung` in
  `client._einzelaufruf` — dem einzigen Weg zum Server). Ohne Erlaubnis: Ablehnung, nichts gesendet —
  für jeden Aufrufer, auch künftige. *(Berichtigt im H-Review, Befund 4: `_einzelaufruf` war nicht
  der einzige Weg — vier Module rufen `transport.call_tool` direkt. Die Wache sitzt seitdem
  zusätzlich dort; siehe „H-Review behoben“.)*

### Bedrohungen in Kürze

| Bedrohung | Schutz |
|---|---|
| Die KI (Prompt-Injection, freier Zug) ruft das Löschen | steht in keinem Angebot; riefe sie es doch, lehnt der Client ohne Erlaubnis ab |
| Ein geänderter Ablauf (Studio) nennt andere Kennungen, Material oder „beides“ | Treiber und Vorlauf prüfen gegen die löschbaren Knoten des Laufs — nichts wird vorgelegt bzw. eingelöst |
| Direktstart am Löschschritt, neuer Lauf, Upload im freien Chat | kein `wlo_upload_block` am Lauf → nichts löschbar |
| Andere Person, abgemeldet zwischen Frage und „Freigeben“ | Aufrufer-Marke und Anmeldung zählen bei Vorschau **und** Einlösen |
| Der Teil `ablage` wird gefälscht | nur der Server schreibt ihn (`ablage_reserviert`, P3); gelesen wird der gespeicherte Teil |
| Die Zustimmung zum Upload gilt als Zustimmung zum Löschen | nein: eigene Frage **und** Freigabe-Box; die Abnahme trägt die Marke des Laufs und die Kennung der Vorlage |
| Die Vorschau stimmt beim „Freigeben“ nicht mehr | der Schlüssel des MCP hängt am Fingerabdruck der Änderung — er legt neu vor (neue Box); unsere Bindung wird beim Einlösen neu gerechnet |
| Etwas anderes als eine eigene, unbenutzte Datei | der MCP prüft je Knoten (eigen, persönlicher Bereich, unbenutzt, nicht öffentlich), in der Vorschau und direkt vor dem Löschen |

### Entscheide

- **Schrittgrenze 45 statt 40.** Warum 40: gesetzt in Paket A1 (2026-11-05) als runde Obergrenze;
  gefunden wurden nur Erwähnungen (Kommentar am Body-Limit „reichlich für 40 Schritte und 20
  Testfälle“ bei 2 MiB, Kommentare im Studio-Bild, `fuehrung_aus_tour.py`), keine technische
  Abhängigkeit: der Treiber rechnet je Zug höchstens 25 Schritte, die Simulation deckelt selbst, die
  Leiste hat ein Besuchsbudget (für 44 Schritte gemessen: 223 ms beim ersten Mal, danach je Fassung
  im Zwischenspeicher). Zusammenlegen ging nicht sauber — der Seed hat schon zweimal Schritte
  zusammengelegt, und Frage, Löschen und Bericht sind drei verschiedene Halte bzw. Rechnungen.
  Gebraucht werden vier Schritte, einer bleibt frei. Der Bestands-Test
  `test_null_oder_zu_viele_schritte` nahm fest 41 Schritte — er bestand mit 45 nur noch zufällig
  (ein anderer Befund nennt „Schritte“) und prüft jetzt `MAX_SCHRITTE + 1` und den Wortlaut der
  Meldung.
- **Mehr als 10 Gliederungsdateien: nicht anbieten** (statt teilen). Jede Freigabe soll das Ganze
  zeigen; mehrere Boxen nacheinander wären ein eigener Ablauf. Dann bleibt es wie vor H.
- **`rolle_bestaetigt` ist Pflicht** (strenger als der Auftrag): eine Rolle, die nur das Widget
  erbeten hat, genügt nicht zum Löschen.
- **Der gemerkte Block bleibt** bei einer späteren Antwort ohne WLO (etwa „Dokument hier im Chat lesen
  lassen“ nach einem Fehlschlag): die Datei des früheren Uploads liegt ja weiter in WLO — genau dann
  ist die Frage nützlich. Ein angehaltener Upload bindet nicht (wie bei der Zustimmung).
- **Ein Dienst darf selbst etwas sagen** (`werkzeuge.SAGT`, Feld `text`): Ein- und Mehrzahl und eine
  Liste von Dateien trägt ein Platzhalter nicht (200 Zeichen, eine Zeile). Der Text gilt nicht als
  fest (Dateinamen der Person, entschärft wie Platzhalter).
- **Vorschau ohne Schlüssel** (nichts löschbar): `Vorlage.ergebnis` trägt den strukturierten Teil, der
  Treiber nimmt ihn nur für dieses Werkzeug in den Teil (`unveraendert` + `items`) — so nennt der
  Bericht den Grund je Datei, obwohl keine Box kam. Andere Werkzeuge: unverändert.
- **Prüfung:** für `wlo_delete_own_content` genügt ein Ersatzweg statt der Voraussetzung `anmeldung`
  (wie beim Auftrag; der Ablauf startet anonym), und der Direktstart bleibt, wenn direkt davor eine
  echte Rückfrage steht (`_gebunden_gefragt`). Beides gilt **nur** für Werkzeuge aus `NUR_IM_ABLAUF` —
  FS-5 und TB-E3 gelten für jedes andere schreibende Werkzeug weiter.
- **`gliederung_in_wlo` ist kein reiner Dienst** (`DIENST_MCP`): ist das Löschwerkzeug in einem Zug
  gesperrt, fragt der Ablauf nicht; die Simulation nimmt das Ergebnis des Testfalls.
- **Selbsttests:** der Seed bleibt bei 20 (Grenze); die neuen Wege (behalten, löschen bis zur Box,
  Freigabe, Nein) laufen als Simulation in `tests/test_h_gliederung_loeschen.py`.
- **Studio:** Sperrgrund `workflow_only` in der Werkzeugübersicht (de/en).

### Tests rot → grün

- Neu `tests/test_h_gliederung_loeschen.py` (81 Tests). Rot zuerst: 45 rot, 10 Fehler, 26 grün — die
  grünen waren Negativfälle („keine Frage“, „nichts vorgelegt“), die Satz-Tests (danach verschärft:
  ein fehlender Schlüssel fällt jetzt auf) und „die KI bekommt es nie“ (das Werkzeug stand noch nicht
  im Katalog). Gegenprobe: mit dem Werkzeug im Katalog, aber ohne den Filter, war dieser Test rot.
- Angepasste Bestands-Tests (neues Verhalten, nichts abgeschwächt): `test_p4_themenbaum_erschliessen`
  und `test_tg6_nachpruefung` (der Weg endet über `gliederung_wlo`), 16 Wege der Seed-Selbsttests,
  `test_ablauf_pruefung` (Grenze `MAX_SCHRITTE + 1`, genauer Wortlaut). Fünf Wächter des Katalogs
  verlangten, dass die KI jedes Katalog-Werkzeug bekommt bzw. ein Muster es nennt — sie nehmen
  `NUR_IM_ABLAUF` jetzt ausdrücklich aus und prüfen, dass es fehlt: `test_agent_tool_overview`,
  `test_mcp_sammlungspflege`, `test_pattern_tool_naht` (zwei), `test_untrusted_text` (Einordnung
  an der Vertrauensgrenze: Vorschau in der Box, kein Modell liest sie). Erster breiter Lauf: diese
  5 rot, 4475 grün.
- Gegenprobe der Wachen (Code kurz verändert, danach wiederhergestellt und verglichen): ohne die
  Wache am MCP-Client 4 Tests rot, mit „deckt immer“ 9 rot.
- Eine Falle in den eigenen Zug-Tests: der Client merkt geprägte Schlüssel je Zug
  (`reset_prepared_writes`); ohne den Zugbeginn im Test fand die zweite Vorschau den leeren Eintrag
  des vorigen Tests. Im Betrieb setzt `setup` das je Zug zurück.
- Läufe: `tests/test_h_gliederung_loeschen.py` 81 bestanden; die Auswahl des Auftrags
  (`themenbaum|tg6|u6|k5|seed|pruefung|werkzeug|freigabe|paket_s|p3_|p4_|write_confirm|tool_defs|agent_loop|openapi|area_schema`)
  mit der neuen Datei: 1162 bestanden (51 Dateien); breiter (200 Dateien: dazu alle `test_ablauf*`, `test_mcp_*`,
  Kuration, i18n, Vorlauf, Upload, Simulation, Werkzeugschleifen): 4480 bestanden. `ruff check src tests`
  sauber; `export_area_schemas.py --check` und `export_openapi.py --check` unverändert (kein Modell
  eines Bereichs oder Endpunkts geändert). Studio: `ng test studio --include
  "**/views/agent-tools.spec.ts"` 16 bestanden (Spec und Text zusammen geschrieben, nicht rot
  gesehen). Nicht gelaufen: die ganze Suite, ein Lauf gegen einen echten MCP.

### Offen

- **Zweites, unabhängiges Review** (Sicherheitsregel) und eine **Live-Probe** auf Staging mit MCP
  ≥ 1.6.0 und einer eigenen Wegwerf-Datei. Die Form der Antwort (`items`, `complete`, Vorschau ohne
  Schlüssel) ist aus dem MCP-Quelltext gelesen, nicht gemessen.
- Die Leiste zählt die zwei möglichen Halte am Ende mit: am Entwurf steht etwa „Schritt 8 von 10“,
  und ohne Gliederungsdatei endet der Lauf danach (vorher „8 von 8“).
- Lehnt der Client lokal ab (Bindung fehlt beim „Freigeben“), sieht die Person „abgelehnt“ mit dem
  deutschen Grund, auf Englisch nur „abgelehnt“ — der Lauf nimmt `bei_fehler`. Ein eigener Satz
  (de/en) bräuchte einen eigenen Fehlercode in `angebot.lokale_ablehnung`.
- „Plan fortsetzen“ für dieses Werkzeug ist verdrahtet und über die Bindung geschützt, aber nicht mit
  einer Antwort `complete: false` durchgespielt (bei höchstens 10 Knoten unwahrscheinlich).
- Die Frage steht nur in „Themenbaum erstellen“; ein Upload im freien Chat fragt nicht (dort gibt es
  keinen Lauf, an den sich binden ließe).
- Registry-Seed und Werksfassung des Ablaufs ändern sich → Werksabgleich beim Deploy
  (`offene-befunde-und-todo.md` §4).

## 16 Drittes Review: Warteschlange vereinfacht (21.11. nachts)

Ergebnis des dritten, unabhängigen Reviews von F0/A (Widget): **0 CRITICAL, 1 MAJOR, 3 MINOR, 1 NIT**
(erstes Review §10/§12, zweites §14). Drei Runden fanden je einen übrig gebliebenen Weg, auf dem ein
vorgemerkter Chip etwas beantwortete, das die Person nie sah — zuletzt das Rennen um ein Bild: die
Antwort eines Pings steht gerade erst da, das Laden ist zu Ende, und der Klick, der schon unterwegs
war, landet auf „Ja, so ausführen“. **Entscheid:** nicht noch einen Weg flicken, sondern die Regel
verkleinern. Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Tests zuerst (rot
gesehen), dann die Änderung. Nur `frontend/projects/ui` und `frontend/e2e`. Nicht committet.
Ersetzt in §7 (FS-2), §10 und §14 alle Aussagen zu „Hintergrund-Zügen“: es gibt den Begriff im Widget
nicht mehr.

### Die Regel (A–E)

- **A — vorgemerkt wird nur hinter dem Kontext-Gruß.** Ein Chip-Klick wartet ausschließlich,
  während `ContextGreetingController.sendContextPing` lädt (auch der Neugruß nach einem
  Sprachwechsel) — der nachgestellte Fall FS-2. Der Server beantwortet diesen Zug ohne LLM; er
  öffnet weder Freigabe noch Frage und führt keinen Ablauf weiter. Gesendet wird der Chip nur, wenn
  der Ping **gelungen** ist. Bei Fehler (HTTP 500), Frist oder unbekanntem Ausgang verfällt er —
  angesagt („Vormerkung aufgehoben“).
- **B — Seiten-Ping und Tour-Tick sind Züge wie die der Person**, von Anfang an: die Standard-Chips
  tragen `aria-disabled`, ein Klick bleibt wirkungslos und wird nicht nachgeholt. Der Sonderfall
  „kurz vor dem Zeigen der Antwort umschalten“ (§14, Befund 1) ist entfernt. Die Angabe am Laden
  gibt es nur noch im Kontext des Grußes: `TourContext.setLoading` und der neue Typ
  `SeitenPingContext` nehmen ein Argument, ein zweites ist ein Übersetzungsfehler (in den Specs mit
  `@ts-expect-error` festgehalten); der Tour-Kontext reicht es auch zur Laufzeit nicht durch.
- **C — Schonfrist nach jeder ungefragten Antwort.** Erscheint eine Antwort, um die niemand bat,
  bleiben die Standard-Chips noch `CHIP_FRIST_MS` (600 ms) gesperrt — sichtbar (`aria-disabled`),
  nicht still. Gefunden und angeschlossen: Kontext-Gruß, Seiten-Ping, Tour-Tick und das automatische
  Abholen eines Auftrags (`auftragAbholen`, Merkmal `fragenOffen`). Die Controller melden es über
  `ungefragt()` unmittelbar vor der Blase.
- **D — bleibt:** ein zweiter Klick hebt die Vormerkung auf (ein Doppelklick nicht — dieselbe Frist);
  sie verfällt mit dem Gespräch und sobald ein Zug der Person beginnt; der Anmelde-Chip wartet nie;
  Lotsen-Chips (`__guide__`, `__fuehrung__`) navigieren sofort; Ansagen der Live-Region; die
  Darstellung „gesperrt“.
- **E —** der Kommentar an `ChatShellComponent.onQuickReply` nennt die Regel wörtlich.

### Umsetzung — und warum so

- **Eine Stelle sendet den Chip.** Bisher stand der vorgemerkte Chip als Eintrag in der Reihe der
  wartenden Aufträge (`_wartendeAuftraege`) und ging mit jedem Ladeende ab, das ihn erreichte —
  daher die Wege der drei Reviews. Jetzt steht er nur noch in `vorgemerkterChip`; gesendet wird er in
  `_laden(false, true)`, dem gelungenen Ende des Grußes, und nirgends sonst. Jeder andere Wechsel
  des Ladens lässt ihn fallen (im Zweifel zu). Wartet schon ein anderer Auftrag (Gastseite, „Stand
  prüfen“), hat der den Vortritt, und der Chip verfällt — wie bisher (§10 „Offen“).
- **Uhr statt Bild-Marke** (Auftrag: die einfachere, robuste Variante). Eine Marke „seit dem letzten
  Bild kam eine Blase“ schützte nur den einen Frame; wer den Finger schon bewegt, braucht länger als
  16 ms, und in einem verdeckten Tab feuert `requestAnimationFrame` gar nicht. Die Uhr ist ein
  Signal (`_schonfrist`, die laufende Uhr selbst) und mit falschen Uhren prüfbar.
- **Sichtbar gesperrt statt still verschluckt.** In der Schonfrist gilt `chipsGesperrt` — dieselbe
  Darstellung wie in jedem Zug. Nebeneffekt: Playwright wartet von selbst, bis ein Chip wieder
  wählbar ist; kein anderer Browser-Test musste angepasst werden.
- **Die Tore gelten Klicks der Person.** Der vorgemerkte Chip und der Direktstart
  (`ui.direkt_start`, das Widget drückt selbst) gehen an `onQuickReply` vorbei direkt in die Weiche
  (`routeQuickReply`) — sonst verschluckte die Schonfrist nach der Antwort des Grußes genau den
  Chip, der vorher gewählt wurde (Gegenprobe rot).
- **Kein Sonderfall „leere Kennung“ mehr:** jedes Setzen der Gesprächs-Kennung lässt den Chip
  fallen; geht das Widget, ebenso (`ngOnDestroy`).
- Texte de/en unverändert (keine neuen Schlüssel); `CHIP_DOPPELKLICK_MS` (700) heißt jetzt
  `CHIP_FRIST_MS` (600) und dient beiden Fristen.

### Umkehr in den Tests (das ist der Fix)

Diese Aussagen aus §10 und §14 gelten nicht mehr und sind in den Specs umgedreht:

- `chat-shell-turn.spec.ts`: „ein Chip während eines STILLEN Tour-Ticks oder Seiten-Pings wird
  vorgemerkt und geht danach ab“ und „zeigt der Seiten-Ping oder der Tour-Tick eine Antwort, verfällt
  der vorgemerkte Chip“ → **„während Seiten-Ping oder Tour-Tick sind die Chips gesperrt — ein Klick
  wird nie gesendet“** (sieben Fälle: still, mit Antwort, nur Chips, HTTP 500). Der Test zum
  Gesprächswechsel merkt im neuen Gespräch hinter dem Kontext-Gruß vor, nicht mehr hinter dem
  Seiten-Ping.
- `seiten-ping.spec.ts`, `tour.controller.spec.ts`: die `setLoading`-Folge ist `[true] → [false]`
  (vorher `[true, true] → [true] → [false]` bzw. `[true, true] → [false]`).
- `shell-contexts.spec.ts`: „Hintergrund reichen nur Tour und Pings durch“ → „die Angabe reicht NUR
  der Kontext-Gruß durch“.
- E2E `chip-waehrend-laden.spec.ts`: „bleibt der Seiten-Ping still, geht der davor gedrückte Chip
  danach ab“ und „zeigt der Seiten-Ping eine Vorschau, verfällt der davor gedrückte Chip“ → der Chip
  ist während des Pings gesperrt und geht in keinem Fall ab.

### Tests rot → grün

- **Neu (Specs):** Gruß gelungen → einmal gesendet (bleibt); Gruß gescheitert → nichts gesendet,
  Ansage; der Chip steht nicht in der Reihe der Aufträge; Widget weg → nichts gesendet; Schonfrist
  mit falschen Uhren (599 ms gesperrt, 600 ms frei) für Seiten-Ping, Tour-Tick, Kontext-Gruß und
  Abholen; still keine Schonfrist; in der Schonfrist wartet auch hinter dem Gruß nichts; der
  Direktstart geht trotz Schonfrist; die Controller melden „gelungen“ und „ungefragt“; die Typen
  verbieten die Angabe.
- **Neu (E2E, gebautes Bündel):** Kontext-Ping scheitert mit HTTP 500 → „Vormerkung aufgehoben“,
  der nächste Zug ist der getippte; Chip während des Seiten-Pings (Vorschau / still / HTTP 500) und
  während des Tour-Ticks (nächste Station / still / HTTP 500): `aria-disabled`, Tastatur und Maus
  wirkungslos, nichts geht ab; ein Klick **im Augenblick des Erscheinens** der Ping-Antwort (im
  Browser per `MutationObserver`, ohne Rundlauf zum Test) trifft den alten und den neuen Chip — nichts
  geht ab, danach ist der Chip wählbar. Der Tour-Tick war bisher im Browser nicht nachgestellt (§14
  „Offen“). Die beiden FS-2-Tests (Tour-Chip und gewöhnlicher Chip hinter dem Gruß) bleiben grün.
- **Rot (vor der Änderung, nur mit dem Typ-Gerüst):** `ng test ui` auf die sechs Spec-Dateien 14 rot
  / 135 grün; der Strukturtest (Chip nicht in der Reihe) danach 1 rot / 52 grün; E2E gegen das alte
  Bündel 8 rot / 4 grün. Gegenprobe (Vorbei-Weg an `onQuickReply` kurz zurückgenommen): 2 rot.
- **Grün:** `npx ng test ui --watch=false` 124 Dateien, 1634 Tests (vorher 1619);
  `npx ng test widget --watch=false` 4 Dateien, 98 Tests; eslint auf die geänderten Dateien ohne
  Befund; `npm run check:a11y` grün; E2E `chip-waehrend-laden` + `write-preview` + `fuehrung` 18/18;
  die ganze E2E-Suite mit 3 Arbeitern 146/146; `chip-waehrend-laden` fünfmal hintereinander 60/60.
- **Bündel:** roh 698 975 B von 700 000 (vorher 698 968: **+7 B**), gzip 203 213 B von 210 000
  (vorher 203 231: −18 B). Die erste, gerade Umsetzung lag bei 699 386 B (+418); die Vereinfachung
  der Warteschlange (kein Eintrag in der Reihe, eine Uhr als Signal, geteilter Kontext) holte 411 B
  zurück. Unter dem Strich kostet Regel C, was A und B einsparen — der Rohwert ist nicht gesunken.
  Es bleiben 1 025 B; die Grenze ist nicht angefasst.

### Offen

- **Die Bindung auf dem Server** bleibt der eigentliche Schluss der Klasse: ein Bestätigungs-Chip
  mit der Kennung der gezeigten Vorschau (`docs/offene-befunde-und-todo.md` §1, „Schreib-Freigabe an
  die gezeigte Vorschau binden“) — eigenes Paket. Das Widget verhindert nur, dass ein Klick etwas
  Ungesehenes trifft.
- Keine Schonfrist nach Antworten, um die die Person bat (getippter Zug, Karten-Aktion, Tour-Start)
  und nach Sätzen, die das Widget selbst schreibt (Anmeldung, Ergebnis einer vorbereiteten Änderung
  — sie öffnen nichts). ~~Auch nicht nach Aufträgen der Gastseite und nach „Stand prüfen“ der
  Wiederkehr.~~ Seit dem S1-Review (§21, Befund 7) gilt sie dort und nach der Antwort auf den
  Direktstart; die Uhr zählt ab dem nächsten Bild (Befund 9).
- Die Beschreibung des gesperrten Chips („Erst wieder wählbar, wenn die Antwort da ist“) steht auch
  in den 600 ms der Schonfrist da, in denen die Antwort schon da ist — bewusst kein zweiter Text.
- `lifecycle.spec.ts` zählt weiter unter dem Namen `hintergrund`, dass der Lebenszyklus kein zweites
  Argument mitgibt (der Typ lässt es nicht zu) — nicht umbenannt.
- Ein echter Screenreader (NVDA/VoiceOver) steht weiter aus.

## 17 Studio-Review behoben und Bedienbarkeit (21.11. nachts)

Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`. Review der Studio-Pakete B, C, D, E:
**0 CRITICAL, 1 MAJOR, 14 MINOR, 7 NIT** — alle behoben, dazu fünf Punkte zur Bedienbarkeit (U1–U5:
wer einen Ablauf zum ersten Mal öffnet, soll ihn lesen können). Tests zuerst; Studio
(`frontend/projects/studio/src/app`) und `backend/src/boerdi/api/config_choices.py` (Befund 9). Keine
neue Abhängigkeit, kein Commit. Unberührt: `treiber.py`, `werkzeuge.py`, `pruefung.py`, Seeds,
Widget (andere Pakete).

### Befunde

1. **(MAJOR) „Neu“ bei aktiver Suche** (`object-list.component.ts`): `addMitArt` hob die Suche auf,
   bevor `anlegen` die Stelle las — ohne eigene Wahl war dann wieder Eintrag 0 offen, und der neue
   Schritt stand hinter ihm statt hinter dem sichtbaren: eine stille Änderung des Ablaufs. Die Stelle
   wird jetzt vor dem Aufheben gelesen und mitgegeben.
2. **Sprach-Map schrieb `{}` und `fr: ''`** (`sprach-map.ts`, `.component.ts`): geht mit dem Leeren
   der letzte Schlüssel, geht die Map selbst aus dem Dokument (`leerenZiel`) — `{}` statt „nicht
   gesetzt“ änderte die Fassung, wartende Läufe endeten. Stehen bleibt nur eine Pflicht-Map, eine mit
   sprechender Vorgabe und eine, die Element einer Liste ist. „Weitere Sprache“ legt nur die Zeile an
   (im Zustand der Komponente, je Pfad); gespeichert wird erst ein Text, geleert geht der Schlüssel
   wieder, die Zeile bleibt bis „Entfernen“.
3. **Katalog „nicht geladen“ ≠ „geladen und leer“** (`katalog-auswahl.ts`, `ChoicesApi.geladen`):
   `festArt` kennt `leer`. Eine gesperrte Auswahl (nicht gesperrt, solange noch ein Wert zu leeren
   ist) und ein Satz, Teil der Beschreibung des Felds: `katalog.leer.<katalog>` („Kein Flow
   freigegeben — unter Abläufe › Kestra-Flows freigeben.“), sonst `katalog.leer`. Wächter: jeder
   geschlossene Katalog der Schemas hat seinen Satz in beiden Sprachen. Chips ebenso.
4. **Feste Pixelhöhen bei `rem`-Schrift** (SC 1.4.4; `ablauf-bild.ts`): `masse(faktor)` rechnet alle
   Längen aus der Grundschrift (`schriftFaktor`, einmal gelesen beim Anlegen des Bilds); die
   Komponente zeichnet mit den Maßen des Bilds, im SCSS steht keine Höhe in Pixeln mehr.
5. **Sackgassen unsichtbar** (`ablauf-wege.ts`): `SchrittZiele.endet` (`keine-regel`, `ohne-ende`) —
   im Kasten eine Zeile, kein Knopf, mit Halt-Zeichen und doppeltem Rand („endet hier, wenn keine
   Regel greift“, „endet ohne Ende-Schritt“), und im Namen des Kastens.
6. **`ui_*` unter den Werkzeugen der KI** (`ablauf-verwendet.ts`): was ein Modul ist, sagt der
   geladene Katalog `ablauf_module`, ohne ihn die Vorsilbe `ui_`. Das Modul steht einmal da, mit
   allen Schritten und seinem Titel; auch die Chips der KI-Werkzeuge zeigen den Titel.
7. **Freiwillige Blöcke aufgeklappt mit Pflichtmarken** (`schema-field`): ein nicht gesetzter
   `X | None`-Block zeigt seinen Stand („optional – nichts eingetragen“, dieselbe Regel wie am Kopf
   eines Abschnitts) und „Anlegen“; „Entfernen“ nimmt ihn wieder heraus, der Fokus folgt. *Entscheid:*
   ein Block mit `x-nur-bei` (der KI-Abschnitt eines KI-Schritts) heißt nur „nichts eingetragen“ —
   das Schema erlaubt sein Fehlen, die Prüfung oft nicht. „Anlegen“ schreibt `{}`.
8. **Vermutung und Gedächtnis der Sprach-Maps** (`sprach-map.ts`, `sammlung-anzeige.ts`): entfernt —
   es entscheidet nur `x-sprachen`. Wächter über alle Bereichs-Schemas: spricht der Hilfetext einer
   Text-Map von Sprachen, ist sie ausgezeichnet.
9. **Deutsche Beschriftungen im Katalog** (`config_choices.py`): die Kataloge eines Ablaufs tragen
   zusätzlich `art` (`dienst`/`lesend`/`schreibend`/`modul`/`flow`), `schreibt`, `titel` je Sprache
   (`Choice` als `TypedDict`). `value`/`label`/`area` bleiben an jedem Eintrag — rückwärts
   verträglich. OpenAPI neu erzeugt (nur das Schema `Choice`). Das Studio setzt die Beschriftung je
   Sprache (`katalog-label.ts`) und gruppiert die Werkzeuge mit `<optgroup>`; mit nur einer Art
   bleibt die Auswahl flach.
10. **Sprung nur über das Bild**: „Übersicht überspringen“ steht vor „Verwendet“. Nutzen mehr als
    fünf Schritte einen Eintrag, stehen ihre Knöpfe hinter einem Aufklapper.
11. **Sätze der Übersicht nur im Tooltip ganz**: am gewählten Eintrag und an dem mit dem Fokus fällt
    die Grenze von zwei Zeilen.
12. **Neuberechnung je Tastendruck**: Schrittfolge und „Verwendet“ mit einem Vergleich nach Inhalt
    (`equal`), das Bild mit EINER vorgerechneten Sicht je Kasten (`sicht`) statt `name(k)` und
    `zielName(z)` aus der Vorlage.
13. **Verschieben ändert Wege still** (`ablauf-durchfall.ts`): die Schrittfolge vor und nach jeder
    Änderung der Reihenfolge (verschieben, anlegen, kopieren, löschen) wird verglichen; geänderte
    Wege stehen sichtbar und als Statusmeldung da („‹a› führt jetzt zu ‹b›“). Der erste Kasten heißt
    „Start“.
14. **`check-a11y-structure.mjs`**: prüft `views/` und `schema-form/`, `.html` und Komponenten mit
    Inline-Vorlage (Kommentare ausgeblendet). 289 Vorlagen, 201 `<th>`, kein Verstoß.
    Regressionstests für 1, 2, 3 und das Verschieben bei aktiver Suche.
15. **Wartbarkeit**: `chip-liste.component.ts` und `map-tabelle.component.ts` aus der Vorlage des
    Felds gelöst (473 → 397 Zeilen); das SCSS je Komponente (`ablauf-bild`, `-uebersicht`,
    `-verwendet`, gemeinsam `_ablauf-marke.scss`); `list-ops.ts` rein.
16.–22. **(NIT)** nach dem ersten `sonst` endet die Regelliste (wie `_waehle`); „+n“ verbirgt nie den
    Fehlerweg; `ablaufBild.nurGrafik` gelöscht; „Neu“ schaltet die Art-Wahl, ein anderer Eintrag
    schließt sie, `aria-labelledby`; Verschieben hebt die Suche auf und sagt es; `istObjekt`/`text`
    in `roh.ts`; ein Begriff „Repository“ in den Texten des Studios, die Legende erklärt „✎“ und „⚠“.

### Bedienbarkeit

- **U1/U2 — der Kasten spricht in dem, was die Person sieht:** oben die ersten Wörter des Texts
  (ohne Text: was am Schritt hängt, sonst die Kennung), darunter klein Art und Kennung. Je Ziel eine
  Zeile mit dem, was dorthin führt („Ja → grundlage“, „Teil ablage da → …“, „sonst → …“). „Start“ am
  ersten Kasten, doppelter Rand am Ende. *Nach der Sichtprüfung:* am geraden Weg steht immer, welche
  Wahl ihn geht (sonst sah man nur, wohin „Nein“ führt); die Marke vor dem Anhang nur, wo sie etwas
  anderes zeigt als das Zeichen der Art.
- **U3 — Auftragsschritt:** ist der Flow als schreibend freigegeben und fehlt `repo_schreibt`, steht
  es am Schalter, mit „Vermerk setzen“ (`flow-vermerk.ts`). Die Auswahl „Zustimmung“ trägt kurze
  Namen, die Erklärung der gewählten steht darunter (`.dazu.<wert>`). Umgebungsvariablen und der Weg
  über den MCP stehen hinter „Technischer Hinweis“ (`.technik`); Wächter: kein Hilfetext eines
  Ablauf-Felds nennt eine Umgebungsvariable.
- **U4 — Verweise in Worten:** unter jeder Zeile der Argumente, die aus dem Vorgang liest, steht der
  Satz („Aus Teil ablage: Liste inhalte, nur stand = stored, Feld node_id“); auch über der JSON-Box,
  wenn der ganze Wert ein Verweis ist.
- **U5 — Docstrings als Hilfetext:** ein Docstring ist nie ein Hilfetext (`feld-hinweis.ts`,
  `schema-to-fields.ts` reicht nur die Beschreibung der Eigenschaft durch). Die Elemente der Listen
  eines Ablaufs haben eigene Texte (`modell.<Modell>.hint`); Wächter: kein gezeigter Hilfetext
  beginnt mit einem Plan- oder Paket-Kürzel.

### Geprüft und anders entschieden

- **Befund 21, `MIT_BEI_FEHLER` aus `x-nur-bei` ableiten:** `schrittFolge` ist rein und kennt kein
  Schema; es durch vier Aufrufer zu reichen wäre der größere Umbau. Die Konstante bleibt, ein
  Wächter hält sie an `x-nur-bei` der Fixture (jede Art gegen das Schema).
- **U5 gilt für alle Bereiche**, nicht nur für Abläufe: ein Docstring war auch dort nie für die
  Redaktion geschrieben (12 von 25 beginnen mit einem Paket-Kürzel). Eigene Modell-Texte gibt es
  vorerst nur für Abläufe.

### Tests rot → grün

- Rot gesehen: Sprach-Map 2, Objektliste 7, Bild/Übersicht/„Verwendet“ 15, freiwilliger Block 5,
  Wächter der Modell-Texte 1; Backend 3 (`KeyError: 'art'`). Für die reinen Module (Folge, Wege,
  Maße, „Verwendet“, Katalog, Listen-Operationen, Durchfall), für Befund 3/9 im Studio, Befund 11
  und U3/U4 standen die Tests vor dem Code, sind aber nicht einzeln rot gelaufen.
- Angepasste Bestands-Tests (neues Verhalten, nichts abgeschwächt): `ablauf-wege.spec.ts`
  (`zielPlan`: je Ziel eine Zeile), `ablauf-bild*.spec.ts` (Namen mit „Start“, Ziele mit Weg,
  Beschriftung am geraden Weg), `sprach-map*.spec.ts`, `fields-ablaeufe.spec.ts` und `fields.spec.ts`
  (die Angaben stehen im technischen Hinweis), `en.spec.ts` (zwei gleiche Wörter),
  `master-skill.component.spec.ts` („Repository“).
- Grün: `npx ng test studio --watch=false` **203 Dateien, 2454 Tests**; `npm run lint`,
  `check:tokens`, `check:a11y`, `check:contrast`, `check:radii`, `build:studio` ohne Befund.
  Backend: `tests/test_config_choices.py`, `tests/test_c_auswahl_im_ablauf.py`,
  `tests/test_openapi_contract.py` 38 bestanden; `export_openapi.py --check` unverändert; `ruff`
  sauber.
- Sichtprüfung ohne Backend (gebauter Stand in Chromium, Anfragen als Attrappe): Grundansicht,
  gewählter Schritt, Auftrags-, Nachrichten- und KI-Schritt, Auftrag ohne Vermerk und ohne
  freigegebenen Flow, das Bild bei 20 px Grundschrift (kein Kasten läuft über), Liste der Abläufe.

### Offen

- Prüfung im echten Studio (Browser, mit Backend): Screenreader, Zoom 200 %, dunkles Schema.
- `schema-field.component.ts` (506 Zeilen) und `object-list.component.ts` (354) sind trotz der
  herausgelösten Teile gewachsen (Befund 7, Befund 13).
- `feld.KestraFlowsSettings.an.hint` nennt weiter `B_API_JOBS_FLOWS` (anderer Bereich, nicht Teil
  dieses Auftrags); eigene Modell-Texte für die Listen der übrigen Bereiche.
- Die Maße des Bilds folgen der Grundschrift beim Anlegen — wer sie umstellt, lädt neu.
- Backend: `tests/test_mcp_sammlungspflege.py::test_angeboten_wird_nur_was_der_server_fuehrt` ist rot
  (`wlo_delete_own_content`) — nicht aus diesem Paket.

## 18 F/G-Review behoben (21.11. nachts)

Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Nicht committet.
Review der Pakete F und G: **0 CRITICAL, 0 MAJOR, 5 MINOR, 7 NIT.** Alle zwölf sind bearbeitet;
F10 ist auf der Studio-Seite ein anderer Auftrag, der Server zählte schon richtig (Test dazu).
Nicht angefasst: `services/write_approval.py`, `turn_persist.py`, `services/ablauf/freigabe_zug.py`,
die Formular-Komponenten unter `schema-form/` und das Widget.

### G — Kestra-Freigabe

- **G1 (MINOR, Freigabe-Invariante) — der Start erzwingt den Vermerk.** Ob ein Auftrag über den
  MCP mit Freigabe-Box oder den Direktweg ging, hing zur Laufzeit allein an `repo_schreibt` am
  Schritt. Jetzt fragt `treiber._starter_fuer` die wirksame Menge (`client.schreibende_flows`):
  ein schreibender Flow an einem Schritt ohne den Vermerk startet nicht.
  - Der Schritt scheitert wie jeder andere: Satz im Chat (`action.ablauf.auftragOhneVermerk`,
    de/en), Warnung im Log mit Ablauf und Schritt, dann `bei_fehler` bzw. Ende mit Fehler.
  - Gilt an beiden Stellen, die starten: erster Start und nächster Teilauftrag (`aufteilen`).
    Der Weg über die Freigabe-Box (`weiter_nach_freigabe`, Zustimmung durch den Upload) ist nur
    mit dem Vermerk erreichbar.
  - Auch im Testlauf des Studios (`simulation`): er zeigt, was die Laufzeit täte.
- **G1, zweiter Teil — nicht gebaut, dokumentiert:** die Prüfung eines Satzes Bereiche
  (`pruefe_bereiche`) rechnet die beiden Kestra-Wächter weiter nicht gegen Satz und Bestand
  zusammen. Der Satz kann Abläufe ersetzen, ergänzen oder im Modus „exakt“ entfernen, und die
  Prüfung kennt den Modus nicht — einfach wäre das nicht. Der Rückhalt beim Start deckt die Lücke
  geschlossen ab (`docs/ablaeufe.md`, „Beim Start erzwungen“).
- **G2 (MINOR) — kennzeichnen ohne Studio-Liste.** Die Regel „nur ein freigegebener Flow“ ist vom
  Modell in den Wächter gezogen (`config_guards._assert_kennzeichnung_ist_freigegeben`):
  freigegeben heißt in `flows`, bei leerer Liste in `B_API_JOBS_FLOWS`, ohne sie in der
  Werksvorgabe. Das Modell prüft nur noch die Form. Die Regel hängt nur am Dokument und an der
  Umgebung und gilt deshalb auch für einen Satz Bereiche.
- **G3 (MINOR) — Wortlaut.** `docs/mcp-rueckmeldung-2026-11-20-flows-freigabe.md` §4 sagt jetzt:
  ein als schreibend gekennzeichneter Flow, beim Speichern geprüft und beim Start erzwungen; die
  Kennzeichnung ist eine Angabe der Redaktion; ein nicht gekennzeichneter schreibender Flow
  startete ohne Box. Der Hinweis am Feld (de/en) sagt dasselbe in einem Satz.
- **G4 (NIT) — am Feld, in der Sprache.** Die Abweisung ist ein Einwand in der Form der
  Modellfehler (422, `loc: kestra.schreibende_flows`, `area`), der Satz kommt aus dem Katalog
  der Meldungen (`kestra.kennzeichnung_ohne_freigabe`, de/en). Die Vorschläge der Kennzeichnung
  kommen aus `ablauf_flows` (die wirksam freigegebenen Flows) statt aus allen Flows der b-api;
  offen, nicht fest — ein Flow, der im selben Speichern erst freigegeben wird, lässt sich tippen.
- **G5 (NIT) — ein Wort.** `kestra.ohne_vermerk` nennt den Vermerk mit der Beschriftung des
  Feldes („Flow schreibt ins Repository“ / “Flow writes to the repository”); `docs/ablaeufe.md`
  an zwei Stellen ebenso. Der Hinweis im Studio trug das Wort schon richtig.

### F — Übersicht der Abläufe

- **F6, F7, F8 — `tour_stand` mit sechs Ständen.** Der Aufrufer bringt einmal je Liste mit, wer
  den Tour-Chip hält und was das heißt (`ausloeser.tour_lage`) und ob die Web-Tour an ist
  (`uebersicht.TourLage`).

  | Stand | Wann | Befund |
  |---|---|---|
  | `ersetzt` | der Ablauf hält den Chip und startet für alle | — |
  | `nur_angemeldet` | seine Voraussetzungen erfüllt erst die Anmeldung | F6 |
  | `eingebaut` | kein Ablauf ersetzt die Tour, sie ist an (Ablauf aus oder nicht startbar) | — |
  | `keine` | dasselbe, die Web-Tour ist aber aus: keine Führung aktiv | F7 |
  | `anderer` | ein früherer aktiver Ablauf hält den Chip, auch wenn der nicht startet | F8 |
  | `aus` | der Ablauf ist aus, ein anderer hält den Chip | F8 |

- **F9 (NIT):** Wendungen zählen in der Vergleichsform des Zuges (`pruefung.wendung`); das
  Beispiel behält die erste Schreibweise.
- **F10:** der Server zählt UI-Module nach dem Katalog der Module, nicht nach dem Vorsatz `ui_` —
  ein Test hält es fest. Keine Änderung am Code.
- **F11 (NIT):** Kommentar am Endpunkt statt Umbau — die Zeilen kommen aus der Datenbank,
  Tour-Lage und Kennzeichnung aus dem Zwischenspeicher des Prozesses; eine Abfrage Abstand ist
  hingenommen (Hinweise, keine Sperre).
- **F12 (NIT):** „n Kestra-Flows (mindestens einer schreibt ins Repository)“ (de/en); die Einzahl
  bleibt.

### Entscheide

- **Rückhalt in `_starter_fuer`, nicht in `auftrag_zug.traeger`:** dort ist der Flow nicht
  bekannt, hier laufen beide Startstellen durch. Ein eigener Wert `_OHNE_VERMERK` statt `None`:
  eine Umgebung ohne Starter (`None`) bleibt davon unterscheidbar, der Satz steht nur im
  richtigen Fall da.
- **Regel im Wächter, 422 mit Stelle** (G2/G4): das Modell darf die Umgebung nicht kennen
  (`domain` hängt nicht an `services`); eine eigene pydantic-Fehlerart hätte einen neuen Satz in
  `validation.ts` und `core/field-problems.ts` gebraucht. So zeigt das Studio den Satz am Feld
  als „Der Server lehnt den Wert ab: …“.
- **Ein ausgeschalteter Ablauf hinter einem anderen bekommt `aus`,** nicht `eingebaut`: der
  Befund wollte „aus vor anderer“; „eingebaute Tour gilt“ wäre aber falsch, wenn der andere die
  Tour ersetzt. In der Liste steht dann „Tour-Chip“ ohne Zusatz — was gilt, sagt die Zeile des
  anderen.
- **Geänderter Test:** `test_g_schreibende_flows.py::test_gekennzeichnet_wird_nur_ein_freigegebener_flow`
  erwartete die Abweisung vom Modell; er prüft sie jetzt am Wächter. Die Regel ist dieselbe, ihr
  Ort ein anderer (G2).

### Tests rot → grün

- **Rot Backend:** `tests/test_fg_review.py` (neu) 12 von 14 rot; `tests/test_ablauf_uebersicht.py`
  12 von 12 rot (`TourLage` fehlte).
- **Rot Studio:** `ablauf-notiz.spec.ts` und `i18n/catalogue/ablaeufe-seite.spec.ts` (neu) 5 von
  22 rot.
- **Grün Backend:** die Auswahl des Auftrags mit `test_fg_review.py` und `test_i18n_messages.py`
  (25 Dateien) 441 bestanden. Eine breitere Auswahl rund um Abläufe, Treiber, Seeds, Tour und
  Meldungen (135 Dateien, wegen des Eingriffs im Treiber): 2589 bestanden, 1 rot —
  `test_i18n_messages.py::test_jede_meldung_geht_durch_den_katalog_oder_steht_hier` (der Einwand
  stand als Literal im Aufruf von `HTTPException`); behoben, danach grün in den 441. Die 135
  Dateien liefen danach nicht noch einmal.
- **Ein unklarer Lauf:** der erste Lauf der Auswahl meldete 3 Fehler beim Aufbau in
  `test_ablauf_dokumente.py`. Einzeln 26 bestanden, zwei weitere Läufe der Auswahl ohne Fehler.
  Die Fehlertexte sind nicht festgehalten; vermutet, nicht belegt: ein paralleler Lauf auf
  derselben Test-Datenbank.
- **Abzüge:** `export_openapi.py --check` unverändert (`tour_stand` ist ein Text ohne Aufzählung);
  `export_area_schemas.py` neu erzeugt (eine Zeile: `x-catalog` der Kennzeichnung), `--check`
  unverändert. `ruff check src tests scripts`: sauber.
- **Grün Studio:** `ablauf-notiz.spec.ts`, `ablaeufe-seite.spec.ts` und alle `i18n/**`-Specs:
  15 Dateien, 99 Tests. `eslint` auf den fünf geänderten Dateien: sauber. Kein Build, kein
  Server, keine ganze Suite (Auftrag).

### Offen

- `pruefe_bereiche` gegen Satz und Bestand zusammen (oben, G1 zweiter Teil).
- `nur_angemeldet` bei ausgeschalteter Web-Tour liest sich „ersetzt die eingebaute Tour nur für
  Angemeldete“ — wer nicht angemeldet ist, bekommt dann keine Führung. Kein eigener Stand.
- `anderer` sagt „ein früherer Ablauf“. Hat der Ablauf selbst Pflichtfelder in den Startdaten
  (ein Befund der Prüfung), kann der Halter auch ein späterer sein.
- Die Chips der Kennzeichnung zeigen jetzt die Beschriftung aus `ablauf_flows` (kurzer Name, bei
  schreibenden mit „– schreibt ins Repository“), nicht die volle Kennung wie die Liste darüber.
  Nicht im Browser angesehen.
- Erledigt aus §9 „Offen“: die Vorschläge der Kennzeichnung (G4).

## 19 S1 umgesetzt — Schreib-Freigabe an die gezeigte Vorschau gebunden (21.11. nachts)

Der offene Punkt aus §14 und §16 („die Bindung auf dem Server bleibt der eigentliche Schluss der
Klasse“). Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Nur
Backend, ein Browser-Test und Doku; **kein Widget-Code**. Nicht committet. Unberührt: die Dateien
der parallelen Aufträge (`chat-shell.component.ts`, `seiten-ping.ts`, `tour.controller.ts`,
`treiber.py`, Kestra/Übersicht, Studio); in `freigabe_zug.py` drei kleine Stellen, in
`zug_basis.py` eine Zeile.

### Der Schaden

Eine offene Abnahme (`_pending_write` in der Sitzung) löste JEDER kurze Zustimmungstext im Folgezug
ein (`write_approval.redeem_write_approval` über `zustimmung.is_affirmation`). Der Chip „Ja, so
ausführen“ war gewöhnlicher Text und trug nichts, was ihn an seine Vorschau band. Ein alter Chip —
vorgemerkt, verspätet, in einem zweiten Fenster gedrückt, von einem anderen Client geschickt —
bestätigte so eine NEUERE Vorschau, die die Person nie sah. Drei Reviews fanden je einen Weg dahin
im Widget (§10, §14, §16); das Widget kann nur Klicks abhalten, nicht die Klasse schließen.

### Entwurf, wie gebaut

- **Kennung.** Jede offene Abnahme bekommt beim Prägen eine zufällige Kennung (`id`, 16 Zeichen,
  96 Bit, `secrets.token_urlsafe(12)`): in `domain/write_confirm.remember_pending` — der einen
  Stelle, durch die alle vier Wege gehen (`tool_loop` Muster-Weg, `agent_write` Agent-Weg,
  `write_approval._neu_vorgelegt`, `ablauf/freigabe_zug.merken`). Kein Weg kann sie vergessen.
- **Chip.** `domain/abnahme_chip` (neu, rein): `knopf(label, abnahme)` baut
  `__action__|Ja, so ausführen|abnahme_bestaetigen|{"id": "…"}` — `None` ohne Abnahme oder ohne
  Kennung (ein Chip, der nichts einlösen kann, wird nicht gezeigt; als Text gälte er wieder jeder
  Vorschau). `kennung(action, params)` liest sie aus dem Zug, `passt(chip, abnahme)` vergleicht
  (nur gleiche, nicht leere Kennungen; `hmac.compare_digest`). Alle fünf Stellen, die den Chip
  zeigten, nehmen ihn von dort: `turn_persist` (zweimal), `freigabe_zug.knoepfe`,
  `write_approval._liegen_lassen`, `_neu_vorgelegt`, `_zustimmung_unklar`. Im Code gibt es keinen
  Weg mehr, auf dem der Chip als Text entsteht.
- **Was ein Chip-Zug ist** — eine Stelle: `write_approval.chip_kennung(req)`. Aktion
  `abnahme_bestaetigen` UND als Nachricht die Beschriftung (eine glatte Zustimmung). Mit anderem
  Text ist es kein Chip (unten, „freier Text“).
- **Urteil in `setup`** (`discard_stale_approval`): der Chip ist die einzige Direkt-Aktion, die
  zustimmen kann, und nur der Abnahme mit seiner Kennung — ohne Modell. Passt sie nicht und gehört
  die offene Abnahme der Person, bleibt sie wie bei „unklar“ nur im Speicher (in der Datenbank
  verworfen, Review 19-5: endet der Zug vor dem Vorlauf, löst nichts Späteres sie ein), Merker
  `CHIP_VERALTET`. Eine fremde Abnahme fällt wie bisher.
- **Einlösen** (`redeem_write_approval`) prüft die Kennung noch einmal selbst — unabhängig vom
  Urteil aus `setup`: die Beschriftung ist eine glatte Zustimmung, ohne diese Prüfung gälte sie auf
  jedem Weg ohne `setup` jeder Vorschau. Jede andere Direkt-Aktion löst dort nie ein (bisher hielt
  das nur der Vorlauf mit `if not req.action`).
- **Alter Chip, andere Abnahme offen:** nichts wird geschrieben; `_zustimmung_unklar` zeigt die
  Vorschau, die jetzt gilt (aus der gemerkten Kopie), mit IHREM Chip und dem Satz
  `write.chipStaleCurrent`. Ohne gemerkte Kopie fällt die Abnahme (`write.chipStale`).
- **Alter Chip, nichts Einlösbares offen** (schon eingelöst, verworfen, abgelaufen):
  `services/abnahme_chip_zug.gilt_nicht_mehr` — der Satz `write.chipStale`, was noch dalag, fällt
  weg; wartet ein Lauf auf seine Freigabe, steht „Vorschau erneut zeigen“ darunter. Der Zug endet
  im Vorlauf und erreicht nie die KI.
- **Vorlauf** (`graph/nodes/preflight`): der Chip-Zug geht durch denselben Block wie das getippte
  Ja — Hinweis „andere Anmeldung“, `freigabe_zug.vor_einloesen`, `gliederung_loeschen.mit_erlaubnis`,
  Einlösen, `nach_einloesen`. Die Bindung an den Lauf (`freigabe_id`) und die Wache von Paket H
  gelten unverändert dazu.
- **Texte de/en:** `write.chipStale`, `write.chipStaleCurrent`. Die Beschriftung bleibt.
- **Vertrag:** `ChatRequest.action` ist ein freier Text — OpenAPI unverändert. Das Widget leitet
  jede `__action__`-Pille schon allgemein weiter (`shell/input-routing.ts`): Label als Nachricht
  und Blase, Aktion und Parameter am Zug.

### Bedrohungen in Kürze

| Weg | Ausgang |
| --- | --- |
| Chip von Vorschau A, während B offen ist (vorgemerkt, verspätet, zweites Fenster, anderer Client) | nichts geschrieben; Satz, B mit Vorschau und eigenem Chip |
| Chip ohne Kennung, mit erfundener Kennung | wie oben; eine Kennung zu raten hilft nur der Person selbst (Aufrufer-Bindung bleibt) |
| Doppelklick, derselbe Chip in zwei Fenstern | der erste löst ein (Merkposten vor dem Aufruf verbraucht, auch in der Datenbank); der zweite: Satz |
| richtiger Chip, andere Anmeldung | nichts; Abnahme verworfen, Hinweis `write.callerChanged` (wie beim getippten Ja) |
| richtiger Chip, Frist um | nichts; Satz (im Lauf: „Freigabe abgelaufen“ und „Vorschau erneut zeigen“) |
| richtiger Chip, Lauf wartet nicht mehr auf diese Vorlage | nichts (`vor_einloesen`, unverändert) |
| alter Chip, Anmeldung gerade nicht prüfbar | nichts — und NICHT der Chip der offenen Abnahme ohne ihre Vorschau (beim Bauen gefunden, eigener Test) |
| Chip-Aktion mit freiem Text statt der Beschriftung | kein Chip: der Zug läuft als gewöhnliche Nachricht durch die Sicherheitsprüfung, die Abnahme fällt wie nach jedem Knopf |
| andere Direkt-Aktion mit „ja“ im Text | löst nie ein (Wache jetzt auch im Einlösen) |
| Modell schreibt selbst einen `__action__`-Chip | unverändert ausgefiltert (`quick_replies_llm._NUR_DAS_BACKEND`); die Kennung sieht das Modell nicht (`_`-Schlüssel) |

### Entscheide

- **S1-E1 — Die getippte Zustimmung bleibt** (Auftrag): der bewusste Tastaturweg, mit den Regeln
  von heute. Geprüft, was sie heute bindet, und nichts davon geändert: sie gilt der Abnahme, die
  offen ist — und offen ist nur die Vorschau der direkt vorigen Antwort. Jeder Zug der Person, der
  keine Zustimmung ist (Nachricht, Knopf, Modul-Antwort), verwirft sie in `setup`; ein
  Hintergrund-Zug verwirft sie im Speicher, und endet er sichtbar (gespeicherter Kontext-Gruß,
  Fortsetzung eines Ablaufs nach einem Seitenwechsel), schreibt er die Sitzung ohne sie zurück.
  **Nicht gebunden bleibt:** ein „ja“ aus einem zweiten Fenster und ein „ja“, das abgeschickt
  wird, während eben eine neue Vorschau erscheint.
- **S1-E2 — Zufällige Kennung an der Abnahme**, nicht aus dem Schlüssel abgeleitet: nichts vom
  Schlüssel verlässt die Sitzung. Die Kennung ist kein Geheimnis und kein Recht.
- **S1-E3 — Die Kennung gehört zur Abnahme, nicht zur Anzeige:** wird dieselbe Abnahme erneut
  gezeigt (ausgelastet, Zustimmung unklar), trägt der Chip dieselbe Kennung; eine neu vorgelegte
  Änderung ist eine neue Abnahme mit neuer Kennung.
- **S1-E4 — Nie der Chip ohne seine Vorschau, wenn die Person ihn nicht selbst gewählt hat:** nach
  einem alten Chip steht die offene Vorschau erneut da; ohne gemerkte Kopie fällt sie.
- **S1-E5 — Der Satz behauptet nur, was feststeht:** „mit diesem Klick wurde nichts ausgeführt“ —
  nicht „nichts geändert“ (nach einem Doppelklick hat der erste Klick geschrieben).
- **S1-E6 — Alte Sitzungen** (Abnahme ohne Kennung, höchstens 10 Minuten nach dem Deploy): kein
  Chip passt; Satz und Vorschau erscheinen neu, dabei bekommt die Abnahme ihre Kennung. Getippt
  gilt wie bisher. Ein alter Text-Chip aus einem offenen Widget zählt als getippt.
- **S1-E7 — Angaben zu groß zum Merken** (über 256 kB, kein Plan): einlösen kann nur der
  Fingerabdruck-Weg der Werkzeug-Schleife. Der Chip mit passender Kennung geht dann als Text weiter
  (`abnahme_chip_zug.als_text`), wie das getippte Ja — sonst hätte S1 diesen Weg abgeschnitten.
- **S1-E8 — Der Deckel der Schnellantworten gilt weiter** (`max_count: 0` = keine Pillen, eine
  Entscheidung der Redaktion; die getippte Zustimmung bleibt). Der Chip ist kein Steuer-Knopf.
- **S1-E9 — „Plan fortsetzen“ unverändert:** schon eine Direkt-Aktion, an Person, Schreibrecht und
  den einen offenen Plan gebunden; es entsteht keine neue Zustimmung. Ohne Kennung des Plans.
- **S1-E10 — Wahl-Chips eines Ablaufs** (Ablauf und Schritt, nicht Lauf): nicht Teil von S1.

### Tests rot → grün

- **Neu:** `tests/test_s1_freigabe_an_vorschau.py` (35) und die Hilfe `tests/_chip.py`. Ganzer Zug
  (`setup` + Vorlauf, echte Einlösung, nur die Außenkanten gepatcht): passender Chip löst ein;
  Chip von A nach B → nichts, Satz, B mit Box und Chip, B's Chip löst B ein; Chip ohne Kennung;
  alte Abnahme ohne Kennung (Chip nein, getippt ja); ohne gemerkte Vorschau kein neuer Chip;
  anderer Aufrufer; abgelaufen; getipptes „ja, mach das“ löst die aktuelle ein; Doppelklick; der
  alte Chip erreicht nie das Modell; Englisch; Angaben zu groß → als Text weiter; Anmeldung
  unprüfbar; freier Text am Chip. Einlösen ohne `setup`: prüft die Kennung selbst, andere
  Direkt-Aktion nie, „zugestimmt“-Merker hilft dem falschen Chip nicht, liegen gelassen / neu
  vorgelegt tragen den Chip ihrer Abnahme. Ablauf (`werkzeug` mit `freigabe`): Chip der Abnahme,
  Einlösen führt den Lauf weiter, Chip einer früheren Vorlage nach „Vorschau erneut zeigen“, nach
  dem Abbruch.
- **Rot (vor dem Code, nur mit dem reinen Modul `abnahme_chip`):** 21 rot / 11 grün — darunter
  „Einlösen prüft die Kennung selbst“ und „eine andere Direktaktion löst nie ein“ (beide lösten
  ein). Beim Bauen zwei weitere Lücken je mit eigenem roten Test: der Chip der offenen Abnahme
  ohne Vorschau bei unprüfbarer Anmeldung; freier Text am Chip-Zug (löste ein).
- **Gegenprobe:** `abnahme_chip.passt` kurz auf „immer wahr“ → 9 rot; zurück → 35 grün.
- **Angepasst** (der Chip ist jetzt die Aktion mit Kennung): `test_write_approval.py` (2),
  `test_turn_persist.py` (3, dazu neu: ohne offene Abnahme kein Chip; die Vorlagen tragen jetzt
  Vorschau UND Abnahme wie im Betrieb), `test_paket_s_zug.py`, `test_h_gliederung_loeschen.py`,
  `test_mcp_vertrag_m2.py`, `test_mcp_wiederholung_s3.py` (je 1). Unverändert grün bleibt, dass die
  Beschriftung eine glatte Zustimmung ist (`test_write_confirm.py`) und dass der Chip sich dem
  Deckel beugt.
- **Browser:** `frontend/e2e/write-preview.spec.ts` — der Test „der Zustimmungs-Chip sendet genau
  seinen Text als nächste Nachricht“ hielt das ALTE Verhalten fest und heißt jetzt „… sendet die
  Aktion mit der Kennung seiner Vorschau“: `action: abnahme_bestaetigen`, `action_params: {id}`,
  Nachricht und Blase der Person = die Beschriftung, nirgends die rohe Aktion oder die Kennung.
  2/2 grün gegen das vorhandene Bündel (gebaut 01:34, keine Widget-Quelle ist neuer).
- **Läufe (grün):** `tests/test_s1_freigabe_an_vorschau.py` 35; die Auswahl des Auftrags
  (`write_approval|write_confirm|freigabe|paket_s|zustimmung|turn_persist|preflight|direct|untrusted|agent_loop|schreib`,
  dazu die MCP-Vertrags-, Review- und Knopf-Tests): 36 Dateien, 1109 bestanden; breiter (jede
  Testdatei mit Abnahme, Chips, Texten, Abläufen, ohne `*_pg`): 198 Dateien, 4933 bestanden, 1 übersprungen. `ruff check src tests`:
  sauber. `scripts/export_openapi.py --check`: „openapi contract unchanged“.
- **Bündel:** nicht neu gebaut (kein Widget-Code geändert). `node scripts/check-widget-budget.mjs`
  auf dem vorhandenen Bündel: roh 698,98 kB von 700 kB (698 975 B), gzip 203,21 kB von 210 kB —
  unverändert gegenüber §16.
- **Nicht gelaufen:** die ganze Backend-Suite, die `*_pg`-Tests, die ganze E2E-Suite,
  `ng test`.

### Offen

Stand nach dem S1-Review (§21). **Was zustimmt:** (1) der Chip unter der Vorschau — Aktion
`abnahme_bestaetigen` mit ihrer Kennung, als Nachricht genau seine Beschriftung; (2) getippter oder
gesprochener Text nach den Regeln der Zustimmungsprüfung. **Was nicht (mehr) zustimmt:** Text, den
ein Klick auf eine Schnellantwort gesendet hat (`environment.eingabe: "chip"`) — bis §21 löste der
Text-Chip einer älteren Blase („Ja, bitte“, „Okay“) ein, was gerade offen war; die ungebundene
Klasse war damit weiter, als diese Liste sagte.

- ~~**Zweites, unabhängiges Review** (sicherheitsrelevant).~~ Erfolgt: 0 CRITICAL, 1 MAJOR, 5 MINOR,
  3 NIT — behoben in §21. Ein weiteres unabhängiges Review nach der Behebung steht aus.
- Die getippte Zustimmung ist nicht an die Vorschau gebunden (S1-E1) — zwei Wege bleiben: zweites
  Fenster, „ja“ im Augenblick einer neuen Vorschau.
- Ein Client, der das Merkmal `eingabe` nicht sendet (Widget-Bündel von vor §21, auch ein im
  Browser zwischengespeichertes; fremder Client), zählt mit seinen Text-Chips weiter wie getippt.
  Das Merkmal ist eine Angabe des Clients, kein Beweis; eine Gegenprüfung auf dem Server gibt es
  nicht (der Verlauf speichert keine Schnellantworten, §21 SR-E3).
- Vorbestehend, nicht geändert: endet ein Zug mit getipptem „ja“ vor dem Einlösen (Drosselung;
  eine Tour, die die Nachricht selbst beantwortet), bleibt die Abnahme stehen, und ein späteres
  „ja“ löst sie ein — eine sichtbare Antwort lag dazwischen.
- „Plan fortsetzen“ ohne Kennung des Plans (S1-E9); Wahl-Chips ohne Marke des Laufs (S1-E10).
- Ob der Chip ein Steuer-Knopf wird, den kein Deckel streicht (S1-E8).
- Die Test-Vorlagen des Widgets (`e2e/chip-waehrend-laden.spec.ts`, Specs der Shell) nehmen den
  Chip weiter als Text — sie prüfen die Warteschlange, nicht die Bindung.
- Während eines Rollouts mit zwei Ständen nebeneinander verwirft ein alter Stand den Chip-Zug als
  unbekannte Aktion (neue Vorschau statt Ausführung, nie ein Schreiben) — mit einer Instanz ohne
  Belang.
- Keine Probe am laufenden System (kein Server gestartet).
- Erledigt in §21: der Chip über einer gekürzten Kopie der Vorschau (MAJOR), beliebiger Text am
  Chip-Zug, „nichts ausgeführt“ nach einer zweiten Übertragung desselben Klicks, das Surrogat in
  der Kennung, der Chip neben einer Modul-Antwort, der Fingerabdruck-Weg ohne Frage nach dem Ja.

## 20 H-Review behoben (21.11. nachts)

Das zweite, unabhängige Review zu Paket H (§15): **0 CRITICAL, 1 MAJOR, 7 MINOR, 4 NIT**, dazu zwei
allgemeine Beobachtungen. Alle zwölf Befunde am Quelltext nachgeprüft — keiner war falsch, keiner
zurückgewiesen. Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code.
Backend, der Seed, zwei Studio-Texte (Befund 9), Doku; **kein Widget-Code**. Nicht committet, kein
Server gestartet, kein Aufruf an einen echten MCP (nur Attrappen am Transport).

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| 1 | MAJOR | Die Frage „Behalten oder löschen?“ kam unter schwächeren Bedingungen als das Vorlegen; konnte der Schritt nicht vorlegen, nahm der Lauf `bei_fehler: ende` **ohne Text** — die Person hielt die Datei für gelöscht | (a) gefragt wird nur, wenn der Schritt vorlegen könnte: `Umgebung.vorlegbar` (`freigabe_zug.vorlegbar` = dieselbe Prüfung `write_approval.nicht_einloesbar` wie in `_vorlegen`, ohne Aufruf) → `DienstKontext.vorlegbar` → `gliederung_loeschen._grund` (`nicht_vorlegbar`); (b) wird `wlo_delete_own_content` nicht vorgelegt, sagt der Treiber vor `bei_fehler` einen festen Satz (`gliederung.nichtVorbereitet`); nach einem angelaufenen Plan den Satz, der „nichts gelöscht“ nicht behauptet (`…Plan`); (c) scheitert „Plan fortsetzen“, geht der Lauf mit dem weiter, was feststeht (`nach_abbruch`), und der Bericht nennt jede andere Datei „nicht bestätigt“; (d) `freigabe_zug.erneut` verlangt an diesem Schritt die persönliche Anmeldung (der Lauf wartet, statt zu enden) |
| 2 | MINOR | Stand die Bindung beim „Freigeben“ nicht mehr, lief das Einlösen trotzdem; der Client lehnte lokal ab, die Person las „WLO hat die Änderung abgelehnt“, der Lauf endete | `gliederung_loeschen.mit_erlaubnis` ruft dann gar nicht: Abnahme fällt (auch in der Datenbank), eigener Satz mit Grund in einfachen Worten (`gliederung.nichtFreigegeben` + `bindung.*`), der Lauf wartet mit „Vorschau erneut zeigen“ / „In WLO behalten“ / „Ablauf abbrechen“. Bei „Plan fortsetzen“: nicht fortgesetzt, der Plan bleibt, sein Knopf steht wieder da |
| 3 | MINOR | Eine Datei ohne Eintrag oder mit unbekanntem Status hieß „bleibt in WLO: sie wurde nicht gelöscht“ | „bleibt“ nur bei `status: kept`; ohne Eintrag oder mit unbekanntem Status: „nicht bestätigt – sieh bitte in WLO nach“ |
| 4 | MINOR | `_einzelaufruf` war nicht der einzige Weg zum Server (`mcp_ablage`, `mcp_starter`, `anmeldung`, `fremdwerkzeuge` rufen `transport.call_tool` direkt) | die Wache sitzt in `transport.call_tool` (jeder Server, jeder Aufrufer); die im Client bleibt davor. Docstrings und §15 berichtigt |
| 5 | MINOR | Jede getippte Antwort, die das Modell als Zustimmung las, löste das unumkehrbare Löschen ein | für `NUR_IM_ABLAUF` löst **nur** der Knopf unter der Vorschau ein (S1-Aktion mit passender Kennung). Kein Modell, keine Liste: `zustimmung_pruefen.urteil` gibt `NUR_KNOPF` bzw. „nein“; `redeem_write_approval` prüft es selbst noch einmal. Ein getipptes „ja“ zeigt die Vorschau erneut mit dem Satz `write.confirmOnlyByButton` |
| 6 | MINOR | Nach „Nein“ an der Box führten nur „Vorschau erneut zeigen“ und „Ablauf abbrechen“ weiter | „In WLO behalten“ (`ablauf_freigabe_behalten`) in der Box, nach einem Nein unter der Antwort und überall, wo der Lauf dort wartet → `bei_fehler` (Ende), nichts gelöscht, fester Satz. Die Box sagt an diesem Schritt „Zum Löschen drück … Sonst wähle …“ statt „sag mir, was anders sein soll“ |
| 7 | MINOR | Die Leiste zählte die zwei möglichen Halte am Ende mit („Schritt 8 von 10“, dann Ende) | Halte hinter einem Dienst, dessen `bei_fehler` direkt zu einem gewöhnlichen Ende führt, zählt `m` nicht voraus (`fortschritt._ohne_moegliche_halte`); am Entwurf „8 von 8“, an der Frage „9 von 10“ |
| 8 | MINOR | Ein Test suchte im Quelltext nach `mit_erlaubnis(` | ersetzt durch Verhaltenstests durch den echten Vorlauf-Knoten bis zum Transport; dazu Zug-Tests: Plan mit `complete: false`, Fortsetzung ohne Bindung, gescheiterte Fortsetzung, Einlösen ohne Anmeldung / ohne Fähigkeit / im anderen Gespräch, verborgenes Werkzeug, fehlender Eintrag im Bericht |
| 9 | NIT | Studio: „1 bis 40 Schritte“ | „1 bis 45“ / „1 to 45“ (nur diese zwei Texte) |
| 10 | NIT | Eine im Block gestartete Aufgabe behielt die Erlaubnis nach dem Block | die ContextVar trägt einen Schein, der mit dem Block für alle zugeht |
| 11 | NIT | Die Argumentzeile im Log nannte die `nodeIds` (bis fünf) im Klartext | für dieses Werkzeug nur die Anzahl (`client._filterwerte`) |
| 12 | NIT | Der Text sagte „freigibst“, der Knopf heißt „Ja, so ausführen“ | der Seed nennt den Knopf beim Namen (de/en), ein Test hält beides zusammen |

Allgemein: **gelöschte Knoten** stehen im Teil `ablage` danach mit `stand: geloescht`, `neu: false`
(`vorgang_teil.ohne_geloeschte`, geschrieben von `treiber.weiter_freigabe`) — jede Stelle, die „liegt
in WLO“ prüft, liest `stand == "stored"`. Der **Name in der Frage** bleibt der Dateiname der Ablage
(siehe Offen).

### Entscheide

- **HR-E1 — Ohne Auskunft keine Frage** (fail closed): fehlt `Umgebung.vorlegbar`, die Vorlege-Naht
  oder sperrt die Sicherheitsprüfung das Werkzeug, fragt der Ablauf nicht.
- **HR-E2 — Die Sätze hängen an `wlo_delete_own_content`, nicht an jedem Freigabe-Schritt.** Ein
  anderes schreibendes Werkzeug, das nicht vorlegt, nimmt weiter still `bei_fehler` (dort hat die
  Person nichts Unumkehrbares gewählt). Ein Test hält fest, dass `NUR_IM_ABLAUF` genau dieses eine
  Werkzeug ist.
- **HR-E3 — „In WLO behalten“ als eigener Knopf, keine neue Schritt-Option.** Eine allgemeine
  Option „bei Ablehnung weiter mit …“ änderte das Modell des Ablaufs, das Schema und das Studio
  (C, Prozessansicht); der Knopf nutzt den vorhandenen Weg `bei_fehler` und gilt nur am Schritt
  eines Werkzeugs nur im Ablauf. Ein nachgebauter Knopf an einem anderen Freigabe-Schritt
  überspringt nichts.
- **HR-E4 — Die Wache am Transport gilt für jede Adresse**, nicht nur den WLO-Server: nach Namen,
  ohne Ausnahme. Kein Fremdserver braucht dieses Werkzeug; so gibt es keine Stelle, die die Adresse
  richtig erraten muss.
- **HR-E5 — Die Erlaubnis ist nicht einmalig**, sie endet mit dem Block. Einmalig wäre falsch: das
  Einlösen legt nach einem verfallenen Schlüssel dieselben Angaben neu vor, und der Client holt die
  Antwort eines bestätigten Aufrufs nach (`nachholen`) — eine verbrauchte Erlaubnis machte daraus
  eine lokale Ablehnung, die wie „nichts gelöscht“ läse.
- **HR-E6 — Nach einem getippten „ja“ die Vorschau erneut, sonst wie bisher.** Nur eine glatte
  Zustimmung (`is_affirmation`) zeigt Box und Satz; jeder andere Text verwirft die Abnahme wie ein
  Nein (der Lauf wartet, die Knöpfe stehen unter der Antwort). Kein Modell urteilt.
- **HR-E7 — Die Leisten-Regel ist statisch und gilt im Halte-Modus** (Läufe seit TG-4–6). Ein
  Ausweg zu einem Ausstieg (`ausstieg`) oder zu einem anderen Schritt ist ein Fehlerweg — dahinter
  zählt `m` weiter voraus. In den drei Werks-Abläufen trifft die Regel nur `gliederung_wlo`.
- **HR-E8 — `unveraendert` ohne Einträge heißt ebenfalls „nicht bestätigt“.** Kam die Vorschau ohne
  Schlüssel und ohne strukturierten Teil, weiß der Bericht nichts über die Datei.

### Tests rot → grün

- **Neu:** `tests/test_h_review.py` (54). Rot vor dem Code: 43 von 50 — darunter „getipptes Ja
  löscht“ (der Aufruf ging hinaus), „WLO hat abgelehnt … Fertig.“ ohne Bindung, „Fertig.“ ohne ein
  Wort nach der Abmeldung, „bleibt in WLO“ ohne Eintrag, die Kennungen im Log, die Aufgabe mit
  geerbter Erlaubnis. Grün waren sieben: der Knopf durch den echten Vorlauf, der Plan mit
  `complete: false` (das ging schon), Negativfälle.
- **Gegenproben** (Stelle kurz verändert, Test rot, bytegenau wiederhergestellt): ohne die Wache am
  Transport 1 rot; `deckt` „immer wahr“ 20 rot; ohne die eigene Prüfung im Einlösen 1 rot; ohne den
  Zweig für den gescheiterten Plan 1 rot; ohne den Hinweis nach getipptem Ja unter anderer
  Anmeldung 1 rot.
- **Angepasst** (neues Verhalten, nichts abgeschwächt): `test_h_gliederung_loeschen.py` (80) — die
  Hilfe `_ja` drückt den Knopf (getippt löst nicht mehr ein), `_Welt` gibt die Auskunft
  `vorlegbar`, „unverändert ohne Einträge“ erwartet „nicht bestätigt“, der Quelltext-Test ist weg;
  `test_r2e_steuer_knoepfe.py` (der neue Steuer-Knopf steht in der festgehaltenen Liste).
- **Läufe (grün):** die Auswahl des Auftrags (`test_h_*`, S1, P3, P4, TW-4 und
  `freigabe|paket_s|werkzeug|write_confirm|write_approval|agent_tool|tool_naht|fortschritt|leiste|zustimmung|sammlungspflege|themenbaum|tg6`):
  45 Dateien, 1208 bestanden; dazu gezielt die Tests der berührten Module (Vorlauf, MCP-Client und Transport,
  Treiber, Simulation, Zug, Texte, Steuer-Knöpfe, Ablage): 15 Dateien 377 bestanden und 1 rot —
  der Wächter `test_r2e_steuer_knoepfe` hält die Liste der Steuer-Knöpfe fest und kannte den neuen
  nicht; angepasst, im nächsten Lauf grün —, dann 17 Dateien 527 und 56 Dateien 1381 bestanden.
  Dieselbe Auswahl vor dem ersten Eingriff: 1155 bestanden. `ruff check src tests`: sauber. `export_area_schemas.py --check`: „area schemas unchanged“;
  `export_openapi.py --check`: „openapi contract unchanged“. Prüfung der drei Werks-Abläufe leer,
  Selbsttests `fuehrung` 7/7, `sammlung_pruefen` 5/5, `themenbaum` 20/20.
- **Nicht gelaufen:** die ganze Suite, `*_pg`, `ng test`, E2E, ein Lauf gegen einen echten MCP.
  Kein Bündel gebaut (kein Widget-Code; im Studio zwei Texte).

### Offen

- ~~**Drittes Review** (sicherheitsrelevanter Umbau nach einem MAJOR)~~ — erfolgt: 0 CRITICAL,
  0 MAJOR, 1 MINOR, 3 NIT, behoben in §22. Offen bleibt die **Live-Probe** mit MCP ≥ 1.6.0 und
  einer Wegwerf-Datei.
- **Der Name in der Frage** ist der Dateiname aus der Ablage; die Vorschau des MCP zeigt den Titel
  des Datensatzes, den der Metadaten-Flow geändert haben kann. Den aktuellen Titel gibt es nur mit
  einem Leseaufruf — nicht gebaut.
- **Vorbestehend, alle Plan-Werkzeuge:** lehnt der Server „Plan fortsetzen“ ab, sagt
  `plan_fortsetzen._fehler` „WLO hat die Änderung abgelehnt, es wurde nichts geändert“ — nach einem
  angelaufenen Plan stimmt das nicht. Für das Löschen steht der Bericht je Datei darunter; der Satz
  davor ist unverändert.
- **Ablage nach einem halben Plan:** die Marke `geloescht` setzt der Lauf, wenn er das Ergebnis
  bekommt (fertig oder gescheiterte Fortsetzung). Bricht die Person nach einem ersten Abschnitt ab
  oder wählt „In WLO behalten“, bleiben dessen gelöschte Knoten als `stored` stehen (bei höchstens
  10 Knoten ist `complete: false` unwahrscheinlich).
- **Abmeldung zwischen Frage und Klick im echten Zug** (am Quelltext gelesen, nicht durchgespielt):
  der Vorgang gehört der angemeldeten Person; ohne Anmeldung sucht das Gespräch unter der anonymen
  Kennung und findet ihn nicht — die Antwort ist dann die jedes Ablaufs ohne Lauf, nicht der neue
  Satz. Der greift, wo der Vorgang erreichbar bleibt (Werkzeug ausgeschaltet, Einbettung,
  Fähigkeit des MCP weg, Sicherheitsprüfung) und im Treiber-Test mit Abmeldung.
- **Dateigrößen:** `gliederung_loeschen.py` 377 Zeilen (Regeln, Dienste und der Zug-Teil
  `mit_erlaubnis` — der wäre ein eigenes Modul), `freigabe_zug.py` 714 (war 602). Nicht in diesem
  Paket geteilt.
- Mit `LOG_CONTENT` stehen die Kennungen weiter auf DEBUG (Absicht dieser Einstellung).
- Die Simulation im Studio kennt „In WLO behalten“ an der Box nicht (nur „ja“ / „nein“).
- Das Widget zeigt den neuen Knopf wie jede Aktions-Pille; nicht im Browser angesehen.
- **Deploy:** wie Paket H, dazu nichts Neues — der Seed-Text des Löschschritts ändert die
  Werksfassung noch einmal (ein Werksabgleich für beides), das Studio-Bündel neu bauen (zwei
  Texte). Keine Migration, keine Variable.

## 21 S1-Review behoben (21.11. morgens)

Das zweite, unabhängige Review zu S1 (§19) und zur Warteschlange der Chips (§16): **0 CRITICAL,
1 MAJOR, 5 MINOR, 3 NIT**, dazu eine vorbestehende Stelle derselben Klasse (Werkzeug-Schleife).
Alle neun Befunde am Quelltext nachgeprüft — keiner war falsch, keiner zurückgewiesen; Befund 2 war
schwerer als beschrieben (unten). Schritt 0: `/better-coding-workflow`, `/better-coding-frontend`.
Tests zuerst (rot gesehen), dann der Code. Backend, Widget (`frontend/projects/ui`), ein
Browser-Test, Doku. Nicht committet, kein Server gestartet, die ganze Backend-Suite nicht gelaufen.

### Was jetzt zustimmt — und was nicht

Einer offenen Schreib-Vorschau stimmt zu:

1. **der Chip unter der Vorschau** — Direkt-Aktion `abnahme_bestaetigen` mit ihrer Kennung; als
   Nachricht GENAU seine Beschriftung (deutsch oder englisch);
2. **getippter oder gesprochener Text** — der bewusste Tastaturweg: Erlaubnisliste, Veto, sonst das
   Modell (`zustimmung_pruefen`); für ein Werkzeug nur im Ablauf nie (H-Review, §20).

**Nicht mehr:** Text, den ein Klick auf eine Schnellantwort gesendet hat — auch nicht „Ja, so
ausführen“ als Text-Chip einer älteren Blase, ein vom Modell vorgeschlagenes „Ja, bitte“ oder ein
Chip der Gastseite (`forced_quick_replies`). Das Widget kennzeichnet solche Züge
(`environment.eingabe: "chip"`); ein Client, der das Merkmal weglässt, zählt wie getippt.

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| 1 | MAJOR | Nach einem alten Chip baute `_zustimmung_unklar` „die Vorschau, die jetzt gilt“ aus der gemerkten Kopie — still bei 4000 Zeichen abgeschnitten — und zeigte sie MIT Chip: die Person stimmte einem langen Plan über einer gekürzten Vorschau zu, die sie zum ersten Mal sah | `write_anzeige.merke_vorschau` merkt, ob gekürzt wurde (`vorschau_gekuerzt`, gelesen über `write_anzeige.vorschau_gekuerzt`; ein Merkposten von vor diesem Stand gilt ab voller Deckel-Länge als gekürzt). Nach einem alten Chip gibt es den Chip nur über der ganzen Kopie; ist sie gekürzt, fällt die Abnahme, Antwort `write.chipStale` (wie ohne Kopie). Bei „Zustimmung unklar“ und „bitte den Knopf“ stand die ganze Box direkt davor im Chat: der Chip bleibt, die Kopie trägt die Marke „… (gekürzt)“ / „… (shortened)“ (`inline.writePreview.gekuerzt`). „Ausgelastet“ und „Anmeldung unklar“ zeigen keine Kopie |
| 2 | MINOR | `is_affirmation` warf jedes Zeichen außerhalb `a`–`z` weg. (a) „ok“ + 3000 kyrillische Zeichen war ein Chip-Zug — **und löste mit passender Kennung ein** (beim Nachstellen gesehen, schwerer als gemeldet): beliebiger Text stand ungeprüft im Verlauf. (b) getippt zählten „ok нет не надо“ und „不 ok“ als glattes Ja | (a) ein Chip-Zug trägt als Nachricht genau die Beschriftung des Chips in einer der Sprachen (`write_approval.chip_kennung`, `_BESCHRIFTUNGEN`); sonst ist es kein Chip — der Zug läuft als gewöhnliche Nachricht durch die Sicherheitsprüfung, die Abnahme fällt. (b) ein Buchstabe, den die Wortliste als Trenner wegwürfe, macht den Satz zu keiner GLATTEN Zustimmung (`zustimmung._fremde_buchstaben`); dann urteilt das Modell wie über jeden freien Text. Umlaute, Emoji, Satzzeichen wie bisher |
| 3 | MINOR | Sendet das Widget denselben Klick noch einmal (Verbindung bricht vor `connected`, POST-Rückfall), hieß die Antwort „mit diesem Klick wurde nichts ausgeführt“ — die erste Übertragung kann ausgeführt haben | beim Verbrauch merkt `redeem_write_approval` Kennung und Zeitpunkt (`entities["_abnahme_zuletzt"] = {id, at}` — weder Schlüssel noch Angaben; `_`-Schlüssel gehen in keinen Prompt). Trägt ein Chip diese Kennung innerhalb der Frist (10 Minuten), heißt die Antwort „Das ist schon verarbeitet – das Ergebnis steht oben; sieh bei Bedarf in WLO nach.“ (`write.chipDone`, de/en; `reason: chip_verarbeitet`). Ist inzwischen eine andere Abnahme offen, steht sie darunter (`write.chipDoneOpen`) — nach der Regel aus Befund 1 |
| 4 | MINOR | Ein einzelnes Surrogat in der Kennung (`"\ud800"` in JSON) warf in `passt` → HTTP 500 im ersten Knoten | `abnahme_chip.kennung` gibt `""`, außer für kurzen ASCII-Text (≤ 64 Zeichen); `passt` vergleicht ohne `encode` |
| 5 | MINOR | Text-Chips ÄLTERER Blasen („Ja, bitte“, „Okay“) gingen als gewöhnlicher Text und lösten ein, was gerade offen war — die ungebundene Klasse war weiter als in §19 beschrieben | **Entscheid: per Klick gesendeter Text stimmt nie zu.** Das Widget kennzeichnet jeden Zug aus einem Chip-Klick (`environment.eingabe: "chip"`, auch den vorgemerkten Chip); `discard_stale_approval` urteilt dann NEIN ohne Modell (die Abnahme fällt wie nach jedem Knopf), `redeem_write_approval` prüft es selbst noch einmal (`write_approval.text_per_chip`). Der gebundene Chip bleibt der eine Chip, der bestätigt |
| 6 | NIT | `setup` überging den Chip neben einer Modul-Antwort, der Vorlauf beendete den Zug trotzdem als Chip-Zug | `chip_kennung(req, session_state)` kennt die Bedingung selbst; eine in `setup` verworfene Modul-Antwort steht nicht mehr an der Anfrage, dafür der Merker `_zug_mit_modul_antwort` im Zustand des Zugs. `setup`, Einlösen, Vorlauf und `als_text` fragen dieselbe Funktion |
| 7 | MINOR | Die Schonfrist (Regel C) galt nicht nach Aufträgen der Gastseite, „Stand prüfen“ und der Antwort auf den Direktstart; die Knöpfe IN den Blöcken („Freigeben“) achteten nur auf das Laden | der Zug, um den die Person nicht bat, trägt `_ungebeten`; an seinem Ende (`_sendCtx.setLoading(false)`) beginnt die Schonfrist. `modulTreffer.beschaeftigt` ist auch in der Schonfrist wahr — für alle Blöcke, die es lesen |
| 8 | NIT | Der Seiten-Ping teilte den Kontext des Grußes; dessen `setLoading` reicht die Angabe „Chip“ zur Laufzeit durch | eigener Kontext: `{...contextGreeting, setLoading: (v) => this._laden(v)}` |
| 9 | NIT | Die Uhr der Schonfrist begann, bevor die Blase gezeichnet war | gesperrt ist sofort; gezählt wird ab dem nächsten Bild (`requestAnimationFrame`). Rückfall für einen verdeckten Tab (dort kommt kein Bild): 3 × `CHIP_FRIST_MS`. Geht das Widget vorher, beginnt keine Uhr mehr |
| — | vorbestehend | `tool_loop`: der Fingerabdruck-Weg (`token_for`) fragte nicht nach der Zustimmung | er setzt den Schlüssel nur noch ein, wenn `zugestimmt` — wie der Weg über die gemerkten Angaben. Im Graphen verwirft `setup` den Vorgang vorher; die Wache gilt jedem anderen Weg |

### Entscheide

- **SR-E1 — Per Klick gesendeter Text stimmt nie zu** (Auftrag). Das Merkmal steht im
  `environment` des Zugs, nicht in der Nachricht; es nimmt nur etwas weg und ist deshalb kein
  Recht. Fehlt es, gilt der Stand von vorher (getippt) — bewusst: älteres Bündel, fremder Client.
  Das trifft auch Chips der Gastseite (`setQuickReplies`): der in
  `docs/browser-plugin-einbindung.md` gezeigte Chip „Passt“ (gemeint: „passt zur Sammlung“) ist
  eine glatte Zustimmung (`is_affirmation("Passt")`) und löste als Klick ein, was offen war. Keine
  dokumentierte Einbindung bestätigt eine Vorschau über einen eigenen Chip; die Einbindungs-Doku
  sagt es jetzt ausdrücklich.
- **SR-E2 — `eingabe` ist `str | None`, höchstens 16 Zeichen, kein `Literal`.** Ein später
  ergänzter Wert soll einen älteren Server nicht mit 422 abweisen lassen; ein unbekannter Wert
  zählt wie getippt.
- **SR-E3 — Keine Gegenprüfung „war das eine Schnellantwort der vorigen Antwort?“.** Geprüft: der
  Verlauf speichert Text, Karten und Debug-Block, keine Schnellantworten. Sie mitzuschreiben wäre
  ein eigenes Paket (Schema des Verlaufs, Aufbewahrung).
- **SR-E4 — Die Beschriftung jeder Sprache zählt**, nicht nur die der Anfrage: ein Sprachwechsel
  übersetzt den Verlauf nicht nach.
- **SR-E5 — Fremde Buchstaben sind kein Veto.** „да“ kann ein Ja sein; darüber urteilt das Modell
  (im Zweifel nein, bei Last „unklar“ mit erneuter Vorschau). Ein Veto nähme der Person diesen Weg.
- **SR-E6 — Der Chip-Zug als Text (S1-E7) bleibt:** `als_text` nimmt die Aktion vom Zug, das
  Urteil fiel in `setup` an der Kennung. Das Merkmal `eingabe` ändert daran nichts.
- **SR-E7 — „Schon verarbeitet“ auch für den zweiten Klick eines Doppelklicks.** Der Server kann
  ihn von einer zweiten Übertragung nicht unterscheiden; der Satz stimmt für beide (der Test aus
  §19 erwartet ihn jetzt). Gemerkt wird nur am Verbrauch im Vorlauf — also nur, was wirklich
  hinausging.
- **SR-E8 — Die Wache am Fingerabdruck-Weg kostete drei Test-Vorlagen**, die eine Einlösung ohne
  Nachricht der Person erwarteten (`test_write_confirm.py` zweimal, `test_mcp_vertrag_m5.py`): sie
  geben jetzt „Ja, so ausführen“ mit. Der Auftrag nannte „eine Zeile mit Test“ als Bedingung; der
  Code ist eine Zeile, die Vorlagen stellten eine Zustimmung dar, ohne sie zu senden.
- **SR-E9 — `_ungebeten` wird am Ende des Zugs verbraucht**, auch wenn der mit einem Hinweis oder
  Fehler endet (dann 600 ms Sperre über einer Fehlerblase — harmlos).
- **SR-E10 — Rückfall 3 × Frist statt „gesperrt, bis ein Bild kommt“:** ein Skript der Gastseite,
  das in einem verdeckten Tab klickt, bliebe sonst für immer ausgesperrt.

### Tests rot → grün

- **Backend, neu:** `tests/test_s1_review.py` (73). Rot vor dem Code (nur mit Gerüst: Abfrage
  `vorschau_gekuerzt` immer falsch, Konstanten, Texte, Feld `eingabe`): **33 rot / 40 grün** —
  darunter „ok“ + 3000 kyrillische Zeichen löst ein, das Surrogat (`UnicodeEncodeError`), Text per
  Chip löst ein, der Chip neben einer Modul-Antwort endet als Chip-Zug, der Fingerabdruck-Weg setzt
  ohne Ja ein.
- **Gegenproben** (Stelle im Speicher des Testlaufs ersetzt, keine Datei angefasst; die neue Datei
  und `test_s1_freigabe_an_vorschau.py`, zusammen 108): `text_per_chip` immer falsch → 6 rot;
  `vorschau_gekuerzt` immer falsch → 3; `_fremde_buchstaben` immer falsch → 6; `schon_verarbeitet`
  immer falsch → 4; jede Nachricht gilt als Beschriftung → 7; ohne Eingriff 108 grün.
- **Angepasst** (neues Verhalten, nichts abgeschwächt): `test_s1_freigabe_an_vorschau.py` (der
  zweite Klick: „schon verarbeitet“, `reason: chip_verarbeitet`), `test_write_confirm.py` (2) und
  `test_mcp_vertrag_m5.py` (1) — SR-E8.
- **Widget, neu:** `shell/chat-shell-s1-review.spec.ts` (17) und ein Fall in `chat-api.spec.ts`.
  Rot vor dem Code: 14 von 16; der Fall „Widget geht vor dem nächsten Bild“ kam beim Bauen dazu
  (rot: eine Uhr lief nach). **Angepasst:** `chat-shell-turn.spec.ts` (2) — nach der Antwort auf
  einen Auftrag der Gastseite gilt jetzt die Schonfrist; die Frist zählt ab dem nächsten Bild.
- **Browser:** `e2e/write-preview.spec.ts` — neu „ein Text-Chip sagt dem Server, dass er per Klick
  kam — getippter Text nicht“; der Test zum Bestätigungs-Chip prüft das Merkmal mit.
- **Läufe (grün):** Backend — die Auswahl des Auftrags (sieben genannte Dateien und
  `write_approval|write_confirm|zustimmung|untrusted|quick|schemas|openapi|tool_loop|preflight`):
  22 Dateien, 972 bestanden; breiter (jede Testdatei ohne `*_pg`, die eine der geänderten Stellen
  nennt): 149 Dateien, 3904 bestanden, 22 übersprungen; nach den Doku-Änderungen jede Testdatei
  ohne `*_pg`, die Doku liest: 67 Dateien, 1537 bestanden, 167 übersprungen. `ruff check src
  tests`: sauber.
  `export_area_schemas.py --check`: „area schemas unchanged“. Widget — `npx ng test ui
  --watch=false`: 125 Dateien, 1652 Tests (vorher 124 / 1634); `npx ng test widget --watch=false`:
  4 Dateien, 98; eslint auf die geänderten Dateien ohne Befund; `npm run check:a11y` grün; E2E
  `chip-waehrend-laden` + `write-preview` 15/15, dazu die Nachbarn `fortschritt`,
  `meine-vorgaenge`, `upload-uebertragen`, `upload-und-fortschritt`, `fuehrung` 24/24.
- **OpenAPI:** neu erzeugt. Abweichung in `openapi-v1.json` und im öffentlichen Vertrag
  `openapi-public.json` je +12 Zeilen: `Environment.eingabe` (`string`, `maxLength: 16`, oder
  `null`). Danach `export_openapi.py --check`: „openapi contract unchanged“. Eingetragen in
  `docs/api/bewusste-vertragszusaetze.md`.
- **Bündel:** roh **699 432 B** von 700 000 (vorher 698 975: **+457 B**), gzip 203 365 B von
  210 000 (vorher 203 213: +152 B). Zwischenstand nach Befund 5, 7 (Block-Knöpfe) und 8:
  699 162 B (+187); Befund 7 (ungefragte Züge) und 9 kosteten weitere 270 B. Es bleiben **568 B**;
  die Grenze ist nicht angefasst.
- **Nicht gelaufen:** die ganze Backend-Suite, die `*_pg`-Tests, die ganze E2E-Suite,
  `ng test ui-module` und `ng test studio` (dort nichts geändert). Keine Probe am laufenden System.

### Offen

- ~~**Ein weiteres unabhängiges Review** nach dieser Behebung (sicherheitsrelevant, ein MAJOR).~~
  Erfolgt: 0 CRITICAL, 1 MAJOR, 3 MINOR, 2 NIT — behoben in §22.
- **Die getippte Zustimmung bleibt ungebunden** (S1-E1): zweites Fenster; „ja“ im Augenblick einer
  neuen Vorschau.
- ~~**Clients ohne das Merkmal** zählen wie getippt: ein Widget-Bündel von vor diesem Stand (auch
  ein im Browser zwischengespeichertes — nach dem Deploy Hard-Reload), fremde Clients. Das Merkmal
  ist eine Angabe des Clients, kein Beweis (SR-E1, SR-E3).~~ Seit §22 (B-4) erkennt der Server den
  Text einer eben gezeigten Schnellantwort selbst; SR-E3 („keine Gegenprüfung“) ist damit überholt.
  **Auch SR-E1 ist berichtigt:** Text der Gastseite zählt nicht mehr wie getippt (§22, B-1).
- **Die Freigabe-Box eines Auftrags zeigt die Sperre nicht:** „Freigeben“ bleibt in der Schonfrist
  (wie schon während eines Zugs) wirkungslos, aber nicht sichtbar gesperrt
  (`ui-inhaltsrahmen/freigabe-liste`: `[disabled]` folgt nur dem eigenen Senden). Sichtbar machen
  heißt, das UI-Modul anzufassen — nicht in diesem Paket.
- **„Schon verarbeitet“ kennt den Fingerabdruck-Weg nicht:** löst die Werkzeug-Schleife ein
  (Angaben zu groß zum Merken, S1-E7), wird keine Kennung gemerkt; eine zweite Übertragung
  desselben Klicks bekommt dort weiter „gilt nicht mehr“.
- **`_abnahme_zuletzt` bleibt in der Sitzung stehen**, bis die nächste Abnahme es überschreibt
  (zwei kleine Felder; nach der Frist wirkungslos).
- **`_ungebeten` nach einem Gesprächswechsel mitten im Zug:** der Zug endet dann ohne
  `setLoading(false)`, der Merker gilt dem nächsten Zug mit — einmal 600 ms Sperre zu viel.
- **Bündel:** 568 B bis zur Grenze — die nächste Widget-Änderung braucht Platz (etwas nachladen).
- **Zeilenenden:** der Baum mischt CRLF und LF. Die in dieser Runde per Skript geänderten
  Backend-Dateien stehen jetzt durchgehend in LF (für git ohne Belang: `core.autocrlf`, Index in
  LF); die Frontend- und Doku-Dateien behielten ihre Enden.
- Unverändert aus §19: der Zug mit getipptem „ja“, der vor dem Einlösen endet; „Plan fortsetzen“
  ohne Kennung des Plans; Wahl-Chips ohne Marke des Laufs; der Deckel der Schnellantworten.
- **Deploy:** Backend-Image UND ein neues Widget-Bündel (anders als S1), danach Hard-Reload. Keine
  Migration, keine Variable. Neues Widget an altem Server: das Feld wird ignoriert. Altes Widget
  an neuem Server: der gebundene Chip gilt, Text-Chips zählen wie getippt.

## 22 Abschluss-Review behoben (21.11. vormittags)

Das abschließende, unabhängige Sicherheits-Review zu Paket H (§15, §20) und S1 (§19, §21):
**H: 0 CRITICAL, 0 MAJOR, 1 MINOR, 3 NIT — S1: 0 CRITICAL, 1 MAJOR, 3 MINOR, 2 NIT.** Dazu zwei
rote Tests der Suite, die mit dem Review nichts zu tun hatten. Alle zehn Befunde am Quelltext und
mit den Probe-Skripten des Reviews nachgeprüft — keiner war falsch, keiner zurückgewiesen. Schritt
0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Nur Backend, drei
Studio-Texte (Typnamen) und Doku; **kein Widget-Code** (das Bündel hat 568 B Platz). Nicht
committet, kein Server gestartet, kein Aufruf an einen echten MCP.

### Was jetzt zustimmt — und was nicht

Einer offenen Schreib-Vorschau stimmt zu: (1) der Chip unter der Vorschau (Aktion mit ihrer
Kennung, als Nachricht genau seine Beschriftung); (2) Text, den die Person selbst tippt oder
spricht — nach Erlaubnisliste, Veto, sonst dem Modell. **Nie**, und immer ohne Modell
(`write_approval.nicht_getippt`, eine Stelle für `setup` und das Einlösen):

- Text aus einem Klick auf eine Schnellantwort (`environment.eingabe: "chip"`, seit §21);
- **Text der Gastseite** (`from_host`) — neu;
- ein Zug mit **Tour-Signal oder Seiten-Ereignis** (`tour_action`, `page_event`) — neu;
- **genau der Text einer Schnellantwort der letzten drei Antworten**, auch ohne Merkmal — neu.

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| B-1 | MAJOR | Text der Gastseite (`from_host: true` — `startTask`, `setHostInstruction` mit sofortigem Auslöser) zählte wie getippt: bei offener Abnahme führte `startTask('ok')` / „Passt“ / „Ja, so ausführen“ die Änderung aus — die Seite bestätigte anstelle der Person | `nicht_getippt(req, entities)`: `from_host` zählt genau wie ein per Chip gesendeter Text — Urteil NEIN ohne Modell in `discard_stale_approval`, im Einlösen noch einmal geprüft. Die Vorschau fällt wie nach jedem Knopf. Doku berichtigt (`bewusste-vertragszusaetze.md`: „Gastseite zählt wie getippt“ ersetzt, mit Datum und Grund; `browser-plugin-einbindung.md`; Kommentare am Schema) |
| B-2 | MINOR | `_abnahme_zuletzt` wurde vor dem Aufruf geschrieben und blieb stehen, wenn der Aufruf nie hinausging (`busy`): ausgelastet → „nein“ → alter Chip hieß „schon verarbeitet – das Ergebnis steht oben“ | `_liegen_lassen` nimmt die Kennung wieder weg, wenn sie die der zurückgelegten Abnahme ist. Der alte Chip heißt dann „gilt nicht mehr“ (`chip_veraltet`) |
| B-3 | MINOR | Keine Unicode-Normalisierung: „ja ⓝⓔⓘⓝ“, „ok ⒩⒪“, „ja №“, „ja 🇳🇴“, „ok 👎“, „ja ❌“ waren glatte Zustimmungen; ein zerlegter Umlaut fiel aus der Liste | `domain/zustimmung`: NFKC vor der Wortliste (`_normal`), auch für das Fragezeichen; Absage-Zeichen 👎 ❌ ✖ ❎ 🚫 ⛔ 🛑 🙅 (Varianten enthalten sie) sind ein Veto; Buchstaben als Symbol (U+2460–24FF, U+1F100–1F1FF: eingekreist, geklammert, im Quadrat, Regionalzeichen) sind fremde Buchstaben. Geprüft wird der rohe UND der normalisierte Text. `chip_kennung` vergleicht die Beschriftung in Normalform |
| B-4 | MINOR | Ohne `environment.eingabe` (altes, zwischengespeichertes Bündel; fremder Client) war der Text einer Schnellantwort von getipptem nicht zu unterscheiden | `services/schnellantwort_merker` (neu): der Server merkt sich Abdrücke (SHA-256 der Normalform, 16 Hex-Zeichen) der TEXT-Chips seiner letzten drei sichtbaren Antworten in `entities["_schnellantworten"]` (höchstens 40). Genau dieser Text ohne Merkmal zählt als Klick. Gemerkt wird in `api/chat` neben der Verbrauchsbuchung — der einen Stelle, die jeder Zug passiert. Das Merkmal selbst wird ohne Rand und ohne Groß/Klein gelesen |
| B-5 | NIT | Der Tour-Chip (`tour_action: start`, „Web-Tour starten“) trägt kein Merkmal — bei offener Abnahme fragte `setup` das Modell | jeder Zug mit `tour_action` oder `page_event` ist NEIN ohne Modell (in `nicht_getippt`) |
| B-6 | NIT | Der Grund `chip_verarbeitet` fehlte in `freigabe_zug._LIEGT_BEREIT`: über der noch offenen Freigabe eines Laufs standen ihr Chip UND „Vorschau erneut zeigen“ | ergänzt. Dazu: fiel die Abnahme bei einem dieser Gründe weg (ohne ganze gemerkte Vorschau), liegt nichts bereit — dann stehen „Vorschau erneut zeigen“ und „Ablauf abbrechen“ darunter statt gar nichts |
| A-1 | MINOR | Nach dem Löschen schrieb der Lauf nur `ablage` neu; der abhängige Teil `strukturdokument` behielt `{quelle: wlo, ref: <gelöschter Knoten>}` — der nächste Lauf bot eine gelöschte Datei als lesbares Strukturdokument an | `vorgang_teil.mit_folgeteil(ablage, lader)` — eine Stelle für beide Wege (Ablegen und Löschen): `ablage` und, wenn sich seine Knoten ändern, `strukturdokument`. `treiber.weiter_freigabe` schreibt beide und gibt sie den Folgeschritten |
| A-2 | NIT | „In WLO behalten“ trug nur `{ablauf}` — der Knopf einer früheren Vorlage (oder eines früheren Laufs desselben Ablaufs) beendete den Schritt, an dem der Lauf jetzt wartet | der Knopf trägt `lauf.freigabe_id` (`freigabe_zug._behalten`, alle fünf Stellen); `behalten` vergleicht — ohne Kennung gilt er nur, solange der Lauf ohne Vorlage wartet. Sonst „Diese Wahl gilt nicht mehr“, der Lauf wartet weiter |
| A-3 | NIT | Nach einem alten Chip lud der Satz am Löschschritt zum Ändern ein („schreib es mir“); `write.confirmOnlyByButton` sagte „bisher wurde nichts gelöscht“, auch nach einem angelaufenen Plan | an einem Werkzeug nur im Ablauf: `write.chipStaleCurrentOnlyButton` / `write.chipDoneOpenOnlyButton` (de/en) nennen den Knopf. `write.confirmOnlyByButton`: „mit dieser Nachricht wurde nichts gelöscht“ — das stimmt in jedem Fall |
| A-4 | NIT | `gliederung_loeschen._will_einloesen` und `write_approval.schon_verarbeitet` riefen `chip_kennung(req)` ohne den Zustand des Zugs | beide geben `session_state` mit (`schon_verarbeitet(req, session_state)`) |
| T1 | Suite | `test_log_ohne_inhalt`: `services/mcp/client.py` — die Hülle `_filterwerte` kannte der Wächter nicht | geprüft: sie gab nur aus, was `log_inhalt.filterwerte` liefert, mit einem Wert weiter gekürzt. Die Regel steht jetzt IM Helfer: `filterwerte(argumente, nur_anzahl=…)`; der Aufruf nennt ihn beim Namen. Der Wächter ist unverändert |
| T2 | Suite | `test_restbefunde_rb2`: drei Typen ohne Namen im Studio | `wlo.gliederung@1`, `wlo_delete_own_content@1`, `wlo.gliederung-bericht@1` in `TYP_NAMEN`, Namen de/en im Katalog |

### Entscheide

- **AR-E1 — `from_host` zählt genau wie ein Chip-Text** (Auftrag). Der gebundene Chip unter der
  Vorschau bleibt davon unberührt (wie bei `eingabe: "chip"`): das Widget sendet ihn nie als
  Auftrag der Seite. `from_host` bleibt ein Merkmal, kein Recht — es nimmt jetzt etwas weg.
- **AR-E2 — „zuletzt verbraucht“ bleibt VOR dem Aufruf gemerkt** und fällt bei „ausgelastet“
  wieder weg. Erst nach der Antwort zu merken, hieße: bricht der Zug während des Aufrufs ab, sagt
  die zweite Übertragung „mit diesem Klick wurde nichts ausgeführt“ — die teure Richtung.
- **AR-E3 — Die Normalisierung nimmt nur weg.** Was sie zu ASCII macht („ℹ“ → „i“, Buchstaben
  voller Breite „ｊａ“), war bisher fremd und bleibt es (roher Text mitgeprüft); über solche Sätze
  urteilt das Modell. Einzige neue glatte Zustimmung: der zerlegte Umlaut — derselbe Buchstabe.
  Buchstaben als Symbol sind kein Veto (was gemeint ist, weiß die Liste nicht), nur „nicht glatt“.
- **AR-E4 — Gemerkt wird in `api/chat`, nicht in `turn_persist`.** Schnellantworten entstehen an
  vielen Stellen (früher Ausgang einer Direkt-Aktion, Tour, Begrüßung im Hintergrund, Ablauf);
  `turn_persist` sieht nur den gewöhnlichen Zug. Geschrieben wird der Stand der DATENBANK mit dem
  einen Schlüssel (`sitzung_entities_frisch`, danach `update_session` oder Freigeben der
  Zeilensperre) — nicht der Zustand des Zugs: ein Hintergrund-Zug verwirft eine offene Abnahme
  bewusst nur im Speicher. Preis: je Zug mit Text-Chips ein Lesen und ein Schreiben mehr; ohne
  Text-Chips und ohne Gemerktes kein Zugriff.
- **AR-E5 — Was in der Liste steht:** nur Text-Chips (nicht `__action__|…`, `__guide__|…`), der
  Abdruck in voller Liste VOR dem Kürzen durch die Widget-Modi (eine Obermenge: mehr NEIN, nie
  weniger). Eine sichtbare Antwort ohne Text-Chips zählt mit (ältere altern), ein stummer
  Hintergrund-Zug nicht. **Wer genau den Text einer eben angebotenen Schnellantwort tippt, zählt
  als Klick** — bewusst; der Bestätigungs-Chip ist ein Aktions-Chip, seine Beschriftung abzutippen
  stimmt weiter zu.
- **AR-E6 — `write.confirmOnlyByButton` ohne Bedingung.** `plan_angelaufen` steht am Lauf im
  Vorgang, nicht in der Sitzung; statt dort nachzulesen, sagt der Satz nur, was feststeht (wie
  S1-E5): „mit dieser Nachricht wurde nichts gelöscht“.
- **AR-E7 — Ein veralteter „In WLO behalten“-Knopf beendet nichts** und bekommt den vorhandenen
  Satz `action.ablauf.wahlVeraltet` (kein neuer Text).
- **AR-E8 — T1 am Helfer, nicht am Wächter.** `_filterwerte` in die Liste der Helfer des
  Wächters aufzunehmen, hätte jeden gleichnamigen privaten Helfer irgendwo im Quelltext
  freigestellt. `filterwerte(nur_anzahl=…)` kann nur kürzen.

### Tests rot → grün

- **Neu:** `tests/test_abschluss_review.py` (95), `tests/test_abschluss_review_pg.py` (2, echtes
  Postgres in einer Wegwerf-Datenbank: geschrieben wird der Stand der Datenbank mit dem einen
  Schlüssel; keine Zeilensperre bleibt stehen), vier Fälle in `tests/test_log_inhalt.py`.
- **Rot vor dem Code** (je mit Gerüst, damit die Tests laufen statt am Import zu scheitern):
  B-3 25 von 36; B-1/B-2/B-4/B-5 26 rot / 50 grün — darunter „`startTask('ok')` löst ein“
  (viermal), „Web-Tour starten“ fragt das Modell, „schon verarbeitet“ nach „ausgelastet“;
  B-6/A-1…A-4 14 rot / 79 grün — darunter das Strukturdokument mit dem gelöschten Knoten, der
  alte „In WLO behalten“-Knopf beendet den Lauf, beide Knöpfe unter der offenen Freigabe. T1 und
  T2 waren schon rot (`2 failed, 6 passed`), dazu vier neue Fälle für `nur_anzahl` rot.
- **Gegenproben** (Stelle im Speicher des Testlaufs auf den alten Stand gesetzt, keine Datei
  angefasst; `tests/test_abschluss_review.py`, ohne Eingriff 95 grün): `nicht_getippt` nur mit
  dem Merkmal → 14 rot; `war_schnellantwort` immer falsch → 10; ohne Normalform → 8; ohne
  Absage-Zeichen → 10; `_LIEGT_BEREIT` ohne den Grund → 2; `mit_folgeteil` nur mit `ablage` → 2;
  „In WLO behalten“ ohne Vergleich der Kennung → 2. PG: ohne das Freigeben der Verbindung
  scheitert der Sperren-Test an `lock timeout`.
- **Angepasst** (neues Verhalten, nichts abgeschwächt): `tests/test_h_review.py` (1) — „In WLO
  behalten“ drückt den gezeigten Knopf mit seiner Kennung statt eines nachgebauten ohne.
- **Probe-Skripte des Reviews** nach der Behebung: `probe_s1.py` 60 bestanden, 7 rot — genau die
  sieben Zusicherungen, die das ALTE Verhalten festhielten (Text der Gastseite löst ein; `Chip`,
  ` chip`, `CHIP`, `chip ` zählen wie getippt). In seiner Liste „soll kein Ja sein“ ist kein Satz
  mehr eine glatte Zustimmung.
- **Läufe (grün):** die Auswahl des Auftrags (zehn genannte Dateien, die neuen und
  `zustimmung|write_approval|tool_loop|turn_persist|freigabe|paket_s|host|from_host|vertrag|einbindung|quick`):
  41 Dateien, 1133 bestanden. Breiter (jede Testdatei, die eine der geänderten Stellen nennt,
  mit `*_pg`): 313 Dateien, 7494 bestanden, 2 übersprungen, in 14:42 min — vor den letzten
  beiden Eingriffen (roher Text in `_fremde_buchstaben`, ganze Text-Schlüssel) gestartet; danach
  die Auswahl des Auftrags noch einmal. Die ganze Backend-Suite auf dem Endstand (689 Testdateien, mit `*_pg`): 12958 bestanden, 5 übersprungen, in 29:00 min. `ruff check src tests`: sauber.
  `export_openapi.py --check`: „openapi contract unchanged“; `export_area_schemas.py --check`:
  „area schemas unchanged“. Studio: `npx ng test studio --watch=false` mit den i18n-Specs und
  `ablauf-daten.component.spec.ts`: 14 Dateien, 73 Tests.
- **Nicht gelaufen:** `ng test ui` / `widget` (kein Widget-Code geändert), die ganze Studio-Suite,
  E2E, ein Lauf gegen einen echten MCP. Kein Bündel gebaut.

### Offen

- **Ein weiteres unabhängiges Review** — wieder ein MAJOR in einem sicherheitsrelevanten Teil
  (Regel: bis keiner übrig ist).
- **Grenzen der Liste der Schnellantworten (AR-E5):** Chips von Blasen, die mehr als drei
  Antworten zurückliegen, und die Start-Pillen der Begrüßung, die das Widget selbst zeigt (ohne
  Zug), stehen nicht darin — dort zählt ein Client ohne Merkmal weiter wie getippt. Mit dem
  Merkmal (jedes Widget ab §21) gilt die Liste gar nicht erst.
- **Die getippte Zustimmung bleibt ungebunden** (S1-E1) — unverändert.
- **Andere Leser des Urteils ohne `setup`** (`tool_loop` Fingerabdruck-Weg,
  `freigabe_zug.vor_einloesen`, `gliederung_loeschen._will_einloesen`) nehmen ohne gespeichertes
  Urteil weiter die Erlaubnisliste (`zustimmung_pruefen.zugestimmt`) und fragen `nicht_getippt`
  nicht. Im Graphen fällt das Urteil immer in `setup`; keiner dieser Wege löst selbst ein, außer
  dem Fingerabdruck-Weg der Werkzeug-Schleife.
- **`_abnahme_zuletzt` nach „ausgelastet“:** die Kennung einer DAVOR verbrauchten Abnahme ist dann
  überschrieben und weg — ihre zweite Übertragung hieße „gilt nicht mehr“ (zwei Abnahmen und ein
  „ausgelastet“ innerhalb der Frist).
- **Dateigrößen:** `write_approval.py` 1158 Zeilen (war 1092), `freigabe_zug.py` 739 (714),
  `treiber.py` 1350 (1346). Nicht in diesem Paket geteilt.
- **Der Satz für einen veralteten „In WLO behalten“-Knopf** ist der allgemeine („Diese Wahl gilt
  nicht mehr — der Ablauf steht inzwischen woanders.“); darunter stehen keine Knöpfe — die
  nächste Antwort trägt sie wieder.
- **Deploy:** Backend-Image; Studio-Bündel neu (drei Typnamen). Kein Widget-Bündel, keine
  Migration, keine Variable, kein Werksabgleich. **Verhalten ändert sich für Einbindungen:** eine
  Gastseite kann eine Schreib-Vorschau nicht mehr anstelle der Person bestätigen
  (`startTask('ok')` verwirft sie).
- Keine Probe am laufenden System (kein Server gestartet).

## Durchtest 21.11.

**Aufbau:** echte HTTP-Züge gegen einen eigenen Server (Port 8117, aktueller Arbeitsstand) an der
Wegwerf-DB `boerdi_fs_durchtest` (migriert bis 0023, Seeds ab Werk; danach gelöscht), OpenAI nativ
`gpt-6-luna`, `MCP_SERVER_URL` unerreichbar (kein echter MCP, keine Schreibwege), Studio-Schlüssel
nur für diesen Prozess. Chat-Züge öffentlich wie das Widget, umgeschaltet über die Studio-Routen
(`PUT /api/config/data/…`). Kein Code, Seed oder Test geändert; Skripte und Protokolle im Scratchpad
(`fs/`, Bericht `fs/durchtest.md`). Die Skripte der früheren Durchtests (`uo/`, `g2/`, `r3/`) lagen
nicht mehr vor und sind neu geschrieben; die Wege liest der Fahrer aus
`tests/test_fuehrung_durchspiel.py` (`WEGE`).

| Nr | Prüfung | Ergebnis |
|---|---|---|
| 1 | Führung gegen Tour, 35 Wege / 111 Züge je Modus (Tour an + Führung aus; Tour an + Führung an), Host NICHT gestrichen — Chips: Beschriftung, Reihenfolge, Ziel in allen 95 festen Zügen gleich; je Modus 44 Seiten-Chips, alle `https://wp-test.wirlernenonline.de/…`, keiner relativ; KI-Züge an denselben 14 Stellen | grün (FS-1 behoben) |
| 1 | dieselbe Fahrt, Texte samt Links: **18 von 111 Zügen weichen ab** (`einstieg_*` 7, `kontakt` 6, `loesungen_*` 3, erneut gezeigter Lösungsschritt 2) — Befund B-1 unten | **rot** |
| 2a | Tour an, Führung an, Tour-Chip (`tour_action: start`, „Web-Tour starten“): `ABLAUF: fuehrung/intro`, `ui.ablauf {id: fuehrung, nr: 1, von: 5, wartet_seite, fuehrung: true}`, `tour: null`, Chip `__fuehrung__|Zur Startseite|https://wp-test…/home/` | grün |
| 2b | getippt „Führung starten“, „Führe mich durch die Webseite“ → Ablauf; „rundgang“ aus den Wendungen des Ablaufs genommen (Kopie in der Wegwerf-DB), getippt „Ich hätte gern einen Rundgang“ → eingebaute Tour (`TOUR:intro`, `tour.active`); im selben Stand „Führung starten“ und der Tour-Chip → Ablauf; Wendung zurück → Ablauf | grün |
| 2c | Führung aus: Tour-Chip und „Führung starten“ → eingebaute Tour (`TOUR:intro`, Chip `__guide__|…`) | grün |
| 2d | Tour-Chip → „Ablauf abbrechen“ („Der Ablauf ist abgebrochen.“, kein `ui.ablauf`) → getippt „Kannst du die Tour starten?“ → der Ablauf startet erneut | grün |
| 3 | `GET /api/config/ablaeufe`, `tour_stand`: Führung an → `ersetzt` (Tour an wie aus); Führung aus + Tour an → `eingebaut`; Führung aus + Tour aus → `keine`; mit einem zweiten Ablauf mit Tour-Chip davor → `anderer` bzw. `aus`; der mit `voraussetzungen: [anmeldung]` → `nur_angemeldet`. „Startet durch“ (Führung: Knopf, Text, 31 Wendungen, Beispiel `web-tour`; Themenbaum: Knopf, KI direkt, 23 Wendungen) und „Verwendet“ (Themenbaum: 7 Werkzeuge, `ui_upload`, `ui_strukturentwurf`, Flow `node-metadata-write`, `flow_schreibt: true`) | grün |
| 3 | `POST /api/config/ablauf-pruefen`: Führung (38 Schritte) 0 Befunde, Hinweis „Seiten führen zu: wp-test.wirlernenonline.de (34 Schritte)“, dazu `tour_chip_inaktiv` bzw. aktiv `tour_chip_ersetzt`; Themenbaum (44 Schritte) 0 Befunde, 0 Hinweise | grün |
| 3 | `GET /api/config/choices`: `ablauf_module` 9, `agent_werkzeuge` 11, `ablauf_flows` 1 (`schreibt: true`), `ablauf_werkzeuge` 36 (22 schreibend; `wlo_delete_own_content` dabei, `wlo_delete_content` nicht) — Einträge `{value, label, art, schreibt bzw. titel}`; `GET /api/config/ui-module`: `daten_sind_parameter: true` nur bei `ui_upload`; ohne Schlüssel je 401 | grün |
| 4 | Themenbaum, Chat-Weg: Knopf → „Ein Dokument mit Gliederung …“ → `POST /api/ui/dokumente` (Rolle `struktur`, .md) 200 → `bereitgestellt`/`ort: chat` → Fragen → `entwurf_dokument`, Leiste dort **„8 von 8“** (davor 1–3 von 12, 4–7 von 9) → „Entwurf erstellen“ (10,7 s): `ui_strukturentwurf`, `quelle: dokument`, die fünf Abschnitte des Lehrplans → „Übernehmen“ → `themenbaum/ende`, kein Lauf mehr, **keine** Frage „Behalten oder aus WLO löschen?“ | grün |
| 5 | `from_host: true` mit „ok“ und `environment.eingabe: "chip"`: 200, normale Antwort, kein `prepared_write`; an der Frage eines Ablaufs bleibt der Lauf stehen („Bitte wähle einen der Knöpfe.“); `eingabe` mit 17 Zeichen → 422 | grün (nur Annahme) |

**Befund B-1 — die Links der Führungs-Texte fallen im Ablauf an der HTTP-Grenze aus dem Text**
(Folge von FS-1; nicht behoben, nichts geändert). Die Tour liefert `- [WLO-Redaktionssoftware](https://wp-test…)`
im Text; der Ablauf liefert denselben Text ohne die Links, dazu `web_links` und einen Block
`ui_linkbox`. Ursache: `services/widget_postprocess.py:116` nimmt nur Antworten mit `resp.tour` vom
Nachlauf aus; die festen Texte eines Ablaufs gehen durch die Link-Auslagerung (`:748`,
`domain/url_helpers._extract_web_links_from_text`), deren Muster `https?://` verlangen — mit den
relativen Pfaden von vor FS-1 griff sie nicht (Gegenprobe mit derselben Funktion: relativ → Text
unverändert; volle Adresse → ausgelagert). Wirkung: Aufzählungszeilen mit Link entfallen (die
Überschrift „**Für Lehrkraft besonders relevant:**“ steht ohne Liste da), Links im Fließtext werden
zu bloßen Wörtern; die Linkbox zeigt höchstens 3 (`webseiten_max`), `web_links` höchstens 5 — in 5
der 18 Züge fehlen Links ganz in der Anzeige (zusammen 14; `loesungen_lehrkraft` 5 → 3, der erneut
gezeigte Lösungsschritt der Redaktionen 7 → 5 → 3). Der Verlauf trägt den ungekürzten Text ohne
Linkbox: live und nach dem Neuladen sieht dieselbe Blase verschieden aus. Sonst keine Abweichung:
wendet man die Funktion auf den Tour-Text an, sind alle 18 Texte gleich. Die Tests unterhalb der
HTTP-Grenze sehen den Nachlauf nicht (`test_fuehrung_durchspiel.py`, `test_fuehrung_wie_tour.py`:
195 bestanden). Nachstellen: Führung aktiv, `POST /api/chat` mit `message: "Web-Tour starten"`,
`environment: {page: "/home/redaktionen/", tour_action: "start"}` → `content` endet mit der
Überschrift, `web_links` 3 Einträge, `ui.ui_bloecke[0].modul: ui_linkbox`.

**Beobachtung ohne Befund:** ein zweiter unpassender Text an derselben Wahl-Frage geht an die KI
(der erste bekommt „Bitte wähle einen der Knöpfe.“); der Lauf bleibt stehen, die Chips der Frage
stehen darunter, der Wortlaut der KI war ungenau („Der Themenbaum-Ablauf startet jetzt …“).
`server.log` ohne Traceback und ohne ERROR; Warnungen nur vom unerreichbaren MCP; kein Schlüssel in
einem Protokoll.

**Grenzen:** kein Browser (was das Widget aus `content`, `web_links` und `ui_linkbox` zeigt, ist
nicht angesehen); kein MCP und keine Anmeldung — WLO-Ablage, Erschließen, die Frage „Gliederungsdatei
behalten?“ MIT WLO-Datei (Paket H) und das Einlösen einer Schreib-Vorschau (S1: kein „ok“ der
Gastseite, kein Text-Chip als Zustimmung) liefen nicht, das decken die Unit-Tests ab; KI-Züge nur als
„geht an die KI“ verglichen; `/api/chat/stream` nicht gefahren. Server beendet (Ports 8117 und 8118
frei), Wegwerf-DB gelöscht.

## Durchtest-Befund B-1 behoben (21.11.)

**Befund (Durchtest 21.11., oben):** an der HTTP-Grenze verlieren die festen Texte der Führung ihre
Links — 18 von 111 Zügen; die eingebaute Tour zeigt sie.

### Ursache (vor der Korrektur belegt)

`services/widget_postprocess._postprocess_response_for_widget_modes` nimmt nur Antworten mit
`resp.tour` vom Nachlauf aus (Z. 116). Der feste Text eines Ablauf-Schritts (`ui.fester_text`, gesetzt
in `ablauf/zug_basis.antwort` / `fester_text`, `seite_zug`, `freigabe_zug`) lief durch die
Link-Auslagerung am Ende des Nachlaufs (`domain/url_helpers._extract_web_links_from_text`): die ist
für Modelltext gedacht — Aufzählungszeilen mit Link werden gestrichen, Links im Fließtext zum bloßen
Wort, die Adressen wandern nach `web_links` (höchstens 5), und `api/publikum.antwort_fuer` leitet
daraus die Linkbox ab (zeigt 3). Ihre Muster verlangen `https?://`; erst seit FS-1 (volle Adressen)
greifen sie an den Texten der Führung.

Nachstellung auf Funktionsebene mit dem Seed-Text `einstieg_redaktionen` (drei Links), dieselbe
Kette wie `POST /api/chat` (Nachlauf, dann `antwort_fuer`):

| Antwort | `content` | `web_links` | Blöcke |
|---|---|---|---|
| Tour (`resp.tour`) | unverändert, 9 Zeilen | 0 | – |
| Ablauf (`ui.fester_text`) | 9 → 6 Zeilen, endet mit „**Für Redaktionen besonders relevant:**“ | 3 | `ui_linkbox` |
| Ablauf, relative Pfade (Stand vor FS-1) | unverändert | 0 | – |

### Korrektur

Eine Bedingung an der Stufe, die den Schaden macht (`widget_postprocess.py`, Link-Auslagerung):
trägt die Antwort `ui.fester_text`, bleibt ihr Text, wie die Redaktion ihn schrieb. Kein Sonderfall
für die Kennung `fuehrung` — jeder Ablauf, auch ein im Studio geschriebener Schritt-Text mit Links.
KI- und Agent-Schritte tragen `fester_text` nicht (`zug_basis`: nur ohne eingesetzten KI-Inhalt und
ohne Modul-Block) und werden weiter ausgelagert. Der Strom (`/api/chat/stream`) geht durch dieselbe
Funktion. Kein Widget-Code, kein Seed, kein Feld im Vertrag.

**Was der Freibrief der Tour sonst abdeckt — und was davon für feste Texte gilt** (die Tour
überspringt den ganzen Nachlauf):

| Stufe des Nachlaufs | fester Text eines Ablaufs |
|---|---|
| Link-Auslagerung des Textes (`web_links`, Linkbox) | **jetzt ausgenommen** (B-1) |
| Rückfall-Suche bei „Liefer-Aussage“ („Schau dir …“ steht in 30 Texten der Führung, `[ablauf-seite]` zählt als Suchanfrage) | greift schon bisher nicht: `ChatResponse.debug` ist ab Werk ein `DebugInfo` mit leerer Werkzeugliste → Tor „RAG-only“. Geprüft (Wegwerf-Test, vor der Korrektur grün), nichts geändert; der Grenz-Vergleich hält es fest (keine Suche, keine Karten) |
| Karten: Typfilter, Kuration, `card.link`, `guide_url`, Canvas-Abgleich, Adressen extern → Repository | unverändert — feste Antworten tragen keine Karten; trüge eine welche, bräuchte sie diese Stufen |
| `__guide__`-Chips als Zeilen in den Text | unverändert — feste Antworten tragen `__fuehrung__`- und `__action__`-Chips |
| Deckel der Schnellantworten (Anzeige-Regeln, Muster, Gastseite) | unverändert — Entscheide R2-e und O-B2 gelten weiter: Steuer-Knöpfe überstehen jeden Deckel (`wahl_knopf.ist_steuer_knopf`), der Rest folgt ihm; die Chips waren im Durchtest in allen Zügen gleich |
| Sperre der Suche nach dem Sicherheits-Gate (`blocked_tools`) | unverändert — betrifft nur die Suchen des Nachlaufs selbst |

Entscheid: kein ganzer Freibrief wie bei der Tour, nur die eine Stufe — die übrigen sind für feste
Texte wirkungslos oder gewollt, und ein Freibrief hätte die Deckel der Schnellantworten für jede
feste Antwort aufgehoben (gegen R2-e und O-B2).

### Tests rot → grün

- `tests/test_widget_postprocess_orchestrator.py`: `test_b1_der_feste_text_eines_ablaufs_behaelt_seine_links`
  (Text unverändert, keine `web_links`, keine Linkbox, Chips bleiben) — rot vor der Korrektur;
  `test_b1_gegenprobe_modelltext_wird_weiter_ausgelagert` (derselbe Text als Modellantwort: 5
  `web_links`, Linkbox) — grün vorher und nachher.
- `tests/test_fuehrung_durchspiel.py`: `test_b1_jeder_zug_zeigt_auch_an_der_http_grenze_dasselbe_wie_die_tour`
  — alle 35 Wege (`WEGE`) noch einmal, jede Antwort beider Maschinen durch Nachlauf und
  `antwort_fuer` (Werksdeckel der Schnellantworten 2, Rückfall-Suche als Attrappe, die etwas fände);
  verglichen: Text samt Links, Chips, `web_links`, Karten, Blöcke. Rot vor der Korrektur: 12 Wege
  (`einstieg_*`, `kontakt`, `loesungen_*`, jeweils am ersten abweichenden Zug). Der Vergleich prüft
  mit, dass der Nachlauf wirklich durchlief (er fängt jeden Fehler und gäbe sonst die Eingabe zurück).
- `tests/test_fuehrung_graph_pg.py` (echter Zug-Graph, Wegwerf-Postgres):
  `test_b1_an_der_http_grenze_traegt_die_fuehrung_die_links_der_tour` (die Nachstellung aus dem
  Durchtest: Tour-Chip auf `/home/redaktionen/`, Führung gegen Tour) und
  `test_b1_die_blase_der_fuehrung_sieht_live_aus_wie_im_verlauf` (live gegen den Verlauf, wie
  `GET /api/sessions/{id}/messages` ihn gibt: Text, Blöcke, `web_links`) — beide rot vorher.
- Gegenprobe mit dem fertigen Testsatz (Bedingung kurz herausgenommen): 15 rot, 83 grün; mit der
  Korrektur 98 grün. Verwandte Dateien (`fuehrung|tour|postprocess|widget_post|link|ablauf_g2|seite`,
  dazu `test_chat_endpoint.py`, `test_chat_stream.py`): 651 grün; alle Testdateien mit
  `fester_text`, Nachlauf, Linkbox oder `web_links` (40 Dateien, ohne `test_abschluss_review*`):
  1004 grün. `ruff check src tests`: sauber. Nachstellung von oben nach der Korrektur: Ablauf
  unverändert, 0 `web_links`, kein Block.

### Offen

- Kein echter HTTP-Zug und kein Browser nach der Korrektur (kein Server gestartet): die Kette ist
  auf Funktionsebene und im PG-Test nachgestellt; der Durchtest-Fahrer (`fahren.py`, `vergleich.py`)
  sollte die 111 Züge noch einmal fahren.
- Trüge eine feste Antwort je `__guide__`-Chips, hängte der Nachlauf sie weiter als Zeilen an den
  Text (heute kein solcher Fall).

## 23 Bestätigungs-Review behoben (21.11. mittags)

Das unabhängige Bestätigungs-Review nach §22 (Paket H und S1, sicherheitsrelevanter Teil):
**0 CRITICAL, 1 MAJOR, 3 MINOR, 4 NIT.** Alle acht Befunde am Quelltext nachgeprüft — keiner war
falsch, keiner zurückgewiesen. Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen),
dann der Code. Nur Backend und Doku; **kein Widget-Code**, kein Studio-Code. Nicht committet, kein
Server gestartet, kein Aufruf an einen echten MCP.

### Was jetzt zustimmt — und was nicht

Weiter genau zwei Dinge (§22): (1) der gebundene Chip unter der Vorschau; (2) Text, den die Person
selbst tippt oder spricht. Enger gefasst seit diesem Review:

- **Der Chip** ist nur ohne `from_host` ein Chip-Zug (Befund 7).
- **Getippter Text ist nur „glatt“** (Zustimmung ohne Modell), wenn jedes Wort UND jedes Zeichen
  auf einer Erlaubnisliste steht (Befund 3). Sonst Veto oder das Modell.
- **Der Text einer Schnellantwort der letzten drei Antworten ohne Merkmal** löst weiter nie ein.
  Stimmt er glatt zu und ist der Abdruck der einzige Grund, bleibt die Abnahme: die Vorschau
  erscheint erneut mit „Bitte bestätige mit dem Knopf unter der Vorschau.“ (Befund 2).
- **Die Werkzeug-Schleife** (Fingerabdruck-Weg) setzt den Schlüssel nur mit dem gespeicherten
  Ja-Urteil des Zugs ein (Befund 4).

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| 1 | MAJOR | `freigabe_zug.nach_plan`: nach „Plan abgelaufen“ (`plan_expired`) rief die Stelle `knoepfe(…)` ohne `freigabe_id` — der gezeigte Knopf „In WLO behalten“ trug nur `{ablauf}`, `behalten` wies ihn ab („Diese Wahl gilt nicht mehr“), der Lauf wartete weiter. Funktionsstörung in die sichere Richtung: geschrieben wurde nichts | `freigabe_id=marke.get("id")` wie an den anderen Stellen. Alle Aufrufe noch einmal gesucht: `knoepfe(` fünfmal (`zug_basis.antwort`, `vor_einloesen`, `nach_einloesen` zweimal, `nach_plan`), `_behalten(` zweimal (in `knoepfe`, `behalten_knopf`) — jeder gibt die Kennung der Vorlage mit |
| 2 | MINOR | Der Vergleich mit den gezeigten Schnellantworten (§22, B-4) trifft auch Text, den die Person wirklich tippt — ein „Ja“, wenn eine Antwort davor den Text-Chip „Ja“ zeigte: Urteil NEIN ohne Modell, die Vorschau fiel still, der Zug lief weiter und zeigte eine neue Vorschau, auf die das nächste „Ja“ wieder so traf | `discard_stale_approval`: ist der Abdruck der EINZIGE Grund (`_mit_merkmal` verneint: kein `eingabe: chip`, kein `from_host`, kein Tour- oder Seiten-Signal; keine Aktion, keine Modul-Antwort) und stimmt der Text glatt zu, ist das Urteil `NUR_KNOPF` — der vorhandene Weg des Löschschritts: die Abnahme bleibt, der Vorlauf zeigt Vorschau und gebundenen Chip erneut, Satz `write.confirmByButton` (de/en; am Werkzeug nur im Ablauf weiter `write.confirmOnlyByButton`). Kein Schreiben in diesem Zug. Über einer gekürzten Kopie bleibt der Chip mit Marke (die ganze Box stand direkt davor — dieselbe Regel wie bei „unklar“) |
| 3 | MINOR | Die Liste der Absage-Zeichen ließ sich nicht abschließen: „ja ✕“, „ok ✗“, „ja ✘“, „ja ☓“, „ja 🗙“, „ja ×“, „ja ⊘“, „ja ∅“, „ja ✋“, „ja 🤚“, „ok 🤦“, „ja 😡“, „ja ⏸“, „ja 🤔“, „ja ¿“, „ja ‽“, „¬ja“ und „ja“ mit Tag-Zeichen (U+E0000–E007F) waren glatte Zustimmungen | `domain/zustimmung._fremde_zeichen`: umgekehrt — glatt ist ein Satz nur, wenn jedes Zeichen Buchstabe, Ziffer, Leerraum, gewöhnliches Satzzeichen (`. , ! ; : - – — …`, Anführungszeichen, Klammern) oder ein Zustimmungs-Zeichen ist (👍 ✅ ✔ ☑ 🙂 😊 👌 🆗 🙏, mit Hautton und Darstellungs-Wähler direkt dahinter). Alles andere, auch unsichtbare und Format-Zeichen, ist „nicht glatt“ (kein Veto: das Modell urteilt). Die bisherige Liste bleibt ein Veto ohne Modell; das Fragezeichen wie bisher |
| 4 | MINOR | `tool_loop` (der einzige Leser, der selbst ausführt) nahm ohne gespeichertes Urteil die Erlaubnisliste über die Nachricht (`zustimmung_pruefen.zugestimmt`) — ohne zu wissen, woher sie kam | er liest `session_state[MERKER] is True`. Ohne Urteil aus `setup` setzt er keinen Schlüssel ein. `_nutzernachricht` entfällt dort |
| 5 | NIT | `schnellantwort_merker._text_chips` übersprang jeden Chip mit `__` am Anfang. Einen KAPUTTEN Aktions-Chip (`__action__\|Ja, bitte\|foo\|{kaputt`) sendet das Widget beim Klick aber als seine Beschriftung (`shell/input-routing.ts`) | `_als_text` bildet die Zerlegung des Widgets nach (`chips/action-qr.ts`): Parameter kein lesbares JSON-Objekt, keine Aktion oder kein Parameter-Teil → die Beschriftung wird gemerkt. Heile Aktions-Chips und `__guide__`/`__auth__` senden weiter keinen Text |
| 6 | NIT | Scheiterte `festhalten` (etwa am Lesen mit Zeilensperre), blieb die Sitzung des Zugs in einer gescheiterten Transaktion | `session.rollback()` im `except` (ein gescheiterter Rollback hält die Antwort nicht auf). Das Lesen wartet höchstens 2 s auf eine fremde Zeilensperre: `sitzung_entities_frisch(…, sperr_frist_s=…)` setzt `lock_timeout` nur für diese Transaktion |
| 7 | NIT | Doku: „eine Seite kann eine Schreib-Vorschau nicht anstelle der Person bestätigen“ — ein Skript im selben Dokument kann den Knopf klicken. Und ein Chip-Zug mit `from_host` löste ein | `docs/browser-plugin-einbindung.md`: „über die Einbindungs-API“, ausdrücklich keine Sicherheitsgrenze. `write_approval.chip_kennung` gibt mit `from_host` `None` zurück (das Widget sendet die Verbindung nie): der Zug zählt wie jede andere Direkt-Aktion, die Abnahme fällt |
| 8 | NIT | `test_b4_beide_wege_des_endpunkts_merken` zählte eine Zeichenkette im Quelltext | zwei Verhaltens-Tests: ein gestellter Zug durch `POST /api/chat` und durch den Strom (`_stream_turn`, mit der eigenen Sitzung des Zugs) — geprüft wird das Schreiben |

### Entscheide

- **BR-E1 — Befund 2 nimmt das vorhandene Urteil `NUR_KNOPF`** (kein neues): der Satz hängt am
  Werkzeug, der Grund im Debug-Block bleibt `nur_knopf` (steht in `freigabe_zug._LIEGT_BEREIT`, die
  Abnahme eines Laufs behält also ihre Knöpfe).
- **BR-E2 — Jeder Treffer frischt den Abdruck auf** (`schnellantwort_merker.auffrischen`). Nötig,
  weil die Abnahme jetzt mehrere Züge überdauert: ohne das alterte der Abdruck aus der Liste (drei
  Antworten), und der DRITTE Klick eines Widgets ohne Merkmal auf denselben alten Text-Chip „Ja“
  zählte als getippt und löste ein — im Test rot gesehen („eingeloest“ im dritten Zug). Die
  Zusage aus §22 (B-4) gilt damit auch bei Wiederholung.
- **BR-E3 — Geprüft wird in NFC und in NFKC** (wie `_fremde_buchstaben`: die Normalisierung nimmt
  nur weg). NFC, damit der zerlegte Umlaut derselbe Buchstabe bleibt, ein Durchstreichen
  (U+0336) aber nicht verschwindet. „🆗“ liegt im Block der Buchstaben als Symbol und ist dort
  ausgenommen. Der Verbinder (U+200D) steht nicht auf der Liste: keines der Zustimmungs-Zeichen
  braucht ihn. **Neu „nicht glatt“ — bewusst:** „ja“ mit einem Zeichen der Breite null (bis §22
  glatt), jedes Emoji außerhalb der Liste („ja 🎉“) und Zeichen wie `#`, `*`, `=`, `→`. Der Preis
  ist ein kurzer Aufruf des Modells.
- **BR-E4 — `zugestimmt` behält den Rückfall auf die Erlaubnisliste** für die Leser, die nicht
  selbst ausführen (`freigabe_zug.vor_einloesen`, `gliederung_loeschen._will_einloesen`) und für
  das Einlösen im Vorlauf, das die Herkunft selbst prüft (`nicht_getippt`). Nur die
  Werkzeug-Schleife verlangt das gespeicherte Urteil.
- **BR-E5 — Die kurze Sperrfrist als Angabe am Helfer** (`sitzung_entities_frisch(sperr_frist_s=…)`,
  `set_config('lock_timeout', …, true)`): der Helfer kannte sie nicht; die SQL-Anweisung gehört
  dorthin, nicht in den Dienst. 2 s — die Antwort wartet auf dieses Lesen, sonst gälte
  `DB_LOCK_TIMEOUT_S` (30 s). Am Postgres gemessen: die Frist gilt nur für die eine Transaktion.
- **BR-E6 — `_als_text` weist `NaN`/`Infinity` ab** (`parse_constant`): Python nimmt sie als JSON,
  der Browser nicht — sonst gälte der Chip hier als heil und dort als kaputt.
- **BR-E7 — Ein Chip-Zug mit `from_host` wird nicht eigens beantwortet:** er läuft wie jede
  unbekannte Aktion weiter (die Abnahme fällt, die Nachricht geht durch die Sicherheitsprüfung).

### Tests rot → grün

- **Neu:** `tests/test_bestaetigungs_review.py` (133), `tests/test_bestaetigungs_review_pg.py` (1,
  echtes Postgres, Wegwerf-Datenbank: eine fremde Zeilensperre hält `festhalten` rund 2 s auf, die
  Sitzung ist danach benutzbar, die kurze Frist gilt nicht weiter).
- **Rot vor dem Code:** erster Lauf der neuen Datei 60 rot / 72 grün — darunter der Knopf unter
  „Plan abgelaufen“ ohne Kennung und „Diese Wahl gilt nicht mehr“ (1), die still verworfene
  Vorschau nach dem getippten „Ja“ (2), 36 Zeichen-Proben und „ok 🆗“ (3), der Schlüssel ohne
  Urteil eingesetzt (4), sechs kaputte Chips (5), kein Rollback (6) und **ein Chip mit `from_host`,
  der schrieb** (7). Danach der Test zu BR-E2 rot („eingeloest“ beim dritten „Ja“), dann grün.
- **Gegenprobe zu Befund 8** (nur im Speicher, keine Datei angefasst): `festhalten` als leere
  Attrappe → beide neuen Endpunkt-Tests rot.
- **Angepasst** (neues Verhalten, nichts abgeschwächt):
  - `tests/test_abschluss_review.py`: „ja“ mit Zeichen der Breite null aus der Liste der glatten
    Zustimmungen genommen (BR-E3); `test_b4_text_einer_schnellantwort_ohne_merkmal_loest_nicht_ein`
    erwartet statt „der Zug läuft still weiter“ das Ende mit `nur_knopf` (weiter: kein Schreiben;
    ohne gemerkte Vorschau fällt die Abnahme, kein Knopf); die Attrappe `_Db._lesen` nimmt die
    neue Angabe; der Quelltext-Test ersetzt (Befund 8).
  - Tests der Werkzeug-Schleife, die auf den Rückfall bauten (Befund 4) — sie setzen jetzt das
    gespeicherte Urteil, wie `setup` es tut (`session_state[zustimmung_pruefen.MERKER]`):
    `tests/test_write_confirm.py` (der Harness `_lauf` setzt es aus der Nachricht:
    `test_bestaetigung_im_spaeteren_zug`, `test_das_ja_loest_die_abnahme_ein` und die Gegenproben
    daneben; `test_bestaetigung_auch_ohne_das_werkzeug_im_angebot` setzt es selbst),
    `tests/test_s1_review.py` (`test_der_fingerabdruck_weg_setzt_den_schluessel_nur_nach_einem_ja_ein`),
    `tests/test_mcp_vertrag_m5.py` (`test_die_werkzeug_schleife_loest_keinen_plan_ein`).
- **Läufe (grün):** die Auswahl des Auftrags (neun genannte Dateien, die zwei neuen und
  `zustimmung|tool_loop|turn_persist|freigabe|paket_s|quick|mcp_vertrag`): 34 Dateien, 1163
  bestanden (vor dem Eingriff ohne die neuen: 1029). Die ganze Backend-Suite: **13131 bestanden,
  5 übersprungen, 19 Warnungen in 28:43 min** — gestartet auf dem Endstand des Codes; während des
  Laufs nur noch ein Kommentar in `zustimmung_pruefen.py` und Doku geändert, danach die Auswahl
  noch einmal. `ruff check src tests`: „All checks passed!“. `export_openapi.py --check`:
  „openapi contract unchanged“; `export_area_schemas.py --check`: „area schemas unchanged“.
- **Nicht gelaufen:** `ng test` (kein Widget- und kein Studio-Code geändert), E2E, ein Lauf gegen
  einen echten MCP. Kein Bündel gebaut.

### Offen

- **Ob ein weiteres unabhängiges Review folgt** (wieder ein MAJOR in diesem Teil — diesmal eine
  Funktionsstörung in die sichere Richtung), ist zu entscheiden.
- **Vom Gastgeber gesetzte `__action__`-Chips werden nicht gefiltert**
  (`environment.forced_quick_replies`, `graph/nodes/assemble.py:50-58`) und **„Plan fortsetzen“
  trägt keine Kennung des Plans** (`plan_weiter` mit `{}`): eine Seite kann den Knopf unter jede
  Antwort setzen; den Klick sendet die Person.
- **Der Agent-Weg mit `write_mode: execute`** bestätigt im selben Lauf (bewusst; nur mit
  persönlicher Anmeldung, Pläne nur als Vorschau) — ohne Bindung an eine gezeigte Vorschau.
- **Die getippte Zustimmung bleibt ungebunden** (S1-E1) — unverändert.
- **Wer „Ja“ tippt, während „Ja“ als Schnellantwort in den letzten drei Antworten stand, kommt mit
  der Tastatur allein nicht weiter** (BR-E2 hält den Abdruck, solange derselbe Text ankommt): es
  bleibt der Knopf — oder ein anderer Wortlaut („Ja, so ausführen“, „ok“).
- **`nach_plan` ohne Marke** (der Plan war schon zu Zugbeginn abgelaufen): dort steht nur
  „Vorschau erneut zeigen“, „In WLO behalten“ erst wieder unter der neuen Box. Beim Prüfen
  gesehen, nicht geändert.
- **Dateigrößen:** `write_approval.py` 1198 Zeilen (war 1158), `freigabe_zug.py` 742 (739),
  `tool_loop.py` 1212 (1214). Nicht in diesem Paket geteilt.
- **Deploy:** nur das Backend-Image. Kein Widget- oder Studio-Bündel, keine Migration, keine
  Variable, kein Werksabgleich.
- Keine Probe am laufenden System (kein Server gestartet).

## 24 Folgerunde zum Bestätigungs-Review (21.11. nachmittags)

Das unabhängige Review der Korrekturen aus §23: **0 CRITICAL, 1 MAJOR, 1 MINOR, 5 NIT**, dazu vier
Beobachtungen (a–d) zum Prüfen. Alle Befunde am Quelltext nachgestellt — keiner war falsch.
Beobachtung a hat sich bestätigt und ist als **eigener Befund** geschlossen. Schritt 0:
`/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Nur Backend und Doku; **kein
Widget-Code**. Zeilenenden keiner Datei geändert. Nicht committet, kein Server, kein echter MCP.

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| 1 | MAJOR | Der Schutz vor altem Schnellantwort-Text alterte weg, solange die Abnahme offen blieb. Nachgestellt (durch `setup` und Vorlauf): eine Antwort vor der Vorschau bot „Ja“ und „Okay“; ohne Merkmal gesendet „Ja“ → `nur_knopf`, „Ja“ → `nur_knopf`, „Okay“ → **`eingeloest`**. Ebenso nach zwei „unklar“-Zügen. `auffrischen` (§23, BR-E2) hielt nur den einen getroffenen Abdruck | `services/schnellantwort_merker.py`: die offene Abnahme trägt eine eigene Menge (`_pending_write.qr`), die nur wächst. `merken` bindet vor dem Altern (`_binden`): `qr ∪= Fenster ∪ neue Abdrücke dieser Antwort` — bei jedem Merken mit offener Abnahme, im selben Schreiben wie das Altern. `war_schnellantwort` prüft Fenster ∪ Menge. Deckel 200 (`JE_ABNAHME`), darüber `qr_voll`: jeder Text gilt als möglicher Klick. `auffrischen` ist entfernt. `write_approval._neu_vorgelegt` gibt die Menge an die erneuerte Abnahme weiter (`uebernehmen`) |
| 2 | MINOR | Tests deckten drei Stellen nur scheinbar: die Attrappe in `test_preflight_node.py` gibt `setup` immer dasselbe `entities`-Objekt („im Speicher“ und „in der Datenbank“ nicht unterscheidbar); `_lauf` in `test_write_confirm.py` setzt das Urteil selbst; `NUR_KNOPF` nach der Frist und bei fremdem Aufrufer, `_als_text` gegen das Widget fehlten | `tests/test_bestaetigung_folgerunde.py`: eine Welt mit getrenntem Datenbank-Stand (Kopie beim Laden, Schreiben nur über `update_session`, Zugende über `festhalten`) — `NUR_KNOPF` mit Drosselung und mit einem Knoten, der vor dem Vorlauf antwortet, verliert die Abnahme wirklich; die Menge steht in der Datenbank. Das Urteil aus `setup` über den Vorlauf bis in die Werkzeug-Schleife (Fingerabdruck-Weg), mit `from_host` und `eingabe: chip` als Gegenproben. `NUR_KNOPF` nach der Frist (kein Knopf, Abnahme fällt) und bei fremdem Aufrufer (Hinweis zur Anmeldung). `_als_text` gegen alle Fälle aus `chips/action-qr.spec.ts`, dazu `NaN`/`Infinity` und `\|` im JSON-Teil |
| 3 | NIT | `is_affirmation("ja :(")` war wahr; U+037E (griechisches Fragezeichen) wird in jeder Normalform zu „;“ — „ok;“ glatt, „ok?“ Veto | `domain/zustimmung.py`: `_GESICHT` („:“ oder „;“ direkt an einer Klammer, auch mit Nase) macht den Satz „nicht glatt“ (`_fremde_zeichen`); U+037E ist am rohen Text ein Fragezeichen (`_zeichen_veto`) |
| 4 | NIT | Ziffern außerhalb von ASCII („ja ٠“, „ja ❶“, „ja 〇“) verschwanden als Trenner | `_fremde_buchstaben`: `isalnum` statt `isalpha` |
| 5 | NIT | `nur_knopf` ohne gemerkte Vorschau antwortete mit `write.chipStale` („mit diesem Klick …“), obwohl getippt wurde | `write_approval._zustimmung_unklar`: eigener Satz `write.confirmNotByText` (de/en) |
| 6 | NIT | `chip_kennung` nahm den Chip auch mit Tour-Signal oder Seiten-Ereignis | `write_approval.nicht_von_der_person` (`from_host`, `tour_action`, `page_event` — nicht `eingabe`) ist die eine Stelle für `chip_kennung`, `_mit_merkmal` und Befund a |
| 7 | NIT | `int(sperr_frist_s * 1000)` konnte 0 ergeben (in Postgres „ohne Frist“); `_als_text` fing `RecursionError` nicht — ein tief verschachtelter Chip ließ das Merken der ganzen Antwort ausfallen | `db_sessions.sitzung_entities_frisch`: `max(1, …)`; `_als_text`: `except (ValueError, RecursionError)` |
| a | **eigener Befund (bestätigt)** | `ablauf/auftrag_freigabe_zug.freigeben` prüfte die Herkunft nicht: ein Zug mit `from_host`, `tour_action` oder `page_event` und der Aktion `ablauf_auftrag_freigeben` **startete den schreibenden Auftrag** (im Test ging der Bestätigungsschlüssel an den MCP). Das Widget sendet das nie (`_hostTurn` gilt nur synchron um einen Auftrag der Gastseite) — eine falsch benutzte oder nachgebaute Anfrage schon | dieselbe Regel wie am Bestätigungs-Chip: mit so einem Merkmal startet nichts, die Freigabe bleibt für die Person offen, Satz `action.ablauf.freigabeNurKnopf` (de/en) und die Chips der Stelle |
| b | Beobachtung | Die Fehlerblase trägt den Text-Chip „Nochmal versuchen“ und ging am Merken vorbei | `api/chat._fehlerblase` merkt ihn (nur wenn die Blase gespeichert wurde; `festhalten` wirft nie) — beide Wege |
| c | Beobachtung | Nach einem Ja-Urteil und einem Ende vor dem Einlösen (Drosselung) bleibt die Abnahme in der Datenbank | Verhalten gelassen; der Kommentar im Kopf von `write_approval.py` („jeder andere Zug verwirft sie“) ist richtiggestellt |
| d | Beobachtung | Begrüßungs-Chips zeigt das Widget ohne Zug; der Server merkt sie nie | nur dokumentiert (`offene-befunde-und-todo.md`) |

### Entscheide

- **FR-E1 — Die Menge ist ein Feld der Abnahme** (`qr`, `qr_voll`), wie im Auftrag: sie stirbt mit
  ihr, kein eigenes Aufräumen. Gebunden wird IN `merken` — vor dem Kürzen des Fensters, im selben
  Schreiben. `festhalten` bleibt, wie es war; kein zusätzlicher Datenbankzugriff.
- **FR-E2 — Der erste Schnappschuss, am Code belegt:** `festhalten` läuft nach jedem Zug. Trägt
  die Antwort mit der Vorschau keine Text-Chips, kehrt es nur dann früh zurück, wenn auch das
  Fenster des Zugs leer ist — dann gibt es nichts zu binden. Sonst altert das Fenster, und
  dasselbe Schreiben nimmt es vorher an die Abnahme. Fällt ein Merken aus (Sperre, Fehler), ist
  auch nichts gealtert: das nächste holt das Fenster noch ganz. Beides als Test.
- **FR-E3 — `auffrischen` ist entfernt**, nicht als zweite Linie behalten: der Treffer steht in
  der Menge, die nicht altert.
- **FR-E4 — Über dem Deckel geschlossen:** mit `qr_voll` ist `war_schnellantwort` für jeden Text
  wahr — eine glatte Zustimmung bekommt „bitte den Knopf“, alles andere NEIN ohne Modell. 200
  Abdrücke sind weit über dem, was eine Abnahme in zehn Minuten sieht.
- **FR-E5 — Nur die im selben Zug ERNEUERTE Vorschau erbt die Menge** (`_neu_vorgelegt`: dieselben
  Angaben, neuer Schlüssel). Eine andere neue Vorschau (das Modell legt nach einem
  Änderungswunsch neu vor) beginnt mit dem Fenster ihres Zugs: Abnahmen entstehen an vier
  Stellen (`tool_loop`, Agent, `freigabe_zug.merken`, `_neu_vorgelegt`), und die alte ist beim
  Merken schon ersetzt. Für sie gilt die bekannte Grenze des Fensters (drei Antworten).
- **FR-E6 — `nicht_von_der_person` ohne `eingabe`:** ein Klick auf einen Knopf trägt das Merkmal
  gerade. Es nimmt nur weg und ist keine Sicherheitsgrenze.
- **FR-E7 — Das Gesicht mit Nase zählt mit** („:-(“, „;-)“). Damit ist auch „ja (ok): los“ nicht
  glatt — dann urteilt das Modell.
- **FR-E8 — Die Tour in den Tests als „der Zug endet nach `setup`“** (ohne den Tour-Knoten und
  seine Konfiguration): mehr tut die Tour an dieser Stelle nicht — `setup` hat die Abnahme aus
  der Datenbank genommen, niemand schreibt sie zurück.
- **FR-E9 — „Bis in die Werkzeug-Schleife“ ohne den ganzen Graphen:** `setup`, Vorlauf, dann die
  Schleife mit genau dem Zustand des Zugs (`graph/nodes/respond.py` reicht `ctx.session_state`
  durch). Der Graph selbst bräuchte Attrappen für sieben weitere Knoten.

### Tests rot → grün

- **Neu:** `tests/test_bestaetigung_folgerunde.py` (71).
- **Rot vor dem Code:** erster Lauf 38 rot / 31 grün — darunter „Ja, Ja, Okay“ mit `eingeloest`
  an dritter Stelle, „zweimal unklar, dann Okay“ → `eingeloest`, „viele Züge, dann ein alter Chip“
  → `eingeloest`, die erneuerte Vorschau (das „Okay“ ging als Schreibaufruf hinaus), sieben
  Smileys, drei griechische Fragezeichen, vier Ziffern, der Satz „mit diesem Klick“ (de/en), der
  Chip mit Tour-Signal (er SCHRIEB), die Sperrfrist `0ms`, der tief verschachtelte Chip — und
  **dreimal die Freigabe eines Auftrags** (der Bestätigungsschlüssel ging hinaus). Die 31 grünen
  sind die Fälle, die bestehendes Verhalten festnageln (getrennter Datenbank-Stand, Frist,
  fremder Aufrufer, Parität mit dem Widget).
- **Gegenproben** (nur im Speicher): `_binden` ohne Wirkung → drei rot; `uebernehmen` ohne
  Wirkung → der Test der erneuerten Vorschau rot.
- **Angepasst** (neues Verhalten, nichts abgeschwächt): `tests/test_abschluss_review.py` und
  `tests/test_abschluss_review_pg.py` (je 1 — die offene Abnahme trägt nach dem Merken ihr Feld
  `qr`; sonst ist sie unverändert); `tests/test_bestaetigungs_review.py` (nur der Kommentar zum
  entfallenen Auffrischen).
- **Läufe (grün):** die Auswahl rund um Zustimmung und Abnahme — 55 Dateien, 1667 bestanden (die elf Dateien der früheren Auswahl, die neue und `zustimmung|tool_loop|turn_persist|freigabe|paket_s|quick|mcp_vertrag|paket_n4|auftrag|i18n|hintergrund`, dazu Chat-Endpunkt, Strom, Vorlauf, Logs). Die ganze
  Backend-Suite: **13202 bestanden, 5 übersprungen, 19 Warnungen in 27:00 min**. `ruff check src tests`: „All checks passed!“.
  `export_openapi.py --check`: „openapi contract unchanged“; `export_area_schemas.py --check`:
  „area schemas unchanged“.
- **Nicht gelaufen:** `ng test` (kein Frontend-Code geändert), E2E, ein Lauf gegen einen echten
  MCP oder echtes Kestra. Kein Bündel gebaut.

### Offen

- **Ein weiteres unabhängiges Review** — wieder ein MAJOR in diesem Teil, dazu der eigene Befund a.
- **Empfohlener Strukturschritt (eigenes Paket):** ein positives Merkmal für getippte Eingaben
  (`eingabe: "getippt"`), ohne das kein Text zustimmt. Der Rückfall für Clients ohne Merkmal
  bleibt sonst eine Näherung. Braucht eine Widget-Änderung (568 B frei) und die Umstellung der
  Test-, Golden- und Eval-Züge.
- **Eine andere neue Vorschau erbt die Menge nicht** (FR-E5); **Begrüßungs-Chips** kennt der
  Server nicht (d); **Ja mit frühem Ausgang** lässt die Abnahme stehen (c).
- **Vom Gastgeber gesetzte `__action__`-Chips**, **„Plan fortsetzen“ ohne Kennung**, **Agent mit
  `write_mode: execute`** — unverändert offen (§23).
- **„Abbrechen“ an der Box eines Auftrags** (`verwerfen`) prüft die Herkunft weiter nicht: es
  startet nichts, der Lauf nimmt den Ersatzweg. Beim Prüfen gesehen, nicht geändert.
- **Dateigrößen:** `write_approval.py` 1224 Zeilen, `schnellantwort_merker.py` 227.
- **Deploy:** nur das Backend-Image. Keine Migration, keine Variable, kein Bündel.
- Keine Probe am laufenden System (kein Server gestartet).

## 25 Drittes Bestätigungs-Review (21.11. abends)

Das unabhängige Review der Folgerunde (§24): **0 CRITICAL, 1 MAJOR, 2 MINOR, 2 NIT.** Den MAJOR
hat die Koordination selbst behoben (Befund 1, hier mit aufgenommen); der Rest in dieser Runde.
Schritt 0: `/better-coding-workflow`. Tests zuerst (rot gesehen), dann der Code. Nur Backend und
Doku; **kein Widget-Code**. Zeilenenden keiner Datei geändert. Nicht committet, kein Server.

### Die Befunde und was jetzt gilt

| # | Schwere | Befund | Jetzt |
|---|---|---|---|
| 1 | MAJOR | Der Deckel der Schnellantworten strich den Bestätigungs-Chip (`widget_postprocess.py`, Werkswert `max_count: 2`): am Löschschritt (Chip, „In WLO behalten“, „Ablauf abbrechen“) blieben nur die zwei Steuer-Knöpfe — die Gliederungsdatei ließ sich mit Werkseinstellung nie löschen. Ebenso fehlte der Chip nach „bitte den Knopf“ (`nur_knopf`) | `abnahme_bestaetigen` steht in `domain/wahl_knopf._STEUER_AKTIONEN`: kein Deckel streicht ihn (`widget_postprocess`, `turn_persist`, `begrenze_pillen`, `auth_qr`). Tests: `tests/test_abnahme_chip_deckel.py` (17, zehn davor rot); umgestellt `test_r2e_steuer_knoepfe.py`, `test_s1_freigabe_an_vorschau.py`, `test_turn_persist.py` |
| 2c | MINOR | Fiel `festhalten` aus (Sperrfrist 2 s, Datenbankfehler), standen die Text-Chips der Antwort weder im Fenster noch an der Abnahme — die Antwort ging trotzdem mit ihnen hinaus, ihr Klick aus einem Widget ohne Merkmal zählte wie getippt | `schnellantwort_merker.festhalten` meldet es (`False`); `api/chat._schnellantworten_merken` nimmt dann die Text-Chips aus der Antwort (`ohne_text_chips`: Aktions-Chips, Steuer-Knöpfe und Lotsen-Chips bleiben) — für `POST /api/chat`, den Strom und die Fehlerblase. Log-Zeile nur mit Zahlen |
| 2d | (zu 2) | Mehr als 40 Text-Chips einer Antwort wurden ohne offene Abnahme still gekürzt (praktisch unerreichbar) | geschlossen über denselben Weg: `festhalten` meldet „nicht gemerkt“, die Antwort zeigt keinen Text-Chip |
| 2a/2b | (zu 2) | Das Fenster reicht drei Antworten vor eine Vorschau zurück; eine neue Abnahme erbt die Menge nicht | bleibt wie dokumentiert (§24, FR-E5). Dazu die Beobachtung des Reviews: das Widget zeigt die Chips JEDER Blase des laufenden Gesprächs anklickbar (`chat-shell.component.html:237-248`), erst ein Neuladen nimmt sie weg — der Strukturschritt `eingabe: getippt` steht in der Offen-Liste |
| 3 | MINOR | `plan_fortsetzen.weiter` (`plan_weiter`) schreibt weiter — auch einen Löschplan —, fragte aber `nicht_von_der_person` nicht: im Test ging mit `from_host` der Fortsetzungs-Schlüssel an den MCP | dieselbe Abweisung wie an der Freigabe eines Auftrags: ein Zug mit `from_host`, `tour_action` oder `page_event` setzt nichts fort, der Plan bleibt für die Person offen, Satz `write.planOnlyButton` (de/en), der Knopf steht wieder da |
| 4 | NIT | Die Studio-Sitzungsansicht zeigte `_pending_write.qr` als Liste von bis zu 200 Abdrücken | `domain/write_anzeige.entities_for_display`: die Zahl statt der Liste; `qr_voll` bleibt sichtbar |
| 5 | NIT | Tests fehlten: eine NEUE Vorschau erbt die Menge nicht; `uebernehmen` mit `qr_voll`; die Freigabe eines Auftrags mit `from_host` über den ganzen Vorlauf | drei Tests (die ersten beiden in `tests/test_bestaetigung_runde3.py`, der dritte in `tests/test_bestaetigung_folgerunde.py` — dort stehen die Fixtures der Auftrags-Box) |

### Entscheide

- **DR-E1 — Der Bestätigungs-Chip ist ein Steuer-Knopf** (Koordination). **Aufgehoben:** der
  S1-Entscheid „bei `max_count: 0` ist die Zustimmung ein Satz“ — getippter Text bestätigt nicht
  mehr überall (Löschschritt, „bitte den Knopf“). Unter einer Schreib-Vorschau steht der Knopf
  jetzt auch bei `max_count: 0`.
- **DR-E2 — „Nicht gemerkt“ heißt auch: keine Sitzungszeile** (bei Text-Chips) und **mehr
  Text-Chips, als das Fenster fasst** (2d). Ohne Text-Chips in der Antwort meldet `festhalten`
  Erfolg, wenn nichts zu tun war. Fällt nur das Altern aus, wird nichts gestrichen (es gibt
  nichts zu streichen).
- **DR-E3 — Die Fehlerblase ohne gespeicherte Nachricht versucht das Merken nicht** (die
  Datenbank ist dann weg; kein zweiter Versuch wie beim Stand des Ablaufs) — ihr Text-Chip
  „Nochmal versuchen“ steht dann nicht da.
- **DR-E4 — Die Prüfung in `weiter` steht nach „gibt es einen offenen Plan“ und VOR der Bindung
  an den Lauf:** ein Zug der Gastseite soll den Plan auch nicht verwerfen können.
- **DR-E5 — Der Feldname in der Anzeige ist ein eigener Literal** (`write_anzeige._ABDRUECKE`):
  `domain` bindet `services` nicht ein; ein Test hält beide Namen gleich.
- **DR-E6 — Die Endpunkt-Tests mit Sentinel-Sitzung fälschen das Merken als gelungen**
  (`tests/test_chat_endpoint.py`, `tests/test_chat_stream.py`, je eine Fixture für die Datei):
  mit `object()` als Sitzung fiele es aus, und vier Tests der Fehlerblase verlören „Nochmal
  versuchen“. Den Ausfall prüft die neue Datei.

### Tests rot → grün

- **Neu:** `tests/test_bestaetigung_runde3.py` (20), zwei Fälle mehr in
  `tests/test_bestaetigung_folgerunde.py` (jetzt 73); von der Koordination
  `tests/test_abnahme_chip_deckel.py` (17).
- **Rot vor dem Code** (diese Runde): 15 — neun zu 2c (Rückgabewert, `ohne_text_chips`, POST,
  Strom, Fehlerblase), einer zu 2d, vier zu 3 (dreimal ging der Fortsetzungs-Schlüssel hinaus,
  dazu der Satz), einer zu 4. Die Tests zu Befund 5 waren von Anfang an grün (sie halten
  bestehendes Verhalten fest).
- **Angepasst** (neues Verhalten, nichts abgeschwächt): `tests/test_chat_endpoint.py` und
  `tests/test_chat_stream.py` (DR-E6 — vier Tests der Fehlerblase waren nach 2c rot).
- **Läufe (grün):** die Auswahl rund um Zustimmung, Abnahme und Deckel — 49 Dateien, 1511 bestanden. Die ganze
  Backend-Suite: **13241 bestanden, 5 übersprungen, in 28:34 min**.
  `ruff check src tests`: „All checks passed!“. `export_openapi.py --check`: „openapi contract
  unchanged“; `export_area_schemas.py --check`: „area schemas unchanged“.
- **Nicht gelaufen:** `ng test`, E2E, ein Lauf gegen einen echten MCP oder echtes Kestra.

### Offen

- **Ein weiteres unabhängiges Review** — wieder ein MAJOR in diesem Teil.
- **Der Strukturschritt `eingabe: getippt`** (eigenes Paket, §24) — mit der Beobachtung, dass das
  Widget die Chips jeder Blase anklickbar lässt, ist er der eigentliche Abschluss.
- **Die Studio-Ansicht zeigt das Fenster `_schnellantworten` weiter als Listen von Abdrücken**
  (höchstens 40) — gefragt war nur die Menge der Abnahme. Beim Prüfen gesehen, nicht geändert.
- **„Abbrechen“ an der Box eines Auftrags** und die übrigen Steuer-Knöpfe eines Ablaufs
  (`ablauf_freigabe_erneut`, `…_behalten`, `…_abbrechen`) prüfen die Herkunft nicht — keiner
  schreibt. Unverändert.
- **Vom Gastgeber gesetzte `__action__`-Chips**, **„Plan fortsetzen“ ohne Kennung des Plans**,
  **Agent mit `write_mode: execute`** — unverändert offen (§23).
- **Deploy:** nur das Backend-Image. Keine Migration, keine Variable, kein Bündel.
- Keine Probe am laufenden System (kein Server gestartet).

### Gegenprüfung der dritten Runde (21.11.)

Derselbe Prüfer hat die Behebungen gegengeprüft: **0 CRITICAL, 0 MAJOR, 1 MINOR, 5 NIT** — die
Behebungen tragen, kein neuer Weg zu einer ungewollten Zustimmung. Damit endet die Reihe der
unabhängigen Reviews zu H und S1. Belegt wurde unter anderem: die Sitzungszeile existiert vor jeder
Antwort (`setup` ruft zuerst `get_or_create_session`), das Endereignis des Stroms trägt die gekürzte
Liste, `ohne_text_chips` nimmt keinen Chip, den die Person zum Weiterkommen braucht, und das
aktuelle Widget sendet `plan_weiter` nie zusammen mit Tour- oder Seiten-Signal.

Nicht behoben, in `offene-befunde-und-todo.md` §1 geführt: der vorbestehende Fall „Direktstart und
Schreib-Vorschau im selben Zug“ (MINOR, ohne Schreibwirkung) und vier Kleinigkeiten. Richtiggestellt
wurde nur der veraltete Kommentar am Bestätigungs-Chip in `turn_persist.py`.

