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

## Nachtrag 10.12.: Werkzeugverwaltung im Studio und Lücken geschlossen

- **Abmelden widerruft auch beim neuen MCP:** antwortet `/auth/revoke` mit 400/415 auf den Bearer,
  fasst das Backend einmal mit JSON-Body `{"token": …}` nach.
- **Aufzählungswerte je Server:** `get_collection_overview` `include=compendium` heißt beim neuen
  Server `collectionText`; die Naht übersetzt hinaus (`mcp_vertrag.WERTE`).
- **Sicherheitsnetz der Filter:** setzt Fach, Stufe, Materialart nur, wenn der Server den Parameter
  an diesem Werkzeug führt; was das Modell selbst schickt, bleibt.
- **Abläufe:** Ein Ablauf, dessen Werkzeug-Schritte der Server nicht führt, wird nicht vorgeschlagen;
  ein Start (Knopf, Text) endet mit einem Hinweis statt mitten im Ablauf. Ohne bekannte Werkzeugliste
  gilt nichts als fehlend. Hinweis: Die Ablauf-Simulation im Studio zeigt dann die Voraussetzung
  `server` als nicht erfüllt — auch bei der Führung.
- **Studio, Seite „Werkzeuge“:**
  - Kasten „Angebundener MCP-Server“: Adresse, Kennung, Linie (erkannt oder fest), Zahl und Zeit der
    Werkzeugliste, Werkzeuge des Katalogs, die der Server nicht führt.
  - Knopf „Liste neu abrufen“ holt die Liste sofort und nennt den Unterschied (neu, weggefallen,
    Parameter); danach lädt die Tabelle neu.
  - Aufklapptext „Den MCP-Server austauschen — so geht es“ (Adresse in der Umgebung, Neustart,
    `MCP_CONTRACT` nur im Ausnahmefall, Anmeldung braucht `AUTH_PRIVATE_KEY`/`PUBLIC_BASE_URL` am MCP).
  - Neue Sperre „Server kennt die Parameter … nicht“; aktive Abläufe als eigene Gruppe mit ihren Lücken
    und „ohne KI-Auslöser“; Filter nach Text, Herkunft und „nur, was ein Zug nicht bekommt“.

### Review 10.12. (unabhängig, 1 MAJOR, 7 MINOR, 5 NIT — alle behoben)

- MAJOR: Das Studio bekam die rohe `MCP_SERVER_URL`; jetzt nur Herkunft und Pfad, ohne
  Zugangsdaten, Abfrage und Anker.
- Die Ablauf-Simulation im Studio prüft die Werkzeugliste des Live-Servers nicht mehr (sie stellt
  die Werkzeuge nach); die Lücke zeigt die Seite „Werkzeuge“.
- Ablauf-Zeilen nennen auch „nur mit Anmeldung“, „Lesen im Chat aus“ und unbekannte
  Voraussetzungen; Titel in der Sprache des Studios.
- Der Rückfall beim Abmelden greift nur bei 415, ein 400 bleibt eine Ablehnung.
- Sicherheitsnetz: Schnappschuss der Modell-Argumente vor dem Nachsetzen von `maxResults`;
  `argumente_fuer_server` nimmt `None`.
- „Liste neu abrufen“ gleicht den antwortenden Backend-Prozess ab; weitere Prozesse holen die
  Liste im Takt (Hilfetext sagt es). Kennung des Servers fällt mit dem verworfenen Stand.
- Barrierefreiheit: Live-Region des Filters immer vorhanden, keine doppelte Ansage im Server-Kasten.

## Noch offen (nächste Schnitte)

- Muster, die ein fehlendes Werkzeug fest nennen, blenden sich noch nicht selbst aus (Abläufe seit
  10.12. schon).
- Anmeldestand beim neuen MCP ohne `/auth/status`: Rückfall auf das Werkzeug `auth_status`
  (langsamer, ohne Ablaufdatum).
- Werkzeugbeschreibungen: Vorschläge an den MCP-Entwickler statt eigener Zusatztexte (T-1).
- Anmeldung am neuen Server (Phase O).
- Vor dem Schreiben über den neuen Server (erst mit Phase O möglich): Dort ersetzen
  `update_content` und `decide_suggestion` Fach, Stufe, Zielgruppe und Inhaltstyp; nur Schlagwörter
  werden ergänzt. Unser Text zu `wlo_decide_suggestion` („ergänzt“) passt dann nicht.
- Vergleich der Werkzeugbeschreibungen mit Vorschlägen an den MCP-Entwickler: im Staging-Baum
  `docs/mcp-werkzeugbeschreibungen-vorschlaege-2026-12-09.md`.
