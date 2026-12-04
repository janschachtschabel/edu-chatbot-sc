# Plan: Sitzungstausch edu-sharing ↔ Chatbot ↔ MCP nach Leitfaden und b-api (2026-12-03)

Für zwei Leser: den Chatbot (dieses Repository) und den MCP-Entwickler (`wlo-mcp-server-sc`).
Auftrag (Nutzer, 03.12.): den Sitzungstausch an die Vorgehensweise des Leitfadens „Dienste übergeben“
und an die b-api anpassen.

> **Entscheid Nutzer 03.12.: Weg A bleibt – gehärtet („A+“, §4).** Begründung: Ob die zehn
> Repository-Pfade der b-api schon voll funktionieren, ist nicht belegt. A ist gebaut, entspricht der
> Leitfaden-Ausnahme und ist der kleinste Schritt. Der Umbau auf Flows (früher Stufen 1–2, jetzt §5 „C,
> später“) und der Weg über die b-api (§6) bleiben als Option, erst nach einer Messung der b-api-Pfade.

Stand der Quellen, alles nur gelesen:

- Leitfaden „Dienste übergeben“ und „Deployment-Vorgaben der IT“ (02.12.2026), Abschnitte Delegation,
  Personen-Nachweis, Sicherheit, Kestra, offene Punkte.
- b-api `edu-sharing/community/bildungs-api`, Branch `develop`, `6e42873` (01.12.2026).
- MCP `wlo-mcp-server-sc` `811e561` (03.12.2026).
- Chatbot main `2cb58e7` (Release 0.8.4).
- Nicht lesbar: der Repository-Proxy `BApiProxyService` (edu-sharing-Repository). Was er tut, steht
  hier nach dem Leitfaden.

Ausführungspläne A+: Chatbot [`2026-12-03-sitzungstausch-a-plus-chatbot.md`](2026-12-03-sitzungstausch-a-plus-chatbot.md) (CA-1…CA-6), MCP [`../mcp-plan-2026-12-03-sitzungstausch-a-plus.md`](../mcp-plan-2026-12-03-sitzungstausch-a-plus.md) (MA-1…MA-5).

Recherche, alle Optionen mit Vor- und Nachteilen und Stand der b-api-Fassade: [`../sitzungstausch-recherche.md`](../sitzungstausch-recherche.md).

Vorgänger: `2026-11-15-anmeldung-aus-der-sitzung.md` (SA-1…SA-18), `2026-11-17-b-api-delegation-und-upload.md`,
`2026-11-17-mcp-wuensche-b-api-flows.md`, `2026-11-19-dokument-entwurf-und-sitzung.md` (Tauschpfad am
Repository-Host).

## 1. Ist

```
Widget (Repository-Seite) --Cookie--> /edu-sharing/services/boerdi/auth/session (Ingress am Repository-Host)
  --> Chatbot POST /api/auth/session --> MCP /auth/session (prüft -me- mit DisableGuest)
  <-- Sitzungs-Block wlo2 (k: ticket, sess: true, 12 h)
Widget --WLO-Access-Block--> Chatbot --> MCP: liest UND schreibt mit dem JSESSIONID der Person,
                                         startet Kestra-Flows über {repository}/rest/bapi/** als die Person
```

- Der MCP läuft außerhalb des Clusters (nip.io). Die Sitzung der Person verlässt also den Cluster.
- Der Tauschpfad fehlt auf Staging (zuletzt 404, Befund S3 vom 19.11.).
- Schreibwerkzeuge (`credential-gate.ts`) nehmen jede persönliche Anmeldung an, auch den Sitzungs-Block.
- Flow-Start: der MCP ruft `/rest/bapi/api/v1/jobs/flows/…` mit der Sitzung (`services/bapi/jobs.ts`).

## 2. Was gilt

### Leitfaden

- „Keine Session-Cookies weiterreichen.“ Ausnahme für genau unseren Fall: Ein Widget in einer
  edu-sharing-Seite tauscht die Sitzung gegen ein eigenes, befristetes und widerrufbares Token. Bedingungen:
  Pfad unter `/edu-sharing` am Repository-Host, `Origin` des Repositorys Pflicht, nur JSON, keine
  CORS-Header, nur `JSESSIONID` und `INGRESSCOOKIE`, jeder Repository-Aufruf mit `DisableGuest: true`.
- Ein Dienst bekommt von der b-api ein Delegations-Token `bdt_…`. Er reicht es unverändert nur an die
  b-api weiter, speichert und loggt es nie. Es gilt nur, solange der Aufruf läuft.
- Schreiben, Hochladen und Jobs starten geht mit dem Delegations-Token nicht.
- Empfohlener Flow-Start: durch die Person über `/bapi/**` aus Frontend oder Repository. Der Chatbot
  liest höchstens Ergebnisse (offener Punkt „Job-Start durch Dienste“).
- Ein Dienst mit eigener Personen-Anmeldung braucht hinter dem Proxy eine zweite, freigegebene Kopfzeile
  (`Authorization` ist belegt).

### b-api (Code, `develop`)

| Befund | Stelle |
|---|---|
| Kein Endpunkt tauscht eine Sitzung oder ein Ticket gegen ein Token für Dienste. `/administration/authentication/validateSession` ist leer und nur für Admins | `authentication/controller/AuthenticationController.kt` |
| Die Person kommt nur über `X-Edu-User-Assertion`: signiert vom Repository, gebunden an Methode, Pfad samt Query und den Schlüssel; einmalig (`jti`), etwa 30 s | `edusharingrepo/assertion/EduUserAssertionFilter.kt`, `UserAssertion.kt` |
| Dienst-Token (`SERVICE`) gelten, solange der Datensatz ihres Aufrufs besteht; aus einem Dienst-Token wird kein weiteres („no chains“). Nur ein Job-Token darf ein Dienst-Token für `proxy:<name>` ableiten | `delegation/DelegationService.kt` (`issue`) |
| Der Proxy entfernt beim Weiterreichen `X-API-KEY` und ein `Bearer` ohne `X-API-KEY` | `proxy/utils/CallerCredentials.kt` |
| Neue Schreib-Fassade: Scopes `edu-sharing-repo-write` (Metadaten, Sammlungs-Referenzen, Vorschläge) und `edu-sharing-repo-content` (Inhalt ersetzen, Material anlegen) | `delegation/DelegationScopes.kt` |
| Schreiben nur mit verifizierter Person (`EDU_USER_REQUIRED`), Audit vor dem Schreiben (fail-closed), Grenzen je Job (Schreibvorgänge, Anlagen, Bytes) und je Schlüssel und Minute | `edusharingrepo/write/RepoCaller.kt`, `RepoWriteGuard.kt` |
| Ein Delegations-Token startet nie einen Job | `jobs/Caller.kt` |
| Die b-api holt das Repository-Ticket der Person selbst (App-Signatur), Cache 5 min je Person | `adapter/common/AuthorizationClient.kt`, `EduTicketCache.kt` |
| Höchstens 20 unfertige Jobs je Schlüssel; alle Personen über das Repository teilen dessen Schlüssel | `jobs/JobService.kt` |

**Folge:** Einen b-api-eigenen Ersatz für den Tausch gibt es nicht. Ohne Änderung an der b-api bekäme der
MCP hinter der b-api keine Person.

## 3. Zielbild (A+)

Grundsatz: **Der Tausch bleibt, wie er ist; gehärtet wird, wo die Sitzung hingeht und wie lange und wie oft
mit ihr geschrieben werden darf.**

```
Widget (Repository-Seite) → Tauschpfad am Repository-Host → Chatbot → MCP im Cluster
MCP liest und schreibt mit der Sitzung (DisableGuest), Schreiben nur mit gebundener Bestätigung und Grenze je Block
Flows: Start wie heute über {repository}/rest/bapi/** im Kontext der Person
```

## 4. A+ – Aufgaben

### MCP

- **M-3 Im Cluster betreiben (Pflicht vor Produktion).** Chart des MCP nach denselben IT-Vorgaben wie
  `deploy/helm/boerdi-chat` (Common Lib, `ClusterIP`, NetworkPolicy nur vom Chatbot und, falls nötig,
  von der b-api). Damit verlässt `JSESSIONID` den Cluster nicht. Bis dahin auf Staging nur Testkonten.
- **M-4 Tausch prüfen und Block kürzer befristen.** `/auth/session` nimmt nur `JSESSIONID` und höchstens
  ein `INGRESSCOOKIE`, schickt jeden Repository-Aufruf mit `DisableGuest`, loggt weder Cookie noch
  Block noch Kontoname. `SESSION_BLOCK_TTL_S` von 12 h auf 2 h; das Widget tauscht still neu, solange
  die Sitzung lebt (die Wache vor jedem Abruf gibt es schon).
- **M-6 Schreiben mit dem Sitzungs-Block begrenzen.** Schreibwerkzeuge unter `sess: true` nur, wenn der
  Aufruf die gebundene Bestätigung trägt (Paket „gebundene Bestätigung“, `nicht_von_der_person`).
  Dazu eine Grenze je Block (Vorschlag 30 Schreibvorgänge je Stunde, Env `WLO_SESSION_WRITES_PER_HOUR`);
  darüber `code: session_write_limit`. Abmelden (`/auth/revoke`) beendet den Block sofort (gibt es).
- **M-5 Zweite Kopfzeile, falls hinter der b-api.** Personen-Block in `WLO-Access-Block` (in
  `allowedRequestHeaders` freigeben), nie in `Authorization`. Nur, wenn der MCP als Proxy-Eintrag
  `wlo-mcp` hinter die b-api kommt; im Cluster ruft der Chatbot den MCP direkt.

### Chatbot

- **B-1 Tauschpfad auf Staging.** Chart `deploy/helm/boerdi-session-ingress` mit der IT einrichten
  (Vorbedingung `proxy-ssl-location-only`). Live-Probe: angemeldet → Block → `-me-` gleich; abgemeldet
  im Repository → nächster Zug Gast; zweite Person im selben Browser → neuer Block.
- **B-5 Grenze 20 Jobs.** 429 `Too many unfinished jobs` als eigener Grund `voll_fuer_alle`
  („gerade viel los, gleich noch einmal“), kein automatisches Wiederholen.
- **B-6 Meldungen von M-6 verstehen.** `session_write_limit` als verständlicher Satz statt Fehler;
  Bestätigung fehlt → Freigabe-Box erneut zeigen.
- **B-7 Ziel des MCP im Chart.** `config.env.MCP_URL` auf den Service im Cluster (`http://wlo-mcp:…`),
  NetworkPolicy des Chatbots: nichts zu tun (nur eingehend); Doku in `uebergabe-betrieb.md`.

### Doku

- Steckbrief und `uebergabe-betrieb.md`: Abweichung „Sitzungs-Tausch nach der Leitfaden-Ausnahme;
  Schreiben mit gebundener Bestätigung und Grenze je Block; MCP im Cluster“.

### Optional: b-api-Pfade messen (Voraussetzung für C)

- **B-8** Mit Testkonto auf Staging, nur lesend: die zehn Repository-Pfade der b-api über den
  Repository-Proxy aufrufen und mit dem direkten Repository-Aufruf vergleichen (Status, Felder,
  Antwortzeit). Ergebnis als Messnotiz; erst danach über C entscheiden.

## 5. C, später – Flows statt MCP-Schreibwerkzeuge (nicht beauftragt)

Nur nach B-8 und wenn der Betrieb Schreiben über die b-api verlangt. Bausteine aus der ersten Fassung:
Sitzungs-Block nur lesend (MCP), Flow-Start durch die Person im Widget (`prepared_job`, same-origin
`POST /edu-sharing/rest/bapi/api/v1/jobs/flows/{ns}/{id}`), je Schreibart ein Flow:

| Schreibart heute (MCP) | Flow (Vorschlag) | Scope |
|---|---|---|
| Metadaten setzen | `edusharing.chatbot/node-metadata-write` (gibt es) | `edu-sharing-repo-write` |
| In Sammlung aufnehmen | `…/collection-reference-add` | `edu-sharing-repo-write` |
| Metadaten-Vorschläge | `…/suggestions-create` | `edu-sharing-repo-write` |
| Material anlegen, Datei ersetzen | `…/material-create`, `…/content-replace` | `edu-sharing-repo-content` |
| Sammlung anlegen, umbenennen, verschieben | fehlt in der Fassade | offen (T-3) |

Preis: Funktionsverlust bei Sammlungen bis T-3, Grenze von 20 Jobs für alle, zwei bis drei Pakete Aufwand.

## 6. Fragen und Wünsche an T6 / b-api (für C und den Weg über die b-api)

- **T-1 Weitergabe Dienst → benannter Dienst.** Ein Dienst-Token darf ein Dienst-Token für
  `proxy:<name>` ableiten, wenn der erste Aufruf diesen Scope trägt; Lebensdauer höchstens die des ersten.
  Im Code die Bedingung `auth.kind != JOB` in `DelegationService.issue` erweitern. Ohne das bekommt der
  MCP hinter dem Chatbot nie eine Person.
- **T-2 Lesepfade:** Kinderliste, Eltern, Verwendungen eines Knotens, Sammlungssuche.
- **T-3 Schreibpfade:** Sammlung anlegen, umbenennen, verschieben (heute nur Referenzen).
- **T-4 Multipart über den Repository-Proxy** (heute 415) für Uploads aus dem Widget.
- **T-5 Streams für Dienste:** Kommt `text/event-stream` durch, gilt der 30-s-Abbruch?
- **T-6 Job-Grenze je Person** statt je Schlüssel (20 unfertige Jobs für alle).
- **T-7 Bestätigung:** Darf ein Widget Flows über `/rest/bapi/**` starten (gleiche Herkunft, Cookie)?
  Gilt dabei der Schlüssel „eingeloggt“ des Repositorys?

Sind T-1, T-2 und T-4 erfüllt und B-8 grün, ginge der Weg über die b-api: Zug über `proxy/boerdi-chat`, Tausch und Sitzungs-Block
fallen weg, `MCP_SESSION_URL` und `boerdi-session-ingress` werden entfernt.

## 7. Entscheide

- **E-1 (Nutzer 03.12.)** Weg A bleibt, gehärtet (A+). C und der Weg über die b-api nur nach Messung (B-8).
- **E-2** Der MCP läuft im Cluster, bevor der Tausch in Produktion geht (M-3).
- **E-3** Block-Lebensdauer 2 h (M-4).
- **E-4** Schreiben mit dem Sitzungs-Block nur mit gebundener Bestätigung und Grenze je Block (M-6).
- **E-5** Passwort- und Ticket-Anmeldung beim MCP bleiben unverändert.

## 8. Reihenfolge

1. MCP: M-4, M-6. Chatbot: B-5, B-6.
2. IT: B-1 (Tauschpfad), M-3 und B-7 (MCP im Cluster).
3. Live-Probe auf Staging (§9).
4. Optional B-8; Fragen §6 an T6 nur für die spätere Entscheidung über C.

## 9. Prüfung

- MCP: Block nach 2 h ungültig; Schreibwerkzeug unter Sitzungs-Block ohne gebundene Bestätigung =
  abgelehnt; 31. Schreibvorgang je Stunde = `session_write_limit`; Logs ohne Cookie, Block, Kontoname.
- Chatbot: Unit-Tests für `voll_fuer_alle` und `session_write_limit`; E2E Tausch mit Attrappe.
- Staging (Testkonto, eigene Knoten, danach entfernen): Tausch → privat lesen → Metadaten schreiben mit
  Bestätigung → nachlesen; Abmelden im Repository → nächster Zug Gast.

## 10. Risiken

- Der MCP hält bis zu 2 h eine Sitzung, die schreiben darf; Schutz: Cluster, gebundene Bestätigung,
  Grenze je Block, sofortiges Abmelden.
- Schreiben läuft am Protokoll der b-api vorbei; das Repository protokolliert wie bei jeder Anmeldung.
- Die Grenze von 20 Jobs gilt für alle Personen gemeinsam (Flows wie heute über `/rest/bapi`).
