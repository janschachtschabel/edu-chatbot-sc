# 2026-12-09 – Generische MCP-Anbindung (erster Schnitt)

Plan: `docs/plans/2026-12-09-generische-mcp-anbindung.md`. Branch `generische-mcp-anbindung`.

## Was sich ändert

- **Alter und neuer MCP sind austauschbar.** Gewechselt wird nur über `MCP_SERVER_URL`. Die Server-Linie
  erkennt der Chatbot am Handschlag (`serverInfo.name`): `wlo-mcp` → `wlo-1.8`, `edu-sharing-mcp` →
  `core`. Übersteuerbar mit `MCP_CONTRACT` (`auto` | `wlo-1.8` | `core`, Vorgabe `auto`).
- **Ein Namensverzeichnis an einer Naht** (`domain/mcp_vertrag.py`): Die bisherigen Namen bleiben
  intern. `transport.call_tool` übersetzt sie für den Hauptserver hinaus und übersetzt die Namen des
  Servers in Text, strukturierter Antwort und Fehlermeldung zurück. `faehigkeiten` liest die
  Werkzeugliste des Servers mit internen Namen. Damit wirken alle bestehenden Wachen
  (`kennt_werkzeug`) auch beim neuen Server, etwa für Ablage, Upload-Orte und Kestra-Starter.
  Fremde Zusatz-Server werden nie übersetzt.
- **Angeboten wird nur, was der Server führt.** Liegt die Werkzeugliste vor, bekommt das Modell (Agent
  und Muster) kein Katalogwerkzeug, das der Server nicht nennt, und keinen Parameter, den er an diesem
  Werkzeug nicht nennt. Das passt den Chatbot auch an ein anderes Profil oder Metadatenset an (ein
  Filter, den das Repository nicht kennt, wird gar nicht erst angeboten). Ohne Liste gilt der Katalog
  wie bisher.
- **Linie robust erkannt:** Kennt der Chatbot `serverInfo.name` nicht (etwa ein Vorschaltrechner mit
  eigenem Namen), entscheidet die Werkzeugliste. Übernommen wird die Linie nur mit einer brauchbaren
  Liste; jeder Wechsel steht im Log (INFO).
- **Fehlende Werkzeuge gehen nicht hinaus:** Was die Linie nicht führt und der Server nicht nennt, lehnt
  `transport.call_tool` lokal ab (Art `tool`, nichts ausgeführt). Das spart den Rundweg.
- **Studio:** Die Werkzeugliste des Hauptservers wird ebenfalls in interne Namen übersetzt. Sonst
  meldete „fehlt am Server“ beim neuen Server jedes umbenannte Werkzeug.
- `discover_server` liefert zusätzlich `server.software` (= `serverInfo.name`); das Studio-Feld ist
  additiv.

## Geprüft

- Unit-Tests: `tests/test_mcp_vertrag.py`, `tests/test_mcp_linie.py`. Wächter: Beim alten Server fällt
  kein Katalogwerkzeug und kein Parameter weg (Vorlage `tests/fixtures/mcp_wlo18/tools_list.json`,
  Staging-MCP am 2026-12-09). Bestehende Tests, die mit einer Teil-Liste nur einen Merker setzten,
  bauen die Liste jetzt wie der echte Server aus dem ganzen Katalog (`tests/_mcp_katalog.py`).
- Unabhängiges Review: 1 MAJOR (Studio), 5 MINOR, 2 NIT; MAJOR und MINOR behoben. Testvorlage der Werkzeugliste
  des neuen Servers (Stand `4458722`, Profil `wlo`): `tests/fixtures/mcp_core/tools_list.json`.
- Probe gegen einen lokal gestarteten `edu-sharing-mcp` (Staging-Repository, Gast, nur lesend) über
  den echten Client: Linie erkannt; Suche (alle/Inhalte/Sammlungen) mit Karten; Sammlungstext,
  Inhalte und Pfad einer Sammlung; Fachportale (`list_top_collections`); Vokabular; Anmeldestatus;
  Skill-Verzeichnis. `get_url_text` und die Mehrfachsuche werden nicht angeboten.
- Größe des Werkzeugangebots an den Agenten: neuer Server 28 Werkzeuge / ~41 000 Zeichen, heutiger
  Staging-Server 30 / ~52 000. Übersetzen einer 160-kB-Antwort: ~4 ms; beim alten Server entfällt es.

## Noch offen (nächste Schnitte)

- Muster und Abläufe, die ein fehlendes Werkzeug fest nennen (Themenbaum anlegen, Umhängen, Ordnen,
  Vorschläge an Sammlungen), blenden sich noch nicht selbst aus (G-5 vollständig).
- **Abmelden beim neuen MCP widerruft nicht:** `/auth/revoke` nimmt dort nur einen JSON-Body
  `{"token": …}`, unser Backend schickt den Block als Bearer (Form des alten MCP seit R2). Der neue
  antwortet 415, der Block bleibt bis zum Ablauf gültig. Vorschlag: bei 400/415 einmal mit JSON-Body
  nachfassen; zusätzlich Wunsch an den MCP-Entwickler. Gemessen an der Pre-Staging-Instanz.
- Anmeldestand beim neuen MCP ohne `/auth/status`: Rückfall auf das Werkzeug `auth_status`
  (langsamer, ohne Ablaufdatum).
- Sicherheitsnetz der Filter in `tool_loop` (Fach, Stufe, Materialart nachsetzen) prüft noch nicht, ob
  der Server den Filter führt (Review NIT).
- Studio: Linie und erkannte/fehlende Werkzeuge des Hauptservers anzeigen (G-7).
- Werkzeugbeschreibungen: Vorschläge an den MCP-Entwickler statt eigener Zusatztexte (T-1).
- Anmeldung am neuen Server (Phase O).
- Vor dem Schreiben über den neuen Server (erst mit Phase O möglich): Dort ersetzen
  `update_content` und `decide_suggestion` Fach, Stufe, Zielgruppe und Inhaltstyp; nur Schlagwörter
  werden ergänzt. Unser Text zu `wlo_decide_suggestion` („ergänzt“) passt dann nicht.
- Aufzählungswerte je Server: Der Zuschnitt prüft Parameternamen, keine Werte (Beispiel:
  `get_collection_overview` `include=compendium` heißt dort `collectionText`).
- Vergleich der Werkzeugbeschreibungen mit Vorschlägen an den MCP-Entwickler: im Staging-Baum
  `docs/mcp-werkzeugbeschreibungen-vorschlaege-2026-12-09.md`.
