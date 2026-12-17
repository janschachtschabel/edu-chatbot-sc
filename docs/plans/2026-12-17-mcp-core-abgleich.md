# MCP-core-Abgleich: Zuordnung per Regel, Fehlercodes der Linie, neue Werkzeuge generisch

Stand 17.12.2026, Branch `mcp-core-abgleich` (von main `331a02a2`). Auftrag: der edu-sharing-MCP
(Linie `core`, Fork `edu-sharing-mcp` @ `b360678` = GitLab core `fb77f3c`) hat neue Werkzeuge; die
Anbindung soll sie ohne Namensliste nutzen und künftige Werkzeuge (QA-Paare u. a.) generisch
aufnehmen. Vorarbeiten: `2026-12-09-generische-mcp-anbindung.md`, Konzept
`2026-12-10-mcp-generisch-rollen-und-kacheln.md` (nicht freigegeben).

## Befunde (am Quelltext geprüft)

| # | Schwere | Befund |
|---|---|---|
| 1 | MAJOR | `mcp_vertrag.UMBENANNT[CORE]` ist eine Liste: die zehn neuen core-Werkzeuge (Stapel, Baum, Volltexte, eigene löschen, Mehrfachsuche) sind nicht zugeordnet und bleiben ungenutzt; `FEHLT[CORE]` hält sie fälschlich für fehlend. |
| 2 | MAJOR | core meldet `confirm_invalid` + `reason` (`expired`/`mismatch`/`unknown`), wir kennen nur `confirm_expired/_mismatch/_unknown` → abgelaufene Freigabe wird nicht neu vorgelegt. Dazu (beim Prüfen gefunden): core `auth_required` statt `login_required`. |
| 3 | MINOR | `write_unverified` (core: geschrieben, Rücklesen widerspricht) mit `outcomeOpen:false` wird zu „abgelehnt, nichts geändert“. |
| 4 | MINOR | Wächter `test_mcp_vertrag` übersetzt `wlo_*` nicht → schlägt nie an; Fixture auf `4458722`. |
| 5 | MINOR | `text_intern` übersetzt nur gelistete Namen (erledigt sich mit 1). |
| 6 | NIT | `compendiumPossible` (nur Repository 12.0) wird nicht ausgewertet — nur dokumentiert. |

## Entscheide

- **E1 Regel statt Liste.** core-Name = interner Name ohne `wlo_`-Vorsatz bzw. ohne `_wlo`
  (`wlo_X`→`X`, `search_wlo_X`→`search_X`, `count_wlo_…`, `lookup_wlo_…`, `get_wlo_…`). Gelistet
  (`ABWEICHEND`) nur echte Umbenennungen: `get_compendium_text`, `wlo_update_compendium`,
  `get_subject_portals`. Rückweg aus der Menge der internen Namen (Katalog + bedingte Werkzeuge,
  `services/mcp/katalog_namen`, zur Laufzeit geladen); unbekannte Servernamen bleiben, wie sie sind.
- **E2 Vorhanden ist, was `tools/list` nennt.** `FEHLT` entfällt. Der Transport sendet bei einer
  anderen Linie als `wlo-1.8` nichts, was die bekannte Werkzeugliste nicht nennt (wie bisher bei
  `FEHLT`, jetzt ohne Liste). Die erwartete Lücke steht nur noch im Testwächter.
- **E3 Fehlercodes an der Naht übersetzen** (`mcp_vertrag.FEHLERCODES`, im Transport auf
  `error.structured.error.code`): `confirm_invalid`+`expired`→`confirm_expired`,
  `+mismatch`→`confirm_mismatch`, `auth_required`→`login_required`. `confirm_invalid`+`unknown`
  (Schlüssel schon benutzt) bleibt `confirm_invalid` → **nicht** neu vorlegen, Grund zeigen.
  So wirken alle Leser (`write_approval`, `mcp_vorschau`, Ablauf-Freigaben, Client) unverändert.
- **E4** `write_unverified` gilt immer als offener Ausgang (wie `unverified`), egal welches
  `outcomeOpen` mitkommt.
- **E5 Plan-Form bleibt namensbasiert.** core `delete_own_content` ist einstufig (kein
  `continuationToken`); als Plan behandelt heißt nur: eingelöst nur im Vorlauf, keine automatische
  Wiederholung — die vorsichtigere Seite. `plan_fortsetzen.merke` vergisst ohne `complete:false`,
  `gliederung_loeschen.geloeschte` liest `items` (core liefert sie). Kein Schema-Schalter nötig;
  Test hält es fest.
- **E6** `compendiumPossible`: nicht ausgewertet (nur 12.0), in offene Befunde.
- **E7 `agent_tools` + `has_auth_token`: kein Loch.** Chat übergibt `schreiben_erlaubt()`
  (persönliche Anmeldung bzw. ausdrücklich erlaubtes Gastkonto); `/api/agent` bleibt ohne Person
  bei `propose` (`enforce_write_mode`) — und jedes Schreibwerkzeug beider Linien ist zweistufig
  (`confirmToken`, am Fixture geprüft: 22/22 bei core). Ohne Schlüssel entsteht nur die Vorschau.
  Für unbekannte Schreibwerkzeuge (Teil B) gilt das nicht → dort `has_personal_auth()` Pflicht.
- **E8 Teil B** zuerst nur geplant; am 17.12. auf Branch `mcp-unbekannte-werkzeuge` (auf diesem
  Branch aufbauend) umgesetzt — siehe unten. A + 2–4 sind ohne B vollständig wirksam.

## Schritte (A + Befunde 2–4)

| # | Inhalt | Prüfung |
|---|---|---|
| A1 | Fixture `mcp_core` auf `b360678`; Wächter scharf (Katalog ↔ Server in beide Richtungen) | Test rot, dann grün |
| A2 | `mcp_vertrag`: Regel + `ABWEICHEND`, Rückweg aus `katalog_namen`, `FEHLT` weg, `erkennen`/`zur_familie`/`text_intern` darauf | `test_mcp_vertrag`, `test_mcp_linie` |
| A3 | Transport: Kurzschluss über die Werkzeugliste statt `FEHLT` | `test_mcp_linie` |
| A4 | `FEHLERCODES[CORE]` + Übersetzung im Transport (E3) | neue Tests, `write_approval` neu vorlegen |
| A5 | `write_unverified` → offener Ausgang (E4) | Client-Test |
| A6 | Messung am lokalen core (`b360678`): je Stapel-Werkzeug nur Vorschau/Plan; Drahtform als Fixture | Fixture + Test |

## Review 17.12. (unabhängig) — behoben

| # | Befund | Behebung |
|---|---|---|
| R1 | MINOR: `fuer_server` wandte die Regel auf jeden Namen an (`add_wlo_to_collection` → `add_to_collection`) | Regel nur für bekannte interne Namen, sonst roh; `eigene_loeschung` sperrt auch `delete_own_content` |
| R2 | MINOR: Ablage-Werkzeuge (`wlo_prepare_file_batch` …) ohne Rückweg | `katalog_namen.rueckweg_namen` (ohne Studio-Schalter) |
| R3 | MINOR: `rejected`+Grund und `nothing_to_do` des core unübersetzt | Volltext-Gründe → Code wie wlo-1.8; `nothing_to_do` → `no_change` |
| R4 | MINOR: `confirm_invalid`/`unknown` ohne Grund vor der Person | eigener Satz `write.grund.confirmUsed` (de/en), weiter nicht neu vorgelegt |

NITs (nicht behoben, nur festgehalten): `write_unverified` mit `reason: dropped` (Repository hat
verworfen) gilt wie jedes `write_unverified` als offen — strenger als nötig, aber sicher;
`_zurueck`/`_wort`/`_familie` sind per `@cache` je Prozess eingefroren (neuer Katalogname erst nach
Neustart, in Tests ggf. `cache_clear`); `_familie` wächst mit jeder umbenannten Regel-Zuordnung (für
`zur_familie` unschädlich, solange kein fremder Server diese Namen führt).

## Teil B — unbekannte Werkzeuge des Hauptservers (umgesetzt 17.12., Branch `mcp-unbekannte-werkzeuge`)

Ziel: ein Werkzeug, das der core führt und der Katalog nicht kennt (künftige Fähigkeiten), ohne
Code-Änderung nutzen — sicher. Vorlage: fremde Server (`domain/fremdwerkzeug`). Regeln in
`domain/unbekanntes_werkzeug.py`, Laufzeit in `services/mcp/unbekannte_werkzeuge.py`, Aufruf in
`services/mcp/client._unbekannter_aufruf`.

| # | Umgesetzt | Entscheid (Begründung) |
|---|---|---|
| B1 | `faehigkeiten.angaben()`: je Werkzeug Servername, interner Name, Beschreibung (gekürzt auf `BESCHREIBUNG_HOECHSTENS`), `input_schema`, `annotations` (nur Wahrheitswerte); `transport.discover_server` liefert `annotations` mit | Schema-Prüfung und -Grenzen beim Anbieten über `fremdwerkzeug._durchsicht` (dieselbe Regel wie fremde Server) |
| B2 | Lesende (`readOnlyHint: true`, nicht `destructiveHint: true`) als `wlo-mcp__<name>` im Agent-Angebot; im Musterweg nur, wenn ein Muster sie nennt | **EB-1 Namensraum statt rohem Namen:** kollisionsfrei per Bau, und jede Regel am Trenner gilt mit (Fremdtext-Rahmen, `read-only` nur lesende, `curate` keine, Trockenlauf, Datenschutz-Sperre). Ab Werk an, abwählbar über `werkzeuge_aus` (Servername) |
| B3 | Budget 8 Werkzeuge / 12 000 Zeichen Definition (≈ 3k Tokens), gezählt nach den Schaltern in Serverreihenfolge; darüber `over_budget` im Studio | **EB-2:** jede Definition reist in jedem Modellaufruf mit; 8 mittelgroße ≈ ein Sechstel des Katalogs. Nach den Schaltern gezählt, damit Abwählen Platz macht (anders als bei fremden Servern, wo Grenzen vor der Abwahl greifen) |
| B4 | Schreibende (alles ohne ausdrückliches `readOnlyHint: true`): Studio-Schalter `werkzeuge_an` am Hauptserver, ab Werk leer; im Angebot nur mit `allow_curation`, persönlicher Anmeldung (`has_personal_auth`) und nicht bei `fremd_nur_lesend`; nie im Musterweg; nie aus einem Ablauf; `write_mode: execute` bestätigt sie nie im selben Lauf; eingelöst nur per Chip (getipptes „ja“ zählt nicht, wie `NUR_IM_ABLAUF`); Vorlauf verwirft die Abnahme, wenn das Werkzeug abgeschaltet oder die Anmeldung weg ist | **EB-3 zwei Wege, eine Abnahme:** mit `confirmToken` im Schema der bestehende zweistufige Weg (Vorschau des Servers). Ohne: der erste Aufruf geht **nicht** hinaus, sondern liefert eine eigene Vorschau der Angaben und einen HMAC-Schlüssel (Werkzeug + Angaben + Zeit, 10 Min., Geheimnis je Prozess); erst der Aufruf mit diesem Schlüssel geht hinaus — genau einmal, ohne Wiederholung. Beide laufen über `is_confirmable` (jeder nicht nachweislich lesende Name des Namensraums), also über denselben Wall (Schlüssel entfernt/redigiert, Box + Chip, gebundene Kennung). `destructiveHint` (oder fehlend) → ⚠-Hinweis in der Vorschau |
| B5 | Antwort auf 30 000 Zeichen gekürzt; `structuredContent` ohne Text flach (je Schlüssel eine Zeile, Wert ≤ 2 000 Zeichen); kein Cache | wie fremde Werkzeuge; die Antwort kann personenbezogen sein (Anmeldung der Person geht mit) |
| B6 | Keine Karten | **EB-4:** erst mit `outputSchema` des Servers und einem Kachel-Konzept; bis dahin nur Text |

Weitere Entscheide:

- **EB-5 nur Linie `core`.** Bei `wlo-1.8` bleibt alles, wie es ist: seine Werkzeuge außerhalb des
  Katalogs (`wlo_*_flow`, `resolve_wlo_filters`, `search`, `fetch`) steuert der Chatbot bewusst
  nicht über die KI.
- **EB-6 `search`/`fetch` nicht anbieten** (`NICHT_ANBIETEN`): Dubletten der Katalogsuche in
  OpenAI-Connector-Form, ohne Karten — sie lenkten das Modell weg von `search_wlo_all`. Damit ist
  am core-Stand `b360678` heute **kein** Werkzeug unbekannt; Teil B greift erst bei neuen.
- **EB-7 Geheimnis des eigenen Schlüssels** (nach dem Review, MINOR-3): aus `STUDIO_API_KEY`
  abgeleitet (HKDF-SHA256, eigener Zweck — der Studio-Schlüssel wird nie selbst HMAC-Schlüssel),
  damit gilt er in allen Repliken und über einen Neustart. Ohne `STUDIO_API_KEY` Zufall je Prozess:
  dann legt der Vorlauf nach einem Neustart oder in einer anderen Replik die Vorschau neu vor
  (`confirm_expired`) — ein Ausfall, kein Loch. Signiert werden Zeit, Aufrufer
  (`auth.aufrufer_kennung`) und Fingerabdruck der Angaben.
- **EB-9 Sicherheits-Review Teil B** (0 CRITICAL, 2 MAJOR, 4 MINOR, 4 NIT), behoben:
  - MAJOR-1: ein Werkzeug mit `readOnlyHint: true`, das `confirmToken`/`continuationToken`/
    `batchToken` im Eingabeschema führt, gilt als schreibend (sonst ginge ein Modell-Schlüssel
    hinaus und der des Servers ungeschwärzt an das Modell — Selbstfreigabe).
  - MAJOR-2: die eigene Vorschau zeigt die Angaben verlustfrei — ganze Werte, Umbrüche, unsichtbare
    und Steuerzeichen als `⟦U+XXXX⟧` (auch die Marken-Klammern selbst), mehrzeilige Werte
    eingerückt, alles in einem Codeblock mit Zaun länger als jeder Rückstrich-Lauf. Sind die
    Angaben dargestellt länger als 3 000 Zeichen (unter dem Deckel der gemerkten Vorschau-Kopie,
    4 000), gibt es keinen Schlüssel, sondern eine klare Ablehnung („nichts gesendet“).
  - MINOR-1: was als Text an das Modell geht (flacher strukturierter Teil, JSON-Rückfall ohne
    Text), enthält bei bestätigbaren und unbekannten Werkzeugen kein Schlüsselfeld und kein
    `confirm.token` mehr, in jeder Tiefe. Der strukturierte Teil selbst behält den
    Fortsetzungsschlüssel (Pläne lesen ihn dort).
  - MINOR-2: ein weiterer Server, dessen Kennung in den Namensraum `wlo-mcp__` fällt (oder
    umgekehrt), wird verworfen (`namensraum_hauptserver`).
  - MINOR-3: siehe EB-7.
  - MINOR-4 (Restrisiko, nicht umgebaut): ein Werkzeug, das sich lesend nennt, kein Schlüsselfeld
    hat und trotzdem schreibt, liefe ohne Bestätigung. Entscheid: der Hauptserver gilt als
    vertrauenswürdig (er bekommt ohnehin die Anmeldung der Person). Härtungsoptionen in den offenen
    Befunden.
  - NITs: nur ASCII-Ziffern als Zeit im Schlüssel; Aufrufer in der Signatur; `werkzeuge_an` nur
    druckbare Namen bis 128 Zeichen, höchstens 256; das Budget zählt erst die lesenden, dann die
    schreibenden (schreibende ohne Anmeldung nehmen lesenden keinen Platz).
- **EB-10 Zweites Review Teil B** (0 CRITICAL, 1 MAJOR, 1 MINOR, 4 NIT), behoben:
  - MAJOR-1: die eigene Vorschau lief durch die Anzeige-Kette des Servertexts
    (`redact_confirm_token`, Schnitt am letzten „Dazu denselben Aufruf mit confirmToken:“) — ein
    Wert konnte die Box abschneiden oder als Schlüssel-Platzhalter erscheinen. Jetzt doppelt:
    (a) sie beginnt mit `EIGENE_VORSCHAU_KOPF`, `preview_for_display` schneidet einen so
    beginnenden Text nie (ein Server, der den Kopf nachahmt, bekommt nur eine ungeschnittene Box,
    sein Schlüssel wird weiter redigiert); (b) `confirmToken`, `continuationToken`, `batchToken`
    in jeder Schreibweise werden in Namen, Werten und Beschreibung markiert (`confirm⟦U+0054⟧oken`)
    — Redaktion und Schlüssel-Suche finden darin nichts. Die ganze Vorschau ist höchstens 3 800
    Zeichen (unter dem Deckel der gemerkten Kopie, 4 000), sonst kein Schlüssel.
  - MINOR-1: in Angabennamen auch der Umbruch markiert; „ und “ in Zeichenkettenwerten markiert.
  - NIT-1: die Beschreibung des Servers steht in der Vorschau im Codeblock.
  - NIT-2: Schlüsselfelder in jeder Schreibweise (`confirm_token`, `Batch-Token`) und Tiefe
    machen ein Werkzeug schreibend; unbekannte verlieren beim Senden jedes Schlüsselfeld (lesende
    ganz, schreibende bis auf den eingelösten). `batchToken` bleibt bei Katalog-Werkzeugen (die
    Ablage reicht ihn bewusst weiter).
  - NIT-4: die Signatur des eigenen Schlüssels bindet auch den Namen beim Server und die Adresse
    des Hauptservers.
- **EB-11 Drittes Review Teil B (Anzeigestrecke im Widget)** (1 MAJOR, 1 MINOR, 2 NIT), behoben:
  - MAJOR-1/MINOR-1: der Widget-Renderer ersetzte Canvas-Marker, LaTeX und `@@ICON:…@@` vor
    `marked` auch in Code-Zäunen — Angaben in der Box konnten verschwinden oder anders aussehen,
    als gesendet wird. Zwei Schichten: (a) Backend — `<`, `\` und `@@` werden in Namen, Werten und
    Beschreibung markiert, damit die Box auch mit einem alten Widget-Bündel stimmt; (b) Widget —
    die Vorverarbeitung läuft nur außerhalb von Zäunen (CommonMark: gleiches Zeichen, mindestens
    so lang) und Code-Spans (`ui/markdown/code-bereiche.ts`).
  - NIT-1: der Werkzeugname steht als Code-Span; ein Servertext, der mit dem eigenen Kopf beginnt,
    bekommt „Antwort des Servers:“ davor und wird wie jeder Servertext geschnitten.
  - NIT-2 (nur dokumentiert): ein Wert mit Homoglyphen (`confirmТoken` mit kyrillischem Т) oder
    ein verschachteltes Schlüsselfeld in den Angaben wird nicht markiert, aber konsistent gezeigt
    und genau so gesendet — die Person sieht, was hinausgeht; die Redaktion greift nur das
    lateinische `confirmToken:`.
- **EB-8 keine Migration:** `werkzeuge_an` ist ein neues Feld im Registry-Eintrag (Konfiguration,
  `McpServer.werkzeuge_an`, Vorgabe leer).

Zusatz (Recherche im core-Code, 17.12.): der core legt den Bestätigungsschlüssel bei
`update_contents`, `attach_fulltexts`, `add_to_collections` oben in `structuredContent`
(`confirmToken`, `expiresAt`) statt in `confirm` ab; der Client las dann „kein Schlüssel“ und
sperrte den Text-Rückfall — keine Abnahme. Behoben (zweite Quelle, Schlüssel aus dem
weitergereichten strukturierten Teil entfernt), Fixture `tests/fixtures/mcp_core/vorschau_formen.json`.

## Fragen an den MCP-Entwickler

Stapel-Antwortform gleich 1.8? `delete_own_content` dauerhaft einstufig? `confirm_invalid`+`reason`
dauerhaft (statt dreier Codes)? `auth_required`/`rejected`/`write_unverified` dauerhaft? `/auth/status`
im core? `move/order_collection`, Vorschläge an Sammlungen, `get_url_text` geplant? QA-Paar-Werkzeuge:
Namen, `annotations`, `confirmToken`, `outputSchema`?
