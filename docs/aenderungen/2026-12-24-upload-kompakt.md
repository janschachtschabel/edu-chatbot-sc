# 2026-12-24 – Upload-Modul kompakt: Baum zuerst, eine Frage, ein Blick

Branch `upload-kompakt`. Anlass: das Datei- und Ordner-Uploadfeld im Widget (`ui_upload`) sollte wie der
Themenbaum-Entwurf kompakt und gut bedienbar werden. In der Seitenleiste (~460 px, das Modul ist dort
rund 350 px breit) stand dieselbe Erklärung dreimal da, und vom Baum waren kaum Dateien zu sehen. Nur
Darstellung und Bedienung; Antwortform, Rollenwerte, Abläufe und Backend sind unverändert.

**Was neu ist**

- **Leer:** die Ablagefläche trägt „Ordner wählen“ und „Dateien wählen“; „noch nichts hochgeladen“ steht
  nur noch einmal.
- **Kopf:** die Zahlen mit „Andere Auswahl“ daneben (bisher unten bei den Knöpfen); lose Dateien ohne
  künstlichen Ordner und ohne „0 Ordner“.
- **Baum:** bis 8 Zeilen ganz offen; ab `min(20rem, 50vh)` (schmal 16rem) rollt er in sich, Frage und
  Knöpfe bleiben nah. Baumlinien wie im Strukturentwurf (gemeinsamer Baustein `_baum/_linien.scss`). Je
  Ordner ein Kästchen „verwenden“ (an/teils/aus) statt „Alle nicht verwenden“; wieder angehakt bekommt jede
  Datei ihre letzte Rolle zurück (höchstens fünf Gliederungen, der Rest wird Material); je Datei ein Merkmal
  („nur der Name“, „nicht in WLO“, „leer“, „zu groß“); das Rollenfeld ist so breit wie sein Wert, schmal
  steht es unter dem Namen.
- **Frage nach dem Ort:** zwei Karten mit Radioknopf und einer kurzen Zeile (ab 560 px nebeneinander).
- **Kurze Sätze:** die langen Erklärzeilen (am 20.11. im Wortlaut freigegeben) und die Rollen-Legende
  sind nicht mehr ohne Klick zu sehen: sie stehen jetzt hinter **„Genauer“** bzw. **„Erklären“**, im
  Wortlaut unverändert (Ausnahme: in den WLO-Datenschutzsätzen ist „„Weiter zur Vorschau“ zeigt zuerst, was
  abgelegt wird“ in den kurzen Satz gewandert, sie beginnen jetzt mit „Erst „In WLO ablegen …“ legt …“).
  Ohne Klick bleiben die Kartenzeilen, Sperrgründe, Häkchen mit Hinweis, Warnungen und je Ort ein kurzer
  Datenschutz-Satz.
- **Neuer kurzer Datenschutz-Satz ab dem Senden** (`bleibtWlo`): „Ordner- und Dateinamen gehen an den
  Chat. Abgelegte Dateien bleiben in WLO, bis du sie löschst. Metadaten erzeugt WLO erst im nächsten
  Schritt.“ bzw. „…; Metadaten erzeugt WLO dabei nicht.“ Englisch: „Folder and file names go to the chat.
  Stored files stay in WLO until you delete them. WLO creates metadata only in the next step.“ bzw. „…; WLO
  does not create metadata.“ Liegt am Ende keine Datei in WLO, steht nur der Satz zu den Namen; ist das
  unklar (keine Antwort, kein Netz, allgemeiner Fehler), dazu der Verbleib ohne einen Satz zu Metadaten.
- **Läufe und Vorschau:** Baum und Rollen liegen zugeklappt in „Ausgewählte Dateien und Rollen“. In der
  Vorschau steht der volle Datenschutz-Satz **über** dem Knopf, der ablegt (vorher darunter), die Liste
  zeigt die Größe statt „wartet“. Was WLO nicht annimmt (Art, Größe), steht in der Vorschau über dem Knopf
  und beim Ablegen.
- **Bedienung:** beim Ändern einer Rolle im gerollten Baum bleibt der Chat stehen; scheitert die
  Vorbereitung vor dem Ablegen, steht die Fehlerzeile im Bild; von rechts nach links
  steht die Größe hinter dem Dateinamen; das Ordner-Kästchen ist auch schmal 24 × 24 px groß; die Ansage
  für Vorleser nennt die Rollen mit.

**Tests:** Unit (`ui-upload-kompakt.element.spec.ts`, `upload-merkmale.spec.ts`, angepasste Specs) und neu
`e2e/upload-ansicht.spec.ts`: Höhen je Zustand bei 320, 460 und 1100 px sowie 640 × 400 (Zielhöhen aus
dem Plan plus 20 %, weil die CI andere Schriften setzt), kein seitlicher Überlauf, Zielgrößen, Baumlinien
ltr/rtl, Kontrast hell/dunkel, erzwungene Farben, Beschreibung des Rollenfelds bei zugeklappter Legende,
Durchlauf nur mit der Tastatur, fester Rollstand beim Ändern einer Rolle,
Fehlerzeile im Bild.

**Deploy:** nur Widget-Bundle bzw. Image neu bauen; keine Migration, keine Seeds. Modul `ui-upload`
27,7 kB gzip (vorher 25,2 kB, Grenze 30 kB), alle Module zusammen 65,2 kB (Grenze 70 kB).

**Offen:** Für „Nur hier im Chat lesen“ sagt der volle Satz unter „Genauer“ vieles noch einmal, was der
kurze Satz schon nennt; sein Wortlaut ist freigegeben und blieb darum.
