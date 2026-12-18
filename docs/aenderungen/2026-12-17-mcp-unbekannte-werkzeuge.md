# 2026-12-17 – Unbekannte Werkzeuge des Hauptservers nutzen (MCP-core, Teil B)

Branch `mcp-unbekannte-werkzeuge` (auf `mcp-core-abgleich`, PR #127). Plan
`docs/plans/2026-12-17-mcp-core-abgleich.md`, Abschnitt „Teil B“.

**Was neu ist**

- Führt der Hauptserver (Linie `core`) ein Werkzeug, das der Katalog des Chatbots nicht kennt,
  bekommt die KI es ohne Code-Änderung — als `wlo-mcp__<name>`, ohne Karten, Antwort gekürzt.
- **Lesende** (vom Server als `readOnlyHint` gekennzeichnet) sind ab Werk an und unter „Werkzeuge“
  (Gruppe „Weitere des Hauptservers“) abschaltbar.
- **Schreibende** (alles andere, auch ohne Kennzeichnung) sind ab Werk aus. Eingeschaltet bekommt
  sie die KI nur im Agent-Modus mit persönlicher Anmeldung. Jede Änderung legt sie als Vorschau mit
  Bestätigungs-Knopf vor; ausgeführt wird erst nach dem Klick der Person, genau einmal. Ein
  getipptes „ja“ genügt nicht. Werkzeuge, die der Server als zerstörend kennzeichnet, tragen in der
  Vorschau einen deutlichen Warnhinweis. Beim Einschalten fragt das Studio nach.
- Höchstens 8 solcher Werkzeuge (rund 3 000 Tokens) gehen an die KI; weitere zeigt das Studio mit
  Hinweis — wer eines abschaltet, macht Platz.
- `search`/`fetch` des core bleiben bewusst weg (Dubletten der Suche, ohne Karten). Heute ist am
  core damit kein Werkzeug unbekannt; die Regel greift bei neuen.
- Beim WLO-MCP 1.8 ändert sich nichts.
- Nebenbei behoben: bei `update_contents`, `attach_fulltexts`, `add_to_collections` des core kam
  keine Abnahme zustande (Schlüssel stand oben im strukturierten Teil, nicht in `confirm`).

**Nach dem Sicherheits-Review**

- Ein Werkzeug, das sich lesend nennt, aber einen Bestätigungsschlüssel nimmt, gilt als schreibend.
- Die eigene Vorschau zeigt die Angaben vollständig — mit Zeilenumbrüchen und gekennzeichneten
  unsichtbaren Zeichen. Zu umfangreiche Angaben werden nicht zur Bestätigung vorgelegt.
- Kein Bestätigungsschlüssel mehr im Text an die KI, auch nicht tief im strukturierten Teil.
- Ein weiterer MCP-Server mit einer Kennung, die wie die des Hauptservers beginnt, wird verworfen.
- Lesende Werkzeuge haben beim Budget Vorrang vor schreibenden.
- Zweites Review: Die Bestätigungs-Box zeigt die Rückfrage des Chatbots wortgleich; kein Wert kann
  sie mehr abschneiden oder einen Teil als Schlüssel verdecken. Die Beschreibung des Servers steht
  als reiner Text darin.

- Drittes Review: Das Widget wandelt in Code-Blöcken nichts mehr um (Formeln, Icons, interne
  Marker) — auch nicht in den Angaben der Bestätigungs-Box.

**Betrieb**

- **Widget neu bauen** (das Image baut es mit): erst dann wirkt die Änderung am Renderer. Die
  Bestätigungs-Box ist dank Markierung im Backend auch mit dem alten Bündel richtig.
- Keine Migration. Neues Feld `werkzeuge_an` im Eintrag des Hauptservers (Wissen → MCP-Server;
  geschaltet auf der Seite „Werkzeuge“).
- Der Bestätigungsschlüssel für Werkzeuge ohne eigenen Server-Schlüssel wird aus `STUDIO_API_KEY`
  abgeleitet und gilt dann in allen Pods. Ohne `STUDIO_API_KEY` gilt er nur im Prozess, der ihn
  ausgab: nach einem Neustart zwischen Vorschau und Klick kommt eine neue Vorschau.
