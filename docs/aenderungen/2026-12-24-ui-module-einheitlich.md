# 2026-12-24 – UI-Module einheitlich

Branch `ui-module-einheitlich` (auf `upload-kompakt`). Anlass: „Themen in WLO“ (`ui_themenbaum`) soll aussehen
wie der Themenbaum-Entwurf, und die Widgets sprechen von edu-sharing statt von WLO. Plan:
`docs/plans/2026-12-24-ui-module-einheitlich.md`. Nur Darstellung, Bedienung und Texte; Schnittstellen,
Schlüssel und Antworten sind unverändert. Das Aussehen von Entwurf und Upload ändert sich nicht.

## UE-B: Themen aus edu-sharing (`ui_themenbaum`)

- **Name:** Marke „Aus edu-sharing“ / „From edu-sharing“, „In edu-sharing öffnen“ / „Open in edu-sharing“, „Alle
  in edu-sharing ansehen“ / „See all in edu-sharing“.
- **Wie der Entwurf:** Linien und Pfeile aus demselben Baustein (`_baum/`), Titel und Zahl in einer Spalte neben
  dem Pfeil. Unter dem Kopf die Zahl der Themen („14 Themen“, „Mehr als 14 Themen“).
- **Der Baum rollt in sich** (19rem, schmal 16rem, höchstens halbe Fensterhöhe). Die Aktionen zum gewählten
  Thema stehen direkt darunter, dann ein Hinweis statt zwei, zuletzt „Als Entwurf bearbeiten“ als leiser Weg.
- **Tastatur:** Der Fokus rückt nur die Zeile ins Bild; nach dem Nachladen bleibt der Chat stehen.
- **Kein „Alles aufklappen“:** Unterthemen laden erst beim Aufklappen; der Knopf löste je Thema einen
  Abruf aus und zeigte doch nie alles.

## UE-C: Abgleich (`ui_strukturabgleich`)

- **Eine Zeile je Thema:** Titel, Merkmal als Wort, Inhalte und Treffer. Heißt die Sammlung wie das Thema, ist der
  Titel der Link; sonst steht sie in einer Nebenzeile. Was die Zahlen zählen, steht einmal über dem Baum.
- **Baum wie Bestand und Entwurf:** Linien, Klappen, Pfeiltasten, „Alles aufklappen“; er rollt in sich. Ab neun
  Themen beginnt er zugeklappt, jeder Zweig nennt seine Summe („darunter 2 neu, 1 ähnlich“).
- **„Lücken“ und „Nur in edu-sharing“** sind zugeklappt, mit Zahl; die Zählregeln stehen hinter „Genauer“. Nichts
  gezählt, gesperrt und „keine Lücken“ stehen weiter offen da.
- **Name:** „edu-sharing“ auch im Titel des Moduls (Studio), in der Textfassung für ältere Widgets, in der Quittung
  an die KI und im Master-Skill (`docs/skills/vorgehen-knapp.md`).
- 60 Themen mit Abdeckung: 6497 px hoch, jetzt 563 px (Modulbreite 349 px).

**Deploy:** Image samt Widget-Bundle neu bauen. Keine Migration, kein Seeds-Abgleich. Der Master-Skill sagt bei
Lücken jetzt „in ganz edu-sharing“: neu hochladen, wenn die Antworten dazu passen sollen.
