# Kästchen zum Ankreuzen in Chat und Druck (26.12.2026)

**Anlass:** Quiz, Checklisten und Selbsteinschätzung schreiben Antworten als `- [ ] A`. Im Chat
fehlten die Kästchen (der Formularfilter aus Paket 19 verwirft jedes `<input>`), in der
Druckansicht standen Punkt und Klammern als Text.

**Jetzt**

- Chat und Inhaltsrahmen zeigen anklickbare Kästchen, der Antworttext ist die Beschriftung.
  Tabellenzellen, die nur `[ ]` oder `[x]` enthalten, bekommen ebenfalls eines.
- Die Druckansicht zeigt dieselben Kästchen, leer oder wie im Text vorgegeben.
- Die Vorschau der Materialvorlagen im Studio zeigt sie ebenso.
- Der Filter ist unverändert: Formularelemente aus dem Modelltext fallen weiter weg. Die Kästchen
  setzt `frontend/projects/ui/src/markdown/kaestchen.ts` erst nach der Bereinigung ein, ohne Namen,
  Wert und Formular.
- Die heruntergeladene Datei behält `- [ ]`.

**Grenze:** Das Ankreuzen ist nur für die Person am Bildschirm. Es wird nicht gespeichert, nicht an
den Chatbot geschickt und nicht in den Druck übernommen. Ein Sprachwechsel im Widget setzt die
Haken zurück.

**Deploy:** neues Image (Widget und Studio), danach die Seite einmal hart neu laden. Keine Migration.
