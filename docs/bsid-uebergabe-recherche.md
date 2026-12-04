# Die Gesprächskennung in der Adresse (`?bsid=`) – Prüfung der Fix-Idee

Stand: 04.12.2026, geprüft gegen den Staging-Baum (main `2cb58e7` + lokale Pläne). Nichts gebaut.
Anlass: externes Sicherheits-Audit vom 25.11.2026, Punkt „Session-ID als Inhaber-Geheimnis“. Die dort
skizzierte Fix-Idee (Stufe 1 / Stufe 2) wird hier gegen den Code geprüft und bewertet.

Verwandt: `entscheidungen-offen.md` (H-1, A-7), Änderungsnotiz `aenderungen/2026-10-31-paket-19-3.md`
(H-4, M-8), `sitzungstausch-recherche.md` (andere Baustelle: WLO-Anmeldung, nicht die Gesprächskennung).

---

## 1. Worum es geht

Jedes Gespräch im Widget hat eine Kennung (`bb-` + UUID, 128 Bit Zufall). Sie ist **der Schlüssel zum
Verlauf**: `GET /api/sessions/{id}/messages` gibt den Verlauf ohne Anmeldung heraus – so stellt das Widget
ein Gespräch nach dem Neuladen wieder her (`backend/src/boerdi/api/sessions.py:285`).

Damit ein Gespräch beim Wechsel zwischen WLO-Seiten auf **verschiedenen Domains** weiterläuft (Cookie und
localStorage gelten nur je Domain), hängt das Widget die Kennung als `?bsid=` an Links zu vertrauten
Hosts. Das Widget auf der Zielseite liest sie, übernimmt das Gespräch und entfernt `bsid` sofort aus der
Adresszeile.

Das Audit bemängelt: Die Kennung wandert sichtbar durch Adressen und landet dort, wo Adressen landen –
kopierte Links, Browserverlauf geteilter Schulrechner, Server-Logs, Statistik. Wer sie hat, liest das
Gespräch mit.

### Was die Kennung öffnet – und was nicht

| Öffnet | Öffnet nicht |
|---|---|
| Verlauf lesen (bis 200 Nachrichten), inkl. Vorschau-Boxen von Schreibvorgängen (A-7) | WLO-Anmeldung: hängt nicht am Gespräch, reist je Zug im Kopf mit, wird nicht gespeichert |
| im selben Gespräch weiterschreiben (Chat-Endpunkt nimmt jede gültige Kennung) | Schreiben im Repository: Freigabe ist an die Person und ihren Klick gebunden |
| | Diagnose-Daten (Zugakte, Debug): nur fürs Studio (`darf_diagnose`) |

Einordnung im Audit-Nachgang (26.11.): **mittel, nicht kritisch.**

### Bereits entschieden bzw. umgesetzt

- **H-1 (14.10., Nutzer):** `?bsid=` behält Vorrang vor Cookie und localStorage. Bekanntes Restrisiko:
  Wer jemandem einen Link mit **seiner eigenen** Kennung unterschiebt, liest dessen weiteres Gespräch mit.
- **H-4 (Paket 19):** Kennung reist nur, wenn `persist-session` an ist (`uebergabeKennung()`,
  `chat-shell.component.ts:1917`). Vorgabe im Widget: an.
- **M-8 (Paket 19):** Der Seitenkontext schickt die Adresse ohne Query – nur `v`, `id`, `p`, `page_id`
  bleiben (`page-context-detector.ts:84`, `seitenAdresse`).
- **N-9 (Paket 19):** Kurze Kennungen werden öffentlich wie unbekannte behandelt (kein Raten).
- Verlauf mit `Cache-Control: private, no-store`; Abruf ratenbegrenzt; Aufbewahrungsfrist löscht alte
  Gespräche (`services/aufbewahrung.py`).

---

## 2. Wo die Kennung heute auftaucht

| Ort | Stand im Code | Risiko |
|---|---|---|
| **`href` von Links im Widget** (Markdown-Antworten, Karten, Ergebnis-Boxen, Web-Links, Themenseiten-Knopf, Kopfzeilen-Navigation) | wird **schon beim Rendern** in den `href` geschrieben: `markdown-renderer.ts:245`, `card-list.component.ts:92/125/240`, `result-groups.component.ts:209/220`, `swimlanes.component.ts:103`, `web-links.component.ts:85`, `result-grouping.ts:193/209/300/309/335`, `widget.component.ts:866` (`headerNavHrefWithBsid`) | **hoch:** „Link kopieren“, Ziehen in eine Nachricht, Teilen → Kennung reist mit |
| Klick-Handler | `link-handoff.ts:49` setzt `bsid` beim Klick noch einmal (idempotent) – hört nur auf `click`, nicht auf `auxclick` (`host-bridges.ts:89`) | – |
| Bot-Navigation / Lotsen-Chips | `resolveGuideNavUrl` (`link-handoff.ts:146`) hängt `bsid` erst beim Navigieren an | gering: nur kurz in der Adresszeile |
| **Adresszeile der Zielseite** | Widget entfernt `bsid` per `history.replaceState` beim Start (`session-id.ts:48`) | mittel: nur wenn dort ein Widget läuft; sonst bleibt `bsid` stehen |
| **Browserverlauf** | Der Besuch der Adresse **mit** `bsid` wird vom Browser vermerkt, bevor das Widget sie entfernt | mittel: geteilte Schulrechner (zu messen, s. §6) |
| **Server-Logs / Matomo der Zielseite** | Die Anfrage-Zeile mit `bsid` kommt beim Server an, bevor ein Skript läuft | mittel: liegt außerhalb des Chatbots |
| Referer an Dritte | Browser-Vorgabe `strict-origin-when-cross-origin` schickt fremden Hosts nur die Herkunft | gering |
| Seitenkontext (`page_url`) | Query schon entfernt (M-8) | **erledigt** |
| Druckfenster | nutzt die rohen Adressen (`print-lernpfad.ts:40`), kein `bsid` | keins |

---

## 3. Die Fix-Idee aus dem Audit-Nachgang (26.11.)

> **Stufe 1 (ohne Funktionsverlust):** bsid erst beim Klick anhängen statt im `href`; bsid vor dem
> Speichern aus `page_context` entfernen; WLO bitten, bsid in Matomo/Logs auszublenden.
>
> **Stufe 2 (nach Bestandsaufnahme + E2E):** Einmal-Code `?bh=` (2 Min, einmalig, Einlösen nur per
> JS-POST wegen Link-Scannern; mehrere Tabs / Zurück / alte Lesezeichen bedenken; Übergangsfrist für alte
> Links). bsid dient anonymen Nutzern für Domainwechsel und späteres Fortsetzen – nicht abschaffen.

---

## 4. Prüfung Stufe 1

### 1a – Kennung erst beim Klick statt im `href`: **trägt, mit zwei Ergänzungen**

Was es bringt: Kopierte, gezogene und geteilte Links tragen keine Kennung mehr – das ist der größte Teil
des Audit-Befunds.

Was es braucht:

1. **`href` roh lassen** an allen Stellen der Tabelle in §2 (eine zentrale Änderung: `withBsid` gibt für
   die Anzeige die rohe Adresse zurück; der Cache-Schlüssel des Markdown-Renderers braucht die Kennung
   dann nicht mehr, `shell-render.ts:61`).
2. **Mittelklick abdecken:** Der Handler hört heute nur auf `click`. Ein Mittelklick löst `auxclick` aus;
   bisher funktionierte er nur, weil die Kennung schon im `href` stand. → zusätzlich `auxclick`
   (Taste 1) im selben Scope abfangen. Strg/Cmd-Klick, Enter auf dem Link und Vorleser lösen `click`
   aus – die gehen schon.
3. **Kopfzeilen-Navigation** (`headerNavHrefWithBsid`) ebenfalls auf „beim Klick“ umstellen.

Was bleibt (kleiner Funktionsverlust, bewusst): Rechtsklick → „In neuem Tab öffnen“ auf einen Link zu
einer **anderen Domain** öffnet die Seite ohne Kennung – dort beginnt ein neues Gespräch. Auf derselben
Domain unverändert (Cookie/localStorage). Das ist genau der Preis dafür, dass „Link kopieren“ nichts mehr
verrät; beide lassen sich im Browser nicht unterscheiden.

Aufwand: klein (Widget, keine Backend-Änderung). Tests: bestehende Spec-Blöcke „Outgoing-Link-Rewrite“
und `session-id.spec.ts` anpassen, neuer Test „`href` ohne bsid, Klick/Mittelklick mit bsid“.

### 1b – bsid aus dem Seitenkontext entfernen: **schon erledigt**

Seit Paket 19 (M-8) schickt das Widget die Adresse ohne Query (nur `v`, `id`, `p`, `page_id`). Damit
kommt `bsid` weder in `sessions.entities._greeted_pages` noch an den MCP. Optional zusätzlich im Backend
(`seitenkontext_eingang.deckle_seitenkontext`) `bsid` aus `page_url` streichen, falls ein anderer Client
(Browser-Erweiterung, `/api/agent`) eine volle Adresse schickt – Verteidigung in der Tiefe, wenige Zeilen.

### 1c – WLO: bsid in Matomo und Logs ausblenden: **trägt, liegt bei WLO**

- Matomo kann Query-Parameter je Website oder global ausschließen („URL-Parameter ausschließen“) –
  `bsid` und `bgm` eintragen.
- Webserver-Logs der WLO-Hosts: Log-Format ohne Query oder `bsid` per `map` maskieren.
- Ohne das bleibt die Kennung in den Logs der Zielseiten, egal was das Widget tut (die Anfrage kommt an,
  bevor ein Skript läuft). Erst Stufe 2 löst das von unserer Seite.

### 1d – neu: Vertrauensliste schlank halten

Die Liste der Hosts, die `bsid` bekommen (Studio „Widget“ → vertraute Hosts), sollte **nur Hosts mit
eingebettetem Widget** enthalten. Auf einem vertrauten Host ohne Widget entfernt niemand `bsid` aus der
Adresse – sie bleibt stehen, wird gebookmarkt und geteilt. Kein Code, nur Pflege; einmal prüfen.

---

## 5. Prüfung Stufe 2 (Einmal-Code `?bh=`)

### Ablauf

1. **Klick** auf einen Link zu einer anderen vertrauten Domain → Widget holt per `POST
   /api/sessions/handoff` (Kennung im Körper, nicht in der Adresse) einen Code: zufällig, 128 Bit,
   gültig 2 Minuten, **einmal** einlösbar, an das Gespräch gebunden.
2. Navigation zu `ziel?bh=<code>`.
3. **Ziel-Widget** entfernt `bh` sofort aus der Adresse und löst per `POST
   /api/sessions/handoff/redeem` ein → bekommt die Kennung, legt sie in Cookie/localStorage der Domain.
4. Code verbraucht oder abgelaufen → neues Gespräch, kurzer Hinweis „Das Gespräch ließ sich nicht
   mitnehmen“.

### Was das löst

| Ort | mit Code |
|---|---|
| Server-Logs, Matomo, Browserverlauf, Adresszeile | enthalten nur einen **verbrauchten** Code – wertlos |
| Link-Scanner (Mail-Programme, Safe Links), Vorschau-Bots | rufen nur per GET ab, lösen nichts ein (Einlösen nur per Skript-POST) |
| geteilte Schulrechner | Verlaufseintrag nach 2 Min bzw. nach dem Einlösen nutzlos |

### Prüfergebnis: **trägt, aber vier Punkte müssen vorher entschieden werden**

1. **Neue Tabs und Popup-Sperren.** Der Code muss beim Klick erst geholt werden (Netzaufruf). Für Links
   mit `target="_blank"` muss das Fenster **synchron** im Klick geöffnet werden (sonst greift die
   Popup-Sperre) und die Adresse danach gesetzt werden. Mittelklick/Strg-Klick öffnen der Browser selbst –
   dort kann das Widget nicht warten. Vorschlag: Für diese Fälle einen Code **vorab** halten (je Seite
   einer, beim ersten Hover/Fokus geholt, nach Gebrauch oder 2 Min neu) – oder sie ohne Übergabe öffnen.
2. **Zurück-Taste, Neuladen, zweiter Tab.** Zurück auf die Ursprungsseite: unkritisch (eigene Domain,
   eigene Kennung). Neuladen auf dem Ziel: unkritisch (Code schon entfernt, Kennung gespeichert). Dieselbe
   Adresse in einem zweiten Tab: Code verbraucht → neues Gespräch. Akzeptabel.
3. **H-1 wird nicht gelöst.** Wer jemandem einen Link unterschieben will, holt sich für sein eigenes
   Gespräch einen Code und verschickt ihn – nur muss das Opfer innerhalb von 2 Minuten klicken. Das macht
   den Angriff unpraktisch, nicht unmöglich. Vollständig lösen ließe sich H-1 nur mit einer
   **abgezweigten Sitzung** (Einlösen erzeugt eine neue Kennung mit kopiertem Verlauf) – das bricht aber
   Abläufe und „Meine Vorgänge“, die an der Kennung hängen. **Empfehlung:** nicht abzweigen; H-1 bleibt
   entschiedenes Restrisiko, Stufe 2 verkleinert es.
4. **Wer liest `bsid` noch?** Laut Kommentar in `host-bridges.ts:84` ergänzen manche Host-Seiten `bsid`
   selbst per Skript. Dazu alte Lesezeichen und geteilte Links mit `bsid`. → **Bestandsaufnahme bei WLO
   (Seiten-Skripte, Redaktion, md-editor)** und eine Übergangszeit: `bsid` weiter annehmen (Schalter,
   Vorgabe an), nach z. B. drei Monaten per Schalter aus. Solange `bsid` angenommen wird, bleibt der
   Rest-Befund für alte Links bestehen.

### Technik und Aufwand

- Backend: Tabelle oder Valkey-Schlüssel `handoff_code → session_id, expires_at, used`; zwei Endpunkte,
  ratenbegrenzt, Code nie loggen; Aufräumen über die bestehende Aufbewahrung. Bei mehreren Pods geteilter
  Speicher (DB reicht).
- Widget: Klick-Pfad asynchron (`preventDefault` → Code → Navigation), Einlösen in `session-id.ts`
  Stufe A, Übergangsschalter für `bsid`.
- Tests: Unit (Ablauf, Einmaligkeit, Frist), E2E über **zwei Herkünfte** (Playwright mit zwei Hosts),
  Popup-Fall.
- Aufwand: mittel (etwa ein Paket wie Paket 19-3).

---

## 6. Bewertung und Empfehlung

| Schritt | Wirkung auf den Befund | Funktionsverlust | Aufwand | Empfehlung |
|---|---|---|---|---|
| 1a `href` roh, Kennung beim Klick (+ `auxclick`) | groß (kopierte/geteilte Links) | „In neuem Tab öffnen“ per Rechtsklick über Domaingrenzen beginnt neu | klein | **ja, zuerst** |
| 1b Seitenkontext | – | – | – | erledigt; Backend-Strich optional |
| 1c Matomo/Logs bei WLO | mittel (Logs der Zielseiten) | keiner | extern | **ja, Bitte an WLO** |
| 1d Vertrauensliste prüfen | mittel (Hosts ohne Widget) | keiner | Pflege | **ja** |
| 2 Einmal-Code | groß (Logs, Verlauf, Adresszeile) | Code verfällt nach 2 Min / zweiter Tab neu | mittel | **nach Bestandsaufnahme**, mit Übergangsschalter |
| Abgezweigte Sitzung | löst H-1 | bricht Abläufe/Vorgänge | groß | **nein** |

**Reihenfolge:** 1a + 1d (ein kleines Widget-Paket) → 1c an WLO weitergeben → Bestandsaufnahme der
`bsid`-Nutzer → Stufe 2 mit Schalter → nach Übergangszeit `bsid` abschalten.

Die Kernaussage aus dem Audit-Nachgang bleibt richtig: Anonyme Nutzer brauchen die Übergabe für den
Domainwechsel und das spätere Fortsetzen; sie wird nicht abgeschafft, nur unsichtbarer und kurzlebiger.

---

## 7. Offene Fragen

1. **Browserverlauf messen:** Behalten Chrome/Firefox/Edge die Adresse **mit** `bsid` im Verlauf, obwohl
   das Widget sie per `replaceState` entfernt? (Entscheidet, wie dringend Stufe 2 für Schulrechner ist.)
2. **Vertrauensliste:** Welche Hosts stehen heute auf Staging/Produktion drin, und läuft auf jedem ein
   Widget?
3. **WLO:** Welche Seiten-Skripte hängen `bsid` selbst an? Wer pflegt Matomo und die Webserver-Logs?
4. **Rechtsklick „In neuem Tab öffnen“** über Domaingrenzen ohne Gesprächsübernahme – akzeptabel?
5. Stufe 2: Mittelklick/neue Tabs mit vorab gehaltenem Code oder ohne Übergabe?
6. Übergangszeit für alte `bsid`-Links: wie lange?

---

## 8. Quellen im Code

- Kennung, Prüfung, Übernahme und Entfernen: `frontend/projects/ui/src/session/session-id.ts`
- Klick-Umschreiben, Bot-Navigation: `frontend/projects/ui/src/session/link-handoff.ts`
- `withBsid`, vertraute Hosts: `frontend/projects/ui/src/session/trusted-host.ts:140`
- Klick-Scope (Shadow-Root, nur `click`): `frontend/projects/ui/src/widget/host-bridges.ts:78`
- Weitergabe nur mit `persist-session`: `frontend/projects/ui/src/shell/chat-shell.component.ts:1917`
- Links im Markdown: `frontend/projects/ui/src/markdown/markdown-renderer.ts:200`
- Kopfzeilen-Navigation: `frontend/projects/ui/src/widget/guide-mode-config.ts:163`
- Seitenkontext ohne Query: `frontend/projects/ui/src/page-context/page-context-detector.ts:72`
- Verlauf öffentlich: `backend/src/boerdi/api/sessions.py:285`
- Entscheide: `docs/entscheidungen-offen.md` (H-1, A-7), `docs/aenderungen/2026-10-31-paket-19-3.md`
