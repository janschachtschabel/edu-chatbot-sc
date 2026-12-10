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

## Nachtrag 10.12. (2): Hauptserver im Studio statt nur in der Umgebung

Auf Wunsch des Nutzers: Der MCP-Server stand in der Umgebung, zugleich als Eintrag unter „Wissen“.
Jetzt pflegt man ihn an einer Stelle, im Studio.

- **Adresse und Server-Linie** des Hauptservers (`wlo-mcp`) stehen im Eintrag unter
  „Wissen → MCP-Server“.
  - Leeres Feld = Vorgabe aus `MCP_SERVER_URL`/`MCP_CONTRACT`. Gespeichert wird nur eine
    abweichende Adresse.
  - Alle Leser fragen eine Stelle (`config_loader/mcp.hauptserver_adresse`/`hauptserver_vertrag`):
    Transport, Fähigkeiten, Widget-Anmeldeadresse, Studio-CSP (jetzt je Antwort gebildet),
    Werkzeugübersicht.
- **Prüfung beim Speichern** (Registry-PUT und allgemeiner Bereichs-Editor): Eine eingetragene
  Adresse muss öffentlich sein (400), nur die Vorgabe der Umgebung darf intern zeigen. Eine
  unbekannte Linie ergibt 422.
- **Wechsel ohne Neustart:**
  - Der Werkzeugstand gilt nur für die Adresse, an der er geholt wurde. Ein anderer Prozess
    verwirft ihn beim nächsten Zugriff und holt im Takt neu.
  - Der speichernde Prozess holt sofort neu.
- **Studio:**
  - Im Eintrag des Hauptservers: Linie (Auswahl), Rechte-Hinweis und ein Verweis auf seine
    Werkzeuge. Stand und Neuabruf laden erst beim Aufklappen (`GET /api/agent-center/mcp-status`).
  - Die Seite „Werkzeuge“ verweist dorthin statt des Kastens. Sie filtert nach Server
    (`?server=`); jeder Server-Eintrag verweist mit Filter auf sie.
- **Bewusst offen (TODO S13):** eine Freigabeliste erlaubter Hauptserver-Adressen in der Umgebung.
  Bis dahin kann jede Person mit Studio-Zugang den Hauptserver auf eine andere öffentliche
  Adresse lenken – und damit die Anmeldungen der Personen dorthin. Der Nutzer hat das zum Testen
  so entschieden.

### Review 10.12. (2) (unabhängig, 2 MAJOR, 7 MINOR, 4 NIT)

- **Linie:** Die Auswahl zeigte eine gespeicherte Linie nicht an; jetzt ist sie vorausgewählt.
  Leer heißt „Vorgabe aus MCP_CONTRACT (…)“, „automatisch erkennen“ ist eigens wählbar.
- **Rohe Schreibwege** (Bereichs-Editor, Textdatei, Wiederherstellen, Import): Eine
  Hauptserver-Adresse gleich der Vorgabe wird dort abgewiesen. Sonst gewänne sie still, wenn
  `MCP_SERVER_URL` wechselt. Adressen mit Zugangsdaten werden abgewiesen.
- **Fähigkeiten:**
  - Der Stand hängt an Adresse *und* Linie.
  - Ein Abruf, der vor einem Wechsel begann, wird verworfen.
- **Speichern ohne Hauptserver** behält seine Studio-Adresse.
- **Studio:**
  - Die Adressregel ist mit dem Feld verbunden (`aria-describedby`).
  - Der Stand lädt nach dem Speichern neu.
  - „Alle Server zeigen“ entfernt `?server=`.
- **Rechte-Text:** Er nennt jetzt alles, was der Hauptserver bekommt: Zugangsblock, übernommene
  Repository-Sitzung, Dienst-Token, Client-Schlüssel und die Anmeldeadresse des Widgets. Der alte
  Satz „müssen sich neu anmelden“ stimmte nicht.
- **Sicherheit (MAJOR, Entscheid beim Nutzer):** Eine im Studio gesetzte Adresse bekommt all das.
  Der Reviewer empfiehlt vor dem Produktiv-Deploy eines von beiden:
  - S13 (Freigabeliste);
  - eine Übergangsstufe: an eine nicht aus der Umgebung stammende Adresse keine Sitzung, kein
    Dienst-Token und kein Client-Schlüssel.

### Review 10.12. (3) (zweites, unabhängiges Review: 2 MAJOR, 6 MINOR, 6 NIT)

- **Prüfung beim Aufruf:** Eine Studio-Adresse wird vor jeder Sitzung und vor dem Sitzungstausch
  erneut geprüft (bestanden gilt eine Minute). Ihr Name kann seit dem Speichern intern auflösen.
- **Nur `https`:** Zugangsblöcke, Sitzungen und Dienst-Token gingen sonst im Klartext übers Netz.
- **Umleitungen:** Hier ist keine Änderung nötig. Das MCP-SDK folgt nur Umleitungen auf derselben
  Herkunft (`mcp.shared._httpx_utils.stream_within_origin`); geprüft am installierten SDK.
- **Speichern:**
  - Ein PUT ohne Hauptserver gilt nicht als Wechsel.
  - Nach einem Wechsel wartet das Speichern höchstens 8 s auf die neue Werkzeugliste, damit das
    Studio gleich den neuen Stand zeigt.
- **Fähigkeiten:** `alter()` prüft die Quelle wie die übrigen Leser.
- **Rechte-Text und Betriebsdoku:** Sie nennen jetzt auch die IP-Adresse der Person beim
  Sitzungstausch und die Trace-Kennung.
- **Betriebsdoku:** Sie beschreibt die Deploy-Prüfung auf eine alte `url` am Eintrag `wlo-mcp`.
- **Bewusst nicht geändert:**
  - Import und Wiederherstellen weisen eine Adresse gleich der Vorgabe weiter ab, statt sie still
    zu entfernen. Die Meldung sagt, was zu tun ist.
  - Kein Anker auf den Abschnitt „MCP-Server“.
  - Die CSP-Warnung wird nicht gedrosselt.

### Review 10.12. (4) (drittes Review: kein MAJOR, 3 MINOR, 3 NIT)

- **Altbestand:** Eine gespeicherte Hauptserver-Adresse ohne `https` oder mit Zugangsdaten gilt
  nicht. Es wirkt die Vorgabe, mit einer Warnung im Log.
- **Wechsel in einem anderen Prozess** (oder über einen rohen Schreibweg): Wer den Stand
  verwirft, holt sofort einmal im Hintergrund neu, statt bis zum nächsten Takt mit der alten
  Linie zu rufen.
- **Prüfung beim Aufruf:** Sie gilt für MCP-Sitzungen und den Sitzungstausch. Die Doku ist darauf
  eingegrenzt. `/auth/status`, Upload und `/ready` rufen ohne erneute DNS-Prüfung, aber nur über
  https mit Zertifikatsprüfung.
- **Rechte-Text:** Er nennt auch, was Personen suchen und ablegen.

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

## Durchtest 10.12. (Werkzeuge über die generische Anbindung)

Lokal, Wegwerf-DB, jedes lesende Katalog-Werkzeug über den Weg des Chatbots (`call_mcp_tool_status`,
also mit Namens- und Argument-Übersetzung), gegen beide Server-Linien:

- **Pre-Staging-MCP** (`edu-sharing-mcp`, Linie `core`, 45 Werkzeuge) und **alter WLO-MCP**
  (`wlo-mcp`, Linie `wlo-1.8`, 68 Werkzeuge): Namen werden richtig übersetzt
  (`search_wlo_all` → `search_all`, `get_subject_portals` → `list_top_collections` …), kein
  Aufruf scheitert an unserer Seite. Werkzeuge ohne Repository-Zugriff antworten
  (`lookup_vocabulary`, `auth_status`, `get_wikipedia_summary`); `get_url_text` führt der
  `core`-Server nicht, der Chatbot bietet es dort nicht an.
- Alle Inhaltsabrufe scheiterten am MCP selbst mit `fetch failed`: Die Repositorien
  `repository.pre-staging.openeduhub.net` und `repository.staging.openeduhub.net` lieferten
  am 10.12. ab ~15:00 UTC das Ersatz-Zertifikat `TRAEFIK DEFAULT CERT` (Betrieb openeduhub).
- Wechsel im Studio: Adresse des Hauptservers auf den alten WLO-MCP gesetzt → Linie
  `wlo-1.8`, 68 Werkzeuge, Chat-Zug ruft den neuen Server; Feld geleert → zurück zur Vorgabe,
  Linie `core`, 45 Werkzeuge.
- Behoben: Die Kopfzeile des Hauptservers zählte die hinterlegte Werkzeugliste statt der
  live gemeldeten (zeigte nach dem Wechsel 68 statt 45).
- Nachgetragen in `docs/api/bewusste-vertragszusaetze.md`: `GET /api/agent-center/mcp-status`
  und `POST /api/agent-center/tools/refresh`.

### Nachtrag: Linie vor dem ersten Handschlag, Vokabular beim Einbinden

- **Ursache:** Solange der Handschlag die Linie noch nicht erkannt hatte, galt `wlo-1.8`. Jeder
  Aufruf in dieser Zeit (das Vokabular beim Start, der erste Zug nach einem Wechsel) ging mit
  den alten Namen an einen `core`-Server und scheiterte.
- **Korrektur:** `transport.call_tool` fragt bei Linie „auto“ und noch unbekannter Linie erst
  den Server (`faehigkeiten.linie_bestimmt`): ein gemeinsamer Abruf für alle gleichzeitigen
  Aufrufe, höchstens 8 s Wartezeit; antwortet der Server nicht, gilt `wlo-1.8`, und erst nach
  30 s fragt wieder einer.
- **Vokabular (Nutzer 10.12.: „beim mcp einbinden einmal prüfen, falls es eines gibt — sonst
  kommt live über den mcp“):** Beim Start und nach einem Wechsel im Studio prüft der Chatbot
  einmal, ob der Hauptserver ein Vokabular führt (`arg_resolvers.vokabular_einbinden`). Führt
  er eines, wird es vorgeladen; sonst gehen Fach, Stufe, Zielgruppe und Ressourcentyp als
  Begriff unverändert an den MCP, der sie selbst auflöst. Der Vokabular-Speicher gehört jetzt
  zu Adresse und Linie des Hauptservers; wechselt einer davon (auch in einem anderen Prozess),
  werden die URIs des alten Servers samt LLM-Zuordnungen verworfen.

### Nachtrag: Hauptserver verständlicher (Nutzer 10.12.)

- In der Liste trägt der Eintrag `wlo-mcp` das Abzeichen **„Hauptserver“** und steht immer oben;
  aufgeklappt sagt ein Satz seine Rolle („Über diesen Server sucht der Chatbot in
  WirLernenOnline. Weitere Server ergänzen ihn.“).
- „Server-Linie“ heißt jetzt **„Art des MCP-Servers“**. Sichtbar ist nur, was gilt
  („edu-sharing-mcp (neuerer Server) – automatisch erkannt“ bzw. „– fest eingestellt“, aus
  `GET /api/agent-center/mcp-status`, ohne Abfrage beim Server). Die Auswahl steht unter
  „Erweitert“ und hat drei Optionen: „Automatisch erkennen (empfohlen)“, „WLO-MCP (älterer
  Server, Version 1.8)“, „edu-sharing-mcp (neuerer Server)“. Gibt der Betrieb eine Art fest
  vor (`MCP_CONTRACT`), heißt die erste „Vorgabe des Betriebs: …“, und „Automatisch erkennen“
  steht eigens daneben. Fest eingestellt → „Erweitert“ steht offen.
- Am gesperrten „Entfernen“: „Der Hauptserver lässt sich nicht entfernen, nur austauschen …“
  mit dem Knopf „Zur Adresse“, der ins Adressfeld springt.
- Nur Studio; Backend unverändert.

### Nachtrag: Review und Auswertung im Chat (10.12.)

Geprüft wurde mit direkten Abrufen gegen beide Server, Kantenfällen beim Umschalten über die
Studio-Schnittstelle, 42 Chat-Zügen (gpt-6-luna, Agent und Muster) und einem unabhängigen
Code-Review. Behoben:

- **Anmeldung überdauert den Wechsel (MAJOR):** Der Speicher „Person bestätigt“ hing nur am
  Fingerabdruck des Blocks. Nach einem Wechsel galt eine Person bis zu 5 Minuten (mit
  Gnadenfrist bis `AUTH_GRACE_S`) weiter als angemeldet, ohne dass der neue Server gefragt
  wurde. Jetzt gehört der Speicher samt 429-Pausen zur Adresse des Hauptservers. Jeder Prozess
  vergleicht beim Lesen und leert bei einem Wechsel, und eine Antwort, die während eines
  Wechsels eintrifft, wird nicht gemerkt (`services/mcp/anmeldung.py`).
- **Falsch festgelegte Art:** Mit dem edu-sharing-mcp und fest „WLO-MCP 1.8“ bekam das Modell
  kein Werkzeug. Es antwortete „Ich suche …“, ohne zu suchen. `GET /api/agent-center/mcp-status`
  nennt jetzt zusätzlich `detected_line` (die am Handschlag erkannte Art, auch bei fester
  Einstellung). Das Studio warnt im Eintrag des Hauptservers sichtbar und nennt den Ausweg
  („Automatisch erkennen“). Das Backend schreibt den Widerspruch gedrosselt ins Log.
- **Neuer Hauptserver ungeprüft gespeichert:** `PUT /api/config/mcp-servers` prüft eine neue
  Studio-Adresse vor dem Speichern mit einem Handschlag (höchstens 10 s). Abgelehnt mit 400
  wird, wenn dort kein MCP-Server antwortet oder wenn er nicht zur edu-sharing-Familie gehört
  (Name `wlo-mcp`/`edu-sharing-mcp` oder Werkzeuge einer bekannten Linie,
  `mcp_vertrag.zur_familie`). Das ist der erste Teil von Vorschlag C aus
  `docs/plans/2026-12-10-mcp-generisch-rollen-und-kacheln.md`. Die Vorgabe aus der Umgebung
  und eine unveränderte Adresse brauchen keinen Handschlag. Der Zugangsblock der Anlage geht
  dabei nicht mit.
  **Bewusst nicht:** Der rohe Schreibweg (Schema-Formular, Rohtext, Wiederherstellen) prüft
  weiter nur Form und Adresse. Ein Wiederherstellen soll nicht an einem gerade schlafenden
  Server scheitern; einen Widerspruch zeigt die Warnung oben.
- **Wechsel, während der alte Server hängt:** Ein noch laufender Handschlag beim alten Server
  zählt nicht mehr als „läuft schon“. Auch die 30-s-Sperre nach einem vergeblichen Handschlag
  gilt nur für ihren Server. Eine wegen des Wechsels verworfene Liste zählt nicht als
  Fehlversuch.
- **Vokabular-Rennen:** Eine Vokabular- oder LLM-Zuordnung, die vor dem Wechsel begann, wird
  nach ihm nicht mehr abgelegt.
- **Werkzeugbeschreibungen vor dem ersten Handschlag:** Sie warten jetzt auf die Linie. Vorher
  galten beim edu-sharing-mcp im Studio alle umbenannten Werkzeuge kurz als „fehlt am Server“.
- **Betriebsadresse im Studio:** `MCP_SERVER_URL` kann Zugangsdaten oder einen Token tragen.
  `GET /api/config/mcp-servers` liefert die Vorgabe jetzt nur bereinigt (Herkunft und Pfad).
  Gilt sie, bleibt das Adressfeld leer und zeigt sie als Platzhalter („leer = Vorgabe“); so
  speichert das Studio sie auch nicht als eigene Adresse zurück. Die Laufzeit nutzt
  unverändert die echte Adresse.
- **Kleinigkeiten:**
  - Werkzeugnamen in Adressen und Pfaden (`/search_all`, `werkzeug=search_all`) werden nicht
    mehr zurückübersetzt.
  - Der Neuabruf im Studio zeigt bei einem Fehler die Meldung des Servers statt der rohen
    Ausnahme.
  - Ein Docstring nannte noch nur `MCP_SERVER_URL`.

**Zweites unabhängiges Review (0 CRITICAL, 0 MAJOR, 6 MINOR) — behoben:**

- Die Bestätigung im Zug gehört jetzt auch zur Adresse des Hauptservers. Wechselt er mitten in
  einer Agent-Schleife, gilt die Person beim neuen Server nicht mehr als angemeldet.
- Ein untauglicher Altbestand im Adressfeld (http, Zugangsdaten) gilt als „Vorgabe“
  (`url_source: env`). So geht auch dann nur die bereinigte Vorgabe ins Studio.
- Studio: Die Seite „Werkzeuge“ und der Zeilenkopf nennen bei leerem Adressfeld die Vorgabe.
- Werkzeugnamen werden in Prosa wieder auch neben `/`, `=` und `-` übersetzt. Ausgenommen sind
  nur ganze Adressen (alles mit `://`).
- Die Prüfung des Medientyps in jedem Zug liest das Vokabular erst, nachdem sie den
  Hauptserver verglichen hat.
- `/auth/status` und `/auth/revoke` prüfen eine Studio-Adresse vor dem Senden des Blocks
  erneut (DNS), wie jeder Werkzeugaufruf. Der Sitzungstausch tat das schon; der Befund dazu
  traf nicht zu.

**Kein Fehler im Chatbot:** Der edu-sharing-mcp auf Pre-Staging fand in den Stichproben keine
Themenseiten, der WLO-MCP schon. Das Werkzeug antwortet fehlerfrei mit 0 Treffern;
vermutlich zeigen beide Server auf verschiedene Repositorys.

**Schon vorher vorhanden, unabhängig vom Umschalten:** eingetragen in
`docs/offene-befunde-und-todo.md` §1 („Chat-Auswertung 10.12.“).
