# Plan 2026-12-25 – Ein Datenformat für beide Themenbäume

Auftrag (Nutzer, 25.12.): Das Format v2 abwärtskompatibel erweitern, die Anzahl der Inhalte als Option in beide
Themenbaum-Module aufnehmen, der Sammlungsbaum (`ui_themenbaum`) nutzt dasselbe Format wie der Entwurf
(`ui_strukturentwurf`), das alte Anzeigeformat kommt ganz raus.

## Entscheide

- **EF-1 Format:** `ui_themenbaum` und `POST /api/ui/themenbaum/zweig` liefern einen Baum v2 (`wlo.themenbaum@2`):
  `metadata`, `collection[]` mit `key`, `title`, `nodeId`, `subcollections`. Felder ohne Inhalt fehlen
  (kein Kurztitel, keine `properties`): der Baum läuft mit jeder Antwort und im Verlauf mit.
- **EF-2 Zusatzangaben:** Was nur der Chatbot braucht, steht wie bisher unter `metadata.generation.boerdi`.
  Neu, alle optional:
  - `knoten[key]`: `inhalte_anzahl` (ganze Zahl ab 0), `url` (http/https), `mehr` (weitere Unterthemen),
    `nicht_lesbar` (`ausfall` | `gesperrt`)
  - Kopf: `wurzel_url`, `wurzel_mehr`, `entwurf_moeglich`, `nicht_lesbar` (nur Zweig: `gesperrt`).
    `quelle: "wlo"`, `wurzel_wlo_id` und `gekuerzt` gibt es schon.
- **EF-3 Abwärtskompatibel:** Nur optionale Felder, kein Pflichtfeld neu, keins umbenannt. Jeder bisherige Baum v2
  gilt weiter; der Themenbaumgenerator und die Redaktion übergehen `boerdi`. `ui_strukturentwurf` behält seine Version (2).
- **EF-4 Altes Format raus:** `titel/wurzel_id/knoten/id/kinder/anzahl` verschwinden aus Vertrag, Backend, Widget,
  Studio, Tests und aktueller Doku. Kein Umwandler. `ui_themenbaum` wird Version **2**: Bäume in alten Chats zeigt
  das Widget dann von selbst als Textfassung mit Links (bestehende Regel für fremde Hauptversionen).
- **EF-5 Anzahl:** Aus `contentsCount` (Inhalte **einschließlich Unterthemen**), ohne Zusatzabruf — gemessen am
  25.12. (MCP 1.6.0): Physik 97/97, Mathematik 79/79 Knoten. `fileCount` (nur direkt, ein Abruf je Knoten) wird nicht
  mehr gelesen: zwei Bedeutungen in einem Feld wären falsch. Fehlt die Zahl, steht nichts da; `0` ist eine Angabe.
- **EF-6 Anzeige:** In beiden Modulen neben dem Titel als „70 Inhalte“ (`aria-describedby`). Im Entwurf nur an
  Punkten mit der Angabe (also aus edu-sharing übernommen); die dem Punkt zugeordneten Dateien (`contents`)
  bleiben davon getrennt.
- **EF-7 Gilt nur, solange sie stimmt:** Nach dem Anlegen in edu-sharing (`mit_kennungen`) immer, sonst wenn ein
  Punkt eine andere `nodeId` bekommt (Rückweg der Redaktion), fallen `inhalte_anzahl`, `url`, `mehr` und `nicht_lesbar` weg — sie meinten die Quellsammlung.
- **EF-8 Grenzen:** Die Anzeige bleibt bei 30 × 10 Punkten je Abruf und lädt bis Ebene 8 nach. Die Grenzen des
  Entwurfs (4 Ebenen, 250 Punkte) gelten beim Umwandeln.
- **EF-9 Unverändert:** Die KI sieht im Anzeigebaum weiter keine Knoten; Optik und Bedienung bleiben;
  `ui_strukturabgleich` hat eine andere Aufgabe (Vergleich) und behält seine Form.

- **EF-10 Eine Darstellung (Nutzer, 25.12.):** Der Entwurf übernimmt vom Sammlungsbaum, dass der Baum in sich
  rollt und Titel und Zahl eine Spalte neben dem Pfeil teilen. Der gewählte Punkt bleibt dabei sichtbar, auch
  nach Verschieben über die Leiste und nach „Knoten danach“. Grenze aller nachgeladenen Module: 70 → 75 kB gzip.

## Beispiel

```json
{"metadata": {"title": "Physik", "generation": {"boerdi": {"quelle": "wlo", "wurzel_wlo_id": "…",
   "gekuerzt": true, "knoten": {"k1": {"inhalte_anzahl": 70, "url": "https://…"}, "k1-1": {"mehr": true}}}}},
 "collection": [{"key": "k1", "title": "Akustik", "nodeId": "…",
   "subcollections": [{"key": "k1-1", "title": "Schwingungen", "nodeId": "…"}]}]}
```

## Pakete

1. **EF-A Vertrag:** beide `manifest.json`, erzeugte Dateien.
2. **EF-B Backend:** `ui_module/themenbaum.py`, `strukturentwurf_bestand.py`, `themenbaum_zweig`, `datenquelle`,
   `themenbaum_v2/baum(_bau).py`, Tests.
3. **EF-C Widget und Studio:** `ui-themenbaum/`, `ui-strukturentwurf/` (Anzahl), Studio-Vorschau, E2E.
4. **EF-D:** Doku, unabhängiges Review, Browser-Abnahme.

## Nachweise

- Jeder Anzeigebaum mit Titel und UUID-Kennungen besteht auch den Vertrag des Entwurfs und `baum_bau.fehler`.
- Bisherige Bäume v2 (Beispiele des Entwurfs, Testdaten) bestehen unverändert.
- Ein Block `ui_themenbaum` Version 1 zeigt die Textfassung.
- Grenze der Modul-Größe (seit EF-10 75 kB gzip zusammen) hält.

## Nicht dabei

Tiefere Ebenen beim Umwandeln in einen Entwurf (heute zwei) — eigenes Paket.
