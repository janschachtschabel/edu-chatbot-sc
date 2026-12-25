# 2026-12-24 – Upload-Modul kompakt: Baum zuerst, eine Frage, ein Blick

Branch `upload-kompakt`. Anlass: das Datei- und Ordner-Uploadfeld im Widget (`ui_upload`) sollte wie der
Themenbaum-Entwurf kompakt und gut bedienbar werden. In der Seitenleiste (~460 px, das Modul ist dort
rund 350 px breit) stand dieselbe Erklärung dreimal da, und vom Baum waren kaum Dateien zu sehen. Nur
Darstellung, Bedienung und Texte; Antwortform, Rollenwerte, Weichen der Abläufe und die Schnittstellen
sind unverändert.

**Was neu ist**

- **Leer:** die Ablagefläche trägt „Ordner wählen“ und „Dateien wählen“; „noch nichts hochgeladen“ steht
  nur noch einmal.
- **Kopf:** die Zahlen mit „Andere Auswahl“ daneben (bisher unten bei den Knöpfen); lose Dateien ohne
  künstlichen Ordner und ohne „0 Ordner“.
- **Baum:** bis 8 Zeilen ganz offen; ab `min(20rem, 50vh)` (schmal 16rem) rollt er in sich, Frage und
  Knöpfe bleiben nah. Baumlinien wie im Strukturentwurf (gemeinsamer Baustein `_baum/_linien.scss`). Je
  Ordner ein Kästchen „verwenden“ (an/teils/aus) statt „Alle nicht verwenden“; wieder angehakt bekommt jede
  Datei ihre letzte Rolle zurück (höchstens fünf Gliederungen, der Rest wird Material); je Datei ein Merkmal
  („nur der Name“, „nicht in edu-sharing“, „leer“, „zu groß“); das Rollenfeld ist so breit wie sein Wert, schmal
  steht es unter dem Namen.
- **Frage nach dem Ort:** zwei Karten mit Radioknopf und einer kurzen Zeile (ab 560 px nebeneinander).
- **Texte (Plan UE-A):** sichtbar heißt das Repository jetzt **edu-sharing** statt WLO; geht es nur um
  die Anmeldung, steht kein Name („geht nur mit Anmeldung“). Neue Beschriftungen, deutsch und englisch:
  Orte „Nur lesen“ / „Read only“ und „Lesen und erschließen“ / „Read and enrich“ (ohne Metadaten „In
  edu-sharing ablegen“ / „Store in edu-sharing“), Häkchen „Metadaten erzeugen“ / „Create metadata“, Knöpfe
  „Dateien lesen“, „Zur Vorschau“, „Nur Namen lesen“ und als Zustimmung „In edu-sharing ablegen und
  erschließen“ / „Store in edu-sharing and enrich“ bzw. „In edu-sharing ablegen“. Ablauf-Texte
  (`themenbaum.yaml`), Bot-Sätze, Studio-Hinweise und Doku zitieren die neuen Namen. Schlüssel, Marken und
  Antworten (`wlo`, `chat`, `nicht_in_wlo`) bleiben.
- **Vor dem Klick bleibt alles Nötige stehen (UE-3):** der eigene Bereich in edu-sharing und „bis du sie
  löschst“, dass eine KI den Text liest und Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu setzt; beim
  Lesen im Chat: Ordner- und Dateinamen und Text an Chat und KI-Modell, die Frist, der bleibende Entwurf.
- **Was der Chat danach liest (Review):** Geht eine Datei mit Rolle „Gliederung“ oder „Gliederung und Material“ nach
  edu-sharing, liest der Chat ihren Volltext für einen Entwurf mit seinem KI-Modell – auch ohne Häkchen; mit Häkchen
  liest er auch die neuen Metadaten. Das steht jetzt vor „Zur Vorschau“, in der Vorschau über dem Knopf und ab dem
  Senden: „Für einen Entwurf liest das Chat-Modell danach auch die Metadaten und den Text der Gliederung.“ /
  “For a draft, the chat model then also reads the metadata and the text of the outline.” (nur der Teil, der
  zutrifft). Am Ende steht er auch, solange „Nicht übertragene noch einmal senden“ eine Gliederung nachsenden kann. Abgewählt sagt das Häkchen „Ohne Häkchen entstehen keine Metadaten.“ / “Without the tick, no metadata is
  created.” statt „nur abgelegt“.
- **Frist beim Lesen im Chat (Review):** „{h} Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird
  gelöscht“ / “{h} hours after last use the text is no longer available and will be deleted” statt „spätestens …
  gelöscht“: gelöscht wird erst beim nächsten Aufbewahrungslauf (alle 6 Stunden). Unter „Genauer“ steht dieselbe
  Aussage statt „vergisst ihn spätestens …“ / “forgets it at the latest …”.
- **Namen und KI-Modell (Review):** Ordner- und Dateinamen liest auch das KI-Modell. Alle Sätze sagen darum „Ordner- und
  Dateinamen gehen an den Chat und sein KI-Modell“ / “Folder and file names go to the chat and its AI model”.
- **Ablauf „Themenbaum erstellen“:** beim Warten „Die abgelegten Dateien werden erschlossen – …“ / “The stored files are
  being enriched – …” statt „WLO erschließt …“.
- **Kurze Sätze:** die langen Erklärzeilen und die Rollen-Legende sind nicht mehr ohne Klick zu sehen: sie
  stehen jetzt hinter **„Genauer“** bzw. **„Erklären“**.
  Ohne Klick bleiben die Kartenzeilen, Sperrgründe, Häkchen mit Hinweis, Warnungen und je Ort ein kurzer
  Datenschutz-Satz.
- **Neuer kurzer Datenschutz-Satz ab dem Senden** (`bleibtWlo`): „Ordner- und Dateinamen gehen an den
  Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst. Metadaten entstehen erst im nächsten
  Schritt.“ bzw. „…; Metadaten entstehen dabei nicht.“ Englisch: „Folder and file names go to the chat and its AI model.
  Stored files stay in edu-sharing until you delete them. Metadata is created only in the next step.“ bzw.
  „…; no metadata is created.“ Liegt am Ende keine Datei in edu-sharing, steht nur der Satz zu den Namen; ist das
  unklar (keine Antwort, kein Netz, allgemeiner Fehler), dazu der Verbleib ohne einen Satz zu Metadaten.
- **Läufe und Vorschau:** Baum und Rollen liegen zugeklappt in „Ausgewählte Dateien und Rollen“. In der
  Vorschau steht der volle Datenschutz-Satz **über** dem Knopf, der ablegt (vorher darunter), die Liste
  zeigt die Größe statt „wartet“. Was edu-sharing nicht annimmt (Art, Größe), steht in der Vorschau über dem Knopf
  und beim Ablegen.
- **Bedienung:** beim Ändern einer Rolle im gerollten Baum bleibt der Chat stehen; scheitert die
  Vorbereitung vor dem Ablegen, steht die Fehlerzeile im Bild; von rechts nach links
  steht die Größe hinter dem Dateinamen; das Ordner-Kästchen ist auch schmal 24 × 24 px groß; die Ansage
  für Vorleser nennt die Rollen mit.

**Tests:** Wächter in `upload-texte.spec.ts` (kein „WLO“ in sichtbaren Texten, Pflichtangaben vor dem Klick,
Sätze zitieren die Knöpfe wörtlich; de/en); Unit (`ui-upload-kompakt.element.spec.ts`, `upload-merkmale.spec.ts`, angepasste Specs) und neu
`e2e/upload-ansicht.spec.ts`: Höhen je Zustand bei 320, 460 und 1100 px sowie 640 × 400 (Zielhöhen aus
dem Plan plus 20 %, weil die CI andere Schriften setzt), kein seitlicher Überlauf, Zielgrößen, Baumlinien
ltr/rtl, Kontrast hell/dunkel, erzwungene Farben, Beschreibung des Rollenfelds bei zugeklappter Legende,
Durchlauf nur mit der Tastatur, fester Rollstand beim Ändern einer Rolle,
Fehlerzeile im Bild.

**Deploy:** Image (samt Widget-Bundle) neu bauen, danach **Seeds-Werksabgleich**: die Texte des Ablaufs
„Themenbaum erstellen“ nennen die neuen Knöpfe, ohne Abgleich zitieren sie die alten. Keine Migration.
Modul `ui-upload` 28,1 kB gzip (vorher 25,2 kB, Grenze 30 kB), alle Module zusammen 65,6 kB (Grenze 70 kB).

**Offen:** Für „Nur lesen“ sagt der volle Satz unter „Genauer“ vieles noch einmal, was der kurze Satz
schon nennt. Die übrigen UI-Module folgen mit UE-B bis UE-D (`docs/plans/2026-12-24-ui-module-einheitlich.md`).
