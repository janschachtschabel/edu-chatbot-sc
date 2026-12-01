# Plan: Abläufe als YAML importieren und exportieren, Anleitung für die KI (2026-12-01)

Auftrag (Nutzer, 01.12.): „die jetzige bearbeitung soll bleiben und zusätzlich fürs anlegen einen
import der yaml und einen export bestehender. kleines beispiel zusätzlich zu bestehenden abläufen
ist ok. hilfreich ist ein skill der einer ki dabei hilft diese sauber zu erstellen und der alle
fähigkeiten der abläufe kennt wie schnellantworten, texte, werkzeuge, ui, kestra und sinnvolle
dinge erzeugen kann die direkt laufen“.

## Entscheide

- **IE-1 Export:** im Studio je Ablauf „Als YAML herunterladen“ — der Text von
  `GET /api/config/file` (dieselbe Form wie der Reiter „Rohtext“), Dateiname `<kennung>.yaml`.
  Kein neuer Endpunkt.
- **IE-2 Import in zwei Schritten, ein Schreibweg:** `POST /api/config/ablauf-import-vorbereiten`
  liest die YAML (nur `safe_load`), setzt auf Wunsch eine neue Kennung, setzt **immer
  `aktiv: false`** und liefert den gespeicherten Text, Kennung, Titel, ob es die Kennung schon gibt
  (mit Version) und die Befunde der Prüfung. Er schreibt nichts. Gespeichert wird danach über das
  bestehende `PUT /api/config/file` (`create` bzw. `expected_version`) — damit gelten dieselben
  Prüfungen, Fassungen und Sicherungen wie beim Bearbeiten; kein zweiter Schreibweg.
- **IE-3 Kennung schon vergeben:** das Studio fragt „Ersetzen“ (schreibt mit der gelesenen Version;
  der ersetzte Ablauf ist danach aus) oder „Als Kopie“ (nächste freie Kennung wie „Duplizieren“: `<id>_kopie`, `<id>_kopie_2` …).
- **IE-4 Anleitung für die KI:** `GET /api/config/ablauf-anleitung` (Markdown, Studio-Schlüssel).
  Fester Kern (`services/ablauf/anleitung_kern.md`: Aufbau, Schrittarten, Auslöser, Schnellantworten,
  Texte und Platzhalter, Teile, Kestra-Aufträge, Freigaben, Tests, Regeln, Beispiel) plus aus dem
  Code erzeugt: UI-Module mit Parametern (Manifeste), Dienste, lesende und schreibende Werkzeuge,
  freigegebene Flows, alle Prüfregeln (`pruefung_texte`). Ein Test hält den Kern vollständig (jede
  Schrittart, jede Auslöser-Art, jedes Feld des Schritts). Im Studio: „Anleitung für KI“
  herunterladen bzw. kopieren.
- **IE-5 Beispiel:** `backend/seeds/06-ablaeufe/beispiel_material.yaml`, ausgeschaltet — Nachricht mit
  Schnellantworten, Freitext, Verzweigung, Modul, Ende; läuft ohne Anmeldung und ohne Netz.

## Aufgaben

1. Backend: Tests `test_ablauf_import_export.py` (rot) → `services/ablauf/anleitung.py`,
   `anleitung_kern.md`, `api/config_ablauf_austausch.py`, Router in `main.py`, OpenAPI-Inventar.
2. Seed `beispiel_material.yaml` + Test, dass alle Seeds die Prüfung bestehen (besteht schon).
3. Studio: `AblaufApi.importVorbereiten/anleitung`, Knöpfe in der Gruppe `06-ablaeufe`
   (Import, Anleitung) und je Zeile (Export), i18n de/en, Spec.
4. Doku `docs/ablaeufe.md` (Abschnitt „Import, Export, Anleitung für die KI“), Änderungsnotiz,
   Review, Suite, PR.
