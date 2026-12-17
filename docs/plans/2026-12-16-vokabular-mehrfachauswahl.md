# Fach, Bildungsstufe und Zielgruppe durchgängig mit Mehrfachauswahl (16.12.2026)

Auftrag (Nutzer 16.12.): „bitte so anpassen das es durchgängig multiselectfähig ist – von ui bis
daten-input und output.“

## Befund

Datenformat, Verfahren v2, Generator-Anfrage, Redaktions-Ereignisse und MCP-Schreibweg tragen schon
Listen (`frame.*_uri` bis 20, Properties `ccm:taxonid`, `ccm:educationalcontext`,
`ccm:educationalintendedenduserrole`). Auf einen Wert beschränken drei Stellen:

1. Widget-Modul `ui_strukturentwurf`: `<select>` für Vorgaben und Punkt (`entwurf-zeichnen.ts`
   `auswahl`), Regeln `setzeRahmen`/`setzeVokabular` nehmen eine URI. Mehrere ankommende Werte
   zeigen nur den ersten und werden beim Ändern still auf einen reduziert.
2. Werkzeug `ui_strukturentwurf`: `fach`/`bildungsstufe` je ein Text, keine `zielgruppe`;
   `strukturentwurf_v2.kopf` bildet höchstens eine URI.
3. Ablauf „Themenbaum erstellen“: Frage `stufe` nur Einfachauswahl; die Ablauf-Steuerung kennt
   keine Mehrfachauswahl.

## Entscheide

| Nr | Entscheid |
|---|---|
| MS-E1 | Alle drei Felder sind Listen, von der Eingabe bis zur Ausgabe. Höchstens 20 Werte je Feld (wie `frame` und MCP). Nur Werte aus dem Vokabular; Unbekanntes fällt mit Hinweis weg (wie bisher). |
| MS-E2 | Widget: je Feld eine aufklappbare Liste mit Kästchen (Tastatur, Bildschirmleser, 320 px), gewählte Werte als Text/Chips sichtbar. Für Vorgaben und für jeden Punkt. „Wie oben“ bleibt: ein Punkt ohne eigene Werte folgt den Vorgaben. |
| MS-E3 | Werkzeug: `fach`, `bildungsstufe`, neu `zielgruppe` nehmen einen Text oder eine Liste von Texten. Jeder Wert wird einzeln auf das Vokabular abgebildet. |
| MS-E4 | Ablauf-Steuerung: Schritt `nachricht` bekommt `mehrfach: true`. Optionen werden umschaltbar; geschrieben wird eine Liste. *Umgesetzt:* keine eigene Oberfläche, sondern die vorhandene `ui_entscheidung` (Kästchen, Knopf „Antworten“) – siehe `docs/aenderungen/2026-12-16-vokabular-mehrfachauswahl.md`. Freitext bleibt möglich. Studio-Editor, Import/Export und KI-Anleitung kennen das Feld. Die Frage `stufe` im Seed nutzt es. |
| MS-E5 | Keine neuen Fragen im Ablauf (Fach kommt weiter aus Thema/Unterlagen/Vorbelegung). |
| MS-E6 | Budget: ~~Modul-Grenzen bleiben (Summe 60 kB)~~ – Nutzer-Entscheid 16.12.: je Modul bis 30 000 B gzip, Summe 70 000 B. |
| MS-E7 | Nutzer 17.12.: zwei Grenzen je Feld. **Generierung höchstens 20** (Werkzeug-Argumente, KI-Text, Anfrage an das Verfahren — auch der Rahmen einer Vorlage, gekürzt mit Hinweis). **Gespeichert bis 500** (`se.GESPEICHERT_WERTE`): von Hand gesetzt, Rückweg der Redaktion, Prüfung des Baums, Modul-Schemas (`frame`, `properties`). Werte der KI kommen höchstens 20 dazu, vorhandene bleiben. Ausnahme bleibt der MCP beim Anlegen in WLO (`WERTE_JE_FELD` 20, seine Grenze). |

## Pakete

- **MS-1 Widget-Modul** (`frontend/projects/ui-module/src/ui-strukturentwurf/`): Mehrfachauswahl,
  Regeln für Listen, Export, Leseansicht, Tests, E2E.
- **MS-2 Werkzeug und Backend** (`backend/src/boerdi/ui_module/`, `services/strukturentwurf_v2*.py`,
  `services/strukturentwurf_vokabular.py`, Manifest des Werkzeugs): Listen und `zielgruppe`.
- **MS-3 Ablauf** (Ablauf-Steuerung, Widget-Darstellung der Optionen, Studio-Editor,
  Import/Export, `services/ablauf/vorbelegung.py`, Seed `06-ablaeufe/themenbaum.yaml`).
- **MS-4** Review, Befunde, Suite, PR.
