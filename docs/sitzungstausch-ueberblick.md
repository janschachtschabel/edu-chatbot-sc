# Sitzungstausch – Überblick für Chatbot- und MCP-Team (Stand 2026-12-04)

Kurzfassung: Ein Widget in einer edu-sharing-Seite (Redaktion) übernimmt die Anmeldung der Person aus
ihrer Repository-Sitzung, **ohne erneutes Einloggen**. Die Sitzung wird einmal gegen einen eigenen,
befristeten und widerrufbaren Block (`wlo2.…`) getauscht. Danach arbeitet der Chat mit diesem Block.

Dieser Weg funktioniert **im Ist-Zustand** – am Repository-Host, an der b-api vorbei. Er ist gebaut, aber
noch nicht live geprüft. Umsetzung der Härtung (A+) ist zurückgestellt (Nutzer 04.12.).

| Dokument | Inhalt |
|---|---|
| [`plans/2026-12-03-sitzungstausch-a-plus-chatbot.md`](plans/2026-12-03-sitzungstausch-a-plus-chatbot.md) | Plan Chatbot CA-1…CA-6, Stand im Code, Warnungen |
| [`mcp-plan-2026-12-03-sitzungstausch-a-plus.md`](mcp-plan-2026-12-03-sitzungstausch-a-plus.md) | Plan MCP MA-1…MA-5, Stand im Code, Warnungen |
| [`sitzungstausch-recherche.md`](sitzungstausch-recherche.md) | Grundlagen, Leitfaden-Ausnahme, Abwägung der Wege A/B/C |
| [`plans/2026-12-04-dienste-ueber-b-api-proxy.md`](plans/2026-12-04-dienste-ueber-b-api-proxy.md) | Dienste hinter der b-api (L-6, Grenzen §10) |

## 1 Warum ein Tausch

- Das Repository-Cookie (`JSESSIONID`) gilt nur für `Path=/edu-sharing` am Repository-Host und ist
  `HttpOnly` – das Widget kann es weder lesen noch an einen anderen Host schicken.
- Der Leitfaden „Dienste übergeben“ verbietet das Weiterreichen von Sitzungs-Cookies, erlaubt aber genau
  diesen Fall als Ausnahme: Tausch gegen ein eigenes, befristetes, widerrufbares Token.
- Die b-api bietet heute keinen Ersatz (kein Tausch-Endpunkt; WLO 11.0 signiert die Person nicht).

## 2 Ablauf

```
Redaktion (Repository-Host, Person angemeldet)
  │  Widget: POST https://<Repository-Host>/edu-sharing/services/boerdi/auth/session
  │          (Browser hängt das Repository-Cookie an, weil Pfad unter /edu-sharing)
  ▼
Ingress am Repository-Host (unser Chart boerdi-session-ingress, genau ein Pfad, kein rewrite)
  ▼
Chatbot  /api/sitzung     – prüft Origin, drosselt je Adresse, nimmt nur JSESSIONID (+ 1 INGRESSCOOKIE)
  ▼  server-zu-server
MCP      /auth/session    – fragt das Repository (-me-, DisableGuest) über dessen Ingress
  ▼
Block wlo2.… (Sitzungs-Block) ──► Widget hält ihn nur im Speicher
  ▼
Jeder Chat-Zug: Kopf WLO-Access-Block ──► Chatbot (direkt oder über den b-api-Dienste-Proxy) ──► MCP
```

- Cookie und Block landen nie in Logs, Fehlertexten oder Metriken.
- Abmelden im Repository → der nächste Werkzeugaufruf weist den Block ab → Person ist Gast.
- `/auth/revoke` beendet den Block sofort.

## 3 Wer baut was

| Beteiligt | Aufgabe | Stand |
|---|---|---|
| **edu-sharing** | nichts (kein Code, keine Konfiguration) – wie beim md-editor | – |
| **IT** | erlaubt unserem Release ein Ingress am Repository-Host (oder rollt das kleine Chart im edu-sharing-Namespace aus); TLS-Secret des Repository-Hosts | offen |
| **Chatbot** | Route, Weiterreichen, Widget-Tausch, Chart `boerdi-session-ingress` | gebaut (PR #77/#78) |
| | Live-Probe (CA-1), stille Erneuerung bei kürzerer Frist (CA-2), neue MCP-Codes an allen Schreibstellen (CA-3), MCP im Cluster (CA-4), `voll_fuer_alle` (CA-5) | offen |
| **MCP** | `/auth/session`, Sitzungs-Block, Widerruf, Chart 1.7.0 | gebaut |
| | Frist 2 h (MA-2), Bestätigung immer + Grenze je Person (MA-3), `boerdi-chat` in `networkPolicy.clients`, `persistence` an | offen |

## 4 Voraussetzungen

1. Ingress-Freigabe und TLS-Secret durch die IT (sonst 404).
2. Backend des Chatbots im Cluster (sonst zusätzlich `proxy-ssl-location-only` clusterweit).
3. `MCP_SESSION_URL` gesetzt, Repository-Host in `CORS_ORIGINS` (bei `CORS_ALLOW_ALL=false`).
4. MCP erreicht das Repository mit der Sitzung **über den Ingress des Repository-Hosts** (Sitzungen gelten
   nur auf einem Repository-Pod).
5. MCP mit Volume für die Erlaubnisliste (sonst alle Blöcke nach jedem Neustart ungültig).

## 5 Zusammenspiel mit der b-api

- **Der Tausch geht nie über die b-api.** Der Pfad steht nicht in den Proxy-Specs und ist in
  `pathToIgnore` der Einträge `boerdi-chat` und `wlo-mcp` (L-6).
- **Der fertige Block schon:** Er reist in `WLO-Access-Block` – direkt oder über den Dienste-Proxy (dort in
  der CORS-Liste der b-api und in `allowedRequestHeaders` freigegeben). Der b-api-Schlüssel des Widgets
  geht nur an die b-api, nie an den Tauschpfad.
- **Nicht betroffen** vom 403 der b-api für WLO 11.0 und von den Grenzen des Repository-Proxys
  (Ströme, Multipart, 60 s): der Tausch nutzt beides nicht.

## 6 Grenzen

| Grenze | Wirkung |
|---|---|
| Drossel des Tauschs im Chatbot: 10/min je Adresse (60/min, wenn die Gesamtgrenze weit ist; `api/sitzung.py:53`); Gesamtgrenze `MCP_SESSION_EXCHANGE_RPM` (20, mehr nur mit Client-Schlüssel) | Schulnetze hinter einer Adresse, viele Tabs → Person bleibt Gast, bis die Wartezeit um ist |
| Sitzungs-Block heute 12 h, geplant 2 h | Widget muss still neu tauschen (CA-2), bevor der MCP kürzt |
| Schreiben mit Sitzungs-Block (geplant): immer mit Bestätigung, Grenze je Person und Stunde | Chatbot muss neue Codes kennen, bevor der MCP sie schickt |
| Nur ein MCP-Pod (Erlaubnisliste als Datei) | mehr Repliken erst mit geteiltem Speicher |
| Tausch nur in Seiten derselben Herkunft wie der Repository-Host | auf fremden Seiten weiter `/auth`-Seite oder Ticket |

## 7 Offene Punkte

- **E-T1:** nur ein Tauschpfad. Vorschlag: der des Chatbots; `sessionIngress` des MCP bleibt aus.
- Live-Probe auf Staging (vier Fälle, CA-1), danach Probe nach Umstellung auf den MCP im Cluster (10×).
- Reihenfolge beim Ausrollen: Chatbot CA-2/CA-3 **vor** MCP MA-2/MA-3.
- Bestätigung durch die IT bzw. den MCP-Entwickler: Sitzungsaufrufe über den Repository-Ingress.

## 8 Ausblick: Weg über die b-api

Langfristig sauberer: Das Repository signiert die Person (`X-Edu-User-Assertion`), die b-api prüft sie und
gibt sie geprüft an den Dienst weiter (etwa im Delegations-Token). Dann gäbe es keinen Block im Browser und
keinen Tausch. Dafür fehlen heute:

1. Signierung in WLO 11.0 (`RequestUserSigner` fehlt; die b-api lehnt mit 403 ab);
2. Weitergabe der Person an Dienste durch die b-api (sie streicht `X-Edu-*` bewusst);
3. Schreiben des MCP über die b-api (die Fassade hat nur lesende Pfade) oder eine Annahme durch
   edu-sharing;
4. ein Repository-Proxy, der Ströme, Multipart und lange Antworten trägt.

Bis das steht, bleibt der Tausch nach diesem Muster der Weg.
