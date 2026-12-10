# Generische MCP-Anbindung: Hauptserver austauschbar (Phase G, erster Schnitt)

Stand 2026-12-09. Branch `generische-mcp-anbindung`. Gehört zum Plan
„Anmeldung über OAuth des Repositorys“ (Phase G, §12) im Staging-Baum.

## Ziel

Der Chatbot arbeitet mit dem heutigen WLO-MCP (1.8, `serverInfo.name = wlo-mcp`) und mit dem
neuen `edu-sharing-mcp` (2.0, Linie `core`), ohne Codeänderung beim Wechsel: Adresse umstellen,
fertig. Was der neue Server nicht kann, bietet der Chatbot nicht an, statt im Zug zu scheitern.

## Befund (geprüft am lokalen Server `4458722`, Profil `wlo`, Staging-Repository)

- 68 Werkzeugnamen stehen an 65 Dateien im Code, dazu in 34 Seed-Dateien (Muster, Abläufe).
- Der neue Server baut auf 1.6.1 auf: **Parameter und Textausgabe sind fast gleich.** Abweichend
  nur `excludeNodeIds` (fehlt an `search_within_collection`), `task` (`get_skill_registry`),
  `addToCollectionId` (`create_content`). Unbekannte Parameter verwirft der Server still.
- Unterschiede sind vor allem **Namen** (`search_wlo_all` → `search_all`, `wlo_*` → ohne Vorsatz,
  vier neue Begriffe) und **fehlende Werkzeuge** (Stapel, Baum, Umhängen, Ordnen, Vorschläge an
  Sammlungen, Volltext anhängen, eigene löschen, Upload-Stapel, `get_url_text`).
- Für Zusatz-Server gibt es schon einen voll generischen Weg (`domain/fremdwerkzeug`).

## Ansatz: Übersetzen an einer Naht statt Umschreiben von 65 Dateien

Die heutigen (1.8-)Namen bleiben die **internen Schlüssel** des Chatbots. Eine Tabelle je
Server-Linie übersetzt an genau zwei Stellen:

1. **Hinaus:** `transport.call_tool` — nur für den Hauptserver. Ein Werkzeug, das die Linie nicht
   hat, geht nicht hinaus (Ablehnung der Art `tool`: nichts ausgeführt).
2. **Herein:** `faehigkeiten.uebernehmen` — die Werkzeugliste des Servers wird in interne Namen
   übersetzt. Damit wirken alle bestehenden Wachen (`kennt_werkzeug`, `angebot.gefuehrt`,
   Ablage, Upload-Orte, Kestra-Starter) ohne Änderung auch für den neuen Server.

Dazu:

3. **Linie erkennen:** aus `serverInfo.name` beim Abruf der Werkzeugliste (`edu-sharing-mcp` →
   `core`, sonst `wlo-1.8`); übersteuerbar mit `MCP_CONTRACT` (`auto` | `wlo-1.8` | `core`).
4. **Nur anbieten, was der Server führt:** Katalog-Werkzeuge, die der Server nicht nennt, bekommt
   das Modell nicht (Agent und Muster), sobald die Liste bekannt ist.
5. **Namen im Antworttext** des Hauptservers zurück in interne Namen (sonst nennt der Server dem
   Modell Werkzeuge, die es unter diesem Namen nicht hat).

Bewusst noch nicht (nächste Schnitte, siehe Plan §12): Katalog-Texte aus `tools/list` statt
handgepflegt (G-3/G-9-Messung), Karten nach Antwortform für neue Werkzeuge, Studio-Anzeige der
Linie (G-7), Muster und Abläufe melden ihre Werkzeuge (G-5 vollständig), Anmeldung (Phase O).

## Schritte

| # | Inhalt | Prüfung |
|---|---|---|
| S1 | `domain/mcp_vertrag.py`: Linien, Tabelle, Übersetzen hin/zurück, Linie aus `serverInfo` | Unit-Tests, u. a. jede Katalog-Werkzeug hat je Linie einen Namen oder steht als fehlend |
| S2 | Einstellung `MCP_CONTRACT`; `faehigkeiten` merkt die erkannte Linie, übersetzt herein | Unit-Tests |
| S3 | `transport.call_tool` übersetzt hinaus (nur Hauptserver), fehlendes Werkzeug → Ablehnung; Antworttext zurück | Unit-Tests mit Attrappen-Sitzung |
| S4 | Angebot an Agent und Muster nur, was der Server führt | Unit-Tests |
| S4b | Parameter, die der Server an einem Werkzeug nicht nennt, nicht anbieten (Profile, ältere Stände) | Unit-Tests; Wächter: beim alten Server fällt nichts weg |
| S5 | Probe gegen den lokalen `edu-sharing-mcp` (nur lesend, Gast): Suche, Karten, Sammlung, Skill, Anmeldestatus | Protokoll in der Änderungsnotiz |
| S6 | Abmelden: bei 400/415 auf `/auth/revoke` einmal mit JSON-Body `{"token": …}` nachfassen | Unit-Tests |
| S7 | Aufzählungswerte je Linie übersetzen (`mcp_vertrag.WERTE`); Sicherheitsnetz in `tool_loop` setzt nur Parameter, die der Server kennt | Unit-Tests |
| S8 | Abläufe mit Werkzeug-Schritten, die der Server nicht führt: nicht vorschlagen, Start mit Hinweis ablehnen (`ablauf/server_luecken.py`, `ausloeser.fehlt()` = `server`) | Unit-Tests |
| S9 | Studio-Werkzeugverwaltung: Server-Kasten (Adresse, Linie, Stand, fehlende Katalog-Werkzeuge), „Liste neu abrufen“ mit Unterschied (`POST /api/agent-center/tools/refresh`), Sperre `server_params`, Abläufe als Zeilen, Filter, Anleitung zum Austausch | Backend- und Studio-Tests |
| S10 | Hauptserver im Studio (Nutzer 10.12.): Adresse und Linie im Eintrag `wlo-mcp` unter „Wissen → MCP-Server“ pflegbar; leer = Vorgabe aus `MCP_SERVER_URL`/`MCP_CONTRACT`. Eine Stelle (`config_loader/mcp.hauptserver_adresse`/`hauptserver_vertrag`) für alle Leser (Transport, Widget-Anmeldeadresse, Studio-CSP je Antwort). Eingetragene Adresse: https, öffentlich, ohne Zugangsdaten; geprüft beim Speichern und vor dem Aufruf, die Vorgabe aus der Umgebung darf intern sein | Unit-Tests |
| S11 | Wechsel ohne Neustart: der Werkzeugstand gilt nur für die Adresse, an der er geholt wurde (anderer Prozess, andere Adresse → unbekannt, nächster Takt holt neu); der speichernde Prozess holt sofort neu | Unit-Tests |
| S12 | Studio: Server-Kasten (Stand, Neuabruf, Anleitung) im Eintrag des Hauptservers unter „Wissen“; Adresse und Linie dort bearbeitbar, Rechte des Hauptservers erklärt (Zugangsblock, übernommene Repository-Sitzung mit IP-Adresse, Dienst-Token, Client-Schlüssel, Trace-Kennung, Anmeldeadresse des Widgets; nur `https`, intern nur über die Vorgabe der Umgebung, Prüfung auch beim Aufruf); Seite „Werkzeuge“ verweist dorthin, Filter nach Server (`?server=`), Werkzeug-Verweis je Server-Eintrag; Stand lädt erst beim Aufklappen (`GET /api/agent-center/mcp-status`) | Studio-Tests |
| S13 | Offen (TODO, Nutzer 10.12.): Freigabeliste erlaubter Hauptserver-Adressen in der Umgebung; Rolle „Hauptserver“ einem anderen Eintrag zuweisen statt Adresse tauschen | — |
| S14 | Konzept (Nutzer 10.12., nicht freigegeben): Grenzen der generischen Anbindung, Kacheln aus dem Antwortschema, Rollen statt Namen, Hauptserver auf edu-sharing-Familie begrenzen — `docs/plans/2026-12-10-mcp-generisch-rollen-und-kacheln.md` | — |
