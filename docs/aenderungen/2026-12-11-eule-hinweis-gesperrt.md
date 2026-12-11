# Eule: kein Auto-Hinweis während der Chip-Sperre (2026-12-11)

Befund aus dem Review von Commit `02d74f0` (Tour-Rückbau, delegiertes Review mit open-code-review):
Hover und Fokus zeigten die Sprechblase der gesperrten Eule nicht mehr, der einmalige Hinweis beim
ersten Öffnen (`is-hinting`) aber schon. Lädt die Sitzung noch ohne Kontext-Gruß, stand so
„Klick mich — ich zeig dir die Seite“ über einer gedämpften Eule, deren Klick verfällt.

- `frontend/projects/widget/src/app/widget/_widget-panel.scss`: die Regel der Hinweis-Blase trägt
  wie Wackeln, Hover und Fokus `:not([aria-disabled='true'])`.

Kein Deploy-Schritt außer dem neuen Image; keine Migration.
