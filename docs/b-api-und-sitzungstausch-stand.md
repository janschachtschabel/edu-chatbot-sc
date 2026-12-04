# Chatbot und MCP hinter der b-api – Stand für die Diensteleitfäden (2026-12-04)

Für: Verfasser der b-api-Diensteleitfäden. Von: Team Chatbot (`boerdi-chat`).
Zweck: zeigen, wie es **heute** aussieht – was über welchen Weg funktioniert, was nicht und warum,
und welche Grenzen später geprüft werden müssen.

Grundlage: Code b-api develop `6e42873`, edu-sharing-Repository `maven/fixes/12.0` (`b586c93`) und
`11.0`, MCP `a0e89d8`, Chatbot-Staging-Stand; eine CORS-Messung gegen b-api-Staging; Rückmeldung des
b-api-Entwicklers vom 04.12. Kennzeichnung: **[Code]** = im Quelltext gelesen, **[gemessen]** = per
Aufruf geprüft, **[b-api]** = Rückmeldung des b-api-Entwicklers, **[offen]** = noch nicht geprüft.

## 1 Zielbild

- **Chatbot** (Backend + Widget) und **MCP-Server** laufen als Dienste hinter dem Dienste-Proxy:
  `https://<b-api>/api/v1/proxy/<dienst>/…`.
- Der **MCP bleibt zusätzlich direkt erreichbar** (Dritt-Werkzeuge wie ChatGPT/Claude mit OAuth).
- **Entwicklung und Tests laufen ohne b-api**; beide Dienste erkennen den b-api-Betrieb selbst
  (Chatbot: Delegations-Token `bdt_…` in `Authorization`; MCP: `bdt_…` = „keine Anmeldung“).
- Der direkte Eingang bleibt immer offen – zurück geht jederzeit durch Umstellen der Adresse.

```
Widget (Browser) ──Bearer <Frontend-Schlüssel>──▶ b-api /api/v1/proxy/boerdi-chat ─▶ Chatbot ─(im Cluster direkt)─▶ MCP
Server-Aufrufer ──Schlüssel──────────────────────▶ b-api /api/v1/proxy/wlo-mcp ──────────────────────────────────▶ MCP
ChatGPT/Claude (OAuth) ────────────────────────────────────────────────────────────────────────▶ MCP (eigener Ingress)
Sitzungstausch (Redaktion) ── Repository-Host /edu-sharing/services/boerdi/auth/session ─▶ Chatbot ─▶ MCP   (an der b-api vorbei)
```

## 2 Wege im Überblick

| Weg | Geht? | Warum / Bedingung |
|---|---|---|
| **Widget → Dienste-Proxy** mit Frontend-Schlüssel | **ja, sobald** CORS und Chatbot-Anpassung da sind | Schlüssel muss als `Authorization: Bearer <schlüssel>` gehen – `X-API-KEY` steht nicht in der CORS-Liste [Code, b-api]. `WLO-Access-Block` wird in der Vorabanfrage heute mit **403** abgelehnt [gemessen]; die b-api macht die CORS-Liste einstellbar [b-api]. Das Widget braucht ein Attribut für den Schlüssel (geplant). |
| **Server-Aufrufer → Dienste-Proxy** (Gastanwendungen, Werkzeuge) | **ja, heute** (als Gast) | Kein CORS. Rechte nur für Pfade aus der OpenAPI des Dienstes [Code]. |
| **Redaktion → Dienste-Proxy direkt** (wie Widget) | **ja, gleiche Bedingungen wie Widget** | ruft die b-api direkt, nicht über das Repository – daher vom Signier-Problem (unten) nicht betroffen. |
| **Redaktion → Repository-Proxy** `/edu-sharing/rest/bapi/…` | **nein** | WLO 11.0 signiert die Person nicht → b-api antwortet **403 `EDU_USER_NOT_VERIFIED`** auf jede Anfrage [b-api, Code]. Unabhängig davon taugt der Proxy nicht für Chat/Strom/Upload (§5). |
| **MCP-Flows über den Repository-Proxy** (Kestra-Jobs) | **derzeit nicht in WLO** | dasselbe 403. Der MCP erkennt das (Erkennung = „unbekannt“) und meldet die Flow-Werkzeuge dann einfach nicht an – nichts geht kaputt [Code]. |
| **MCP direkt** (OAuth, Zugangsblock, Ticket) | **ja, heute** | unverändert; MCP spricht das Repository direkt an, nicht über die b-api. |
| **Sitzungstausch** (Anmeldung aus der Repository-Sitzung) | **ja, an der b-api vorbei** | eigener Pfad am Repository-Host; das Repository-Cookie darf nie zur b-api. Details: [`sitzungstausch-ueberblick.md`](sitzungstausch-ueberblick.md). Soll später über die b-api gelöst werden. |

## 3 Weitergabe der WLO-Anmeldung

**Was:** Der MCP stellt einer angemeldeten Person einen verschlüsselten **Zugangsblock** (`wlo2.…`)
aus – nach Login, per Ticket oder per Sitzungstausch. Er trägt Passwort, Ticket oder Sitzung; öffnen
kann ihn nur der MCP [Code].

**Wozu:** Das Widget schickt ihn je Aufruf in der Kopfzeile **`WLO-Access-Block`** mit; der Chatbot
speichert nichts und reicht ihn an den MCP weiter; der MCP handelt damit **als diese Person** in
edu-sharing (Schreiben, eigene Inhalte, Vorgänge). Ohne Block: Gast, nur lesen.

**Warum nicht `Authorization`:** `Authorization` bedeutet „berechtige mich bei *diesem* Server“ und ist
hinter der b-api belegt – erst mit dem Frontend-Schlüssel, dann ersetzt die b-api ihn durch ihr
Delegations-Token [Code]. Der Block braucht eine eigene Kopfzeile.

**Alternativen – heute nicht tragfähig:**

| Weg | Heute | Grund |
|---|---|---|
| Signierte Person vom Repository (`X-Edu-User-Assertion`) | nein | nur über den Repository-Proxy (taugt nicht, §5); WLO 11.0 signiert nicht; die b-api streicht `X-Edu-*` vor jedem Dienst [Code]. |
| Delegations-Token `bdt_` trägt die Person | ungeklärt | bei Jobs ja (`eduUserId`); ob beim Dienste-Proxy, ist offen. Selbst dann: Schreiben über die edu-sharing-Fassade der b-api gibt es nicht (nur lesende Pfade). |

Langfristig sauberer wäre: Person signiert aus dem Repository → b-api gibt sie geprüft an den Dienst →
Dienst schreibt über die b-api. Das braucht Änderungen in Repository, b-api und MCP.

## 4 Was ein Dienst am Eintrag braucht (Beispiel Chatbot)

| Feld | Wert | Warum |
|---|---|---|
| `openApiPath` | eigene Spec mit **allen** Pfaden, die das Widget nutzt | sonst 403 auf fehlenden Pfaden [Code] |
| `pathToIgnore` | Studio, Admin, Eval, Debug, Sitzungstausch, Widget-Dateien | keine Verwaltung über den Proxy |
| `forwardDelegation` | `true` (Scope `llm`) | Person für LLM-Aufrufe; **schaltet den geteilten GET-Speicher ab** [Code] |
| `allowedRequestHeaders` | `WLO-Access-Block`, `X-Forwarded-For`, `Accept-Language`, ggf. `X-Boerdi-Engine` | Vorgabe ist leer – ohne Eintrag kommt **keine** Kopfzeile an [Code, b-api]. Trace-Köpfe (B3, `x-client-trace-id`) reicht die b-api immer durch. |
| `allowedResponseContentTypes` | `application/json`, `text/event-stream`, `audio/mpeg`, `text/plain` | andere Typen → Fehler |
| `responseTimeout` | ≥ 120 s | Leerlaufzeit eines Zuges |
| **CORS (global, nicht am Eintrag)** | Browser-Kopfzeilen des Dienstes (hier `WLO-Access-Block`) | erlaubt sind fest nur `Origin`, `Content-Type`, `Accept`, `Authorization`, `X-XSRF-TOKEN` [Code, gemessen]; wird einstellbar [b-api]. Lesbare Antwort-Kopfzeilen: nur `Content-Disposition` [gemessen]. |

Für Browser-Kopfzeilen gilt also **doppelt freigeben**: in CORS *und* in `allowedRequestHeaders`.

## 5 Repository-Proxy `/edu-sharing/rest/bapi/…` – Befunde

| Punkt | 11.0 | 12.0 |
|---|---|---|
| Person signiert | **nein** → 403 `EDU_USER_NOT_VERIFIED` [b-api] | ja (`RequestUserSigner`) [Code] |
| Anfrage-Kopfzeilen | alle außer `Authorization`, `Cookie`, `JSESSIONID`, `accept-encoding`, `host` (+ `X-Edu-*`, `X-API-KEY` in 12.0) | wie 11.0 [Code] |
| Rumpf | nur JSON (`@Consumes`) → Multipart **415** | dasselbe [Code] |
| Strom | jede Antwort mit Content-Type wird als `text/event-stream` ausgeliefert (Fehler) [b-api] | nur bei *genau* `text/event-stream` – mit `; charset=utf-8` gepuffert; Antwort wird vor dem Schreiben geschlossen → vermutlich leer [Code] |
| Zeitgrenze | `callTimeout` 60 s für den ganzen Aufruf, auch Strom | dasselbe [Code] |
| Antwort-Kopfzeilen | gehen verloren (nur Status, Rumpf, Content-Type) | dasselbe [Code] |
| Methoden | kein PATCH | dasselbe |
| Client-Adresse | setzt keine; reicht ein vorhandenes `X-Forwarded-For` durch → beim Dienst bestenfalls die Repository-Adresse | dasselbe |

Fazit: Für Chat-Dienste (Strom, Upload, lange Antworten) ist der Repository-Proxy heute nicht
geeignet. Browser-Dienste in der Redaktion sollten den Dienste-Proxy direkt aufrufen.

## 6 Grenzen – später prüfen

| Grenze | Wirkung | Stand |
|---|---|---|
| Multipart höchstens **10 MB** Dateien je Anfrage, im Speicher der b-api; ohne `Content-Length` **411** | größere Uploads → 413 | [Code]; Chatbot begrenzt hinter der b-api auf 10 MB |
| Strom höchstens **15 min** (`maxStreamDuration`) | sehr lange Ströme brechen ab | [Code]; für Chat unkritisch |
| `X-Forwarded-For`: setzt die b-api nicht selbst; ob Ingress/Istio einen vom Client geschickten Wert überschreibt oder ergänzt | sonst fälschbar → Drossel umgehbar; ohne XFF eine Drossel für alle | **[offen]** – in wlo-dev prüfen |
| Frontend-Schlüssel ist **öffentlich**; Schutz nur Rolle + Kostengrenze | Grenze erschöpft → Dienst für alle über diesen Schlüssel aus | Rolle eng halten; wer wird gewarnt? **[offen]** |
| GET-Antworten werden **geteilt gespeichert**, wenn `forwardDelegation` fehlt | persönliche Antworten könnten bei anderen landen | [Code]; Pflicht am Eintrag + Dienst sendet `no-store` |
| Höchstens **400 laufende Anfragen** je b-api-Instanz | darüber 503 | [Code]; Lasttest mit dem b-api-Team abstimmen |

## 7 Empfehlungen für den Leitfaden

1. **Browser-Dienste:** eigene Kopfzeilen in CORS *und* `allowedRequestHeaders` freigeben; Schlüssel
   im Browser als `Authorization: Bearer`.
2. **Eigene Anmeldung der Person** nicht in `Authorization` (belegt durch Schlüssel/Delegation),
   sondern in einer eigenen Kopfzeile.
3. **Persönliche Antworten:** Eintrag mit `forwardDelegation` und Dienst antwortet mit
   `Cache-Control: private, no-store`.
4. **OpenAPI des Dienstes** muss jeden Pfad enthalten, den Clients nutzen – ein fehlender Pfad sieht
   wie „Dienst kaputt“ aus (403). Verwaltungs- und Anmeldeseiten nicht in die Spec, zusätzlich
   `pathToIgnore`.
5. **Client-Adresse:** `X-Forwarded-For` freigeben und im Dienst nur von der b-api vertrauen.
6. **Repository-Cookie / Repository-Sitzung nie über die b-api.**
7. **Repository-Proxy** nur für kurze JSON-Aufrufe; Strom, Upload und Antworten > 60 s über den
   Dienste-Proxy direkt.
8. **Direkten Eingang offen lassen** (Entwicklung, Rückweg, Dritt-Werkzeuge).

## 8 Weiterführend

- Chatbot-Plan: [`plans/2026-12-04-dienste-ueber-b-api-proxy.md`](plans/2026-12-04-dienste-ueber-b-api-proxy.md) (§2.5 Befunde, §4 Eintrag, §10 Grenzen)
- MCP-Plan: [`mcp-plan-2026-12-04-hinter-der-b-api.md`](mcp-plan-2026-12-04-hinter-der-b-api.md)
- Sitzungstausch: [`sitzungstausch-ueberblick.md`](sitzungstausch-ueberblick.md)
- Sitzungskennung in URLs (bsid): [`bsid-uebergabe-recherche.md`](bsid-uebergabe-recherche.md)
