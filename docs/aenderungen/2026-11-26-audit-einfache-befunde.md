# Audit 2026-11-25: die einfachen Befunde (A1–A6)

Externes Sicherheits-Audit des Chatbots (Testserver, älterer Build). Bewertet am 25./26.11.;
umgesetzt sind die Befunde, die ohne Funktionsverlust zu beheben sind. Offen bleiben die
Sitzungs-Übergabe per `?bsid=` und die Grenzen/Kosten — beide brauchen eine eigene Abstimmung.

## Was sich ändert

| # | Befund | Ursache | Behebung |
|---|---|---|---|
| A1 | Ablehnung (M02) bzw. Krise (M01) suchte trotzdem Material | „keine Suche“ hing nur an `safety.blocked_tools`; wählte der Klassifikator das Muster über seinen Hinweis, war die Liste leer, und die Medientyp-Regel hängte die Suche an. Die Schnellwege (LP, Canvas) schaltete nur eine Erzwingung der Sicherheit ab (SF-1b) | `graph/nodes/route.py`: ein Muster mit `response_type` `refusal`/`empathy` sperrt die Suchwerkzeuge (`SPERRE_KRISE` plus die im Studio gepflegten `crisis_blocked_tools`) und schaltet die Schnellwege ab. Werkzeugauswahl, Schleife und Nachbearbeitung folgen über `blocked_tools`; ein schon gestarteter Vorabruf wird verworfen |
| A2 | Freitext wurde zum Medientyp („sexually suggestive scene“) und ging ungefiltert an den MCP | Der Entitäten-Seed erlaubt Klartext, kein Code prüfte gegen das Vokabular | `services/medientyp_pruefung.py`, aufgerufen in `graph/nodes/merge.py`: ein Wert bleibt wie geschrieben, wenn er als Ganzes bekannt ist (Sammlungs-Gattung, Seed-Beispiel auch gebeugt, Typ-Stichwort, LRT-Label); nennt er einen Typ nur als Teil längeren Texts, gilt nur der Typ („…video scene“ → `video`); sonst fällt er weg. Das LRT-Vokabular zählt nur, wenn es schon geladen ist — die Prüfung ruft den MCP nie selbst. Seed-Text `04-entities/entities.yaml` geschärft (selbst zu schreibende Texte sind kein Medientyp) |
| A3 | Medientyp aus dem Vorzug kehrte zurück | Gewolltes Mitnehmen des Typs holte einen ungeprüften Sitzungswert zurück | A2 prüft auch die Sitzung; ein Schutz-Zug (A1) entfernt `medientyp`/`medientypen` aus der Sitzung |
| A4 | „Ich konnte gerade keine Antwort erzeugen“ über einer gültigen Krisen-Box; leere Blase bei reinem HTML | Leer-Prüfung sah nur den Text, nicht Box/Karten/Blöcke; DOMPurify leerte reines HTML ohne Rückmeldung | Muster- und Agent-Weg zählen gleich: Box, Ergebnis, Karten oder anzeigender Block sind eine Lieferung → Begleitsatz `agent.delivered` statt `agent.failed`, keine Wiederholungen mehr (`tool_loop`, `respond`, `agent_loop`, `respond_agent`). Widget: bleibt nach der Bereinigung nichts Sichtbares, steht der Text (ohne Canvas-Marker) als Code da (`markdown-nachbearbeitung.alsCodeWennLeer`) |
| A5 | `session_busy` meldete „internal error“ | fester Text im SSE-Fehlerrahmen | `SitzungBeschaeftigt.sse_message = "session busy"`, `api/sse.py` nimmt ihn; Code und Widget-Text unverändert |
| A6 | fremde Links im Antworttext nur per Tooltip markiert | `title` ist auf Touch und für die Tastatur unsichtbar | sichtbares ↗ mit Vorlesernamen „externer Link, öffnet in neuem Tab“ (`role="img"` + `aria-label`, Schlüssel `link.externalSr` in Widget und Studio-Katalog) — kein versteckter Text, also auch ohne Stylesheet richtig (Inhaltsrahmen, Studio-Vorschau). Ein Marker aus dem Modelltext wird entfernt; der Link bleibt klickbar |

## Nicht geändert (bewusst)

- `arg_resolvers` reicht unauflösbare Labels weiter durch (gewollt, Test vorhanden) — die
  Ursache sitzt an der Quelle und ist dort behoben (A2).
- Der spekulative Vorabruf startet vor der Musterwahl; bei einem Schutzmuster wird sein Ergebnis
  über `blocked_tools` verworfen (ein MCP-Aufruf bleibt).
- Agent-Weg: `abschluss_nachholen` (J1) bleibt für Läufe mit Lieferung ohne Text.

## Deploy

- Werksabgleich für `04-entities/entities` (geänderte Beschreibung), sonst keine Migration.
- Widget-Bündel neu bauen (Renderer, Texte).

## Tests

`test_medientyp_pruefung.py` (neu), dazu Fälle in `test_route_node.py`, `test_merge_node.py`,
`test_respond_node.py`, `test_tool_loop.py`, `test_agent_loop.py`, `test_respond_agent.py`,
`test_chat_stream.py`; Widget `markdown-renderer.spec.ts` (zwei Sicherheitstests prüfen zusätzlich
das DOM: reines `<img onerror>`/`<video poster>` steht als Code da; der `<video poster>`-Fall mit
sichtbarem Text bewacht weiter `FORBID_TAGS`/`FORBID_ATTR`).

## Review

Unabhängiges Review: 2 MAJOR (Schnellwege umgingen A1; Vorlesetext ohne Stylesheet sichtbar)
und 6 MINOR (u. a. Typwort in Freitext, gebeugte Seed-Werte, `crisis_blocked_tools`, Marker aus
dem Modelltext, schwächerer Test, ungleiche Lieferungs-Zählung) — alle behoben.

Zweites, unabhängiges Review: kein CRITICAL/MAJOR mehr; behoben wurden 2 MINOR und 3 NIT:
- Ein Schutzmuster verwirft jeden Vorabruf (auch die Themenseiten-Suche, die vor der Musterwahl
  schon lief): `respond.spec_blocked`, Sperrliste `SPERRE_SCHUTZMUSTER` (`regex_gate`).
- Agent-Weg zählt Karten und anzeigende Blöcke auch im Hauptfall als Lieferung
  (`agent_abschluss.antwort_oder_ersatz(…, weitere_lieferung=…)`).
- Sichtbare Typnamen großgeschrieben bzw. als Label des Servers; eingeschleuste Marker werden
  ausgepackt statt gelöscht; die Zählung verworfener Werte läuft nur einmal.

## Nachtrag CI (2026-12-01)

Die CI lief erst nach dem Beheben des GitHub-Billings. Zwei Jobs waren rot:

- `build-and-smoke` und das §5.5-Gate (`frontend/scripts/check-widget-budget.mjs`): das
  Widget-Bündel lag mit 700,37 kB knapp über 700 kB, wegen der neuen Markdown-Nachbearbeitung
  (A4/A6). Nutzer-Entscheid 2026-12-01: Rohgrenze 705 kB (gzip bleibt 210 kB), in allen drei
  Stellen — `angular.json` (Warnung 670 kB, Fehler 705 kB), Gate-Skript und Plan §5.5
  (`docs/plans/2026-07-10-boerdi-chat-neubau.md`).
- `frontend`: das npm-Audit-Gate meldete GHSA-ghv9-86vm-4v8m (critical) in `cross-spawn` 7.0.6
  (über `eslint`, nur Entwicklung). Override auf 7.1.2 (`frontend/package.json`, Lockfile ändert
  nur `cross-spawn`).
