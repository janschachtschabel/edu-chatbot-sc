# Plan für den MCP: Sitzungstausch Variante A+ (2026-12-03)

An: Entwickler von `wlo-mcp-server-sc`. Von: Chatbot (`boerdi-chat`). Stand MCP gelesen: `811e561`
(03.12.2026, nur gelesen).

Hintergrund: Der Leitfaden „Dienste übergeben“ (02.12.2026) verbietet das Weiterreichen von
Sitzungs-Cookies, erlaubt aber genau unseren Fall als Ausnahme: Ein Widget in einer edu-sharing-Seite
tauscht die Sitzung gegen ein eigenes, befristetes und widerrufbares Token. Die b-api bietet keinen Ersatz
(kein Tausch-Endpunkt, Dienst-Token nur für einen Aufruf, keine Weitergabe an einen zweiten Dienst).
Entschieden ist deshalb: **der heutige Tausch bleibt, wird aber gehärtet.** Ausführlich:
`docs/sitzungstausch-recherche.md` im Chatbot-Repository.

Gegenstück im Chatbot: `docs/plans/2026-12-03-sitzungstausch-a-plus-chatbot.md` (CA-1…CA-6).
Überblick für beide Teams: `docs/sitzungstausch-ueberblick.md`.

> **Stand 04.12. (geprüft gegen MCP `a0e89d8`, nur gelesen):** Dieser Plan ist der Tausch, der **im
> Ist-Zustand** funktioniert – am Repository-Host, an der b-api vorbei. Der Weg „Person signiert über die
> b-api“ ist nur Ausblick (unten): WLO 11.0 signiert noch nicht (die b-api antwortet 403
> `EDU_USER_NOT_VERIFIED`), und der Repository-Proxy reicht Ströme nicht durch. Umsetzung beim Chatbot
> zurückgestellt (Nutzer 04.12.); der Plan bleibt die Vorlage.

## Stand im Code (`a0e89d8`)

| Teil | Stand | Ort |
|---|---|---|
| `/auth/session`, `DisableGuest`, nur `JSESSIONID` + `INGRESSCOOKIE` | **gebaut** | `src/auth/session-exchange.ts`, `src/auth/upstream-auth.ts` |
| Frist Sitzungs-Block | **12 h, fest** (MA-2 offen) | `src/auth/access-registry.ts:100` (`SESSION_BLOCK_TTL_S`) |
| `session_confirm_required` / `session_write_limit` (MA-3) | **offen** (0 Treffer) | – |
| Helm-Chart nach IT-Vorgaben (Common Lib, NetworkPolicy, Ingress ab Werk aus) | **gebaut** (Release 1.7.0) | `deploy/helm/wlo-mcp` |
| Eigener `sessionIngress` am Repository-Host | **gebaut, ab Werk aus** | `deploy/helm/wlo-mcp/values.yaml` (`sessionIngress`, Pfad `/edu-sharing/services/wlo-mcp`) |
| NetworkPolicy-Clients | ab Werk `[bildungs-api]` – **`boerdi-chat` fehlt** | `values.yaml` (`networkPolicy.clients`) |
| Erlaubnisliste der Blöcke | Datei auf einem Volume, **eine Replik** (Chart bietet bewusst keine Repliken) | `src/auth/access-registry.ts`, `values.yaml` (`persistence`) |

## Was bleibt

- `/auth/session` mit `JSESSIONID` (und höchstens einem `INGRESSCOOKIE`), Prüfung über `-me-` mit
  `DisableGuest: true`, Sitzungs-Block `wlo2` (`k: ticket`, `sess: true`), `/auth/revoke`, Budget je
  Client-Schlüssel, `X-WLO-Client-Address`.
- Passwort- und Ticket-Anmeldung, vorbereitete Anfragen (E2), Flow-Start über `{repository}/rest/bapi/**`.

## Pakete

### MA-1 Betrieb im Cluster (Pflicht vor Produktion)

Heute läuft der MCP auf einem eigenen Rechner (nip.io); die Sitzung der Person verlässt damit den Cluster.
Das ist mit dem Leitfaden kaum zu halten.

- Helm-Chart des MCP nach den Deployment-Vorgaben der IT (Vorbild: `deploy/helm/boerdi-chat` im
  Chatbot-Repository):
  - Common Lib `edu_sharing-community-common-lib` 1.x (`https://artifacts.edu-sharing.com/repository/helm/`);
  - Values erst global, dann lokal, jeder Wert mit `## @param`; ohne eigene Values ausrollbar;
  - Service `ClusterIP`, Ingress ab Werk aus;
  - NetworkPolicy aus der Lib: `/mcp` und `/auth/*` nur vom Chatbot (`clients: [boerdi-chat]`), bei
    Bedarf von der b-api; Metriken nur von Prometheus;
  - Secrets nur per Name (`existingSecret`), `pullPolicy: Always`, `image.tag ""` → `appVersion`.
- Der Valkey- bzw. Registry-Speicher für Blöcke muss bei mehreren Pods geteilt sein (sonst gilt ein
  Block nur auf dem Pod, der ihn ausgab). Dasselbe gilt für den Zähler aus MA-3 und den Widerruf
  (`/auth/revoke`) — ohne geteilten Speicher zählt jeder Pod für sich und ein Widerruf wirkt nur auf
  einem Pod.
- **Sitzungsbindung beachten:** Aufrufe mit der Repository-Sitzung (`JSESSIONID` + `INGRESSCOOKIE`)
  gehen weiter über den Ingress des Repository-Hosts, **nicht** über den internen Service des
  Repositorys. edu-sharing-Sitzungen gelten nur auf dem Pod, der sie ausgab; am Ingress vorbei landet
  der Aufruf auf einem zufälligen Pod → Person erscheint unregelmäßig als Gast oder bekommt 401.
  Ausnahme nur, wenn die IT bestätigt, dass Sitzungen zwischen den Repository-Pods geteilt werden.
  Anmeldungen mit Ticket oder Passwort dürfen den internen Weg nehmen.
- Fertig, wenn `helm lint --strict` und `helm template` ohne Values laufen und der Chatbot den MCP über
  den Service erreicht.
- **Stand 04.12.:** Das Chart gibt es (1.7.0). Offen sind nur noch: `boerdi-chat` in
  `networkPolicy.clients`; `persistence.enabled: true` (sonst alle Blöcke nach jedem Neustart ungültig);
  Sitzungsbindung bestätigen (unten). Der geteilte Speicher wird erst mit mehreren Repliken nötig – das
  Chart hat keine; Zähler (MA-3) und Widerruf gehören dann in denselben Speicher wie die Erlaubnisliste.
- **Ein Tauschpfad (E-T1):** Nutzt der Chatbot seinen Pfad (`/edu-sharing/services/boerdi/auth/session`
  → Chatbot → `/auth/session`), bleibt `sessionIngress` des MCP aus. Zwei Regeln am Repository-Host
  wären doppelte Prüfung durch die IT und zwei Wege mit verschiedenen Drosseln.

### MA-2 Sitzungs-Block kürzer befristen

- `SESSION_BLOCK_TTL_S` (`src/auth/access-registry.ts`) von 12 h auf **2 h**, nur für Blöcke mit
  `sess: true`; Ticket- und Passwort-Blöcke unverändert.
- Einstellbar über Env (Vorschlag `WLO_SESSION_BLOCK_TTL_S`, Vorgabe 7200, Grenzen 300…43200).
- `expiresAt` in der Antwort von `/auth/session` und `/auth/status` wie heute; der Chatbot erneuert
  danach still (CA-2).
- **Bestätigung über die Erneuerung hinweg:** Ein `confirmToken`, der unter dem alten Block ausgegeben
  wurde, gilt nach einem neuen Tausch weiter, wenn es dieselbe Person ist (gleicher Kontoname aus
  `-me-`) und der Schlüssel selbst noch nicht abgelaufen ist. Sonst scheitert ein Klick in einer
  Freigabe-Box, die während der stillen Erneuerung offen war. Fremde Person → abgelehnt wie heute.
- Test: Block nach Ablauf 401; neuer Tausch mit derselben Sitzung ergibt einen neuen Block;
  `confirmToken` aus dem alten Block wird unter dem neuen Block derselben Person angenommen, unter dem
  Block einer anderen Person abgelehnt.

### MA-3 Schreiben mit dem Sitzungs-Block begrenzen

In `src/services/write/credential-gate.ts` (bzw. `registerCurationTool`), nur für Anmeldungen mit
`sess: true`:

1. **Bestätigung immer.** Jedes Werkzeug mit `requireWrite()` verlangt unter einem Sitzungs-Block den
   Bestätigungs-Schritt (`structuredContent.confirm` → `confirmToken`), auch Werkzeuge, die sonst ohne
   ihn auskommen. Ohne gültigen `confirmToken`: Fehler `session_confirm_required`.
2. **Grenze je Person.** Höchstens N Schreibvorgänge je Stunde (Vorschlag N = 30, Env
   `WLO_SESSION_WRITES_PER_HOUR`, 0 = aus). Darüber `session_write_limit` mit `retryAfter` (Sekunden).
   - **Gezählt wird je Person** (Kontoname aus `-me-`), nicht je Block — sonst setzt jeder neue Tausch
     (alle 2 h still, oder absichtlich) den Zähler zurück und die Grenze wäre wirkungslos.
   - **Gezählt wird je Werkzeugaufruf**, nicht je angelegtem Knoten. `wlo_create_collection_tree`
     legt im Ablauf „Themenbaum erstellen“ oft 40+ Sammlungen mit einem Aufruf an; je Knoten gezählt
     würde jeder größere Baum abgelehnt.
   - Gezählt im geteilten Speicher (mehrere Pods). Ein vorbereiteter Aufruf (E2) und eine Vorschau
     (Antwort mit `confirm`) zählen nicht, erst das Einlösen.
3. **Ganz oder gar nicht:** Beide Fehler kommen **vor dem ersten** Repository-Aufruf und tragen
   `outcomeOpen: false`. Ein angenommener Aufruf läuft bis zum Ende, auch wenn er die Grenze dabei
   überschreitet — nie ein halb angelegter Baum wegen der Grenze.
4. **Bekanntgeben, was jetzt eine Bestätigung braucht:** Werkzeuge, die bisher ohne Bestätigung
   schrieben und sie unter einem Sitzungs-Block neu verlangen, in `faehigkeiten` melden (Vorschlag
   `sessionConfirmTools: [...]` oder `sessionConfirmAll: true`). Der Chatbot ruft einige davon heute
   direkt auf und muss vorbereitet sein (Chatbot-Plan CA-3).

Drahtform (damit der Chatbot gegen die echte Form testet):

```json
{"isError": true,
 "structuredContent": {"error": {"code": "session_write_limit", "retryAfter": 1260,
                                 "outcomeOpen": false, "message": "…"}}}
```

```json
{"isError": true,
 "structuredContent": {"error": {"code": "session_confirm_required", "outcomeOpen": false,
                                 "message": "…"}}}
```

- Tests: Werkzeugliste mit `requireWrite()` × Sitzungs-Block ohne `confirmToken` → abgelehnt; mit
  gültigem `confirmToken` → geschrieben; 31. Schreibvorgang in der Stunde → `session_write_limit`;
  Zähler läuft über einen neuen Tausch derselben Person weiter; `wlo_create_collection_tree` mit
  50 Knoten zählt 1; abgelehnter Aufruf → kein Repository-Aufruf (Attrappe zählt 0); Passwort- und
  Ticket-Anmeldung unverändert.

### MA-4 Tausch prüfen (vermutlich schon erfüllt)

Gegen die Bedingungen des Leitfadens abhaken und mit einem Test festhalten:

- nur `JSESSIONID` und höchstens ein `INGRESSCOOKIE` werden gelesen und weitergegeben;
- jeder Repository-Aufruf mit der Sitzung trägt `DisableGuest: true`;
- weder Cookie noch Block noch Kontoname in Logs, Fehlertexten oder Metriken;
- `/auth/revoke` beendet den Block sofort, auch auf anderen Pods;
- ein Block einer beendeten Sitzung wird beim nächsten Werkzeugaufruf abgewiesen (401), nicht als Gast
  weiterbenutzt.

### MA-5 Zusammenspiel mit dem b-api-Betrieb

Bezug: `docs/mcp-plan-2026-12-04-hinter-der-b-api.md` (MV-1…MV-5).

- **`/auth/session` nie über die b-api:** nicht in `/openapi-bapi.yaml` (MV-2) und in `pathToIgnore` des
  Eintrags `wlo-mcp`. Das Repository-Cookie geht nie an die b-api (L-6).
- Der fertige Block reist in `WLO-Access-Block` (MV-1; im Eintrag unter `allowedRequestHeaders`, für
  Browser zusätzlich in der CORS-Liste der b-api), nie in `Authorization` – dort steht hinter dem Proxy
  das Delegations-Token.
- Im Cluster ruft der Chatbot den MCP direkt; der Proxy-Weg ist für Dritte.
- Nicht betroffen vom 403 der b-api für WLO 11.0: der Tausch nutzt den Repository-Proxy nicht.
  (Betroffen sind dagegen die Flows über `{repository}/rest/bapi/**` – siehe b-api-Plan, eigenes Thema.)

## Reihenfolge

1. MA-2 und MA-3 bauen (klein, sofort sicherer; der Chatbot baut CA-2/CA-3 parallel gegen die
   Drahtform oben).
2. **Ausrollen erst, wenn der Chatbot mit CA-2 und CA-3 läuft** (siehe Warnungen W-1, W-2). Am besten
   hinter Schaltern (`WLO_SESSION_BLOCK_TTL_S`, `WLO_SESSION_WRITES_PER_HOUR=0`, Schalter für
   „Bestätigung immer“), die nach dem Chatbot-Deploy eingeschaltet werden.
3. MA-4 als Testlauf.
4. MA-1 mit der IT (Chart, Namespace, NetworkPolicy, Sitzungsbindung).
5. MA-5 nur auf Wunsch.

## Warnungen (was schiefgehen kann)

| Nr. | Risiko | Folge | Gegenmittel |
|---|---|---|---|
| W-1 | MA-2 (2 h) live, Chatbot ohne CA-2 | Personen fallen alle 2 h sichtbar auf Gast zurück | erst Chatbot, dann Frist kürzen |
| W-2 | MA-3 live, Chatbot ohne CA-3 | neue Codes erscheinen als allgemeiner Fehler; Werkzeuge, die neu eine Bestätigung verlangen, kann der Chatbot als „erledigt“ oder „nichts zu ändern“ missdeuten | erst Chatbot; `faehigkeiten` meldet die Liste (MA-3 Punkt 4) |
| W-3 | Grenze je Knoten oder Prüfung mitten im Aufruf | Themenbaum abgelehnt oder halb angelegt | je Aufruf zählen, vor dem ersten Repository-Aufruf prüfen |
| W-4 | Grenze je Block | Zähler springt bei jedem Tausch auf 0, Grenze wirkungslos | je Person zählen |
| W-5 | MCP im Cluster ruft das Repository über den internen Service | Sitzung auf fremdem Pod unbekannt → Gast/401, nur manchmal (schwer zu finden) | Sitzungsaufrufe über den Ingress des Repository-Hosts |
| W-6 | Mehrere Pods ohne geteilten Speicher | Block, Zähler und Widerruf gelten nur auf einem Pod | Valkey/Registry geteilt, Test mit 2 Pods |
| W-7 | `confirmToken` an den Block gebunden | Klick in offener Freigabe-Box scheitert nach stiller Erneuerung | Schlüssel gilt für dieselbe Person weiter (MA-2) |
| W-8 | Kürzere Frist → häufigerer Tausch | mehr Last am Tausch; Schulnetze hinter einer Adresse treffen die Drossel des Chatbots (10/min je Adresse) eher | Drossel im Chatbot beobachten (CA-1-Probe), MCP-Budget je Client-Schlüssel prüfen |
| W-9 | Logs beim Fehlersuchen | Cookie, Block oder Kontoname landen doch in Logs (MA-4) | Test in MA-4 bleibt Pflicht, auch für neue Fehlerwege aus MA-3 |

| W-10 | `/auth/session` in der Proxy-Spec oder ohne `pathToIgnore` | Repository-Cookie bei der b-api | MV-2-Verbotsliste + Test; `pathToIgnore` |
| W-11 | `sessionIngress` des MCP und Pfad des Chatbots gleichzeitig aktiv | zwei Tauschwege, Drossel/Herkunftsprüfung nur auf einem | E-T1: nur einer |
| W-12 | `persistence` aus | nach jedem Neustart alle Blöcke ungültig → alle Personen tauschen neu (Drossel) | `persistence.enabled: true` |

## Ausblick: Weg über die b-api (später)

Langfristig könnte die Person signiert vom Repository über die b-api kommen (`X-Edu-User-Assertion`,
Delegations-Token) – dann bräuchte es keinen Block im Browser. Dafür fehlen heute: Signierung in WLO 11.0,
Weitergabe der Person an Dienste durch die b-api, Schreiben über die b-api (die Fassade hat nur lesende
Pfade), ein stromfähiger Repository-Proxy. Bis dahin gilt dieser Plan.

## Rückmeldung an uns

- Version des MCP, ab der MA-2 und MA-3 gelten (der Chatbot sieht die Version nicht; bitte in
  `faehigkeiten` bzw. `/auth/status` melden, z. B. `sessionWriteLimit: 30`, `sessionBlockTtlS: 7200`).
- Service-Name und Port im Cluster für `MCP_SERVER_URL`.
- Welche Werkzeuge unter einem Sitzungs-Block neu eine Bestätigung verlangen (MA-3 Punkt 4).
- Ob Repository-Aufrufe mit der Sitzung im Cluster über den Ingress laufen (MA-1, W-5).
