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
- **E8 Teil B wird geplant, nicht gebaut** (siehe unten): sicherheitsrelevant (unbekannte
  Schreibwerkzeuge), braucht eine Freigabe-Semantik „ab Werk aus“ (heute nur `werkzeuge_aus`),
  Studio-Anzeige und eigenes Review. A + 2–4 sind ohne B vollständig wirksam.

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

## Teil B — unbekannte Werkzeuge des Hauptservers (geplant, nicht gebaut)

| # | Inhalt | Entscheid |
|---|---|---|
| B1 | `faehigkeiten` merkt je Werkzeug Beschreibung, `inputSchema`, `annotations` (heute nur Parameternamen) | gekürzt wie bei Fremdwerkzeugen (`SCHEMA_HOECHSTENS`, `BESCHREIBUNG_HOECHSTENS`) |
| B2 | Unbekannte **lesende** Werkzeuge (`readOnlyHint:true`, nicht `destructiveHint`) im Agent-Angebot unter ihrem Servernamen (kollisionsfrei: nicht im Katalog), Antwort als Text/`structuredContent` gekürzt (`HOECHSTENS_ZEICHEN`); Muster nur, wenn ein Muster sie nennt | ab Werk an, im Studio abwählbar (`werkzeuge_aus`) |
| B3 | Budget: unbekannte Werkzeuge zählen gegen eine Obergrenze (Vorschlag 8 Werkzeuge / 3k Tokens), darüber nur im Studio sichtbar | an `check-module-budget`/Werkzeugübersicht anlehnen |
| B4 | Unbekannte **schreibende** (oder ohne `annotations`): im Studio sichtbar, ab Werk **aus** (neue Liste `werkzeuge_an` am Hauptserver), eingeschaltet nur mit `has_personal_auth()`; Bestätigung über den bestehenden Weg, wenn das Schema `confirmToken` führt (`is_confirmable` aus dem Schema), sonst eigene Rückfrage (Box + Chip) vor dem einzigen Aufruf | Review Pflicht (sicherheitsrelevant) |
| B5 | Datenschutz-Kürzung (`tool_result_redaction`) für unbekannte: pauschal Text kürzen, `structuredContent` nur flach | wie Fremdwerkzeuge |
| B6 | Karten nur bei passender Antwortform (Konzept 12-10, Vorschlag A) | erst mit `outputSchema` des Servers |

## Fragen an den MCP-Entwickler

Stapel-Antwortform gleich 1.8? `delete_own_content` dauerhaft einstufig? `confirm_invalid`+`reason`
dauerhaft (statt dreier Codes)? `auth_required`/`rejected`/`write_unverified` dauerhaft? `/auth/status`
im core? `move/order_collection`, Vorschläge an Sammlungen, `get_url_text` geplant? QA-Paar-Werkzeuge:
Namen, `annotations`, `confirmToken`, `outputSchema`?
