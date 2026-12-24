# ui_strukturabgleich

Paket U4 (Plan `docs/plans/2026-11-08-pakete-m1-u4-u5-u3-5.md`). Der Strukturentwurf der Person (Teil `draft`)
gegen eine bestehende Sammlung in edu-sharing.

- **Art:** `anzeigen`, nachgeladen (`laden: bei_bedarf`), rahmenloses Custom Element `<boerdi-ui-strukturabgleich>`.
- **Dienst:** `strukturabgleich` (`backend/src/boerdi/ui_module/dienst_strukturabgleich.py`). Er arbeitet ohne
  LLM. Führt der MCP-Server `list_collection_tree` (SW-4, Plan `2026-11-14-sammlungsstruktur-werkzeuge.md`),
  liest er den Baum als Liste, so tief wie der Entwurf reicht, und gleicht **bis Ebene 4** ab; sonst liest er mit
  `browse_collection_tree` (Tiefe 2, mit Inhaltszahlen) und gleicht Ebene 1 und 2 ab. Den Abgleich selbst
  macht `domain/strukturabgleich.py`.
- **Parameter für die KI:** `sammlung` (nodeId), `titel` (nur zur Anzeige), `abdeckung` (U5). Der Entwurf ist
  der zuletzt gezeigte, sonst der aus dem Vorgang (Teil `draft`), nie aus den Argumenten.
- **Abdeckung (U5):** Mit `abdeckung: true` zählt der Dienst je Knoten die Treffer in ganz edu-sharing
  (`services/abdeckung.py`), nur wenn `count_wlo_content_matches` im Zug angeboten ist. Lücken haben höchstens
  2 Treffer. Gezählt wird für Ebene 1 und 2 (`abdeckung.nur_bis_ebene`); tiefere Knoten tragen keine Zahl,
  „Genauer“ sagt es einmal.
- **Anzeige:**
  - ein Baum wie Bestand und Entwurf (seit UE-C, Plan `2026-12-24-ui-module-einheitlich.md`; Linien, Tasten und
    Fokus aus `../_baum/`), **eine Zeile je Knoten**: Titel, Art als Wort (**Vorhanden**, **Ähnlich**, **Neu**),
    „42 Inhalte · 85 Treffer“, „Lücke“. Heißt die Sammlung wie der Knoten, ist der Titel der Link; sonst steht sie
    in einer Nebenzeile („in edu-sharing: …“). Wurde ein Knoten ohne zugeordneten Elternpunkt gefunden, steht
    dabei, unter welcher Sammlung;
  - bis acht Knoten offen, sonst zugeklappt; ein zugeklappter Zweig zeigt seine Summe („darunter 2 neu, 1
    ähnlich, 1 Lücke“). Der Baum rollt in sich. Klappen zeichnet nichts neu; der Stand bleibt beim Sprachwechsel;
  - Tasten wie im Bestand; Enter auf einem Blatt öffnet seine Sammlung. In der Tab-Folge stehen nur die Links des
    aktiven Knotens;
  - „Nicht gefunden“ statt „Neu“, wo die Sammlung gekürzt oder nicht vollständig gelesen ist (`ungewiss`),
    mit dem passenden Hinweis darunter; auch der Kopf zählt sie eigens, nicht als „neu“ (`zahlen.neu` enthält sie);
  - zugeklappt mit Zahl: „Lücken“ (fehlen Zählungen, steht es dabei: „Lücken (2) · 7 von 8 Knoten gezählt“) und „Nur in edu-sharing“; hinter „Genauer“ die Zählregeln. Was die Person sonst
    falsch deutet (nichts gezählt, gesperrt, Fach unbekannt, keine Lücken), steht offen da.
- **Dateien:** Regeln `abgleich-daten.ts`, Baum `abgleich-baum.ts`, Abschnitte `abgleich-abschnitte.ts`, Bauhilfen
  `abgleich-dom.ts`, Texte `abgleich-texte.ts`, Aussehen `ui-strukturabgleich.element.scss` (nach Änderungen
  `npm run module:register`).
- **Links** laufen über `host.link` (Fähigkeit `oeffnen`). Titel stehen als `textContent`.
- **Textfassung** für Widgets ohne das Modul: die Zahlen und die neuen Knoten.
