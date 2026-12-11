# Plan: Schalter für eingebaute Werkzeuge, Nachvollziehbarkeit, Nutzungsstatistik, Studio-Optik

**Stand:** 2026-12-11. Auftrag des Nutzers: Schalter für die eingebauten Werkzeuge (Box und
Ergebnislieferung mit Warnung, dann Textausgabe), je Werkzeug die Texte und Schemata, die das
Modell sieht, eine Statistik der Werkzeugnutzung und Studio-Optik verbessern (Leitlinie:
`unslop`, CC BY 4.0, Damir Sokolovsky). Branch `werkzeuge-schalter-und-statistik`.

## Ist-Stand (Erkundung 11.12.)

- Seite „Werkzeuge“: Schalter nur für MCP-Werkzeuge (`werkzeuge_aus` je Server,
  `domain/werkzeug_freigabe.py`); eingebaute Zeilen sind „fest“ (`views/agent-tools.ts:160`).
- Eingebaute Werkzeuge haben heute verstreute oder keine Schalter:

| Werkzeug | Heutiger Schalter | Plan |
|---|---|---|
| `wissen_suchen` | je Wissensbereich `agent: false` | neuer Schalter (gilt zusätzlich) |
| `dokument_lesen` | `upload.dokument_im_chat` (ganze Funktion) | neuer Schalter (nur das Werkzeug) |
| `ui_inhaltsrahmen` | keiner, absichtlich fest | neuer Schalter, mit Warnung → Textausgabe |
| `material_vorlage` | Materialtypen `agent_werkzeug` | gespiegelt: derselbe Schlüssel |
| `liefere_ergebnis` | keiner, Gastgeber-Schema | neuer Schalter, mit Warnung |
| `ui_*`-Module | `display_rules.ui_module.agent_aus` | gespiegelt: derselbe Schlüssel |
| `ablauf-*` | Seite „Abläufe“ | bleibt dort, Verweis |

- Die Übersicht liefert nur die Beschreibung, kein Eingabeschema. Eine Überschreibung von
  Werkzeugtexten gibt es nicht.
- `tools_called` (Qualitäts-Protokoll) erfasst im Agent-Modus nicht `ui_inhaltsrahmen`,
  `liefere_ergebnis`, `ablauf-*` und synchrone Module; im Muster-Modus Vorabrufe mit Zusatz
  „(prefetch)“. `/api/agent` schreibt kein Qualitäts-Protokoll.

## Pakete

### W1 — Schalter für eingebaute Werkzeuge (Backend)

- Ein Schlüssel `eingebaute_aus: list[str]` in einem bestehenden Bereich mit Werk/eigener Fassung
  (Ort beim Bauen festlegen: Bereich der Werkzeug-Freigabe oder `01-base/engine`), Prüfung gegen
  die bekannten Namen (`wissen_suchen`, `dokument_lesen`, `ui_inhaltsrahmen`, `liefere_ergebnis`).
- `build_agent_tools` und der Muster-Weg (`response_tool_selection`) lassen abgeschaltete weg;
  der KI-Schritt eines Ablaufs auch (`ki_schritt._VIRTUELL`).
- **Box aus:** Hinweis an das Modell im Systemteil („Arbeitsergebnisse als Markdown direkt in die
  Antwort“), Material-Vorlage-Text ohne Box-Verweis. Ablauf-Schritte mit `modul: ui_inhaltsrahmen`
  bleiben (sie sind Ablauf-Konfiguration, nicht Modell-Werkzeug) — dokumentiert.
- **Ergebnislieferung aus:** Gastgeber mit `result_schema` bekommt `result: null`; Log-Warnung
  gedrosselt; der Prompt-Satz entfällt.
- Spiegeln: der Schalter der Seite schreibt bei `material_vorlage` und `ui_*` den bestehenden
  Schlüssel (eine Wahrheit).
- Tests zuerst: Angebot je Weg, Hinweistext, Ergebnis null, Validierung unbekannter Namen.

### W2 — Werkzeuge nachvollziehbar (Übersicht + Studio)

- Übersicht je Zeile: volle Beschreibung, Eingabeschema (`parameters`/`inputSchema`), Herkunft des
  Textes (Code, Manifest, MCP-Server), bei MCP die Serverbeschreibung; `respond_to_user`,
  `query_knowledge`, `select_top_cards` als Zeilen (nur Anzeige).
- Studio: Zeile aufklappbar mit Beschreibung, Schema (formatiert, kopierbar), Wirkung des
  Schalters; Schalter für eingebaute Werkzeuge mit Bestätigungsdialog bei Box/Ergebnis.

### W3 — Werkzeugtexte anpassen (nur nach Freigabe des Nutzers)

- Eigene Fassung der Beschreibung je Werkzeug (Name und Schema fest), Werksfassung daneben,
  „Zurück auf Werksfassung“, Längengrenze, Hinweis auf Cache/Probelauf. Verhalten bleibt im
  Master-Skill.

### W4 — Statistik der Werkzeugnutzung

- `tools_called` im Agent-Modus vervollständigen (Box, Ergebnis, Abläufe, synchrone Module).
- `GET /api/nutzung/werkzeuge?from&to&scope`: je Werkzeug Aufrufe, Züge, Anteil, Ergebnisse
  (ok/leer/Fehler/Zeitüberschreitung), mittlere Dauer; Namen ohne Zusatz „(…)“, Pseudonamen
  herausgefiltert; „angeboten, aber nie genutzt“ aus der Übersicht.
- Studio: Abschnitt auf „Nutzung“ und Spalte „Aufrufe (Zeitraum)“ auf „Werkzeuge“.

### W5 — Studio-Optik

- `origin-scope` (Datenbasis, auf 5 Seiten) als schmale Knopfleiste mit Erklärung darunter statt
  hoher Karten; Kopfzeile „Nutzung“ (Zeitraum + Datenbasis) flach.
- Durchgang aller Seiten im Browser gegen eine Wegwerf-Datenbank; Befunde nach `unslop`
  (Polish-Modus: 4-px-Raster über `--st-*`, drei Textrollen, Gewichte 400/500, Satzschreibung,
  keine Punkte an kurzen Beschriftungen, gleiche Dinge gleich groß); Liste mit Fix je Seite.

## Prüfung

Backend-Suite, Studio-Tests, ruff/eslint, Browser-Abnahme gegen Wegwerf-DB; Review nach jedem
Paket, bei 2 MAJOR/1 CRITICAL ein zweites.
