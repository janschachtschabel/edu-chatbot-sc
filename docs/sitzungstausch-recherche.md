# Sitzungstausch edu-sharing ↔ Chatbot ↔ MCP – Recherche und Optionen

Infodokument zum Nachnutzen (Stand 2026-12-03). Was beschlossen und geplant ist, steht im Plan
[`plans/2026-12-03-sitzungstausch-nach-b-api.md`](plans/2026-12-03-sitzungstausch-nach-b-api.md);
hier stehen die Grundlagen, damit eine spätere Entscheidung nicht neu recherchiert werden muss.

## 1. Die Frage

Ein Widget sitzt in einer edu-sharing-Seite, in der die Person angemeldet ist. Wie bekommen Chatbot und
MCP die Rechte dieser Person, ohne zweite Anmeldung und im Einklang mit dem Leitfaden „Dienste übergeben“
und der b-api?

Randbedingungen aus Messungen (2026-08-12 bis 2026-11-19, Staging):

- Das Sitzungs-Cookie `JSESSIONID` ist `HttpOnly` mit `Path=/edu-sharing`. Ein Skript kann es nicht
  lesen; der Browser schickt es nur an Adressen unter `/edu-sharing` auf dem Repository-Host.
- Kein Endpunkt des Repositorys gibt einem Browser ein weiterreichbares Ticket (321 Pfade der
  OpenAPI geprüft).
- Eine unbekannte oder beendete Sitzung antwortet still mit 200 als Gast `esguest`. Erst mit
  `DisableGuest: true` kommt 401. Entscheidend ist immer der ausgewiesene Name, nie der Status.
- Schreiben allein mit dem Sitzungs-Cookie geht; das Repository verlangt kein CSRF-Token.
- Der md-editor nutzt dasselbe Muster: eigener Pfad am Repository-Host (`/edu-sharing/services/md-editor/`)
  aus seinem eigenen Chart, läuft so auf Staging.

## 2. Leitfaden „Dienste übergeben“ (02.12.2026)

- **Grundregel:** keine Session-Cookies weiterreichen.
- **Ausnahme (genau unser Fall):** Ein Widget in einer edu-sharing-Seite darf die Sitzung gegen ein
  eigenes, befristetes und widerrufbares Token tauschen. Bedingungen:
  - Pfad auf dem Repository-Host unter `/edu-sharing`,
  - `Origin` des Repositorys Pflicht, nur JSON, keine CORS-Header,
  - nur `JSESSIONID` und `INGRESSCOOKIE`,
  - jeder Repository-Aufruf mit `DisableGuest: true`.
  Für Crawler bleibt es verboten.
- **Delegation:** Ein Dienst hinter der b-api bekommt ein Token `bdt_…` (in `Authorization` oder einem
  `delegationHeader`). Er reicht es unverändert nur an die b-api weiter, speichert und loggt es nie.
  Es gilt nur, solange der Aufruf läuft (höchstens 6 h). Schreiben, Hochladen und Jobs starten gehen
  damit nicht.
- **Person nur über das Repository:** Die b-api nimmt eine Person nur an, wenn der Repository-Proxy
  `/bapi/**` für sie bürgt (User-Assertion, signiert mit dem Schlüssel des Repositorys).
  `X-Edu-User-Id` und `X-Edu-App-*` sind abgeschafft (mit Schlüssel 403 `LEGACY_HEADERS`).
- **Flows:** Flows mit Repository-Scopes werden über `/bapi/**` im Kontext der Person gestartet; die
  b-api friert die Person im `bapi_token` ein. Empfehlung für Dienste: Start durch die Person aus Frontend
  oder Repository, der Dienst liest höchstens Ergebnisse (offener Punkt „Job-Start durch Dienste“).
- **Eigene Personen-Anmeldung eines Dienstes** (MCP mit OAuth oder Zugangsblock): hinter dem Proxy eine
  zweite, freigegebene Kopfzeile, weil `Authorization` belegt ist.
- **Repository-Pfade der b-api:** zehn lesende Pfade unter `/api/v1/edu-sharing/repo/…`; es fehlen u. a.
  Kinderliste, Eltern, Verwendungen, Rechte, Löschen, Verschieben. Multipart über den Repository-Proxy
  liefert 415. Ob Streams für Dienste nach etwa 30 s abbrechen, ist offen.

## 3. b-api im Code (`edu-sharing/community/bildungs-api`, Branch `develop`, `6e42873`, 01.12.2026)

Gelesen per flachem Klon von `scm.edu-sharing.com` (Zugang über das eigene GitLab-Konto). Pfade relativ zu
`app/src/main/kotlin/org/edusharing/bildungsapi/`.

| Befund | Stelle |
|---|---|
| Kein Endpunkt tauscht Sitzung oder Ticket gegen ein Token für Dienste; `/administration/authentication/validateSession` ist leer und nur für Admins | `authentication/controller/AuthenticationController.kt` |
| User-Assertion: RS256/RS512, `typ bapi-user+jwt`; gebunden an Methode, Pfad samt Query und den Schlüssel des Aufrufers; `jti` nur einmal (Nonce-Speicher); Lebensdauer etwa 30 s. Nur mit einem API-Schlüssel, zu dem eine Repository-Registrierung gehört | `edusharingrepo/assertion/EduUserAssertionFilter.kt`, `UserAssertion.kt`, `EduUserNonceStore.kt` |
| Token-Arten: `JOB` (lebt mit dem Job) und `SERVICE` (lebt, solange der Datensatz des Aufrufs besteht). Aus einem Dienst-Token wird kein weiteres (keine Ketten); nur ein Job-Token darf ein Dienst-Token für `proxy:<name>` ableiten | `delegation/DelegationService.kt` (`issue`, `authenticate`) |
| Scopes: `llm`, `edu-sharing-llm`, `edu-sharing-repo` (lesen), `edu-sharing-repo-write` (Metadaten, Sammlungs-Referenzen, Vorschläge), `edu-sharing-repo-content` (Inhalt ersetzen, Material anlegen), `proxy:<dienst>` | `delegation/DelegationScopes.kt` |
| Ein Token trägt nie Rollen, Routen-Verwaltung oder Job-Rechte; Repository-Rechte nur mit passendem Scope | `DelegationScopes.carriesAuthority` |
| Ein Delegations-Token startet nie einen Job | `jobs/Caller.kt` |
| Der Proxy entfernt beim Weiterreichen `X-API-KEY` und ein `Bearer` ohne `X-API-KEY` | `proxy/utils/CallerCredentials.kt` |
| Schreiben nur mit verifizierter Person (`EDU_USER_REQUIRED`); Audit-Zeile vor dem Schreiben (fail-closed, sonst 503 `AUDIT_UNAVAILABLE`); Grenzen je Job (Schreibvorgänge, Anlagen, Bytes) und je Schlüssel und Minute | `edusharingrepo/write/RepoCaller.kt`, `RepoWriteGuard.kt` |
| Die b-api holt das Repository-Ticket der Person selbst (App-Signatur `user appId timestamp`), Cache 5 min je Person, nie geteilt | `edusharingrepo/adapter/common/AuthorizationClient.kt`, `EduTicketCache.kt` |
| Höchstens 20 unfertige Jobs je Schlüssel (429); alle Personen über das Repository teilen dessen Schlüssel | `jobs/JobService.kt` |

### Stand der Repository-Fassade im Code

Lesen (`edusharingrepo/controller/EduSharingRepoMirrorReadController.kt`, Recht `EDU_SHARING_REPO_READ`),
alle unter `/api/v1/edu-sharing/repo`, Pfade wie im Repository:

| Pfad | Zweck |
|---|---|
| `GET /node/v1/nodes/{repo}/{node}/metadata` | Metadaten (`propertyFilter` Vorgabe `-all-`, `version`) |
| `GET /node/v1/nodes/{repo}/{node}/textContent` | Volltext des Repositorys (`text`, `html`, `raw`) |
| `GET /eduservlet/download` | Datei |
| `GET /collection/v1/collections/{repo}/{id}` | Sammlung |
| `GET /collection/v1/collections/{repo}/{id}/children/references` | Inhalte einer Sammlung (Seiten, Sortierung) |
| `GET /collection/v1/collections/{repo}/{id}/children/collections` | Unter-Sammlungen |
| `POST /search/v1/queries/{repo}/{mds}/{query}` | Suche |
| `GET /suggestions/v1/{repo}/{node}` und `…/raw` | Metadaten-Vorschläge |

Schreiben (`EduSharingRepoMirrorWriteController.kt`, Recht `EDU_SHARING_REPO_WRITE`):

| Pfad | Zweck |
|---|---|
| `POST /node/v1/nodes/{repo}/{node}/metadata` | Metadaten; schreibt nur Abweichungen, prüft `ifVersionLabel`/`ifModifiedAt` (409), liest nach dem Schreiben nach |
| `POST /node/v1/nodes/{repo}/{node}/content` | Datei ersetzen (Multipart) |
| `POST /folders/{id}/materials` | Material anlegen (Multipart, `EduSharingRepoMaterialController.kt`) |
| `PUT /collection/v1/collections/{repo}/{id}/references/{node}` | in Sammlung aufnehmen |
| `POST`/`PATCH`/`DELETE /suggestions/v1/{repo}/{node}` | Vorschläge anlegen, Status setzen, löschen |

Was das für uns heißt:

- **Fehlt:** Ordnerinhalt (Kinder eines Knotens), Eltern, Verwendungen, Rechte; Sammlung anlegen,
  umbenennen, verschieben; Referenz entfernen; Knoten löschen. `GET /api/v2/nodes/{id}` aus dem Leitfaden
  steht nicht in diesem Code.
- **Schreiben geht nicht nur in Flows.** Der Schreib-Controller verlangt nur das Recht
  `EDU_SHARING_REPO_WRITE` und eine bestätigte Person (`RepoCaller`). Ein Aufruf über den Repository-Proxy
  mit dessen Schlüssel dürfte also schreiben, wenn dieser Schlüssel das Recht hat. Die Grenzen je Job
  greifen dann nicht, die Grenze je Schlüssel und Minute und das Audit schon. Ob der Repository-Schlüssel
  das Recht hat, ist Konfiguration und unbekannt.
- **Die Fassade ist sorgfältiger als das Repository selbst:** Sie schreibt nur Abweichungen, erkennt
  Versionskonflikte und liest nach. Das stille Verwerfen beim Schreiben, das wir heute selbst abfangen,
  fängt sie ab.
- **Stand:** 41 Testdateien zum Repository-Teil; kein TODO in den Pfaden. Ob alles live gegen das
  Staging-Repository funktioniert, belegt der Code nicht; der Leitfaden nennt nur eine Momentaufnahme
  aus dem Betrieb des MCP (15./16.11.). Datei ersetzen und Material anlegen gehen über den
  Repository-Proxy nicht (Multipart → 415), nur direkt an der b-api oder im Flow.

Nicht lesbar: der Repository-Proxy `BApiProxyService` (edu-sharing-Repository, Repo für uns nicht
erreichbar) und `edu-sharing/ci-cd-components/kubernetes`.

**Folgerungen:**

- Einen b-api-eigenen Ersatz für den Tausch gibt es nicht.
- Hinter der b-api bekäme der MCP keine Person: Ein Dienst-Token des Chatbots wird beim Aufruf von
  `proxy:wlo-mcp` nicht weitergegeben, und ein neues Token entsteht daraus nicht.
- Schreiben über die b-api geht nur in Flows; dort aber mit Protokoll und Grenzen.

## 4. Unser Stand (Chatbot main `2cb58e7`, MCP `811e561`)

```
Widget (Repository-Seite) --Cookie--> /edu-sharing/services/boerdi/auth/session (Ingress am Repository-Host)
  --> Chatbot POST /api/auth/session --> MCP /auth/session (prüft -me- mit DisableGuest)
  <-- Sitzungs-Block wlo2 (k: ticket, sess: true, 12 h)
Widget --WLO-Access-Block--> Chatbot --> MCP: liest und schreibt mit der Sitzung,
                                         startet Flows über {repository}/rest/bapi/** als die Person
```

| Leitfaden-Bedingung | Umsetzung |
|---|---|
| Pfad unter `/edu-sharing` | Chart `deploy/helm/boerdi-session-ingress` |
| `Origin` Pflicht, nur JSON | `backend/src/boerdi/api/sitzung.py` |
| nur `JSESSIONID` und `INGRESSCOOKIE` | `backend/src/boerdi/services/mcp/sitzung_tausch.py` (`sitzungs_cookies`) |
| `DisableGuest: true` | MCP `src/auth/upstream-auth.ts` |
| befristet, widerrufbar | MCP `SESSION_BLOCK_TTL_S` (12 h), `/auth/revoke` |

Lücken: Tauschpfad auf Staging fehlt (404 am 19.11.); MCP läuft außerhalb des Clusters (nip.io), die
Sitzung verlässt also den Cluster; Schreibwerkzeuge nehmen auch den Sitzungs-Block.

Weitere Betriebsformen, die es schon gibt:

- **Ticket der einbettenden Seite** (Attribut `ticket`, Vorbild md-editor) → MCP `/auth/ticket`.
- **Vorbereitete Anfragen (E2–E4):** Der MCP schreibt nicht selbst, das Widget führt eine einzelne Anfrage
  same-origin aus (Sammlung aufnehmen/entfernen, Metadaten-Vorschläge).
- **Anmeldung beim MCP** mit Passwort (Anmelde-Knopf).

## 5. Optionen

Bewertet nach Sicherheit, Funktion, Betrieb, Aufwand und Abhängigkeit. „Person“ = die im Repository
angemeldete Person.

### A – Tausch wie heute (gewählt, gehärtet als „A+“)

Der MCP hält die getauschte Sitzung und liest und schreibt damit direkt am Repository.

Vorteile:

- **Funktion:** alles, was der MCP heute kann – auch Ordner durchsuchen, Sammlungen anlegen,
  umbenennen, verschieben, mehrschrittige Schreibfälle. Uploads gehen.
- **Leitfaden:** ausdrücklich erlaubte Ausnahme; alle Bedingungen sind umgesetzt (§4).
- **Aufwand:** gebaut und getestet (Chatbot, MCP, Widget, Chart). Offen ist vor allem Betrieb:
  Tauschpfad auf Staging, MCP im Cluster.
- **Unabhängig von der b-api:** keine Wartezeit auf neue Pfade, keine Grenze von 20 Jobs, keine
  ungeklärten Streams oder Multipart-Fehler.
- **Rechte:** Das Repository entscheidet mit den echten Rechten der Person; nichts wird nachgebaut.
- **Abmelden wirkt:** Abmelden im Repository beendet die Sitzung; die Wache vor jedem Abruf merkt das.

Nachteile:

- **Großer möglicher Schaden:** Der MCP hält eine Sitzung, die schreiben darf (heute 12 h). Ein Fehler,
  ein Einbruch beim MCP oder eine untergeschobene Anweisung im Chat (Prompt-Injection) kann im Namen
  der Person schreiben – mit allen ihren Rechten, nicht nur denen, die der Chat braucht.
- **Sitzung verlässt den Browser:** Ein Server hält das Sitzungs-Cookie. Heute liegt der MCP sogar
  außerhalb des Clusters.
- **Kein Protokoll in der b-api:** Schreibvorgänge erscheinen nur im Repository, nicht im Audit der
  b-api; keine Grenzen je Vorgang.
- **Doppelte Sorgfalt nötig:** Nachlesen nach dem Schreiben, Versionskonflikte und stilles Verwerfen
  muss der MCP selbst abfangen (die Fassade der b-api könnte das).
- **Auf Dauer quer zur Linie der IT:** Der Leitfaden will Personen über die b-api; A bleibt eine Ausnahme,
  die bei jeder Prüfung begründet werden muss.

Härtung A+: MCP im Cluster, Block 2 h, Schreiben mit dem Sitzungs-Block nur mit gebundener Bestätigung
und Grenze je Block. Damit sinkt der mögliche Schaden, er bleibt aber grundsätzlich bestehen.

### B – Alles über die b-api

Jeder Chat-Zug aus der Repository-Seite läuft über `/edu-sharing/rest/bapi/api/v1/proxy/boerdi-chat/…`.
Chatbot (und, nach T-1, der MCP) arbeiten mit dem Token des Zugs.

Vorteile:

- **Sicherheit:** Kein Server hält eine Sitzung. Das Token gilt nur während des Zugs und nur für die
  Scopes; Schreiben ist damit gar nicht möglich.
- **Leitfaden:** genau der vorgesehene Weg; keine Ausnahme zu begründen.
- **Kosten und Grenzen je Person** in der b-api; LLM-Kosten laufen auf den Schlüssel des Repositorys.
- **Weniger eigener Code auf Dauer:** Tausch, Sitzungs-Block, `MCP_SESSION_URL` und
  `boerdi-session-ingress` entfallen.

Nachteile:

- **MCP ohne Person:** Ohne T-1 bekommt der MCP hinter dem Chatbot kein Token; persönliches Lesen über
  den MCP geht dann nicht.
- **Lesen eingeschränkt:** nur die Pfade aus §3; kein Ordnerinhalt, keine Eltern, keine Verwendungen.
  Ob die vorhandenen Pfade live vollständig funktionieren, ist nicht belegt.
- **Kein Schreiben im Zug:** nur über Flows oder einen eigenen Weg (C).
- **Uploads:** Multipart über den Repository-Proxy liefert 415.
- **Lange Antworten:** Ob Streams und Züge über 30 s durch beide Proxys kommen, ist offen; agentische
  Züge dauern oft länger.
- **Last und Ausfall:** Jeder Zug geht zusätzlich durch Repository und b-api; fällt eines aus, fällt der
  Chat in Repository-Seiten aus.
- **Aufwand:** groß, und der größte Teil hängt an Änderungen der b-api (T-1, T-2, T-4, T-5).

### C – Mischform: Tausch nur zum Lesen, Schreiben über die b-api

Der MCP liest weiter mit der getauschten Sitzung, darf damit aber nicht mehr schreiben. Geschrieben wird
über die b-api im Kontext der Person, ausgelöst im Browser. Zwei Spielarten:

- **C1 – Flow:** Das Widget startet einen freigegebenen Kestra-Flow same-origin
  (`POST /edu-sharing/rest/bapi/api/v1/jobs/flows/{ns}/{id}`); der Flow schreibt über die Fassade.
- **C2 – Fassade direkt:** Das Widget ruft den Schreibpfad der Fassade same-origin über den
  Repository-Proxy (`/edu-sharing/rest/bapi/api/v1/edu-sharing/repo/…`). Kein Flow nötig; geht nur, wenn
  der Repository-Schlüssel `EDU_SHARING_REPO_WRITE` hat (§3) – vorher klären (T-8).

Vorteile:

- **Sicherheit:** Die Sitzung beim MCP kann nicht mehr schreiben; der mögliche Schaden sinkt auf Lesen.
  Jeder Schreibvorgang braucht einen Klick der Person im Browser.
- **Protokoll und Sorgfalt der b-api:** Audit vor dem Schreiben, nur Abweichungen, Versionsprüfung,
  Nachlesen; bei C1 zusätzlich Grenzen je Flow.
- **Leitfaden:** Flow-Start durch die Person ist die Empfehlung; die Ausnahme gilt nur noch fürs Lesen.
- **Ohne Änderung an der b-api** (C1 sofort, C2 nach Klärung des Rechts).
- **Bausteine gibt es:** vorbereitete Anfragen im Widget (E2–E4), Freigabe-Box (Paket S), Flow-Katalog im
  Studio, der Flow `node-metadata-write`.

Nachteile:

- **Funktionsverlust:** Sammlung anlegen, umbenennen, verschieben, Referenz entfernen und Löschen kann die
  Fassade nicht (T-3). Bis dahin fallen diese Fälle in Repository-Seiten weg oder bleiben bei A.
- **Uploads:** Datei ersetzen und Material anlegen gehen über den Repository-Proxy nicht (415); bei C2
  also gar nicht, bei C1 nur, wenn der Flow die Datei selbst holt.
- **Grenze 20 Jobs** für alle Personen gemeinsam (C1).
- **Nur in Repository-Seiten:** Außerhalb fehlt das Cookie; dort schreibt nur, wer sich beim MCP selbst
  anmeldet.
- **Aufwand mittel:** Flow-Start oder Fassaden-Aufruf im Widget, Rückmeldung an den Vorgang, je
  Schreibart ein Flow (C1), Umbau der Schreibwerkzeuge im MCP.
- **Zwei Wege zu pflegen:** Lesen über den MCP mit Sitzung, Schreiben über die b-api.

### Vergleich

| | A (A+) | B | C1 (Flow) | C2 (Fassade direkt) |
|---|---|---|---|---|
| Wer hält die Sitzung | MCP (2 h) | niemand | MCP (nur lesend) | MCP (nur lesend) |
| Schreiben im Namen der Person | MCP | nicht im Zug | Flow, Start im Browser | Browser über b-api |
| Möglicher Schaden bei Einbruch beim MCP | lesen und schreiben | keiner | lesen | lesen |
| Protokoll in der b-api | nein | ja | ja, mit Grenzen je Flow | ja |
| Sammlungen anlegen/umbenennen/verschieben | ja | nein | nein (T-3) | nein (T-3) |
| Uploads | ja | 415 | nur im Flow | 415 |
| Lange Antworten | ja | offen | ja | ja |
| Hängt an der b-api | nein | stark | wenig | Recht des Schlüssels |
| Leitfaden | Ausnahme | voll | Ausnahme fürs Lesen | Ausnahme fürs Lesen |
| Aufwand | klein (vor allem IT) | groß | mittel | klein bis mittel |

**Einschätzung:** A+ ist heute der vernünftige Weg, solange die Fassade nicht belegt ist. C2 wäre der
kleinste Schritt zu mehr Sicherheit, sobald klar ist, ob der Repository-Schlüssel schreiben darf und die
Pfade live funktionieren. B lohnt erst, wenn T-1, T-2 und T-4 erfüllt sind.

## 6. Offene Fragen an T6 / b-api

- **T-1** Darf ein Dienst-Token ein Token für einen benannten Dienst (`proxy:<name>`) ableiten? Heute nur
  aus Job-Token (`DelegationService.issue`).
- **T-2** Lesepfade: Kinderliste, Eltern, Verwendungen, Sammlungssuche. Und: Funktionieren die zehn
  vorhandenen Pfade vollständig?
- **T-3** Schreibpfade: Sammlung anlegen, umbenennen, verschieben.
- **T-4** Multipart über den Repository-Proxy (heute 415).
- **T-5** Streams für Dienste: kommt `text/event-stream` durch, gilt der 30-s-Abbruch?
- **T-6** Job-Grenze je Person statt je Schlüssel.
- **T-7** Darf ein Widget Flows same-origin über `/rest/bapi/**` starten, und welcher Schlüssel gilt dabei?
- **T-8** Hat der Schlüssel des Repository-Proxys `EDU_SHARING_REPO_WRITE`, und ist der direkte Schreibaufruf
  über `/bapi/**` (ohne Flow) gewollt? Voraussetzung für C2.

## 7. Wann neu entscheiden

- Die b-api-Pfade sind gemessen (Plan B-8) und vollständig → C prüfen; mit T-8 zuerst C2.
- T-1, T-2 und T-4 sind erfüllt → B prüfen; dann entfallen Tausch, `MCP_SESSION_URL` und
  `boerdi-session-ingress`.
- Der Betrieb verlangt Protokoll aller Schreibvorgänge in der b-api → C.

## 8. Quellen

- Leitfaden „Dienste übergeben“ und „Deployment-Vorgaben der IT“ (02.12.2026), Abschnitte Delegation,
  Personen-Nachweis, Sicherheit, Kestra, offene Punkte.
- b-api `develop` `6e42873`; Doku dort: `docs/kestra-integration.md`, `docs/offene-punkte.md`.
- Pläne: `plans/2026-08-12-einbettung-ohne-repo-aenderung.md`, `plans/2026-11-15-anmeldung-aus-der-sitzung.md`,
  `plans/2026-11-17-b-api-delegation-und-upload.md`, `plans/2026-11-19-dokument-entwurf-und-sitzung.md`,
  `plans/2026-12-03-sitzungstausch-nach-b-api.md`.
- MCP: `src/auth/session-exchange.ts`, `access-registry.ts`, `upstream-auth.ts`, `services/write/credential-gate.ts`,
  `services/bapi/jobs.ts`; Antworten `docs/plans/2026-11-15-antwort-chatbot-sitzung.md`.
