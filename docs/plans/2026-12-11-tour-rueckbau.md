# Plan 2026-12-11 – Alte Web-Tour ausbauen, Startchips typisiert

Status: geplant (Auftrag des Nutzers 11.12.: „sauber prüfen, planen und umsetzen“). Branch `tour-rueckbau`.

## Ziel

Die Führung über die Webseite läuft nur noch als Ablauf `fuehrung`. Die eingebaute Web-Tour wird
vollständig ausgebaut: Backend, Widget, Studio, Seeds und Tests. Starteinträge in der Begrüßung
und in den Seiten-Pills werden typisiert: Ein Eintrag sendet entweder Text oder startet einen
Ablauf. Damit entfallen der Textvergleich `tour_reply` und das Merkmal `tour_chip`.

## Entscheide (Nutzer, 11.12.)

- **E1:** Starteinträge typisiert, Art `text` oder `ablauf`. Alte Felder werden beim Lesen
  übersetzt; es gibt keine Migration und keine Löschung.
- **E2:** Ablauf-Chips sind in der Begrüßung und in den Seiten-Pills möglich.
- **E3:** Die Spalte `sessions.tour_state` bleibt vorerst und wird später per Migration entfernt.

## Befund (Prüfung vor dem Plan)

- **Ab Werk:**
  - Die alte Tour ist an (`website-tour.yaml`, `enabled: true`), der Ablauf `fuehrung` ist aus.
  - Der Ablauf trägt `tour_chip: true`.
- **Start heute, drei Wege:**
  - Begrüßungs-Chip über den Textvergleich `tour_reply`/`tour_reply_en`. Das Widget startet die
    Tour selbst (`tour_action: start`); `zug.tour_chip` lenkt auf den Ablauf um, wenn er an ist.
  - Getippte Bitte über die Wendungen der Tour bzw. des Ablaufs.
  - Seiten-Pill „Webseiten-Tour starten“ (`kind: text`) über eine Wendung.
- **Die Texte der Führung** werden aus der Tour erzeugt (`scripts/fuehrung_aus_tour.py`).
  `test_fuehrung_wie_tour.py` hält beide gleich, die Tour ist also noch die Quelle.
- **Seiten-Pills** sind schon typisiert (`text`, `action`, `report`). `context_greeting` macht aus
  `action` den Chip `__action__|Label|aktion|params`. Diesen Chip versteht jedes Widget
  (`routeQuickReply` → Direktaktion). Auch die Begrüßungs-Chips laufen durch dieselbe
  Chip-Komponente.
- **Bleibt erhalten:** `guide_mode` (Knopf „Hinbringen“ an Karten), `__guide__`, `__fuehrung__`
  und die Seitenerkennung der Abläufe (`ablauf-seite-merker`).

## Entwurf

**Startchip:**
- Modell `StartChip`: `label`, `label_en`, `kind` (`text` | `ablauf`), `ablauf` (Kennung,
  Auswahl aus dem neuen Katalog `ablaeufe`).
- In `WelcomeBlock.start_chips` ersetzt er `quick_replies`, `quick_replies_en`, `tour_reply` und
  `tour_reply_en`.
- Ein Before-Validator übersetzt alte Dokumente:
  - Die Listen werden je Position gepaart.
  - Der Eintrag gleich `tour_reply` wird `kind: ablauf, ablauf: fuehrung`. Das ist die einzige
    Kennung, die je `tour_chip` trug, auch in eigenen Fassungen.
  - Gespeichert wird die neue Form erst beim nächsten Speichern im Studio.

**Öffentliche Ausgabe** (`/guide-mode` → `welcome`):
- `quick_replies` und `quick_replies_en` bleiben Zeichenketten.
  - Text-Chips werden zum Label.
  - Ablauf-Chips werden zu `__action__|Label|ablauf_starten|{"ablauf":id,"chip":true}`.
- Ausgegeben werden nur startbare Abläufe: aktiv, mit Knopf, Voraussetzungen ohne Anmeldung
  erfüllt.
- `tour_reply` und `tour_reply_en` bleiben leer.
- So laufen alte und neue Widget-Bundles ohne Änderung.

**Seiten-Pill:** `kind: ablauf` mit Feld `ablauf`. `context_greeting` serialisiert ihn wie oben.

**Start-Zug:**
- `ablauf_starten` mit `chip: true` nimmt den Weg des bisherigen Tour-Chips:
  - Ein wartender Lauf desselben Ablaufs beginnt an der aktuellen Seite neu.
  - Wartet ein anderer Ablauf, kommt erst die Ersetzen-Rückfrage.
- Dafür wird `zug.per_tour_chip` zu `per_startchip`. Rechte wie beim Knopf: `per_knopf` und
  `erfuellt`.

**Rückwärts:**
- `environment.tour_action == "start"` (altes Bundle, gecacht) startet den ersten Ablauf-Chip
  der Begrüßung wie oben.
- `tick` wird ein Hintergrund-Zug ohne Antwort.
- Das Feld bleibt im Schema.

**Studio:**
- Die Begrüßung pflegt die Liste der Startchips mit „Art“ und „Ablauf“ (Auswahl).
- Am Eintrag steht ein Hinweis, wenn der Ablauf fehlt, aus ist oder keinen Knopf hat.
- Die Ablauf-Seite und die Übersicht zeigen lesbar „Startchip in: Begrüßung, Seiten-Pills (Art)“
  statt `tour_chip`/„ersetzt die Tour“.

**Typed Route** `GET`/`PUT /api/config/welcome`: neue Form `greeting`, `greeting_en`,
`start_chips`. Ein Eintrag braucht ein Label; ein Ablauf-Chip braucht eine bekannte Kennung,
sonst 400.

## Pakete

1. **R1 Startchips (Backend):**
   - Modell und Validator
   - Lader und öffentliche Ausgabe
   - Katalog `ablaeufe`
   - Pill `kind: ablauf`
   - `per_startchip`
   - Typed Route
   - Seeds: Begrüßung, Pills, `fuehrung` mit `aktiv: true` und ohne `tour_chip`
   - Tests
2. **R2 Startchips (Studio):**
   - Formular Begrüßung und Pills, Feldtexte de/en
   - Fixture, Hinweise am Eintrag
   - Ablauf-Seite und Übersicht „Startchip in“
   - Specs
3. **R3 Ausbau:**
   - **Backend:**
     - `graph/nodes/tour.py`, `domain/tour.py`, `tour_i18n.py`
     - `WebsiteTour*`-Modelle, Bereich `01-base/website-tour` in Lader und Wirkungen
     - Tour-Teile in `setup` und `preflight`
     - `ausloeser.ersetzt_tour`, `tour_lage`, `per_tour_chip`
     - `uebersicht.TourLage`, `tour_chip`-Prüfungen, Texte
     - Seed `website-tour.yaml`, Skript `fuehrung_aus_tour.py`, Tour-Tests
     - Das Feld `tour_chip` an Abläufen wird beim Lesen still verworfen.
   - **Widget:**
     - `TourController`, `tourReply*`-Eingaben, `guide-boot`/`guide-mode-config`
     - Tour-Zweig in `routeQuickReply`, `applyTourState`, Merker `boerdi_tour_active`
   - **Studio:** Tour-Seite, `fields-tour`, Eintrag in den Seiten, Fixture
   - **Vorhandene DB-Zeilen** des Bereichs `website-tour` bleiben liegen und werden nicht
     gelesen; ein Test sichert das.
4. **R4 Doku und Deploy:**
   - Änderungsnotiz, Doku (Widget, Abläufe, Architektur), offene Befunde (Spalte `tour_state`)
   - Deploy-Schritt: Auf Staging und Prod muss die Führung an sein; eine eigene Fassung mit
     `aktiv: false` → einschalten. Das Studio warnt auf der Übersicht, wenn kein Startchip auf
     einen startbaren Ablauf zeigt.

## Prüfungen

- **Tests:** zuerst gezielte Tests je Paket; danach die volle Backend-Suite und die volle
  Studio- und UI-Suite.
- **Browser-Rundgang gegen eine Wegwerf-DB:**
  - Begrüßung im Studio pflegen
  - Im Widget startet der Chip „Führe mich …“ die Führung
  - Pill auf einer Seite
  - Getippte Bitte
  - Altes `tour_action: start` per Anfrage
  - Felder verrutschen nicht

## R5 Reviews, Tests, Befundbehebung (Nutzer 11.12.: „gründliche Reviews mit Tests und Befundbehebung“)

Erst wenn R1–R4 fertig sind (Widget-Umbau eingeschlossen) und der Branch auf main `1a0e5f5` steht.

1. **Grundlinie grün:** volle Backend-Suite (~28 Min, Postgres-Container), `ruff`, Vertrag
   `export_openapi.py --check`, Fixture `export_area_schemas.py` ohne Abweichung,
   `ng test studio|ui|ui-module|widget`, Widget-Bündel bauen + Größe gegen Grenze
   (800 kB roh / 235 kB gzip) + grep nach `tourReply`/`tour_action`/`applyTourState` (0 Treffer; `boerdi_tour_active` nur im Löschen).
2. **Drei unabhängige Reviews parallel** (je eigener Agent, bekommt den Diff, nicht meine Schlüsse;
   Format: Schwere CRITICAL/MAJOR/MINOR/NIT, Datei:Zeile, gegen Quelle geprüft):
   - **R5a Backend:** Startchip-Logik (`domain/startchips.py`, `services/ablauf/startchip.py`,
     `zug.startchip`, Ausstiegs-Ausnahme), Übersetzung alter Fassungen (eigene Begrüßung mit
     `quick_replies`/`tour_reply`, Ablauf mit `tour_chip`), Werksabgleich (verwaister Bereich
     `website-tour`), Altpfad `tour_action` start/tick, Graph ohne `tour`, Prüfungstexte,
     Sicherheit (Chip startet nur erlaubte Abläufe; Voraussetzungen/Anmeldung; keine Schreibwege
     ohne `has_personal_auth`).
   - **R5b Studio:** Formular „Begrüßung“ (Liste Start-Chips, Art/Ablauf-Auswahl, Speichern ohne
     Feldverlust — getippter PUT löscht fehlende Felder), Kontext-Pills Art `ablauf`, Marker-Ausbau
     ohne Reste, Seite „Lotse“, i18n de/en vollständig, a11y (Labels, Fokus), Felder verrutschen nicht.
   - **R5c Widget:** Lifecycle ohne Tick (`?bsid=`, Seiten-Ping, Kontext-Gruß-Reihenfolge),
     Eulen-Kopf → Führung, Chip-Sperren/Vormerkung, alte Verläufe (`TOUR:`), gecachtes altes
     Bündel gegen neues Backend und neues Bündel gegen altes Backend (leere `tour_reply`).
3. **Tests zu jedem Befund:** jeder MAJOR/CRITICAL bekommt erst einen roten Test, dann den Fix;
   MINOR beheben, wenn klein und im Umfang; Rest begründet in offene-befunde §5.
4. **Zweites Review** (frischer Agent) bei ≥2 MAJOR oder ≥1 CRITICAL oder wenn ein Fix
   sicherheitsrelevant ist — wiederholen, bis keiner übrig ist.
5. **Browser-Abnahme** gegen Wegwerf-DB (Testserver als eigener Prozess, DB-Name-Prüfung):
   Rundgang aus „Prüfungen“ oben + Altbündel-Anfrage per `fetch` (`tour_action: start`/`tick`);
   Belege als Screenshots.
6. **Abschluss:** volle Suiten nach den Fixes erneut grün, Änderungsnotiz um „Review-Befunde“
   ergänzen, Commits nach Thema (Backend / Studio / Widget+Bündel / Doku / Review-Fixes),
   PR, CI grün → merge (stehende Freigabe), Worktree entfernen; Branch nur auf Bitte löschen.
