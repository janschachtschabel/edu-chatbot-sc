# Abläufe bauen — Handbuch für die Redaktion

Ein **Ablauf** führt die Person Schritt für Schritt durch eine Aufgabe, etwa vom Ordner zum
Themenbaum oder durch die Webseite. Er wird im Studio unter **Abläufe** gebaut, geprüft und
getestet. Jeder Ablauf ist ein eigenes Dokument (`06-ablaeufe/<kennung>`).

Dieses Handbuch gehört zum Plan `plans/2026-11-09-ablaeufe-im-studio.md`. Es erklärt die Bausteine,
drei Beispiele aus dem Werkszustand (alle ausgeschaltet, bis die Redaktion sie einschaltet) sowie
Testen und Ausprobieren.

## Bausteine

**Schritte** laufen in der Reihenfolge der Liste. Ein Schritt springt woandershin, wenn er es sagt
(`weiter`, `bei_fehler`, das Ziel einer Schnellantwort).

| Typ | Was er tut |
|---|---|
| `nachricht` | Ein Text, auf Wunsch mit Schnellantworten (`optionen`) oder Freitext (`freitext`). |
| `modul` | Ein UI-Modul im Chat, etwa `ui_upload` oder `ui_strukturentwurf`; der Lauf wartet auf die Antwort darin. Auch hier gehen `optionen` und `freitext`. |
| `werkzeug` | Ein Dienst ohne Sprachmodell oder ein lesendes WLO-Werkzeug; das Ergebnis wird ein Teil (`schreibt`). Ein schreibendes WLO-Werkzeug nur mit `freigabe`: Der Schritt legt die Änderung vor, und die Person gibt sie frei. |
| `verzweigung` | Regeln unter `weiter`: `wenn_teil` (ein Teil ist da), `wenn_gewaehlt` (eine Wahl), `wenn_wert` (eine Stelle eines Teils vergleichen: gleich, enthält, vorhanden, leer, größer, kleiner; der Wert darf selbst eine Stelle sein, `"{teil.struktur.block_id}"` — fehlt sie, greift die Regel nicht) und `wenn_seite` (Führungen). Die erste passende gilt, `sonst` am Ende. |
| `agent` | Ein Abschnitt, in dem die KI mit genau den genannten Werkzeugen arbeitet (`agent.werkzeuge`, höchstens `agent.zuege` Züge). |
| `auftrag` | Ein Kestra-Flow hinter der b-api, etwa für lange Umwandlungen. Schreibt der Flow ins Repositorium (`repo_schreibt`), startet ihn der WLO-MCP mit der Anmeldung der Person; `warten` legt fest, ob die Eingabe solange gesperrt ist (Kapitel „Aufträge, die schreiben“). |
| `seite` | Führt auf eine Seite der Webseite (Kapitel Führungen). |
| `ende` | Schlusssatz; der Lauf ist fertig. |

**Teile** sind die Daten eines Laufs. Ein Schritt liest sie mit `{$teil: <name>}` und schreibt sie
mit `schreibt: <name>`. In Texten setzt `{teil.<name>.<pfad>}` einen Wert ein, `{start.<feld>}` ein
Feld der Startdaten. Die Sicht **Daten** im Studio zeigt, welcher Schritt welchen Teil schreibt
und liest.

**Daten eines Modul-Schritts** (`daten`): Unter der Tabelle „Daten des Moduls“ zeigt das Studio seit
Plan 2026-11-20 (P6) die Parameter des gewählten Moduls aus seinem Manifest (`dienst.parameter`) —
Name, Beschreibung, erlaubte Werte (auch je Eintrag einer Liste), Typ, Vorgabe und ob Pflicht. Die
Liste ist nur zum Nachlesen; eingetragen wird in der Tabelle. Quelle ist `GET /api/config/ui-module`
(einmal je Sitzung geladen; scheitert der Abruf, fehlt nur die Hilfe). Für `ui_upload` sind das etwa
`zweck`, `hinweis`, `orte`, `vorauswahl`, `rolle_vorgabe` und `erschliessen` (Bedeutung:
`docs/ui-module.md`, „Ort, Rollen und Erschließung“). **Prüfen** meldet unbekannte Namen
(`modul_feld`) und seit P6 auch Werte, die nicht zum Schema des Parameters passen
(`dienst_daten_wert`: erlaubte Werte, Typ, Länge, mit dem Erwarteten im Text). Ein Wert mit
`$teil`-Verweis bleibt ungeprüft — er steht erst im Lauf fest.

**Auslöser** sagen, wie ein Ablauf startet: `knopf` (Direktaktion), `text` (eine Wendung in der
Nachricht), `agent` (die KI schlägt ihn vor), `modul` (die Antwort eines Moduls), `extern` (die
Gastseite, mit Startdaten) und `seite` (Angebot unter der Begrüßung).

Bei `agent` legt `modus` fest, wie der Ablauf startet:
- `vorschlagen` (Vorgabe): Unter der Antwort erscheint ein Knopf, und die Person startet.
- `direkt`: Der Ablauf startet nach der Antwort von selbst. Das Widget drückt denselben Knopf, deshalb
  laufen Prüfung, Bremse („läuft schon“) und die Herkunft `ki` der Angaben wie bei einem Klick.
- `direkt` gilt nur für Abläufe, die nichts schreiben (kein schreibendes Werkzeug, kein Auftrag, kein
  Upload). Sonst bleibt es ein Vorschlag, und „Ablauf prüfen“ meldet es. Seit Plan 2026-11-16 (TG-6)
  zählt ein Auftrag nicht, vor dem auf jedem Weg direkt eine echte Rückfrage steht: eine Wahl mit
  mindestens einer Option, die nicht zum Auftrag führt, und ohne Freitext dorthin (wie „Ja,
  Metadaten erzeugen“ / „Nein, so lassen“), oder eine Freigabe. Geschrieben wird erst nach dem Klick
  der Person. Seit Plan 2026-11-20 (Upload-Ort, P3) zählt auch ein Auftrag mit `zustimmung: upload`,
  den die Prüfung für passend hält, als gefragt: Ohne Box startet er nur nach dem Upload-Klick in
  genau diesem Lauf; ein Direktstart ab dem Auftrag hat keinen Upload-Block und bekommt die Box
  (Kapitel „Aufträge, die schreiben“).
- Die KI bietet nur **eingeschaltete** Abläufe an. Einen ausgeschalteten Ablauf mit `direkt` kann man
  in der Studio-Vorschau also nicht über die KI ausprobieren, nur über „Ablauf ausprobieren“.

## Grundmuster: Modul erfasst → Dienst rechnet → Modul zeigt

Das Grundmuster aller Abläufe, mit einem eigenen Ausweg für den Fehlerweg (so beginnen
`sammlung_pruefen` unten und der Ordner-Weg von „Themenbaum erstellen“):

1. Ein `modul`-Schritt `ui_upload` (Zweck `sammlungsstruktur` oder `bereitstellen`): Die Person
   wählt einen Ordner. Die Ordnerstruktur wird der Teil `structure`.
2. Ein `werkzeug`-Schritt `strukturentwurf_aus_ordnern`: Ein Dienst ohne Sprachmodell macht daraus
   einen Themenbaum-Entwurf, Teil `draft`. Ohne Unterordner geht es über `bei_fehler` zu einer
   Nachricht mit Ausweg („Nochmal wählen“ / „Frei weiter“).
3. Ein `modul`-Schritt `ui_strukturentwurf` mit `daten: {$teil: draft}`: Die Person sieht und
   bearbeitet den Entwurf.
4. `ende`.

Bis Plan 2026-11-20 (G1) lag dieses Muster als eigener Werks-Ablauf `06-ablaeufe/sammlungsstruktur`
(„Themenbaum · aus Ordnern“) vor; heute deckt es „Themenbaum erstellen“ ab.

## Beispiel: Sammlung prüfen

`06-ablaeufe/sammlung_pruefen` gleicht einen Entwurf aus den Ordnern der Person mit WLO ab. Er
schreibt nichts in WLO.

1. `erfassen` und `entwurf` wie oben.
2. `luecken` (`werkzeug abdeckung_zaehlen`): zählt je Punkt des Entwurfs die WLO-Inhalte, Teil
   `abdeckung` (`gezaehlt`, `luecken`).
3. `gezaehlt` (`verzweigung` mit `wenn_wert`): Ist `teil.abdeckung.gezaehlt` größer 0, geht es zu
   `zeigen`, sonst zu `ohne_zahlen`. **Wichtig:** Der Dienst liefert auch bei einem Ausfall (WLO
   nicht erreichbar) ein Ergebnis, dann mit `gezaehlt: 0`. `bei_fehler` greift nur, wenn das
   Werkzeug gar nichts liefert (etwa gesperrt). Darum prüft der Ablauf den Wert.
4. `zeigen` (`modul ui_strukturentwurf`): Der Text nennt die Lücken mit Platzhaltern —
   „Bei {teil.abdeckung.luecken} von {teil.abdeckung.gezaehlt} Punkten …“.
5. `weiter_zum_abgleich` (`verzweigung` nur mit `sonst`): springt über `ohne_zahlen` hinweg. So
   bleibt der Fehlerweg in der Liste, ohne dass der normale Weg hineinläuft.
6. `abgleich` (`agent` mit `werkzeuge: [search_wlo_all, ui_strukturabgleich]`): Die KI fragt
   nach der Sammlung. Nennt die Person einen Namen, sucht sie die Sammlung und nimmt ihre Kennung;
   dann zeigt sie den Abgleich im Modul. Den Abgleich kann kein Werkzeug-Schritt liefern; er
   braucht die Sammlung, die erst im Gespräch feststeht. Ein KI-Schritt bekommt nur lesende
   WLO-Werkzeuge und UI-Module mit Agent-Freigabe.
7. `ende`.

Fünf Testfälle decken ab:
- den Weg mit Zahlen;
- den Weg ohne Unterordner;
- eine Zählung ohne Ergebnis (`gezaehlt: 0`, so sieht ein Ausfall aus);
- ein gesperrtes Werkzeug (`null`);
- den ganzen Weg bis zum Ende.

Der Entwurf entsteht in den Tests echt aus der Ordnerstruktur; nur die Zählung ist
nachgestellt. **Regel für eigene Testfälle:** Stelle ein Werkzeug so nach, wie es im Betrieb
antwortet, sonst prüft der Test einen Weg, den es nicht gibt.

## Abläufe zuerst, Startknopf, Vorgaben, Ausstieg (Plan 2026-11-11)

- **Abläufe zuerst:** Jedes Ablauf-Werkzeug sagt der KI, dass es einzelnen Modulen und Werkzeugen
  vorgeht, wenn es passt. Im Angebot stehen die Abläufe vor den Modulen. Der Master-Skill sagt
  dasselbe.
- **Wendungen:** Die längste passende Wendung gewinnt, bei gleicher Länge die kleinste Kennung.
  Eine Wendung ist eine zusammenhängende Teilzeichenkette, ohne reguläre Ausdrücke.
- **Startknopf** (`agent.startknopf`): eine Schnellantwort beim Eintritt in den KI-Schritt, und
  nach einem zu frühen „Weiter“. Ihr Text geht als Nachricht an die KI, die dann loslegt. Kein
  `|`, nicht mit `__` am Anfang, höchstens 60 Zeichen.
- **Vorgaben** (`agent.vorgaben`): Wissen der Redaktion für die Module des KI-Schritts, je
  Sprache bis 2000 Zeichen. `ui_strukturentwurf` setzt es in den Systemteil seines Generators.
- **Feste Argumente** (`agent.feste_argumente`, Plan 2026-11-19, A2): je Werkzeug ein Objekt, etwa
  `{ui_strukturentwurf: {aus_dokument: true}}`. Der Server setzt sie in jeden Aufruf des Werkzeugs
  in diesem Schritt — anders als `vorbelegen` geht hier der Ablauf **vor** der KI. Nur für UI-Module
  mit Dienst; sie gelten für **neue** Entwürfe, nicht mit `vorlage: true` (Vertiefen, erneut
  Zeigen). Die Prüfung meldet Werkzeuge außerhalb des Schritts, Werkzeuge ohne Dienst, unbekannte
  Argumente, falsche Werte, `aus_dokument` zusammen mit `aus_inhalten` sowie `vorlage`,
  `vertiefen`, `erneut_zeigen` als feste Argumente.
- **Ausstieg** (`ausstieg` am `ende`, ebenso „Abbrechen“ in der Leiste):
  - Die Person arbeitet ohne den Ablauf weiter.
  - Drei Züge mit der KI lang startet derselbe Ablauf nicht wieder von selbst, weder per Wendung
    noch per Modul-Antwort noch als Werkzeug der KI. Direktaktionen, Ablauf-Schritte und
    Kontext-Pings zählen nicht.
  - Ausnahme: ein Ablauf, den die Begrüßung als Start-Chip anbietet (siehe „Start-Chips“ unten)
    und der einen Knopf-Auslöser hat. Seine getippte Wendung („starte die Tour“) startet ihn auch
    direkt nach dem Ausstieg — ausdrücklich wie ein Druck auf den Chip. Modul-Antwort und Werkzeug
    der KI bleiben gesperrt, ebenso die Wendungen jedes anderen Ablaufs.
  - Die Antwort bietet „Doch mit Ablauf“ (Knopf). Er startet den Ablauf von vorn, beim
    Dokument-Ablauf also mit dem Upload; das Dokument wird noch einmal gewählt.
- **Vorgaben** gehen an den Generator des Moduls. Sie gelten vor seinen allgemeinen Regeln, nicht
  vor dem Antwortformat. Er sieht nur, was die KI übergibt, Anweisungen an die KI gehören in den
  Hinweis.
- **Muster-Maschine:** Am KI-Schritt bietet sie die UI-Module des Schritts an, auch wenn das
  Muster sie nicht nennt.
- **„Weiter im Ablauf“** (Durchtest TG-7, M1a) ist ein Steuerchip des Ablaufs: Er steht unter jeder
  Antwort eines wartenden KI-Schritts, auch wenn das Muster keine Schnellantworten zeigt (Agent:
  `mode=none`) und neben Chips des Gastgebers. Die Knöpfe einer Frage und „Stand prüfen“ bleiben an
  diese Grenzen gebunden.
- **Übernehmen setzt fort** (M1b): Übernimmt die Person mit einem Modul des Schritts genau dessen
  `ausgabe` (`uebernommen: true`, etwa „Übernehmen“ im `ui_strukturentwurf` bei `ausgabe: draft`),
  geht der Lauf ohne weiteren KI-Zug zum nächsten Schritt (`ki_schritt.uebernimmt`,
  `zug.nach_uebernahme`). Nur mitgeschickt (ohne Übernehmen) bleibt es ein gewöhnlicher Zug.
- **`dokument_lesen`** (M2): Hat die Person im Chat ein Dokument lesen lassen (seit Paket U: „Hier im
  Chat“ hochgeladen, Strukturdokumente und Inhalte), liest die KI es selbst
  — Gliederung, dann Abschnitte, höchstens 6000 Zeichen je Aufruf, nach der Moderation, gerahmt.
  Im freien Chat und am KI-Schritt (virtuell, wie `wissen_suchen`); nur die Dokumente der Sitzung
  bzw. Person. Nur in der Agent-Schleife; im Muster-Weg sagt der Rahmen, dass sie es dort nicht kann.

**KI-Schritt und „Weiter im Ablauf“ (für Autorinnen, Stand 22.11.):** Ein KI-Schritt mit
`agent.ausgabe` gilt als gescheitert (→ `bei_fehler`), wenn in ihm weder ein Entwurf entstand noch
einer übernommen wurde: Eine Übernahme durch die Person ist nie ein Scheitern; ein Schritt mit
fester `vorlage` (`agent.feste_argumente`) hat mit seiner Vorlage ein Ergebnis, auch wenn nichts zu
vertiefen war; sonst zählt, ob der Teil `ausgabe` seit dem Eintritt fehlt oder unverändert ist
(ein KI-Entwurf wird erst mit der Übernahme zum Teil). Ohne `bei_fehler` geht „Weiter“ wie bisher
weiter, sobald der Teil da ist — auch wenn ihn ein Schritt davor schrieb.

## Beispiel: Themenbaum erstellen (Plan 2026-11-16, TG-6)

`06-ablaeufe/themenbaum` („Themenbaum erstellen“) ist **der** Themenbaum-Ablauf ab Werk. Er löst
die vier Abläufe „Themenbaum · aus …“ ab; seit Plan 2026-11-20 (G1) sind sie nicht mehr im Werk
(Beschreibung unten, für Anlagen mit einer angepassten Fassung). Er hat keine Voraussetzung: Thema, Dokument, Ordner und Dateien („Nur
lesen“ oder „Nur Namen lesen“) gehen anonym, der WLO-Weg nur angemeldet. Seit Plan
2026-11-17 (Paket U, E12) fragt er nicht mehr nach dem Weg: **Wo** verarbeitet wird, wählt die Person
im Upload-Feld („Lesen und erschließen“, „Nur lesen“, Nebenknopf „Nur
Namen lesen“). Seit Plan 2026-11-20 (Upload-Ort und Erschließung, P4) bekommt **jeder** Weg in
WLO den Flow, auch der Dokument-Weg (UO-6; die Ausnahme E3 vom 20.11. — „auf dem Dokument-Weg nur
ablegen“ — ist aufgehoben); ob erschlossen wird, entscheidet das Häkchen „Metadaten
erzeugen“ im Upload-Feld, eine Rückfrage „Metadaten erzeugen?“ gibt es nicht mehr. Die Fragen
`wlo_frage`, `schnell` und `schnell_da` sind entfallen; 50 Schritte (die Obergrenze war seit Paket H
45, seit dem 21.11. 60; Paket E brachte `ohne_dokumenttext` und `dokument_chat`, P4 tauschte `metadaten_frage` gegen
`erschliessen_weg`, Paket H brachte die vier Schritte `gliederung_*` — siehe „Eigene Gliederungsdatei
aus WLO löschen“ unten; Plan 2026-11-21 legte drei Verzweigungen zu `nach_upload` zusammen und
brachte `ordner_frage`, `ordnung_frage` und `entwurf_beides`, die Review-Runde danach `dokument_fehlt`,
`ohne_dokumenttext_ordner` und `ordner_chat`, Runde 2 `fragen_da` und
`ohne_dokumenttext_material`).

**Thema ausdrücklich und kombinierbar (Plan 2026-12-01):**

- Die Frage `grundlage` beginnt mit dem Knopf **„Ein Thema“**. Er führt zur Frage `thema`: „Zu welchem
  Thema soll der Themenbaum entstehen?“; die Antwort wird der Teil `thema`. Ein Thema gleich zu
  tippen geht weiter wie bisher. „Doch etwas mitbringen“ führt zurück zur Grundlage.
- **„Mehreres davon“** öffnet ein Upload-Feld für alles (`alles_laden`): Ordner, Gliederung und
  Dateien zusammen, die Rolle je Datei. Danach entscheidet `nach_upload` wie bei jedem Upload nach
  dem, was ankam. Das ist die Kombination der Grundlagen, ohne dass die Engine eine Mehrfachauswahl
  speichern muss.
- Vor Zweck, Stufe und Umfang (auf dem Ordner-Weg nach `ordnung_frage` bzw. `ordner_weiter`) fragt
  `thema_frage` nach einem **Thema oder Schwerpunkt**, sofern noch kein Thema und kein Umfang
  feststeht
  („Aus meinen Unterlagen ableiten“ oder Freitext → Teil `thema`). So lässt sich ein Thema mit
  Gliederung, Ordnern und Material kombinieren. Die Vorbelegung nimmt den Teil `thema` zuerst, vor
  einer getippten Grundlage, dem Dokumenttitel und dem Ordnernamen; der Generator nimmt `thema` neben
  `aus_dokument`, `aus_inhalten` und der Ordner-Vorlage.
- Eine neue Grundlage („Neue Struktur“, „Anderes wählen“, „Andere Grundlage“) verwirft das Thema;
  „Nochmal auswählen“ und „Ohne Dokument weiter“ behalten es. Eine Absage an der Themenfrage
  („Nein danke“, „Mir egal“) gilt als „ableiten“; was nur aus Absagewörtern besteht, wird nie das
  Thema (`vorbelegung.nur_absage`).
- 54 Schritte (Obergrenze 60). Die Wege prüfen die 20 Selbsttests im Seed und
  `backend/tests/test_themenbaum_thema.py`. Den Ist-Stand als Mermaid zeigt
  `docs/themenbaum-ablauf-ist-stand.md`.

Die Upload-Schritte setzen die Vorgaben des Felds (`docs/ui-module.md`, „Ort, Rollen und
Erschließung“):

| Schritt | `daten` |
|---|---|
| `dokument_laden` | `zweck: bereitstellen`, `rolle_vorgabe: gliederung`, `vorauswahl: auto`, `erschliessen: true` |
| `dokument_chat` | `zweck: bereitstellen`, `rolle_vorgabe: gliederung`, `vorauswahl: auto`, `orte: [chat]` (kein Häkchen) |
| `ordner_laden`, `dateien_laden` | `zweck: bereitstellen`, `rolle_vorgabe: material`, `vorauswahl: auto`, `erschliessen: true` |
| `alles_laden` (Plan 2026-12-01) | `zweck: bereitstellen`, `rolle_vorgabe: auto`, `vorauswahl: auto`, `erschliessen: true` |
| `ordner_chat` | `zweck: bereitstellen`, `rolle_vorgabe: auto`, `vorauswahl: auto`, `orte: [chat]` (kein Häkchen) |

Ihre Texte nennen die Orte so, wie sie im Feld heißen, und was dort geschieht (Dauer, was WLO tut);
`einzeldatei_als_struktur` kommt im Werkseed nicht mehr vor.

Seit dem Review TG-4–6 gilt: erst die Grundlage und ihre Daten, dann die Fragen, die dort wirken,
dann der Entwurf.

1. **Bereitgestelltes zuerst:** `bereit` (Dienst `bereitgestellt`) meldet auch `art` (`dokument`,
   `ordner` oder `dateien` — was ein Ablauf übernehmen kann, in dieser Reihenfolge), `name` (für den
   Text, etwa „die Ordner „Physik““), `wlo_ablage` (das Upload-Feld kann ablegen: Studio-Schalter,
   MCP, Anmeldung) und `wlo_erschliessen` (dazu lässt sich der Metadaten-Auftrag starten, sein Flow
   ist freigegeben). Liegt etwas bereit, fragt `einstieg_mit` („Ja, verwenden“ / „Anderes wählen“ /
   „Ohne Führung“), sonst `einstieg`.
2. **Grundlage:** Getippt ist es das Thema. Sonst „Ein Dokument mit Gliederung, etwa ein
   Lehrplan“, „Meine Ordner“ oder „Meine Dateien“. An Fragen mit Freitext trifft getippter Text ein
   Synonym nur, wenn er ihm **ganz** gleicht (Wörter ohne Satzzeichen: „nein, danke“ = „Nein
   danke“, aber nicht „Keine Atomphysik“); ohne Freitext, wie bei der Führung, weiter Teilwörter.
   Ausnahme `synonyme_im_satz: true` (nur die Grundlage): ganze Wörter im Satz („meine Lehrpläne“),
   nicht verneint im selben Satzteil — davor („keinen Lehrplan“) oder direkt dahinter („Lehrplan
   nicht, Ordner“ → Ordner); „nicht nur“ bejaht. Treffen mehrere Optionen („Dateien aus meinem
   Ordner“), ist der Text weder Wahl noch Thema: Der Hinweis `kein_treffer` fragt nach (jedes Mal),
   der Schritt wartet weiter. `kein_treffer` neben Freitext ist nur mit `synonyme_im_satz` erlaubt.
3. **Daten:** Die Grundlage wählt nur das Upload-Feld (Dokument: `dokument_laden`, Rolle
   „Gliederung“ vorgewählt; Ordner: `ordner_laden`; Dateien: `dateien_laden`, beide Rolle
   „Material“). Danach entscheidet seit Plan 2026-11-21 (E1, E2) **ein** Schritt `nach_upload` für
   alle Felder (auch `dokument_chat` und „Ja, verwenden“ mit Dateien) — nach dem, was die Person
   bereitstellt, nicht nach dem gewählten Knopf. Bis dahin gab es je Feld eine eigene Verzweigung
   (`dokument_gelesen`, `ordner_geladen`, `dateien_weg`); „Meine Ordner“ mit nur einer Gliederung
   endete so in `ohne_daten`. Die erste passende Regel gilt, gebunden an **diese** Auswahl
   (`block_id` gleich `{teil.struktur.block_id}`), damit Ablage und Angaben einer früheren
   Auswahl nicht mitzählen. Seit der Review-Runde 2 gilt **ein Signal je Quelle**: die Gliederung
   über den Teil `strukturdokument` (gelesen; abgewählt = verworfen), Material über `metadaten`
   dieser Auswahl, Ordner über `structure`; `zahlen.strukturdokumente` heißt nur „eine Gliederung
   kam mit Namen“. Nach den Daten führt `fragen_da` zu den Fragen — sind sie schon beantwortet
   (`umfang` liegt vor, etwa nach einem Ausweg), gleich zum Entwurf:
   1. in WLO abgelegt (`ablage.abgelegt_block`) → `erschliessen_weg` (s. u.), dann `lesen`
      (`metadaten_lesen`) und `nach_lesen`;
   2. Ordner mit Unterordnern → `strukturentwurf_aus_ordnern` → Prüfpunkt `ui_strukturentwurf`
      („Ordner sind dein Ausgangspunkt …“) → `ordner_frage` — auch hier im Chat gelesen (die
      Angaben liegen im Vorgang bei) und auf dem Weg „Meine Dateien“. Seit der Erweiterung vom
      21.11. abends gehen Ordner vor der Gliederung (E2 aufgehoben): die Person entscheidet.
      - Mit Gliederung in der Auswahl (Teil `strukturdokument`, oder nur mit Namen) **E6** `ordnung_frage`
        („Woraus soll die Struktur deines Themenbaums entstehen?“): „Beides zusammen nutzen
        (empfohlen)“ (das Dokument gibt die Ordnung vor, die Ordner fließen ein, die Materialien
        werden einsortiert → `entwurf_beides`), „Meine Ordnerstruktur übernehmen“ (die
        Gliederung ergänzt nur fehlende Themen → `entwurf_ordner`), „Die Gliederung gibt die
        Struktur vor“ (die Ordner helfen beim Einsortieren — ihr Pfad geht in den Text der
        Materialien für die Einbettung → `entwurf_dokument`).
      - Ohne Gliederung **E7** `ordner_weiter`: „Meine Ordnerstruktur übernehmen (empfohlen)“
        (fertig, die Dateien je Punkt gemerkt — früher „So lassen“), „Ordner übernehmen, mit
        Materialien verbessern“ (die Fragen, dann `entwurf_ordner` mit der Vorlage; die Übersicht
        der Materialien geht als Daten an die Vertiefung, nichts wird umsortiert — früher
        „verfeinern“), „Neu aus den Materialien ordnen“ (`angaben_da`, dann
        `entwurf_inhalte`; die Ordner nur als Hinweis).
   3. eine Gliederung hier im Chat gelesen (Teil `strukturdokument`) → die Fragen; Material
      daneben ordnet der Entwurf zu (E3);
   4. Material hier im Chat gelesen (`metadaten`, `quelle: chatbot`) → die Fragen;
   5. Dateien mit Namen (auch „Nur Namen lesen“) → `aus_dateien` (`inhalte_aus_dateien`,
      Teil `metadaten` aus den Dateinamen). E9: gezählt wird `struktur.material` (der Server zählt
      `inhalt` und „Gliederung und Material“ `beides`; `zahlen.inhalte` des Widgets nur reines
      Material), für ältere Teile weiter `zahlen.inhalte`;
   6. der alte Teil `document` (Antwort `aktion: dokument`) → die Fragen;
   7. eine Gliederung, von der nur der Name kam (`struktur.zahlen.strukturdokumente`) →
      `ohne_dokumenttext` („hier im Chat lesen lassen“, Review-Runde 1);
   8. sonst `ohne_daten`.

   `nach_lesen` (nach dem Lesen aus WLO, auch nach „Ohne Angaben aus WLO weiter“) entscheidet
   ebenso nach dem Inhalt: Ordner mit Unterordnern → Entwurf aus den Ordnern mit den node_ids (dann
   E6/E7), sonst eine gelesene Gliederung (Teil `strukturdokument`) → `angaben_da` (ohne Angaben
   aus WLO erst die Dateinamen der Materialien) → die Fragen
   (nie die Dateinamen; der Entwurf liest das Dokument selbst), der Knopf „Dokument“ nur als Rückfall,
   sonst `angaben_da` (Angaben dieser Auswahl → die Fragen, sonst die Dateinamen). Das gelesene
   Dokument gehört zur Auswahl: jede Wahl, die sie verwirft („Nochmal auswählen“, „Andere
   Grundlage“, „Anderes wählen“, „Ja, neue Struktur“, die Auswege des Dokument-Entwurfs), verwirft
   auch `strukturdokument` (E5; über das Paar `document`/`strukturdokument` oder ausdrücklich), „Ja,
   verwenden“ behält es.
   - **`erschliessen_weg`** (Verzweigung, seit P4): `teil.ablage.erschliessen` gleich `ja` (das
     Häkchen war gesetzt und der Server hielt es fest) → `metadaten` (Kestra-Flow mit
     `zustimmung: upload`, ohne Rückfrage und ohne Box, siehe „Aufträge, die schreiben“); sonst →
     `lesen` (nur abgelegt; WLO erzeugt keine Metadaten).
4. **Fragen**: wofür, für wen bzw. welche Stufe (eine Frage), Umfang, Hinweise, dann Soll oder Ist
   (nur bei Material ohne Gliederung — die Metadaten liegen dann vor; gefragt in `zum_entwurf`). Unter 5 Inhalten
   (kein fünfter Eintrag in `metadaten.inhalte`) statt dessen „Mit so wenigen Dateien wird der Baum
   sehr klein. Lieber nach Stoff (Soll) aufbauen?“ (`soll_wenig`: „Nach Stoff (Soll)“ / „Trotzdem
   nur meine Dateien“, Durchtest TG-7, m4). Auf dem Ordner-Weg nur nach „verbessern“, „neu“ und
   nach E6.
   Freitext nur, wo die Antwort frei ist (Grundlage, wofür, Stufe, Umfang, Hinweise).
   Seit MS-3 (Plan 2026-12-16) ist die Stufe eine **Mehrfachauswahl** (`mehrfach: true`, siehe
   „Mehrfachauswahl“ unten): acht Stufen als Kästchen im Auswahlfeld, dazu „Eigene Antwort“. Der
   Teil `stufe` ist dann eine Liste der Labels; die Vorbelegung gibt eine Stufe als Text, mehrere
   als Liste an `bildungsstufe` (auch getippt: „Sek I und Sek II“). „Für alle“ ist kein Kästchen
   mehr — getippt („für alle“, „allgemein“) setzt es wie bisher keine Stufe.
   **Knopf-Fragen** (Ja/Nein, Entweder-oder: Einstieg, E6, E7, Soll oder Ist, die
   Auswege wie `ohne_metadaten`) nehmen keinen Freitext und tragen keine Synonyme — „Passt so“
   oder „Ja, erzeugen“ träfen sonst den falschen Knopf. Ohne
   Treffer erscheint einmal „Bitte wähle einen der Knöpfe.“ mit denselben Chips (`kein_treffer`).
5. **Entwurf**: `zum_entwurf` wählt den KI-Schritt seit Plan 2026-11-21 (E4) nach den Antworten
   auf E6/E7 (am Label) und dem Inhalt, der gewählte Knopf ist nur noch Rückfall — E7 „verbessern“
   und E6 „Ordner“ → `entwurf_ordner` mit `vorlage: true` (der geprüfte Entwurf wird vertieft; mit
   Gliederung ergänzt der Dienst zuerst ihre fehlenden Themen als neue, leere Punkte —
   `feste_argumente {ordnung: ordner}`); E6 „beides“ → `entwurf_beides` (`feste_argumente
   {aus_dokument: true, ordnung: beides}`: Gliederung, Umriss der Ordner und Übersicht der
   Materialien aus ihren Metadaten an Ebene 1 — Inhalte aus WLO nur mit Metadaten, hier im Chat gelesene auch mit ihrem lokal gewandelten Text, Gliederungen mit Volltext und Metadaten —, vorher moderiert); eine Gliederung in
   der Auswahl →
   `entwurf_dokument`; Material dieser Auswahl → `inhalte_menge` (Soll oder Ist) →
   `entwurf_inhalte`; ein getipptes Thema → `entwurf_thema`. Aus Dateien (`aus_inhalten`) trägt
   jeder obere Punkt seine Materialien als `inhalte` (mit `node_id`, wenn sie in WLO liegen); was
   das Modell keinem Punkt gab, ordnet der Dienst über Einbettungen nach, der Rest steht unter
   `nicht_zugeordnet` (Paket N3). Seit E3 ordnet der Dienst auch nach einem Entwurf aus dem
   Dokument (`aus_dokument`) die Materialien derselben Auswahl (Teil `metadaten`, `block_id` wie
   `struktur`) den Punkten zu — nur über Einbettungen, denn dort nennen die `abschnitte` Abschnitte
   des Dokuments; die Quelle bleibt `dokument`. So gehen Gliederung **und** Material ein, die
   Ordnernamen über die Materialien. Ohne solche Materialien bleibt der Entwurf wie zuvor. Hat die
   Person eine Gliederung nur mit Namen gesendet, versucht der Entwurf das Dokument und bietet ohne
   Text „hier im Chat lesen lassen“ an (`ohne_dokumenttext`). Scheitert der Entwurf am Dokument
   (`entwurf_dokument`, `entwurf_beides` → `dokument_fehlt`) und liegen Ordner dieser Auswahl vor,
   bleiben sie (ohne Ordner, aber mit Material dieser Auswahl entsprechend
   `ohne_dokumenttext_material`: „Ohne Gliederung weiter, mit meinen Materialien“ bzw. „Alles hier
   im Chat lesen lassen“): `ohne_dokumenttext_ordner` bietet „Ohne Gliederung weiter, mit meinen Ordnern“
   (der Prüfpunkt zeigt sie wieder, dann E7) und „Ordner samt Gliederung hier im Chat lesen“
   (`ordner_chat`, der ganze Ordner kommt wieder, nur im Chat). Ergänzt `entwurf_ordner` aus einer
   Gliederung ohne Text oder lässt die Prüfung sie nicht zu, bleibt der Entwurf die Vorlage, mit
   einem Satz dazu. Die Entwurfsregeln aller KI-Schritte
   behalten dünne Punkte als sichtbare Lücke, statt sie zusammenzulegen oder wegzulassen (E10).
   Fach und
   Stufe des Entwurfs gelten nur mit einem Label aus dem WLO-Vokabular (Paket N2); ist das
   Vokabular nicht erreichbar, gilt die bisherige Prüfung.
6. **Ende:** Der Entwurf ist gespeichert, nächste Schritte als Text. Jeder Fehlerweg bietet
   „Nochmal“ (zurück zu `daten`, Auswahl verworfen), „Andere Grundlage“ bzw. „Frei weiter“.

Die KI-Schritte tragen `agent.vorbelegen: true` (TG-5): Die Antworten belegen die Argumente von
`ui_strukturentwurf` vor — `umfang` wird `tiefe`/`anzahl_oben` (1/6, 2/10, 3/12, „sehr ausführlich“ 4/6; ein verneintes
Wort zählt nicht), `stufe` die `bildungsstufe` (nur bekannte Labels, sonst eine Zeile), eine
getippte Grundlage das Thema — ohne sie (Durchtest TG-7, m1) auf dem Ordner-Weg der Name des
Wurzelordners, auf dem Dokument-Weg der Name des ersten Strukturdokuments ohne Endung, auf dem
Datei-Weg keins (die KI leitet es aus den Inhalten ab, nie den Zweck); Zweck, für wen, Soll/Ist und
Hinweise gehen als Zeilen in `hinweise` (Vorsatz in der Sprache des Zugs, die Hinweise der Person
bekommen den übrigen Platz). Ein Argument, das die KI selbst setzt, geht vor; `tiefe` und
`anzahl_oben` nur zusammen, `""` löscht `bildungsstufe` bzw. `hinweise`. Die KI sieht in
`[VORBELEGT — …]`, was der Ablauf setzt.

Die Schritte `entwurf_dokument` und `entwurf_inhalte` tragen dazu `agent.feste_argumente` (Plan 2026-11-19, A2):
`aus_dokument: true` bzw. `aus_inhalten: true` — dort entsteht nie ein freier Entwurf, auch wenn
die KI das Argument vergisst. Mit `vorlage: true` (Vertiefen) gelten sie nicht. `zuege: 5`, damit
ein „nochmal“ nach einem vorübergehenden Fehler (`voruebergehend`) das Budget nicht aufzehrt.

**Kein Text aus WLO (Plan 2026-11-20 §8, Paket E):** Liefert WLO für ein dort abgelegtes
Strukturdokument keinen Text (`not_extracted`: Scan, Markdown, gescheiterte Umwandlung im
Repositorium), ist das endgültig — das Repositorium erzeugt den Text synchron beim ersten Lesen und
wiederholt eine gescheiterte Extraktion nie. Der Dienst meldet `volltext_endgueltig`; die KI nennt
die Auswege und verweist auf „Weiter im Ablauf“. Ohne Entwurf führt `entwurf_dokument` dann zu
`ohne_dokumenttext` mit festen Knöpfen: „Dokument hier im Chat lesen lassen“ (eigenes Upload-Feld
`dokument_chat` nur mit dem Ort „Nur lesen“, Knopf „Dateien lesen“ — im alten Feld wäre
angemeldet „Lesen und erschließen“ vorgewählt; dort hilft oft die Texterkennung), „Ohne Dokument weiter“ (zur Grundlage, etwa ein
Thema), „Frei weiter“ und zuletzt „Nochmal, falls es eben ausgelastet war“ (für andere Fehler).
Vorübergehende Gründe (`text_unreadable`, `abruf_fehler` — auch Frist, Transport oder Auslastung
des MCP-Aufrufs) wiederholt der Leser im selben Zug selbst nach 5 s und 10 s, solange die Frist der
Lesung (50 s; der MCP wartet beim ersten Lesen bis 25 s) reicht; erst danach sagt die KI „gleich
nochmal“. Ein Lesen, das lange dauert, kürzt die Zeit des Entwurfs (Frist des Dienstes 90 s, vor
dem Lesen gerechnet). Strukturdokumente aus `ablage` liest der Leser nur, wenn der Teil
`strukturdokument` fehlt (Vorgang vor TG-3d).

**Kestra im Ablauf (Paket K):** Der Schritt `metadaten` (`repo_schreibt: true`, `warten: gesperrt`)
nimmt alle abgelegten Einträge der Ablage, Inhalte **und** Strukturdokumente (E14): So liefern auch
Strukturdokumente Fach, Stufe und Thema für die Vorbelegung (`vorbelegung._aus_strukturdokumenten`;
Vorrang: Argument der KI vor Antwort der Person vor Strukturdokument). Seit MS-3 alle bekannten
Fächer und Stufen der Strukturdokumente (bis 20 je Feld): einer als Text, mehrere als Liste. Markdown- und Textdateien gehen
nicht an `node-metadata-write` (der Flow scheitert dort); fiel etwas weg, sagt es
`metadatenOhneText` vor dem Start, bleibt nichts, nimmt der Schritt `bei_fehler`
(`ohne_metadaten`). Den Volltext eines md-Strukturdokuments liest der MCP selbst. Seit Plan
2026-11-20 (P4) trägt `metadaten` `zustimmung: upload` und den Text „WLO erschließt deine Dateien –
das dauert ein paar Minuten. Du kannst warten oder später unter „Meine Vorgänge“ weitermachen.“; der
Flow überschreibt dabei auch den Titel (der Hinweis am Häkchen sagt das vorher).

**Von WLO erschließen lassen (P4-Nachtrag):** `ohne_metadaten` („Wie soll es ohne die Angaben aus
WLO weitergehen?“) bietet als erste Option „Von WLO erschließen lassen (dieselben Dateien)“ (Ziel
`metadaten`), danach „Angaben aus WLO lesen“, „Ohne Angaben aus WLO weiter“, „Frei weiter“. Der Knopf
steht immer da; über die Zustimmung entscheidet der Server (fail closed): Nur nach einem
**vorübergehenden** Ausfall bleibt der Upload-Block des Laufs gebunden, und der zweite Versuch startet
ohne Box. Nach einem endgültigen Fehlschlag, nach einem gelungenen Start (der Block ist verbraucht; jeder endgültige Ausgang des Schritts gibt ihn frei, auch eine abgelehnte Vorschau),
ohne Häkchen und nach der Freigabe-Box („Abbrechen“) fragt die Freigabe-Box — kein Flow, den die
Person nicht gewählt hat, startet von selbst. Als Ziel einer Wahl ist `ohne_metadaten` zugleich die
Frage, an die ein vorübergehender Ausfall zurückführt (`treiber._rueckfrage`).

**Freie Arbeit bleibt (Review TG-4–6, MAJOR 2):** Ein Ablauf mit Auftrag beginnt nur dann in einem
frischen Vorgang, wenn im aktuellen eine Ablage, ein Metadaten-Lauf oder ein offener Lauf liegt
(N14). Sonst übernimmt er die freie Arbeit samt Entwurf. Darum prüft keine Regel des Ablaufs
`draft`, sondern Teile, die nur er schreibt (`ordnerweg`, `metadaten`).

**Leiste (Review TG-4–6, Befund 10):** Ein Lauf zählt seine Halte selbst (`lauf.halte`): jede Stelle,
an der er auf die Person wartet. Werkzeuge, Dienste, Verzweigungen und Nachrichten ohne Wahl zählen
nicht; eine Frage, die nur eine andere wiederholt, auch nicht. „Schritt n von m“: `n` = die Halte,
`m` = `n` − 1 + die meisten Halte, die ab hier noch kommen können. Ein „Nochmal“ ist ein weiterer
Halt. Läufe aus der Zeit davor rechnen weiter über den längsten Weg. Für `m` zählen Kanten **zurück**
(von einer anderen Frage oder einem Fehlerschritt zu einem früheren Schritt) nicht — nur die des
Schritts, an dem der Lauf steht: An „Damit komme ich nicht weiter“ zählt der Weg nach „Nochmal“, auf
dem Hauptweg steigt `m` nie (zweites Review, B).

**Synonyme vor einem schreibenden Auftrag:** Eine Antwort, die direkt zu einem Flow führt, der ins
Repositorium schreibt, trägt keine `synonyme` — ohne Freitext träfe „Nein, nicht erzeugen“ über
„erzeugen“ die Zustimmung. Die Prüfung meldet das (`auftrag_synonym`), und für den Direktstart zählt
eine solche Frage nicht als Rückfrage.

**Knöpfe vor einem schreibenden Schritt sagen die Folge (Plan 2026-11-20, P5):** Eine Option, deren
Ziel ins Repositorium schreibt (Auftrag mit `repo_schreibt` oder einem bekannt schreibenden Flow,
schreibendes Werkzeug), und die Text-Chips derselben Frage dürfen nicht nur „OK“, „Okay“, „Weiter“,
„Ja“, „Nein“, „Los“, „Start“, „Go“, „Yes“, „No“, „Next“, „Continue“ oder „Fortfahren“ heißen —
verglichen ohne Satzzeichen, Leerzeichen und Groß-/Kleinschreibung, in jeder Sprache des Labels. Die
Prüfung meldet das als `knopf_nichtssagend` und schlägt eine Beschriftung vor, die sagt, was geschieht
(etwa „In edu-sharing ablegen und erschließen“). „Ja, Metadaten erzeugen“ oder „Erschließung nochmal
versuchen (dieselben Dateien)“ bleiben frei. Alle Werkseeds bestehen.

**Simulation und Hinweis:** Bekommt getippter Text den Hinweis `kein_treffer`, wartet der Lauf auch
im Selbsttest weiter; die nächste Eingabe gilt demselben Schritt. Ohne Freitext einmal je Besuch
(ein zweiter Fehlversuch ginge im Betrieb an die KI und bleibt hier eine Abweichung), ein
mehrdeutiger Satz jedes Mal.

**Simulation und Upload:** Ein simuliertes Upload-Feld hat eine feste `block_id`
(`simulation` + Modulname ohne Unterstriche, etwa `simulationuiupload`); Testfälle, die eine Ablage
desselben Felds vorgeben, tragen sie in `teile.ablage.block_id`. So prüft die Simulation die Regel
„Ablage gehört zur jetzigen Auswahl“ (`teil.ablage.block_id` gleich `{teil.struktur.block_id}`).

**Kein stummes Ende:** Die Prüfung meldet als Hinweis ein `ende` ohne `ausstieg`, das ein Lauf
ohne Ergebnis und ohne Wahl der Person erreichen kann — etwa direkt nach `bei_fehler` oder nach
einem Upload, der nichts Brauchbares brachte (`services/ablauf/stumme_enden`). Ergebnis heißt: ein
KI-Schritt, ein Auftrag, eine Freigabe, eine Ankunft auf einer Seite oder ein Modul, dessen Antwort
mehr als Bereitstellung schreibt (etwa `draft`). Alle Seeds sind frei davon.

## Beispiele: Themenbaum mit Kernfragen (abgelöst)

Die vier Themenbaum-Abläufe heißen im Studio einheitlich „Themenbaum · aus …“: aus Ordnern, aus
einem Thema, aus eigenen Inhalten und aus einem Dokument. Seit Plan 2026-11-16 (TG-6) sind sie ab
Werk aus und durch „Themenbaum erstellen“ abgelöst; seit Plan 2026-11-20 (G1) fehlen sie in den
Werks-Seeds (`sammlungsstruktur`, `themenbaum_aus_thema`, `themenbaum_aus_dokument`,
`themenbaum_aus_inhalten`). Der Werksabgleich entfernt sie aus einer Anlage, wenn sie dort
unberührt sind; eine angepasste Fassung bleibt als eigener Ablauf stehen. Für sie bleibt die
Beschreibung.
Vorher waren „aus Ordnern“, „aus einem Thema“ und „aus einem Dokument“ an (sie schreiben nichts),
„aus eigenen Inhalten“ war aus, bis der Flow freigeschaltet war. Ohne Anmeldung startet „aus eigenen Inhalten“ nicht: passt die
Wendung, sagt die KI das in einem Satz und hilft ohne ihn weiter.
„Aus einem Thema“ und „aus einem Dokument“ beginnen mit der Wahl „mit Fragen / gleich entwerfen /
ohne Ablauf“, „aus eigenen Inhalten“ mit „Ja, los geht's / ohne Ablauf“.
Seit Plan 2026-11-16 (TG-2, G-E6) ist das Auswahlfeld zielneutral: Ein gelesenes Dokument
startet nichts von selbst (der Modul-Auslöser von „aus einem Dokument“ ist entfallen); die KI
fragt und schlägt den Ablauf vor.

**Bereitgestelltes übernehmen** (zweites Review TG-2). „Aus einem Dokument“ und „aus Ordnern“
beginnen mit dem Werkzeug-Schritt `bereit` (Dienst `bereitgestellt`, ohne Sprachmodell). Er
schreibt den Teil `bereit` in der Form `{"dokument": {"name", "lesbar"} | null, "ordner": {"name",
"unterordner"} | null, "dateien": n, "inhaltsdateien": n}`:

- ein Dokument nur, wenn es das lesbare Dokument dieser Sitzung ist (aus einer anderen Sitzung oder
  nach Ablauf der Frist ist es das nicht);
- Ordner mit der Zahl der Unterordner (ohne sie gibt es keinen Entwurf);
- seit Plan 2026-11-16, TG-3a die Zahl der Dateien, deren Namen im Teil `struktur` bereitliegen
  (`dateien`: nicht ignoriert; `inhaltsdateien`: Rolle `inhalt`) — 0 ohne `struktur`;
- seit TG-3e die Strukturdokumente des Vorgangs (`strukturdokumente: [{name, lesbar}]` aus dem Teil
  `strukturdokument` und den Knoten mit Rolle `struktur` in `ablage`) und ihre lesbare Zahl
  (`lesbare_strukturdokumente`, für `wenn_wert`). `dokument.lesbar` gilt für jedes der bis zu fünf
  lesbaren Dokumente der Sitzung, nicht nur das jüngste.

Die Verzweigung `vorhanden` prüft mit `wenn_wert` (`teil.bereit.dokument.lesbar` gleich `ja` bzw.
`teil.bereit.ordner.unterordner` größer `0`) und wählt eine von zwei Fassungen des Einstiegs:
`einstieg` wie bisher oder `einstieg_mit` („Ja, … verwenden“ / „Andere wählen“ / „Ohne Führung“),
deren Text den Namen über `{teil.bereit.dokument.name}` bzw. `{teil.bereit.ordner.name}` nennt.
So steht der Einstieg in der Leiste immer an derselben Stelle. Die Form von `bereit` ist
erweiterbar (TG-3d: Strukturdokumente).

**Teile verwerfen.** Eine Schnellantwort kann mit `verwirft: [teilname, …]` Teile aus dem Vorgang
entfernen, bevor es weitergeht — auch für die Schritte desselben Zugs. „Andere wählen“ verwirft so
das bereitgestellte `document` bzw. `structure` und `struktur`: Schickt die Person danach nur „Senden“, kommt die
Rückfrage statt still des Entwurfs aus dem abgelehnten Dokument. Die Prüfung meldet Namen, die der
Ablauf nicht kennt, und `start`. Die Simulation verwirft genauso.

**Bereitgestelltes geht beim Start mit.** Freie Arbeit landet im aktuellen Vorgang. Schließt ein
Start ihn (sein Lauf ist beendet oder gehört einem anderen Ablauf), übernimmt der neue Vorgang die
Bereitstellungs-Teile (`arbeitsstand_teile.BEREITSTELLUNG`: `structure`, `struktur`, `document`) mit Inhalt
bzw. Verweis — kein Entwurf, kein Lauf, keine Antworten. Das gilt für jeden Start.

**Nicht verwerfbar** sind Teile mit Verweisen ins Repositorium (`typen.NICHT_VERWERFBAR`, heute
`ablage`). `verwirft: [document]` nimmt nur den Teil; das Sitzungsdokument selbst bleibt lesbar.

**Kernfragen als Teile.** Die Fragen kommen aus dem Gestaltungsleitfaden. „Aus einem Thema“ fragt
seit 13.11. zuerst das Thema, dann wofür, für wen und wie tief: Das Thema trägt den Baum.

- **Jede Frage nimmt auch getippten Text** (`freitext` mit demselben Teil wie `schreibt`). Ohne
  ihn geht eine getippte Antwort an die KI, und die kann den Ablauf nicht weiterschalten: Er
  bleibt stehen. Ausgenommen sind Steuerfragen mit Ausstieg („Ohne Ablauf“). Ein Test wacht über
  die Seeds (`tests/test_ablauf_frageschritte_freitext.py`).

- Eine Nachricht mit Schnellantworten und `schreibt: zweck` legt das Label der gewählten Antwort
  als Teil `zweck` ab. In der Zeile für die KI steht dann „Wahl: Unterricht planen“.
- Getippter Text geht wie bisher über `freitext.schreibt` in einen Teil. Tragen beide denselben
  Namen (etwa `stufe`), ergeben Wahl und Tippen denselben Teil.
- Der Hinweis an die KI setzt nichts ein. Die KI sieht eine Wahl in der Arbeitsstands-Zeile
  („Wahl: …“); von getipptem Text steht dort nur der Name des Teils.
- **Am KI-Schritt bekommt die KI die Antworten als Daten** (seit 13.11.): Die Zeile
  `[ABLAUFDATEN — …]` nennt, was die Person auf die Fragen dieses Ablaufs geantwortet hat, gewählt
  oder getippt (`services/ablauf/ki_schritt.daten_zeile`). Vorher stand getippter Text nur im
  Verlauf. Die KI sieht davon die letzten 10 Nachrichten, bei einem längeren Dialog ging das
  Thema verloren.
  - Die Zeile gilt dem **Lauf**: Er merkt sich, welche Fragen in ihm beantwortet wurden
    (`lauf.antworten`, nur Namen). Nach einem Neustart im selben Vorgang stehen dort keine
    Antworten des vorigen Laufs.
  - Keine Antwort ist die Wahl an einer Steuerfrage mit Ausstieg („Gleich entwerfen“) und ein
    Teil, den auch ein Werkzeug, ein Auftrag, die KI oder ein Modul schreibt.
  - Jede Antwort ist auf höchstens 200 Zeichen gekürzt, als Daten gerahmt und entschärft (keine
    Anführungszeichen, eckigen Klammern, Steuerzeichen).
  - Das ist eine bewusste Ausnahme von „keine Eingaben der Person in KI-Zeilen“ (Review AS-3a,
    Befund 11). Die Zeile `[ARBEITSSTAND — …]` bleibt ohne Inhalt.
- **Der Stand des Ablaufs steht in `[ARBEITSSTAND — …]` vor den Teilen** (seit 13.11.). Am Ende
  der auf 300 Zeichen gedeckelten Zeile fiel er bei vielen Teilen weg.
- **Zusammenfassung vor dem Entwurf:** Eine `nachricht` ohne Schnellantworten wartet nicht, ihr
  Satz steht über dem des nächsten Schritts. So zeigt `notiert` mit Platzhaltern
  (`{teil.thema}` …), was der Ablauf verstanden hat.

**`06-ablaeufe/themenbaum_aus_thema`** („Themenbaum · aus einem Thema“):

1. `thema` (Freitext), `wofuer`, `stufe` und `tiefe`, dann `notiert` (Zusammenfassung).
2. `entwurf` (`agent` mit `ui_strukturentwurf`, `ausgabe: draft`): Der Schritt fragt nach
   Schwerpunkten. Ein KI-Schritt antwortet erst auf den nächsten getippten Zug, darum diese
   Frage („oder einfach ‚Los‘“). Dann erzeugt die KI den Entwurf nach den Antworten und zeigt ihn.
3. „Weiter“ führt zu `ende`. Ohne Entwurf geht es zu `ohne_entwurf`.

**`06-ablaeufe/themenbaum_aus_inhalten`** („Themenbaum · aus eigenen Inhalten“, Voraussetzung
Anmeldung):

1. `wofuer`, `stufe`, `thema`.
2. `hochladen` (`ui_upload` mit `orte: [wlo]`): Die Person legt Dateien mit „In edu-sharing
   ablegen und erschließen“ in ihrem Bereich in WLO ab; daraus wird der Teil `ablage`. „Nur Namen lesen“ bleibt
   immer wählbar. Dafür muss im Studio unter „UI-Module → Hochladen“ die Ablage in WLO an sein.
3. `uebertragen` (`verzweigung` mit `wenn_teil: ablage`): Ohne Übertragung geht es zu
   `ohne_ablage`.
4. `metadaten_frage`: die Rückfrage vor dem schreibenden Flow; danach die Freigabe-Box. (Stand dieses
   abgelösten Ablaufs; „Themenbaum erstellen“ hat die Rückfrage seit Plan 2026-11-20, P4, durch das
   Häkchen im Upload-Feld und `zustimmung: upload` ersetzt.)
5. `metadaten` (`auftrag` `edusharing.chatbot/node-metadata-write`, `repo_schreibt: true`). Die
   nodeIds nimmt der Schritt nur aus der Ablage desselben Vorgangs, als Auswahl
   `{$teil: ablage, liste: inhalte, wo: {stand: stored}, feld: node_id}`. Scheitert der Flow, sagt
   `metadaten_fehlt` das, und es geht mit den vorhandenen Angaben weiter.
6. `lesen` (`werkzeug metadaten_lesen`, `schreibt: metadaten`): Titel, Beschreibung, Schlagworte …
   der Dateien, unter der Anmeldung der Person.
7. `entwurf` (`agent`): Die KI ruft `ui_strukturentwurf` mit `aus_inhalten: true`. Der Dienst
   liest den Teil `metadaten` selbst, gruppiert die Materialien zu Themen und hängt sie als
   `inhalte` an die Punkte (Rest `nicht_zugeordnet`, Paket N3).
8. `ende`. Sammlungen daraus anzulegen, kommt später.

Damit der Auftrag im Betrieb läuft, muss der Flow im Studio freigegeben sein (Abläufe →
„Kestra-Flows freigeben“, siehe unten), der WLO-MCP muss die Flow-Werkzeuge führen (und den Flow,
falls `WLO_BAPI_FLOWS` gesetzt ist), und die Person muss angemeldet sein. Solange der Ablauf aus
ist, ist eine fehlende Freigabe nur ein Hinweis.

**Grenzen des Flows `node-metadata-write`** (Plan §5b):

- Er ersetzt acht Felder je Datei: Titel, Beschreibung, Schlagworte, Sprache, Fach,
  Bildungsstufe, Zielgruppe, Ressourcentyp. Jede Änderung wird eine neue Version. Die Rückfrage
  nennt sie alle, ebenso der Hinweis am Häkchen im Upload-Feld.
- **Nur Dateien dieses Laufs:**
  - Ein schreibender Ablauf beginnt immer in einem frischen Vorgang, damit keine alte Ablage
    hineinrutscht.
  - Die nodeIds sind die abgelegten des jetzigen Stapels.
  - Eine leere Auswahl startet keinen Auftrag, es geht weiter mit `bei_fehler`.
- **Kein Limit je Job:**
  - Ein Stapel hat bis zu 200 Dateien.
  - `metadaten_lesen` liest davon 50, der Rest steht in `fehlend`.
- **`FAILED`:** Scheitert der Flow, gibt es keinen Bericht. Die Person liest „Der Auftrag in WLO
  ist fehlgeschlagen (FLOW_FAILED).“, und der Ablauf geht über `bei_fehler` mit den vorhandenen
  Angaben weiter.
- **Markdown und Text:** `md`, `markdown` und `txt` gehen nicht an `node-metadata-write`
  (`auftrag_teile.ohne_textdateien`, Durchtest 19.11.: der Flow endet dort mit `FLOW_FAILED`).
- **In der Studio-Probe** („Ablauf ausprobieren“) legt der Upload nichts in WLO ab (Trockenlauf).
  Der Ablauf endet dort also in `ohne_ablage`.
- **Vor der Antwort:** „Weiter im Ablauf“ am KI-Schritt, bevor die Person etwas getippt hat,
  führt zu `ohne_entwurf`. Das ist Absicht, so bleibt die Person am Steuer.

## Führungen: durch die Webseite leiten

Eine Führung zeigt der Person den Weg zu einer Seite und kann warten, bis sie dort ist. Drei
Bausteine gibt es dafür.

### Schritt „Seite“ (`typ: seite`)

| Feld | Bedeutung |
|---|---|
| `text` | Was der Chat dazu sagt (Pflicht, Deutsch). |
| `url` | Wohin der Chip führt: eine volle `https://`-Adresse (etwa `https://wirlernenonline.de/mitmachen/`) oder ein Pfad mit `/` (etwa `/mitmachen/`). Die volle Adresse öffnet genau diese Seite, auch auf einer anderen Domain (Webseite ↔ Repositorium); ein Pfad öffnet die Seite auf dem Host, auf dem das Widget gerade läuft — richtig nur, wenn es auf der Zielseite selbst eingebettet ist. Links in den Texten (`[Titel](https://…)`) folgen derselben Regel. |
| `label` | Aufschrift des Chips je Sprache, etwa „Zur Mitmach-Seite“ (Pflicht, Deutsch). |
| `ankunft` | Pfadmuster. Gesetzt: Der Ablauf wartet, bis die Person auf einer passenden Seite ist. Leer: Der Chip steht da, und es geht sofort weiter. |
| `abweichung` | Hinweis je Sprache, wenn die Person woanders landet, während der Schritt wartet — mit demselben Chip. |
| `umsehen` | Seiten (Muster) und Text: dort darf sie sich umsehen, statt der `abweichung` erscheint dieser Text. |
| `text_erneut` | Text je Sprache, wenn der wartende Schritt auf eine Wendung hin („starte die Tour“) noch einmal erscheint. Leer: `text`. So zeigt die Führung beim Einstieg mitten drin erst die Begrüßung, danach die Lösungen — wie die Tour. |

- Der Chip öffnet die Seite im selben Fenster. Das Gespräch geht dort weiter, wenn das Widget auf
  der Zielseite eingebunden ist und die Sitzung behält (`persist-session`, oder die Übergabe zu
  einer vertrauten Domain). **Ohne `persist-session` beginnt auf der neuen Seite ein neues
  Gespräch**; eine Führung mit `ankunft` kommt dort nie an. Für solche Einbindungen nur
  Seitenschritte ohne `ankunft` nehmen.
- Kommt die Person an, meldet das Widget es von selbst, und der nächste Schritt erscheint.
- Solange der Ablauf wartet, zeigt die Ablauf-Leiste den Weg als Knopf, auch nach einem Neuladen
  oder einem anderen Link.
- Steht die Person schon auf der Seite, zeigt der Schritt keinen Chip und geht gleich weiter.
- Schreibe den Text als Ankündigung („Als Nächstes …“): Er erscheint vor dem Wechsel.
- Tippt sie zwischendurch etwas, antwortet die KI. Der Ablauf wartet weiter, und der Chip steht
  wieder unter der Antwort — außer mit `endet_bei_text` (siehe unten): dann endet die Führung.
  Eine Wendung des Ablaufs („starte die Tour“) zeigt den Schritt noch einmal.
- Die Prüfung meldet, wenn das eigene Ziel (`url`) zu keinem Muster der `ankunft` passt. Der
  Ablauf wartete sonst für immer. Verglichen wird der Pfad — auch bei einer vollen Adresse; die
  `ankunft` bleibt ein Pfadmuster ohne Host (das Widget meldet die Seite so).
- Eine volle Adresse auf einer anderen Domain öffnet das Widget nur, wenn deren Host auf der
  Vertrauensliste steht (wie beim Lotsen-Chip der Tour); die Sitzung geht dann mit. Vertraut sind
  die Kern-Domains des Widgets (`openeduhub.net`, `wirlernenonline.de`, `openeduhub.de`,
  `wissenlebtonline.de`, je mit Unterdomains), die „Vertrauten Domains“ unter „Lotse“ und,
  was die Einbettung mit dem Attribut `trusted-domains` freigibt. Einen anderen Host verweigert das
  Widget still. „Prüfen“ weist deshalb auf jeden Chip hin, dessen Host außerhalb der ersten beiden
  Listen liegt („kann vom Widget blockiert werden, wenn die Einbettung den Host nicht freigibt“) —
  ein Hinweis, kein Befund: die Einbettung kennt das Backend nicht.
- „Prüfen“ nennt, wohin die Seiten führen: „Seiten führen zu: wp-test.wirlernenonline.de
  (34 Schritte)“ — die Hosts der Chips und der Links in den Texten mit der Zahl der Schritte. So
  fällt auf, wenn ein Ablauf noch auf eine Testseite zeigt. Ein Ablauf nur mit Pfaden bekommt den
  Hinweis nicht.

### Bedingung „Seite passt“ (`wenn_seite`)

In einer **Verzweigung** prüft eine Regel, auf welcher Seite die Person gerade ist. Im
Regel-Editor ist es die Bedingung „Seite passt“; mehrere Muster werden mit Komma getrennt.

### Auslöser „Seite“ (`art: seite`)

Passt die Seite beim Öffnen des Chats, bietet das Widget den Ablauf als Chip unter der Begrüßung
an, höchstens zwei solche Angebote. Von selbst startet nichts. Hat die Einbindung eigene
Start-Chips (`start-replies`), gelten diese. Auf Seiten mit eigenem Kontext-Gruß (Sammlung,
Inhalt, Themenseite) entfällt die Begrüßung und damit das Angebot. Abläufe mit der Voraussetzung
„Anmeldung“ werden nicht angeboten.

### Pfadmuster

- Ein Muster beginnt mit `/`. `*` steht für beliebig viele Zeichen, auch für `/`; sonst zählt jedes
  Zeichen wörtlich. Groß- und Kleinschreibung, Anfrage (`?…`), Anker (`#…`) und ein `/` am Ende
  zählen nicht.
- `/mitmachen/*` passt auf `/mitmachen/` und auf jede Seite darunter, aber nicht auf
  `/mitmachen-xyz`. `/mitmachen*` passt auf alle drei.
- Höchstens 10 Muster je Liste, je 200 Zeichen. Reguläre Ausdrücke gibt es nicht.

### Testen

Ein Testfall nennt die Seite beim Start (`seite`) und an einem wartenden Seitenschritt die Seite,
auf der die Person ankommt (Eingabe `seite`). „Tests ausführen“ spielt den Ablauf ohne Browser durch
(siehe auch das Kapitel „Testen“ unten).

### Wie die eingebaute Tour: was eine Führung dafür nutzt

- **`endet_bei_text`** (am Ablauf): getippter Text, den der wartende Schritt nicht nimmt, beendet
  den Ablauf still, und die KI antwortet — wie die Tour, die bei einem Themenwechsel aufhört. An
  einer Frage ohne Freitext ist dort auch eine Wendung des eigenen Ablaufs getippter Text: erst der
  Hinweis `kein_treffer`, beim zweiten Mal das Ende (ohne `endet_bei_text` antwortet der Chat „Du
  bist schon mitten in …“ mit „Neu starten“).
- **`text_antworten`** (am Schritt `nachricht` mit Schnellantworten, höchstens 3): Knöpfe hinter
  den Schnellantworten, die wie getippter Text zählen, etwa „Bin mir nicht sicher“ — erst der
  Hinweis `kein_treffer` mit denselben Knöpfen, beim zweiten Mal geht der Text an die KI. Der
  Schritt braucht dafür `kein_treffer` (die Prüfung meldet es sonst). Die Beschriftung darf keine
  Schnellantwort treffen. Ein alter Knopf beantwortet nie die Frage eines
  anderen Ablaufs („gilt nicht mehr“).
- **`mehrfach`** (Plan 2026-12-16, MS-3; am Schritt `nachricht` mit 2 bis 8 Schnellantworten):
  **Mehrfachauswahl**. Der Schritt fragt nicht mit Chips, sondern mit dem vorhandenen Auswahlfeld
  `ui_entscheidung` (Kästchen in `fieldset`/`legend`, „Eigene Antwort“ mit Textfeld, wenn der
  Schritt `freitext` hat, Knopf „Antworten“; Tastatur, Bildschirmleser, 320 px wie dort). Der Text
  des Schritts ist die Frage des Felds (höchstens 300 Zeichen) und steht nicht noch einmal darüber.
  Die Antwort kommt wie die eines abfragenden Moduls zurück (`ui_antwort` → `zug.fortsetzen` →
  `treiber.weiter`): gebunden an den Block des Laufs, nur angebotene Kennungen, nur aus dem
  Gespräch, in dem der Lauf wartet. `schreibt` wird eine **Liste** der deutschen Labels in der
  Reihenfolge der Optionen; schreibt der Freitext denselben Teil, kommt die eigene Antwort hinten
  dran, sonst wird sie sein eigener Teil; nur eine eigene Antwort ist Freitext (ein Text). Getippter
  Text im Chat bleibt eine Antwort wie an Chips: nennt er Labels (getrennt mit Komma, „und“, „/“
  …), sind es alle, sonst Freitext. Regeln der Prüfung: alle Optionen haben **dasselbe Ziel**,
  keine `verwirft`, und eine Mehrfachauswahl führt nie ohne Halt zu einem Schritt, der in WLO
  schreibt („Antworten“ ist keine Zustimmung). Eine Liste prüft `wenn_wert` mit `enthaelt`;
  `{teil.…}` und `{wahl.…}` zeigen sie mit Komma verbunden, `[ABLAUFDATEN]` ebenso. Ist das Modul
  „Entscheidung“ im Studio aus, fragt der Schritt mit Chips (eine Wahl, gespeichert als Liste aus
  einem). Testfälle: `optionen: [a, b]` (oder `option`, `text`, `antwort: {gewaehlt: [...],
  freitext: ...}`); eine `antwort` gilt auch, wenn das Modul aus ist (die Simulation macht daraus
  `optionen` und `text`). Zeigt der Ablauf die Frage erneut („Hier weitermachen“, „Du bist schon
  mitten in …“, Hinweis `kein_treffer`), kommt ein **neues Auswahlfeld**, an den Lauf gebunden
  (das alte ist mit dem Zug geschlossen). Unter jeder anderen Antwort, solange der Lauf im Feld
  wartet, steht „Hier weitermachen“. In einer Führung zeigt ein Seitenwechsel ein neues Feld nur
  nach dem Neuladen mit unbestimmtem Stand; sonst bleibt das Feld offen.
  Das Feld kommt nur, wenn der Client `ui_entscheidung` meldet (`environment.ui_module`), sonst
  Chips. „Antworten“ ohne Wahl und ohne eigene Antwort sperrt das Feld; das Backend verwirft eine
  solche Antwort.
- **Start-Chips** (Plan 2026-12-11, Tour-Rückbau): ein Ablauf startet per Chip, wenn ihn die
  Begrüßung (Studio „Begrüßung“, Start-Chip der Art „Ablauf“) oder eine Seiten-Pill der
  Kontext-Aktionen (Art `ablauf`) anbietet. Der Chip ist die Direktaktion `ablauf_starten` mit
  `chip: true`; seine Beschriftung muss keiner Wendung gleichen. Er erscheint nur, wenn der Ablauf
  eingeschaltet ist, einen Knopf-Auslöser hat (`knopf`, `agent` oder `seite`), keine
  Pflichtfelder in den Startdaten verlangt und außer der Anmeldung keine Voraussetzung offen hat
  (Lesen im Studio aus, Werkzeug fehlt dem Server); sonst fehlt er, und „Prüfen“ sagt es am
  Ablauf („Als Startchip angeboten …, der Chip erscheint nicht“). Fehlt nur die Anmeldung, steht
  der Chip da, und der Start sagt es. Im Studio ist „Ablauf“ eine feste Auswahl (ausgeschaltete
  mit „ausgeschaltet“), nur bei Art „Ablauf starten“ sichtbar; ohne Ablauf oder ohne Beschriftung
  speichert das Studio nicht. Ein zweiter Druck beginnt neu an der aktuellen Seite.
  Wartet gerade ein anderer Ablauf, fragt der Chat erst („Neu starten“, an einer Frage auch „Hier
  weitermachen“). Wo ein Ablauf als Start-Chip steht, zeigt die Liste der Abläufe („Start-Chip
  (Begrüßung, Seiten-Pill home)“, mit „– erscheint nicht“, wenn er nicht startbar ist).
  Die Eule im Kopf des Widgets startet die Führung (`fuehrung`): über ihren
  Start-Chip der Begrüßung, sonst direkt als `ablauf_starten` mit `chip: true` — das Backend prüft
  die Startbarkeit selbst. `chip: true` muss nicht angeboten sein: es gibt keine Rechte über den
  Knopf hinaus (keine Startdaten, Voraussetzungen und Freigaben gelten). Ein Widget-Bündel aus der
  Zeit der eingebauten Tour schickt noch `tour_action: start` — das startet ebenfalls die Führung.
  Ist irgendeine englische Beschriftung gepflegt, zeigt die englische Fassung einen Text-Chip ohne
  eigene englische Beschriftung mit der deutschen (wie `pick_localized`).
- **Die Liste der Abläufe sagt, wo ein Ablauf wirkt** (Paket F, Plan 2026-11-20): je Ablauf das
  Etikett „an“ bzw. „aus“ und zwei Zeilen.
  - „Startet durch: Knopf · Start-Chip (Begrüßung, …) · getippt (n Wendungen, z. B. „…“) · KI schlägt vor
    bzw. KI startet direkt · Modul-Antwort (ui_x) · Gastseite · Seite (n Muster)“. Ausgeschaltet
    steht dort „Startet nicht (aus) – eingerichtet: …“.
  - „Verwendet: n Kestra-Flows (mindestens einer schreibt ins Repository) · n Werkzeuge ·
    n UI-Module (Namen)“. Ein UI-Modul unter den Werkzeugen eines KI-Schritts zählt als UI-Modul
    (nach dem Katalog der Module). Wendungen zählen so, wie der Zug vergleicht (klein, Leerraum
    zusammengezogen).
  - Gerechnet wird am Server (`GET /api/config/ablaeufe`, `services/ablauf/uebersicht`), aus
    Sicht einer nicht angemeldeten Person; die Orte der Start-Chips (`startchip_in`) aus Begrüßung
    und Kontext-Aktionen.
  - Die Zeilen kommen aus der Datenbank, die Kennzeichnung der Flows aus dem Zwischenspeicher des
    Prozesses. Nach einem Speichern auf einer anderen Kopie können beide für eine Abfrage
    auseinanderliegen.
- **Frage nach einem Seitenwechsel**: Hat der Ablauf einen Schritt `seite` und wartet er an einer
  Frage, meldet das Widget auch dort jeden Seitenaufruf und öffnet sich von selbst; die Frage
  erscheint samt Knöpfen erneut (nicht im Verlauf gespeichert) — nach dem Neuladen wären die Knöpfe
  der alten Blase sonst weg.

### Beispiel

Im Werkszustand liegt `06-ablaeufe/fuehrung` („Führung durch WLO“), eingeschaltet; die Begrüßung
bietet ihn als dritten Start-Chip an („Führe mich systematisch durch die Webseite.“). Er ersetzt
die eingebaute Web-Tour, die mit Plan 2026-12-11 ausgebaut wurde, und verhält sich Zug für Zug wie
sie: Einstieg je Seite mit `wenn_seite`, Gruppenwahl mit „Bin mir nicht sicher“ als
`text_antworten`, Seite der Gruppe, Bildungsinhalte, Lösungen, Mitmach-Seite. Jeder Seitenschritt
trägt die volle Adresse, ebenso die Links in den Texten — im Studio je Schritt änderbar.
`tests/test_fuehrung_durchspiel.py` vergleicht ihn Zug für Zug mit einer Mitschrift der früheren
Tour (`tests/fixtures/fuehrung-mitschrift.json`). Die Werksfassung zeigt auf die Testseite
(`wp-test.wirlernenonline.de`) — für die Produktion stellt `backend/scripts/fuehrung_host.py
--base-host https://…` alle Adressen auf den Host der echten Seite um (`uebergabe-betrieb.md`
§15), oder die Redaktion ändert die Adressen im Studio. Wurde er im Studio geändert, bleibt die
eigene Fassung — zur neuen Werksfassung im Studio umschalten (und, falls die eigene Fassung
ausgeschaltet ist, einschalten: sonst fehlt der Start-Chip).

## Testen

- **Prüfen** meldet, was der Treiber nicht sicher ausführen könnte (fehlende Ziele, Teile, die nie
  entstehen, schreibende Werkzeuge ohne Freigabe …). Gespeichert wird nur ein Ablauf ohne Befund.
  Seit Plan 2026-11-20 neu: `zustimmung_upload` und `ablage_reserviert` (Kapitel „Aufträge, die
  schreiben“), `knopf_nichtssagend` (oben, „Knöpfe vor einem schreibenden Schritt“) und
  `dienst_daten_wert` (Bausteine, „Daten eines Modul-Schritts“).
- **Tests ausführen** spielt jeden Testfall mit dem echten Treiber durch, ohne Sprachmodell, WLO
  oder b-api. Das kostet nichts und kommt jedes Mal gleich heraus.

Ein Testfall (`tests`) nennt:

| Feld | Bedeutung |
|---|---|
| `ab` | Bei welchem Schritt er beginnt (sonst beim ersten). |
| `teile` | Teile vor dem Start, etwa die Ordnerstruktur eines Uploads. |
| `start` | Startdaten wie von der Gastseite. |
| `quelle` | Woher die Startdaten kommen: `gastseite` (Vorgabe) oder `ki`. |
| `angemeldet` | `true` (Vorgabe) oder `false`. Ohne Anmeldung startet ein Ablauf mit der Voraussetzung „Anmeldung“ nicht, Aufträge und Freigaben gehen zu `bei_fehler`. |
| `gewaehlt` | Die Wahl eines Modul-Auslösers, mit `ab` zusammen. |
| `seite` | Die Seite beim Start (Führungen, `wenn_seite`). |
| `werkzeuge` | Ergebnis je Werkzeug-Schritt (Schritt-Kennung → Wert, `null` = liefert nichts). Dienste ohne Netz rechnet die Simulation selbst. |
| `eingaben` | Antworten an wartenden Schritten, je mit `bei` (der wartende Schritt): `antwort` für ein Modul, `option`/`text` für eine Wahl, `ergebnis`/`fehler` für Auftrag und Freigabe, `freigabe: ja`/`nein`, `teile` für einen KI-Schritt, `seite` für eine Führung. |
| `erwartet` | `weg` (die Schritte), `status`, `ende`, `teile`. |

Die Antwort an ein Modul muss so aussehen wie im Betrieb; bei `ui_strukturentwurf` also mit
`titel`, `quelle`, `knoten`, `uebernommen`, `bearbeitet`. Sonst meldet der Test „passt nicht zur
Frage“.

## Import, Export und Anleitung für die KI (Plan 2026-12-01)

Unter der Liste der Abläufe steht **„Als YAML austauschen“**. Die Bearbeitung im Formular und im
Rohtext bleibt, wie sie ist; der Austausch kommt dazu.

- **Export:** einen Ablauf wählen → **„Als YAML herunterladen“**. Heruntergeladen wird der
  gespeicherte Stand als `<kennung>.yaml` (dieselbe Form wie der Reiter „Rohtext“), nicht ein
  offener Entwurf.
- **Import:** **„YAML importieren …“** → Datei wählen. Der Server liest sie
  (`POST /api/config/ablauf-import-vorbereiten`), schaltet sie **immer aus** (`aktiv: false`) und
  prüft sie wie beim Speichern. Gespeichert ist da noch nichts. Danach:
  - Befunde: Sie stehen in der Liste; speichern lässt sich so nicht. Datei korrigieren (etwa mit
    der KI) und erneut importieren.
  - Neue Kennung: **„Importieren (ausgeschaltet)“**.
  - Vorhandene Kennung: **„Vorhandenen ersetzen“** (nach einer Rückfrage; überschreibt ihn gegen
    die gelesene Version und schaltet ihn aus) oder **„Als Kopie … anlegen“** (nächste freie Kennung `<kennung>_kopie`).

  Gespeichert wird über denselben Weg wie der Rohtext (`PUT /api/config/file`), also mit denselben
  Prüfungen, Fassungen und Sicherungen. Danach öffnet das Studio den Ablauf: Tests ausführen,
  ausprobieren, einschalten. Solange ein Entwurf offen ist, ist der Import gesperrt.
- **Anleitung für die KI:** **„Anleitung für KI herunterladen“** bzw. **„Anleitung kopieren“**
  (`GET /api/config/ablauf-anleitung`, Markdown). Die Anleitung erklärt Aufbau, Schrittarten,
  Auslöser, Schnellantworten, Texte und Platzhalter, Teile, KI-Abschnitt, Aufträge (Kestra),
  Testfälle, Führungen und Regeln, mit einem Beispiel. Dazu kommt der **Katalog dieser
  Installation**, aus dem Code erzeugt: UI-Module mit ihren Daten, Dienste, lesende und
  schreibende WLO-Werkzeuge, freigegebene Flows und alle Prüfregeln. So nennt sie nur, was die
  Prüfung annimmt. Der Import lehnt YAML-Verweise (`&`, `*`) und zu tief verschachtelte Dateien
  ab (höchstens 300 000 Zeichen).

  Arbeitsweise: Anleitung in den Chat mit einer KI geben, den Ablauf beschreiben („Frag Fach und
  Stufe ab, dann such passendes Material …“), die YAML-Antwort als Datei speichern und importieren.
  Meldet die Prüfung Befunde, die Befunde an die KI zurückgeben.
- **Beispiel:** `06-ablaeufe/beispiel_material` („Beispiel: Material finden“, ausgeschaltet) ist
  das Beispiel der Anleitung: Schnellantworten, Freitext, Platzhalter (`{teil.fach}`,
  `{teil.stufe}`), eine Verzweigung nach der Wahl, ein KI-Abschnitt mit `search_wlo_all` und
  Startknopf, das UI-Modul `ui_inhaltsrahmen` und ein Ende mit Ausstieg; dazu drei Testfälle.
  Ein Test hält Seed und Anleitung gleich.

Die Anleitung liegt im Code (`backend/src/boerdi/services/ablauf/anleitung_kern.md` und
`anleitung.py`). Tests verlangen, dass sie jede Schrittart, jede Auslöser-Art und jedes Feld nennt
und dass ihr Beispiel die Prüfung besteht — ein neues Feld ohne Anleitung fällt auf.

## Gespräch und Vorgang (Entscheid E-F, 2026-11-20)

Ein Lauf gehört zu einem Vorgang, und eine offene Frage gehört zu dem **Gespräch**, in dem der Lauf
zu warten begann (`vorgaenge.session_id`).

- **Ein neues Gespräch übernimmt nie still einen Vorgang**, auch nicht angemeldet. „Neues Gespräch“
  beginnt ohne Lauf und ohne Arbeitsstand; die erste Nachricht ist ein gewöhnlicher Zug.
- Zurück zu einem offenen Vorgang führen nur **„Fortsetzen“** (Hinweis im Widget aus
  `/api/ui/vorgaenge/offen`) und **„Meine Vorgänge“**. Beide wechseln in das Gespräch des Vorgangs;
  dort stehen Lauf und Leiste wie zuvor, und die Antwort zählt.
- **Ein wartender Lauf gehört seinem Gespräch.** Kein anderes Gespräch bewegt ihn — weder eine
  Nachricht noch ein Chip, eine Modul-Antwort, „Weiter im Ablauf“, „Stand prüfen“, eine Freigabe
  oder „Abbrechen“. Zeigt der Verweis eines Gesprächs auf einen Lauf, der woanders wartet (Stand
  von vor E-F), fällt der Verweis im ersten Zug weg (`arbeitsstand.auffrischen`): keine fremden
  Chips, keine Sperre, keine Leiste; „Fortsetzen“ bietet den Lauf an. Zusätzlich prüft jede Antwort
  vor dem Festhalten und jeder Abbruch der Person (`zug_basis.gehoert_hierher`).
- „Meine Vorgänge“ blendet nur die Vorgänge des aktuellen Gesprächs aus (nach ihrem Gespräch, nicht
  nach dem Verweis).
- Ohne Anmeldung gehört ein Vorgang der Sitzung. Meldet sich die Person im **selben** Gespräch an,
  geht er auf sie über (`arbeitsstand.anonymen_uebernehmen`) — das bleibt so.

## Im Widget ausprobieren

Am Ablauf steht **„Im Widget ausprobieren“**. Der Knopf öffnet die Vorschau mit diesem Ablauf; dort
lassen sich Startdaten (JSON) mitgeben, und **„Ablauf starten“** startet ihn im echten Widget.

- Es gilt die **gespeicherte** Fassung. Erst speichern, dann ausprobieren.
- Auch ein ausgeschalteter Ablauf startet hier, und Startdaten gehen auch ohne Auslöser „Gastseite“,
  solange sein Startschema passt.
- Es ist ein **Trockenlauf**:
  - Schreibende WLO-Werkzeuge laufen nicht. Die Vorschau einer Änderung ist echt, nach der Freigabe
    steht „Trockenlauf: … geschrieben wurde nichts“. Was ein Schreibschritt anlegen würde, gibt es
    in der Probe nicht: Sein Teil enthält nur `{trockenlauf, werkzeug}`. Folgeschritte, die auf
    Kennungen des Angelegten bauen, prüft ein Testfall mit `eingaben.ergebnis`.
  - Aufträge starten nicht; sie sind sofort fertig, ohne Ergebnis. Wer Ergebnisse durchspielen
    will, nimmt einen Testfall. Wie im Betrieb braucht ein Auftrag die WLO-Anmeldung.
  - Dateien werden nicht in WLO abgelegt.
  - „Meine Vorgänge“ gibt es in der Probe nicht; sie berührt keine echten Vorgänge.
- Anmeldung und Freigaben schreibender Werkzeuge (Paket S) bleiben wie im Betrieb: Die Probe zeigt,
  was die Person sieht. Die Freigabe-Box vor einem Kestra-Flow entfällt, weil Aufträge nicht
  starten.
- Das Widget trägt dabei das Etikett „Probe · Trockenlauf“. Ohne gültige Studio-Anmeldung läuft
  keine Probe, das Widget meldet dann einen Fehler.

## Aufträge, die schreiben (Plan 2026-11-10, TB-F1)

Ein `auftrag` startet einen Kestra-Flow **im Namen der angemeldeten Person**. Seit Paket K
(Plan 2026-11-17) gilt:

- **Schreibende Flows startet der WLO-MCP**, nicht der Chatbot: über die Werkzeuge `wlo_start_flow`,
  `wlo_flow_status`, `wlo_cancel_flow` und den Proxy des Repositorys (`/rest/bapi/**`). Das
  Repository weist der b-api die Person nach, der Flow arbeitet mit ihren Rechten. `X-Edu-User-Id`
  gibt es nicht mehr. Ohne WLO-Anmeldung startet kein Auftrag.
- Ob ein Flow schreibt, sieht der Chatbot nicht. Die Redaktion kreuzt am Schritt **„Flow schreibt
  ins Repositorium“** an (`repo_schreibt: true`). **Das ist Pflicht für jeden schreibenden Flow:**
  Nur angekreuzte Schritte startet der MCP; ein Schritt ohne den Vermerk geht den Direktweg der
  b-api, und der geht nur mit dem Schlüssel der Person, nie bei Delegation. Die Prüfung meldet einen
  bekannt schreibenden Flow ohne Vermerk (`auftrag_repo_schreibt`): ab Werk `node-metadata-write`,
  dazu jeden Flow, den die Freigabe im Studio als schreibend kennzeichnet (Paket G, siehe
  „Kestra-Flows freigeben“).
  Ein Ablauf mit Auftrag startet nur dann direkt, wenn vor dem Auftrag eine echte Rückfrage oder die
  Zustimmung durch den Upload steht (Bausteine, `modus: direkt`).
- **Start in zwei Schritten mit Freigabe-Box (Paket N4):** Nach der Rückfrage (mit `zustimmung: upload`
  nach dem Upload-Klick, wenn der Server die Zustimmung nicht nachweisen kann) holt der Chatbot die
  Vorschau des MCP (er prüft jeden Datensatz als die Person) und zeigt sie als Box: Zahl der
  Inhalte, welche Felder überschrieben werden, Probleme getrennt („gehen nicht mit“), die Liste
  eingeklappt (nach Ordner gruppiert, bei mehr als 20 Einträgen mit Filter und „Weitere zeigen“, je
  20). Der Lauf
  hält am Auftragsschritt (`wartet_freigabe`); „Schritt n von m“ bleibt gleich.
  - Erst der Knopf **„Freigeben“** derselben angemeldeten Person startet den Job. Ein getipptes „ja“
    löst nichts ein. **„Abbrechen“** nimmt den Ersatzweg (`bei_fehler`, ab Werk `ohne_metadaten`):
    „Abgebrochen – mit dieser Vorschau wird in edu-sharing nichts überschrieben.“ Das heißt es nur, wenn für diesen Lauf an diesem Schritt nie
    ein Start hinausging. Sonst: „Diese Vorschau ist abgebrochen. Deine frühere Freigabe kann schon Inhalte
    überschrieben haben.“ Das gilt auch nach mehreren neuen Vorschauen und ebenso für „Ablauf abbrechen“.
  - Den Schlüssel der Vorschau (`confirmToken`) hält nur der Server in der Sitzung; er geht nie in
    den Vorgang, an das Modell oder ins Log. Eine Kennung wird höchstens einmal eingelöst.
  - Ein **zweiter Klick** auf dieselbe Box (das Widget öffnet sie nach einem Netzfehler wieder) startet und
    stoppt nichts. Die Antwort sagt, was aus der ersten Entscheidung wurde (`services/ablauf/auftrag_vermerk.py`,
    Vermerk in der Sitzung): läuft, fertig, fehlgeschlagen, abgebrochen, nicht gestartet, zuvor abgebrochen oder neu
    vorgelegt. Was nicht belegt ist, sagt sie neutral: „gestartet, den Stand kann ich gerade nicht abfragen“ (Abfrage
    gescheitert), „unklar“ (offener Start, unbekannter Job), „gilt nur einmal“ (Stapel nach dem letzten Teil, späterer
    Auftrag) oder „hier nicht mehr bekannt“ (kein Vermerk). „Abbrechen“ sagt dazu, dass es nicht wirkte; stoppen lässt sich der Auftrag mit „Auftrag
    abbrechen“.
  - Lässt sich der Lauf **nach dem Start** nicht speichern, beendet der Chatbot den Auftrag wieder und sagt es.
    Danach liest er den Vorgang nach: ist der Lauf doch gespeichert, schließt er ihn ab, damit „Stand prüfen“ keinen
    weiteren Teil startet. Gelingt eins davon nicht, heißt es „unklar“; „Vorschau erneut zeigen“ warnt dann, bevor die Person neu freigibt.
  - Endet der Zug, bevor die Freigabe eingelöst ist (Fehlerblase, fehlende Anmeldung), trägt die Antwort
    `freigabe_offen: true`, und die Box zeigt ihre Knöpfe wieder. Ohne Anmeldung genügt dafür dieselbe Sitzung mit
    derselben Kennung; einer anderen angemeldeten Person sagt die Antwort nichts.
  - Ist die Vorschau abgelaufen (höchstens zehn Minuten; die Frist des MCP kann kürzer sein), kommt
    eine neue Box. Ein Stapel, den der Schritt aufteilt (`aufteilen.hoechstens`, ab Werk 50), bekommt
    eine Box für alle Teile.
  - Ein Feld `freigabe` am Schritt gibt es nicht: Jeder Auftragsschritt mit `repo_schreibt` über den
    MCP zeigt die Box — außer mit `zustimmung: upload`, wenn der Server die Zustimmung nachweist
    (Abschnitt „Zustimmung durch den Upload“ unten). In der Simulation und in der Probe zeigt der Schritt keine Box (der Auftrag
    läuft dort nicht, siehe „Probe“).
- **`outcomeOpen`:** Kam vom Start keine klare Antwort, kann der Job trotzdem laufen. Der Chatbot
  startet dann nie neu; der Schritt wartet mit „Stand prüfen“, das die Datensätze liest
  (`auftragOffen`).
- Fehlen die Flow-Werkzeuge kurz (Neustart des MCP), führt der Schritt zurück an die Frage davor
  (eine Wahl mit einer Option auf den Auftrag; in „Themenbaum erstellen“ seit P4 `ohne_metadaten`) mit
  „gleich noch einmal“. Bei 429 ebenso, mit „in etwa N Minuten“. Antwortet der MCP `not_allowed`,
  liest die Person „hier nicht freigegeben – Frage der Einrichtung“, dann `bei_fehler`.
- Vor einem schreibenden Auftrag gehört eine Wahl, die sagt, was geschieht — oder, nur für den
  Metadaten-Flow nach einem Upload, der Klick „In edu-sharing ablegen und erschließen“ (`zustimmung: upload`).
  Zum Beispiel: „Ich erzeuge jetzt Metadaten für deine N Dateien und schreibe sie hinein.“ mit dem Knopf
  „Ja, Metadaten erzeugen“ — nicht nur „Weiter?“ mit „OK“ (die Prüfung meldet `knopf_nichtssagend`).
- Ein Flow, der nicht freigegeben ist, sperrt nur einen **eingeschalteten** Ablauf, und nur, wenn
  sein Auftragsschritt keinen Ersatzweg (`bei_fehler`) hat. Bei einem ausgeschalteten Ablauf oder
  mit Ersatzweg erscheint er als Hinweis (Rückmeldung 16.11.). Zur Laufzeit startet der Auftrag
  dann nicht, und der Schritt nimmt `bei_fehler`. Dasselbe gilt beim Entziehen einer Freigabe.

### Zustimmung durch den Upload (Plan 2026-11-20, P3)

Ein Auftragsschritt kann das Feld **`zustimmung`** tragen (Studio „Zustimmung zum Start“):
`freigabe` (oder leer, Vorgabe) = Freigabe-Box wie oben; **`upload`** = der Klick „In edu-sharing
ablegen und erschließen“ im Upload-Feld davor ist die Zustimmung zum Ablegen **und** zum Metadaten-Flow. Dann
startet der Chatbot nach der Vorschau des MCP im selben Zug mit der Bestätigung (Schlüssel des ersten
Teils, Stapel aus den freigegebenen Argumenten — derselbe Stand wie Box + „Freigeben“), ohne Box. Für
vorhandene Inhalte bleibt es bei Rückfrage und Freigabe-Box.

- **Nur der Metadaten-Flow:** `zustimmung: upload` gilt nur für `edusharing.chatbot/node-metadata-write`
  mit „Flow schreibt ins Repository“ (`repo_schreibt`); jeder andere Flow zeigt die Box.
- **Bedingungen, alle nötig** (`services/ablauf/upload_zustimmung.py`): persönliche WLO-Anmeldung; ein
  Teil `ablage` mit `erschliessen: true` (das Häkchen war gesetzt und der Server hielt es fest);
  `ablage.block_id` ist der Upload-Block, den **dieser Lauf** zuletzt beantwortet hat (nur eine fertige
  WLO-Ablage ohne Abbruch bindet den Lauf); `ablage.aufrufer` ist die Marke des Aufrufers dieses Zugs;
  die `node_ids` sind nicht leer und stehen alle in `inhalte` dieser Ablage mit `stand: stored` und
  `neu: true` (nicht in `frueher`); die Vorschau des MCP meldet keine Probleme und deckt nur diese
  Knoten. Der Server liest dafür den **gespeicherten** Teil, nicht einen im selben Zug geschriebenen.
- **Sonst Freigabe-Box (fail closed):** fremde oder ältere Knoten, ohne Häkchen, andere Person,
  abgemeldet, Direktstart ab dem Auftrag oder ein Upload im freien Chat (dort hat der Lauf keinen
  Upload-Block), ein abgelaufener Vorschau-Schlüssel, Probleme in der Vorschau. Lehnt der MCP die
  Bestätigung ab, gilt der Ersatzweg wie nach „Freigeben“.
- **Einmal:** Nach einem Start ohne Box ist der Upload-Block verbraucht. Kommt an einem solchen Schritt
  die Box, löst sie die Bindung ebenfalls — die Box ist dann der einzige Weg. Nur ein
  **vorübergehender** Ausfall (zurück an die Frage bzw. `bei_fehler`) lässt die Bindung stehen.
- **Vermerk:** Der Lauf trägt nach einem Start ohne Box `auftrag_zustimmung: upload`; das Log sagt
  „Auftrag ohne Box gestartet: Zustimmung durch Upload (Ablauf …, Schritt …, Lauf …)“ — ohne nodeIds,
  Schlüssel oder Kennung einer Person.
- **Prüfung:** `zustimmung: upload` braucht `repo_schreibt`, den Metadaten-Flow, die Knotenliste
  (`aufteilen.argument`, sonst `node_ids`) als `{$teil: ablage, liste: inhalte, …}` und einen
  `ui_upload`-Schritt, von dem aus der Auftrag erreichbar ist — dann entfällt der Befund
  `auftrag_rueckfrage`, sonst meldet sie `zustimmung_upload`. Den Teil `ablage` schreibt nur der Server
  (`/api/ui/ablage/*`): Ein Schritt, der ihn füllen will (`schreibt` außer am Modul, `agent.ausgabe`,
  `freitext.schreibt`), ergibt `ablage_reserviert`.
- Damit der Upload-Schritt das Häkchen zeigt, setzt er `erschliessen` ausdrücklich
  (`docs/ui-module.md`); der Ablauf verzweigt danach auf `teil.ablage.erschliessen` (Beispiel
  `erschliessen_weg` in „Themenbaum erstellen“).

### Eigene Gliederungsdatei aus WLO löschen (Plan 2026-11-20, Paket H)

Legt die Person eine reine Gliederungsdatei (Rolle „Gliederung“, etwa einen Lehrplan) über das
Upload-Feld in WLO ab, liegt sie danach in ihrem persönlichen Bereich. „Themenbaum erstellen“ fragt
deshalb nach dem Entwurf: „Die Gliederungsdatei „…“ liegt in deinem persönlichen Bereich in WLO.
Behalten oder aus WLO löschen?“ — Knöpfe **„In WLO behalten“** und **„Aus WLO löschen (nicht
rückgängig)“**. Gelöscht wird über das MCP-Werkzeug `wlo_delete_own_content` (MCP ab 1.6.0), und nur
nach der Freigabe in der Vorschau-Box (wie jedes schreibende Werkzeug, Paket S) — **nie** über die
Zustimmung des Uploads.

- **Bausteine:** der Dienst `gliederung_in_wlo` (liest nur; schreibt den Teil mit `dateien: [{node_id,
  name}]` und sagt den Satz mit den Dateinamen selbst; ohne Datei scheitert er → `bei_fehler`, keine
  Frage), die Frage mit den zwei Knöpfen, der `werkzeug`-Schritt `wlo_delete_own_content` mit
  `freigabe` und `nodeIds: {$teil: gliederung_wlo, liste: dateien, feld: node_id}`, danach der Dienst
  `gliederung_bericht` (je Datei ein Satz: gelöscht, „bleibt in WLO: wird verwendet“, nicht von dir
  angelegt, öffentlich, nicht bestätigt …).
- **Was löschbar ist, entscheidet der Server des Chatbots** (`services/ablauf/gliederung_loeschen.py`),
  nicht der Ablauf: persönliche Anmeldung; der MCP führt das Werkzeug; der Teil `ablage` stammt aus dem
  Upload-Block, den **dieser Lauf** mit einer fertigen WLO-Ablage beantwortet hat (`wlo_upload_block` am
  Lauf — anders als bei der Zustimmung durch den Upload nicht verbraucht), vom selben Aufrufer; je
  Eintrag Rolle genau `struktur` (bestätigt; nie `beides`, nie `inhalt`), `stand: stored`, `neu: true`,
  nicht in `frueher`; höchstens 10 Dateien (mehr werden nicht angeboten). Der Löschschritt prüft das
  beim Vorlegen und beim „Freigeben“ **erneut** am gespeicherten Teil: stehen im Schritt andere
  Kennungen, wird nichts vorgelegt (`bei_fehler`).
- **Letzte Wache am Transport:** `wlo_delete_own_content` geht nur hinaus, solange der Ablauf die
  Erlaubnis für genau diese Knoten geöffnet hat (`services/mcp/eigene_loeschung.py`) — Vorschau,
  Bestätigung und „Plan fortsetzen“. Jeder andere Aufruf wird abgelehnt, ohne zu senden. Geprüft
  wird in `transport.call_tool` (dem untersten gemeinsamen Weg — ihn rufen auch die Ablage, die
  Aufträge, die Anmeldung und die Fremdwerkzeuge direkt) und davor im Client. Die Erlaubnis endet
  mit ihrem Block, auch für Aufgaben, die in ihm gestartet wurden.
- **Nie für die KI:** das Werkzeug steht im Katalog (Bestätigung, Plan, Argumentmodell), aber in keinem
  Angebot — weder der Agent noch ein Muster bekommt es, auch nicht ein KI-Schritt eines Ablaufs
  (`write_confirm.NUR_IM_ABLAUF`; Studio → Werkzeuge nennt den Grund). `wlo_delete_content` und das
  Löschen von Sammlungen bleiben in Abläufen gesperrt (R-E1).
- **Der Server des MCP prüft je Knoten noch einmal** (eigen, im persönlichen Bereich, unbenutzt, nicht
  öffentlich, kein Ordner, keine Sammlung, keine Verknüpfung) — in der Vorschau und unmittelbar vor
  dem Löschen. Ist nichts löschbar, kommt keine Box; der Bericht nennt je Datei den Grund.
- **Prüfung:** ein Schritt mit `wlo_delete_own_content` braucht `freigabe` und einen Ersatzweg
  (`bei_fehler`) — dann genügt das statt der Voraussetzung `anmeldung` (ohne Anmeldung legt er nichts
  vor); jedes andere schreibende Werkzeug braucht die Voraussetzung weiter. Für den Direktstart der KI
  zählt der Schritt nicht als ungefragtes Schreiben, wenn auf jedem Weg direkt davor eine Frage steht,
  die auch „behalten“ zulässt. Knöpfe zum Löschen sagen, was geschieht (`knopf_nichtssagend`).
- **Ohne MCP 1.6.0** (oder abgemeldet, ohne eigenen WLO-Upload): keine Frage, der Ablauf endet wie
  bisher.

Nach dem Review (Plan „H-Review behoben“, 2026-11-21):

- **Gefragt wird nur, wenn der Löschschritt auch vorlegen könnte** — nicht, wenn das Werkzeug im
  Studio ausgeschaltet ist (`werkzeuge_aus`), die Einbettung nur lesen lässt oder das Schreibrecht
  fehlt (`Umgebung.vorlegbar`, dieselbe Prüfung wie beim Vorlegen). Kann der Schritt nach „Aus WLO
  löschen“ doch nicht vorlegen (abgemeldet, inzwischen ausgeschaltet), sagt der Lauf: „Ich konnte
  das Löschen nicht vorbereiten – es wurde nichts gelöscht, alles liegt weiter in WLO.“ — nie still
  zum Ende.
- **Nur der Knopf bestätigt das Löschen.** „Ja, so ausführen“ unter der Vorschau (an sie gebunden,
  S1) ist der einzige Weg; ein getipptes „ja“ löscht nichts — die Vorschau erscheint erneut mit dem
  Satz „Zum Löschen bitte den Knopf unter der Vorschau drücken.“ Kein Modell urteilt darüber.
- **„In WLO behalten“** steht in der Box neben „Ja, so ausführen“ und „Ablauf abbrechen“, und nach
  einem Nein neben „Vorschau erneut zeigen“: der Lauf geht ohne Löschen zum Ende. Die Box lädt an
  diesem Schritt nicht zu Änderungen ein (es gibt keine) — auch die Sätze nach einem alten Chip
  nennen dort den Knopf statt „schreib es mir“. Der Knopf gilt der Vorlage, zu der er gezeigt
  wurde (er trägt ihre Kennung): nach „Vorschau erneut zeigen“ oder einem neuen Lauf sagt der
  alte Knopf „Diese Wahl gilt nicht mehr“, und der Lauf wartet weiter.
- **Steht die Bindung beim Drücken des Knopfs nicht mehr** (der MCP führt das Werkzeug nicht mehr,
  die Ablage hat sich geändert), wird nichts gesendet: „Das Löschen wurde nicht ausgeführt – es
  wurde nichts gelöscht. Grund: …“; der Lauf wartet weiter.
- **Der Bericht behauptet nur, was der Server gesagt hat:** „bleibt in WLO“ nur bei `status: kept`;
  fehlt der Eintrag einer Datei oder ist der Status unbekannt, heißt es „nicht bestätigt – sieh
  bitte in WLO nach“. Scheitert „Plan fortsetzen“ nach einem ersten Abschnitt, nennt der Bericht,
  was dieser schon gelöscht hat, und alles andere „nicht bestätigt“.
- **Auch der Teil `strukturdokument` folgt:** nannte er eine gelöschte Datei als lesbares
  Strukturdokument (`quelle: wlo`), schreibt der Lauf ihn ohne sie neu.
- **Gelöschte Knoten** stehen im Teil `ablage` danach mit `stand: geloescht` — kein Schritt
  behandelt sie mehr als abgelegt.
- **Leiste:** die zwei möglichen Halte am Schluss zählt „Schritt n von m“ erst mit, wenn die Frage
  wirklich kommt (ein Dienst mit `bei_fehler` zum Ende entscheidet das erst im Lauf).

### Der Bestätigungs-Chip gehört zu seiner Vorschau (S1 und S1-Review, Plan 2026-11-20)

Gilt für jede Schreib-Vorschau mit Abnahme: den `werkzeug`-Schritt mit `freigabe`, die schreibenden
Werkzeuge der KI im Chat und die Vorschau eines Plans (Sammlungsbaum, Massen-Aufnahme). Die
Freigabe-Box eines Auftrags war schon gebunden (`ablauf_auftrag_freigeben` mit `id`).

- **Jede offene Abnahme trägt eine zufällige Kennung** (`_pending_write.id`). Sie entsteht in
  `domain/write_confirm.remember_pending` — der einen Stelle, durch die jede Vorschau geht. Eine neu
  vorgelegte Vorschau („Vorschau erneut zeigen“, Schlüssel abgelaufen, Nachbesserung) ist eine neue
  Abnahme mit neuer Kennung.
- **„Ja, so ausführen“ ist eine Direkt-Aktion** (`abnahme_bestaetigen` mit `{"id": …}`,
  `domain/abnahme_chip`), kein gewöhnlicher Text mehr. Beschriftung und Blase im Verlauf bleiben
  „Ja, so ausführen“. Im Chip stehen weder Schlüssel noch Angaben; die Kennung ist kein Geheimnis
  und kein Recht — sie sagt nur, welche Vorschau gemeint ist.
- **Eingelöst wird per Chip nur**, wenn alles zutrifft: dieselbe Person wie bei der Vorschau, eine
  Abnahme ist offen, ihre Kennung ist die des Chips, die Frist läuft noch, Schreibrecht, Werkzeug
  und Einbettung erlauben es wie bisher — und bei einem Lauf wartet er noch auf genau diese Vorlage.
  Ohne Sprachmodell.
- **Passt die Kennung nicht** (der Chip einer älteren Vorschau, aus einem zweiten Fenster,
  vorgemerkt und verspätet, ohne Kennung): geschrieben wird nichts. „Diese Vorschau gilt nicht mehr
  — mit diesem Klick wurde nichts ausgeführt.“ Ist eine andere Abnahme offen, steht ihre Vorschau
  erneut darunter, mit ihrem eigenen Chip — nie der Chip ohne die Vorschau, und nur über der
  GANZEN Vorschau: die gemerkte Kopie ist bei 4000 Zeichen gedeckelt; ist sie gekürzt, fällt die
  Abnahme, und es bleibt beim Satz (die Person sähe die Vorschau hier womöglich zum ersten Mal).
  Ist keine mehr offen (verworfen; abgelaufen), bleibt es beim Satz; wartet ein Lauf auf seine
  Freigabe, steht „Vorschau erneut zeigen“ darunter. Der Zug endet dort und erreicht nie die KI.
- **Derselbe Klick noch einmal** (der zweite Klick eines Doppelklicks; oder das Widget überträgt
  den Zug neu, weil die Verbindung vor der Annahme abbrach): „Das ist schon verarbeitet – das
  Ergebnis steht oben; sieh bei Bedarf in WLO nach.“ Nichts wird zweimal ausgeführt. Der Server
  merkt sich dafür Kennung und Zeitpunkt der zuletzt verbrauchten Abnahme für die Dauer der Frist
  (`_abnahme_zuletzt` in der Sitzung — weder Schlüssel noch Angaben). Nach „WLO ist gerade
  ausgelastet“ gilt die Abnahme nicht als verbraucht (es lief kein Aufruf): ein späterer alter
  Klick heißt dann „gilt nicht mehr“, nicht „schon verarbeitet“.
- **Der Chip-Zug trägt genau die Beschriftung des Chips** als Nachricht (deutsch oder englisch).
  Mit anderem Text ist es kein Chip: der Zug läuft als gewöhnliche Nachricht durch die
  Sicherheitsprüfung, die offene Abnahme fällt. Ebenso neben einer Modul-Antwort im selben Zug.
- **Die getippte Zustimmung** („ja“, „mach das“) bleibt der bewusste Tastaturweg mit den bisherigen
  Regeln (kurz, ohne Vorbehalt; sonst urteilt die Zustimmungsprüfung). Steht im Satz ein Buchstabe
  außerhalb der Wortlisten (kyrillisch, griechisch, chinesisch, arabisch, Akzente — „ok нет не
  надо“), ist er keine glatte Zustimmung; dann urteilt die Zustimmungsprüfung. Sie trägt keine
  Kennung und gilt der Abnahme, die offen ist. Offen ist nur die Vorschau der direkt vorigen
  Antwort: jeder andere Zug der Person (Nachricht, Knopf, Modul-Antwort) und jede sichtbare
  ungefragte Antwort verwirft sie. **Nicht gebunden** ist damit: ein „ja“, das in einem zweiten
  Fenster getippt wird, und ein „ja“, das abgeschickt wird, während eben eine neue Vorschau
  erscheint.
- **Text, den ein Klick auf eine Schnellantwort sendet, stimmt nie zu** — „Ja, bitte“ oder „Okay“
  unter einer älteren Blase, ein vom Modell vorgeschlagener Chip, ein Chip der Gastseite. Das
  Widget kennzeichnet jeden solchen Zug (`environment.eingabe: "chip"`); der Server verwirft die
  offene Abnahme dann wie nach jedem Knopf, ohne Sprachmodell. Bestätigen können also genau zwei
  Dinge: der Chip unter der Vorschau und getippter (oder gesprochener) Text.
- **Ebenso wenig stimmt zu, was nicht die Person getippt hat** (Abschluss-Review, 21.11.) — eine
  Stelle auf dem Server (`write_approval.nicht_getippt`), immer ohne Sprachmodell:
  - **Text der Gastseite** (`from_host`: `startTask`, `setHostInstruction` mit sofortigem
    Auslöser). Eine Seite kann eine Schreib-Vorschau nicht anstelle der Person bestätigen; ihr
    Auftrag verwirft die offene Vorschau wie jeder andere Zug.
  - **Ein Zug mit Tour-Signal oder Seiten-Ereignis** (Seiten-Ping; von einem alten Widget-Bündel
    auch `tour_action` — der frühere Tour-Chip und sein Tick, Plan 2026-12-11).
  - **Der Text einer Schnellantwort ohne das Merkmal** (Widget-Bündel von vor dem S1-Review, auch
    ein im Browser zwischengespeichertes; fremder Client): der Server merkt sich Abdrücke der
    Text-Chips seiner letzten drei sichtbaren Antworten (`_schnellantworten` in der Sitzung,
    höchstens 40; `services/schnellantwort_merker`) und zählt genau diesen Text als Klick. Das
    trifft auch, wer genau den Text einer eben angebotenen Schnellantwort tippt: eingelöst wird
    damit nie. **Stimmt der Text glatt zu** (ein getipptes „Ja“, wenn eine Antwort davor den Chip
    „Ja“ zeigte) **und ist das der einzige Grund**, fällt die Vorschau aber nicht mehr still
    (Bestätigungs-Review, 21.11.): sie steht noch einmal da, mit dem Satz „Bitte bestätige mit dem
    Knopf unter der Vorschau.“ und ihrem Knopf. Jeder andere Text einer Schnellantwort lässt die
    Vorschau fallen wie bisher. **Solange die Vorschau offen ist, altert für sie nichts**
    (Folgerunde, 21.11.): die offene Abnahme trägt ihre eigene Menge von Abdrücken, die nur
    wächst — alles, was das Fenster bei ihrer Vorschau kannte, und alles seither Gezeigte. Bis
    dahin löste nach „Ja“, „Ja“ der alte Chip „Okay“ ein. Die Menge endet mit der Abnahme; fasst
    sie nicht mehr alles (200 Abdrücke), bestätigt nur noch der Knopf. Der
    Bestätigungs-Chip selbst ist ein Aktions-Chip und steht nicht in der Liste: seine
    Beschriftung abzutippen stimmt weiter zu. Ein kaputter Aktions-Chip (Parameter kein lesbares
    JSON-Objekt) geht beim Klick als seine Beschriftung hinaus und steht deshalb in der Liste.
- **Die Zustimmungsprüfung liest die Normalform** (Unicode NFKC, Abschluss-Review): „ja ⓝⓔⓘⓝ“,
  „ok ₙₒ“ oder „ja №“ sind eine Absage; Absage-Zeichen (👎 ❌ ✖ ❎ 🚫 ⛔ 🛑 🙅) ebenso; Buchstaben
  als Symbol („🅽🅾“, Flaggen-Buchstaben) machen den Satz zu keiner glatten Zustimmung. Ein
  zerlegter Umlaut („u“ + Trema, etwa aus einem PDF) ist derselbe Buchstabe — auch in der
  Beschriftung des Chips.
- **Glatt ist nur, was auf der Erlaubnisliste der Zeichen steht** (Bestätigungs-Review, 21.11.):
  Buchstaben und Ziffern, Leerraum, gewöhnliche Satzzeichen (`. , ! ; : - – — …`, Anführungszeichen,
  Klammern) und wenige Zustimmungs-Zeichen (👍 ✅ ✔ ☑ 🙂 😊 👌 🆗 🙏, mit Hautton). Jedes andere
  Zeichen — ein Kreuz („ja ✕“), eine Geste („ja ✋“), ein Gesicht („ja 🤔“), „¬ja“, unsichtbare
  Zeichen (Breite null, Schreibrichtung, Tag-Zeichen) — macht den Satz „nicht glatt“: dann
  entscheidet das Sprachmodell (ein kurzer Aufruf mehr), nicht die Liste. Die Absage-Zeichen oben
  bleiben ein Veto ohne Modell. Ebenso „nicht glatt“ (Folgerunde): ein Gesicht aus Satzzeichen
  („ja :(“, „ok ;-)“) und Ziffern außerhalb von ASCII („ja ٠“, „ja ❶“); das griechische
  Fragezeichen (U+037E, sieht aus wie „;“) ist ein Fragezeichen, also ein Veto.
- **„Freigeben“ an der Box eines Auftrags gilt nur als Klick der Person** (Folgerunde): ein Zug
  der Gastseite (`from_host`) oder mit Tour- oder Seiten-Signal startet keinen schreibenden
  Auftrag — die Freigabe bleibt offen, der Satz sagt es. Dieselbe Regel wie am Bestätigungs-Chip.
- **Die Werkzeug-Schleife setzt den Schlüssel nur mit dem gespeicherten Ja-Urteil des Zugs ein**
  (Bestätigungs-Review): ohne Urteil aus dem ersten Knoten des Zugs löst sie nichts ein — die
  Erlaubnisliste über die Nachricht genügt dort nicht mehr.
- **Eine erneut gezeigte Vorschau sagt, wenn sie gekürzt ist:** konnte die Zustimmung nicht
  geprüft werden oder verlangt das Werkzeug den Knopf, steht die Vorschau aus der gemerkten Kopie
  noch einmal da — über 4000 Zeichen mit dem Zusatz „… (gekürzt)“. Die ganze Box stand direkt davor
  im Chat.
- **Kein Deckel der Schnellantworten streicht den Bestätigungs-Chip** (drittes
  Bestätigungs-Review, 21.11.): er ist ein Steuer-Knopf wie „Vorschau erneut zeigen“ und steht
  auch bei `max_count: 0` unter der Vorschau. Vorher strich ihn der Werks-Deckel 2 neben zwei
  Steuer-Knöpfen — am Löschschritt („In WLO behalten“, „Ablauf abbrechen“) fehlte der einzige
  Knopf, der dort bestätigt. Der frühere Entscheid „bei `max_count: 0` ist die Zustimmung ein
  Satz“ ist aufgehoben: getippter Text bestätigt nicht mehr überall.
- **Text-Schnellantworten, die sich der Server nicht merken konnte, zeigt er nicht** (drittes
  Bestätigungs-Review): fällt das Merken am Ende eines Zugs aus (Sperrfrist von 2 s,
  Datenbankfehler), geht die Antwort ohne ihre Text-Chips hinaus — Aktions-Chips und
  Steuer-Knöpfe bleiben. Sonst zählte ihr Klick aus einem Widget ohne Merkmal wie getippt.
- **„Plan fortsetzen“ gilt nur als Klick der Person** (drittes Bestätigungs-Review): ein Zug der
  Gastseite (`from_host`) oder mit Tour- oder Seiten-Signal setzt nichts fort; der Plan bleibt
  offen, der Knopf steht wieder da.
- **Sitzungen von vor S1** (Abnahme ohne Kennung, Frist 10 Minuten): kein Chip passt; die Person
  bekommt Satz und Vorschau neu — jetzt mit Kennung. Getippt gilt wie bisher.
- **Angaben zu groß zum Merken** (über 256 kB, kein Plan): der Chip mit passender Kennung geht wie
  das getippte Ja an die KI weiter (nur sie kann dann einlösen, über den Fingerabdruck der Angaben).

Nicht Teil von S1: „Plan fortsetzen“ (schon eine Direkt-Aktion; setzt den einen offenen, bereits
freigegebenen Plan der Person fort) und die Wahl-Chips eines Ablaufs (an Ablauf und Schritt
gebunden, nicht an den Lauf — `docs/offene-befunde-und-todo.md` §1).

### Warten auf den Flow (Paket K, E16/E17)

Der Lauf hält am Auftragsschritt (`wartet_auftrag`). `ui_fortschritt` fragt selbst in wachsenden
Abständen nach (`POST /api/ui/auftrag/stand`, über `wlo_flow_status`) und zeigt „12 von 40 fertig“,
gescheiterte getrennt („2 von 5 fertig, 1 fehlgeschlagen“).

- **`warten`** am Schritt: `frei` (oder leer) — das Gespräch geht weiter. `gesperrt` — solange der
  Auftrag läuft, nimmt das Widget nur drei Knöpfe an:
  - **„Stand prüfen“**: fragt den Stand; ist der Flow fertig, geht es mit dem nächsten Schritt weiter.
  - **„Später weitermachen“**: Der Lauf bleibt wartend, der Auftrag läuft weiter, die Sperre ruht
    für diese Sitzung. Der Satz nennt die Frist: „Das geht bis {datum}.“ Die Frist ist die frühere
    von Vorgangsablauf (Studio, wartend 8–30 Tage) und Start des Jobs plus 30 Tage. Zurück führt
    „Stand prüfen“ in diesem Gespräch; wer später wiederkommt, landet beim wartenden Lauf. „Stand
    prüfen“ setzt die Sperre wieder, solange der Job läuft.
  - **„Auftrag abbrechen“**: bricht im Zug über `wlo_cancel_flow` ab; der Lauf endet, danach „Neues
    Vorhaben“ und „Arbeitsstand löschen“.
- Ein Start-Knopf an einem wartenden Lauf fragt erst nach („Neu starten“ oder „Stand prüfen“).
- **`unknown_job`** (etwa nach einem Neustart des MCP) ist kein Fehlschlag: Der Ablauf geht weiter zu
  `lesen`, die Ergebnisse stehen an den Datensätzen.
- Die Person liest nur Zahlen („n Materialien erschlossen, m nicht“), nie die jobId.

### Kestra-Flows freigeben (Paket KF)

Auf der Seite „Abläufe“ steht unter der Liste der Abschnitt **„Kestra-Flows freigeben“**
(`01-base/kestra-flows`). Dort trägt die Redaktion die Flows ein, die ein Auftragsschritt starten
darf (`namespace/flowId`). Die Änderung wirkt ohne Neustart.

- **Vorschläge:** die aktiven Flows, die die b-api für den Schlüssel der Anlage meldet
  (`GET /api/v1/jobs/flows`, `B_API_KEY`, 5 Minuten zwischengespeichert). Freitext geht auch.
- **Obergrenze:** Ist `B_API_JOBS_FLOWS` gesetzt, wirken nur Flows aus dieser Liste. Ist im Studio
  nichts freigegeben, gelten ihre Flows wie vor dem Paket.
- **Werksvorgabe (16.11.):** Ist weder im Studio etwas freigegeben noch `B_API_JOBS_FLOWS`
  gesetzt, gilt `edusharing.chatbot/node-metadata-write`. Ab Werk nutzt ihn der Ablauf
  „Themenbaum erstellen“ (Schritt `metadaten`).
  - Sie steht im Code (`auftraege/client.WERKSVORGABE`), nicht im Seed. Ein Seed-Eintrag wirkte
    als Studio-Liste und nähme einer Anlage mit gesetzter Variable alle anderen Flows.
  - Wer die Variable setzt und den Ablauf nutzen will, nimmt den Flow dort auf.
- **Start-Pfad:** Leer heißt Vorgabe `/api/v1/jobs/flows/{flow}`. Aufträge sind an, sobald
  ein Flow wirksam freigegeben ist. Der Start-Pfad gilt nur für den Direktweg der b-api.
- **Über den MCP** (Schritte mit `repo_schreibt`) gilt dieselbe Freigabe; zusätzlich hält der MCP
  die Liste `WLO_BAPI_FLOWS` (nur Einschränkung, `node-metadata-write` ab Werk startbar). Die
  Vorschläge kommen weiter über `B_API_KEY` (das Studio hat keine Person); ohne ihn schlägt der
  Katalog die Werksvorgabe vor.
- **Datenschutz:** Eingaben und Ausgaben liegen bei Kestra 30 Tage im Klartext. Nur Flows
  freigeben, deren Eingaben dort liegen dürfen. Das gilt auch für die Werksvorgabe: Die
  erzeugten Metadaten privater Dateien liegen 30 Tage bei Kestra.
- **„Davon: schreiben ins Repository“ (Paket G, Plan 2026-11-20):** eine zweite Liste
  (`kestra.schreibende_flows`) mit den freigegebenen Flows, die im Repository etwas ändern.
  - Wirksam ist die Liste im Code (`SCHREIBENDE_FLOWS`, ab Werk `node-metadata-write`) **und** die
    Kennzeichnung im Studio (`auftraege/client.schreibende_flows`). Die Code-Liste ist die
    Mindestmenge; sie lässt sich im Studio nicht abwählen.
  - Ein Auftragsschritt mit einem so gekennzeichneten Flow braucht „Flow schreibt ins
    Repository“ (`repo_schreibt`), sonst meldet es die Prüfung, und der Ablauf lässt sich nicht
    speichern.
  - **Beim Start erzwungen** (Review F/G, G1): Ein Schritt ohne den Vermerk startet einen
    schreibenden Flow nicht. Der Chat sagt es (`auftragOhneVermerk`), das Log nennt Ablauf und
    Schritt, und der Schritt nimmt `bei_fehler`. Das greift, wo die Prüfung beim Speichern eine
    Lücke hat: Wiederherstellen, Werksabgleich und `import-config` prüfen einen Ablauf gegen die
    Kennzeichnung des Bestands, nicht gegen die des Satzes, und den Wächter der Freigabe (unten)
    gar nicht. Beide Prüfungen gegen Satz und Bestand zusammen zu rechnen,
    ist nicht gebaut: Der Satz kann Abläufe ersetzen, ergänzen oder (im Modus „exakt“) entfernen,
    und die Prüfung kennt den Modus nicht.
  - **Die Kennzeichnung gibt nichts frei.** Sie ist eine Angabe der Redaktion; der Chatbot sieht
    nicht in den Flow. Ein schreibender Flow, der nicht gekennzeichnet ist, startet über den
    Direktweg ohne Freigabe-Box.
  - **Was sich kennzeichnen lässt** (Review F/G, G2): ein Flow aus „Freigegebene Flows“. Ist die
    Liste leer, ein Flow aus der Freigabe des Servers (`B_API_JOBS_FLOWS`, ohne sie die
    Werksvorgabe). Geprüft wird beim Speichern (`config_guards`), auch bei einem Satz Bereiche;
    die Abweisung steht am Feld. Vorgeschlagen werden die wirksam freigegebenen Flows.
  - Startet ein eingeschalteter Ablauf den Flow noch ohne den Vermerk, weist das Speichern der
    Freigabe ab und nennt die Abläufe. Das prüft nur das einzelne Speichern.
  - Die Zustimmung durch den Upload-Klick (`zustimmung: upload`) hängt nicht daran. Sie gilt
    weiter nur für `node-metadata-write`.

**Ein neuer Flow, die ganze Kette** (jede Stufe schränkt nur ein, keine erweitert):

1. **b-api (Admin):** der Flow trägt die Labels `bapi.expose` und `bapi.scopes` und den Input
   `bapi_token`; der Schlüssel des Repositorys hat die Rolle für den Flow (`JOBS` bzw.
   `JOB_RUN_…`), bei schreibenden Flows dazu `EDU_SHARING_REPO_WRITE` (`b-api-betrieb.md` §3).
2. **WLO-MCP (MCP-Team):** der Flow steht in `WLO_BAPI_FLOWS`. Ohne die Variable ist nur
   `node-metadata-write` startbar. Das betrifft Schritte mit `repo_schreibt`; ein lesender Flow
   geht den Direktweg der b-api und braucht den Eintrag nicht.
3. **Studio, „Kestra-Flows freigeben“:** den Flow in „Freigegebene Flows“ eintragen
   (`B_API_JOBS_FLOWS` ist die Obergrenze) und, wenn er schreibt, in „Davon: schreiben ins
   Repository“.
4. **Ablauf:** ein Schritt `auftrag` mit dem Flow, bei einem schreibenden Flow mit „Flow schreibt
   ins Repositorium“ und einer Rückfrage direkt davor.

