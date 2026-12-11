# 2026-12-11 – Eingebaute Werkzeuge schaltbar, Werkzeug-Statistik, Studio-Optik

Plan: `docs/plans/2026-12-11-werkzeuge-schalter-statistik.md`. Branch `werkzeuge-schalter-und-statistik`.

## Was sich ändert

- **Eingebaute Werkzeuge abschaltbar (W1).** Auf der Studio-Seite „Werkzeuge“ tragen Wissenssuche
  (`wissen_suchen`), Dokument lesen (`dokument_lesen`), die Ergebnis-Box (`ui_inhaltsrahmen`) und die
  Ergebnislieferung (`liefere_ergebnis`) einen Schalter in ihrer Zeile. Er schreibt sofort
  `werkzeuge_aus` im Bereich `01-base/engine`. Dafür liest er den Bereich frisch und schreibt
  bedingt auf dessen Version, so geht eine andere Änderung nicht verloren. Das Feld steht
  zusätzlich als Auswahl auf der Engine-Seite. Unbekannte Namen fallen still weg (mit
  Log-Warnung): Ein Tippfehler darf den Bereich nie ungültig machen, sonst fiele die Anlage auf die
  Muster-Engine zurück.
  - **Box aus:** Kein `ui_inhaltsrahmen` im Agent- und Muster-Weg. Eine Regel im Systemteil
    verlangt Arbeitsergebnisse als Markdown in der Antwort. Gelieferte und geratene Boxen
    (M09–M11) gehen als Text in die Antwort (`turn_persist._boxen_erlaubt`). Abläufe, die die Box
    als Schritt zeigen, sind nicht betroffen.
  - **Ergebnislieferung aus:** Kein `liefere_ergebnis` und kein Prompt-Satz dazu, auch wenn eine
    Gastanwendung ein `result_schema` schickt (`result` bleibt leer). Der Chat antwortet als Text.
  - Beide fragen im Studio vor dem Abschalten nach; abgelehnt springt der Haken zurück.
  - Die Prompt-Vorschau folgt denselben Schaltern.
  - Materialvorlagen, UI-Module und Abläufe behalten ihren Schalter auf ihren eigenen Seiten. So
    gibt es je Werkzeug nur einen Schalter.
- **Nachvollziehbarkeit (W2).** Jede Zeile auf „Werkzeuge“ zeigt eingeklappt „Was das Modell
  sieht“: den vollen Wortlaut der Beschreibung und das Eingabeschema, auf den Server zugeschnitten.
  Die Übersicht (`GET /api/agent-center/tools`) liefert dazu `parameters`, `switch`, `switch_on`,
  `switch_warn`. Abgeschaltete eingebaute tragen die Sperre `switched_off`.
- **Werkzeug-Statistik (W4).**
  - Das Qualitätsprotokoll schreibt flach `tools_used`. Im Agent-Weg ist das jeder Aufruf des
    Modells aus der Rundenspur, auch Box, Ergebnis, Abläufe, UI-Module und `respond_to_user`. Im
    Muster-Weg ist es `tools_called` ohne Klammer-Zusätze („ (prefetch)“) und ohne Pseudo-Namen.
  - Neuer Endpunkt `GET /api/nutzung/werkzeuge` mit denselben Filtern wie `/ueberblick`. Er liefert
    je Werkzeug Aufrufe, Züge, Ergebnisse (aus `tool_outcomes`) und die mittlere Dauer. Ältere
    Zeilen ohne `tools_used` bereinigt die Datenbank genauso.
  - Studio: Abschnitt „Werkzeuge“ auf der Seite „Nutzung“ und Spalte „Genutzt (30 Tage)“ auf
    „Werkzeuge“. „nie“ markiert ein angebotenes Werkzeug ohne Aufruf.
- **Studio-Optik (W5).**
  - Die Datenbasis (Analyse, Kosten, Nutzung, Sitzungen) ist eine 36 px hohe Segmentleiste statt
    vier Karten. Die Erklärung der gewählten Option steht darunter und hat festen Platz für zwei
    Zeilen.
  - Der Zeitraum steht ohne Kasten. Stehen Zeitraum und Datenbasis nebeneinander, liegt die Leiste
    auf der Linie der Datumsfelder; sonst steht sie direkt unter ihrer Überschrift.
  - Hilfstexte verschieben keine Felder mehr (Hinweis des Nutzers). Nachgemessen bei 1366, 1024
    und 375 px.

## Nach dem Review

Unabhängiges Review: 0 kritisch, 1 schwer, 4 mittel, 3 klein. Alles ist behoben:
- **Materialvorlage ohne Box-Verweis (schwer):** Ist die Box aus, sagen Beschreibung und Ergebnis
  von `material_vorlage` „als Markdown in die Antwort“. Vorher verwiesen sie auf das nicht
  angebotene Werkzeug, und ein zweiter abgewiesener Aufruf endete als Stillstand.
- **Ablauf-Voraussetzung:** Ist `dokument_lesen` abgeschaltet, gilt die Voraussetzung
  `dokument_lesen` als nicht erfüllt.
- **Statistik:** Abgewiesene (nicht angebotene) Aufrufe zählen nicht. `respond_to_user` steht in
  der Liste, macht aber keinen „Zug mit Werkzeug“.
- **Studio:**
  - Nach einem Konflikt (409) springt der Haken auf den gespeicherten Stand zurück.
  - Die Hinweise der Datenbasis liest ein Screenreader nur einmal vor.
  - Ein Fehler der Statistik wird angezeigt.
  - Auf schmalen Schirmen hat die Erklärung Platz für drei Zeilen.

## Nicht enthalten

- **W3, Werkzeugtexte im Studio anpassbar:** wartet auf die Entscheidung des Nutzers.

## Prüfungen

- Backend: Tests für Modell, Agent-Zug, Muster-Weg, Box-Textweg, Prompt-Vorschau, Übersicht,
  `tools_used`, die Statistik gegen die echte Postgres und den Router. OpenAPI-Vertrag neu erzeugt
  (`docs/api/openapi-v1.json`), Schema-Fixture des Studios neu erzeugt.
- Studio: volle Suite 2559 Tests grün.
- Browser-Rundgang gegen eine Wegwerf-DB (`boerdi_w5_browser`, 24 Probezüge).

## Deploy

Keine Migration, keine neue Umgebungsvariable. Die Statistik füllt sich für neue Züge vollständig.
Ältere Zeilen zählen über `tools_called`, im Agent-Weg also ohne die virtuellen Werkzeuge.
