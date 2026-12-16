# Plan 2026-12-15 — Themenbaum nur noch über Verfahren und Format v2

Auftrag (Nutzer, 15.12.):
- Alle Anwendungsfälle der Themenbaum-Erzeugung laufen über das Verfahren v2.
- Das alte Verfahren wird entfernt.
- Datenformat ist das des v2-Endpunkts des Themenbaumgenerators
  (`janschachtschabel/topic-tree-generator-11-2026`). Der Nachbau steht auf `854ec1d`; seit dann
  hat sich dort nur Oberfläche und Doku geändert, nicht Format oder API.
- Abläufe, Themenbaum-UI und Datenablagen werden mit angepasst. Das Schreiben der Sammlungen hängt
  daran.
- Selbstständig umsetzen bis Review und Prüfung.

Grundlage: die Bestandsaufnahme vom 15.12. (das alte Funktionsinventar und seine Entsprechungen in
v2, siehe Abschnitt 2).

## 1 Entscheide (selbst getroffen, Nutzer-Auftrag „selbstständig“)

| Nr | Entscheid | Begründung |
|---|---|---|
| NV-1 | Die Daten eines Entwurfsblocks sind ein **Baum v2** (`TopicTree`: `metadata`, `collection`, `unassigned`). Dokumenttyp `wlo.themenbaum@2`. | Ein Format innen und außen; die Redaktion bekommt denselben Baum ohne Umrechnung. |
| NV-2 | Was nur der Chatbot braucht, steht unter `metadata.generation.boerdi`: `quelle`, `quelle_block`, `thema`, `wurzel_wlo_id`, `gelesen`, `gekuerzt`, `inhalte` (Nummer → Name), `knoten` (Schlüssel → `fundstelle`, `abschnitte`, `ausstehend`). | `generation` ist im Format ein freies Objekt; so bleibt der Baum gültiges v2, und der Generator ignoriert es. |
| NV-3 | Gespeicherte Entwürfe `wlo.sammlungsstruktur@1` bleiben lesbar: Beim Lesen wandelt sie ein Adapter (`umwandlung.v2_aus_entwurf`) um. Geschrieben wird nur noch v2. | Vorgänge und Arbeitsstände in der Datenbank brauchen keine Migration. |
| NV-4 | Das Verfahren entspricht `TOPIC_TREE_DRIVER` = `local` (Vorgabe, Nachbau) oder `generator` (entfernter Dienst). `classic` entfällt. | Es gibt nur noch ein Verfahren. |
| NV-5 | Eine Funktion baut aus allen Quellen **eine** Anfrage v2. Kombiniert wird über `items` (`use: structure/content`) und `folders`. Der Anwendungsfall ist der führende Eingang: Dokument vor Ordner vor Inhalte vor Thema. | So beschreibt es der Generator; `use_case` ist einer, die Eingänge kombinieren sich. |
| NV-6 | Vorlage, Vertiefen, Ergänzen und Ändern laufen als `refine` mit `current_tree`. Vertiefen ist ein Feedback „Unterpunkte ergänzen zu …“ mit den Schlüsseln der Punkte. Ergänzen ist ein `refine` mit dem Strukturdokument als Eingang. | v2 hat dafür `refine`. Die alte Ebene-3-Runde mit `ausstehend` entfällt; es gelten die Deckel des Verfahrens. |
| NV-7 | Inhalte einsortieren läuft über `options.assign_contents` (LLM). Die Einbettungs-Zuordnung (`naehe`) entfällt. | Technik des Generators. |
| NV-8 | Dokumente gehen als `items[].fulltext` (Markdown) mit `use: structure`. Die Moderation läuft **vorher** im Chatbot über den ganzen Text (`dienst_ganztext.in_frist`). Fundstellen kommen aus `origin.section`/`page`. Ganztext-Fenster und Vorwärmen entfallen; es gelten die Auszugsgrenzen des Verfahrens. | Technik des Generators. Moderation bleibt Pflicht des Chatbots. |
| NV-9 | Der Nachbau bekommt, was der alte Dienst konnte: Fehlergründe `ausgelastet`/`voruebergehend`/`frist`, eine Wiederholung bei 503, höchstens 10 parallele Aufrufe je Lauf (Nutzer 15.12.; höchstens die Hälfte des Anbieter-Deckels, `verfahren/lauf.parallel`), die Vorgaben des Ablaufs im Systemteil, Kostenbuchung. Beim Treiber `generator` wird aus `generation.usage` gebucht. | Betrieb und Kosten wie bisher. |
| NV-10 | Angelegt wird in WLO weiter über den MCP (`wlo_create_collection_tree`). Die Abbildung liest jetzt den Baum v2 (Titel, Kurztitel, `properties`). `schreibform.py` (edu-sharing 12) bleibt vorbereitet. | Der Schreibweg ändert sich nicht, nur seine Quelle. |
| NV-11 | Das UI-Modul `ui_strukturentwurf` arbeitet intern auf v2. Antwort und Vormerken tragen den Baum v2. `manifest.json` beschreibt die Eingabe neu. | Ein Format bis in die Oberfläche. |
| NV-12 | Werkzeug-Argumente bleiben, wo sie Sinn ergeben (`thema`, `fach`, `bildungsstufe`, `anzahl_oben`, `tiefe`, `hinweise`, `vorlage`, `vertiefen`, `aus_dokument`, `aus_inhalten`, `ordnung`, `aendern`). Intern werden sie auf v2 abgebildet. | Master-Skill und Abläufe ändern sich so wenig wie möglich. |

## 2 Abbildung alt → v2

| Alt | v2 |
|---|---|
| thema, fach, bildungsstufe | `use_case: topic`, `topic`, `frame.*_uri` |
| anzahl_oben, tiefe | `shape.main_topics`, `shape.depth` |
| hinweise | `hints.context` |
| Vorgaben des Ablaufs | Systemteil des Laufs (local); bei `generator` `hints.context` |
| aus_dokument | `use_case: document`, `items[{use:[structure], fulltext}]` |
| aus_inhalten (Teil `metadaten`) | `use_case: contents`, `items[{id, nodeId, properties}]` |
| Ordner | `use_case: folders`, `folders` |
| ordnung `beides` | `document` + `folders` + `items` |
| ordnung `ordner` + ergänzen | `refine`, `current_tree` aus den Ordnern, Strukturdokument als `items` |
| Material einsortieren | `options.assign_contents` → `contents`/`unassigned` |
| vorlage / vertiefen | `refine` + `current_tree` (+ Feedback) |
| aendern | `refine` + `feedback` (schon so) |

## 3 Pakete

| Paket | Inhalt |
|---|---|
| **TV-1** | Lücken im Nachbau (NV-9): Fehlergründe, 503 einmal wiederholen, Parallel-Deckel, Vorgaben im Systemteil, Kosten bei `generator`. |
| **TV-2** | Anfrage-Bau (NV-5/6/7/8): eine Funktion `anfrage_v2(...)` aus allen Quellen; Moderation vorher; Fundstellen; Tests je Anwendungsfall und Kombination. |
| **TV-3** | Internes Format (NV-1/2/3, Backend): Block-Daten v2, Lese-Adapter @1, alle Backend-Leser (Merken, Text, Antwort, Arbeitsstand, Vorgänge, Ablauf-Typen, Strukturabgleich, Abdeckung, Bestand, Anlegen NV-10, Redaktion ohne Umrechnung). |
| **TV-4** | Dienst nur noch v2 (NV-4): `ui_module/dienst.py`, `dienst_quellen`, Direktaktionen; `classic` raus; Seeds `themenbaum.yaml`, `sammlung_pruefen.yaml`. |
| **TV-5** | UI-Modul auf v2 (NV-11): `ui-strukturentwurf/**`, Manifest, Brücke `collection-tree.ts` ohne Umrechnung, Studio-Stellen. |
| **TV-6** | Altes Verfahren entfernen: `strukturentwurf_dienst`, `_prompt`, `_lauf`, `_dokument`, `_ganz`, `_auszug`, `_quellen`, `_zuordnung`, `_naehe`, `_wiederholen` (OCR umhängen); alte Tests ersetzen oder löschen. |
| **TV-7** | Doku (`docs/ui-module.md`, Anleitung Redaktion, Schemas), Änderungsnotiz, Suite, E2E, kleiner Smoke mit echtem Modell. |
| **TV-8** | Reviews mit Befundbehebung (Nutzer 15.12.): drei unabhängige Reviews (Backend-Verfahren und Format; Abläufe, Vorgänge, Schreibweg, Redaktion; Themenbaum-Oberfläche inkl. Barrierefreiheit). Jeder Befund wird am Code geprüft und mit Regressionstest behoben. Ab 2 MAJOR oder 1 CRITICAL folgt eine weitere unabhängige Runde, bis keiner übrig ist. Danach ganze Suite, Frontend-Tests, E2E, CI, PR. |

Reihenfolge: TV-1 → TV-2 → TV-4 → TV-3 → TV-5 → TV-6 → TV-7. Alles auf einem Branch
`themenbaum-nur-v2`, Commits je Paket. TV-4 kommt bewusst vor TV-3: Der Dienst läuft zuerst nur
über das Verfahren v2, das Ergebnis wird dabei noch über `umwandlung.entwurf_aus_v2` in das
Blockformat `wlo.sammlungsstruktur@1` gewandelt; das Format v2 intern folgt in TV-3.

### TV-4b (Nutzer 15.12.)

Bewusste Abweichung vom Generator; im Code als „Abweichung vom Generator (Nutzer 15.12.): …“
kommentiert. Tests: `backend/tests/test_themenbaum_v2_tv4b.py`.

- **A — Gliederungsdokumente ganz in die Planung.** Ein Gliederungsdokument ist ein Eintrag mit
  ausdrücklich `use: structure` und Volltext (`verfahren/eingabe.ist_gliederungsdokument`). Sein
  vollständiger Text geht zusätzlich zur Gliederungsliste in den Planungsaufruf (`map_outline`;
  `plan_structure`/`group_contents`/Ordner über `kontext.structure_inputs_block`; beim `refine`
  mit Strukturdokument über `interpret_feedback`) — in `map_outline` und `refine` je Abschnitt mit
  seiner Kennung (`[dokument:s3] Titel`), damit `section_ids` stimmen. Ohne Überschriften geht der
  ganze Text (früher die ersten 12 000 Zeichen). Sicherheitsgrenze je Dokument
  `GLIEDERUNG_MAX_ZEICHEN = 300_000`: darüber gekürzt (`OUTLINE_TRUNCATED`) und ein Satz an die
  Person (`anfrage_bau.gliederungsteile`). Höchstens `MAX_GLIEDERUNGSDOKUMENTE = 3` je Anfrage:
  `anfrage_bau` schickt mehrere vereinte Dokumente (`DokumentStand.einzeln`) einzeln als
  `dokument`, `dokument-b`, `dokument-c`, weitere nicht (Satz an die Person); das Verfahren sichert
  ab (`INPUTS_TRUNCATED`, das vierte nur mit Metadaten). Das Antwortbudget von `map_outline` richtet
  sich weiter nur nach der Gliederungsliste. Eine Grenze der Promptgröße gibt es im Weg nicht; die
  Fristen (Dienst 90 s, Aufruf 120 s) bleiben — sehr große Dokumente können sie reißen.
- **B — Moderation vollständig.** `dienst_quellen.dokument_text` prüft genau die Texte, die
  hinausgehen (dieselbe `gliederungsteile`: bis drei Dokumente, je bis 300 000 Zeichen), ganz in
  Stücken (`dienst_ganztext`); die Grenze von 100 000 Zeichen (darüber nur Überschriften) entfällt.
  Frist- und Ausfallverhalten (`open`: nur Überschriften, `closed`: `pruefung_fehlt`) wie bisher.
- **C — Materialien nur mit Metadaten.** Titel, Beschreibung (≤ 300), Schlagworte (≤ 8), Fach,
  Bildungsstufe (Bezeichnungen aus dem Vokabular bzw. `frame.labels`); kein Volltext, kein Auszug.
  Die Grenze `MAX_ITEMS = 50` in `kontext` entfällt (Formatgrenze 500). `contents` liest keinen
  Volltext mehr (außer ausdrücklicher Gliederungsdokumente). Der Anfrage-Bau hängt keine
  Materialtexte mehr an; `dienst_quellen` liest die lokal gewandelten Texte nicht mehr (damit
  entfällt ihre Moderation). Die Metadaten werden weiter vor dem Modell geprüft.

## 4 Risiken

- **Qualität:** v2 ist bisher nur mit einer Attrappe gelaufen. Darum gibt es einen Smoke je
  Anwendungsfall mit dem echten Modell. Den Golden-/Eval-Lauf startet der Nutzer.
- **Ganztext-Verlust:** ~~Dokumente über 12 000 Zeichen sieht das Verfahren nur über die Gliederung
  und die Abschnittstexte.~~ Erledigt durch TV-4b (ganzer Text bis 300 000 Zeichen je Dokument).
  Neues Risiko: Laufzeit und Kosten sehr großer Prompts (bis ~3 × 300 000 Zeichen) und die
  Moderation vieler Stücke in der Frist des Dienstes.
- **Großer Umbau:** Rund 600 Tests hängen am alten Weg. Sie werden ersetzt, nicht abgeschwächt.
  Verhalten, das bewusst entfällt (Ebene 3 `ausstehend`, Einbettungs-Zuordnung, Ganztext), steht in
  der Änderungsnotiz.
- **Gespeicherte Entwürfe:** Sie werden über den Lese-Adapter gelesen; es gibt keine Migration.

## 6 Entscheide des Nutzers nach TV-3 (15.12.)

- **Redaktion ohne Chatbot-Angaben:** Der Vorschlag an die Redaktion trägt nur den Baum, ohne
  `metadata.generation.boerdi` (also ohne Materialnamen). Der Umgang mit Materialien folgt später.
- **Nur Vokabularwerte:** In `properties` stehen für Fach, Stufe und Rolle nur URIs aus dem
  Vokabular-Schnappschuss (OEH/SkoHub, wie der Generator). Freitext bleibt intern und geht nie in
  ein Event. In TV-8 wird der Schnappschuss mit SkoHub verglichen.
- **Keine alten Entwürfe:** Entwürfe `@1` werden nicht verarbeitet, die Funktion wurde nie genutzt.
  Der Lese-Adapter `@1` fällt in TV-6 weg. Alte Blöcke im Verlauf dürfen das Widget nur nicht
  stören.
- **Alle Felder v2 im Event:** `shorttitle`, `nodeId` und die Rolle gehen im Event mit und bleiben
  im Datenstrom erhalten, auch wenn der Schreibweg sie noch nicht nutzt. Der MCP nimmt sie beim
  Anlegen noch nicht an; dazu gibt es die Rückmeldung
  `docs/mcp-rueckmeldung-2026-12-15-sammlungsbaum-v2.md` (SB-1…SB-5).
