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

**Beim Schreiben gefunden:** Der Rückweg liest Fach, Stufe und Zielgruppe an den Punkten. Ein neuer
Wert nur im Rahmen (`generation.frame`) ändert deshalb bestehende Punkte nicht, weil der Chat die
Rahmenwerte beim Hinweg an jeden Punkt schreibt. Die Anleitung beschreibt das so. Ob sich ein
geänderter Rahmen künftig auf alle Punkte mit dem alten Rahmenwert auswirken soll, ist offen.

Kein Code geändert, kein Deploy-Schritt.
