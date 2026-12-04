# 2026-12-04 – Studio: MCP-Server hinzufügen (Verbinden statt „Server prüfen“)

Anlass: Ein weiterer MCP-Server (FMT-Methodendatenbank) zeigte nach dem Hinzufügen „0 Werkzeuge“. Dafür gab es zwei Gründe:

- Der Dialog fragte den Server nie ab.
- Der Chatbot bot von fremden Servern nur Werkzeuge mit `readOnlyHint` an. Die FMT-Werkzeuge tragen keins.

## Entscheid des Nutzers (04.12.)

- Ein Server wird über „Server hinzufügen“ eingetragen, nicht über ein eigenes Prüffeld.
- Nach dem Verbinden sind **alle** Werkzeuge vorausgewählt und einzeln abwählbar, unabhängig von `readOnlyHint`. Das ersetzt die Lesend-Pflicht aus Paket 11.
- `read_only` wird weiter gespeichert und als Merkmal gezeigt: „laut Server lesend“ oder „nicht als lesend gekennzeichnet“.

## Verhalten

**Neuer Server:**

1. „Server hinzufügen“ öffnet eine Zeile; der Fokus steht im Adressfeld.
2. „Verbinden“ füllt Name und Beschreibung aus `serverInfo` und `instructions` vor (gekürzt, nur leere Felder) und leitet die Kennung ab. Alles bleibt änderbar.
3. Die Werkzeugliste hat echte Häkchen, dazu „Alle an“ und „Alle aus“. Ist kein Werkzeug als lesend gekennzeichnet, steht ein deutlicher Hinweis da.
4. Werkzeuge, die die Laufzeit verwerfen würde (zu großes Schema, Namenskollision), stehen mit Grund ohne Häkchen da und werden nicht übernommen.
5. „Server speichern“ geht erst nach dem Verbinden. „Ohne Werkzeuge hinzufügen“ trägt den Server ausdrücklich ohne Werkzeuge ein.

**Bestehender Server:**

- „Werkzeuge neu laden“ markiert neue Werkzeuge (angehakt) und weggefallene. Bekannte behalten ihre Wahl.
- Weicht die Adresse vom gespeicherten Stand ab, muss vor dem Speichern neu verbunden werden. Zurücktippen auf die gespeicherte Adresse hebt die Sperre auf.
- Solange eine Zeile verbindet, sind Entfernen, Verwerfen, Hinzufügen und Speichern gesperrt.

**Zustand im Zeilenkopf:** „noch nicht verbunden“, „nicht erreichbar (…)“ oder „N Werkzeuge, davon M angeboten“. Das ersetzt „beim Laden nicht erreichbar“.

**WLO-Server:** unverändert, ohne Verbinden; sein Katalog steht fest im Code.

**Backend:**

- `POST /api/config/mcp-servers/discover` liefert zusätzlich `server: {name, description}` und je Werkzeug gegebenenfalls `verworfen`. `tools` behält seine Form.
- Neues Feld `werkzeugauswahl` am Server-Eintrag (Modell additiv).
- Aktive fremde Werkzeuge erscheinen in der Werkzeug-Übersicht.

## Folgen

- **Schreibende Werkzeuge fremder Server ruft der Chatbot ohne eigene Rückfrage auf.** Es gibt keine Abnahme wie bei WLO-Schreibwerkzeugen.
  - Ausnahme ist der Einbettungsmodus `read-only`: Dort werden nur Werkzeuge mit `read_only` angeboten und zugelassen.
  - Das gilt auch für **anonyme Widget-Nutzer**. Die Schreib-Sperren `schreiben_erlaubt` und `has_personal_auth` betreffen nur WLO-Werkzeuge; ein fremder Server bekommt ohnehin keinen Zugangsblock. Es schreibt also, wer den fremden Dienst ohne Anmeldung beschreibbar macht. **Nutzer-Entscheid 04.12. („Allen anbieten“):** Angebot unabhängig von Anmeldung und Schreibrecht, auch für anonyme Nutzer. Der Agentenweg bietet alle angehakten (nicht abgewählten, nicht verworfenen) fremden Werkzeuge an; der Musterweg bietet ein fremdes Werkzeug an, wenn das Muster es unter `tools` nennt (nennbar sind alle angehakten), und ruft nur fremde Werkzeuge, die dieser Zug anbietet. Bremsen: Abwahl im Studio, Einbettungsmodus `read-only` (beide Wege: nur lesende), Modus `curate` (beide Wege: keine fremden) und `/api/agent` mit `allow_curation=false` (nur lesende).
  - **Trockenlauf:** In der Probe der Studio-Vorschau und in automatisierten Läufen (Evaluation, Golden-Lauf im Backend und `evals/run_golden.py`, Lasttest) laufen nicht lesende fremde Werkzeuge nur trocken. Automatisiert heißt: Kopfzeile `X-Boerdi-Automatisch: 1`. Sie ist kein Geheimnis und wirkt bei jedem Zug, auch anonym — sie schränkt nur ein (nicht lesende fremde Werkzeuge trocken; WLO-Werkzeuge, Moderation, Protokoll und Abrechnung unverändert). Die Läufe senden sie an jede Adresse, auch an eine fremde Anlage (`EVAL_CHAT_URL`, etwa Staging); den Studio-Schlüssel weiter nur an die eigene Loopback-Anlage.
- Unverändert bleiben:
  - kein Zugangsblock an fremde Server;
  - Adressprüfung beim Aufruf;
  - gekürzte Antworten;
  - keine vorbereitete Schreibanfrage;
  - gerufen wird nur, was angeboten ist.
- **Fremdtext wird bereinigt:** Servername (≤80), Kurzbeschreibung (erster Satz, ≤200) und Werkzeugbeschreibungen (Studio ≤1024, Modell ≤900) verlieren Steuer-, Format- und Bidi-Zeichen. Der Studio-Abruf der Live-Beschreibungen prüft bei weiteren Servern vorher die Adresse.
- **`/api/agent` mit `allow_curation=false` bekommt nur lesende fremde Werkzeuge** (`read_only`), auch im Modus `full` (eigener Schalter `fremd_nur_lesend` in `build_agent_tools`, getrennt von `allow_curation`). Der Chat bietet dagegen allen an (Entscheid 04.12.; Agent: alle angehakten, Muster: die genannten); die Werkzeug-Übersicht zeigt nicht lesende fremde Werkzeuge deshalb ohne „braucht Anmeldung“, gesperrt nur im Modus `read-only`.
- **Grenzen je fremdem Server:** höchstens 64 Werkzeuge und 64 000 Zeichen Eingabeschema; was darüber liegt, wird verworfen (`zu_viele_werkzeuge`), im Studio wie zur Laufzeit.
- **Eingabeschema:** Bereinigt wird nur Prosa (`description`, `title`). `enum`, `const`, `default`, `pattern`, `required` und Feldnamen bleiben unverändert. Tragen sie Steuer-, Format- oder unsichtbare Zeichen, wird das Werkzeug verworfen (`schema_ungueltig`). Werkzeugnamen leer, nur aus Leerraum oder mit Leerraum am Rand → `name_ungueltig` (eine Regel für Studio und Laufzeit).
- **Fehlertexte fremder Server** werden wie Antworten gekürzt.
- **Kennungen mit demselben Modellpräfix** (etwa `a.b` und `a_b`, auch zweimal dieselbe) lehnt jeder Schreibweg der Server-Liste mit 422 ab; das Studio zeigt den Hinweis vorher und sperrt das Speichern. Modellnamen sind zur Laufzeit über alle Server eindeutig: ein späteres gleiches Paar (auch `a_`+`x` gegen `a`+`_x`) wird als `namenskollision` verworfen.
- **`GET /api/config/mcp-servers`** trägt je weiterem Server `werkzeuge_verworfen` (Name → Grund, Regel der Laufzeit; beim Speichern entfernt). Das Studio zählt diese nicht als angeboten und gibt ihnen keinen Schalter. Ein weiterer Eintrag mit der Adresse des WLO-Servers bekommt im Studio einen Hinweis und zählt nicht als angeboten.
- **Alt-Einträge:** Einträge ohne `werkzeugauswahl` (aus dem alten Studio) behalten den alten Filter: Der Chatbot bietet nur die lesenden Werkzeuge an. Das Studio zeigt den Hinweis „Werkzeugauswahl aus altem Stand“. Daten werden nicht umgeschrieben. Beim Neuladen sind die bisher nicht angebotenen angehakt und als „jetzt angeboten“ markiert.

## Deploy

- Backend und Studio zusammen ausrollen; keine Migration.
- Danach bestehende weitere Server einmal mit „Werkzeuge neu laden“ verbinden und speichern.
