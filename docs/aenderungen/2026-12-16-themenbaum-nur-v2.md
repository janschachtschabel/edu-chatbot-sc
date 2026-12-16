# 2026-12-16 – Themenbaum nur noch über Verfahren und Format v2

Branch `themenbaum-nur-v2`. Plan: `docs/plans/2026-12-15-themenbaum-nur-v2.md` (Entscheide
NV-1…NV-12, Pakete TV-1…TV-7, TV-4b und §6 nach Nutzer-Entscheiden vom 15.12.). Jeder
Themenbaum-Entwurf im Chat entsteht jetzt über das Verfahren v2 des Themenbaumgenerators, und der
Entwurf ist intern derselbe Baum v2, den auch die Redaktion bekommt.

## Was neu ist

- **Ein Verfahren für alle Anwendungsfälle.** Thema, Dokument (Lehrplan, Gliederung), Materialien,
  Ordner, „beides“, Vertiefen, Ergänzen und Ändern per Text laufen über das Verfahren v2
  (`themenbaum_v2/verfahren`, Nachbau des Generators, Stand `854ec1d`). Aus allen Quellen baut
  `themenbaum_v2/anfrage_bau.py` genau eine Anfrage v2.
- **Format v2 intern.** Blockdaten, Teil `draft`, Vormerkung und Antwort der Person sind ein Baum
  v2 (`wlo.themenbaum@2`). Was nur der Chat braucht (Namen der Materialien, Fundstellen, Herkunft),
  steht unter `metadata.generation.boerdi`.
- **Lehrpläne komplett.** Bis zu drei Gliederungsdokumente je Anfrage gehen ganz in die Planung,
  je bis 300 000 Zeichen (darüber gekürzt, mit Satz an die Person). Die Moderation prüft vorher
  genau diese Texte, ganz und in Stücken.
- **Materialien nur mit Metadaten.** Titel, Beschreibung, Schlagworte, Fach, Stufe — kein Volltext.
  Bis zu 500 Materialien je Anfrage (Grenze des Formats); einsortiert wird über
  `options.assign_contents`, was nicht passt, steht in `unassigned`.
- **Bis zu 10 Aufrufe parallel** je Lauf (höchstens die Hälfte des Anbieter-Deckels).
- **Fehlergründe wie früher:** `ausgelastet`, `voruebergehend`, `frist`, sonst `fehler`; eine
  Wiederholung bei 503; Kostenbuchung auch beim Treiber `generator`.
- **Baumlinien** im Strukturentwurf des Widgets (auch im Kontrastmodus).
- **Alle Felder v2 im Event** `collectionTreeProposed`: `shorttitle`, `nodeId`, die Zielgruppe
  (`ccm:educationalintendedenduserrole`) und der Rahmen gehen mit und bleiben auf dem Rückweg
  erhalten. Fach, Stufe und Zielgruppe nur als Vokabular-URIs; Chat-Angaben (`boerdi`) nie.
- **Schutz der Vorlage** beim Vertiefen und Ergänzen wie beim Ändern: Beschreibungen,
  Schlagworte, Kurztitel und Herkunft der Person gehen an kein Modell, Punkte jenseits der
  Kompaktfassung nur gesperrt und ohne Titel (TV-7 mit Tests nachgewiesen).

## Was entfällt

- Das alte Erzeugungsverfahren (`TOPIC_TREE_DRIVER=classic`) mit eigenen Prompts je Ebene.
- Die Ebene-3-Runde mit der Marke „Unterthemen fehlen noch“ (`ausstehend`) — Feld in Manifest,
  Modul und Kompaktfassung entfernt. Es gelten die Deckel des Verfahrens; tiefer geht es über
  „Vertiefen“.
- Die Einbettungs-Zuordnung der Materialien (jetzt `assign_contents` des Verfahrens).
- Ganztext-Fenster und Vorwärmen (jetzt ganzer Text bis zur Grenze oben).
- Alte Entwürfe `wlo.sammlungsstruktur@1`: werden nicht mehr verarbeitet (die Funktion wurde nie
  genutzt). Im Verlauf zeigt das Widget alte Blöcke nur als Text.

## Abweichungen vom Generator (Nutzer 15.12.)

Im Code jeweils als „Abweichung vom Generator (Nutzer 15.12.)“ kommentiert:
- Gliederungsdokumente gehen ganz in die Planung (`map_outline`, `plan_structure`, Ordner,
  `refine` mit Strukturdokument), je Abschnitt mit Kennung; höchstens drei, je 300 000 Zeichen.
- Materialien nur mit Metadaten; `contents` liest keinen Volltext.
- Die Grenze `MAX_ITEMS = 50` des Generators in `kontext` entfällt; es gilt die Formatgrenze
  (500 Einträge, `ITEMS_INLINE_MAX`).
- Beschreibungen bis 300 Zeichen (Generator: 200); die Bildungsstufe geht mit in die Metadatenzeile.
- `refine` mit Strukturdokument ergänzt fehlende Themen (der Generator ignoriert es dort).

## Gemessen (Smoke 16.12., `gpt-6-luna`, Treiber `local`, ohne Datenbank)

| Fall | Zeit | Aufrufe | Token ein/aus | Punkte oben/gesamt | Warnungen |
|---|---|---|---|---|---|
| Thema „Optik, Physik, Sek I“ | 16,6 s | 5 | 14 693 / 5 496 | 7 / 39 | – |
| Lehrplan Physik, 40 267 Zeichen | 20,7 s | 7 | 40 433 / 8 918 | 12 / 60 | – |
| 40 Materialien (nur Metadaten) | 33,5 s | 2 | 10 116 / 5 339 | 5 / 39 | – |
| Vertiefen (zwei Blätter) | 9,8 s | 2 | 6 322 / 1 309 | 7 / 45 | – |
| Ändern per Text | 12,2 s | 3 | 9 160 / 1 578 | 8 / 46 | – |

Das Thema am Dokumentende („Weltraumwetter und Polarlichter“) steht im Baum; von 40 Materialien
wurden 34 einsortiert, die 6 fachfremden blieben in `unassigned`. Alle Läufe deutlich unter der
Dienst-Frist von 90 s (längster Einzelaufruf 28 s beim Einsortieren).

## Reviews TV-8 (Backend)

Behoben nach Review 1 und dem dritten Review (Abläufe, Schreibweg, Redaktion). Was sich im
Verhalten ändert:

- **Moderiert = gesendet (NV-8)**, als Invariantentest je Anwendungsfall
  (`tests/test_themenbaum_v2_moderiert_invariante.py`): auch Thema, Hinweise und Änderungswunsch
  gehen jetzt durch die Moderation (`abgewiesen_angaben` / `pruefung_fehlt_angaben`); der
  Dateiname eines Gliederungsdokuments wird mit seinem Text geprüft; die Angaben der Gliederung
  (`anfrage_quellen.gliederung_angaben`) tragen immer den Titel des Eintrags und sind dieselbe
  Quelle für Anfrage und Prüftext.
- **Fristablauf beim Dokument** auch im Modus `closed`: geprüfte Überschriften statt Abbruch, mit
  Satz an die Person. Vorher kürzt ein grobes Budget je Anbieter die Dokumente (`KONTEXT_TOKEN`,
  AcademicCloud 32 000, sonst 128 000 Token, drei Viertel für Dokumente).
- **Ergänzen aus Dokument** fügt nur hinzu (andere Änderungen am Baum der Person: abgelehnt); das
  Dokument steht als Datenabschnitt vor der Rückmeldung.
- **Ändern und Vertiefen** behalten nicht einsortierte Inhalte der Vorlage; Vertiefen kürzt nur
  ganze Einträge (mit Satz).
- **Gekürzt gemerkter Entwurf:** Vertiefen/Ändern nimmt den gleichen Entwurf mit Texten aus dem
  Vorgang, sonst ein eigener Fehlertext.
- **Generator:** Vorgaben der Redaktion vor den Hinweisen der Person.
- **Vorschlag an die Redaktion** normalisiert wie der Rückweg; `vocab_labels` neu aus dem Baum.
- **`baum_aus_entwurf`:** mehr als 15 Punkte oben → Satz an die Person und `bei_fehler`
  (der MCP nimmt oben 15, Wunsch SB-6); alle Fächer und Stufen eines Punkts als Liste; die Stufe
  nur, wenn das Vokabular des Servers sie kennt.
- **Blockdeckel `ui_strukturentwurf`:** 1 000 000 Bytes (250 volle Punkte ≈ 510 000), dieselbe
  Grenze je Teil der Rundreise, Body-Grenze 2 MiB; darüber ein Satz statt eines still verworfenen
  Blocks.
- Ein Entwurf im alten Format geht an kein kuratierendes Werkzeug.

Ohne Verhaltensänderung: `anfrage_bau` geteilt (`anfrage_quellen`, `anfrage_vorlage`,
`fundstellen`), `strukturentwurf_v2` geteilt (`_schutz`, `_rueckweg`), Helfer und UUID-Form in
`domain/werte`.

## Deploy

- **Werksabgleich der Seeds** `backend/seeds/06-ablaeufe/themenbaum.yaml` und
  `sammlung_pruefen.yaml` (Abläufe kennen nur noch `wlo.themenbaum@2`):
  `import-config --werksabgleich` bzw. im Studio „Werkszustand“.
- **`TOPIC_TREE_DRIVER`**: `local` (Vorgabe) oder `generator`. Ein noch gesetztes `classic` gilt als
  `local`, mit Warnung im Log — bitte entfernen.
- **Manifest `ui_strukturentwurf` Version 2:** Widget-Bundle neu bauen
  (`npm run build:widget`), danach Hard-Reload.
- Keine Migration.

## Offen

- MCP-Rückmeldung SB-1…SB-6 (`docs/mcp-rueckmeldung-2026-12-15-sammlungsbaum-v2.md`): der MCP nimmt
  `shorttitle`, `nodeId` und Zielgruppe beim Anlegen noch nicht an.
- Materialien für die Redaktion: das Event trägt nur Nummern und `nodeId`, keine Namen.
- Golden-/Eval-Lauf mit dem neuen Verfahren (startet der Nutzer).
- Reviews TV-8.
