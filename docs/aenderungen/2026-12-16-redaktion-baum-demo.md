# Beispielseite mit Baumansicht für die Redaktion, Rückweg ohne Attribut (16.12.2026)

**Neu:** `/widget/redaktion-baum-demo.html` (`frontend/projects/widget/src/redaktion-baum-demo.html`).
Links ein bearbeitbarer Themenbaum (Format v2): Titel, Kurztitel, Beschreibung, Schlagworte;
Punkte hinzufügen, löschen, verschieben, ein- und ausrücken (Grenzen wie im Schema: oben 30,
je Punkt 15, Tiefe 4). Status `changed`/`moved`/`new` wie im Format. Fach, Stufe und Rolle bleiben
unverändert. Zurück per `confirmCollectionTree()`, auf Knopfdruck oder sofort (1 s Ruhe); das
Ergebnis (`ok` oder Grund) steht neben dem Knopf und im Ereignisprotokoll. Ein neuer Stand aus dem
Chat überschreibt offene Änderungen nicht ungefragt. Asset des Widget-Builds wie
`redaktion-demo.html` (angular.json, Freigabe in `check-widget-budget.mjs`).

**Fehler behoben:** Seit #116 sind die Themenbaum-Ereignisse ohne Attribut an — die Shell meldete
Vorschläge, aber der Rückweg im Widget (`confirmCollectionTree()` und `collectionTreeConfirmed` an
`document.body`) verlangte noch `collection-tree-events="true"` und antwortete sonst mit `aus`.
Eine Gastseite nach der Anleitung (ohne Attribut) konnte so nichts zurückgeben. Jetzt gilt dieselbe
Regel wie in der Shell: nur `"false"` schaltet aus. Test in `widget.component.spec.ts`
(vorher rot).

Geprüft: `ng test widget` 103, `ng test ui` 1717; Seite im Browser gegen einen nachgestellten
Vorschlag (Bearbeiten, Verschieben, Zurückgeben).
