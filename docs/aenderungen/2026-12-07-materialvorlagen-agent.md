# 2026-12-07 – Materialvorlagen: 30 Typen, gemeinsame Regeln, Werkzeug im Agentenmodus

## Was sich ändert

- **Vorlagen** (`backend/seeds/05-canvas/material-types.yaml`): 30 didaktische Typen. Ihre `structure` ist wörtlich aus den Vorlagen der Redaktion übernommen: Arbeitsblatt, Übungsaufgaben, Lückentext, Quiz/Test, Lernkarten, Lesetext mit Fragen und 24 weitere Typen bis zur Lerngeschichte.
  - `auto` zählt jetzt alle 30 Typen auf.
  - Die fünf analytischen Typen bleiben unverändert: Bericht, Factsheet, Steckbrief, Pressemitteilung, Vergleich.
- **Gemeinsame Regeln** (neues Feld `global_rules`, 13 Regeln): die Globalen Generierungsregeln der Redaktion mit zwei Ergänzungen.
  - Regel 7 nennt die Formel-Schreibweise des Widgets: `\( … \)` im Satz, `\[ … \]` abgesetzt.
  - Neue Regel 9: Ist der kompendiale Text der Sammlung bekannt, richtet sich das Material danach, besonders nach Lehrplanvorgaben. Lehrplanbezüge kommen nur aus belegten Quellen.
  - Die Regeln gelten nur für didaktische Typen.
  - Im Musterweg stehen sie vor den Vorgaben des Typs. Ist das Feld leer, bleibt der Prompt Byte für Byte wie bisher.
- **Neues Werkzeug `material_vorlage`** im Agentenmodus (virtuell wie `wissen_suchen`, nicht am MCP):
  - Der Agent ruft es vor dem Schreiben neuen Materials auf und erhält Aufbau und Regeln des Typs sowie die gemeinsamen Regeln.
  - Ein freier Name („Mindmap“) wird über die Aliase zugeordnet. Ein unbekannter Name fällt auf `auto` zurück, mit Hinweis.
  - Werkzeug im Katalog ⇔ kurze Regel `MATERIALVORLAGE` im Systemteil. Am KI-Schritt eines Ablaufs wird das Werkzeug nicht angeboten.
  - Die Antwort endet mit dem Satz, dass die Ausgaberegeln für das Material im `ui_inhaltsrahmen` gelten, nicht für die Chat-Antwort.
  - Dieselbe Vorlage zweimal hintereinander (zwei Quizze) gilt nicht als Stillstand.
- **Studio-Schalter** `agent_werkzeug` (Vorgabe: an) und die gemeinsamen Regeln stehen im Panel „Materialtypen“ im neuen Abschnitt „Gemeinsam“.
  - Der Abschnitt hat seinen eigenen Entwurf, eigenes Speichern und eigene Konfliktbehandlung (409).
  - Er liegt im selben Bereich wie die Liste, weil ein zweites Formular auf denselben Bereich 409 gäbe.
  - Ist der Schalter aus, zeigt die Werkzeugübersicht die Sperre `material_templates_off` mit einem Link zur Seite.
  - „Trotzdem speichern“ liest den Bereich frisch und überschreibt nur den eigenen Abschnitt. Ein erzwungener Typ dreht also den Schalter einer anderen Person nicht zurück, und umgekehrt.
  - „Neu laden“ im Konflikt von „Gemeinsam“ lässt einen halb bearbeiteten Typ stehen.
- **Navigation:** „Materialformate“ steht jetzt unter „Gemeinsam“ und ist damit auch im Agent-Arbeitsbereich erreichbar.
- **Aliase** (`type-aliases.yaml`): Für die neuen Typen gibt es deutsche und englische Aliase, die jeweils zum Typ führen.
  - `zusammenfassung` führt jetzt zum eigenen Typ statt zu `infoblatt`. Neu ist `merkblatt` → `infoblatt`.
  - Mehrdeutige Wörter wie „Klausur“ oder „Fallbeispiel“ sind bewusst keine Aliase.
- **Typ-Erkennung** (`extract_material_type_from_message`): Nennt eine Nachricht mehrere Typen, gilt jetzt der **zuerst genannte**. Bisher gewann der längste Alias.
  - Beispiele: „Quiz zur Vorbereitung auf die Klassenarbeit“ ergibt Quiz, „Arbeitsblatt mit Erwartungshorizont“ ergibt Arbeitsblatt.
  - Vorrang hat nur das ausdrücklich verlangte Format: „ein Quiz als Arbeitsblatt“ ergibt Arbeitsblatt.
  - Ineinander liegende Aliase verhalten sich wie bisher, „differenziertes Arbeitsblatt“ schlägt „Arbeitsblatt“.
  - Steht nur ein Typwort in der Nachricht, wird es weiterhin erkannt. „Material für meine Unterrichtsreihe“ setzt also den Typ Unterrichtsreihe.
- **Schmale Route** `PUT /api/config/canvas/material-types`: Sie lässt Schalter und gemeinsame Regeln stehen, statt sie still zu löschen.
- **Wirkungs-Karte:** Der Bereich wirkt jetzt in beiden Modi voll. Das Feld `agent_werkzeug` wirkt nur im Agentenmodus.

## Tests

- Neu: `backend/tests/test_material_vorlage.py` mit 16 Tests. Abgedeckt sind:
  - der Seed;
  - Schalter und Rückfall;
  - Antwort, Aliase und `auto`;
  - der Katalog (nicht sperrbar);
  - die Schleife (kein MCP-Aufruf);
  - die Übersicht;
  - der Musterweg mit und ohne Regeln.
- Ergänzt:
  - Prompt-Vorschau (Kopf mit und ohne Werkzeug);
  - Agent-Attrappen;
  - Konfig-Lader;
  - die schmale Route (behält Schalter und Regeln, nur mit Postgres);
  - Studio-Panel (Abschnitt „Gemeinsam“);
  - Navigation;
  - Sperrtexte;
  - Zähler.

## Offen / Hinweise

- **Bestehende Installationen:** Wer den Bereich im Studio angepasst hat (Status `eigen-neues-werk`), bekommt die neuen Vorlagen nicht automatisch. Nötig ist der Werksabgleich im Studio oder `import-config --werksabgleich`.
- **LaTeX im Musterweg:** Der Musterweg verbietet LaTeX im Erzeuger-Prompt und entfernt es aus der Antwort. Das widerspricht Regel 7, betrifft aber nur den Musterweg.
- **Länge im Musterweg:** `max_tokens=2500` dürfte für die langen Vorlagen (3–7 KB) knapp sein.
- **Englische Beschriftungen** einiger bestehender Typen bleiben unverändert.

## Deploy

Keine Migration. Der Seed kommt über `import-config` oder den Werksabgleich. Das Widget-Bundle ist nicht betroffen.
