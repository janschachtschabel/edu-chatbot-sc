# Plan: Sitzungstausch Variante A+ – Chatbot (2026-12-03)

Entscheid Nutzer 03.12.: Weg A bleibt, gehärtet (A+). Grundlagen und Abwägung:
[`../sitzungstausch-recherche.md`](../sitzungstausch-recherche.md). Rahmenplan:
[`2026-12-03-sitzungstausch-nach-b-api.md`](2026-12-03-sitzungstausch-nach-b-api.md). Gegenstück für den
MCP: [`../mcp-plan-2026-12-03-sitzungstausch-a-plus.md`](../mcp-plan-2026-12-03-sitzungstausch-a-plus.md).

## Ziel

Der Tausch Repository-Sitzung → Sitzungs-Block bleibt. Der Chatbot

1. bringt den Tauschpfad auf Staging zum Laufen und belegt ihn live,
2. kommt mit der kürzeren Frist des Sitzungs-Blocks (2 h statt 12 h) still zurecht,
3. versteht die neuen Antworten des MCP zum Schreiben mit dem Sitzungs-Block,
4. spricht den MCP im Cluster an, sobald der dort läuft,
5. meldet die Grenze von 20 Jobs verständlich.

Nicht Teil: Flows statt Schreibwerkzeuge (Variante C), Weg über die b-api (B).

> **Stand 04.12. (geprüft gegen den Code):** Dieser Plan beschreibt den Tausch, der **im Ist-Zustand**
> funktioniert – am Repository-Host, an der b-api vorbei. Der spätere Weg „Person signiert über die
> b-api“ ist nur Ausblick (§ Ausblick): WLO 11.0 signiert noch nicht (403 `EDU_USER_NOT_VERIFIED`), und der
> Repository-Proxy reicht Ströme nicht durch. Überblick für beide Teams:
> [`../sitzungstausch-ueberblick.md`](../sitzungstausch-ueberblick.md). Umsetzung zurückgestellt
> (Nutzer 04.12.: Tausch erst später).

## Stand im Code (04.12.)

| Teil | Stand | Ort |
|---|---|---|
| Tausch-Route (Origin, JSON, Drossel je Adresse, `origin_not_allowed`) | **gebaut** (PR #77/#78) | `backend/src/boerdi/api/sitzung.py:83` |
| Weiterreichen an MCP `/auth/session` (nur `JSESSIONID` + höchstens ein `INGRESSCOOKIE`, nie ins Log, Gesamtgrenze) | **gebaut** | `backend/src/boerdi/services/mcp/sitzung_tausch.py:11`, `:117` |
| `MCP_SESSION_URL` (leer = aus, Tippfehler beendet den Start) | **gebaut** | `backend/src/boerdi/settings.py:296`, `:519` |
| Chart für den Pfad am Repository-Host | **gebaut** | `deploy/helm/boerdi-session-ingress` |
| Widget: Tausch, Wache vor jedem Abruf, Frist/Nachlauf | **gebaut** | `frontend/projects/ui/src/session/session-login.ts`, `sitzungs-wache.ts`, `anmelde-frist.ts:20` (`TAUSCH_NACHLAUF_MS`) |
| Vorschau neu bei abgelehntem Schlüssel (`confirm_renewed`) | **gebaut** | `backend/src/boerdi/services/ablauf/freigabe_zug.py`, `services/write_approval.py` |
| Live-Probe auf Staging (CA-1) | **offen** | – |
| Neue MCP-Codes `session_confirm_required` / `session_write_limit` (CA-3) | **offen** (0 Treffer im Code) | – |
| `voll_fuer_alle` (CA-5) | **offen** (0 Treffer) | – |
| MCP im Cluster ansprechen (CA-4) | **offen** – nur Werte | – |

## Ausgangslage (main `2cb58e7`)

- Tausch: `backend/src/boerdi/api/sitzung.py` (Origin, JSON, Drossel), `services/mcp/sitzung_tausch.py`
  (nur `JSESSIONID` und `INGRESSCOOKIE`, Weitergabe an MCP `/auth/session`), Chart
  `deploy/helm/boerdi-session-ingress` (Pfad `/edu-sharing/services/boerdi/auth/session`).
- Widget: `frontend/projects/ui/src/session/session-login.ts` (Tausch), `sitzungs-wache.ts` (Wache vor
  jedem Abruf), `anmelde-frist.ts` (Frist des Blocks; Seiten-Ticket nach Ablauf still neu tauschen).
- Schreiben: Bestätigung des MCP (`structuredContent.confirm` → `confirmToken`,
  `services/mcp/client.py`), gebunden an den Klick der Person (Chip = Steuer-Knopf,
  `nicht_von_der_person`).
- Fehler des MCP: Auswertung von `error.code` in `services/mcp/client.py` (etwa Zeile 664).
- Aufträge: `services/auftraege/client.py`, Grund `voll` bei 429.

## Pakete

### CA-1 Tauschpfad auf Staging (mit der IT)

- **edu-sharing selbst ändert nichts** (kein Code, keine Konfiguration). Wie beim md-editor
  (`/edu-sharing/services/md-editor/`) hängt unser Chart `deploy/helm/boerdi-session-ingress` einen
  eigenen Pfad an den Repository-Host; der Browser schickt die Sitzung dorthin, weil das Cookie für
  `/edu-sharing` gilt.
- **Was wir setzen** (`boerdi-session-ingress`): `host` (Repository-Host), `tls` (Zertifikat des
  Repository-Hosts), `className: nginx`, `backend.service.name: boerdi-chat`, Port `8100`.
- **Was wir setzen** (`boerdi-chat`): `networkPolicy.fromIngressController: true`,
  `config.env.MCP_SESSION_URL` auf `https://<Repository-Host>/edu-sharing/services/boerdi/auth/session`,
  bei `CORS_ALLOW_ALL=false` den Repository-Host in `CORS_ORIGINS`.
- **Was die IT freigibt bzw. liefert:**
  1. unser Release darf ein Ingress für den Repository-Host anlegen (Host-Richtlinie,
     Admission-Webhook); sonst rollt die IT das kleine Chart im edu-sharing-Namespace aus;
  2. das TLS-Secret des Repository-Hosts in unserem Namespace (oder cert-manager stellt es dort aus).
  3. **Nur** wenn das Backend außerhalb des Clusters läuft (`backend.externalName`):
     `proxy-ssl-location-only: "true"` in der Controller-ConfigMap (gilt clusterweit) plus CA-Bundle
     und `proxySslLocationOnlyGesetzt: true`. **Mit dem Backend im Cluster entfällt das** — Ziel ist der
     Cluster.
- ⚠ Kein `rewrite-target` setzen (stellte alle Pfade des Repository-Hosts auf Regex um; das Chart
  bricht beim Rendern ab). `use-regex` vom md-editor am selben Host ist harmlos.
- **Live-Probe** (Testkonto aus `deploy/.env.wlo-testuser`, nur Staging, nichts schreiben):
  1. angemeldet in der Redaktion → Widget zeigt Kürzel, `-me-` stimmt mit dem Block überein;
  2. im Repository abmelden → nächster Zug Gast, Kürzel weg;
  3. andere Person im selben Browser anmelden → neuer Block, alter Block abgewiesen;
  4. fremde Herkunft (`Origin`) → 403 `origin_not_allowed`.
  Ergebnis als Messnotiz unter `docs/plans/` (ohne Werte von Cookies, Blöcken, Konten).
- Fertig, wenn alle vier Fälle wie erwartet laufen.

### CA-2 Frist 2 h still erneuern

- Der MCP verkürzt den Sitzungs-Block auf 2 h (MCP-Plan MA-2). Der Chatbot meldet die Frist je Zug schon
  (`auth_expires_at`).
- Prüfen und, wo nötig, ergänzen in `anmelde-frist.ts` / `sitzungs-wache.ts`: Ein **Sitzungs-Block**
  wird nach Ablauf still neu getauscht, solange die Seite angemeldet ist (wie beim Seiten-Ticket). Kein
  Hinweis mit Anmelde-Chip, kein Verlust des Gesprächs.
- **Offene Freigabe-Box über die Erneuerung:** Ein Bestätigungs-Schlüssel gehört zum alten Block. Der
  MCP soll ihn für dieselbe Person weiter annehmen (MCP-Plan MA-2). Tut er es nicht (älterer MCP),
  fordert der Chatbot die Vorschau einmal neu an (bestehender Grund `confirm_renewed` in
  `services/ablauf/freigabe_zug.py`) und zeigt die Box erneut — nie „geschrieben“ ohne Antwort des MCP.
- **Mehrere Tabs:** Jeder Tab erneuert für sich. Nur ein Tausch zur selben Zeit je Seite (bestehende
  Wache), damit Schulnetze hinter einer Adresse die Drossel (10/min je Adresse) nicht treffen.
- Tests (Vitest): Frist läuft ab → genau ein neuer Tausch nach `TAUSCH_NACHLAUF_MS`; Seite inzwischen
  abgemeldet → kein Tausch, Gast; Tab im Hintergrund → 401-Weg (`auth_invalid`) tauscht beim nächsten Zug.
- Test (Backend): Klick in der Freigabe-Box nach Erneuerung, MCP lehnt den alten Schlüssel ab → Vorschau
  neu, Box erneut, nichts als geschrieben gemeldet.
- Fertig, wenn die Tests grün sind und die Live-Probe aus CA-1 nach künstlich kurzer Frist (MCP auf
  Staging mit 5 min) ohne sichtbaren Bruch weiterläuft.

### CA-3 Neue Antworten des MCP beim Schreiben

Der MCP antwortet unter einem Sitzungs-Block künftig mit zwei neuen Codes (MCP-Plan MA-3):

| Code | Bedeutung | Chatbot |
|---|---|---|
| `session_confirm_required` | Schreibaufruf ohne gültige Bestätigung | wie ein ungültiger Bestätigungs-Schlüssel: Freigabe-Box erneut zeigen, nichts als geschrieben melden |
| `session_write_limit` | Grenze je Block erreicht (`retryAfter`) | Satz „Für diese Anmeldung ist die Zahl der Änderungen erreicht. In {Minuten} Minuten geht es weiter.“ (DE/EN), kein automatisches Wiederholen |

- Stelle: Auswertung von `error.code` in `services/mcp/client.py`; Sätze in den bestehenden
  Textbausteinen (DE/EN). Beide Codes sagen ausdrücklich „nichts geschrieben“ (`outcomeOpen: false`).
- **Neu bestätigungspflichtige Werkzeuge an allen Aufrufstellen:** Der MCP verlangt unter einem
  Sitzungs-Block künftig für **jedes** Schreibwerkzeug eine Bestätigung. Der Ablauf-Weg
  (`services/ablauf/freigabe_zug.py`) holt schon heute erst die Vorschau. Andere Wege rufen manche
  Schreibwerkzeuge direkt auf: Agent-Schleife (`services/agent_loop.py`, `services/agent_write.py`),
  Job-Start (`services/auftraege/mcp_starter.py`, `mcp_vorschau.py`), Upload. Kommt dort statt des
  Ergebnisses eine Antwort mit `confirm`, darf der Chatbot **weder „erledigt“ noch „nichts zu
  ändern“** melden, sondern legt die Freigabe-Box vor (Chip = Steuer-Knopf) wie im Ablauf.
  - Vorgehen: alle Aufrufer von Schreibwerkzeugen auflisten (`grep` nach den Namen aus
    `tool_defs_curation.py`), je Stelle prüfen, ob eine `confirm`-Antwort erkannt wird.
  - Wenn der MCP die Liste in `faehigkeiten` meldet (MCP-Plan MA-3 Punkt 4), sie im Katalog
    vermerken; ohne Meldung gilt: jede `confirm`-Antwort wird als Bestätigungs-Anfrage behandelt.
- Tests: je Code ein Test gegen die echte Drahtform aus dem MCP-Plan (JSON-Beispiel dort); je
  Aufrufstelle ein Test „Schreibwerkzeug antwortet mit `confirm`“ → Freigabe-Box, kein Erfolgssatz.
- Themenbaum: `wlo_create_collection_tree` zählt beim MCP als **ein** Schreibvorgang (MCP-Plan MA-3).
  Kommt trotzdem `session_write_limit`, meldet der Ablauf „nichts angelegt“ und bietet „später
  fortsetzen“ an — kein automatischer Neuversuch, kein Aufteilen in Teilbäume.

### CA-4 MCP im Cluster ansprechen

- Sobald der MCP im Cluster läuft (MCP-Plan MA-1): `config.env.MCP_SERVER_URL` auf den Service
  (`http://wlo-mcp.<namespace>.svc:8080/mcp` o. ä., Name aus dem MCP-Chart).
- `MCP_CLIENT_KEY` bleibt (eigenes Budget). `X-WLO-Client-Address` bleibt nötig, auch im Cluster.
- ⚠ Vor dem Umstellen beim MCP-Entwickler bestätigen lassen, dass Repository-Aufrufe mit der Sitzung
  über den Ingress des Repository-Hosts laufen (MCP-Plan MA-1, W-5). Sonst: Person unregelmäßig Gast.
  Prüfung nach dem Umstellen: CA-1-Probe Fall 1 zehnmal hintereinander, jedes Mal Kürzel und `-me-`.
- Doku: `docs/uebergabe-betrieb.md` §1a (Ziel des MCP), `docs/cluster-checkliste.md`
  (NetworkPolicy des MCP muss den Chatbot zulassen).
- Kein Code, nur Werte und Doku.
- **Am MCP-Chart (Stand `a0e89d8`, Release 1.7.0, Common Lib):** `networkPolicy.clients` steht ab Werk
  auf `[bildungs-api]` → `boerdi-chat` ergänzen, sonst erreicht der Chatbot den MCP im Cluster nicht.
  Das Chart bietet bewusst **keine Repliken**; die Erlaubnisliste der Blöcke ist eine Datei
  (`persistence`, ohne Volume nach jedem Neustart alle Blöcke ungültig) → `persistence.enabled: true`.

### CA-5 Grenze 20 Jobs

- `services/auftraege/client.py`: 429 mit „unfinished jobs“ als eigener Grund `voll_fuer_alle`
  (heute `voll`), Satz „Gerade laufen sehr viele Aufträge. Versuch es in ein paar Minuten noch einmal.“
  Kein automatisches Wiederholen.
- Test: 429-Antwort der b-api mit diesem Text → `voll_fuer_alle`; anderer 429 → weiter `voll`.

### CA-6 Doku

- `docs/steckbrief-uebergabe.md`, Tabelle der Abweichungen: „Sitzungs-Tausch nach der
  Leitfaden-Ausnahme; MCP im Cluster; Schreiben mit dem Sitzungs-Block nur mit Bestätigung und Grenze
  je Block.“
- `docs/uebergabe-betrieb.md`: Abschnitt Sitzungs-Tausch mit den Werten aus CA-1 und CA-4.
- Änderungsnotiz `docs/aenderungen/2026-12-xx-sitzungstausch-a-plus.md`, Eintrag in
  `docs/offene-befunde-und-todo.md` abhaken.

## Zusammenspiel mit dem b-api-Betrieb

Bezug: [`2026-12-04-dienste-ueber-b-api-proxy.md`](2026-12-04-dienste-ueber-b-api-proxy.md) (L-6, §10).

- **Tausch nie über die b-api.** Der Pfad liegt am Repository-Host, weil nur dorthin der Browser das
  Repository-Cookie schickt. Das Cookie geht nie an die b-api (L-6).
- **Nicht im Proxy-Eintrag:** `/api/sitzung*` steht nicht in `/openapi-bapi.json` (BA-1 Verbotsliste)
  und in `pathToIgnore` des Eintrags `boerdi-chat`.
- **Danach normal:** Der fertige Block reist wie jeder andere in `WLO-Access-Block` – direkt oder über
  den Dienste-Proxy (dort in der CORS-Liste der b-api und in `allowedRequestHeaders` freigegeben).
- **Zwei Herkünfte im Widget:** Tausch an den Repository-Host (`MCP_SESSION_URL`, ohne `Authorization`),
  Chat an `api-url` (ggf. b-api mit Frontend-Schlüssel). Der b-api-Schlüssel geht nie an den Tauschpfad
  (Test in BA-4).
- **Nicht betroffen** vom Blocker WLO 11.0 (keine Signierung) und von den Grenzen des
  Repository-Proxys: der Tausch nutzt keinen von beiden.

## Ein Tauschpfad, nicht zwei (Entscheid offen, E-T1)

Das MCP-Chart hat einen eigenen `sessionIngress` (`/edu-sharing/services/wlo-mcp/auth/session`, ab Werk
aus; `deploy/helm/wlo-mcp/values.yaml` im MCP-Repository). Unser Chart hat
`/edu-sharing/services/boerdi/auth/session` → Chatbot → MCP.

- **Vorschlag:** nur unser Pfad. Er trägt Herkunftsprüfung, Drossel je Adresse und Gesamtgrenze, und das
  Widget kennt nur `MCP_SESSION_URL`. Der `sessionIngress` des MCP bleibt aus (er ist für Dritte gedacht,
  die den MCP ohne Chatbot in einer Repository-Seite nutzen).
- Beide gleichzeitig wären zwei Ingress-Regeln am Repository-Host mit doppelter Prüfung durch die IT.

## Reihenfolge

1. CA-3 und CA-5 (unabhängig vom MCP-Stand, mit Attrappen testbar).
2. CA-2 (mit kurzer Frist in der Attrappe; nicht auf MA-2 warten).
3. **Chatbot mit CA-2 und CA-3 ausrollen, bevor der MCP MA-2/MA-3 einschaltet** (Warnungen W-1, W-2).
   Beides ist abwärtsverträglich: Ein älterer MCP schickt die neuen Codes nie, und die längere Frist
   stört die Erneuerung nicht.
4. CA-1 mit der IT, danach CA-4 (MCP im Cluster).
5. CA-6, Review, Suite, PR.

## Prüfung

- Unit: `test_mcp_client*` für die neuen Codes, `test_auftraege*` für `voll_fuer_alle`.
- Widget: `anmelde-frist.spec.ts`, `sitzungs-wache.spec.ts` für die Erneuerung.
- E2E: Tausch mit Attrappe des MCP (Block mit kurzer Frist).
- Staging: Live-Probe CA-1, danach Schreibfall mit Testkonto auf eigenem Knoten (anlegen, Metadaten
  ändern mit Bestätigung, nachlesen, Knoten entfernen).

## Warnungen (was schiefgehen kann)

| Nr. | Risiko | Folge | Gegenmittel |
|---|---|---|---|
| W-1 | MCP kürzt die Frist (MA-2) vor CA-2 | Personen fallen alle 2 h sichtbar auf Gast zurück | Reihenfolge Schritt 3 |
| W-2 | MCP verlangt Bestätigung immer (MA-3) vor CA-3 | direkte Aufrufer (Agent, Job-Start, Upload) melden „erledigt“ oder „nichts zu ändern“, obwohl nichts geschrieben wurde | CA-3 an allen Aufrufstellen, Reihenfolge Schritt 3 |
| W-3 | Grenze zählt beim MCP je Knoten | Themenbaum abgelehnt | MCP-Plan MA-3 legt „je Aufruf“ fest; Chatbot meldet „nichts angelegt“, kein Aufteilen |
| W-4 | MCP im Cluster ruft das Repository am Ingress vorbei | Sitzung auf fremdem Pod unbekannt → manchmal Gast/401 | Bestätigung vor CA-4, Wiederholungsprobe |
| W-5 | Freigabe-Box offen während stiller Erneuerung | Klick scheitert | MCP nimmt Schlüssel für dieselbe Person an; sonst Vorschau neu (CA-2) |
| W-6 | Mehrere Tabs, Schulnetz hinter einer Adresse | Drossel des Tauschs (10/min je Adresse) greift, Person bleibt Gast | ein Tausch zur selben Zeit je Seite; in der CA-1-Probe beobachten |
| W-7 | Ingress falsch gesetzt (`rewrite-target`, fremde Annotationen) | ganzer Repository-Host betroffen | Render-Prüfungen im Chart; nur die dokumentierten Werte |
| W-8 | Backend doch außerhalb des Clusters | Controller-ConfigMap nötig; ohne sie 502 für den ganzen Repository-Host | Backend im Cluster; `externalName` nur mit Bestätigung der IT |
| W-9 | IT erlaubt kein Ingress für den Repository-Host aus unserem Namespace | Tausch nicht erreichbar (404) | IT rollt das Chart im edu-sharing-Namespace aus |

Allgemein: Der Tauschpfad hängt an der IT. Ohne ihn bleibt die Anmeldung aus der Sitzung aus; die
übrigen Anmeldewege laufen weiter.

Zusätzlich seit 04.12.:

| Nr. | Risiko | Folge | Gegenmittel |
|---|---|---|---|
| W-10 | Tauschpfad landet in der b-api-Spec oder fehlt in `pathToIgnore` | Repository-Cookie bei der b-api | BA-1-Verbotsliste + Test; `pathToIgnore` |
| W-11 | b-api-Schlüssel des Widgets geht an den Tauschpfad | Schlüssel am Repository-Host; edu-sharing sieht `Authorization` und ignoriert die Sitzung | BA-4: Kopf nur an `api-url` (Test) |
| W-12 | Beide Tauschpfade (Chatbot und MCP) aktiv | zwei Wege, Drossel/Prüfung nur auf einem | E-T1: nur einer |

## Ausblick: Weg über die b-api (später)

Langfristig könnte die Person signiert vom Repository über die b-api an den Dienst kommen
(`X-Edu-User-Assertion` → Delegations-Token) – ohne Block im Browser. Dafür fehlen heute: Signierung in
WLO 11.0, Weitergabe der Person an Dienste durch die b-api, Schreiben des MCP über die b-api, ein
stromfähiger Repository-Proxy. Bis dahin gilt dieser Plan.
