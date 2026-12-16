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
