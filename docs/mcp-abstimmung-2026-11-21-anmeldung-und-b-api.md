# Abstimmung mit dem MCP-Entwickler: Anmeldung aus der Redaktion, MCP ↔ Chatbot hinter der b-api (2026-11-21)

Antwort des Chatbot-Teams auf den „Vorschlag zur Diskussion“ vom 21.11. Abgeglichen mit dem Code des
Chatbots (Stand main plus offener Arbeitsstand), dem Leitfaden „Dienste übergeben“ (Fassung 17.11.),
der Delegations-Info und der Jobs-/Flows-Doku der b-api.

Kennzeichnung wie im Vorschlag: **gebaut** (im Chatbot vorhanden), **gemessen** (gegen Staging),
**offen** (zu entscheiden oder zu messen).

## 1 Kurzfassung

Wir sind uns in der Richtung einig:

- Der Zugangsblock bleibt die Anmeldung der Person. Das Delegations-Token der b-api ersetzt ihn nicht.
- Weg zum Block in der Redaktion: **B2** (weitergereicht). Er ist beim Chatbot seit dem 15.11. gebaut.
- Chatbot → MCP bleibt direkt (Stufe 0/1). Stufe 2 bauen wir nicht, solange niemand sie verlangt.
- Kestra-Flows, die ins Repository schreiben, starten über `wlo_start_flow` am MCP. Das ist seit
  Paket K (19.11.) gebaut.

Vier Punkte weichen vom Vorschlag ab oder fehlen darin:

1. **Der Block reist bei uns in einer Kopfzeile (`WLO-Access-Block`), nicht im JSON-Körper.** Nicht
   jeder Abruf mit Block hat einen JSON-Körper (§3.2).
2. **Unser Widget ruft das Backend nicht über den Repository-Proxy `/rest/bapi/**`,** und wir wollen
   das auch nicht zur Regel machen (§3.3).
3. **Auf Staging fehlt der Tauschpfad am Repository-Host.** Deshalb erkennt das Widget in der
   Redaktion heute keine Sitzung (§2.3). Das ist die eine Sache, die den Ende-zu-Ende-Test aufhält.
4. **Stufe 2 scheitert für uns nicht nur an der Scope-Frage.** Ein Teil unserer MCP-Aufrufe läuft
   außerhalb jeder Chat-Anfrage und hätte gar kein Delegations-Token (§3.4).

## 2 Teil A — Anmeldung aus der Redaktion

### 2.1 Was beim Chatbot gebaut ist

| Schritt im Vorschlag (A.4) | Stand beim Chatbot |
|---|---|
| Ticket vorhanden → Weg A | **gebaut** (seit August): Widget-Attribut `ticket`, einmal gelesen, sofort aus dem DOM entfernt, Tausch per `POST {MCP}/auth/ticket`. Live-Probe mit einem echten Ticket steht aus. |
| sonst Weg B | **gebaut** als B2: `POST /edu-sharing/services/boerdi/auth/session` am Repository-Host → unverändert an unser Backend (`POST /api/auth/session`) → `{MCP}/auth/session` mit Cookie, `Origin`, `X-WLO-Client-Key` und `X-WLO-Client-Address`. Einzige Option: `MCP_SESSION_URL` (leer = aus). |
| `authority` gegen die Seite prüfen | **gebaut**, strenger als vorgeschlagen: Vor dem Tausch fragt das Widget das Repository, wer angemeldet ist (ein Gast wird nicht getauscht; geprüft wird der Name, nie der Status). Nach dem Tausch wird die Person verglichen. Zusätzlich vor **jedem** Abruf mit Block, nicht nur beim Öffnen: In der Redaktion laufen An-, Ab- und Ummelden ohne Neuladen. |
| Block nur im Arbeitsspeicher | **gebaut** für den Block aus der Sitzung. Abweichung: Ein Block aus der Anmeldung von Hand oder aus einem Ticket liegt im `sessionStorage` (stirbt mit dem Tab), nie im `localStorage`, nie in einem Cookie. |
| je Anfrage ans Backend, dort nie gespeichert, nie im Log | **gebaut**. Das Backend hält den Block nur für die Dauer der Anfrage. |
| Backend → MCP: `Authorization: Bearer <Block>` + `X-WLO-Client-Key` | **gebaut**. |
| 401 → einmal neu tauschen; 400 → anonym; 503 → Block behalten | **gebaut** nach dem Plan vom 15.11. (Abschnitte 1 und 4), dazu die 12-h-Frist mit Gnadenfrist. |
| Abmelden → `POST {MCP}/auth/revoke` | **gebaut** (`POST /api/auth/abmelden`). Nach dem Abmelden holt derselbe Tab keine Sitzung mehr von selbst. |

Drosselung am Tausch bei uns: 20 je Minute gesamt (`MCP_SESSION_EXCHANGE_RPM`), 10 je Minute je
Adresse. Das liegt unter eurem Budget für den vertrauten Schlüssel.

### 2.2 Antworten auf A-1 bis A-4

| # | Antwort |
|---|---|
| A-1 | **B2.** Einverstanden, und schon gebaut. B1 brauchen wir nicht; es bliebe möglich, weil das Widget nur den Pfad kennt und nicht weiß, wer dahinter antwortet. |
| A-2 | **Offen, Frage an die Betreiber der Redaktion.** Unsere Messung vom August: Die Repository-API gibt einem Browser kein weiterreichbares Ticket (317 Pfade geprüft). Ein Ticket bekäme das Widget nur, wenn die einbettende Seite es beim Rendern ins Attribut schreibt (so macht es der md-editor mit `?ticket=`). Reihenfolge im Widget bleibt: Ticket, sonst Sitzung. |
| A-3 | **Sobald der Tauschpfad auf Staging steht** (§2.3). Von uns aus jederzeit danach; wir tauschen von zwei Anschlüssen, ihr lest Pseudonyme und Warnung im Log. |
| A-4 | **Betrieb.** Unser Schlüssel ist als `MCP_CLIENT_KEY` gesetzt. Für den Eintrag `boerdi:500:<Schlüssel>` und die Herkünfte der Zielumgebung braucht ihr die Werte vom Betrieb; im Studio stehen die Herkünfte kopierbar auf der Seite „Vorschau“. |

### 2.3 Warum die Redaktion auf Staging heute keine Sitzung erkennt (gemessen 21.11.)

| Probe | Ergebnis |
|---|---|
| `POST https://repository.staging.openeduhub.net/edu-sharing/services/boerdi/auth/session` (ohne Cookie) | **404** von edu-sharing — der Pfad ist am Ingress nicht eingerichtet |
| `GET …/edu-sharing/services/md-editor/` (Vergleich) | 200 — der md-editor hat seinen Pfad |
| `GET {Staging-MCP}/health` | `version: 1.6.0` |

Am MCP und am Chatbot fehlt also nichts. Es fehlt der Ingress-Eintrag am Repository-Host. Das Chart
dafür liefern wir mit (`deploy/helm/boerdi-session-ingress/`, seit PR #91); einrichten muss es Team 6.
Voraussetzungen dort:

- in der ConfigMap des Ingress-Controllers `proxy-ssl-location-only: "true"`,
- eine CA für die Verbindung zum Backend,
- am Chatbot `MCP_SESSION_URL` auf diesen Pfad,
- am MCP `WLO_SESSION_EXCHANGE=1` und unser Schlüssel in `TRUSTED_CLIENT_KEYS`.

Bitte bestätigt, ob die letzten beiden Punkte am Staging-MCP schon gesetzt sind. Dann hängt der Test
nur noch am Ingress.

### 2.4 A.6 (Person über den b-api-Proxy beziehen) — verworfen, einverstanden

Wir sehen es genauso. Der Chatbot liest und schreibt im Repository ausschließlich über den MCP. Die
edu-sharing-Pfade der b-api rufen wir nicht.

## 3 Teil B — MCP und Chatbot hinter der b-api

### 3.1 Wo der Chatbot heute steht

- **gebaut (Paket D, 18.11.):** Der Chatbot nimmt hinter dem Proxy-Eintrag `badboerdichat` das
  Delegations-Token aus `Authorization` und reicht es für alle LLM-Aufrufe des Zuges unverändert an
  die b-api durch. Kein `X-API-KEY` daneben, kein `X-Edu-User-Id`, kein Rückfall auf den eigenen
  Schlüssel, nichts davon im Log. Legt der Client auf, endet der Zug vor dem nächsten b-api-Aufruf.
- Gewünschter Proxy-Eintrag: `forwardDelegation: true`, `delegationScopes: [llm]`,
  `delegationLifetimeSeconds` ≥ 300, `responseTimeout` ≥ 120 s, `text/event-stream` erlaubt.
- **gebaut:** Direktbetrieb ohne Proxy bleibt möglich (`B_API_KEY_MODE`). Welche Art zuletzt galt,
  zeigt das Studio.
- **offen:** Ob der Eintrag `badboerdichat` auf Staging schon auf `forwardDelegation` steht, haben wir
  nicht gemessen.

Der Chatbot braucht per Delegation nur den Scope `llm`. Daraus folgt für eure Frage 5: **Wir rufen
keinen anderen Proxy-Dienst mit dem Delegations-Token** und haben zu `proxy:<dienst>` in
`delegationScopes` keine Erfahrung.

### 3.2 Platz für den Block: Kopfzeile, nicht JSON-Körper

Euer Vorschlag: Feld im JSON-Körper (etwa `wloAccess`), weil das an keinem Proxy eine Einstellung
braucht. Bei uns geht das nicht durchgängig:

| Abruf mit Block | Form |
|---|---|
| Chat und Agent (Zug, Strom) | POST mit JSON |
| Verlauf nachladen, „Meine Vorgänge“, Anmeldestatus | **GET, kein Körper** |
| Upload (Dokumente, Ablage), Spracheingabe | **`multipart/form-data`** |
| Abmelden | POST ohne nennenswerten Körper |

Deshalb reist der Block in der Kopfzeile **`WLO-Access-Block`** (roher Block, ohne „Bearer“). Sie steht
in unserer öffentlichen OpenAPI und in der Admin-Liste für den Proxy-Eintrag
(`allowedRequestHeaders`: `WLO-Access-Block`, `X-Boerdi-Engine`, `Accept-Language`,
`x-client-trace-id`, B3). Fehlt die Freigabe, arbeitet jede angemeldete Person still als Gast; das
Studio warnt dann mit `zugangsblock_fehlt`.

**Offen (messen):** ob eine in `allowedRequestHeaders` freigegebene eigene Kopfzeile unverändert
ankommt, und wie der Proxy die Vorabfrage des Browsers (`OPTIONS`) beantwortet.

### 3.3 Über welchen Eingang das Widget das Backend erreicht

Der Vorschlag setzt für Stufe 1 voraus: Widget → Repository-Proxy `/edu-sharing/rest/bapi/…` → b-api →
Backend. Das passt für uns aus vier Gründen nicht als Regel:

1. **Das Widget läuft nicht nur in der Redaktion.** Auf der WLO-Webseite und in Fremdseiten gibt es
   keinen Repository-Proxy auf derselben Herkunft und keine Sitzung.
2. **Multipart über den Repository-Proxy liefert 415** (Leitfaden). Upload und Spracheingabe gingen
   dort nicht.
3. **Wir brauchen die Person im Delegations-Token nicht.** Sie wäre nur für Rückrufe an die
   edu-sharing-Pfade der b-api nötig; die machen wir nicht (§2.4). Die Person kommt aus dem Block.
4. **Nichts davon ist gemessen:** eigene Kopfzeilen, `text/event-stream`, Antwortdauer.

Damit bleibt eine Frage, die nicht ihr beantworten könnt, sondern das b-api-Team und Team 6:
**Über welchen Eingang und mit welchem Schlüssel erreicht ein Browser-Widget einen Dienst hinter der
b-api, wenn es nicht auf einer Repository-Seite sitzt?** Denkbar sind:

| Eingang | Schlüssel | Haken |
|---|---|---|
| direkt am Backend (öffentlicher Ingress), Backend ruft die b-api mit eigenem Schlüssel | Dienstschlüssel | ist der „Betrieb ohne b-api“ des Leitfadens (nur mit Begründung); so läuft es heute |
| direkt an der b-api, `/api/v1/proxy/badboerdichat/…` | Gast-Schlüssel im Browser (gilt als öffentlich, enge Limits) | CORS und `OPTIONS` an der b-api, Strom, Multipart: ungemessen |
| über den Repository-Proxy | setzt das Repository | nur auf Repository-Seiten; Multipart 415 |

Dazu gehört die im Leitfaden offene Frage, was ein Aufruf **ohne Person** per Delegation darf. Der
Vorschlag schreibt „reine LLM-Rückrufe gehen auch ohne“; der Leitfaden führt genau das unter „zu
bestätigen“ (Kap. 2.2 und 8). Für uns ist das die tragende Annahme und muss bestätigt werden.

### 3.4 Stufe 2 (auch der MCP hinter der b-api): nicht jetzt

Einverstanden mit eurer Empfehlung. Zusätzlich zu eurer Scope-Frage gibt es von unserer Seite einen
zweiten Grund gegen Variante a (Backend → b-api → MCP):

**Das Delegations-Token gibt es nur während einer Chat-Anfrage.** Diese Aufrufe des Chatbots am MCP
laufen außerhalb davon und hätten kein Token:

- der Sitzungs-Tausch (`/auth/session`), `/auth/status`, `/auth/revoke`, `/auth/ticket`,
- das Auffrischen der Werkzeugliste (alle 5 Minuten, nach „unbekanntes Werkzeug“ sofort),
- der Abruf des Master-Skills (mit `MCP_AUTH_TOKEN`),
- Datei-Uploads an `POST /api/uploads` (Multipart),
- der Abbruch eines Flows im Hintergrund, wenn die Person den Vorgang verlässt.

Selbst mit einem Ja zu `proxy:wlo-mcp` bräuchte der Chatbot also weiter einen direkten Weg zum MCP.
Wenn Team 6 verlangt, dass der MCP nicht aus dem Internet erreichbar ist, ist der einfachere Weg:
**beide im selben Cluster, Chatbot → MCP intern, NetworkPolicy am MCP.** Externe MCP-Clients (ChatGPT,
Claude) behalten ihren öffentlichen Eingang mit OAuth, wie ihr schreibt.

**Name der zweiten Kopfzeile, falls Stufe 2 doch kommt:** Unser Vorschlag ist `WLO-Access-Block` statt
`X-WLO-Authorization`. Die Kopfzeile gibt es zwischen Widget und Chatbot schon; der b-api-Admin gäbe
dann in beiden Proxy-Einträgen denselben Namen frei. Der Entscheid liegt beim Projekt (§6).

### 3.5 Dauer und Strom — die wichtigste Messung für Stufe 1

Ein Zug des Chatbots dauert im Median 7 bis 9 s, im 95. Perzentil bis etwa 37 s; die LLM-Frist liegt
bei 75 s. Ausgeliefert wird als `text/event-stream` mit einem Lebenszeichen alle 10 s. Bricht der
Proxy für Dienste Ströme nach rund 30 s ab, wie bei LLM-Aufrufen, reißen lange Züge ab. Der Leitfaden
führt das als ungeprüft. Rückfall wäre der Zug ohne Strom (`POST /api/chat`, JSON) mit
`responseTimeout` ≥ 120 s; Zwischenstände im Widget fielen dann weg.

## 4 Antworten auf die sieben Fragen

| # | Frage | Antwort |
|---|---|---|
| 1 | Welcher Weg zum Block? | Ticket, wenn die Seite eines mitgibt; sonst B2. Beides gebaut. B1 nicht nötig. |
| 2 | Wann B2 Ende-zu-Ende auf Staging? | Sobald Team 6 den Tauschpfad am Repository-Host eingerichtet hat (heute 404, §2.3). |
| 3 | Läuft das Backend künftig hinter der b-api? Block im Körper oder in einer Kopfzeile? | Vorbereitet (Paket D). Block in der Kopfzeile `WLO-Access-Block`, weil GET und Multipart keinen JSON-Körper haben. Offen ist der Eingang für das Widget (§3.3). |
| 4 | Grund für Stufe 2? | Von uns keiner. Wenn T6 den MCP abschirmen will: interner Aufruf im Cluster statt b-api-Proxy (§3.4). |
| 5 | Andere Proxy-Dienste mit dem Delegations-Token? | Nein, nur `/api/v1/llm/**` (Scope `llm`). Keine Erfahrung mit `proxy:<dienst>` in `delegationScopes`. |
| 6 | Flows über `wlo_start_flow` mit dem Block? | Ja, gebaut. Schreibende Flows starten ausschließlich so; freigegeben wird im Studio, ab Werk nur `node-metadata-write`. Der offene Punkt aus Kap. 8 des Leitfadens ist für den Chatbot erledigt, ebenso die Zeile „Job-Start klären“ in Kap. 7. |
| 7 | Widget über den Repository-Proxy? Messungen? | Nein (§3.3). Gemessen haben wir über `/rest/bapi/**` nur lesend die Job-Pfade (18.11.: Flow-Liste 200, Jobs 200, unbekannter Job 404). Zu eigenen Kopfzeilen, Strömen und Uploads haben wir nichts gemessen. |

## 5 Abgleich mit den Dokumenten

Wo der Vorschlag mehr sagt, als die Dokumente tragen, oder wo sich Dokumente widersprechen:

| Stelle | Befund |
|---|---|
| Vorschlag B.2: „reine LLM-Rückrufe gehen auch ohne [Person]“ | Leitfaden Kap. 2.2 und 8: offen, „zu bestätigen“. |
| Leitfaden Kap. 2.2, Beispiel „content judge ruft Text-Extraktion mit demselben Token“ gegen Scope-Liste der Flows-Doku (`proxy:<dienst>` nur für Flows) | Widerspruch, wie ihr schreibt. Frage an das b-api-Team. |
| Delegations-Info: „Frontend ruft über `/bapi/**`“ | Gilt nur für Frontends auf Repository-Seiten. Für ein Widget auf anderen Seiten sagt kein Dokument etwas (§3.3). |
| Leitfaden Kap. 8, „Job-Start durch Dienste“: empfohlen wird der Start aus dem Frontend | Für den Chatbot durch `wlo_start_flow` gelöst; bitte im Leitfaden als dritten Weg nachtragen. |
| Jobs über `/bapi/**` hängen am Schlüssel des Repositorys | Von uns am 18.11. gemeldet: Jede angemeldete Person kann mit einer jobId jeden Job lesen. Wir zeigen und loggen die jobId deshalb nie. Offen beim b-api-Team; passt zur Leitfaden-Frage „teilen sich alle Benutzer die Grenze von 20 unfertigen Jobs?“. |
| `WLO_BAPI_FLOWS` am MCP | Ohne Wert ist nur `node-metadata-write` startbar. Unser Wunsch vom 20.11. (ein Wert für „alle angebotenen“) steht noch aus; die Freigabe je Flow im Studio bleibt davon unberührt. |

## 6 Was zu messen und zu entscheiden ist

**Messen (Staging), in dieser Reihenfolge:**

| # | Was | Wer | Hängt an |
|---|---|---|---|
| M1 | B2 Ende-zu-Ende: Tausch einer echten Sitzung, zwei Anschlüsse, Pseudonyme im MCP-Log | Chatbot + MCP | Tauschpfad am Repository-Host (Team 6) |
| M2 | Zug über `/api/v1/proxy/badboerdichat/…`: kommt `WLO-Access-Block` an, kommt der Strom ungepuffert, wie lange hält er (40 s, 75 s), `OPTIONS` | Chatbot | Proxy-Eintrag mit `forwardDelegation` und `allowedRequestHeaders` (b-api-Admin) |
| M3 | Upload (Multipart) über denselben Eintrag | Chatbot | wie M2 |
| M4 | LLM-Rückruf mit einem Token ohne Person | Chatbot | wie M2; Aufruf direkt an der b-api, nicht über `/bapi/**` |

**Entscheiden:**

| # | Entscheid | Bei wem | Unser Vorschlag |
|---|---|---|---|
| E1 | Eingang des Widgets zum Backend außerhalb der Redaktion (§3.3) | b-api-Team, Team 6 | bis zur Klärung direkt am Backend wie heute |
| E2 | Soll der MCP abgeschirmt werden? | Team 6 | wenn ja: interner Aufruf im Cluster, kein Proxy-Eintrag `wlo-mcp` |
| E3 | Name der zweiten Kopfzeile am MCP, falls Stufe 2 doch kommt | Projekt | `WLO-Access-Block` |
| E4 | Gibt die Redaktion dem Widget ein Ticket mit? | Betreiber der Redaktion | nicht nötig, wenn B2 läuft |

**Am Chatbot ist für all das nichts zu bauen.** Erst wenn M2 oder M3 scheitert, entsteht Arbeit: der
Zug ohne Strom als Rückfall, oder ein zweiter Upload-Weg.
