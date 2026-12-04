# 2026-12-04 – Chatbot hinter dem Dienste-Proxy der b-api (BA-1, BA-4)

Plan: [`plans/2026-12-04-dienste-ueber-b-api-proxy.md`](../plans/2026-12-04-dienste-ueber-b-api-proxy.md),
Betrieb: [`b-api-betrieb.md`](../b-api-betrieb.md) §3. Sitzungstausch bleibt ausgeklammert
([`sitzungstausch-ueberblick.md`](../sitzungstausch-ueberblick.md)).

## Was sich ändert

- **BA-1 – eigene Spec für den Proxy-Eintrag:** `GET /openapi-bapi.json` (nicht in der Doku-Spec)
  liefert genau die Pfade, die das Widget ruft (`PROXY` in `api/openapi_public.py` = öffentliche
  Spec plus Abmelden, Dokumente, Ablage, Auftragsstand, Vorgänge). Die b-api vergibt Rechte nur aus
  dieser Spec; Studio, Verwaltung, Eval und Sitzungstausch stehen nie darin. Export nach
  `docs/api/openapi-bapi.json` (`scripts/export_openapi.py`, Gate `--check`).
  Test `test_openapi_bapi.py` sammelt die Widget-Pfade aus dem Quelltext (ui, ui-module, widget) —
  ein neuer Widget-Pfad ohne Eintrag macht die Suite rot.
- **BA-4 – Frontend-Schlüssel im Widget:** neues Attribut `api-key`. Der Schlüssel geht nur als
  `Authorization: Bearer …` (die CORS-Liste der b-api kennt `X-API-KEY` nicht) und nur an Adressen
  unter der `api-url`, für die er gesetzt wurde (je Basis gebunden; zwei Widgets auf einer Seite
  bleiben getrennt). Nur im Arbeitsspeicher, nie im Web-Speicher oder Log; ungültige Form wird
  verworfen (`console.warn`).
- **BA-4 – `asset-url`:** direkter Host für Modul-Bündel und die OAuth-Rückkehrseite, wenn `api-url`
  auf den Proxy zeigt (der Proxy liefert keine statischen Dateien).
- BA-2 (Client-IP) braucht keinen Code: Helm setzt `FORWARDED_ALLOW_IPS=10.0.0.0/8`.
- BA-3 (geteilter GET-Cache der b-api): einziger persönlicher GET der Proxy-Spec ist der Verlauf, er
  trägt `private, no-store` (Test).

## Einbindung

`api-url="https://<b-api>/api/v1/proxy/boerdi-chat"`, `api-key="<Frontend-Schlüssel>"`,
`asset-url="https://<chatbot-host>"`. `api-key` **nie** setzen, wenn `api-url` direkt aufs Backend
zeigt (siehe `einbindung-kurzanleitung.md`).

## Deploy

Keine Migration. Eintrag des Dienstes bei der b-api (Dienst-ID vergibt der b-api-Entwickler) mit
`openApiPath: /openapi-bapi.json` und den Kopfzeilen aus `b-api-betrieb.md` §3. Offene Grenzen
(CORS-Liste, WLO-11.0-Signatur, XFF am Ingress) stehen im Plan §10 (G-1 … G-10).
