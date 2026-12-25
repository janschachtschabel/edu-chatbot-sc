# Anleitung: Abläufe für BOERDi schreiben

Du schreibst einen **Ablauf** für BOERDi, den Chatbot von WirLernenOnline (WLO), als YAML-Datei.
Ein Ablauf führt eine Person Schritt für Schritt durch eine Aufgabe: Fragen mit Knöpfen, Texte,
UI-Module im Chat, Dienste, WLO-Werkzeuge, ein Abschnitt mit der KI und lange Aufträge (Kestra).
Die Redaktion importiert deine Datei im Studio unter **Abläufe → YAML importieren**. Dort wird sie
geprüft; sie ist danach **ausgeschaltet**, bis die Redaktion sie getestet und eingeschaltet hat.

Liefere **eine** YAML-Datei (höchstens 300 000 Zeichen): nur Schlüssel aus dieser Anleitung,
keine erfundenen Felder, keine erfundenen Module, Werkzeuge oder Flows. Keine YAML-Anker und
-Verweise (`&`, `*`) — der Import lehnt sie ab; schreib jeden Wert aus. Was es in dieser Installation gibt, steht im zweiten Teil
(„Katalog dieser Installation“). Schreib die Texte auf Deutsch (`de`) und Englisch (`en`).

## 1. Aufbau eines Ablaufs

```
id: kleinbuchstaben_mit_unterstrich     # Kennung: ^[a-z][a-z0-9_]{0,39}$, nicht „katalog“
titel: {de: "…", en: "…"}               # bis 120 Zeichen; die KI sieht ihn im Angebot
beschreibung: "…"                       # bis 600 Zeichen, für die Redaktion und die KI
wann: ["…"]                             # bis 5 Sätze: wann der Ablauf passt (für die KI)
nicht_wann: ["…"]                       # bis 5 Sätze: wann er nicht passt
aktiv: false                            # immer false liefern
ausloeser: [...]                        # wie er startet (Abschnitt 3)
voraussetzungen: []                     # anmeldung, dokument_lesen
start: [...]                            # nur für Startdaten der Gastseite (Abschnitt 3)
schritte: [...]                         # 1 bis 60 Schritte (Abschnitt 2)
tests: [...]                            # Testfälle (Abschnitt 8), empfohlen
```

Felder des Ablaufs:

- `id`, `titel`, `beschreibung`, `wann`, `nicht_wann` — wie oben.
- `aktiv` — liefere `false`. Der Import schaltet ohnehin aus.
- `voraussetzungen` — `anmeldung` (die Person muss bei WLO angemeldet sein; nötig für alles, was
  in WLO schreibt, und für Aufträge) und `dokument_lesen` (die Person darf Dokumente im Chat lesen
  lassen).
- `endet_bei_text` (`true`) — getippter Text, den ein wartender Schritt nicht nimmt, beendet den Lauf
  still; die Nachricht geht an den Chat. Für Führungen. Sonst weglassen.
  Einen Chip unter der Begrüßung oder auf einer Seite, der den Ablauf startet, legt die Redaktion
  im Studio an („Begrüßung“ bzw. „Seitenkontext“, Art Ablauf) — nicht im Ablauf. Er braucht einen
  Auslöser `knopf`, `agent` oder `seite` und keine Pflichtfelder in `start`.
- `start` — Felder der Startdaten (Abschnitt 3).
- `schritte`, `ausloeser`, `tests` — siehe unten.

Schritte laufen **in der Reihenfolge der Liste**. Ein Schritt springt nur woandershin, wenn er es
sagt (`weiter`, `bei_fehler`, das `ziel` einer Schnellantwort). Jeder Weg muss bei einem
`ende`-Schritt ankommen; ein Lauf darf nicht ohne Text enden.

## 2. Schritte

Jeder Schritt hat `id` (Form wie die Kennung, eindeutig im Ablauf) und `typ`. Felder, die nicht zum
Typ gehören, lässt du weg.

| `typ` | Was er tut | Wichtige Felder |
|---|---|---|
| `nachricht` | Zeigt einen Text, auf Wunsch mit Schnellantworten oder Freitext; dann wartet er. | `text`, `optionen`, `freitext`, `schreibt`, `mehrfach`, `text_antworten`, `kein_treffer`, `synonyme_im_satz`, `weiter` |
| `modul` | Zeigt ein UI-Modul im Chat (Formular, Auswahl, Upload, Entwurf …); wartet auf die Antwort, wenn das Modul fragt („wartet auf die Antwort“ im Katalog). | `modul`, `daten`, `text`, `optionen`/`freitext` (nur bei Modulen, die nur anzeigen), `weiter`, `bei_fehler` |
| `werkzeug` | Ruft einen Dienst (ohne Sprachmodell) oder ein lesendes WLO-Werkzeug; das Ergebnis wird ein Teil. Ein schreibendes WLO-Werkzeug nur mit `freigabe`. | `werkzeug`, `argumente`, `schreibt`, `freigabe`, `weiter`, `bei_fehler` |
| `verzweigung` | Wählt den nächsten Schritt nach Regeln. Zeigt nichts. | `weiter` (Liste von Regeln) |
| `agent` | Ein Abschnitt, in dem die KI mit genau den genannten Werkzeugen mit der Person arbeitet. | `text`, `agent`, `weiter`, `bei_fehler` |
| `auftrag` | Startet einen Kestra-Flow über die b-api (lange Arbeit, etwa Erschließen, Umwandeln). | `flow`, `argumente`, `text`, `warten`, `repo_schreibt`, `zustimmung`, `dateien_holen`, `aufteilen`, `schreibt`, `weiter`, `bei_fehler` |
| `seite` | Führt per Chip auf eine Seite der Webseite (Führungen). | `url`, `label`, `text`, `ankunft`, `abweichung`, `umsehen`, `text_erneut`, `weiter` |
| `ende` | Schlusssatz; der Lauf ist fertig. | `text`, `ausstieg` |

Alle Felder eines Schritts:

- `text` — je Sprache (`{de: …, en: …}`); bei `modul` der Satz über dem Modul, bei `agent` der
  Satz beim Eintritt, bei `auftrag` der Satz beim Start. Markdown ist erlaubt (Links
  `[Text](https://…)`, **fett**, Listen). Platzhalter siehe Abschnitt 5.
- `weiter` — der nächste Schritt (eine Kennung) oder, bei `verzweigung`, eine Liste von Regeln.
  Ohne `weiter` geht es zum folgenden Schritt der Liste.
- `bei_fehler` — wohin es geht, wenn das Modul, das Werkzeug, die KI oder der Auftrag scheitert
  (oder ohne Anmeldung). Gib es bei jedem `werkzeug`, `auftrag` und `agent` mit `ausgabe` an und
  führe zu einer `nachricht` mit Ausweg (nochmal versuchen / ohne weiter / beenden).
- `modul` — Name eines UI-Moduls (Katalog). `daten` — seine Daten bzw. Parameter (siehe Katalog;
  bei Modulen mit Dienst die Parameter des Dienstes). `daten` sind **einsprachig** (einfache Texte,
  kein `{de: …, en: …}`) und müssen genau dem Schema im Katalog folgen — Pflichtfelder, Grenzen,
  keine weiteren Felder.
- `werkzeug` — Name eines Dienstes oder WLO-Werkzeugs (Katalog). `argumente` — seine Argumente.
- `schreibt` — Name des Teils, in den das Ergebnis geht (`werkzeug`, `auftrag`). An einer
  `nachricht` mit `optionen`: die Beschriftung der gewählten Option wird dieser Teil (Text).
- `freigabe` — je Sprache der Satz über der Vorschau eines **schreibenden** WLO-Werkzeugs. Ohne ihn
  ist ein schreibendes Werkzeug verboten. Der Schritt zeigt die Änderung und wartet, bis die Person
  „Ja, so ausführen“ drückt; „Nein“ geht zu `bei_fehler`.
- `optionen` — Schnellantworten (Abschnitt 4).
- `freitext` — `{ziel: <schritt>, schreibt: <teil>}`: getippter Text wird der Teil, dann geht es
  zu `ziel`.
- `text_antworten` — bis 3 Chips hinter den Optionen, die wie getippter Text zählen (etwa „Bin mir
  nicht sicher“). Nur an `nachricht` mit `optionen` und `kein_treffer`, ohne `freitext`.
- `kein_treffer` — je Sprache der Hinweis, wenn getippter Text keine Option trifft (einmal je
  Schritt, dann mit denselben Chips). Nur mit `optionen` und ohne `freitext`
  (außer mit `synonyme_im_satz`).
- `synonyme_im_satz` (`true`) — `synonyme` treffen auch als ganzes Wort mitten im Satz (nicht hinter
  einer Verneinung). Für Fragen, die einen Satz einer Option zuordnen.
- `mehrfach` (`true`) — Mehrfachauswahl an einer `nachricht` (Abschnitt 4): die Person wählt
  eine oder mehrere Optionen; `schreibt` wird eine Liste der Beschriftungen.
- `agent` — der Rahmen des KI-Abschnitts (Abschnitt 6).
- `flow`, `warten`, `repo_schreibt`, `zustimmung`, `dateien_holen`, `aufteilen` — Aufträge
  (Abschnitt 7).
- `url`, `label`, `ankunft`, `abweichung`, `umsehen`, `text_erneut` — Führungen (Abschnitt 9).
- `ausstieg` (`true`) — an einem `ende`: hier steigt die Person aus. Einige Züge lang startet derselbe
  Ablauf nicht wieder von selbst; die Antwort bietet „Doch mit Ablauf“.

### Verzweigung (`weiter` als Liste)

Die erste passende Regel gilt; `sonst` steht zuletzt. Jede Regel hat **eine** Bedingung und `dann`:

- `wenn_teil` (`wenn_teil: <teil>`) — der Teil ist da.
- `wenn_gewaehlt` (`wenn_gewaehlt: <id>`) — die zuletzt gewählte Option bzw. Wahl eines Moduls (etwa die `id` einer
  Möglichkeit von `ui_entscheidung`).
- `wenn_wert` (`{quelle: teil.<name>.<pfad>, vergleich: …, wert: "…"}`) — `vergleich` ist `gleich`,
  `enthaelt`, `vorhanden`, `leer`, `groesser` oder `kleiner` (Zahl). `wert` darf selbst eine Stelle
  sein (`"{teil.x.y}"`); fehlt sie, greift die Regel nicht.
- `wenn_seite` (`["/pfad*"]`) — die Seite der Person passt (Führungen).
- `sonst` (`sonst: <schritt>`) — zuletzt, ohne `dann`.

Eine `verzweigung` nur mit `[{sonst: x}]` springt einfach weiter — so überspringt der normale Weg
einen Fehlerweg, der in der Liste dahinter steht.

## 3. Auslöser und Startdaten

`ausloeser` ist eine Liste. Jeder Eintrag hat `art`:

- `knopf` — eine Direktaktion; das Studio, die Leiste „Abläufe“ und Links starten ihn.
- `text` — `wendungen`: 1 bis 10 Wendungen, je 4 bis 80 Zeichen (Teilzeichenketten, keine
  regulären Ausdrücke, ohne Groß/Klein). Kommt eine in der Nachricht vor, startet der Ablauf. Wähle eindeutige Wendungen
  („themenbaum erstellen“), nicht „hilfe“.
- `agent` — die KI darf den Ablauf anbieten (nach `titel`, `wann`, `nicht_wann`). `modus`:
  `vorschlagen` (Vorgabe: ein Knopf unter der Antwort) oder `direkt` (startet von selbst — nur für
  Abläufe, die nichts schreiben).
- `modul` — die Antwort des Moduls `modul` startet den Ablauf, wenn sie den Teil `wenn_teil`
  bringt. Der Ablauf braucht dann selbst einen `modul`-Schritt mit diesem Modul; er beginnt beim
  Schritt danach (die Antwort liegt schon vor).
- `extern` — die Gastseite startet den Ablauf (`startAblauf(id, daten)` bzw. Attribute
  `ablauf-start`/`ablauf-start-daten`), mit Startdaten nach `start`.
- `seite` — `muster` (Pfadmuster wie `/fachportale/*`): passt die Seite, bietet das Widget den
  Ablauf unter der Begrüßung an.

`start` (nur mit `extern` oder `agent`): bis 10 Felder mit `name` (`^[a-z][a-z0-9_]{1,29}$`),
`typ` (`text`, `nodeid`, `zahl`, `ja_nein`), `pflicht`, `beschreibung` (je Sprache, bis 200
Zeichen) und bei `text` `max_zeichen` (bis 500). Im Text liest `{start.<name>}` ein Feld; als
Argument `{$teil: start, pfad: <name>}`.

## 4. Schnellantworten

`optionen` an `nachricht` oder an einem `modul`, das nur anzeigt (ein fragendes Modul wie
`ui_entscheidung` wartet selbst auf seine Antwort — daneben keine Schnellantworten), höchstens 12.
Mit ihnen wartet der Schritt, und die Wahl springt direkt zu `ziel`:

```
optionen:
  - {id: ja, label: {de: "Ja, Entwurf erstellen", en: "Yes, create a draft"}, ziel: entwurf}
  - {id: nein, label: {de: "Nein, danke", en: "No, thanks"}, ziel: ende, synonyme: [nein, später]}
```

- `id` — Kennung, eindeutig im Schritt; `label` — je Sprache, bis 60 Zeichen, eindeutig.
- `ziel` — der nächste Schritt.
- `synonyme` — Wörter (3 bis 60 Zeichen), mit denen getippter Text die Option trifft.
- `verwirft` — Teile, die diese Wahl vor dem Weitergehen entfernt (etwa „Andere Datei wählen“
  verwirft `document`).

Beschrifte Knöpfe mit der Folge („In edu-sharing ablegen und erschließen“), nicht mit „OK“ oder „Weiter“ —
vor einem Schritt, der in WLO schreibt, ist das sonst ein Befund.

**Mehrfachauswahl** (`mehrfach: true`, nur an `nachricht`): der Schritt fragt mit dem Auswahlfeld
`ui_entscheidung` (Kästchen, „Eigene Antwort“ mit `freitext`, Knopf „Antworten“) statt mit Chips.
Der `text` ist die Frage des Felds (höchstens 300 Zeichen), 2 bis 8 Optionen, **alle mit demselben
`ziel`**, ohne `verwirft`, und nicht direkt vor einem Schritt, der in WLO schreibt. `schreibt` wird
eine Liste der deutschen Beschriftungen (die eigene Antwort hinten dran, wenn `freitext` denselben
Teil schreibt). Getippter Text nennt auch mehrere („Grundschule und Sekundarstufe I“). Vergleiche
eine Liste in `wenn_wert` mit `enthaelt`, nicht mit `gleich`. Ist das Modul aus, kommen Chips
(eine Wahl).

## 5. Teile, Verweise und Platzhalter

**Teile** sind die Daten eines Laufs (Namen `^[a-z][a-z0-9_]{1,29}$`). Ein Schritt schreibt einen
Teil (`schreibt`, `freitext.schreibt`, `agent.ausgabe`, Module schreiben ihre eigenen Teile, siehe
Katalog) und ein späterer liest ihn.

In `daten` und `argumente` liest ein **Verweis** einen Teil — als Wert eines Schlüssels
(`argumente: {entwurf: {$teil: draft}}`); nur die `daten` eines Moduls dürfen als Ganzes ein Teil
sein (`daten: {$teil: draft}`):

- `{$teil: draft}` — der ganze Teil.
- `{$teil: auftrag, pfad: outputs.markdown}` — eine Stelle darin (Glieder mit Punkt).
- `{$teil: ablage, liste: inhalte, wo: {stand: stored}, feld: node_id}` — eine Auswahl: die Liste
  `inhalte`, gefiltert (`wo`, bis 5 Bedingungen, genau gleich), je Eintrag das Feld `node_id`.
- `{$sprache: true}` — die Sprache der Person (`de`/`en`); nur als Argument eines `auftrag`, auf
  oberster Ebene (`argumente: {language: {$sprache: true}}`).

Fehlt ein Teil, wird das Werkzeug nicht gerufen und es geht zu `bei_fehler`. Lesende
WLO-Werkzeuge bekommen **keine** Teile (Schutz vor Abfluss) — einzige Ausnahme ist ein Startfeld
vom Typ `nodeid` bei einem Auslöser `extern` (`{$teil: start, pfad: <feld>}`). Teile gehen an
Dienste, an Module, die den Teil lesen, an schreibende Werkzeuge mit Freigabe und an Aufträge.

**Platzhalter** in `text` und `freigabe`:

- `{teil.<name>}` bzw. `{teil.<name>.<pfad>}` — ein Wert aus einem Teil (bis 200 Zeichen, ohne
  Markdown-Wirkung; fehlt er: „—“).
- `{start.<feld>}` — ein Feld der Startdaten.
- `{wahl.<teil>}` — die Beschriftung der Option, die eine `nachricht` mit `schreibt: <teil>`
  gewählt hat.

## 6. Der KI-Abschnitt (`typ: agent`)

```
- id: suchen
  typ: agent
  text: {de: "Ich suche passende Materialien.", en: "I'll look for matching materials."}
  agent:
    werkzeuge: [search_wlo_all]          # 1 bis 10: lesende WLO-Werkzeuge, UI-Module mit KI-Freigabe
    hinweis: {de: "…", en: "…"}          # bis 200 Zeichen: was die KI hier tun soll
    zuege: 3                             # 1 bis 20 Züge, dann verweist die KI auf „Weiter“
```

- `werkzeuge` — nur, was im Katalog unter „Werkzeuge für den KI-Abschnitt“ steht; nie ein
  schreibendes.
- `hinweis` — kurze Anweisung an die KI (nicht an die Person).
- `ausgabe` — der Teil, den der Abschnitt hervorbringen soll (etwa `draft`). Fehlt er bei „Weiter“,
  geht es zu `bei_fehler`.
- `zuege` — Budget an Zügen.
- `startknopf` — je Sprache eine Schnellantwort beim Eintritt (bis 60 Zeichen, kein `|`); ihr Text
  geht als Nachricht an die KI, die dann loslegt.
- `vorgaben` — je Sprache Wissen der Redaktion für die Module des Schritts (bis 2000 Zeichen),
  etwa „bei Lehrplänen Lernfelder als oberste Ebene“.
- `vorbelegen` (`true`) — Antworten dieses Laufs (Teile wie `thema`, `stufe`, `umfang`) belegen die
  Argumente von `ui_strukturentwurf` vor.
- `feste_argumente` — je Werkzeug feste Argumente, die der Server in jeden Aufruf setzt
  (`{ui_strukturentwurf: {aus_dokument: true}}`); nur UI-Module mit Dienst, nur Argumente ihres
  Schemas.

Der Schritt hat immer den Chip „Weiter im Ablauf“. **Ohne `startknopf` wartet der Schritt auf eine
getippte Nachricht — die KI legt nicht von selbst los.** Kündigt der `text` eine Aktion an, gib
einen `startknopf` dazu und formuliere den Text als Angebot („Ich kann jetzt … suchen – drück auf
„Material suchen“ oder schreib, worauf es dir ankommt.“). Nutze einen KI-Abschnitt nur, wo Gespräch
nötig ist; feste Fragen sind als `nachricht` mit `optionen` schneller, billiger und testbar.

## 7. Aufträge (Kestra-Flows)

```
- id: erschliessen
  typ: auftrag
  flow: edusharing.chatbot/node-metadata-write   # nur freigegebene Flows (Katalog)
  text: {de: "Die Dateien werden erschlossen – das dauert ein paar Minuten.", en: "…"}
  argumente:
    node_ids: {$teil: ablage, liste: inhalte, wo: {stand: stored}, feld: node_id}
    language: {$sprache: true}
  repo_schreibt: true          # der Flow schreibt ins Repositorium
  warten: gesperrt             # Eingabe gesperrt, solange er läuft
  schreibt: metadatenlauf
  bei_fehler: ohne_erschliessung
```

- `flow` — Name eines freigegebenen Flows. `argumente` — seine Eingaben.
- `warten` — `gesperrt` (nur „Stand prüfen“, „Abbrechen“, „Später weitermachen“) oder `frei`
  (das Gespräch geht weiter).
- `repo_schreibt: true` — Pflicht, wenn der Flow in WLO schreibt. Dann braucht der Ablauf
  `voraussetzungen: [anmeldung]`, und vor dem Start steht eine echte Rückfrage (eine Option, die
  nicht zum Auftrag führt) oder die Freigabe-Box.
- `zustimmung` — `upload`: der Upload-Klick „In edu-sharing ablegen und erschließen“ im selben Lauf ist
  die Zustimmung (nur für Dateien, die dieser Upload neu angelegt hat). Sonst weglassen (Freigabe-Box).
- `dateien_holen` — bis 3 Ergebnisdateien (`outputId`), die als Text unter
  `teil.<schreibt>.texte.<outputId>` lesbar werden.
- `aufteilen` — `{argument: node_ids, hoechstens: 50}`: eine lange Liste geht in mehreren Aufträgen
  nacheinander. Nicht zusammen mit `dateien_holen`.
- `schreibt` — **Pflicht:** der Teil mit dem Ergebnis.

## 8. Testfälle (`tests`)

Testfälle laufen im Studio mit dem echten Treiber, ohne KI, WLO oder Kestra. Schreib für jeden Weg
einen Testfall (bis 20):

```
tests:
  - name: Mathe für die Grundschule
    eingaben:
      - {bei: fach, option: mathe}
      - {bei: stufe, option: grundschule}
    erwartet: {status: wartet_ki, ende: suchen}
```

- `name`; `teile` (Teile vor dem Start); `werkzeuge` (Ergebnis je `werkzeug`-Schritt — der
  Schlüssel ist die **Kennung des Schritts**, nicht der Name des Werkzeugs; `null` = liefert
  nichts; reine Dienste rechnet der Test selbst; ein lesendes WLO-Werkzeug liefert Text, ein
  `pfad` in seinem Teil findet also nichts); `start` (Startdaten); `quelle`
  (`gastseite` oder `ki`); `angemeldet` (Vorgabe `true`); `ab` (ab diesem Schritt) und
  `gewaehlt`; `seite` (Seite beim Start).
- `eingaben` je wartendem Schritt (`bei`): `option`, `optionen` (mehrere, an `mehrfach`), `text`,
  `antwort` (Antwort eines Moduls, etwa `{gewaehlt: [a]}`; an `mehrfach` auch mit `freitext`), `ergebnis` (eines Auftrags oder einer Freigabe), `fehler: true`,
  `freigabe: ja|nein`, `teile` (was die KI an einem `agent`-Schritt hinterlässt), `seite`.
- `erwartet`: `weg` (die besuchten Schritte), `status` (`fertig`, `fehler`, `wartet_person`,
  `wartet_ki`, `wartet_auftrag`, `wartet_freigabe`, `wartet_wahl`, `wartet_seite`,
  `nicht_gestartet`), `ende` (letzter Schritt), `teile` (am Ende vorhanden).

Stelle Werkzeuge so nach, wie sie im Betrieb antworten — sonst prüft der Test einen Weg, den es
nicht gibt.

## 9. Führungen (`typ: seite`)

- `url` — Ziel des Chips (Pfad mit `/` oder `https://…`), `label` — Aufschrift je Sprache.
- `ankunft` — Pfadmuster: der Lauf wartet, bis die Person dort ist. Ohne `ankunft` geht er gleich
  weiter.
- `abweichung` — Hinweis je Sprache, wenn die Person woanders landet (nur mit `ankunft`).
- `umsehen` — `{muster: [...], text: {de: …}}`: Seiten, auf denen sie sich in Ruhe umsieht.
- `text_erneut` — Text, wenn der wartende Schritt auf eine Wendung hin erneut erscheint.

Pfadmuster beginnen mit `/`; `*` steht für beliebig viele Zeichen (auch `/`), sonst gibt es keine
Sonderzeichen. `/fachportale/*` trifft alle Fachportale. Höchstens 10 Muster je Liste.

## 10. Regeln für gute Abläufe

1. **Klein anfangen:** 3 bis 12 Schritte. Ein Ablauf, eine Aufgabe.
2. **Jeder Weg endet:** jede Option, jedes `bei_fehler` führt zu einem `ende` mit Text.
3. **Ausweg anbieten:** an Fragen eine Option „Abbrechen“ bzw. „Ohne … weiter“; Fehlerwege mit
   „Nochmal versuchen“.
4. **Feste Fragen statt KI:** Knöpfe, wenn die Antworten bekannt sind; `agent` nur fürs Gespräch.
   Eine Frage, deren Antwort ein Teil wird (`schreibt`), nimmt auch getippten Text an:
   `freitext` mit demselben Teil (sonst bleibt „für eine Webseite über Karate“ liegen). Ausnahmen:
   Fragen mit `kein_treffer` und Steuerfragen mit einem Ausstieg.
5. **Schreiben nur mit Zustimmung:** schreibende Werkzeuge mit `freigabe`, Aufträge mit
   `repo_schreibt` und Rückfrage, Ablauf mit `voraussetzungen: [anmeldung]`. Löschen nur eigener
   Inhalte und nur mit Freigabe.
6. **Texte für Menschen:** kurz, freundlich, du-Form, Folge der Knöpfe nennen; beide Sprachen.
7. **Keine Geheimnisse und keine personenbezogenen Daten** in Texten, Vorgaben oder Tests.
8. **Testfälle für jeden Weg**, auch für Fehlerwege.

## 11. Beispiel

Ein kleiner Ablauf ohne Anmeldung und ohne Schreiben: eine Frage mit Knöpfen und Freitext, eine
Wahl, deren Beschriftung ein Teil wird, eine Verzweigung nach der Wahl, ein KI-Abschnitt mit der
WLO-Suche, ein UI-Modul mit fertigen Daten und ein Ende.

```yaml
id: beispiel_material
titel: {de: "Beispiel: Material finden", en: "Example: find material"}
beschreibung: >-
  Fragt Fach und Stufe ab und sucht dann mit der KI passendes Material in WLO. Beispiel für
  Schnellantworten, Freitext, Platzhalter, eine Verzweigung, einen KI-Abschnitt und ein UI-Modul.
wann: [Die Person sucht Unterrichtsmaterial und will sich durch Fragen führen lassen]
aktiv: false
ausloeser:
  - {art: knopf}
  - {art: text, wendungen: [material finden lassen]}
schritte:
  - id: fach
    typ: nachricht
    text: {de: "Für welches Fach suchst du Material?", en: "Which subject do you need material for?"}
    schreibt: fach
    optionen:
      - {id: mathe, label: {de: Mathematik, en: Maths}, ziel: stufe}
      - {id: deutsch, label: {de: Deutsch, en: German}, ziel: stufe}
      - {id: abbrechen, label: {de: Abbrechen, en: Cancel}, ziel: abbruch}
    freitext: {ziel: stufe, schreibt: fach}
  - id: stufe
    typ: nachricht
    text: {de: "Und für welche Stufe?", en: "And for which level?"}
    schreibt: stufe
    optionen:
      - {id: grundschule, label: {de: Grundschule, en: Primary school}, ziel: nach_stufe}
      - {id: sek1, label: {de: Sekundarstufe I, en: Lower secondary}, ziel: nach_stufe}
      - {id: egal, label: {de: Alle Stufen, en: All levels}, ziel: nach_stufe}
    freitext: {ziel: nach_stufe, schreibt: stufe}
  - id: nach_stufe
    typ: verzweigung
    weiter:
      - {wenn_gewaehlt: egal, dann: suchen_frei}
      - {sonst: suchen}
  - id: suchen
    typ: agent
    text: {de: "Ich kann jetzt Material für {teil.fach} (Stufe {teil.stufe}) suchen – drück auf „Material suchen“ oder schreib, worauf es dir ankommt.",
           en: "I can now look for material for {teil.fach} (level {teil.stufe}) – press “Search material” or tell me what matters to you."}
    agent:
      startknopf: {de: "Material suchen", en: "Search material"}
      werkzeuge: [search_wlo_all]
      hinweis: {de: "Suche Material zu Fach und Stufe aus deinem Satz davor und zeige die besten Treffer.",
                en: "Search material for the subject and level from the sentence before and show the best hits."}
      zuege: 3
    weiter: tipps
  - id: suchen_frei
    typ: agent
    text: {de: "Ich kann jetzt Material für {teil.fach} für alle Stufen suchen – drück auf „Material suchen“ oder schreib, worauf es dir ankommt.",
           en: "I can now look for material for {teil.fach} for all levels – press “Search material” or tell me what matters to you."}
    agent:
      startknopf: {de: "Material suchen", en: "Search material"}
      werkzeuge: [search_wlo_all]
      hinweis: {de: "Suche Material zum Fach aus dem Satz davor für alle Stufen und zeige die besten Treffer.",
                en: "Search material for the subject from the sentence before for all levels and show the best hits."}
      zuege: 3
  - id: tipps
    typ: modul
    modul: ui_inhaltsrahmen
    text: {de: "Zum Mitnehmen:", en: "To take along:"}
    daten:
      titel: "Gutes Material erkennen"
      art: dokument
      markdown: |
        - Passt es zum Lernziel?
        - Ist die Lizenz frei (CC BY, CC BY-SA, CC0)?
        - Ist es aktuell und fachlich richtig?
  - id: ende
    typ: ende
    text: {de: "Viel Erfolg mit dem Material!", en: "Good luck with the material!"}
  - id: abbruch
    typ: ende
    ausstieg: true
    text: {de: "Alles klar – frag mich einfach, wenn du etwas suchst.",
           en: "All right – just ask me when you are looking for something."}
tests:
  - name: Mathe, Grundschule
    eingaben:
      - {bei: fach, option: mathe}
      - {bei: stufe, option: grundschule}
    erwartet: {weg: [fach, stufe, nach_stufe, suchen], status: wartet_ki, ende: suchen, teile: [fach, stufe]}
  - name: Freitext, alle Stufen
    eingaben:
      - {bei: fach, text: Biologie}
      - {bei: stufe, option: egal}
    erwartet: {status: wartet_ki, ende: suchen_frei, teile: [fach, stufe]}
  - name: Abbrechen
    eingaben:
      - {bei: fach, option: abbrechen}
    erwartet: {weg: [fach, abbruch], status: fertig}
```
