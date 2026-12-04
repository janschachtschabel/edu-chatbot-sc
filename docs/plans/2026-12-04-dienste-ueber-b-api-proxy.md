# Plan: Chatbot und MCP als Dienste hinter dem b-api-Proxy (2026-12-04)

Stand: Bestandsaufnahme gegen den Staging-Baum (Chatbot main `2cb58e7`), MCP `a0e89d8` (nur gelesen),
b-api develop `6e42873` (gelesen). **Nichts gebaut.** Gegenstück für den MCP-Entwickler:
[`../mcp-plan-2026-12-04-hinter-der-b-api.md`](../mcp-plan-2026-12-04-hinter-der-b-api.md).

## Ziel (Nutzer, 04.12.)

> Beide Dienste deployen und als Dienst hinter die b-api stellen, sodass ihre Endpunkte über den
> b-api-Dienste-Proxy erreichbar sind – ohne dass Schaden entsteht.

Dazu die Vorgaben vom selben Tag:

- Der MCP bleibt zusätzlich **direkt** erreichbar (Dritt-Werkzeuge: ChatGPT, Claude, OAuth).
- Entwicklung und Tests laufen **ohne b-api**.
- b-api-LLM-Proxy und Dienste-Proxy werden **automatisch erkannt** – ein Image, keine Umbauten.

## Leitplanken „ohne Schaden“ (gelten für jedes Paket)

| # | Leitplanke | Prüfung |
|---|---|---|
| L-1 | **Direkter Betrieb bleibt Vorgabe und unverändert.** Ohne b-api davor verhält sich jeder Dienst wie heute; alle bestehenden Tests bleiben grün, ohne Anpassung. | Suite + E2E (direkt) |
| L-2 | **Nichts wird still schwächer.** Kein Rückfall, der eine Person unbemerkt zum Gast macht oder ohne Person schreibt; ein fehlender Kopf zeigt eine Warnung im Studio bzw. im Log. | Betriebsanzeige |
| L-3 | **Kein geteilter Zwischenspeicher für persönliche Antworten.** Proxy-Einträge stehen auf `forwardDelegation` (die b-api speichert dann nichts), und jede Antwort mit Anmeldung trägt `Cache-Control: no-store`. | Messung M-5 |
| L-4 | **Keine gemeinsame Drossel für alle.** Hinter der b-api bestimmt jeder Dienst die Adresse der Person aus der Kopfzeile, die die b-api anhängt – sonst teilen sich alle Personen ein Budget. | Messung M-6 |
| L-5 | **Kein Verwaltungszugang über den Proxy.** Studio, Admin, Eval, Debug, OAuth-Seiten und der Sitzungstausch stehen in `pathToIgnore` und sind zusätzlich am Dienst selbst geschützt. | Liste §4/§5 |
| L-6 | **Repository-Sitzung nie über die b-api.** Der Sitzungstausch (`JSESSIONID`) läuft nur über den eigenen Pfad am Repository-Host (Leitfaden-Ausnahme). | `pathToIgnore` |
| L-7 | **Jederzeit zurück.** Umstellen heißt nur: Adresse im Widget bzw. Eintrag in der b-api. Zurück = alte Adresse; die direkten Eingänge bleiben die ganze Zeit offen. | Rückweg-Probe |
| L-8 | **Erst messen, dann umstellen** – auf Staging, mit Testkonto, nur lesend bzw. auf eigenen Testknoten. | M-1…M-7 |

## 1 Zielbild

```
                         ┌─────────── b-api ────────────┐
Widget (WLO, Fremdseiten) ─▶ /api/v1/proxy/boerdi-chat/… ─▶ Chatbot ──(direkt, im Cluster)──▶ MCP
Dritt-Werkzeuge / b-api-Kunden ─▶ /api/v1/proxy/wlo-mcp/… ───────────────────────────────▶ MCP
                         └──────────────────────────────┘
Widget direkt (Übergang, Dev) ─────────────────────────────▶ Chatbot
ChatGPT / Claude (OAuth) ──────────────────────────────────────────────────────────────▶ MCP (eigener Ingress)
Redaktion: Sitzungstausch ── Repository-Host /edu-sharing/services/boerdi/auth/session ─▶ Chatbot ─▶ MCP
```

- **Teil A (dieses Ziel):** beide Dienste über den Dienste-Proxy erreichbar.
- **Teil B (später, optional):** der Chatbot ruft den MCP selbst über den Proxy. Für das Ziel nicht
  nötig; im Cluster bleibt der direkte Weg (siehe §6).

## 2 Bestandsaufnahme

### 2.1 Chatbot – schon da

| Was | Wo |
|---|---|
| Hinter dem Proxy: Delegations-Token `bdt_…` aus `Authorization`, für alle LLM-Aufrufe des Zuges durchgereicht, nie Rückfall; automatisch erkannt (`B_API_KEY_MODE=auto`) | `services/llm_auth.py`, `api/turn_auth.py` |
| Anmeldung der Person in `WLO-Access-Block` (nicht `Authorization`) | `api/turn_auth.ACCESS_BLOCK_HEADER` |
| Betriebsanzeige (Delegation/Schlüssel/direkt), Warnungen `forward_ohne_token`, `zugangsblock_fehlt` | `services/b_api_betrieb.py`, Studio |
| Öffentliche OpenAPI unter `/openapi.json` (11 Operationen, Anzeigename, Beschreibung) mit CI-Gate | `api/openapi_public.py`, `docs/api/openapi-public.json` |
| Verlauf mit `Cache-Control: private, no-store` | `api/sessions.py:285` |
| Werte für den Proxy-Eintrag | `docs/b-api-betrieb.md` §3 |

### 2.2 Chatbot – fehlt bzw. würde Schaden anrichten

| Lücke | Folge hinter der b-api |
|---|---|
| **OpenAPI deckt das Widget nicht ab.** Es fehlen u. a. `/api/auth/abmelden`, `/api/ui/ablage*`, `/api/ui/dokumente`, `/api/ui/auftrag/stand`, `/api/ui/vorgaenge/*`, `/api/sessions/{id}` (die b-api vergibt Rechte nur für Pfade der OpenAPI) | Abmelden, Upload, Dokument-Entwurf, „Meine Vorgänge“, Auftragsstand → **403** |
| **Adresse der Person:** `TRUST_FORWARDED_FOR` ab Werk aus | alle Personen = Adresse der b-api → anonyme Drossel (120 Züge/min je Adresse), Upload-Drossel, Tausch-Drossel gelten **für alle zusammen** |
| `no-store` nur am Verlauf, nicht an „Meine Vorgänge“, Auftragsstand, Konfiguration mit Anmeldung | Risiko geteilter Antworten, falls ein Eintrag ohne `forwardDelegation` läuft |
| Widget-Datei und Begleitdateien (`/widget/…`, `/api/static/…`) | sind keine API – sollen **nicht** über den Proxy, sondern direkt bzw. per CDN/Ingress kommen |
| Ungemessen: Strom (`text/event-stream`), Multipart, `OPTIONS`/CORS an der b-api | Zug, Upload, Spracheingabe könnten scheitern |

### 2.3 MCP – siehe MCP-Plan §2

Kurz: `bdt_…` gilt dort schon als „keine Anmeldung“, eigene Kopfzeile über `WLO_AUTH_HEADER` (ab Werk
ungesetzt), OpenAPI vorhanden, Drossel je Adresse braucht `TRUST_PROXY` passend zur b-api.

### 2.4 b-api (Code `6e42873`) – was der Dienste-Proxy tut

- Rechte je Pfad/Methode **nur aus der OpenAPI des Dienstes**; der Schlüssel des Aufrufers braucht die
  Rolle des Eintrags.
- `allowedRequestHeaders` / `allowedResponseHeaders` / `allowedResponseContentTypes` (anderer Typ →
  Fehler); `responseTimeout` = Leerlauf; Strom höchstens **15 min**.
- Zugangsdaten des Aufrufers gehen nie an den Dienst; mit `forwardDelegation` ein eigenes Token
  (`bdt_…`, in `Authorization` oder `delegationHeader`).
- **GET-Antworten werden geteilt zwischengespeichert, außer bei `forwardDelegation`**; POST nie.
- Höchstens 400 laufende Proxy-/LLM-Anfragen je Instanz (darüber 503); jeder Aufruf wird gebucht.

### 2.5 Geprüft am 04.12. (Code b-api `6e42873`, Repository `maven/fixes/12.0` `b586c93`, eine Messung)

| Frage | Ergebnis | Quelle |
|---|---|---|
| CORS: kommt `WLO-Access-Block` aus dem Browser durch? | **Nein** – Vorabanfrage an b-api-Staging: `Content-Type` → 200, `WLO-Access-Block` → **403**, `X-Boerdi-Engine` → **403**. Erlaubt sind fest: `Origin`, `Content-Type`, `Accept`, `Authorization`, `X-XSRF-TOKEN`. Der b-api-Entwickler nimmt `WLO-Access-Block` bei der Übergabe auf. | gemessen; `SecurityConfig.kt` |
| CORS: welche Antwort-Kopfzeilen liest der Browser? | nur `Content-Disposition` (+ die üblichen). Das Widget liest bei uns keine eigenen Antwort-Kopfzeilen → unkritisch. | gemessen |
| Schlüssel aus dem Browser | geht nur in `Authorization: Bearer <schlüssel>` (`X-API-KEY` ist nicht in der CORS-Liste). Das Widget schickt **heute keinen Schlüssel** → BA-4 braucht ein Attribut. | `ApiKeyTokenFilter.kt`, Widget-Code |
| `X-Forwarded-For` | Die b-api setzt **keinen eigenen**; sie reicht den Kopf nur durch, wenn er in `allowedRequestHeaders` des Eintrags steht. | `ProxyService.copyHeaders` |
| B3 / `x-client-trace-id` | Werden unabhängig von der Freigabe weitergegeben (`TRACE_PROPAGATION_HEADERS`) → nicht in den Eintrag. | `ProxyService.propagateTraceHeaders` |
| Strom | ungepuffert durchgereicht (`markEventStreamUnbuffered`), höchstens 15 min. | `StreamDuration.kt` |
| Multipart | geht durch, **höchstens 10 MB Dateien je Anfrage zusammen**, im Speicher; darüber 413. | `HttpServletRequestExt.kt` |
| Andere Rümpfe | nur JSON oder Multipart; anderes (z. B. `text/plain`) scheitert. Das Widget schickt nur JSON/FormData → passt. | `readProxyBody` |
| Repository-Proxy `/edu-sharing/rest/bapi/…` | für den Chat **derzeit nicht nutzbar**, siehe §10 G-6. | `BApiProxyService.java` |

## 3 Pakete Chatbot (Teil A)

### BA-1 OpenAPI für den Proxy-Eintrag — **gebaut 04.12.** (`PROXY` in `api/openapi_public.py`, `/openapi-bapi.json`, Export + Gate, `tests/test_openapi_bapi.py`)

- Zweite Spec **`/openapi-bapi.json`** (aus der vollen Spec abgeleitet wie die öffentliche, eigenes
  CI-Gate, Export `docs/api/openapi-bapi.json`): alle Pfade, die das Widget und Gastanwendungen
  brauchen – die 11 öffentlichen plus `/api/auth/abmelden`, `/api/ui/ablage`, `/api/ui/ablage/*`,
  `/api/ui/dokumente`, `/api/ui/auftrag/stand`, `/api/ui/vorgaenge/*`, `/api/ui/themenbaum/zweig`,
  `/api/sessions/{id}` (soweit vom Widget genutzt), `/api/config/*` (öffentlich lesbar).
- Die öffentliche `/openapi.json` bleibt der Produktkatalog (Anzeigename, Beschreibung), unverändert.
- **Nie** in der Spec: Studio, `/api/admin*`, Eval, Debug, `/api/sitzung` (Tausch), Widget-Dateien.
- Test: Liste der Widget-Pfade (aus `frontend/projects/ui` gesammelt) ⊆ Spec; Verbotsliste ∩ Spec = ∅.
  Neuer Widget-Pfad ohne Eintrag → Test rot (verhindert späteres stilles 403).

### BA-2 Adresse der Person hinter der b-api — **kein Code nötig (04.12.)**

- Gemessen (Uvicorn 0.51): `FORWARDED_ALLOW_IPS` mit CIDR wertet `X-Forwarded-For` von rechts aus und nimmt den ersten nicht vertrauten Eintrag; Absender außerhalb der Liste → Verbindungsadresse. Helm setzt `10.0.0.0/8` (b-api-Pods inklusive), `TRUST_FORWARDED_FOR=false`. Das ist genau die gewünschte Regel; `TRUSTED_PROXY_CIDRS` entfällt. Die Studio-Warnung `gleiche_adresse_hinter_proxy` ist zurückgestellt (M-6 zeigt es auch).
- Ursprünglicher Entwurf (überholt):


- `TRUST_FORWARDED_FOR` ist schon da (aus). Neu: `TRUSTED_PROXY_CIDRS` (Adressen der b-api bzw. des
  Ingress); nur von dort wird `X-Forwarded-For` gelesen, sonst die Verbindungsadresse.
  Ohne Wert: Verhalten wie heute (L-1).
- Hinweis im Studio, wenn Delegationszüge kommen, aber alle dieselbe Adresse tragen
  (`gleiche_adresse_hinter_proxy`) – dann fehlt die Einstellung oder die b-api hängt nichts an.
- Test: vertrauter Absender + XFF → Adresse aus XFF; fremder Absender + XFF → Verbindungsadresse.

### BA-3 `no-store` für alle persönlichen Antworten — **als Test erledigt (04.12.)**

- Geteilt speichert die b-api nur GET. Die Proxy-Spec hat drei GET: Verlauf (trägt schon `private, no-store`), `speech/status` und `guide-mode` (für alle gleich). Statt Middleware hält `test_persoenliche_get_der_proxy_spec_tragen_no_store` die Regel fest: ein neuer GET muss eingeordnet werden.
- Ursprünglicher Entwurf (überholt):


- Middleware: Antworten auf Anfragen mit `WLO-Access-Block` oder Delegations-Token sowie alle
  `/api/ui/*`, `/api/sessions/*`, `/api/auth/*` tragen `Cache-Control: private, no-store`.
- Test je Pfadgruppe.

### BA-4 Widget mit Basisadresse der b-api — **in Arbeit (04.12.)**: Attribute `api-key` und `asset-url` (Modul-Bündel, OAuth-Rückkehrseite, Logo kommen ohne Schlüssel vom direkten Host)

- Das Widget kennt schon `api-url`. Prüfen und festhalten: Mit `api-url=https://<b-api>/api/v1/proxy/boerdi-chat`
  gehen alle Aufrufe (Strom, Upload, Sprache, Verlauf) dorthin; Widget-Datei und Begleitdateien
  weiter vom direkten Host (`widget-src` / Ingress).
- Schlüssel im Browser ist bei der b-api so vorgesehen (andere Frontends machen es; CORS `*`,
  Schlüssel mit Kostengrenze). **Neu nötig:** Widget-Attribut `api-key` (Frontend-Schlüssel der
  b-api) → `Authorization: Bearer <schlüssel>` an jedem Aufruf an `api-url` (fetch, XHR-Upload,
  Strom, Sprache). Nie an andere Hosts, nie an den Sitzungstausch (Repository-Host), nie loggen.
  Ohne Attribut: wie heute (L-1).
- Tests: Kopf nur an `api-url`; Tausch ohne `Authorization`; `WLO-Access-Block` unverändert daneben.
- Sonst kein neuer Code, wenn M-2…M-4 grün sind; sonst gezielte Nacharbeit (z. B. Zug ohne Strom).

### BA-5 Betriebsanzeige und Doku

- Studio-Karte „b-api-Betrieb“: zusätzlich Adressquelle (Verbindung/XFF) und die neue Warnung.
- `docs/b-api-betrieb.md` §3 aktualisieren (Werte unten), `docs/uebergabe-betrieb.md`, Helm-Values
  (`TRUST_FORWARDED_FOR`, `TRUSTED_PROXY_CIDRS`), Änderungsnotiz.

## 4 Proxy-Eintrag `boerdi-chat` (für den b-api-Admin)

| Feld | Wert | Warum |
|---|---|---|
| `baseUrl` | Service des Chatbots (Port 8100) | |
| `openApiPath` | `/openapi-bapi.json` (BA-1) | sonst 403 auf Widget-Pfaden |
| `pathToIgnore` | Studio-, Admin-, Eval-, Debug-Pfade, `/api/sitzung*`, `/widget/*`, `/api/static/*` | L-5, L-6 |
| `forwardDelegation` | `true`, `delegationScopes: [llm]`, `delegationLifetimeSeconds` ≥ 300 | Person für LLM; schaltet den GET-Speicher ab (L-3) |
| `responseTimeout` | ≥ 120 s | längster Zug |
| `allowedRequestHeaders` | `WLO-Access-Block`, `X-Boerdi-Engine`, `Accept-Language`, `X-Forwarded-For` | ohne `WLO-Access-Block` alle Gast (L-2); ohne XFF eine Drossel für alle (L-4). Trace-Köpfe gibt die b-api ohnehin weiter |
| CORS (global, nicht am Eintrag) | `WLO-Access-Block`, optional `X-Boerdi-Engine` in die erlaubten Kopfzeilen | sonst Vorabanfrage 403 (gemessen) |
| `allowedResponseHeaders` | `Retry-After`, `X-RateLimit-*` | für Server-Aufrufer; der Browser liest sie wegen CORS nicht |
| `allowedResponseContentTypes` | `application/json`, `text/event-stream`, `audio/mpeg`, `text/plain` | Strom, Sprache |

Bestehender Name `badboerdichat` kann bleiben; `boerdi-chat` passt zur Dienst-ID im Helm-Chart.

## 5 Messen (Staging), bevor umgestellt wird

| # | Was | Erwartung |
|---|---|---|
| M-1 | Zug über `/api/v1/proxy/boerdi-chat/api/chat/stream` mit b-api-Schlüssel | 200, Betriebsanzeige „Delegation“ |
| M-2 | Strom 40 s und 75 s | ungepuffert, nicht abgebrochen |
| M-3 | `WLO-Access-Block` kommt an (Testkonto, Kürzel/`wlo_auth_status`) | angemeldet |
| M-4 | Upload (`/api/ui/ablage/datei`, Multipart) und Spracheingabe | 200 |
| M-5 | „Meine Vorgänge“ zweier Testpersonen kurz nacheinander | je eigene Antwort |
| M-6 | `X-Forwarded-For` von der b-api: kommt die Adresse des Aufrufers an? | ja → BA-2 aktiv; nein → Frage an b-api-Team, Umstellung wartet |
| M-7 | Rückweg: Widget auf direkte Adresse zurück | sofort wie vorher |

MCP: M-1…M-7 entsprechend im MCP-Plan.

## 6 Teil B (später): Chatbot ruft den MCP über den Proxy

Für das Ziel nicht nötig. Im Cluster bleibt `MCP_SERVER_URL` auf dem internen Service. Falls später
gewollt, die Pakete (Stand vorheriger Fassung, geprüft):

- **BV-1** Erkennung per Adresse (`MCP_VIA_B_API=auto`: Pfad enthält `/api/v1/proxy/`).
- **BV-2** Kopfzeilen an einer Stelle: im Weg „b-api“ Block nur in `WLO-Access-Block`, Dienstschlüssel
  in `Authorization`, Schlüssel nur an die primäre Adresse.
- **BV-3** Eigener Dienstschlüssel `B_API_MCP_KEY` für alle MCP-Aufrufe (das Delegations-Token lebt nur
  im Zug; Hintergrundaufrufe brauchen Zugang).
- **BV-4** GET mit `ignore-caching`, falls der Eintrag nicht auf `forwardDelegation` steht.
- **BV-5** Fehlerzuordnung: 401/403 der b-api ≠ „Anmeldung abgelaufen“.
- **Ausnahmen, die direkt bleiben:** Sitzungstausch (`/auth/session`, L-6), Uploads falls M-4 scheitert.
- **Vorher messen:** Dauer je Werkzeugaufruf und je Agent-Zug, direkt gegen über die b-api – der
  Chatbot öffnet je Aufruf eine MCP-Sitzung, jede Anfrage läuft dann doppelt über einen Proxy.
- **Risiko:** Die Suche hinge an der Verfügbarkeit der b-api. Rückweg nur per Schalter, kein
  automatischer Rückfall.

## 7 Entscheide

| # | Frage | Vorschlag |
|---|---|---|
| D-1 | Zweite Spec `/openapi-bapi.json` oder die öffentliche erweitern? | **zweite Spec** – Katalog bleibt schlank, Proxy bekommt alle Widget-Pfade |
| D-2 | Name des Eintrags: `badboerdichat` behalten oder `boerdi-chat`? | `boerdi-chat` (Dienst-ID), alter Name als Übergang |
| D-3 | Widget über den Proxy (Schlüssel im Browser) oder vorerst direkt? | **über den Dienste-Proxy mit Frontend-Schlüssel** (BA-4), sobald `WLO-Access-Block` in der CORS-Liste ist und M-1…M-6 grün; bis dahin direkt. Redaktion ebenso über den Dienste-Proxy, nicht über den Repository-Proxy (G-6) |
| D-4 | Teil B (Chatbot → MCP über den Proxy) | später, nach Messung; im Cluster direkt |

## 8 Reihenfolge

1. D-1…D-4, Eintrag `boerdi-chat` und `wlo-mcp` auf Staging durch den b-api-Admin.
2. Chatbot BA-1, BA-2, BA-3 (ein Paket; Vorgabe unverändert, L-1). MCP MV-1…MV-3 parallel.
3. Messen M-1…M-7 (beide Dienste).
4. Umstellen: zuerst Gastanwendungen über den Proxy, Widget erst nach E1; Rückweg-Probe.
5. BA-4, BA-5, Doku, Review (sicherheitsrelevant → zweites Review), Suite, PR.

## 9 Warnungen

| Nr. | Risiko | Folge | Gegenmittel |
|---|---|---|---|
| W-1 | Pfad fehlt in `/openapi-bapi.json` | Funktion antwortet hinter der b-api 403 | BA-1 mit Test „Widget-Pfade ⊆ Spec“ |
| W-2 | `TRUST_FORWARDED_FOR` ohne vertraute Absender | jeder fälscht seine Adresse per XFF | BA-2: nur von `TRUSTED_PROXY_CIDRS` |
| W-3 | XFF nicht gesetzt / b-api hängt nichts an | eine Drossel für alle | M-6; Umstellung wartet; Studio-Warnung |
| W-4 | Eintrag ohne `forwardDelegation` | GET-Antworten geteilt; LLM ohne Person | §4 Pflicht, BA-3 `no-store`, M-5 |
| W-5 | `WLO-Access-Block` nicht freigegeben | angemeldete Personen still Gast | Warnung `zugangsblock_fehlt`, M-3 |
| W-6 | Studio/Admin über den Proxy erreichbar | Verwaltung von außen | `pathToIgnore` + nicht in der Spec + Studio-Schlüssel |
| W-7 | Strom > 15 min oder Multipart blockiert | Zug/Upload bricht ab | M-2, M-4; Uploads ggf. direkt |
| W-8 | b-api ausgelastet/ausgefallen | über den Proxy nichts erreichbar | direkter Eingang bleibt offen (L-7) |
| W-9 | Tausch über den Proxy | Repository-Cookie bei der b-api | L-6, `pathToIgnore` |

## 10 Bekannte Grenzen – dokumentiert, später klären

Stand 04.12. aus Code und einer Messung (§2.5). Keine davon hält Teil A auf, wenn das Widget über den
**Dienste-Proxy** geht; sie werden vor der breiten Umstellung geklärt.

| Nr. | Grenze | Wirkung | Kritisch? | Klären mit / wie |
|---|---|---|---|---|
| G-1 | Upload über die b-api: **10 MB Dateien je Anfrage**, im Speicher der b-api | Unsere Vorgabe `max_mb` = 10 (passt knapp), Studio erlaubt bis 25 → darüber 413 von der b-api statt unserer Meldung; Sprache bis 10 MB ebenso grenzwertig | mittel | b-api-Entwickler: Grenze je Eintrag einstellbar? Sonst Studio-Höchstwert hinter der b-api auf 10 begrenzen bzw. Hinweis; M-4 mit 9- und 11-MB-Datei |
| G-2 | Strom höchstens **15 min** | Lange Abläufe mit offenem Strom brechen ab | niedrig (Züge sind kürzer) | M-2; langes Warten läuft über Stand-Abfragen, nicht über den Strom |
| G-3 | `X-Forwarded-For` nur, wenn freigegeben; Inhalt hängt vom Ingress der b-api ab | ohne → eine Drossel für alle Personen | **hoch** bis gemessen | Eintrag (§4) + M-6; BA-2 vertraut nur der b-api. Offen (b-api-Entwickler): überschreibt bzw. ergänzt Ingress/Istio der b-api ein vom Client mitgeschicktes XFF? Sonst fälschbar – in wlo-dev prüfen; BA-2 nimmt deshalb nur den **rechten** Eintrag |
| G-4 | Frontend-Schlüssel mit Tages-/Wochen-Kostengrenze; jeder Aufruf gebucht | Grenze erschöpft → Chat für **alle** über diesen Schlüssel aus | **hoch** im Betrieb | Wer vergibt den Schlüssel, welche Grenze, wer wird gewarnt? Rückweg = direkte Adresse (L-7) |
| G-5 | Höchstens 400 laufende Anfragen je b-api-Instanz, offene Ströme zählen mit | unter Last 503 für Chat und andere b-api-Kunden | mittel | Lasttest (startet der Nutzer) mit dem b-api-Team abstimmen |
| G-6 | **Repository-Proxy** (`/edu-sharing/rest/bapi/…`) taugt nicht für den Chat: Strom nur bei exakt `text/event-stream` (wir senden `; charset=utf-8`) und Antwort wird vor dem Streamen geschlossen; POST/PUT nur JSON (Upload 415); `callTimeout` 60 s für den ganzen Aufruf; Antwort-Kopfzeilen gehen verloren; in **11.0** wird zudem jede Antwort als `text/event-stream` ausgeliefert (in 12.0 behoben), kein PATCH | Chat in der Redaktion über diesen Weg: Antwort gesammelt/leer, Upload unmöglich | **hoch**, falls dieser Weg gewollt | edu-sharing-Entwickler – nur nötig, wenn die Redaktion über den Repository-Proxy soll; sonst Dienste-Proxy direkt (D-3) |
| G-9 | **WLO-Repository 11.0 signiert die Person nicht** (`RequestUserSigner` fehlt in wlo, schickt `X-Edu-User-Id`) → die b-api lehnt jede Anfrage über den Repository-Proxy mit 403 `EDU_USER_NOT_VERIFIED` ab (Rückmeldung b-api-Entwickler 04.12.) | Weg über `/edu-sharing/rest/bapi` in WLO derzeit ganz zu – betrifft auch Flows des MCP über den Repository-Proxy | **hoch** für diesen Weg; unser Widget ist nicht betroffen (ruft den Dienste-Proxy direkt) | edu-sharing/WLO-Team: signiertes Verfahren nach WLO 11.0 bringen |
| G-10 | Frontend-Schlüssel ist öffentlich; Schutz nur über Rolle + Kostengrenze | Missbrauch verbraucht die Grenze (→ G-4) | mittel | Rolle nur `boerdi-chat` (+ nichts sonst), Grenze mit b-api-Team |
| G-7 | Rümpfe nur JSON oder Multipart (Multipart ohne `Content-Length` → 411; Browser-FormData setzt sie) | ein künftiger Pfad mit anderem Rumpf scheitert | niedrig | Test in BA-1: Widget-Aufrufe nur JSON/FormData |
| G-8 | GET-Antworten werden geteilt gespeichert, wenn ein Eintrag ohne `forwardDelegation` läuft | fremde persönliche Antworten möglich | **hoch**, falls falsch eingetragen | §4 Pflicht + BA-3 `no-store` + M-5 |
