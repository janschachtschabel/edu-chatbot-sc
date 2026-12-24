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
- **Nach dem Review:** Der Kopf zählt „nicht gefunden“ eigens statt als „neu“, ebenso die Textfassung und die Quittung an
  die KI. Sind nicht alle Knoten gezählt, steht das am zugeklappten Abschnitt („Lücken (2) · 7 von 8 Knoten
  gezählt“). Die Summe eines Zweigs nennt seine Lücken („darunter alle vorhanden, 2 Lücken“). Leere Einträge in den
  Daten fallen weg, statt das Modul zu leeren.
- **Links im Text sind in jeder Schrift mindestens 24 px hoch**, auch im Bestand („Alle in edu-sharing ansehen“): Die
  Trefferfläche rechnet mit der Schriftgröße statt mit festem Polster (Arial vorher 22 bis 23 px, jetzt mindestens 25 px).
  Die Zeilen bleiben gleich hoch.
- 60 Themen mit Abdeckung: 6497 px hoch, jetzt 563 px (Modulbreite 349 px).

## UE-D: Kleine Fehler, Name in den übrigen Modulen

- **Rückfrage (`ui_entscheidung`):** Beantwortet oder veraltet bleiben Frage und eine Zeile („Deine Antwort: …“,
  „Diese Frage ist nicht mehr offen.“), auch nach dem Neuladen. Acht Stufen mit Freitext: 404 px, jetzt 99 px
  (Modulbreite 349 px). Kam die Antwort nicht an, steht das Formular mit Wahl und Text wieder da. „Mehrere
  Antworten möglich.“ entfällt nur, wenn die Frage selbst dazu auffordert („Wähle eine oder mehrere …“, „(Mehrfachauswahl
  möglich)“); bei „Unterrichtest du eine oder mehrere Klassen?“ bleibt der Hinweis stehen.
- **Freigabe-Box:** Ein Pfeil an „Liste zeigen“ und „Alle zeigen“ zeigt, ob sie offen sind.
- **Inhaltsrahmen:** Ein langer Titel bricht um statt gekappt zu werden; Drucken und Herunterladen bleiben oben.
- **Ziele von mindestens 24 px (WCAG 2.5.8):** Linkzeilen in Trefferboxen, Webseiten-Box und Schwimmlinien; im
  Entwurf „Hinweise zur Struktur“ und die Inhalte am Punkt (Aussehen gleich).
- **Kacheln** sind bei 320 px Fensterbreite nicht mehr abgeschnitten.
- **Name:** „Entwurf (aus edu-sharing)“, „… werden in edu-sharing erschlossen“, „Dieser Auftrag schreibt in
  edu-sharing: …“; beim Fortschritt nur noch „solange du angemeldet bist“. Das Backend sagt dasselbe in Titel und
  Textfassung der Freigabe-Box, in der Textfassung des Entwurfs und im Ersatztitel („Gliederung aus edu-sharing“).
  Ein Wächter prüft die Quellen aller Module (`frontend/scripts/ui-texte.test.mjs`, in CI), auch `content` in SCSS und
  „WirLernenOnline“/„Wissenlebtonline“ in jeder Schreibweise.

## Nach dem zweiten Review

- **Abgleich:** Die Nebenzeile („in edu-sharing: …“) hat 4 px Abstand nach oben, damit die Trefferfläche ihres Links nicht
  in den Titel darüber ragt (vorher 5 bis 6 px, jetzt höchstens 2 px im Leerraum der Zeile). Bei einem einzigen offenen
  Knoten sagt die Quittung an die KI „Der eine nicht gefundene Knoten kann …“.
- **Englisch in der Freigabe-Box:** “enriched”, “enrichment” statt “indexed”, “indexing”, wie im Upload.
- **E2E in der Linux-CI:** Die Tests zum Themenbaum maßen direkt nach dem Klick, bevor Angular die Unterthemen gezeichnet
  hatte (14 statt 20 Zeilen); sie warten jetzt auf den Zustand, ebenso die zum Abgleich. Die beantwortete Rückfrage wird
  nicht mehr an festen Pixeln gemessen, sondern an Frage + Antwort + Abständen und am offenen Formular davor.

## UE-E: Befunde des Gesamt-Reviews (Code und Vertrag)

- **Freigabe-Box nach einem Sendefehler:** Scheiterte das Senden von „Freigeben“ oder „Abbrechen“, blieb die Box ohne
  Knöpfe stehen. Jetzt öffnet genau diese Box wieder; andere offene Fragen bleiben geschlossen. Hat der Server
  abgelehnt (4xx), heißt es „kam nicht an“. Bei Fristablauf, Abbruch, 5xx oder Netzfehler ist das unklar, und der Satz
  sagt es. Dieselbe Freigabe wird höchstens einmal eingelöst; was ein zweiter Klick sagt, steht unter „Nach der
  Gegenprüfung“.
- **Abgleich mit langen Schlüsseln:** Die Kennung eines Knotens wurde auf 40 Zeichen gekürzt, erlaubt sind 64. Betroffene
  Knoten galten als „nicht gezählt“. Eine Grenze für beide (`KENNUNG_ZEICHEN`); alte Blöcke bleiben gültig.
- **Veralteter Entwurf:** Wird ein bearbeiteter Entwurf geschlossen, etwa durch „Inhalte anzeigen“ an einer Karte, bleibt
  der bearbeitete Stand stehen, nur lesend und herunterladbar. Er geht nicht mit; nach dem Neuladen gilt wieder der
  ursprüngliche Entwurf.
- **Halbe Emoji:** Entwurf und Rückfrage kürzen Text nach Codepunkten (`_vertrag/kuerzen.ts`, auch der Upload). Das Backend
  ersetzt einzelne Surrogate in `ui_antwort.daten` durch U+FFFD, sonst ließ sich der Zug nicht speichern.
- **Themenbaum:** Steht dieselbe Sammlung zweimal im Baum, bleibt die Auswahl nach dem Nachladen an ihrer Stelle.
- **Budgets:** `docs/ui-module.md` nennt die geltenden Grenzen (800 kB roh, 235 kB gzip). Die Warnung beim Bauen kommt erst
  ab 780 kB statt 670 kB; die Grenze selbst bleibt.

### Befunde des Bedienungs-Reviews

- **Vorlesen:** Beim Bedienen las ein Vorleser das neu gezeichnete Modul ganz vor (ein Kästchen im Upload: 101 Wörter, ein
  verschobener Knoten im Entwurf: 451). Jetzt kommt über den Verlauf nichts mehr, nur der Satz der Statuszeile. Die erste
  Anzeige und ein neuer Status werden weiter angesagt (e2e `module-ansage.spec.ts` zählt die Wörter je Handlung).
- **Fortschrittsbalken:** Im dunklen Schema und in erzwungenen Farben war der Stand nicht zu erkennen (Kontrast 1,0). Er
  ist jetzt selbst gezeichnet: 7,2 hell, 4,2 dunkel, über 14 in erzwungenen Farben. Texte ändern sich nur, wenn sich etwas ändert.
- **Tastatur und Fokus:** Nach dem letzten „Weitere zeigen“ steht der Fokus auf dem ersten neuen Eintrag. Alt+Pfeil und
  Strg/Cmd+Pos1/Ende gehören in den Bäumen wieder dem Browser. Linkzeilen und Augen-Knopf haben einen sichtbaren Fokusring.
- **Einheitlich:** Kasten, Titel, Knöpfe und Fokusring kommen aus `_baum/_bausteine.scss` (Maß: der Entwurf), auch
  Trefferkästen und Suchkarte haben dieses Maß. Jeder Titel ist eine `h3`. Eine Form für Abschnitte (Dreieck davor), eine für
  Zusatztext („Genauer ›“).
- **Platz:** Bäume rollen ab 60 % der Höhe des Verlaufs statt nach der Fensterhöhe. Der Kopf bricht auch bei großer Schrift
  um. In Firefox drückt die Rollen-Auswahl den Dateinamen nicht mehr zusammen.
- **Linkbox:** Links ohne Titel heißen nach ihrer Seite; ab neun Links steht der Rest hinter „Alle zeigen (n)“.
- **Texte:** „Inhalt“ statt „Material“ für das, was in edu-sharing liegt (auch in der Freigabe und ihrem Chat-Satz), „nicht
  verwendet“ statt „ignoriert“, „Weniger zeigen“ und „Liste ausblenden“ an offenen Listen. Die Rolle „Material“ im Upload bleibt.
- **Fehlerfälle:** Ein nicht lesbarer Entwurf zeigt nur den Satz dazu. „Wird geladen …“ und die Textfassung nach einem
  Ladefehler stehen im selben Kasten wie das Modul.

### Nach der Gegenprüfung

- **Zweiter Klick auf die Freigabe-Box:** War die Freigabe schon da, hieß es „geändert wurde nichts“, während die
  Erschließung lief. Jetzt sagt die Antwort je Knopf, was daraus wurde, etwa „Deine Freigabe war schon da, die Erschließung
  läuft.“ „Abbrechen“ sagt, dass es nicht wirkte, und nennt den Chip „Auftrag abbrechen“. Der Klick startet und stoppt nichts.
- **Fehler nach dem Start:** Scheiterte das Speichern, nachdem der Auftrag angelaufen war, lief er unbemerkt weiter. Jetzt
  wird er bei jedem Fehler beendet, auch wenn die Datenbank weg ist oder der Zug abbricht. Gelingt das nicht, sagt der Satz „unklar“.
- **„unklar“ bleibt:** Nach einem Fristablauf und einer Absage auf den zweiten Klick hieß es „kam nicht an“. Das Widget
  merkt sich „unklar“ je Freigabe, bis eine Antwort kommt.
- **Fehlerblase vor dem Einlösen:** Die Box blieb zu, obwohl die Freigabe offen war. Die Antwort trägt jetzt
  `freigabe_offen` (neues Feld, Vorgabe `false`), und die Knöpfe kommen wieder.
- **Vorlesen:** Schließt ein anderer Zug einen Entwurf oder Upload, wird der Satz dazu einmal angesagt.
- **Ausgeblendetes Widget:** Blendet die Gastseite das Widget aus, behalten die Bäume ihre Höhe; beim Einblenden springt nichts.
- **Texte:** Englisch „item“ statt „material“ in der Freigabe; im Studio heißt die Box „Ausgewählte Inhalte“ wie im Widget.

### Freigabe: nur noch Belegtes

- **„Nichts überschrieben“** heißt es nur, wenn für diesen Lauf an diesem Schritt nie ein Start hinausging. Vorher hing
  das an der Kennung der Vorschau, und „Vorschau erneut zeigen“ vergaß den früheren Start. Jetzt sagt „Abbrechen“ dann:
  „Diese Vorschau ist abgebrochen. Deine frühere Freigabe kann schon Inhalte überschrieben haben.“
- **Zweiter Klick:** „fertig“ nur bei bekanntem Ausgang, nicht nach einem offenen Start, einem unbekannten Job oder für
  einen Stapel. Scheitert die Abfrage, heißt es „gestartet, den Stand kann ich gerade nicht abfragen“ statt „läuft“.
- **Ohne Anmeldung:** Die Box öffnet wieder (`freigabe_offen`), und „Abbrechen“ macht sie nicht mehr unbrauchbar.
- **Doch gespeichert:** Meldet die Datenbank beim Speichern einen Fehler, obwohl es klappte, schließt der Chatbot den
  Lauf ab. Vorher startete „Stand prüfen“ den nächsten Teil eines Stapels.
- **Sätze nach einem Fehler** behaupten weder „der Start hat geklappt“ noch „abgebrochen“, wenn das nicht sicher ist.
- **Anzeigefehler im Widget:** Kam die Antwort an und scheiterte nur ihre Anzeige, bleibt die Box zu.

**Deploy:** Image samt Widget-Bundle neu bauen. Keine Migration, kein Seeds-Abgleich. Der Master-Skill sagt bei
Lücken jetzt „in ganz edu-sharing“: neu hochladen, wenn die Antworten dazu passen sollen.
