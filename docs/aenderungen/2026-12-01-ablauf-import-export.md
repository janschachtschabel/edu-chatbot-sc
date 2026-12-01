# Abläufe als YAML importieren und exportieren, Anleitung für die KI (2026-12-01)

Auftrag: zusätzlich zur Bearbeitung im Studio einen Import der YAML zum Anlegen, einen Export
bestehender Abläufe, ein kleines Beispiel und eine Anleitung („Skill“) für eine KI, die alle
Fähigkeiten der Abläufe kennt. Plan: `docs/plans/2026-12-01-ablauf-import-export.md`.

## Was sich ändert

| Teil | Änderung |
|---|---|
| Backend | `POST /api/config/ablauf-import-vorbereiten` (`api/config_ablauf_austausch.py`): YAML lesen (`safe_load`), neue Kennung auf Wunsch, **immer `aktiv: false`**, Modell (422) und Prüfung; sagt, ob die Kennung vergeben ist (mit Version). Schreibt nichts — gespeichert wird über `PUT /api/config/file` |
| Backend | `GET /api/config/ablauf-anleitung`: Markdown aus `services/ablauf/anleitung_kern.md` (von Hand) und `services/ablauf/anleitung.py` (Katalog aus Manifesten, Diensten, Werkzeugen, freigegebenen Flows, Prüfregeln) |
| Backend | i18n `ablaeufe.import_kein_ablauf`; OpenAPI-Vertrag und `bewusste-vertragszusaetze.md` um beide Pfade ergänzt |
| Seed | `06-ablaeufe/beispiel_material.yaml` (aus, drei Testfälle; Schnellantworten, Freitext, Platzhalter, Verzweigung, KI-Abschnitt mit Startknopf, `ui_inhaltsrahmen`) = Beispiel der Anleitung |
| Studio | Abschnitt „Als YAML austauschen“ unter der Liste der Abläufe (`views/ablauf-austausch.component.ts`): Import mit Vorschau, Befunden, „Ersetzen“ (mit Rückfrage)/„Als Kopie“; Anleitung herunterladen/kopieren. Je Ablauf „Als YAML herunterladen“ (gespeicherter Stand). Texte de/en (`i18n/catalogue/ablauf-austausch.ts`) |
| Doku | `docs/ablaeufe.md`, Abschnitt „Import, Export und Anleitung für die KI“ |

## Entscheide

- Ein Schreibweg: der Import nutzt `PUT /api/config/file` (dieselben Prüfungen, Fassungen,
  Sicherungen wie der Rohtext); der neue Endpunkt bereitet nur vor.
- Importiert ist immer aus — auch beim Ersetzen eines eingeschalteten Ablaufs.
- Die Anleitung nennt nur, was die Prüfung annimmt: der Katalog kommt aus dem Code; Tests halten den
  Kern vollständig (Schrittarten, Auslöser, Felder) und sein Beispiel prüfbar.

## Deploy

- Werksabgleich für den neuen Seed `06-ablaeufe/beispiel_material` (ausgeschaltet).
- Keine Migration. Studio ist im Image; das Widget ist nicht betroffen.

## Tests

Backend `tests/test_ablauf_import_export.py` (neu; Anleitung vollständig, Kataloge aus dem Code,
Beispiel = Seed und prüfbar, Endpunkte mit Schlüssel, Import schaltet aus, schreibt nichts,
neue Kennung, Befunde, Modellfehler, Rundweg Import → Export); `test_openapi_contract.py`.
Studio `ablauf-austausch.component.spec.ts` (neu), `ablaeufe-seite.spec.ts`,
`group-section.component.spec.ts`.

## Review

Zwei unabhängige Reviews (Projektregel: ab 2 MAJOR ein zweites), alle Befunde behoben:

- **Erstes Review (2 MAJOR, 7 MINOR, 5 NIT):**
  - YAML-Verweise (`&`/`*`) werden abgewiesen (`seed_io.lade_ohne_alias`); Lesen, Modell und
    Prüfung laufen in einem Thread.
  - Die Dienst-Argumente im Katalog kommen aus `typen.DIENST_EINGABE` (zwei waren erfunden).
  - Die Anleitung ist an mehreren Stellen genauer (`$sprache` nur am Auftrag, keine
    Schnellantworten an fragenden Modulen, `schreibt` am Auftrag Pflicht, Modul-Auslöser,
    Länge der Wendungen).
  - Studio: Rückfrage vor „Ersetzen“, Fokus nach Abbrechen und Speichern, Meldung bei
    vergebener Kopie-Kennung, Export ohne Doppelklick; eine reservierte Kennung ist schon in der
    Vorschau ein Befund.
- **Zweites Review (1 MAJOR, 10 MINOR, 6 NIT):**
  - Die KI-Abschnitte des Beispiels haben einen `startknopf`; die Anleitung sagt, dass ein
    Abschnitt ohne ihn auf getippten Text wartet.
  - Der Katalog beschreibt verschachtelte Moduldaten mit Grenzen und Form.
  - Die Prüfregeln sind getrennt nach Befunden und Hinweisen (`pruefung_texte.HINWEISE`), ohne
    Textbausteine (`BAUSTEINE`).
  - Zu tiefe Verschachtelung gibt 400 statt 500.
  - Eine gescheiterte Kopie bietet kein „Ersetzen“ eines fremden Ablaufs an.
  - Weitere Punkte: Fokus und Sperrgrund (`aria-describedby`), `http.verify()` und
    zurückgesetzte Globals in den Specs (`isolate: false`).
