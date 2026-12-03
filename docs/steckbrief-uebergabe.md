# Technischer Service-Steckbrief — BOERDi (WLO-Chatbot)

Nach der Vorlage „Technischer Service-Steckbrief“ (Dienste an den Maschinenraum übergeben).
Kurzfassung, Stand 2026-12-03 (Release 0.8.4, Chart nach den IT-Vorgaben vom 02.12.). Ausführlich:
[Übergabe an den Betrieb](uebergabe-betrieb.md) · [b-api-Betrieb](b-api-betrieb.md) ·
[Cluster-Checkliste](cluster-checkliste.md) · [Architektur](architektur.md).

Status: vorhanden · geprüft · In Klärung · In Nacharbeit · nicht vorhanden

## Stammdaten

| Feld | Eintrag |
|---|---|
| Service | BOERDi – Chatbot von WirLernenOnline (Dienst-ID `boerdi-chat`; Repository `edu-chatbot-sc`) |
| Funktionalität | Chat-Widget: OER finden und erklären, Themenseiten und Sammlungen, Abläufe (z. B. Themenbaum aus Dateien), Kuratieren mit WLO-Anmeldung; Studio zur Konfiguration |
| Stabile Version | vorhanden (0.8.4) |
| Technischer Owner | Jan Schachtschabel (T4) |
| Jira | vorhanden ([GEN-329](https://edu-sharing.atlassian.net/browse/GEN-329)) |
| Deployment Status | staging · prod offen |
| Repository | vorhanden ([GitHub](https://github.com/janschachtschabel/edu-chatbot-sc), privat; Release-Spiegel auf GitLab; Zugang für T6 offen) |
| OpenAPI Spec | vorhanden (`GET /openapi.json` öffentlich; volle Spec nur intern) |
| Pipeline und Git-Tags | vorhanden (GitHub Actions: Tests, Audits, OpenAPI-Prüfung; Images `ghcr.io/janschachtschabel/edu-chatbot-sc` mit Tags) |
| Endpunkte | vorhanden (öffentlich: `/widget/`, `/api/chat`, `/api/agent`, je mit `/stream`, `/studio/`; Infrastruktur: `/health`, `/ready`, `/metrics`) |
| Endpunkte auf zwei Ports | vorhanden (8100 öffentlich, 8101 intern) |
| Header / Content-Types | geprüft (`Authorization: Bearer bdt_…`, `WLO-Access-Block`, `x-client-trace-id`/B3; JSON, `text/event-stream`, Multipart) |
| Asynchrone Job-Endpunkte | vorhanden (Kestra-Aufträge mit Statusabfrage; Evaluation und Lasttest im Studio) |
| Timeout für Requests | geprüft (Strom: Lese-Timeout ≥ 120 s, Keepalive alle 10 s; Uploads bis 160 MB) |
| Readiness Status | In Nacharbeit |

## Architektur

| Feld | Eintrag |
|---|---|
| Überblick | FastAPI + LangGraph, Postgres + pgvector; Widget und Studio (Angular) im selben Image |
| Horizontale Skalierbarkeit | geprüft (ja; Valkey für Grenzen, Parallelität je Pod einstellen) |
| Integriert in B-API | geprüft (ja; Proxy-Eintrag `badboerdichat` mit Delegation — Einstellung bestätigen) |
| Schreibt Suggestions | geprüft (ja; Metadaten-Vorschläge nur mit WLO-Anmeldung und Freigabe der Person, technisch über den WLO-MCP) |
| Nutzt Routing | In Klärung (vorbereitet über `B_API_ROUTE`; Route in Produktion anlegen) |
| Nutzt API Keys | geprüft (ja; reicht das Delegations-Token durch; Hintergrundläufe mit eigenem Schlüssel) |
| Repo über B-API | In Klärung (Kestra-Start über `/rest/bapi/**`; Lesen und Schreiben über den WLO-MCP) |
| Benötigte Dienste | geprüft (b-api: LLM, Moderation, Einbettung, Jobs; WLO-MCP; Kestra-Flow `node-metadata-write`) |

## Deployment und Infrastruktur

| Feld | Eintrag |
|---|---|
| HELM | vorhanden (`deploy/helm/boerdi-chat` nach Muster-Chart und Common Lib 1.x; `helm lint --strict` und Rendern ohne Values bzw. mit allen Schaltern in der CI; im Cluster noch nicht ausgerollt) |
| Docker-Files | vorhanden (`Dockerfile`, nicht root; `deploy/compose.prod.yml` als Referenz) |
| Abschaltbare Komponenten | geprüft (ja: Reranker, Sprache, Tracing, Lasttest; externe Postgres und Valkey nutzbar) |
| Datenbank | geprüft (ja: Postgres 17 + pgvector; Migrationen als Job je Release) |
| Große Daten | geprüft (optional: Reranker-Modell ca. 135 MB auf Volume) |

## Security und Konfiguration

| Feld | Eintrag |
|---|---|
| Authentifizierung | geprüft (Chat anonym und gedrosselt; Studio mit Passwort bzw. Schlüssel; Schreiben nur mit WLO-Anmeldung) |
| Network Policy | vorhanden (aus der Common Lib, ab Werk aus; API von `bildungs-api` und dem Ingress-Controller, 8101 nur vom Monitoring; nur eingehend) |
| ENV Variablen | vorhanden (`deploy/.env.example`, vollständig, per Test geprüft) |
| Benötigte Secrets | vorhanden (`STUDIO_API_KEY`, `STUDIO_PASSWORD`, `B_API_KEY`, `DATABASE_URL`, optional `MCP_AUTH_TOKEN`) |

## Monitoring und Betrieb

| Feld | Eintrag |
|---|---|
| Prometheus | vorhanden (`/metrics` auf 8101) |
| Alarmregeln | vorhanden (PrometheusRule im Chart: serviceDown, 5xx, LLM-Fehler, p95 > 60 s, MCP, Moderation, Schlüssel, Auslastung; je Regel abschaltbar) |
| B3-Tracing | vorhanden (`x-client-trace-id`, sonst B3; an b-api und MCP weitergegeben; JSON-Logs ohne Inhalte) |

## Ressourcen und Kosten

| Feld | Eintrag |
|---|---|
| CPU, RAM und Storage | In Nacharbeit (vorläufig 0,5 CPU / 1–2 GiB je Pod; Messung unter Last offen) |
| Kostenschätzung | vorhanden (rund 0,002–0,003 USD je Zug mit gpt-6-luna; Übersicht im Studio) |

## Offene Punkte

1. Ressourcen unter Last messen.
2. Proxy-Eintrag `badboerdichat` bestätigen und darüber messen (Header, Strom, Upload).
3. LLM-Route in Produktion anlegen.
4. Grenzen je Schlüssel bzw. Person statt je IP.
5. Zugang für T6 zu Repository und Registry.
6. Eigener Schlüssel für Hintergrundläufe mit dem b-api-Team abstimmen.
7. Chart im Cluster ausrollen; `deploy/gitlab-ci.yml` (Branch-Slug, Branch-Chart, delete-pod) nach Klärung
   von Agent, Namespace und Chart-Ablage auf GitLab übernehmen.

## Abweichungen von den Deployment-Vorgaben der IT (02.12.2026)

| Vorgabe | Hier | Grund |
|---|---|---|
| Ein Name für alles | Chart und Logs `boerdi-chat`; Proxy-Eintrag `badboerdichat`, Image `wlo-chatbot-platform-v2` | Proxy und GitLab-Projekt bestehen; Umbenennung mit b-api-Admin bzw. Manuel abstimmen |
| Registry-Pfad `community` (Nr. 11) | `projects/wlo` (lokal `image.repository`) | dort baut Manuels GitLab-CI das Image heute |
| Readiness `/health` am API-Port | `/ready` am Port `management` | prüft nur die eigene Datenbank (keine fremden Dienste); `/health` am API-Port ist für das Widget öffentlich |
| `config.*` je Schlüssel | `config.env` als Map (über 100 Einstellungen) | ein Wächter hält die Map vollständig gegenüber dem Code |
| Ingress-Annotationen `{}` | SSE- und Upload-Annotationen für ingress-nginx vorbelegt | ohne sie scheitern Strom (Pufferung) und Uploads (413); wirken nur mit eingeschaltetem Ingress |
| Release-Tag `vX.Y.Z` | Tags `X.Y.Z` | bisherige Releases; die CI nimmt beides |
| Ohne Values ausrollbar | rendert und installiert; bereit erst mit `config.existingSecret` (`DATABASE_URL`) | ohne Datenbank kann der Dienst nicht antworten; das Chart bringt keine Postgres mit |

Offene Punkte der IT (Nr. 1–14): übernommen sind die Annahmen der IT — gleicher Namespace wie die b-api,
`clients: [bildungs-api]`, nur eingehend, Lib-Namespaces für Ingress und Monitoring, Chart `0.0.0-<slug>`,
Helm-Repository, Secrets nur per Name, Ordner `deploy/helm/<dienst-id>`. Nr. 11 (Registry) ist für diesen
Dienst mit `projects/wlo` beantwortet.

Gemessen am 27.11.: Ströme direkt an die b-api laufen live und über 30 s; über den
Repository-Proxy kommen sie vollständig, aber erst am Ende.
