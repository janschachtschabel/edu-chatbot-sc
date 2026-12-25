# 2026-12-25 – Ein Datenformat für beide Themenbäume

Plan: `docs/plans/2026-12-25-themenbaum-ein-format.md`

- **Ein Format:** Der Sammlungsbaum (`ui_themenbaum`, jetzt Version 2) und seine nachgeladenen Zweige sind ein
  Baum v2 (`wlo.themenbaum@2`) wie der Themenbaum-Entwurf. Das alte Anzeigeformat ist entfernt, ohne Umwandler.
- **Abwärtskompatibel:** neu sind nur optionale Angaben unter `metadata.generation.boerdi`; bisherige Bäume v2 gelten weiter.
- **Anzahl der Inhalte** in beiden Modulen neben dem Titel (einschließlich Unterthemen, ohne Zusatzabruf). Im
  Entwurf nur an Punkten aus edu-sharing; dem Punkt zugeordnete Materialien heißen daneben „3 zugeordnet“.
- **Strukturabgleich:** ist die direkte Anzahl nicht lesbar, steht keine Zahl mehr da (vorher die Gesamtzahl).

**Deploy:** Backend und Widget gemeinsam (dasselbe Image). Keine Migration, keine Seeds. Sammlungsbäume in alten
Chats erscheinen als Liste mit Links. Wer `POST /api/ui/themenbaum/zweig` selbst nutzt, liest jetzt `collection` statt `knoten`.
