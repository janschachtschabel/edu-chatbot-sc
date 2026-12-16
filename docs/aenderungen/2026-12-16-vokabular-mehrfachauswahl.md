# 2026-12-16 – Fach, Bildungsstufe und Zielgruppe mit Mehrfachauswahl

Plan: `docs/plans/2026-12-16-vokabular-mehrfachauswahl.md` (MS-E1 … MS-E6, Pakete MS-1 … MS-4).

## MS-3 – Ablauf: Mehrfachauswahl (Branch `ms-3-ablauf`)

**Was neu ist**

- **Schrittfeld `mehrfach: true`** an `nachricht` (Schema `Schritt.mehrfach`, Vorgabe `None` – die
  Fassung anderer Abläufe bleibt gleich). Der Schritt fragt mit dem **vorhandenen** Auswahlfeld
  `ui_entscheidung` (Kästchen, „Eigene Antwort“, Knopf „Antworten“) – keine neue Oberfläche, keine
  Änderung am Widget. Der Text des Schritts wird die Frage des Felds.
- **Antwortweg:** wie jedes abfragende Modul (`ui_antwort` → `zug.fortsetzen` → `treiber.weiter`),
  gebunden an den Block des Laufs (`offener_block`), geprüft gegen die Frage (`ui_module/antwort`:
  nur angebotene Kennungen) und im Treiber noch einmal gegen die Optionen des Schritts.
- **Daten:** `schreibt` bekommt eine **Liste** der deutschen Labels (Typ weiter `text`). Eigene
  Antwort: hinten in die Liste (gleicher Teil) bzw. eigener Teil (anderer Teil des Freitexts).
  Platzhalter, `[ABLAUFDATEN]` und die Datensicht zeigen die Liste mit Komma.
- **Getippter Text** an der wartenden Frage: Labels (auch mehrere, getrennt mit Komma, „und“, „/“,
  „sowie“ …) wählen alle, sonst Freitext. Mit `synonyme_im_satz` trifft ein Satz mehrere Optionen
  (kein „mehrdeutig“ an einer Mehrfachauswahl).
- **Prüfung:** nur an `nachricht`, 2 bis 8 Optionen, Text ≤ 300 Zeichen (Grenzen von
  `ui_entscheidung`), **ein gemeinsames Ziel** aller Optionen, kein `verwirft`, nie ohne Halt vor
  einem Schritt, der in WLO schreibt. Neue Befundtexte `mehrfach_*` (de/en).
- **Rückfall:** Ist das Modul „Entscheidung“ im Studio aus, fragt der Schritt mit Chips (Einfachwahl,
  als Liste aus einem gespeichert).
- **Simulation/Testfälle:** neues Feld `TestEingabe.optionen` (mehrere Kennungen); `option`, `text`
  und `antwort` gehen weiter.
- **Vorbelegung** (`services/ablauf/vorbelegung.py`): mehrere Stufen → Liste an `bildungsstufe`
  (eine Stufe bleibt Text), auch aus getipptem Text („Sek I und Sek II“); „Für alle“ in der Antwort
  setzt keine Stufe. Aus den Strukturdokumenten jetzt **alle** bekannten Fächer und Stufen (bis 20),
  ab zwei als Liste an `fach` bzw. `bildungsstufe` (Vertrag mit MS-2: Text oder Liste).
- **Studio:** Feld „Mehrfachauswahl“ am Schritt, „Mehrere Schnellantworten“ im Testfall (Katalog
  de/en, Schema-Fixture neu erzeugt). **Import/Export** trägt das Feld über das Schema;
  **KI-Anleitung** (`anleitung_kern.md`) beschreibt es. OpenAPI-Vertrag neu erzeugt.
- **Seed `06-ablaeufe/themenbaum.yaml`:** Schritt `stufe` mit `mehrfach: true`, Text „… welche
  Stufen? Wähle eine oder mehrere oder schreib es mir.“; die Option **„Für alle“ entfällt** (sie
  widerspräche jeder anderen Wahl, und das Feld trägt höchstens 8 – getippt „für alle“/„allgemein“
  setzt weiter keine Stufe). Testfälle im Seed: eine Mehrfachwahl, eine Antwort mit eigener
  Antwort, „für alle“ getippt.

**Entscheide**

- Keine eigene Chip-Mehrfachauswahl: die fertige, barrierefreie `ui_entscheidung` wird genutzt
  (Vorgabe des Koordinators); Quick-Reply-Chips unverändert.
- Ohne Auswahl ist nicht abschließbar (das Feld sperrt „Antworten“; das Backend nimmt eine leere
  Wahl nur mit eigener Antwort).
- Gemeinsames Ziel statt `ziel` am Schritt: kein neues Feld, klare Fehlermeldung der Prüfung.

**Deploy / Werksabgleich**

- Der Seed `themenbaum` ändert seine Fassung: ein **wartender Lauf** dieses Ablaufs bricht beim
  nächsten Zug ab (wie bei jeder Seed-Änderung). Übernahme der Werksfassung per Studio
  (Werkszustand) bzw. `import-config --werksabgleich`; eine eigene Fassung des Ablaufs behält die
  alte Einfachwahl, bis sie angepasst wird.
- Widget: keine Änderung in MS-3 (das Bundle muss nicht neu gebaut werden).
- Das Werkzeug `ui_strukturentwurf` muss Listen in `fach`/`bildungsstufe` annehmen (MS-2) –
  MS-3 nicht ohne MS-2 ausliefern.

**Nachtrag: Review-Befunde Backend (MS-Fix BE)**

- Sicherheit: Listen von Fach/Stufe/Zielgruppe unter `metadata.generation.boerdi` werden einzeilig
  (nur Texte bleiben); ein Zeilenumbruch kann in der Kompaktfassung keine Rahmenzeile mehr bilden.
- Erneut gezeigte Mehrfachauswahl („Hier weitermachen“, „schon mitten drin“, `kein_treffer`):
  neues Auswahlfeld statt Text ohne Chips; ohne Modul Chips. (Der Hinweis für eine leere Antwort
  ist mit MS-Fix2 wieder entfallen, siehe unten.)
- Vorbelegung: eine eigene Antwort neben Kästchen wird zerlegt („Sek I und Sek II“); Doppel zählen
  nicht zur Grenze 20; „alle“, „everyone“, „all“, „all levels“ setzen keine Stufe.
- Werkzeug `ui_strukturentwurf`: Einträge von `fach`/`bildungsstufe`/`zielgruppe` bis 120 Zeichen
  (Vokabular-URIs sind bis 71 Zeichen lang); ein Text mit „,“/„;“ ohne Treffer wird in Teile
  zerlegt (Fach-Labels mit Komma treffen zuerst ganz).
- Mehr als 20 Werte: Hinweis statt stiller Kürzung; der Rahmen aus der Redaktion wird vor der
  Schemaprüfung normalisiert (nur bekannte URIs, ohne Doppel, höchstens 20, Hinweis
  `redaktion.hinweis.rahmen`) statt „Der Baum passt nicht zum Entwurf“.
- Simulation/Datensicht: Testfälle mit `antwort` gelten bei beiden Stellungen des Schalters; die
  Datensicht nennt `option`/`antwort.gewaehlt` an einer Mehrfachauswahl als Liste.
- Manifest `ui-strukturentwurf` geändert → `npm run module:register` (Backend-Kopie aktualisiert);
  Widget-Bundle davon nicht betroffen (nur `dienst.parameter`).

**Nachtrag: zweites Review Backend (MS-Fix2 BE)**

- Wartet ein Lauf im Auswahlfeld, steht unter jeder anderen Antwort „Hier weitermachen“ (statt
  nichts): nach „Abbrechen“ → „Nein“, unter „Diese Wahl gilt nicht mehr“, „Freigabe nicht mehr
  offen“ und gewöhnlichen KI-Antworten. Der Knopf zeigt ein neues, gebundenes Feld. Ein
  Seitenwechsel in einer Führung zeigt die Frage als neues Feld (gespeichert) — nur nach dem
  Neuladen mit unbestimmtem Stand; sonst bleibt das Feld offen. Getippter Text, den
  die Frage nicht nimmt, beendet einen Ablauf mit `endet_bei_text` auch am Feld still.
- Feld nur, wenn der Client `ui_entscheidung` meldet (`environment.ui_module`); ohne Meldung
  (`None`: älteres Widget, API, Eval) fragt der Schritt mit Chips (Einfachwahl). Das heutige Widget
  meldet alle Module — für das Widget ändert sich nichts.
- Leere Antwort aus dem Feld: der eigene Hinweis (`action.ablauf.leereAntwort`) ist entfernt. Das
  Feld sperrt „Antworten“ ohne Wahl, und das Backend verwirft eine leere Antwort schon bei der
  Prüfung; der Zug geht dann den gewöhnlichen Weg, darunter „Hier weitermachen“.
- Vorbelegung: eine leere Liste der KI (`bildungsstufe: []`) gilt als nicht gesetzt.
- Die Frage im Feld ist reiner Text (ohne die Markdown-Escapes der Platzhalter).
- `metadata.generation.boerdi`: nur die Listen von Fach/Stufe/Zielgruppe werden normalisiert.
- Mehr als 20 Fächer/Stufen/Zielgruppen in den Argumenten: Hinweis an die Person statt stiller
  Kürzung (auch beim Bau der Anfrage).
- Redaktion: ein leerer Rahmen (alle drei Felder leer) gilt — gelöschte Vorgaben kommen nicht mehr
  aus der Basis zurück.
- Für den Entwickler der Redaktionsumgebung: ein leerer `generation.frame` löscht jetzt die
  Vorgaben (Punkte, die genau dem alten Rahmen folgten, verlieren den Wert); vorher galt dann still
  der alte Rahmen. Die Anleitung ist ergänzt (Abschnitt „Zum Rahmen“ in
  `docs/redaktion-themenbaum-anbindung.md`).
