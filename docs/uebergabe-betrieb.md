# Übergabe an den Betrieb (Team 6)

Stand: Paket 18, 2026-10-28 (zuerst Paket 17, 2026-10-20); §5, §11 und §13 nachgezogen für die Pakete D, K und U (2026-11-19). Beantwortet die Checkliste „Übergabepaket“ des Leitfadens für Team 6, Punkt für Punkt. Wo eine Datei die Einzelheiten trägt und von einem Test aktuell gehalten wird, steht hier nur der Verweis.

**Kurzfassung:** [Service-Steckbrief](steckbrief-uebergabe.md) (Jira [GEN-329](https://edu-sharing.atlassian.net/browse/GEN-329)). **Offen, vom Nutzer einzutragen:** Wartungsverantwortung (§15), Abnahme des Beschreibungstexts der Spec (§2), Abstimmung SSE mit Wolli (§4). **Offen, technisch:** Ressourcen-Messung (§10).

## 1 Repository, CI und Images

- **Repository:** `github.com/janschachtschabel/edu-chatbot-sc` (privat — Zugang für T6 einrichten).
- **Images:** Registry `ghcr.io/janschachtschabel/edu-chatbot-sc` (privat — Pull-Zugang für T6
  einrichten; die Sichtbarkeit des Pakets ist eine eigene Einstellung neben der des Repos).
- **CI:**
  - `ci.yml`: Lint, Tests, Lizenz-Gate, `pip-audit`, OpenAPI-Gate, Chart-Prüfung (`helm`).
  - `image.yml`: Build, Smoke mit Postgres und Valkey (beide Ports, `/ready`), Veröffentlichung erst nach grünem `ci`.
- **Image-Marken:**

| Marke | Wofür |
|---|---|
| `sha-<7>` | unveränderlich, für Deploys |
| `<Tag>` | SemVer ab `0.6.0`, für Produktion |
| `latest` | nur die Spitze von `main`, für Staging |

- **Image:**
  - dreistufig (Node-Build, uv-Build, `python:3.12-slim`)
  - läuft nicht als root (uid 1000)
  - ohne Daten und Modelle (§12)
- **GitLab** (`projects/wlo/wlo-chatbot-platform-v2`): Release-Spiegel, später Entwicklungsort. Die
  `.gitlab-ci.yml` in der Wurzel führt dieselben Prüfungen wie GitHub aus (Backend mit Postgres-Dienst,
  Lizenzen + pip-audit, Frontend inkl. E2E, Beispiel-Plugin, Chart) und baut das Image mit Smoke-Test;
  gepusht wird nur auf `main` (`:main`) und bei Release-Tags (`:<version>`). Das Image entsteht erst,
  wenn alle Test-Jobs grün sind. Ein Test
  (`test_gitlab_ci_fuehrt_dieselben_frontend_schritte_wie_github`) hält die Frontend-Schritte gleich.
  Noch offen: delete-pod und
  Chart-Upload (Block in `deploy/gitlab-ci.yml`, nach Klärung von Agent, Namespace, Chart-Ablage, §1a).

## 1a Helm-Chart (`deploy/helm/boerdi-chat`)

Seit Plan 2026-12-03 nach den Deployment-Vorgaben der IT (02.12.2026) und dem Muster-Chart; bis 0.8.3
gab es nur Beispiel-Values (`deploy/helm/values.example.yaml`, entfallen).

- **Dienst-ID** `boerdi-chat`: Chart, `nameOverride`, OpenTelemetry-`service.name`, Feld `service` der
  JSON-Logs. Abweichend (nicht in diesem Repository): Proxy-Eintrag der b-api `badboerdichat`, Image
  `wlo-chatbot-platform-v2`.
- **Common Lib** `edu_sharing-community-common-lib` 1.x (gerade 1.3.1): Namen, Labels, Image-Präfix,
  NetworkPolicy. Vor `lint`/`template`/`package`: `helm dependency update deploy/helm/boerdi-chat`
  (`charts/` ist nicht versioniert, `Chart.lock` schon).
- **Ohne eigene Values ausrollbar:** `helm install boerdi-chat deploy/helm/boerdi-chat` rendert
  ConfigMap, Deployment und Service. Der Pod startet erst, wenn `config.existingSecret` ein Secret
  mit `DATABASE_URL` nennt (Schlüssel: `config.secretKeys`); ohne Datenbank bricht der Start ab
  (CrashLoopBackOff). Mit Secret läuft auch der Migrations-Job.
- **Image:** `global.image.registry`/`repository` wie die IT (`docker.edu-sharing.com`, `community`), lokal
  `image.repository: projects/wlo`, `image.name: wlo-chatbot-platform-v2`; `image.tag: ""` = `appVersion`;
  `global.image.pullPolicy: Always`. Für GHCR: `image.registry=ghcr.io`, `image.repository=janschachtschabel`,
  `image.name=edu-chatbot-sc` (privat: `global.image.pullSecrets`).
- **Version:** `version` = `appVersion` = Release (ein Test hält beide gleich); Branch-Charts baut die CI
  als `0.0.0-<slug>` mit `appVersion` = Slug.
- **Ports:** Service `ClusterIP`, `http-api` 8100 (fest im Image) und `http-management` 8101
  (`INTERNAL_PORT` setzt das Chart). Proben am Port `management`: Startup und Liveness `/health`,
  Readiness `/ready` (prüft nur die eigene Datenbank, Frist 2 s).
- **Konfiguration:** `config.env` (Name → Wert, leer = Vorgabe im Code) als ConfigMap; neue Werte starten
  die Pods über `checksum/configmap-env` neu. Secrets nur per Name (`config.existingSecret`).
- **Migrationen:** Helm-Hook-Job `pre-install,pre-upgrade` (`alembic upgrade head && boerdi import-config
  --werksabgleich`) mit dem Secret und `LLM_PROVIDER`, `LLM_EMBED_MODEL`, `EMBED_DIM` aus `config.env`
  (Migration 0001 legt `vector(dim)` danach an); einer je Release.
- **Werte in `config.env` in Anführungszeichen** schreiben; unquotierte ganze Zahlen rendert das Chart
  zwar ohne Exponent, Text bleibt aber eindeutiger.
- **Abschaltbar, ab Werk aus:**

| Schalter | Wirkung |
|---|---|
| `ingress.enabled` + `ingress.hosts` | Ingress nur auf den API-Port, Annotationen für SSE und Uploads vorbelegt (§4); ohne Hosts eine Regel ohne Host; mit Istio ohne Wirkung |
| `global.cluster.networkPolicy.enabled` (oder `networkPolicy.enabled`) | NetworkPolicy aus der Lib: API von `networkPolicy.clients` (`[bildungs-api]`) und mit Ingress vom Ingress-Controller, `management` nur vom Monitoring |
| `networkPolicy.fromIngressController` | Ingress-Controller ohne eigenen Ingress, etwa für `deploy/helm/boerdi-session-ingress` |
| `global.metrics.servicemonitor.enabled` | ServiceMonitor auf `http-management` `/metrics` (nur mit `monitoring.coreos.com/v1`) |
| `global.metrics.rules.enabled` | PrometheusRule, Regeln einzeln unter `config.metrics.rules.<regel>` (§6); nur zusammen mit `global.metrics.servicemonitor.enabled` (die Regeln filtern auf dessen Labels) |
| `valkey.enabled` | mitgeliefertes Valkey (ohne Persistenz); setzt `RATE_LIMIT_STORAGE_URI`, Pflicht ab 2 Pods |
| `rerankerModels.persistence.enabled` | Volume für das Reranker-Modell (§12) |
| `global.cluster.pdb.enabled` | PodDisruptionBudget (nur mit `replicaCount` > 1) |

- **Nicht mitgeliefert:** Postgres (geteilte Instanz über `DATABASE_URL`; für einen Host `deploy/compose.prod.yml`).
- **Testen ohne Ingress:** `kubectl -n <namespace> port-forward svc/boerdi-chat 8100:8100`.
- **Prüfen** (CI-Job `helm` in `ci.yml`, Wächter `backend/tests/test_helm_values.py`): `helm lint --strict`,
  `helm template` ohne Values und mit allen Schaltern (`--api-versions monitoring.coreos.com/v1`).
- **Autodeploy (GitLab, nur Staging):** Push auf `main` → Image `:main` → delete-pod mit
  `^boerdi-chat-[0-9a-f]+-[0-9a-z]+$` (trifft weder Valkey noch den Job) → Pods ziehen wegen `Always`
  neu. Voraussetzung: das Staging-Release läuft mit `image.tag=main` (oder dem Branch-Chart
  `0.0.0-main`). **delete-pod führt keine Migration aus:** Erstinstallation, Chart-Änderungen, neue
  Alembic-Migrationen und neue Werksfassungen im Seed brauchen `helm upgrade` (der Hook-Job läuft nur
  dort). Produktion nur mit Release-Tag.

## 2 OpenAPI

| | Ort |
|---|---|
| Öffentliche Spec (Chat-API) | `GET /openapi.json` am öffentlichen Port · Datei `docs/api/openapi-public.json` |
| Volle Spec (mit Studio/Verwaltung) | `GET /openapi-full.json` am internen Port · Datei `docs/api/openapi-v1.json` (eingefrorener Vertrag) |

- **Herkunft:** Beide Specs werden aus dem Code erzeugt (FastAPI). Ein CI-Gate prüft sie gegen die Dateien (`scripts/export_openapi.py --check`).
- **Anzeigename:** „BOERDi – Chatbot von WirLernenOnline“.
- **Beschreibungstext:** „BOERDi hilft beim Finden und Nutzen offener Bildungsinhalte von WirLernenOnline: Fragen stellen, passende Materialien, Themenseiten und Sammlungen erhalten, Inhalte zusammenfassen lassen.“ *(Entwurf, Abnahme Nutzer)*
- **Inhalt der öffentlichen Spec** (9 Operationen):
  - Chat (auch als Strom)
  - Agent für Gastanwendungen (auch als Strom)
  - Sprache (Status, Transkription, Sprachausgabe)
  - Verlauf einer Sitzung
  - Lotsen-Modus

## 3 Ports und auszublendende Pfade

| Port | Inhalt | Ingress |
|---|---|---|
| 8100 (öffentlich) | Widget, Chat, Agent, Sprache, Studio (hinter Login) | ja |
| 8101 (`INTERNAL_PORT`) | `/health` (Liveness, ohne DB), `/ready` (Readiness: Start fertig, Postgres antwortet, kein Herunterfahren), `/metrics`, `/openapi-full.json` | **nein** |

Im Cluster erreicht jeder Pod den Port 8101 (`/metrics`, volle Spec). Empfehlung: eine NetworkPolicy, die 8101 nur für Kubelet und den Prometheus-Namensraum öffnet.

- **Auszublenden am öffentlichen Port:** `/health`. Er liefert nur `{"status":"ok"}` und bleibt für ältere Proben bestehen.
- **`/api/health`:** braucht seit Paket 17 den Studio-Schlüssel.
- **Ein Prozess, zwei Server:** Einstieg ist `python -m boerdi.serve`.

## 4 Header, Content-Types, Antwortzeiten

**Eingehende Header** (alle optional):

| Header | Wofür |
|---|---|
| `Authorization: Bearer bdt_…` bzw. `Bearer <key>` | Delegations-Token bzw. (ältere Proxy-Einträge) Schlüssel vom b-api-Proxy (§5) |
| `WLO-Access-Block` | persönliche WLO-Anmeldung für den MCP-Server. Hinter dem b-api-Proxy muss er durchkommen (§5) |
| `X-Boerdi-Engine` | Maschine wählen (`agent`/`pattern`) |
| `Accept-Language` | Sprache |
| `x-client-trace-id` bzw. B3 | Trace-ID (§7) |
| Cookie `boerdi_studio_auth`, `X-Studio-Key` | nur Studio |

**Ausgehende Header:**
- `Retry-After` bei 429.
- Sicherheitsköpfe: nosniff, Referrer-Policy, X-Frame-Options, HSTS, CSP am Studio.
- An den Strömen: `Cache-Control: no-cache, no-transform` und `X-Accel-Buffering: no` — für die
  Abstimmung mit Wolli wichtig (Pufferung im Proxy aus).
- Sonst keine.

**Content-Types:**

| Typ | Wo | Hinweis |
|---|---|---|
| `application/json` | Standard | |
| `text/event-stream` | `/api/chat/stream`, `/api/agent/stream` | **mit Wolli abstimmen**: Pufferung aus, Keepalive alle 10 s |
| `audio/mpeg` | Sprachausgabe | |
| `multipart/form-data` | Sprach-Upload; Upload-Feld (`/api/ui/dokumente`, `/api/ui/ablage/datei`); Studio: RAG-/Konfig-Upload | |
| JS/HTML | Widget-Dateien und Studio-Oberfläche | |
| ZIP/Markdown | Studio-Downloads | |

**Antwortzeiten:**
- Ein Zug dauert im Median 6,8 s (Agent) bzw. 9,1 s (Muster) — Messung 2026-10-01 (Plan Tempo-Kette).
- p95 liegt bis etwa 37 s — Messung 2026-09-27 (Golden-Läufe, E-5).
- Die LLM-Frist beträgt 75 s (`LLM_READ_TIMEOUT`).
- Empfehlung für Proxy und Ingress: Lese-Timeout 120 s.
- Rumpf-Grenzen der App (`api/body_limit`): Chat und Agent 2 MiB, Spracheingabe 11 MiB,
  Wiederherstellen und Werks-Upload 151 MiB, sonst 16 MiB. Der Ingress muss die größte
  durchlassen (Values: `proxy-body-size: 160m`; ingress-nginx deckelt sonst auf 1 MiB).
- Uvicorn hält leere Verbindungen 120 s offen — länger als der Ingress, damit dieser keine
  Anfrage auf eine gerade schließende Verbindung schickt.

**Lange Läufe:**
- Evaluation und Lasttest sind Jobs: Start, Lauf-ID, Status, Abbruch.
- Der RAG-Import (nur Studio) blockiert für die Dauer der Umwandlung.

## 5 B-API-Integration und Authentifizierung

Einzelheiten zu Betriebsarten, Rückfall-Regeln, Admin-Liste und Fehlerzuordnung:
[`b-api-betrieb.md`](b-api-betrieb.md) (Stand Pakete D und K, 2026-11-19).

**Variante A (Standard, hinter dem b-api-Proxy).**
- **Auth (seit Paket D):** Der Proxy-Dienst `badboerdichat` ist mit `forwardDelegation` eingetragen.
  Jede Anfrage trägt ein **Delegations-Token** `Authorization: Bearer bdt_…` (verschlüsselt, Länge
  unbekannt; angenommen werden 8–8192 sichtbare Zeichen). Chat, Agent und Sprache reichen es für
  **alle** LLM-Aufrufe des Zuges unverändert durch: Chat, Strom, Klassifikation, Moderation,
  Einbettung, Sprache.
  - Es gilt nur, solange die Anfrage läuft. Legt der Client auf, endet der Zug vor dem nächsten
    b-api-Aufruf und speichert, was da ist.
  - **Mit Delegation nie Rückfall auf `B_API_KEY`**: Ein unbrauchbares oder beendetes Token führt zu
    keinem Aufruf; die Person liest „Deine Anmeldung auf der Seite ist abgelaufen …“.
  - Das Token deckt keine Jobs. Kestra-Flows, die ins Repository schreiben, startet der WLO-MCP
    über den Proxy des Repositorys (`/rest/bapi/**`) mit der Anmeldung der Person (siehe unten,
    „Kestra über den MCP“).
  - Ältere Einträge mit `forwardApiKey` (Schlüssel statt Token) nimmt der Chatbot weiter an.
- **Ein Header:** Hinaus geht genau dieser eine Kopf, nie `X-API-KEY` daneben, nie `X-Edu-User-Id`
  (abgeschafft). Er wird nie geloggt oder gespeichert.
- **Schalter `B_API_KEY_MODE`:** `auto` (Vorgabe: Kopf, sonst `B_API_KEY`), `static` (immer
  `B_API_KEY`, Kopf zählt nicht), `forward` (jeder Zug braucht den Kopf, sonst 401 — für eine
  Anlage nur hinter dem Proxy; **mit `forwardDelegation` empfohlen**, sonst liefe ein Zug ohne Kopf
  still ohne Person unter `B_API_KEY`). Hintergrundläufe nehmen immer `B_API_KEY`; Studio-Proben und
  Züge mit gültigem Studio-Schlüssel (Evaluation, Lasttest) sind auch unter `forward` frei.
  `forward` verlangt einen Schlüssel, prüft ihn aber nicht (das tut die b-api); nur `static`
  schließt beliebige Schlüssel direkter Aufrufer aus. Im reinen Entwicklungsmodus
  (`BOERDI_ALLOW_OPEN_ADMIN` ohne Studio-Passwort und ohne `STUDIO_API_KEY`) zählt jeder Zug
  über das Studio als Probe und bucht auf `B_API_KEY` — der Modus gehört nie auf einen
  erreichbaren Server.
- **Proxy-Eintrag (Admin-Liste, `b-api-betrieb.md` §3):** `forwardDelegation: true`,
  `delegationScopes: [llm]`, `delegationLifetimeSeconds` ≥ 300, `responseTimeout` ≥ 120 s,
  `allowedResponseContentTypes` mit `text/event-stream`, `pathToIgnore` für Studio-, Admin-, Eval-
  und Debug-Pfade.
- **Kopfzeilen am Proxy freigeben:** Der Proxy-Eintrag muss diese Kopfzeilen des Browsers
  durchlassen (`allowedRequestHeaders`): `WLO-Access-Block`, `X-Boerdi-Engine`,
  `Accept-Language`, `x-client-trace-id` und die B3-Köpfe. Ohne `WLO-Access-Block` arbeitet jede angemeldete Person still als Gast:
  Der Block der Anmeldung reist in dieser Kopfzeile, weil `Authorization` vom Schlüssel der
  b-api belegt ist. Nicht jeder Abruf mit Block hat einen JSON-Körper (der Verlauf ist ein GET,
  der Upload ein Formular); ein Feld im Körper trüge ihn dort nicht. Mit dem b-api-Team klären: die Freigabe, die
  Vorabfrage des Browsers (`OPTIONS`) und dass der Strom (`text/event-stream`) ungepuffert
  durchgeht.
- **Studio-Proxy:** Er reicht ihn nie durch.
- **Betriebsanzeige (Paket N1):** Welche Art zuletzt bei einem Nutzerzug galt (Delegation,
  durchgereichter Schlüssel, direkt), zeigt das Studio in der Statusleiste der Übersicht und
  `/api/health` (Studio-Schlüssel) im Feld `b_api` — Art, Zeit (`zuletzt_am`), `B_API_KEY_MODE`,
  Zahl der 401 unter `forward` (`abgewiesen`) und Warnungen
  (`forward_ohne_token`, `zugangsblock_fehlt`), nie Werte. Je Prozess, nicht über alle Kopien;
  das offene `/health` bleibt ohne diese Angabe. Einzelheiten: `b-api-betrieb.md` §1.
- **Rechte des virtuellen Schlüssels:**
  - Chat und Responses mit `gpt-6-luna` bzw. der Route
  - Moderation (`omni-moderation-latest`)
  - Einbettungen (`text-embedding-3-small`)
  - Audio nur bei `B_API_AUDIO=1`
  - **nicht** `LLM_ROUTE_MANAGE`
- **Modell-Routing:**
  - Eine Route je Dienst, `B_API_ROUTE=<name>`. Sie darf nur Modelle **einer** Familie bündeln. Empfehlung: `gpt-6-luna` (Priorität 0), `gpt-5.6-luna` (Priorität 1).
  - `LLM_CHAT_MODEL` bleibt das Modell, dessen Parameter und Preis gelten.
  - Reihenfolge: erst die Route anlegen, dann die Variable setzen.
  - Einzelheiten: `deploy/README.md`, Abschnitt „Auf eine Route des b-api-Routers umstellen“.
- **Deployment:** `B_API_BASE_URL` muss das Deployment des Proxys nennen (Prod-Proxy → Prod-Adresse).
- **Drosselung hinter dem Proxy:** Die Chat-Drosselung zählt je IP. Die Adresse bestimmt Uvicorn
  aus `X-Forwarded-For` — aber nur, wenn die Anfrage von einer Adresse in `FORWARDED_ALLOW_IPS`
  kommt (in Kubernetes die Pod-CIDR des Ingress; `*` heißt „jedem glauben“ und passt nur, wenn
  8100 allein über den Ingress erreichbar ist). `TRUST_FORWARDED_FOR` bleibt `false`. Reicht der
  b-api-Proxy die Nutzer-Adresse nicht weiter, teilen sich seine Nutzer ein Limit — mit dem
  b-api-Team klären, was der Proxy weitergibt.

**Kestra über den MCP (Paket K).**
- Ein Ablauf-Schritt mit `repo_schreibt` (ab Werk der Metadaten-Flow
  `edusharing.chatbot/node-metadata-write` im Ablauf „Themenbaum erstellen“) startet nur über die
  MCP-Werkzeuge `wlo_start_flow`, `wlo_flow_status`, `wlo_cancel_flow`. Der MCP ruft
  `{WLO_REPOSITORY_URL}/rest/bapi/api/v1/jobs/…`; das Repository setzt seinen Schlüssel und eine
  signierte Assertion für die Person. Beim Chatbot gibt es dafür **keine neue Variable** und keine
  Migration.
- **Am MCP** (setzt das MCP-Team): Der MCP erkennt den b-api-Proxy des Repositorys beim Start selbst
  und bietet dann die Flow-Werkzeuge an; `WLO_BAPI_VIA_REPOSITORY=1` bzw. `0` legt es fest, statt zu
  erkennen. `WLO_BAPI_FLOWS` schränkt die startbaren Flows nur ein (`node-metadata-write` ist ab Werk
  startbar). Auf Staging ist nichts zu setzen.
- **Am Chatbot:** Der Flow muss zusätzlich im Studio freigegeben sein („Abläufe → Kestra-Flows
  freigeben“; `B_API_JOBS_FLOWS` ist die Obergrenze, ohne beides gilt die Werksvorgabe
  `node-metadata-write`), und der Ablauf-Schritt braucht `repo_schreibt`.
- **Ein neuer Flow** braucht vier Stellen, in dieser Reihenfolge (`ablaeufe.md`, „Kestra-Flows
  freigeben“):
  1. b-api: Labels und Input am Flow, Rolle am Schlüssel des Repositorys.
  2. MCP: Eintrag in `WLO_BAPI_FLOWS` (nur für schreibende Flows; ohne die Variable ist nur
     `node-metadata-write` startbar).
  3. Studio: „Freigegebene Flows“ und, wenn der Flow schreibt, „Davon: schreiben ins Repository“
     (Paket G, 20.11.; ohne Migration, ohne neue Variable).
  4. Ablauf: Schritt `auftrag`, bei einem schreibenden Flow mit `repo_schreibt`.
- **Bei der b-api** (Admin): Der Schlüssel des Repositorys braucht die Rolle `JOBS` (bzw.
  `JOB_RUN_EDUSHARING_CHATBOT_NODE-METADATA-WRITE`) sowie `EDU_SHARING_REPO_READ` und
  `EDU_SHARING_REPO_WRITE`; der Flow die Labels `bapi.expose`, `bapi.scopes` und den Input
  `bapi_token` (`b-api-betrieb.md` §3).
- Nach einem Neustart des MCP fehlen die Werkzeuge Sekunden bis Minuten. Der Chatbot holt die
  Werkzeugliste nach „unbekanntes Werkzeug“ sofort neu (höchstens alle 20 s), sonst alle 5 Minuten;
  die Person liest „gleich noch einmal“.
- Der Flow-Katalog im Studio fragt weiter über `B_API_KEY` (das Studio hat keine Person).

**Variante B (direkt).**
- `B_API_KEY` (bzw. `OPENAI_API_KEY`) aus der Umgebung ist der Rückfall: für Direktaufrufe und für alle Hintergrundläufe (Eval, Lasttest, RAG-Import, Vorwärmung, Flow-Katalog des Studios). Mit einem Delegations-Token im Zug gilt er nie. Der Master-Skill-Abruf ist ein MCP-Aufruf und nutzt `MCP_AUTH_TOKEN`.
- Aufträge über den Direktweg der b-api gehen nur für Schritte ohne `repo_schreibt` und nur mit dem durchgereichten Schlüssel der Person (nie `B_API_KEY` aller, nie bei Delegation).
- Der Chat ist öffentlich und anonym, gedrosselt per IP (`RATE_LIMIT_*`).
- Das Studio verlangt Passwort bzw. `STUDIO_API_KEY`.
- Der Agent-Endpunkt verlangt eine persönliche WLO-Anmeldung oder den Studio-Schlüssel.

## 6 Monitoring

- **Endpunkt:** `/metrics` am internen Port (`prometheus-client`). Er liefert die Basis-Metriken (Prozess, Python, GC) und diese Applikationsmetriken:

| Metrik | Labels |
|---|---|
| `boerdi_http_requests_total` | route (Pfad-Vorlage), method, status |
| `boerdi_http_request_duration_seconds` | route, method |
| `boerdi_http_requests_in_progress` | – (überwiegend offene Zug-Ströme) |
| `boerdi_turns_total` | engine |
| `boerdi_llm_calls_total` | phase, outcome (ok/fehler/abbruch/ausgelastet — kein LLM-Platz binnen `LLM_SLOT_WAIT_S`) |
| `boerdi_llm_call_duration_seconds` | phase |
| `boerdi_mcp_calls_total` | server, outcome (ok/tool/transport/timeout/auth) |
| `boerdi_mcp_call_duration_seconds` | server |
| `boerdi_safety_stage_total` | stage (`openai_moderation` = Chat-Züge, `llm_legal`, `dokument_aufnahme` = Moderation beim Hochladen eines Dokuments, `strukturentwurf_auszug` = kurze Texte eines Themenbaum-Entwurfs (Namen, Angaben, Überschriften; Name aus dem alten Verfahren beibehalten), `strukturentwurf_ganztext` = Dokumenttexte eines Entwurfs in Stücken, `auftrag_datei` = Moderation einer geholten Datei eines Auftrags (K2d-2) — die vier letzten sieht der Alarm auf `openai_moderation` nicht), outcome (ok/fehler/keine_zugangsdaten/teilweise/ausgelastet) |
| `boerdi_llm_schluessel_abgelehnt_total` | anbieter, quelle (`b_api_key`/`openai_api_key`/`weitergereicht`) — der Anbieter weist den Schlüssel ab (401), Paket 18F |
| `boerdi_llm_platz_frist_total` | – Chat-Aufrufe ohne LLM-Platz binnen `LLM_SLOT_WAIT_S` („ausgelastet“), Paket 18F |
| `boerdi_build_info` | version |

- **Alarmregeln:** im Chart (`global.metrics.rules.enabled`, je Regel `config.metrics.rules.<regel>` mit
  `enabled`, `for`, `labels`, auf den eigenen Namespace begrenzt), dazu `serviceDown` aus dem Muster der IT:
  - 5xx-Quote
  - LLM-Fehlerquote
  - p95 der Züge
  - MCP-Transportfehler
  - Moderationsausfall (mehr als die Hälfte scheitert, Paket 18A)
  - abgelehnter eigener LLM-Schlüssel (`llmKeyRejected`, sofort; ein
    weitergereichter Schlüssel ist der des Aufrufers und alarmiert nicht, Paket 18F)
  - ausgelastete Züge (`llmSaturated`, Paket 18F)
- **Synthetischer Verkehr zählt mit:** Lasttest (im Prozess) und Evaluation (über die
  Loopback-Adresse) laufen durch dieselben Zähler wie echte Nutzer, ohne eigenes Label.
  Während eines Laufs können die Alarme feuern; beides startet nur die Redaktion im Studio.

## 7 Logging und Tracing

- **Ausgabe:** stdout, keine Dateien.
- **Format:** `LOG_FORMAT=json` (eine Zeile je Eintrag: `time` UTC, `level`, `service` (Dienst-ID `boerdi-chat`), `logger`, `message`, `trace_id`, ggf. `exc`; Ereigniszeilen wie `zugriff` und `mcp_aufruf` zusätzlich `event` und `fields`) oder `text`.
- **Level:** `LOG_LEVEL`.
- **Trace-ID:**
  - **Quelle**, in dieser Reihenfolge: `x-client-trace-id`, sonst `X-B3-TraceId`/`b3`, sonst neu erzeugt. Eine ID, deren Anfang als Fehlernummer nichts taugt (nur Nullen, vorn kein Buchstabe und keine Ziffer), zählt als nicht mitgeschickt; eine auf 32 Zeichen aufgefüllte 64-Bit-B3-ID gilt in ihrer kurzen Form (16 Zeichen). Ein fester Vorsatz des Aufrufers (`dienst-<uuid>`) gäbe allen seinen Zügen dieselbe Nummer — solche IDs mit Team 6 abstimmen.
  - **Wo sie steht:** in jeder Logzeile der Anfrage, auch in der Zugriffszeile, und seit Paket 18C/D an jeder gespeicherten Nachricht (Suche im Studio per Präfix, `GET /api/sessions/zug/{nummer}`).
  - **Fehlernummer:** Fehlerblasen nennen statt der Fehlerklasse die ersten 12 Zeichen der Trace-ID („Fehlernummer: 4f2a9c01d3b7“), auch im Widget, wenn der Strom scheitert. Meldet jemand eine Nummer: im Studio unter „Sessions“ ins Feld „Fehlernummer“ — der Verlauf öffnet sich an der Antwort samt Zugakte; im Log steht dieselbe ID in jeder Zeile der Anfrage.
  - **Wohin sie geht:** an die b-api und den WLO-MCP-Server als `x-client-trace-id`; B3 (`X-B3-TraceId` in Kleinbuchstaben, neue `X-B3-SpanId`) nur, wenn die ID eine gültige B3-ID ist (16 oder 32 Hex-Zeichen). Nicht an OpenAI direkt und nicht an fremde MCP-Server. Nicht zurück an den Client.
- **Inhalte (Paket 18C/D):**
  - Das Log enthält keine Nachrichten, Antworten, Themen oder Suchbegriffe — nur ihre Länge —, Sitzungen nur als Kurzkennung, Werkzeugargumente nur mit Filterwerten, keine IP.
  - Die Zugriffszeile `zugriff` nennt Methode, Pfad-Vorlage, Status und Dauer; Dateien und `/health` nur auf DEBUG. Uvicorns Zugriffszeile ist aus.
  - Fremd-Logger gedeckelt (LiteLLM, OpenAI, MCP samt Logger „client“, httpx/httpcore, SQLAlchemy auf WARNING, slowapi auf ERROR, instructor auf CRITICAL — er schreibt den Anbietertext auf ERROR); LiteLLM ohne eigenen Handler; Zeilen, die das MCP-SDK über die Wurzel schreibt, nur mit Satzanfang und Ort (ohne Doppelpunkt nur der Ort), unter WARNING verworfen.
  - Den Inhalt eines Zugs zeigt das Studio (Gesprächsverlauf mit Zugakte), gefunden über die Trace-ID.
  - **Antworten:** öffentlich nur der Teil `ui`; den Debug-Block (Persona, Signale, Spur, Kosten) und im Verlauf die Trace-ID je Nachricht bekommt nur die Anlage selbst — Studio-Proxy, gültiger `X-Studio-Key`, reiner Entwicklungsmodus. Evaluation, Golden-Läufe und Lasttest schicken dafür `STUDIO_API_KEY`; ohne ihn fehlen Muster, Werkzeuge und Spur im Bericht (der Lauf warnt).
  - **`LOG_CONTENT=true`** (Vorgabe aus) mit `LOG_LEVEL=DEBUG`: Werkzeugargumente und die Protokolle von LiteLLM, OpenAI-SDK und MCP-Client auf DEBUG — nur für eine akute Analyse; der Start warnt. Schon mit `LOG_LEVEL=INFO` öffnet der Schalter die Fremd-Logger: instructor-Fehler (ERROR) und LiteLLM-Warnungen können dann den Anbietertext samt Eingabe tragen, und die Zeilen des MCP-SDK über die Wurzel kommen ungekürzt.
  - Datenbankfehler ohne Parameterwerte (`hide_parameters`); Postgres-`DETAIL:` und Pydantic-`input_value=` werden beim Formatieren geschwärzt (Meldung und Traceback); Prüffehler nur mit Ort und Art.
- **Optional:** OpenTelemetry-Traces mit `OTEL_EXPORTER_OTLP_ENDPOINT`; Pfade mit Sitzungs-ID (`/api/sessions/…`, `/studio/api/sessions/…`, `/api/usage/session/…`) werden nicht gemessen. Server-Spans tragen keine IP, keinen User-Agent und keinen Abfrage-Teil, Ausnahmen nur ihre Art (Paket 18G), und statt des Pfads die Routen-Vorlage (Paket 19). `traceparent` geht nur an die b-api und den eigenen MCP-Server.
- **Zugriffslog des Ingress (Paket 19, H-1):** Der Pfad trägt die Sitzungs-ID (`GET /api/sessions/bb-<uuid>/messages`), und die wirkt wie ein Schlüssel zum öffentlichen Verlauf. Das Zugriffslog des Ingress bzw. Proxys davor darf deshalb **weder Pfad noch Query noch Referer/User-Agent** schreiben — Methode, Status, Dauer und Upstream genügen; die IP ist im Datenbedarf berücksichtigt. ingress-nginx: eigenes `log-format-upstream` in der Controller-ConfigMap ohne `$request`, `$request_uri`, `$uri`, `$args`, `$http_referer`, `$http_user_agent` (oder `enable-access-log: "false"` per Annotation für diesen Ingress). `compose.prod.yml` macht dasselbe für Traefik.

## 8 Datenbank und abschaltbare Bestandteile

- **Postgres 17 mit pgvector:**
  - enthält Sitzungen, Verlauf, Konfiguration, Sperren, Läufe, Qualitätsprotokoll, RAG-Vektoren
  - kein SQLite
- **Valkey:**
  - nur für die Rate-Limit-Zähler über alle Pods
  - ohne Persistenz
  - im Cluster **Pflicht ab zwei Pods** (`valkey.enabled` oder `config.env.RATE_LIMIT_STORAGE_URI`); mit einem Pod reicht `memory://`
- **Im Chart:** Postgres wird nicht mitgeliefert (bestehende Instanz über `DATABASE_URL`); Valkey ist mitgeliefert und abschaltbar (`valkey.enabled`), eine bestehende Instanz geht über `RATE_LIMIT_STORAGE_URI`.
- **Migrationen:** als Job je Release, nicht je Pod (`migrations.*`, §1a).
- **Datenschutz-Schalter** (Studio, Bereich `01-base/privacy-config`): `messages`, `memory`,
  `quality` schalten das Speichern von Verlauf, Gedächtnis und Qualitätsprotokoll ab. Ist die
  Konfiguration nicht lesbar, wird nichts davon gespeichert (fail-closed, Paket 18E) — im Log
  steht dann je Minute eine Warnung „Datenschutz-Konfiguration nicht lesbar“; Wiederherstellung
  im Widget und Nachfrage nach einem Strom-Abbruch fallen so lange aus.
- **Worker:** keine eigenen. Hintergrundarbeit läuft im Web-Prozess: Aufbewahrung alle 6 h
  (clusterweit einmal per Sperre), Master-Skill-Abruf alle 5 min (clusterweit einmal per Sperre),
  Evaluation und Lasttest als Jobs aus dem Studio. Im Chart gibt es deshalb nichts abzuschalten.

## 9 Zustand und horizontale Skalierung

- **Grundsatz:** Pods sind zustandslos, Sticky Sessions sind nicht nötig. Folgender Zustand liegt in Postgres:
  - Sitzungssperre je Gespräch
  - Konfiguration (Verteilung per `LISTEN/NOTIFY`, < 2 s gemessen)
  - offene Schreibvorgänge
  - Seitenkontext
  - Verlauf: Ein abgerissener Strom holt die Antwort von jedem Pod.
  - Master-Skill-Stand (Abruf durch einen Pod, Verteilung per `NOTIFY`)
  - Lauf-Herzschlag von Evaluation und Lasttest: Ein neuer Pod bricht keinen fremden Lauf ab;
    der Lauf eines beendeten Pods gilt nach 90 s (Lasttest) bzw. 3 min (Evaluation) als verwaist.
- **Caches je Pod:** MCP-Ergebnisse, Vokabular. Sie kosten nur Trefferquote, keine falschen Antworten.
- **Bestätigungsschlüssel für unbekannte Schreibwerkzeuge des Hauptservers** (Teil B, nur Linie
  core): abgeleitet aus `STUDIO_API_KEY` (HKDF, eigener Zweck) und damit in allen Pods gültig.
  Fehlt `STUDIO_API_KEY`, gilt er nur im Pod, der ihn ausgab — bei mehreren Pods oder nach einem
  Neustart zwischen Vorschau und Bestätigungs-Klick kommt dann eine neue Vorschau. Ein Wechsel
  von `STUDIO_API_KEY` macht offene Vorschauen dieser Werkzeuge ungültig (höchstens 10 Min.).
- **Grenzen:**
  - **LLM-Deckel je Pod:** `LLM_MAX_CONCURRENCY` gilt je Pod. Bei N Pods sollte er auf Limit/N stehen.
    Ein Chat-Aufruf wartet höchstens `LLM_SLOT_WAIT_S` (Vorgabe 30 s, 0 = ohne) auf einen
    Platz; danach wartet der Zug kein zweites Mal: ohne freien Platz scheitern seine weiteren
    Aufrufe sofort, einen freien nimmt er — ein hängender Anbieter füllt den Pod nicht mehr
    unbegrenzt (Paket 18F, Review 2026-10-30). Scheitert so die Antwort, sagt der Zug „gerade
    ausgelastet“; trifft die Frist nur einen Nebenaufruf, läuft er ohne ihn weiter — die
    Klassifikation mit einer Ersatz-Einordnung, die Rechtsprüfung nur mit dem Regex-Boden
    (fail-open, Zähler `boerdi_safety_stage_total{stage="llm_legal",outcome="ausgelastet"}`).
  - **Äußeres Ratenlimit:** `RATE_LIMIT_CHAT` je IP und Route (auch `/api/agent`), Vorgabe `120/minute` (bis
    Paket 18F 20). Ein ungültiger Wert verhindert den Start. Ohne `TRUST_FORWARDED_FOR`
    hinter einem Proxy teilen sich alle Nutzer eine IP. Das Widget nennt bei 429 die
    Wartezeit aus `Retry-After`.
  - **DB-Verbindungen:** 5+10 je Pod, bis 4 für die Sitzungssperre, eine LISTEN-Verbindung und kurz eine für `/ready`. Also `max_connections ≥ N × (DB_POOL_SIZE + DB_MAX_OVERFLOW + 6) + Reserve` (Vorgaben: N×21; beim Rolling Update die Surge-Pods mitzählen) oder PgBouncer (Session-Modus, wegen LISTEN). Fristen je Verbindung: `DB_STATEMENT_TIMEOUT_S` 60, `DB_COMMAND_TIMEOUT_S` 90, `DB_IDLE_IN_TRANSACTION_TIMEOUT_S` 300, `DB_LOCK_TIMEOUT_S` 30 (Paket 19) — die Server-Fristen per `SET` nach dem Verbinden, nicht im Startpaket (PgBouncer-tauglich).
  - **MCP-Server:** Er drosselt auf 120 Anfragen je Minute **je IP**, und alle Pods teilen sich eine Egress-IP. Die Freischaltung klärt das MCP-Team.
  - **Herunterfahren:** bis 72 s (5 s Läufe schließen, 30 s Verbindungen, 25 s Nachlauf, 10 s Abbruch und Aufräumen, 2 s Verbindungen schließen), eingestellt 75 s, **plus** preStop (5 s) plus Luft = 85 s (Values) — Kubernetes zieht preStop von der Frist ab.
- **Abnahme:** `docs/cluster-checkliste.md` (Zusagen 1–8, davon SSE über den Load-Balancer und der verlustfreie Shutdown am laufenden Cluster).
- **Architekturübersicht:** acht Grafiken in `docs/architektur-grafiken/` (Architektur, Software-Stack, UI-Module, Abläufe Agent und Muster, Konfiguration je Modus, Datenstrom vom Upload bis Kestra) — als PNG unter `png/`, interaktiv lokal über `index.html`.

## 10 Ressourcen

**Vorläufig** (Messung unter Last ausstehend):
- Werte im Chart (`resources`): Requests 500m CPU / 1 GiB, Limit 2 GiB.
- Der ganze Stack lief bisher auf 2 Kernen / 4 GB.
- Der Reranker lädt etwa 135 MB ins RAM je Pod.
- Speicher: Postgres wächst mit Verlauf (30 Tage; je Antwort seit Paket 18C/D die Zugakte im Diagnoseteil — Werkzeugaufrufe mit Argumenten, gedeckelt auf 1 000 Zeichen je Wert und 50 Aufrufe je Zug, nur im Studio sichtbar), Qualitätsprotokoll (180 Tage, Nutzertext nach 30 Tagen geleert) und Sicherheitsprotokoll (30 Tage, bis Paket 19: 90); die Tagessicherungen (`pg-backup`, `BACKUP_KEEP_DAYS`, Vorgabe 14) halten alles bis zu 14 Tage länger — im Cluster gilt das für jede eigene Sicherung entsprechend. **Sitzungen und Verbrauchszahlen (`usage_events`) werden nie automatisch gelöscht** — sie wachsen dauerhaft. Das Modell-Volume (1 GiB) braucht es nur mit eingeschaltetem Reranker.

## 11 Konfiguration und Secrets

- **Alle Einstellungen:** `deploy/.env.example` (je Variable Vorgabe und Bedeutung). Ein Test hält die Liste vollständig gegenüber dem Code.
- **Helm:** `deploy/helm/boerdi-chat/values.yaml` (`config.env`, `config.secretKeys`, `config.imageEnv`), ebenfalls von einem Test gegen den Code gehalten.
- **Secrets** (in beiden Dateien als Geheimnis gekennzeichnet):
  - `STUDIO_API_KEY`, `STUDIO_PASSWORD`
  - `B_API_KEY`, `OPENAI_API_KEY`
  - `MCP_AUTH_TOKEN`, `MCP_CLIENT_KEY`
  - `POSTGRES_PASSWORD`, `DATABASE_URL`
- **MCP-Anbindung (Plan 2026-11-07, MCP-Stand S1–S7):**
  - `MCP_CLIENT_KEY`: Client-Schlüssel beim MCP-Server. Mit ihm zählt der Server den Chatbot in einem eigenen
    Budget (vereinbart 500 je Minute seit 2026-11-15, vorher 360) statt im Budget der Adresse.
    - Mindestens 32 Zeichen, mit dem MCP-Team außerhalb jedes Chats tauschen; dort steht er als
      `boerdi:500:<schlüssel>` in `TRUSTED_CLIENT_KEYS` (rpm 500: Platz für den Sitzungs-Tausch neben
      den Werkzeugaufrufen).
    - Geht nur an den primären MCP-Server, erscheint nie im Log. Die Startzeile „MCP-Budget: …“ sagt nur, ob
      er gesetzt ist.
  - `MCP_BUDGET_RPM` (Vorgabe 300): Werkzeugaufrufe je Minute, die der Chatbot selbst einhält.
    - **Ohne Client-Schlüssel auf 280 setzen**: Dann gilt das Adress-Budget des Servers (live 300).
    - Bei mehreren Repliken durch ihre Zahl teilen; der Wächter zählt je Prozess.
  - Ausfall-Schalter: `MCP_BREAKER_FAILURES` 3 Fehler in `MCP_BREAKER_WINDOW_S` 60 s öffnen ihn für
    `MCP_BREAKER_OPEN_S` 30 s.
    - Danach fragt der Chatbot `GET /ready` des MCP-Servers.
    - Metrik `boerdi_mcp_breaker_open`; dazu der Ausgang `busy` in `boerdi_mcp_calls_total`.
  - `MCP_CONTRACT` (Vorgabe `auto`): Server-Linie des Hauptservers, erkannt an `serverInfo.name`
    (`wlo-mcp` → `wlo-1.8`, `edu-sharing-mcp` → `core`). Plan 2026-12-09,
    `docs/plans/2026-12-09-generische-mcp-anbindung.md`.
    - Namen bei `core` per Regel (`wlo_X` → `X`, `search_wlo_X` → `search_X`), Fehlercodes
      übersetzt; welche Werkzeuge da sind, sagt die Werkzeugliste des Servers. Plan
      `docs/plans/2026-12-17-mcp-core-abgleich.md`.
  - Hauptserver wechseln: im Studio unter „Wissen → MCP-Server“, Eintrag `wlo-mcp`, Adresse und
    Server-Linie eintragen und speichern. Kein Neustart nötig.
    - `MCP_SERVER_URL`/`MCP_CONTRACT` sind nur noch die Vorgabe, wenn das Feld leer ist.
    - Eine im Studio eingetragene Adresse muss öffentlich sein und mit `https` beginnen. Sie wird
      beim Speichern geprüft, öffentlich auch vor jeder MCP-Sitzung und vor dem Sitzungstausch
      (höchstens einmal je Minute). Eine gespeicherte Adresse ohne `https` oder mit Zugangsdaten
      gilt nicht; dann wirkt `MCP_SERVER_URL`, mit Warnung im Log. Interne Adressen gehen nur über
      `MCP_SERVER_URL`.
    - Was der Hauptserver bekommt:
      - die Anmeldung der Personen: Zugangsblock und übernommene Repository-Sitzung, mit der
        IP-Adresse der Person;
      - Dienst-Token, Client-Schlüssel und Trace-Kennung;
      - die Anmeldeadresse des Widgets;
      - was Personen suchen und ablegen, auch hochgeladene Dateien.

      Nach einem Wechsel gehen auch bestehende Anmeldungen an die neue Adresse.
    - Vor dem ersten Deploy dieser Fassung in der DB prüfen, ob am Eintrag `wlo-mcp` schon eine
      `url` steht. Früher wurde sie ignoriert, jetzt gewinnt sie gegen `MCP_SERVER_URL`.
      Abfrage: Bereich `05-knowledge/mcp-servers`, Eintrag `servers[id=wlo-mcp].url`.
    - Bereichs-Editor, Textdatei, Wiederherstellen und Import weisen eine Hauptserver-Adresse ab,
      die der Vorgabe gleicht. Dann den Eintrag ohne `url` übernehmen.
    - Offen (TODO S13): Freigabeliste erlaubter Hauptserver-Adressen in der Umgebung. Bis dahin kann
      jede Person mit Studio-Zugang den Hauptserver umstellen.
    - Danach im Eintrag „Stand der Werkzeugliste“ aufklappen und „Liste neu abrufen“ drücken. Die
      Seite „Werkzeuge“ (Filter „nur, was ein Zug nicht bekommt“) zeigt, welche Werkzeuge,
      Parameter und Abläufe der neue Server nicht trägt.
    - Anmeldung mit WLO-Konto braucht am MCP-Server `AUTH_PRIVATE_KEY` (und für OAuth
      `PUBLIC_BASE_URL`); ohne sie liest der Chatbot nur öffentlich.
  - `MCP_CONNECT_TIMEOUT_S` 5 s für den Verbindungsaufbau (die Gesamtfrist bleibt `MCP_CALL_TIMEOUT_S`).
  - `AUTH_GRACE_S` 1800: So lange gilt die letzte Bestätigung einer Person weiter, wenn der MCP-Server die
    Anmeldung gerade nicht prüfen kann.
  - `MCP_SESSION_URL` (Vorgabe leer = aus): Anmeldung aus der WLO-Sitzung (Plan 2026-11-15, SA-16). Die
    Adresse auf dem Repository-Host, unter der unser Backend den Tausch annimmt
    (`https://<Repository-Host>/edu-sharing/services/boerdi/auth/session`).
    - **Chart:** `deploy/helm/boerdi-session-ingress` (Plan 2026-11-19; Schritte in §16) — ein
      eigenes Ingress-Objekt mit dem Hostnamen des Repositorys, das genau diesen Pfad (`Exact`, kein
      `rewrite-target`) an das Backend leitet: im Cluster an dessen Service, sonst per `ExternalName` an
      einen Compose-Rechner (mit Zertifikatsprüfung; Vorbedingung `proxy-ssl-location-only`). Vorbild:
      das Chart des md-editors (`ingress.basePath`). Am Ingress von edu-sharing ändert sich nichts.
      Im Cluster: `backend.service.name: boerdi-chat` und im Haupt-Chart
      `networkPolicy.fromIngressController: true`, wenn die NetworkPolicy an ist.
    - Am MCP-Server `WLO_SESSION_EXCHANGE=1` und, wenn die Adresse im Browser von `WLO_REPOSITORY_URL`
      abweicht, `WLO_SESSION_ALLOWED_ORIGINS`. Der MCP muss dafür nicht in den Cluster; das Backend ruft ihn
      server-zu-server. Ab MCP 1.4.0 zahlen die Tausche aus dem Budget unseres Schlüssels, wenn der MCP ihn in
      `TRUSTED_CLIENT_KEYS` führt; sonst aus dem Topf der Adresse des Backends.
    - Bei `CORS_ALLOW_ALL=false` gehört der Repository-Host in `CORS_ORIGINS`, sonst nennt das Backend dem
      Widget die Adresse nicht.
    - Eine Adresse in anderer Form beendet den Start. Kein Geheimnis.
    - Schritte und Prüfpunkte: `deploy/README.md`, Abschnitt `MCP_SESSION_URL`.
  - `MCP_SESSION_EXCHANGE_RPM` (Vorgabe 20): Sitzungs-Tausche je Minute für die ganze Anlage. Über 20 erst,
    wenn der MCP ab 1.4.0 unseren Schlüssel kennt und die Adresse der Person ankommt; dann 200 (bei rpm 360
    für den Schlüssel 100). Ohne
    `MCP_CLIENT_KEY` gilt höchstens 20. Bedingungen und Rechnung: `deploy/README.md`, Abschnitt
    `MCP_SESSION_URL`.
  - **Herkunftslisten am MCP-Server** (setzt das MCP-Team, Werte liefert der Betrieb):
    - `TICKET_ALLOWED_ORIGINS` = die Seiten, die das Widget mit `ticket` einbetten. Das ist dieselbe Liste wie
      `CORS_ORIGINS` hier; beide gemeinsam pflegen.
    - `WIDGET_OAUTH_ORIGINS` = die öffentliche Herkunft **dieses Backends**: Das Widget kehrt nach der
      Anmeldung auf `<Backend>/widget/oauth-callback.html` zurück.
    - Ohne die beiden Listen gelten keine 12-h-Frist für Widget-Anmeldungen und keine Sperre fremder Seiten.
    - Das Studio zeigt beides zum Abgleich auf der Seite „Vorschau“ unter „Einbettende Seiten“, als kopierbare
      Zeilen. Übernommen werden nur Einträge, die der MCP-Server als Herkunft annimmt.
- **Upload-Feld „Hier im Chat“ (Paket U, Studio „UI-Module → Hochladen“, Bereich `01-base/upload-config`):**
  `lokal_max_dateien` (Vorgabe 10, 1–30) und `lokal_max_mb_gesamt` (Vorgabe 50, 1–200) begrenzen,
  was eine Sitzung im Chat lesen lässt (Inhalte und Strukturdokumente zusammen). Darüber weist das
  Backend ab (409 `grenze_anzahl`, 413 `grenze_gesamt`), es verdrängt nichts. Jeder gelesene Inhalt
  kostet einen kurzen LLM-Aufruf für die Kurzangaben (höchstens 3 zugleich). Der Text bleibt bis
  `aufbewahrung_h` nach der letzten Nutzung. Keine Umgebungsvariable.
- **Texterkennung gescannter PDF (Plan 2026-11-19, Paket C):** „Hier im Chat“ schickt die Seiten
  einer PDF ohne Textschicht als **Bild an das Chat-Modell** (b-api bzw. OpenAI; das Upload-Feld
  sagt es vorher). Gesteuert im Studio (`ocr`, ab Werk an; `ocr_max_seiten` 20, 1–50).
  `DOCUMENT_OCR=off` ist die Notbremse des Betriebs (Vorgabe `auto` = das Studio entscheidet); bei
  `b-api-academiccloud` nie (kein Bildeingang). Je Seite ein Aufruf, höchstens 8 zugleich über
  alle Uploads, Frist 80 s je Upload (Inhalte 50 s), je Gespräch höchstens `lokal_max_dateien ×
  ocr_max_seiten` Seiten (danach 429 `grenze_ocr`; je Kopie, ohne Reservierung über Kopien);
  gerendert wird im Kindprozess mit 512 MB Speichergrenze (dazu ein Pixelbudget als Vorprüfung).
  Kosten unter der Quelle `dokument_ocr`. Einzelheiten: `deploy/README.md`,
  Abschnitt `DOCUMENT_OCR`. Neue direkte Abhängigkeit: `pypdfium2` (BSD-3/Apache-2.0; kam vorher
  über `markitdown[pdf]`/`pdfplumber` mit).
- **Betriebswerte, die der Aufbau bestimmt:** `FORWARDED_ALLOW_IPS` (Ingress-CIDR; im
  Testbetrieb ohne Proxy `127.0.0.1`), `TRUST_FORWARDED_FOR` (`false`), `B_API_KEY_MODE`,
  `B_API_ROUTE`, `RATE_LIMIT_STORAGE_URI` (Valkey), `LOG_FORMAT=json`, `INTERNAL_PORT`.
- **Betriebsentscheid `MODERATION_FAILURE_MODE`** (Paket 18A): `open` (Vorgabe) beantwortet
  einen Zug auch ohne Moderation und macht den Ausfall sichtbar (Zähler, Warnung); `closed`
  antwortet dann mit einer freundlichen Absage — im Chat, bei Direktaktionen und an
  `/api/agent`. Für Schulbetrieb `closed` erwägen; das braucht einen erreichbaren
  Moderationszugang (nicht `b-api-academiccloud`). Einzelheiten: `deploy/README.md`.
- **Umbenannt (2026-10-28, alle Namen englisch):** `RAG_UMWANDLUNG_FRIST_S` →
  `RAG_CONVERSION_TIMEOUT_S`, `RAG_UMWANDLUNG_MAX_MB` → `RAG_CONVERSION_MAX_MB`. Die alten
  Namen wirken übergangsweise weiter, der Start warnt.
- **Fachliche Konfiguration:** Muster, Master-Skill-Optionen, Preise usw. liegen in der Datenbank und werden im Studio gepflegt. Die Werksfassung kommt aus dem Image (`seeds/`).
- **Referenz:** `docker-compose` (`deploy/compose.prod.yml`) dient nur als Referenz.

## 12 Große Daten

- **Reranker-Modell** (ONNX, ~135 MB; nur mit `RAG_RERANKER_ENABLED=true`, Vorgabe aus):
  - nicht im Image
  - Volume `/models`, beim ersten Start geladen (`RERANK_AUTO_DOWNLOAD`) oder per initContainer
  - mehrere Pods teilen es (ReadWriteMany)
- **RAG-Wissen:** Vektoren in Postgres, kein Volume.

## 13 Kosten

- **LLM je Zug** (gemessen 2026-09-27, Golden-Läufe E-5, Listenpreise USD): rund 0,0017 USD im Agent-Modus, 0,0030 USD im Muster-Modus.
- **Wo gebucht wird:**
  - Die b-api bucht auf das durchgereichte Delegations-Token bzw. den durchgereichten Schlüssel.
  - Der Chatbot führt eine eigene Kostenrechnung (Studio → Kosten) mit der Preistafel im Studio.
- **Evaluationen** kosten zusätzlich (Judge, Simulator), werden gesondert gebucht und vom Nutzer gestartet.
- **Externe Dienste:**
  - b-api (LLM)
  - WLO-MCP-Server — vorausgesetzt ist der Stand vom 07.11.2026 (Antwortvertrag mit `structuredContent`,
    Pläne, `find_content_by_url`); für Kestra-Flows der Stand vom 18.11.2026 mit den Flow-Werkzeugen. Bei
    einem Deploy zuerst den MCP, dann das Backend (`docs/offene-befunde-und-todo.md` §4).
  - Kestra hinter der b-api (Jobs): Eingaben und Ausgaben liegen dort 30 Tage im Klartext; je
    Schlüssel des Repositorys höchstens 20 offene Jobs, geteilt von allen Personen.
  - Hugging Face (einmaliger Modell-Download)

## 14 Ansprechperson

T4 – Jan Schachtschabel (technischer Owner).

## 15 Wartung und Lebenszyklus

- **Abhängigkeiten:**
  - CVE-Prüfung in jeder CI (`pip-audit`), Lizenz-Gate.
  - Python über `uv.lock`, Frontend über `package-lock.json`.
- **Modellwechsel:** über die b-api-Route, ohne Deploy; neue Familie nur mit Anpassung von `LLM_CHAT_MODEL`.
- **Deploy der Pakete D, K und U (2026-11-19):**
  - Keine Migration, keine neue Umgebungsvariable beim Chatbot.
  - Reihenfolge: erst der MCP mit den Flow-Werkzeugen, dann das Backend-Image (es baut Widget und
    Modul-Bündel mit; `ui_upload` und `ui_fortschritt` haben sich geändert), danach Hard-Reload im Browser.
  - Proxy-Eintrag auf `forwardDelegation` umstellen (`b-api-betrieb.md` §3), erst wenn das neue
    Backend läuft. `B_API_KEY_MODE=forward` nur, wenn die Anlage ausschließlich hinter dem Proxy
    erreichbar ist (sonst 401 für Direktaufrufe).
  - Den Deploy selbst in einer ruhigen Zeit: Der `migrate`-Dienst gleicht die Werksfassungen bei
    jedem Deploy ab (`import-config --werksabgleich`), darunter `06-ablaeufe/themenbaum*` und
    `05-knowledge/mcp-servers`. Läufe dieser Abläufe, die gerade laufen oder auf einen Flow warten,
    brechen dabei ab (der Flow selbst läuft beim MCP zu Ende). Im Studio angepasste Bereiche
    `06-ablaeufe/themenbaum*` bleiben stehen; dort unter Sicherung → „Werk und eigene Fassung“
    „Werksfassung verwenden“ (`deploy/README.md`, „Einen einzelnen Bereich aus dem Abbild
    nachziehen“).
  - b-api-Admin: Rechte des Repository-Schlüssels (Rolle `JOBS`, `EDU_SHARING_REPO_READ`/`WRITE`)
    und Labels am Flow — siehe §5 bzw. `b-api-betrieb.md` §3.
  - Master-Skill (`docs/skills/vorgehen-knapp.md`) gleichzeitig im Repository übertragen.
  - Einzelheiten je Paket: `docs/aenderungen/2026-11-18-paket-d-b-api-delegation.md`,
    `2026-11-18-paket-k-kestra-ueber-mcp.md`, `2026-11-19-paket-u-ein-upload-weg.md`.
- **Deploy von Paket N (2026-11-19):**
  - Keine Migration, keine neue Umgebungsvariable.
  - Image neu bauen (Widget mit `ui-inhaltsrahmen`/`ui-strukturentwurf`, Studio-Karte
    „b-api-Betrieb“), danach Hard-Reload im Browser.
  - Die Werksfassung „Themenbaum erstellen“ ändert sich (Texte `metadaten_frage` und
    `ohne_metadaten`): Werksabgleich in einer ruhigen Zeit, wie oben.
  - Die Betriebsanzeige gilt je Prozess; bei mehreren Kopien zeigt `/api/health` nur die
    angefragte.
  - Einzelheiten: `docs/aenderungen/2026-11-19-paket-n1-n2.md`, `…-paket-n3-zuordnung.md`,
    `…-paket-n4-freigabe-box.md`.
- **Deploy „Upload-Ort und Erschließung“ (2026-11-20, P1–P7):**
  - Keine Migration, keine neue Umgebungsvariable, keine Änderung am MCP nötig.
  - Image neu bauen (Backend mit Seeds, Studio, Widget und Modul-Bündel — `ui-upload` hat sich
    geändert), danach Hard-Reload im Browser. Das Budget von `ui-upload` ist eine benannte Ausnahme
    von 24 auf **26 kB** gzip angehoben (gebaut rund 25,1 kB; Summe aller Module unter 60 kB).
  - **Werksabgleich** (`import-config --werksabgleich`, läuft im `migrate`-Dienst) in einer ruhigen
    Zeit: Die Werksfassungen `06-ablaeufe/themenbaum` (keine Rückfrage `metadaten_frage` mehr, neu
    `erschliessen_weg`, `zustimmung: upload`, Schritt-Daten der Upload-Felder) und
    `01-base/upload-config` (Kopf mit `vorauswahl`) ändern sich. Wartende Läufe von „Themenbaum
    erstellen“ brechen dabei ab. Im Studio angepasste Fassungen bleiben stehen und arbeiten wie
    bisher (Rückfrage und Freigabe-Box) — dann unter Sicherung → „Werk und eigene Fassung“
    „Werksfassung verwenden“.
  - **Neues Studio-Feld:** „UI-Module → Hochladen“ → „Vorgewählter Ort im freien Chat“
    (`vorauswahl`: `chat` Vorgabe, `wlo`, `auto`).
  - **Verhalten ändert sich:**
    - Auf den Upload-Wegen gibt es keine Rückfrage „Metadaten erzeugen?“ vor Kestra mehr. Der Klick
      „In WLO ablegen und erschließen“ (mit dem Häkchen „Metadaten von WLO erzeugen lassen“, ab Werk
      an) ist die Zustimmung — nur für die Knoten, die genau dieser Upload neu anlegte; sonst
      erscheint die Freigabe-Box wie bisher. Der Flow überschreibt auch den Titel; der Hinweis am
      Häkchen sagt das.
    - Auch der Dokument-Weg (Lehrplan) bekommt in WLO den Metadaten-Flow (E3 aufgehoben).
    - Im freien Chat ist jetzt „Nur hier im Chat lesen“ vorgewählt, auch angemeldet (vorher WLO).
    - Neue Rolle „Gliederung und Material“ (`beides`); neue Prüfbefunde `zustimmung_upload`,
      `ablage_reserviert`, `knopf_nichtssagend`, `dienst_daten_wert` — eigene Abläufe nach dem Deploy
      im Studio „Prüfen“; ein Befund hält einen gespeicherten Ablauf nicht an, verhindert aber das
      nächste Speichern. Alle Werkseeds sind ohne Befund.
  - Einzelheiten: `docs/aenderungen/2026-11-20-upload-ort-und-erschliessung.md`.
- **Deploy „Führung und Studio-Prozessansicht“ (2026-11-20, F0, A, B, D, F, G):**
  - Keine Migration, keine neue Umgebungsvariable.
  - Image neu bauen (Backend mit Seeds, Studio, Widget), danach Hard-Reload im Browser.
  - **Werksabgleich** (`import-config --werksabgleich`, läuft im `migrate`-Dienst) in einer ruhigen
    Zeit: Die Werksfassung `06-ablaeufe/fuehrung` ändert sich (volle Adressen statt Pfade).
    Wartende Läufe der Führung enden dabei. Eine im Studio angepasste Führung (auch nur
    eingeschaltet) bleibt stehen — dann unter Sicherung → „Werk und eigene Fassung“
    „Werksfassung verwenden“ und wieder einschalten.
  - **Die Adressen der Führung zeigen auf die Testseite.** Der Werks-Seed trägt
    `https://wp-test.wirlernenonline.de` (der `base_host` des Tour-Seeds) an jedem Chip und in
    jedem Link — 359-mal. Auf der Produktion führte damit jeder Chip auf die Testseite. Im Studio
    zeigt „Prüfen“ es als Hinweis („Seiten führen zu: wp-test.wirlernenonline.de (34 Schritte)“).
    Vor dem Einschalten auf der Produktion einen der beiden Wege gehen:
    - **Skript mit dem Host der Produktion** (in einer Arbeitskopie, aus `backend`; das Skript
      liegt nicht im Image):
      `uv run python scripts/fuehrung_host.py --base-host https://wirlernenonline.de`
      (bis Plan 2026-12-11 hieß es `fuehrung_aus_tour.py`). Es tauscht den Host aller Adressen in
      `backend/seeds/06-ablaeufe/fuehrung.yaml`, prüft das Ergebnis und nennt die Hosts („Hosts:
      wirlernenonline.de (34 Schritte)“). Diese eine Datei in die Anlage schreiben wie in
      `deploy/README.md`, „Einen einzelnen Bereich aus dem Abbild nachziehen“
      (`boerdi import-config --from <Teilbaum mit 06-ablaeufe/fuehrung.yaml>`). Die Arbeitskopie
      danach zurücksetzen: der Seed im Repository bleibt bei der Testseite
      (`tests/test_fuehrung_seed.py` prüft das).
    - **Im Studio:** „Abläufe → Führung durch WLO“, die Adresse je Seitenschritt und die Links in
      den Texten ändern (eigene Fassung).
    - Ein Host außerhalb der vertrauten Domains des Widgets (Kern-Domains, „Vertraute Domains“
      unter „Lotse“, Attribut `trusted-domains` der Einbettung) wird vom Widget still
      verweigert; „Prüfen“ weist darauf hin.
  - **Verhalten ändert sich:** Ein Ablauf mit „Startet über den Tour-Chip“ **ersetzt die
    eingebaute Tour, sobald er eingeschaltet ist** — auch wenn die Tour unter „Tour & Lotse“ an
    bleibt. Der Tour-Chip startet dann ihn; getippte Bitten startet er über seine eigenen
    Wendungen, eine Phrase, die nur die Tour kennt, bleibt bei der Tour. Eine schon laufende Tour
    läuft zu Ende; wer den Ablauf nicht starten kann (etwa ohne Anmeldung), bekommt die Tour.
    Welche Führung gilt, zeigt die Liste der Abläufe im Studio.
  - Neues Studio-Feld „Abläufe → Kestra-Flows freigeben → Davon: schreiben ins Repository“
    (`kestra.schreibende_flows`); ohne Eintrag gilt die Mindestmenge aus dem Code.
    - Kennzeichnen lässt sich ein freigegebener Flow: aus der Studio-Liste, bei leerer Liste aus
      `B_API_JOBS_FLOWS`.
    - Nach Wiederherstellen, Werksabgleich oder `import-config` prüfen: Ein Auftragsschritt, der
      einen schreibenden Flow ohne „Flow schreibt ins Repository“ startet, startet ihn nicht mehr.
      Im Log steht `Auftrag nicht gestartet: schreibender Flow ohne den Vermerk repo_schreibt`
      mit Ablauf und Schritt; der Ablauf nimmt seinen Ersatzweg.
  - Einzelheiten: `docs/aenderungen/2026-11-20-fuehrung-und-studio-prozessansicht.md`.
- **Deploy „Tour-Rückbau, Start-Chips“ (2026-12-11):**
  - Keine Migration, keine neue Umgebungsvariable. Die Spalte `sessions.tour_state` bleibt
    vorerst (sie fällt später mit einer eigenen Migration, `docs/offene-befunde-und-todo.md`).
  - Image neu bauen (Backend mit Seeds, Studio, **Widget-Bündel**), danach Hard-Reload. Ein noch
    gecachtes altes Widget-Bündel läuft weiter: sein Tour-Chip (`tour_action: start`) startet die
    Führung, sein Tick bekommt eine leere Antwort. Umgekehrt nicht: Ein **selbst gehostetes oder
    kopiertes** Widget-Bündel erst ersetzen, wenn das neue Backend läuft — das neue Bündel kennt
    keine eingebaute Tour mehr, ein altes Backend startete sie per Wendung, und sie hinge nach dem
    ersten Seitenwechsel.
  - **Werksabgleich** (`import-config --werksabgleich`): Der Bereich `01-base/website-tour`
    fällt weg. Eine unangetastete Werkszeile wird entfernt; eine im Studio angepasste bleibt als
    „verwaist“ stehen und wirkt nicht mehr (unter Sicherung → „Werk und eigene Fassung“ löschbar).
    Die Begrüßung (`01-base/welcome-config`) und die Führung (`06-ablaeufe/fuehrung`, jetzt ab
    Werk **eingeschaltet**) bekommen neue Werksfassungen.
  - **Eigene Fassungen prüfen:** Eine im Studio angepasste Begrüßung der alten Form
    (`quick_replies`, `tour_reply`) wird beim Lesen übersetzt — der frühere Tour-Chip wird zum
    Ablauf-Chip der Führung. Ist die eigene Fassung der Führung **ausgeschaltet** (die Werksfassung
    war bis dahin aus), erscheint ihr Start-Chip nicht: „Abläufe → Führung durch WLO“ einschalten
    oder zur Werksfassung wechseln. „Prüfen“ am Ablauf sagt es („Start-Chip … erscheint nicht“).
  - Die Studio-Seite „Tour & Lotse“ heißt jetzt „Lotse“ (der Reiter „Website-Tour“ ist weg).
  - Einzelheiten: `docs/aenderungen/2026-12-11-tour-rueckbau.md`.
- **Wer Updates anstößt und umsetzt:** *(vom Nutzer einzutragen)*.

## 16 Sitzungsübernahme auf Staging einrichten

Plan 2026-11-19 (Befund S3, E9): Auf Staging antwortete `…/edu-sharing/services/boerdi/auth/session`
mit dem 404 von edu-sharing — es gab kein Ingress-Objekt für den Pfad. Das Widget in der Redaktion
erkannte die Anmeldung deshalb nicht. Der Chatbot läuft auf Staging mit Docker Compose auf einem
eigenen Rechner, das Repository im Cluster. Die Schritte, in dieser Reihenfolge:

1. **MCP-Server** (eigener Rechner, `https://wlo-mcp.87.106.195.152.nip.io`, MCP-Team):
   `WLO_SESSION_EXCHANGE=1` und `WLO_AUTH_PRIVATE_KEY` gesetzt; weicht die Herkunft der Redaktion im
   Browser von `WLO_REPOSITORY_URL` ab, dazu `WLO_SESSION_ALLOWED_ORIGINS`. Ohne diese antwortet der
   Tausch 404 bzw. 403 vom MCP, auch wenn alles andere stimmt.
2. **Vorbedingungen am Cluster des Repositorys prüfen** (mit dem Betrieb des Clusters):
   - **Namespace und Name der ConfigMap des Controllers** stehen in seinen Startargumenten
     (`--configmap=<namespace>/<name>`; `$(POD_NAMESPACE)` ist der Namespace aus der ersten
     Spalte):
     ```bash
     kubectl get deploy,ds -A -l app.kubernetes.io/name=ingress-nginx \
       -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{.spec.template.spec.containers[0].args}{"\n"}{end}'
     ```
     Fehlt `--configmap`, gilt für alles die Vorgabe (`proxy-ssl-location-only` = false) — dann
     mit dem Betrieb eine ConfigMap anlegen und dem Controller nennen. In derselben Ausgabe darf
     `--disable-svc-external-name` nicht stehen (Schritt 3 braucht den `ExternalName`-Service),
     und ein `--watch-namespace` muss den Namespace aus Schritt 3 einschließen.
   - **`proxy-ssl-location-only: "true"` — Pflicht.** ingress-nginx legt alle Ingresse eines Hosts
     zu einem Server-Block zusammen und übernimmt die `proxy-ssl-*`-Werte des ersten Ingress für den
     GANZEN Block, solange diese Einstellung nicht `"true"` ist (Vorgabe `"false"`). Dann prüfte
     alles, was dort HTTPS spricht, gegen die Wurzeln und den Namen des Chat-Hosts — andere Ziele,
     auch `backend-protocol: AUTO_HTTP`, eine `auth-url` oder `global-auth-url` mit https und
     `mirror-target` — 502. Eine Prüfung der übrigen Ingresse deckt das nicht ab; der einzige Weg
     ist die Einstellung:
     ```bash
     kubectl get configmap -n <namespace> <name> -o jsonpath='{.data.proxy-ssl-location-only}'
     # muss "true" ausgeben
     ```
     **Dauerhaft setzen:** Wird der Controller per Helm verwaltet, in dessen Werte
     `controller.config.proxy-ssl-location-only: "true"` — ein per `kubectl patch` gesetzter Wert
     verschwände beim nächsten `helm upgrade` des Controllers still. Sonst:
     ```bash
     kubectl patch configmap -n <namespace> <name> --type merge \
       -p '{"data":{"proxy-ssl-location-only":"true"}}'
     ```
     Der Controller lädt das ohne Neustart. Nach jedem Upgrade des Controllers erneut prüfen.
     Die Einstellung gilt für **alle** Ingresse dieses Controllers: Prüfwerte gibt es danach nur
     noch je Location. Ingresse mit eigenen `proxy-ssl-*` bleiben korrekt (jede ihrer Locations
     trägt ihre eigenen Werte) — außer bei Unteranfragen wie `auth-url`, die die Werte bisher über
     den Server-Block erbten. Betroffen sind also nur Ingresse mit `proxy-ssl-secret`:
     ```bash
     kubectl get ingress -A -o json | jq -r '.items[]
       | select(.metadata.annotations["nginx.ingress.kubernetes.io/proxy-ssl-secret"] != null)
       | "\(.metadata.namespace)/\(.metadata.name)"'
     ```
     Mit dem Betrieb des Clusters abstimmen. Erst danach im Chart
     `backend.externalName.proxySslLocationOnlyGesetzt: true` setzen; ohne bricht das Rendern bei
     Prüfung des Zertifikats ab.
   - **`annotations-risk-level`** mindestens `High` (`proxy-ssl-name` ist als High eingestuft;
     sonst weist der Controller den Ingress ab):
     ```bash
     kubectl get configmap -n <namespace> <name> -o jsonpath='{.data.annotations-risk-level}'
     # leer = High (Vorgabe), sonst High oder Critical
     ```
   - **Port 8443** des Chat-Rechners ist in der Firewall des Anbieters offen (der Cluster spricht
     ihn von außen an).
3. **Ingress im Cluster des Repositorys** (ein Namespace mit Schreibrecht für Ingress, Service und
   Secret, den der Controller beobachtet — kein `--watch-namespace` auf einen anderen).
   Zuerst die Wurzeln von Let's Encrypt holen und die Beispielwerte als eigene Datei anlegen, darin
   `backend.externalName.host` auf den Chat-Host setzen (dessen `PUBLIC_HOST`; Port 8443, der
   Eingang `sitzung`):
   ```bash
   curl -fsSLO https://letsencrypt.org/certs/isrgrootx1.pem \
     && curl -fsSLO https://letsencrypt.org/certs/isrg-root-x2.pem \
     && cat isrgrootx1.pem isrg-root-x2.pem > le-wurzeln.pem
   cp deploy/helm/boerdi-session-ingress/values-staging.example.yaml meine-werte.yaml
   # meine-werte.yaml: backend.externalName.host eintragen
   helm template boerdi-sitzung deploy/helm/boerdi-session-ingress -n <namespace> -f meine-werte.yaml \
     --set-file backend.externalName.caBundle=le-wurzeln.pem \
     --set backend.externalName.proxySslLocationOnlyGesetzt=true      # erst ansehen
   helm upgrade --install boerdi-sitzung deploy/helm/boerdi-session-ingress \
     -n <namespace> -f meine-werte.yaml \
     --set-file backend.externalName.caBundle=le-wurzeln.pem \
     --set backend.externalName.proxySslLocationOnlyGesetzt=true
   ```
   `proxySslLocationOnlyGesetzt=true` nur, wenn Schritt 2 `"true"` ergab. `tls` leer lassen:
   ingress-nginx legt die Ingresse desselben Hosts zusammen und nimmt das Zertifikat aus dem
   Ingress des Repositorys. **Die Prüfung des Chat-Zertifikats ist Pflicht** — ingress-nginx wertet
   SNI und Prüfung nur mit `proxy-ssl-secret` aus, und auf diesem Weg reist das Sitzungs-Cookie.
   Das Chart legt das Secret aus `caBundle` im Namespace des Releases an; ein vorhandenes
   (`verifySecret`) muss im selben Namespace liegen (fremde nur mit
   `--allow-cross-namespace-resources`). Der Controller muss `ExternalName`-Services zulassen
   (ingress-nginx ohne `--disable-svc-external-name`). Die Renderprüfung bricht ab bei fehlendem
   Host, falschem Pfad, zwei oder keinem Ziel, ohne Prüfung des Zertifikats (außer
   `insecureSkipVerify: true`) und bei Annotationen, die den Weg oder den ganzen Repository-Host
   verbiegen — die Liste steht in `deploy/helm/boerdi-session-ingress/templates/_helpers.tpl`
   (`boerdi_session.pruefen`). Hat am Host schon ein Ingress Regex-Pfade (der md-editor), schreibt
   ingress-nginx auch unseren Exact-Pfad als `~* "^…"` (Präfix, ohne Groß/klein) — harmlos: längere
   Pfade gehen vor, und das Backend prüft den Pfad exakt.
   **Voraussetzung am Ingress des Clusters:** `X-Forwarded-For` trägt die Adresse der Person
   (ingress-nginx ab Werk: `$remote_addr`, `compute-full-forwarded-for` aus). Steht vor dem
   Controller ein Load-Balancer ohne PROXY-Protokoll (`use-proxy-protocol`) bzw. ohne
   `use-forwarded-headers`, ist `$remote_addr` dessen Adresse — dann zählen alle Personen
   wieder als eine, und daran ändert `TRAEFIK_TRUSTED_IPS` nichts.
4. **Chat-Rechner** (`deploy/.env`):
   ```bash
   MCP_SESSION_URL=https://repository.staging.openeduhub.net/edu-sharing/services/boerdi/auth/session
   SESSION_HOST=repository.staging.openeduhub.net
   CORS_ORIGINS=…,https://repository.staging.openeduhub.net   # bei CORS_ALLOW_ALL=false
   ```
   Dann `docker compose -f compose.prod.yml -f compose.session.yml --env-file .env up -d`. Die
   Zusatzdatei veröffentlicht Port 8443 (Eingang `sitzung`, nur der Router für den Tausch).
   `FORWARDED_ALLOW_IPS` bleibt im Compose-Betrieb leer (Uvicorn glaubt Traefik; `TRUST_FORWARDED_FOR`
   setzt `compose.prod.yml`). Im Cluster-Betrieb (Ziel `backend.service`) gehört dort die Pod-CIDR
   des Ingress-Controllers hinein.
5. **Erster Tausch, Adressen nachtragen:** einmal in der Redaktion anmelden und das Widget öffnen.
   Im Zugriffslog von Traefik (`docker compose logs traefik`) steht beim Router `boerdi-sitzung`
   als `ClientHost` die Ausgangsadresse des Clusters. Sie (bzw. alle Ausgangsadressen) in
   `TRAEFIK_TRUSTED_IPS` eintragen und Traefik neu starten. Ohne den Eintrag funktioniert der Tausch,
   aber die Grenze je Adresse (10 je Minute) gilt für alle Personen zusammen. Das Vertrauen gilt
   nur am Eingang `sitzung`; wer dort steht, darf `X-Forwarded-For` frei setzen — nur Adressen
   des eigenen Clusters.
6. **Prüfen:**
   - Zuerst die Annahme, dass Traefik am Eingang `sitzung` per SNI dasselbe ACME-Zertifikat
     liefert wie der Router `boerdi` am Port 443 (jetzt ist 8443 offen):
     ```bash
     openssl s_client -connect <Chat-Host>:8443 -servername <Chat-Host> -CAfile le-wurzeln.pem </dev/null
     ```
     → `Verify return code: 0 (ok)`.
   - `curl -s -o /dev/null -w '%{http_code}\n' -X POST https://repository.staging.openeduhub.net/edu-sharing/services/boerdi/auth/session`
     → `403` (fremde Herkunft): der Pfad erreicht das Backend. `404` mit `ErrorResponse` von
     edu-sharing: der Ingress greift nicht. `404 page not found` (Traefik): `compose.session.yml`
     nicht eingebunden oder `SESSION_HOST` falsch. `404` „nicht eingerichtet“: `MCP_SESSION_URL`
     fehlt oder der Host-Kopf kam nicht an. `502`: die Prüfung des Chat-Zertifikats scheitert
     (Log des Controllers: `upstream SSL certificate verify error`; Gegenprobe mit `openssl
     s_client` oben). `504`: der Chat-Rechner ist nicht erreichbar (Port 8443 in der
     Firewall des Anbieters, `compose.session.yml` eingebunden?).
   - Andere Ziele am Repository-Host antworten weiter wie zuvor (Server-Block, Schritt 2).
   - `curl -s https://<PUBLIC_HOST>/api/config/guide-mode` nennt `mcp_session_url`.
   - In der Redaktion angemeldet: Der Konto-Knopf in der Fußzeile zeigt die Initialen und heißt
     „Konto – angemeldet als …“; sein Menü bietet „Abmelden“.

Die Abnahme auf Staging macht der Betrieb (Plan §5, S3).
