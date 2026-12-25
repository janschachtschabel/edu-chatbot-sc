# UI-Module einheitlich (24.12.2026)

Auftrag des Nutzers vom 24.12.2026: Beschriftungen im Upload kürzer; „Themen in WLO“ (`ui_themenbaum`) bekommt die Optik des Themenbaum-Entwurfs (`ui_strukturentwurf`); die Widgets sprechen von edu-sharing, nicht von WLO; die übrigen Module werden optimiert.

## Entscheide

- **UE-1 Name.** In allen sichtbaren Texten der UI-Module (de, en) heißt das Repository **edu-sharing**. Wo es nur um die Anmeldung geht, steht kein Name („geht nur mit Anmeldung“): So passt es zum Konto-Knopf der Shell. Marken und Daten (Sammlungs- und Quellennamen, Adressen, Schlüssel wie `wlo`, `wlo.themenbaum@2`) bleiben. Shell, Bot-Texte, Prompts und Studio-Oberfläche bleiben, außer sie zitieren eine Beschriftung eines Moduls: Zitate stimmen immer wörtlich.
- **UE-2 Upload.** Frage „Was soll mit den Dateien passieren?“, Karten „Nur lesen“ und „Lesen und erschließen“, Häkchen „Metadaten erzeugen“, Knöpfe „Zur Vorschau“, „Dateien lesen“, „Nur Namen lesen“. Ohne Erschließung heißt die Karte „In edu-sharing ablegen“. Der Zustimmungsknopf nennt die Folge: „In edu-sharing ablegen und erschließen“.
- **UE-3 Zustimmung.** Was gespeichert, überschrieben oder an das KI-Modell gegeben wird, steht vor dem Klick ohne Aufklappen da. Kürzen ja, weglassen nein.
- **UE-4 Schnittstellen.** Manifeste, Schlüssel, Antworten ans Backend und Verhalten bleiben; geändert werden Texte und Gestalt.

## Pakete

| Paket | Inhalt | Branch |
|---|---|---|
| UE-A | Upload-Texte nach UE-1/UE-2, alle Zitate in Seeds, Backend, Studio, Doku, Tests | `upload-kompakt` (#130) |
| UE-B | `ui_themenbaum` wie der Entwurf: gleicher Kopf, Zahl der Themen, Linien und Pfeile, Trennstriche, Aktionszeile zum gewählten Thema, ein Hinweis statt zwei, Baum rollt in sich, „Als Entwurf bearbeiten“ als leiser Weg; Name nach UE-1 | `ui-module-einheitlich` |
| UE-C | `ui_strukturabgleich`: eine Zeile je Thema, Baum mit Linien und Klappen, rollt in sich, große Abgleiche zugeklappt mit Summe, „Lücken“ zu, Zählregeln hinter „Genauer“ | `ui-module-einheitlich` |
| UE-D | Kleine Fehler: Linkzeilen 24 px, Kacheln bei 218 px, Titel im Inhaltsrahmen umbrechen, Klappknöpfe der Freigabe mit Zustand, beantwortete Rückfrage kurz; übrige Texte nach UE-1 | `ui-module-einheitlich` |
| UE-E | Gesamt-Review aller neun Module mit Befundbehebung (Auftrag 24.12.): zwei unabhängige Durchgänge, (1) Code, Vertrag, Sicherheit, (2) Bedienung, Barrierefreiheit, Darstellung im echten Browser; danach Behebung und Gegenprüfung ab 2 MAJOR oder 1 CRITICAL | `ui-module-einheitlich` |

Der Entwurf selbst ändert sein Aussehen nicht. Gemeinsames kommt als Baustein nach `_baum/`.

## Abnahme

Höhen vorher und nachher bei Modulbreite 349, 218, 315 und 840 px; Tastatur und Vorleser-Namen unverändert oder besser; Budgets (30 000 B je Modul, 70 000 B gesamt); alle Tore; Bildschirmfotos für den Nutzer; unabhängiges Review.
