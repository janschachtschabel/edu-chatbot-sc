# MCP generisch: Grenzen, Kacheln aus dem Antwortschema, Rollen statt Namen

Stand 10.12.2026, Branch `generische-mcp-anbindung`. **Nur Konzept, nicht freigegeben, nichts
gebaut.** Abgelegt für spätere Umbauten; Ausgangspunkt war die Frage, warum ein KI-Client jeden
MCP generisch nutzen kann, der Chatbot als Hauptserver aber nur WLO-MCP und edu-sharing-mcp.

## 1 Ausgangslage

Der Chatbot hat zwei Ebenen der MCP-Anbindung:

- **Generisch („Server hinzufügen“, weitere Server):** jeder MCP. Das Modell bekommt dessen
  Werkzeuge als `server__werkzeug`, ruft sie frei, die Antwort geht als Text zurück. Keine
  Anmeldungen, kein Dienst-Token. Genau das, was ein KI-Client macht.
- **Fachlich (Hauptserver):** alles darüber hinaus. Der Code kennt die Werkzeuge beim Namen
  (rund 30 WLO-Namen, gut 1.100 Stellen in über 100 Dateien, dazu 15 Seed-Dateien). Die Linie
  `core` (edu-sharing-mcp) übersetzt nur Namen und wenige Werte an der Grenze
  (`domain/mcp_vertrag.py`, `UMBENANNT`/`WERTE`); intern bleiben die WLO-Namen die Schlüssel.

## 2 Was am Werkzeugnamen hängt

| Bereich | Wo (Stellen, gezählt 10.12.) | Warum | Generisch lösbar? |
|---|---|---|---|
| Kacheln, Treffer, Themenseiten | `card_collect`, `services/mcp/parsers/`, `topic_pages`, `ui_module/abgeleitet.py` | Karten werden ohne Modell aus der Suchantwort gebaut (Form der WLO-Antwort, `node_id` Pflicht). Extras: Vorschaubild über das Repository, „mehr laden“, Absprung in die WLO-Suche, Sammlungen aufklappen. | Ja, über Abschnitt 4 — mit weniger Extras |
| Muster-Modus, Abkürzungen ohne Modell | `prefetch` (46), `lp_fast_path`, `direct_actions`, `page_context` | Der Code ruft selbst „die Suche“/„die Themenseite“. | Nur über Rollen (Abschnitt 5) |
| Abläufe (Themenbaum, Upload, Dokumente, Ablage) | `services/ablauf` (121), `services/dokumente` (62), `ui_module/upload_*` | Schritte rufen bestimmte Werkzeuge und lesen deren `structuredContent`. | Nein — edu-sharing-Fachlichkeit |
| Schreibschutz | `domain/write_confirm.py`, `agent_write`, `prepared_write` | Zwei-Schritt-Absprache des WLO-MCP (Vorschau + `confirmToken`), kein MCP-Standard. | Teilweise: `readOnlyHint` (bei weiteren Servern schon genutzt) → „schreibend = jedes Mal fragen“ |
| Krisen-Sperre | `services/safety/regex_gate.py` | Sperrt gezielt die Such-Werkzeuge. | Nur grob (alle Werkzeuge sperren) oder über Rollen |
| Datenschutz in Antworten | `domain/tool_result_redaction.py` (37) | Kürzt je Werkzeug auf erlaubte Felder, bevor die Antwort ins Modell geht. | Nur pauschal oder über ein Antwortschema |
| Anmeldung, Sitzung | `wlo_auth_status`, Sitzungsübernahme, Zugangsblock | Absprache mit edu-sharing. | Nein |
| Argumente reparieren | `services/mcp/arg_resolvers.py` | Vokabular (Fach/Stufe → URI), Sammlungs-Kennungen. | Nein |
| Master-Skill, Studio, Eval | 15 Seeds, Studio-Schalter, Golden-Tests | Nennen Werkzeuge beim Namen. | Nur durch Pflege |

**Folge:** Ein fremder MCP als Hauptserver hätte bestenfalls Agent-Modus mit eigenen Werkzeugen
und Kacheln. Muster, Abläufe, Anmeldung und Vokabular fielen weg — Datenschutz-Kürzung und
Krisen-Sperre **still**. Er leistete nicht mehr als ein weiterer Server, bekäme aber die
Anmeldungen. Ein „generischer Hauptserver mit Sonderregeln“ (Option 3) wird darum nicht verfolgt.

## 3 Verworfene Wege

- **Kacheln vom Modell füllen lassen** (Option 1): zusätzlicher LLM-Aufwand je Antwort
  (grob 2.000–4.000 Ausgabe-Token bei 20 Treffern), langsamer. Nutzer-Entscheid 10.12.: nein.
- **Belegprüfung** (Option 2: Kachel nur annehmen, wenn ihr Link wörtlich in einer
  Werkzeugantwort des Zugs stand): nur nötig, wenn das Modell füllt — entfällt mit Option 1.
- **Fremder Hauptserver mit Ausnahmen** (Option 3): zu viele Fehlerquellen, siehe Abschnitt 2.

## 4 Vorschlag A — Kacheln aus dem Antwortschema (für weitere Server)

Ohne Modell, streng statt geraten:

- Festes **Kachel-Profil:** eine Liste von Einträgen mit mindestens Titel (Text) und Link
  (`http`/`https`); wahlweise Kurztext, Bild-URL, Art.
- Das Backend baut Kacheln nur, wenn `outputSchema` des Werkzeugs bzw. das gelieferte
  `structuredContent` das Profil **eindeutig** erfüllt (feste Feldnamen-Liste je Rolle im Profil,
  Typen geprüft; mehrdeutig → keine Kacheln).
- Sonst Text wie heute. Fehlzuordnung fällt auf die sichere Seite.
- Die Daten kommen direkt aus der Serverantwort — keine Belegprüfung nötig; Links laufen durch
  dieselbe Link-Prüfung wie heute (`http_url`).
- Bild-URLs fremder Server: wegen DSGVO (IP der Person an Dritte) nur über eine Freigabe je
  Server im Studio oder gar nicht.

## 5 Vorschlag B — Rollen statt Namen (Absprache mit den MCP-Entwicklern)

Jedes Werkzeug meldet in `_meta` (MCP-Standard erlaubt freie Metadaten) eine **Rolle**, z. B.
`inhalte-suchen`, `themenseite-lesen`, `sammlung-lesen`, `vokabular`, `metadaten-schreiben`,
`anmeldestatus`; dazu `readOnlyHint`/`destructiveHint` und ein `outputSchema` für Treffer.

Dann können Muster-Modus, Abkürzungen, Krisen-Sperre, Datenschutz-Kürzung und Schreibschutz an
der Rolle statt am Namen hängen; `UMBENANNT` entfällt. Abläufe und Anmeldung bleiben
edu-sharing-spezifisch, aber **jeder edu-sharing-kompatible Server, der die Rollen meldet**, passt
ohne Code-Änderung.

## 6 Vorschlag C — Hauptserver auf die edu-sharing-Familie begrenzen

- Erlaubt: Linien `wlo-1.8` und `core`, später jeder Server mit Rollen (Abschnitt 5).
- „Verbindung prüfen“ vor dem Speichern (Studio), Backend prüft beim Speichern einer neuen
  Hauptserver-Adresse: nicht erreichbar oder Art unbekannt → nicht gespeichert, mit Erklärung.
  Ausnahme: Art unter „Erweitert“ fest eingestellt → nur erreichbar.
- Unbekannter Server ist „unbekannt“, nicht still `wlo-1.8` (`aus_serverinfo`/`erkennen`).
- Senkt das Risiko „beliebiger Server bekommt die Anmeldungen“; ersetzt S13 (Freigabeliste) nicht.

## 7 Reihenfolge, wenn umgebaut wird

1. C (klein, sofort sinnvoll; mit „Werkzeuge und Vokabular neu abrufen“).
2. B als Wunsch an die Entwickler von WLO-MCP und edu-sharing-mcp.
3. A, sobald ein weiterer Server ein `outputSchema` für Treffer liefert.
4. Danach schrittweise Namen → Rollen (Krisen-Sperre und Datenschutz zuerst).
