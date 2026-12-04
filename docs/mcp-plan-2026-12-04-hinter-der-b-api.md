# Plan für den MCP: als Dienst hinter dem b-api-Proxy, direkt erreichbar bleiben (2026-12-04)

An: Entwickler von `wlo-mcp-server-sc`. Von: Chatbot (`boerdi-chat`). Stand MCP gelesen: `a0e89d8`
(nur gelesen). b-api gelesen: `6e42873`, Repository-Proxy: `maven/fixes/12.0` (`b586c93`) sowie
Rückmeldung des b-api-Entwicklers vom 04.12. **Korrigiert nach der Rückmeldung des MCP-Entwicklers (04.12., gegen `a0e89d8` geprüft), siehe §0.** Gegenstück im Chatbot:
`docs/plans/2026-12-04-dienste-ueber-b-api-proxy.md` (§2.5 Befunde, §10 Grenzen).

## Ziel

Der MCP wird deployt und als Dienst `wlo-mcp` hinter die b-api gestellt: seine Endpunkte sind über
`https://<b-api>/api/v1/proxy/wlo-mcp/…` erreichbar. Gleichzeitig:

- bleibt der **direkte Eingang** (eigener Ingress) für Dritt-Werkzeuge (ChatGPT, Claude: OAuth,
  Zugangsblock, Ticket) und für den Chatbot im Cluster,
- läuft der MCP für Entwicklung und Tests **ohne b-api**, ohne Umstellung,
- entsteht **kein Schaden** (Leitplanken unten).

Das entspricht eurem Vorschlag „zwei Wege in einem Dienst“ (`docs/plans/2026-11-15-b-api-betrieb.md`
§3) – ohne Eingangsschalter, weil `own-authorization.ts` je Anfrage unterscheidet.

## 0 Korrekturen nach Rückmeldung des MCP-Entwicklers (04.12.)

| # | Korrektur | Beleg (MCP `a0e89d8`) |
|---|---|---|
| K-1 | Der MCP arbeitet **ohne Sitzungen**: keine `Mcp-Session-Id`, auf `/mcp` nur `POST` (GET/DELETE → 405). GET/DELETE `/mcp` nicht in die Spec; `Mcp-Session-Id`, `Last-Event-ID` nicht freigeben; M-1 und W-6 entsprechend. | `mcp-transport.ts:23`, `http-app.ts:599` |
| K-2 | `no-store` ist schon gesetzt (`/auth/status`, alle `/api/*`). Von MV-2 bleibt dafür nur ein Guard-Test. | `auth-status.ts:69`, `routes.ts:208/220` |
| K-3 | `POST /api/uploads` schickt rohe Bytes (`application/octet-stream`, Name in `X-Upload-Name`), kein Multipart → die b-api lehnt das ab. **Uploads nur direkt**, nicht in die Proxy-Spec; kein Multipart nachrüsten. | `upload-route.ts:8` |
| K-4 | `Accept` muss in `allowedRequestHeaders` (das MCP-SDK verlangt `application/json, text/event-stream`, sonst 406 – im SDK noch nicht nachgelesen). `Content-Type` setzt die b-api für JSON-Rümpfe selbst aus der Anfrage (`ProxyService`, `contentType(...)`); trotzdem schadet die Freigabe nicht. M-1 zeigt es. | Rückmeldung; b-api-Code |
| K-5 | **`/auth/ticket` nicht über den Proxy**: das ist eine Anmeldung (L-5); Ticket-Drossel je Adresse und Origin-Prüfung griffen hinter der b-api nicht. `/auth/status`, `/auth/revoke` bleiben. | Rückmeldung |
| K-6 | `/api/*` antwortet mit `?format=markdown`/`html` auch als `text/markdown`/`text/html` → in `allowedResponseContentTypes` aufnehmen (oder Doku: über den Proxy nur JSON). | Rückmeldung |
| K-7 | **MV-4 gestrichen**: 1.7.0 reicht das Delegations-Token nie weiter; der feste Schlüssel für die Textextraktion genügt. | CHANGELOG 1.7.0 |
| K-8 | MV-1: Vorbelegung `WLO_AUTH_HEADER=WLO-Access-Block` **im Helm-Chart** (`config.WLO_AUTH_HEADER`), nicht im Code → L-1 wörtlich, Dev/stdio unverändert. Steckbrief-Name `X-WLO-Authorization` wird an `WLO-Access-Block` angeglichen. | Rückmeldung |
| K-9 | MV-5 klein: Fehlercode der 403 aus `probeBapiProxy` einmal loggen; Version nicht eigens in `/auth/status` (liefert `initialize`). | `jobs.ts:183` |

Verwandt, nicht Teil dieses Plans: sollen Browser-Widgets den MCP **direkt** mit `WLO-Access-Block`
aufrufen, muss der Kopf in die eigene CORS-Liste des MCP (offene Entscheidung von neulich).

## Nicht in diesem Plan

- **Sitzungstausch** (`/auth/session`, Repository-Sitzung → Zugangsblock) – siehe
  `docs/sitzungstausch-ueberblick.md`. Er läuft nie über die b-api (L-6).
- **Weitergabe der Person über die b-api** (signierter Nutzer vom Repository → Dienst, etwa über das
  Delegations-Token `bdt_` mit `eduUserId`): langfristige Frage an das b-api-Team, später.
  Bis dahin trägt `WLO-Access-Block` die Anmeldung.

## Leitplanken „ohne Schaden“

| # | Leitplanke |
|---|---|
| L-1 | Ohne b-api davor verhält sich der MCP wie heute; bestehende Tests unverändert grün. |
| L-2 | Eine Person wird nie still zum Gast; fehlt der Anmeldekopf hinter der b-api, zeigt es eine Metrik. |
| L-3 | Keine persönliche Antwort im geteilten Speicher der b-api: Eintrag mit `forwardDelegation`, Antworten mit Anmeldung `Cache-Control: private, no-store`. |
| L-4 | Keine gemeinsame Drossel für alle Aufrufer der b-api: Adresse aus `X-Forwarded-For`, aber nur von der b-api. |
| L-5 | OAuth-, Discovery-, Launcher-Seiten und Verwaltung nicht über den Proxy (`pathToIgnore` + nicht in der Spec). |
| L-6 | `/auth/session` (Repository-Sitzung) nie über die b-api. |
| L-7 | Zurück jederzeit: der direkte Eingang bleibt offen. |
| L-8 | Erst messen (Staging), dann Dritten den Proxy-Weg nennen. |

## 1 Was die b-api tut (geprüft 04.12.)

| Thema | Befund | Quelle |
|---|---|---|
| Kopfzeilen an den Dienst | nur, was in `allowedRequestHeaders` des Eintrags steht (Vorgabe: **nichts**). Fest gesperrt: `X-Edu-*`, Zugangsdaten der b-api. | `ProxyService.copyHeaders` |
| Trace | B3, `traceparent`, `x-request-id`, `x-client-trace-id` gehen **immer** durch – nicht in den Eintrag. | `ProxyService.propagateTraceHeaders` |
| Delegation | mit `forwardDelegation` ein Token `bdt_…` in `Authorization` oder im `delegationHeader`; schaltet den geteilten GET-Speicher ab. Ohne: **GET-Antworten werden geteilt gespeichert**. | `ProxyDelegation.kt` |
| `X-Forwarded-For` | die b-api setzt **keinen eigenen**, reicht nur durch, wenn freigegeben. Offen: ob Ingress/Istio der b-api ein vom Client mitgeschicktes XFF überschreibt oder nur ergänzt (b-api-Team prüft in wlo-dev). | `ProxyService`, Rückmeldung |
| CORS (Browser-Aufrufer) | erlaubte Kopfzeilen fest: `Origin`, `Content-Type`, `Accept`, `Authorization`, `X-XSRF-TOKEN`; gemessen `WLO-Access-Block` → **403**. `X-API-KEY` fehlt ebenfalls → Schlüssel aus dem Browser nur als `Authorization: Bearer`. Lesbare Antwortköpfe nur `Content-Disposition`. Der b-api-Entwickler macht die Liste einstellbar. | `SecurityConfig.kt`, gemessen |
| Strom | `text/event-stream` ungepuffert, höchstens 15 min je Strom. | `StreamDuration.kt` |
| Multipart | geht, **höchstens 10 MB Dateien je Anfrage**, im Speicher, ohne `Content-Length` 411. Andere Rümpfe nur JSON. | `HttpServletRequestExt.kt` |
| Repository-Proxy (`/edu-sharing/rest/bapi`) | Ströme nur bei exakt `text/event-stream`, Antwort vor dem Streamen geschlossen, `callTimeout` 60 s gesamt, POST/PUT nur JSON, Antwortköpfe verloren; in 11.0 jede Antwort als `text/event-stream`. **Nicht für den MCP-Strom.** | `BApiProxyService.java` |
| **WLO-Repository 11.0** | signiert die Person nicht (schickt `X-Edu-User-Id`, `RequestUserSigner` fehlt in wlo) → die b-api lehnt **jede** Anfrage über den Repository-Proxy mit 403 `EDU_USER_NOT_VERIFIED` ab. | Rückmeldung, `EduUserAssertionFilter.kt` |

## 2 Was im MCP schon da ist

| Was | Wo |
|---|---|
| `Authorization: Bearer bdt_…` = keine Anmeldung → anonym lesen, kein 401 | `src/auth/own-authorization.ts` |
| `WLO_AUTH_HEADER`: eigene Kopfzeile für die Anmeldung; da → sie gilt, sonst `Authorization` | `own-authorization.ts`, `src/startup-check.ts` |
| Flows über den b-api-Proxy des Repositorys, automatisch erkannt | `src/services/bapi/proxy-switch.ts` |
| Textextraktion über den b-api-Proxy (fester Schlüssel) | `src/text-extraction-api.ts` |
| Budget je Client-Schlüssel, `TRUST_PROXY` (rechter XFF-Eintrag) | `src/client-budget.ts`, `src/http-options.ts:190ff` |
| OpenAPI (`/openapi.yaml`) mit `/mcp`, `/auth/*`, `/api/*`, OAuth-Seiten | `docs/openapi.yaml` |

**Befund Flows in WLO 11.0:** `probeBapiProxy` (`src/services/bapi/jobs.ts:183ff`) wertet die 403 des
Repository-Proxys als `unknown`, `proxy-switch.ts` versucht es später erneut und meldet die
Flow-Werkzeuge **nicht** an. Nichts geht kaputt, die Werkzeuge fehlen nur – bis WLO signiert.
Empfehlung: den Grund (`EDU_USER_NOT_VERIFIED`) einmal im Log/`faehigkeiten` nennen, damit „Flows
fehlen“ nicht wie ein MCP-Fehler aussieht. Kestra-Jobs des Chatbots sind nicht betroffen (der Chatbot
ruft die b-api mit eigenem Schlüssel).

## 3 Was fehlt bzw. Schaden anrichten würde

| Lücke | Folge hinter der b-api |
|---|---|
| `WLO_AUTH_HEADER` ab Werk ungesetzt | jede angemeldete Person über die b-api still Gast |
| OpenAPI trägt auch OAuth-, Launcher- und `/auth/session`-Pfade | die b-api vergäbe dafür Rechte |
| Absender ist die b-api | `RATE_LIMIT_RPM` / `API_RATE_LIMIT_RPM` je Adresse gelten für **alle** Aufrufer zusammen |
| `TRUST_PROXY` vertraut XFF von jedem | direkter Aufrufer wählt seine Adresse selbst |
| ~~`Cache-Control` an `/auth/status`, `/api/*`~~ | schon gesetzt (K-2) |

## 4 Pakete

### MV-1 `WLO-Access-Block` ab Werk

- Vorgabe `WLO_AUTH_HEADER=WLO-Access-Block` **im Helm-Chart** (K-8); im Code bleibt es ungesetzt.
  Direkte Clients sind unberührt (sie schicken den Kopf nicht).
- Metrik `wlo_delegation_without_login_total`: Aufrufe mit `bdt_…` ohne Anmeldekopf.
- Tests: Kopf → Anmeldung aus dem Kopf; nur `Authorization: Bearer wlo2.…` → wie heute; `bdt_…` + Kopf
  → Kopf; `bdt_…` allein → anonym.

### MV-2 OpenAPI für den Proxy und `no-store`

- Eigene Spec **`/openapi-bapi.yaml`** nur mit den Pfaden, die über den Proxy angeboten werden:
  `POST /mcp`, `GET /auth/status`, `POST /auth/revoke`,
  `/api/search*`, `/api/collection`, `/api/compendium`, `/api/topic-page`, `/api/wikipedia`,
  `/api/skills*` (K-1, K-3, K-5).
- **Nicht** darin: `/auth/session`, `/auth/ticket`, `/auth/issue`, `/auth/public-key`, `/oauth/*`,
  `/.well-known/*`, `/api/uploads`, Launcher, Bookmarklet, `/metrics`. Zusätzlich als `pathToIgnore`.
- `no-store` ist schon gesetzt (K-2): nur ein Guard-Test.
- Tests: Spec nennt nur Pfade, die der Server bedient, keinen der Verbotsliste; `no-store`-Guard.

### MV-3 Adresse und Budget hinter der b-api

- `TRUSTED_PROXY_CIDRS` (o. ä.): `X-Forwarded-For` nur lesen, wenn die Verbindung von der b-api kommt;
  sonst Verbindungsadresse. `TRUST_PROXY` allein reicht nicht (vertraut jedem).
- Welcher Eintrag zählt, hängt vom Weg ab: ruft die b-api den internen Service direkt, ist es der
  **rechte** Eintrag (vom Ingress der b-api); geht sie über den eigenen Ingress des MCP, hängt dieser
  die Adresse der b-api an → dann der zweite von rechts. Im Eintrag festhalten, M-6 bestätigt.
- Solange offen ist, ob der Ingress der b-api ein Client-XFF überschreibt: Proxy-Weg nicht für viele
  Personen öffnen.
- Test: vertrauter Absender + XFF → Adresse aus XFF; fremder Absender + XFF → Verbindungsadresse.

### ~~MV-4 Textextraktion mit dem Delegations-Token~~ — gestrichen (K-7)

### MV-5 Doku und Fähigkeiten

- `docs/DEPLOYMENT.md`: Abschnitt „Hinter dem Dienste-Proxy der b-api“ mit dem Eintrag unten,
  `TRUSTED_PROXY_CIDRS`, `WLO_AUTH_HEADER`-Vorgabe, „direkter Eingang bleibt“, Grenzen aus §1.
- Fehlercode der 403 aus `probeBapiProxy` einmal ins Log (K-9); keine eigene Versionsmeldung.

## 5 Proxy-Eintrag `wlo-mcp` (für den b-api-Admin)

| Feld | Wert | Warum |
|---|---|---|
| `baseUrl` | interner Service des MCP | XFF-Kette ohne eigenen Ingress (MV-3) |
| `openApiPath` | `/openapi-bapi.yaml` (MV-2) | Rechte nur für angebotene Pfade |
| `pathToIgnore` | `/auth/session`, `/auth/ticket`, `/auth/issue`, `/oauth/*`, `/.well-known/*`, `/api/uploads`, `/launcher.*`, `/bookmarklet.md`, `/metrics` | L-5, L-6, K-3, K-5 |
| `forwardDelegation` | `true`, `delegationHeader: X-Bapi-Delegation`, Scopes so klein wie möglich (der MCP nutzt das Token nicht, K-7) | schaltet den GET-Speicher ab (L-3); `Authorization` bleibt frei |
| `allowedRequestHeaders` | `WLO-Access-Block`, `Accept`, `Content-Type`, `MCP-Protocol-Version`, `X-WLO-Client-Key`, `X-WLO-Client-Address`, `Accept-Language`, `X-Forwarded-For` | ohne Freigabe kommt nichts an (K-1, K-4); Trace geht ohnehin durch |
| `allowedResponseHeaders` | `Retry-After`, `WWW-Authenticate` | für Server-Aufrufer (keine Sitzungen, K-1) |
| `allowedResponseContentTypes` | `application/json`, `text/event-stream`, `text/plain`, `application/yaml`, `text/markdown`, `text/html` | `?format=` (K-6) |
| `responseTimeout` | ≥ 90 s | längster Werkzeugaufruf |
| CORS (global) | nur falls Browser-MCP-Clients über den Proxy sollen: `WLO-Access-Block`, `MCP-Protocol-Version` freigeben | heute 403 |

## 6 Messen (Staging)

| # | Was | Erwartung |
|---|---|---|
| M-1 | `initialize`, `tools/list`, ein lesendes Werkzeug über den Proxy mit b-api-Schlüssel | 200 (kein 406 → `Accept` kommt an) |
| M-2 | Werkzeugantwort als `text/event-stream` | ungepuffert |
| M-3 | `WLO-Access-Block` (Testkonto) → `wlo_auth_status` angemeldet | ja |
| M-4 | ~~Upload über den Proxy~~ | entfällt: Uploads nur direkt (K-3) |
| M-5 | `/auth/status` zweier Personen kurz nacheinander | je eigene Antwort |
| M-6 | `X-Forwarded-For` am MCP; Probe mit gefälschtem XFF vom Client | echte Adresse, Fälschung nicht rechts → MV-3 aktiv |
| M-7 | Direkter Eingang (OAuth-Client) während des Proxy-Betriebs | unverändert |

## 7 Was nicht nötig ist

- Kein Umbau des Repository-Zugriffs: der MCP greift weiter **direkt** auf das Repository zu
  (b-api-Fassade hat nur zehn lesende Pfade).
- Kein zweiter Prozess: derselbe MCP bedient Proxy und direkten Eingang.
- Der Chatbot im Cluster ruft den MCP weiter direkt (Chatbot-Plan §6, Teil B später).

## 8 Warnungen

| Nr. | Risiko | Gegenmittel |
|---|---|---|
| W-1 | Anmeldekopf nicht freigegeben/gesetzt → Personen Gast | MV-1, `allowedRequestHeaders`, Metrik, M-3 |
| W-2 | Geteilter GET-Speicher der b-api | `forwardDelegation` + `no-store` (MV-2), M-5 |
| W-3 | OAuth oder Tausch über den Proxy angeboten | nicht in der Spec + `pathToIgnore` |
| W-4 | Eine Drossel für alle Aufrufer der b-api | MV-3, M-6 |
| W-5 | XFF fälschbar (`TRUST_PROXY` vertraut jedem; Ingress der b-api ungeprüft) | nur von der b-api, richtiger Eintrag (MV-3), M-6 |
| W-6 | Strom > 15 min | Werkzeugaufrufe sind kurz; kein dauerhafter GET-Strom (K-1) |
| W-7 | Pfad fehlt in der Spec → 403 sieht aus wie „MCP kaputt“ | Test gegen die Liste |
| W-8 | Upload über den Proxy | nicht angeboten (K-3); Uploads direkt |
| W-9 | Browser-Aufrufer: CORS-Liste fest | für Server-Aufrufer egal; Browser-Clients erst nach Freigabe |
| W-10 | Flows über den Repository-Proxy in WLO 11.0 → 403, Werkzeuge fehlen | Grund melden (MV-5); Lösung liegt beim WLO-Repository (Signierung) |

## Rückmeldung an uns

- Version mit MV-1…MV-3 und MV-5, gewählter XFF-Eintrag.
- Ergebnis M-1…M-7, sobald `wlo-mcp` auf Staging eingetragen ist.
