# Änderungsnotiz 2026-12-15 — Anleitung für die Redaktionsumgebung

**Neu:** `docs/redaktion-themenbaum-anbindung.md`. Die Anleitung richtet sich an die Entwicklung
der Redaktionsumgebung und beschreibt:
- das Einbinden,
- beide Ereignisse (`collectionTreeProposed`, `collectionTreeConfirmed`),
- alle Felder des Formats v2 mit einem echten Beispielbaum,
- die Rückgabegründe,
- die Prüfungen auf dem Rückweg und einen Beispielablauf.

**Korrigiert:** `docs/schemas/collection-tree-confirmed.schema.json`. `based_on_revision` hieß
dort noch „nur zur Nachverfolgung“; der Wert führt inzwischen zu `veraltet`.

**Beim Schreiben gefunden und behoben:** Ein neuer Rahmen (`generation.frame`) änderte beim
Rückweg die bestehenden Punkte nicht, weil der Chat die Rahmenwerte beim Hinweg an jeden Punkt
schreibt. Jetzt folgen dem neuen Rahmen alle Punkte, die noch genau den alten Rahmenwert tragen
(`themenbaum_v2/umwandlung.entwurf_aus_v2`). Ein eigener, anderer Wert an einem Punkt bleibt.

**Ereignisse immer an (Nutzer-Entscheid):** `collectionTreeProposed` und `collectionTreeConfirmed`
brauchen kein Attribut mehr; `collection-tree-events="false"` schaltet sie aus. Den Knopf „In großer
Ansicht bearbeiten“ gibt es nur mit ausdrücklichem `"true"` — auf Seiten, die nicht zuhören, wäre
er wirkungslos. Folge: Jede Änderung an einem Entwurf ruft jetzt in jeder Einbettung einmal
(entprellt) die Umrechnung `POST /api/ui/strukturentwurf/vorschlag` auf. Sie ruft kein Modell und
speichert nichts, aber es sind zusätzliche Aufrufe.

Kein Deploy-Schritt außer dem neuen Image.
