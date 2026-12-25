# Upload-Modul kompakt: Baum zuerst, eine Frage, ein Blick

Stand 24.12.2026, Branch `upload-kompakt` (von main `56c2ab0d`). Auftrag (Nutzer): „verbessere das datei-
und ordner uploadwidget ähnlich wie du es beim themenbaum widget gemacht hast - kompakt und gut bedienbar
soll es werden und der user soll alles gut im blick haben“. Vorbild: `ui-strukturentwurf`
(`aenderungen/2026-12-17-themenbaum-gestaltung.md`, `…-linien.md`).

**Rahmen:** nur Darstellung und Bedienung von `<boerdi-ui-upload>`. Unverändert: `manifest.json`, Antwortform,
Rollenwerte, `upload-orte.ts`, `upload-rollen.ts`, die Abläufe `upload-chat-ablauf.ts` und
`upload-uebertragen-ablauf.ts`, Backend, Seeds, Studio.

## 1 Befund

Gemessen am gebauten Modul, allein geladen, bei den Modulbreiten der Seitenleiste (Fenster 460 → Modul 349 px,
320 → 218 px; Fenster 900 → 316 px, dort schwebt das Widget). Die Werte „Auswahl“ und „leer“ stimmen auf den Pixel mit
den Bildschirmfotos überein.

| Zustand | 460 | 320 |
|---|---|---|
| leer | 237 | 351 |
| Auswahl angemeldet, mit Häkchen (4 Dateien, `mechanik` zu) | 824 | 1167 |
| dasselbe, alle Dateien sichtbar | 926 | 1318 |
| Auswahl anonym | 785 | 1032 |
| großer Ordner (25 Dateien) | 885 | 1282 |
| eine einzelne Datei, angemeldet | 792 | 1111 |
| „Hier lesen“ läuft | 550 | 739 |
| Vorschau WLO (Baum offen) | 810 | 1202 |
| Ablegen läuft (Baum offen) | 784 | 1122 |

| # | Was stört | Wo |
|---|---|---|
| B1 | **Dasselbe steht dreimal da.** Bei WLO sagen Erklärzeile, Häkchen-Hinweis und Datenschutz-Satz je einmal „Titel, Beschreibung, Fach, Stufe, Schlagworte“; zusammen 12 Zeilen (460 px). Auch beim Chat stehen Frist und „nur der Text“ doppelt. | `upload-orte-ansicht.ts` |
| B2 | **Der Baum ist Nebensache:** 3 von rund 40 Zeilen. Unterordner sind zu, Rollen und nicht lesbare Dateien darin bleiben unsichtbar. | `upload-baum.ts` |
| B3 | „Alle nicht verwenden“ steht als langer Text an jedem Ordner. Bei 460 px kostet das ein Drittel der Zeile, bei 320 px je Ordner eine eigene Zeile. Ob ein Ordner ganz, teilweise oder nicht dabei ist, sieht man nicht. | `upload-baum.ts` |
| B4 | Das Rollenfeld ist immer so breit wie „Gliederung und Material“; `Lehrplan_Physik.pdf` bricht deshalb mitten im Namen um. | `upload-stil.ts` |
| B5 | Drei Knopfreihen am Ende (130 px); „Andere Auswahl“ steht gleichrangig unter dem Hauptknopf. | `upload-ansicht.ts` |
| B6 | „1 Datei kann der Chat nicht lesen“ — **welche**, sagt das Modul nicht. | `upload-orte-ansicht.ts` |
| B7 | Läuft das Senden oder steht die Vorschau, bleibt der gesperrte Baum samt Legende stehen; die Vorschau zeigt dieselben Dateien darunter noch einmal. | `upload-ansicht.ts` |
| B8 | **In der Vorschau steht der Datenschutz-Satz unter dem Knopf „In WLO ablegen und erschließen“** — dieser Klick ist aber die Zustimmung (UO-3). | `upload-ansicht.ts` |
| B9 | Leer: „noch nichts hochgeladen“ steht zweimal, Ablagefläche und Knöpfe sind getrennt. | `upload-ansicht.ts` |
| B10 | Eine lose Datei bekommt einen künstlichen Ordner „Auswahl“ und die Zahl „0 Ordner, 1 Datei“. | `upload-baum.ts`, `zusammenfassung` |

**Budget** (`node scripts/check-module-budget.mjs`): `ui-upload` 25 200 B gzip von 30 000, also **4 800 B frei**;
alle Module 62 691 B von 70 000, also 7 309 B frei.

## 2 Zielbild

Von oben nach unten: Kopf (Zahlen, „Andere Auswahl“) → Warnungen → Baum → Rollenzeile → Frage mit zwei Karten →
Hinweise zum Ort und kurzer Datenschutz-Satz → Hauptknopf und Nebenknopf.
`˅`/`›` Pfeil, `[x]` Kästchen, `(•)` Radioknopf, unterstrichen = Textknopf.

### Auswahl, angemeldet, mit Häkchen im Schritt

```
460 px                                            320 px
┌──────────────────────────────────────────────┐  ┌────────────────────────────┐
│ 2 Ordner, 4 Dateien          Andere Auswahl  │  │ 2 Ordner, 4 Dateien        │
│ ˅ Physik 7            4 Dateien [x] verwenden│  │ Andere Auswahl             │
│ ├›˅ mechanik          3 Dateien [x] verwenden│  │ ˅ Physik 7   4 Dateien [x] │
│ │  ├─› folien.pptx 2 kB          [Material ▾]│  │ ├›˅ mechanik 3 Dateien [x] │
│ │  ├─› hebel.pdf 2 kB            [Material ▾]│  │ │ ├─› folien.pptx 2 kB     │
│ │  └─› kraft.docx 2 kB           [Material ▾]│  │ │ │   [Material ▾]         │
│ └─› Lehrplan_Physik.pdf 2 kB   [Gliederung ▾]│  │ │ ├─› hebel.pdf 2 kB       │
│ Rollen: 1 Gliederung · 3 Material  Erklären ›│  │ ┆ (rollt ab 16rem)         │
│ Wo sollen die Dateien verarbeitet werden?    │  │ Rollen: 1 Gliederung ·     │
│ ┌──────────────────────────────────────────┐ │  │ 3 Material  Erklären ›     │
│ │ ( ) Nur hier im Chat lesen               │ │  │ Wo sollen die Dateien      │
│ │     Nichts wird in WLO gespeichert. Bis… │ │  │ verarbeitet werden?        │
│ └──────────────────────────────────────────┘ │  │ ┌────────────────────────┐ │
│ ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓ │  │ │( ) Nur hier im Chat    │ │
│ ┃ (•) In WLO ablegen und erschließen       ┃ │  │ │    lesen …             │ │
│ ┃     Bleibt in deinem persönlichen Bereich┃ │  │ └────────────────────────┘ │
│ ┃     [x] Metadaten von WLO erzeugen lassen┃ │  │ ┏━━━━━━━━━━━━━━━━━━━━━━━━┓ │
│ ┃     WLO setzt dabei Titel, Beschreibung …┃ │  │ ┃(•) In WLO ablegen und  ┃ │
│ ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛ │  │ ┃    erschließen         ┃ │
│ Ordner- und Dateinamen gehen an den Chat.    │  │ ┃    Bleibt in deinem …  ┃ │
│ „Weiter zur Vorschau“ legt noch nichts ab.   │  │ ┃    [x] Metadaten …     ┃ │
│ Abgelegte Dateien bleiben … löschst. Genauer›│  │ ┗━━━━━━━━━━━━━━━━━━━━━━━━┛ │
│ (Weiter zur Vorschau)                        │  │ Ordner- und … Genauer ›    │
│ Nur die Dateinamen senden                    │  │ (Weiter zur Vorschau)      │
│ (der Inhalt bleibt auf deinem Gerät)         │  │ Nur die Dateinamen senden  │
└──────────────────────────────────────────────┘  └────────────────────────────┘
```

### Auswahl, anonym (gesperrter Ort) — was abweicht

```
460 px                                            320 px
│ │  ├─› folien.pptx 2 kB · nur der Name [Mat▾]│  │ │ ├─› folien.pptx          │
│ ┏━ (•) Nur hier im Chat lesen ━━━━━━━━━━━━━┓ │  │ │ │   2 kB · nur der Name  │
│ ┃     Nichts wird in WLO gespeichert. Bis …┃ │  │ ┏━ (•) Nur hier im Chat ━┓ │
│ ┌╌ ( ) In WLO ablegen und erschließen ╌╌╌╌╌┐ │  │ ┌╌ ( ) In WLO ablegen … ╌┐ │
│ ┆     nicht wählbar – melde dich über den  ┆ │  │ ┆ nicht wählbar – melde   ┆│
│ ┆     Konto-Knopf unten an                 ┆ │  │ ┆ dich über den Konto-…   ┆│
│ 1 Datei kann der Chat nicht lesen – davon …  │  │ 1 Datei kann der Chat …    │
│ Ordner- und … „Hier lesen“ schickt … Genauer›│  │ Ordner- und … Genauer ›    │
│ (Hier lesen)  Nur die Dateinamen senden      │  │ (Hier lesen)               │
│               (der Inhalt bleibt auf …)      │  │ Nur die Dateinamen senden  │
```

### Leer · liest · Fehler

```
460 px                                            320 px
│ Ordner und Dateien                           │  │ Ordner und Dateien         │
│ <Satz der KI, falls da>                      │  │ <Satz der KI, falls da>    │
│ <Anmelde-Sätze, falls nötig>                 │  │ ┌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┐ │
│ <Fehler: „… ließ sich nicht lesen …“>        │  │ ┆ Ordner oder Dateien    ┆ │
│ ┌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┐ │  │ ┆ hier ablegen           ┆ │
│ ┆    Ordner oder Dateien hier ablegen      ┆ │  │ ┆   (Ordner wählen)      ┆ │
│ ┆   (Ordner wählen)  (Dateien wählen)      ┆ │  │ ┆   (Dateien wählen)     ┆ │
│ └╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┘ │  │ └╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┘ │
│ Beim Auswählen wird nichts hochgeladen. …    │  │ Beim Auswählen wird …      │
```
Liest: in der Fläche „Wird gelesen …“, beide Knöpfe gesperrt.

### Lädt · Teilfehler (Chat)

```
460 px                                            320 px
│ 2 Ordner, 4 Dateien          Andere Auswahl  │  │ 2 Ordner, 4 Dateien        │
│ › Ausgewählte Dateien und Rollen             │  │ Andere Auswahl             │
│ Nur hier im Chat lesen                       │  │ › Ausgewählte Dateien …    │
│ ▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░░             │  │ Nur hier im Chat lesen     │
│ Datei 1 von 3 wird hochgeladen … 30 %        │  │ ▓▓▓▓░░░░░░░░░              │
│ <Datenschutz-Satz kurz>            Genauer › │  │ Datei 1 von 3 …            │
│ (Nach dieser Datei anhalten)                 │  │ <Datenschutz> Genauer ›    │
│                                              │  │ (Nach dieser Datei anhal…) │
│ Fehler: „b.pdf“: Keine Verbindung …          │  │ „b.pdf“: Keine Verbindung… │
│ (Noch einmal versuchen) (Ohne diese weiter)  │  │ (Noch einmal versuchen)    │
```

### Vorschau WLO · fertig · nur lesen

```
460 px                                            320 px
│ 2 Ordner, 4 Dateien          Andere Auswahl  │  │ 2 Ordner, 4 Dateien        │
│ › Ausgewählte Dateien und Rollen             │  │ Andere Auswahl             │
│ In deinen persönlichen Bereich in WLO übertr.│  │ › Ausgewählte Dateien …    │
│ Ziel: … neuer Ordner „Physik 7“.             │  │ In deinen persönlichen …   │
│ 4 Dateien, zusammen 8 kB.                    │  │ Ziel: … „Physik 7“.        │
│ · Lehrplan_Physik.pdf – Gliederung      2 kB │  │ · Lehrplan_Physik.pdf –    │
│ · folien.pptx                           2 kB │  │   Gliederung  2 kB  …      │
│ › Deine letzte Ablage in WLO (1)             │  │ › Deine letzte Ablage (1)  │
│ Ordner- und Dateinamen gehen an den Chat.    │  │ <Datenschutz VOLL>         │
│ Erst „In WLO ablegen und erschließen“ legt … │  │ (In WLO ablegen und        │
│ (In WLO ablegen und erschließen) (Abbrechen) │  │  erschließen)              │
│                                              │  │ (Abbrechen)                │
```
Fertig: Zahlen, Ziel, Liste mit Stand und Link, „Im Chat weitermachen“; der Grund „Die Dateien liegen schon in WLO.“
steht direkt unter dem gesperrten „Andere Auswahl“. Nur lesen: Titel und eine Zeile, unverändert.

## 3 Entscheide

- **UK-E1 Keine Leiste für das Markierte.** Im Themenbaum hat ein Knoten acht Aktionen, hier hat eine Datei genau
  eine (Rolle) und ein Ordner eine (dabei oder nicht). Eine Leiste hieße „erst markieren, dann ändern“ — ein Klick
  mehr und ein ARIA-Baum ohne Bedienelemente in den Einträgen. Das Disclosure-Muster bleibt.
- **UK-E2 Ordner-Kästchen „verwenden“** (echtes `input[type=checkbox]`) statt „Alle nicht verwenden“/„Wieder
  verwenden“. Angehakt = alle dabei, `indeterminate` = teils, leer = keine; daneben „2 von 3 Dateien“, wenn nicht alle
  dabei sind. Gerufen wird dieselbe Regel `alleIgnorieren`. Ohne nutzbare Datei (alle leer oder zu groß) gesperrt. Unter
  300 px Modulbreite bleibt das Wort nur für Vorleser. Name „Dateien in mechanik verwenden“.
- **UK-E3 Kleine Auswahl ganz offen, große rollt.** Bis 8 Zeilen (Ordner + Dateien) sind alle Ordner offen, darüber nur
  die Wurzel wie heute. Der Baum ist höchstens `min(20rem, 50vh)` hoch (schmal `min(16rem, 50vh)`) und rollt dann in sich —
  Frage und Knöpfe bleiben im Blick, auch bei 500 Dateien. Rollstand übersteht das Neuzeichnen wie bei `.u__ergebnis`.
  Kein „Alles aufklappen“: kleine Auswahlen sind offen, bei großen nennt die Rollenzeile die Summe.
- **UK-E4 Baumlinien wie im Themenbaum** über einen gemeinsamen Baustein `_baum/_linien.scss`. Dafür wird
  `upload-stil.ts` zu `ui-upload.element.scss` (der Weg besteht seit BU-2). Der erzeugte Stil des Strukturentwurfs muss
  **Byte für Byte gleich** bleiben. `baum.baum()` selbst passt nicht (gestaltet Einträge mit `tabindex`/`treeitem`).
- **UK-E5 Merkmal an der Datei:** hinter der Größe „nur der Name“ (Chat: nicht lesbar oder über der Grenze je Datei),
  „nicht in WLO“ (Art oder Größe), „leer“, „zu groß“. Der Sammelsatz bleibt; das Auswahlfeld verweist auch auf das
  Merkmal (`aria-describedby`).
- **UK-E6 Rollenzeile** „Rollen: 1 Gliederung · 3 Material“ (nur Werte über null) mit „Erklären“ für die Legende. Die
  Legende bleibt mit `#u-legende` im DOM (`hidden`), `aria-describedby` der Felder wirkt weiter.
- **UK-E7 Zwei Karten statt Pillen und Fließtext:** Radioknopf, Name, eine kurze Zeile. Beide Zeilen immer sichtbar,
  damit man vergleichen kann. Radiogruppe, `fieldset`/`legend`, Pfeiltasten und Reihenfolge bleiben. Ab etwa 560 px
  Modulbreite nebeneinander.
- **UK-E8 „Genauer“ statt langer Sätze:** ein Textknopf am Ende des kurzen Datenschutz-Satzes (`aria-expanded`, Name
  „Genauer: was mit den Dateien geschieht“) zeigt die bisherigen vollen Sätze. Einmal offen, bleibt er offen.
- **UK-E9 „Nur die Dateinamen senden“ bleibt Nebenknopf** (UO-1), ohne Rahmen; der Klammersatz steht im selben Knopf
  als zweite, kleinere Zeile. Der Text des Knopfs ändert sich nicht. Geht kein Ort, ist er wie heute der Hauptknopf.
- **UK-E10 „Andere Auswahl“ in den Kopf** — es betrifft die Auswahl, nicht das Senden. Nach der Auswahl ist der `h3` nur
  noch für Vorleser da; sichtbar ist die Zahl, der Fokus landet weiter dort (`s:befund`).
- **UK-E11 Während ein Weg läuft oder die Vorschau steht:** Baum und Rollen zugeklappt in „Ausgewählte Dateien und
  Rollen“. Nach „Abbrechen“ oder einem Fehler vor dem Senden sind sie wieder offen da.
- **UK-E12 In der Vorschau steht der volle Satz über dem Knopf, der ablegt**, ohne „Genauer“ (Zustimmung, UO-3). Die
  Liste zeigt dort die Größe statt überall „wartet“.
- **UK-E13 Lose Dateien ohne künstlichen Ordner:** Hat die Wurzel keinen Namen, stehen ihre Einträge direkt oben. Der
  Kopf lässt „0 Ordner“ weg. Die Antwort an das Backend bleibt gleich.
- **UK-E14 Rollenfeld so breit wie der gewählte Wert** (`field-sizing: content`); wo der Browser das nicht kennt, bleibt
  es so breit wie heute.

## 4 Texte

Regel: Was wohin geht, wie lange es bleibt, jeder Sperrgrund und jede Warnung sind **vor dem Senden ohne Klick**
sichtbar. Zugeklappt wird nur, was erklärt oder wiederholt.

| Text (Schlüssel) | künftig | Begründung |
|---|---|---|
| Kopf `2 Ordner, 4 Dateien, 1 ignoriert` | sichtbar | Überblick |
| Titel „Ordner und Dateien“ | leer: sichtbar; Auswahl: nur Vorleser | die Zahlen sagen dasselbe |
| `hinweis` der KI, `lesenNachAnmeldung`, `ablageNachAnmeldung` | sichtbar | sagen vor der Auswahl, was nicht geht |
| `hinweisLeer` | **entfällt** | steht in der Fläche und in `datenschutzLeer` |
| `datenschutzLeer` | sichtbar | Datenschutz |
| `warnung.*` | sichtbar unter dem Kopf | Dateien fehlen sonst unbemerkt |
| `rollenLegende` | zugeklappt („Erklären“) | erklärt nur; die Optionen sind in Klartext, die Zahlen stehen davor |
| Erklärzeile Chat → neu `zeileChat(n)`: „Nichts wird in WLO gespeichert. Bis 10 Dateien.“ | gekürzt | Unterschied der Orte und Grenze; Frist steht im Satz darunter |
| Erklärzeile WLO → neu `zeileWlo`: „Bleibt in deinem persönlichen Bereich in WLO.“ | gekürzt | was WLO erzeugt, sagt der Häkchen-Hinweis |
| WLO ohne Flow → neu `zeileWloOhne(grund)`: „… Metadaten kann WLO gerade nicht erzeugen ({Grund}).“ | sichtbar, voll | Einschränkung |
| „nicht wählbar – {Grund}“ (alle Gründe) | sichtbar, unverändert | Sperrgrund |
| `haken`, `hakenHinweis`, `hakenAus` | sichtbar, unverändert | Folge: der Titel wird überschrieben (UO-2) |
| `nichtLesbar`, `zuGrossHinweis`, `ausgelassen` | sichtbar, dazu Merkmal je Datei | Warnung |
| neu `kurzChat(h)`: „Ordner- und Dateinamen gehen an den Chat. „Hier lesen“ schickt ihm die lesbaren Dateien; er behält nur ihren Text, bis zu 24 Stunden nach der letzten Nutzung, und sein KI-Modell liest darin. Ein daraus erstellter Entwurf bleibt im Arbeitsstand.“ | sichtbar | Ziel, Frist, KI — und die Ausnahme von der Frist |
| `datenschutzOcr` | sichtbar, an `kurzChat` angehängt (nicht noch einmal in „Genauer“) | Seitenbilder verlassen den Server |
| neu `kurzWlo`: „Ordner- und Dateinamen gehen an den Chat. „Weiter zur Vorschau“ legt noch nichts ab. Abgelegte Dateien bleiben in WLO, bis du sie löschst.“ | sichtbar | was dieser Klick tut und wie lange es bleibt; ohne Häkchen im Schritt zusätzlich „Metadaten erzeugt WLO dabei nicht.“ |
| `erklaerChat`, `erklaerWlo`, `erklaerWloOhne`, `datenschutzChat` (volle Sätze) | zugeklappt („Genauer“), Wortlaut unverändert | ergänzen den kurzen Satz (Scans, Dauer, „keine Anmeldung nötig“) |
| `datenschutzWlo`, `datenschutzWloOhne` | Auswahl: „Genauer“; **ab der Vorschau sichtbar über den Knöpfen** | Zustimmung; der Teil „„Weiter zur Vorschau“ zeigt zuerst …“ wandert in `kurzWlo`, der Satz beginnt mit „Erst „In WLO ablegen …“ legt …“ |
| `datenschutz` (nur Namen gehen) | sichtbar, unverändert, ohne „Genauer“ | schon kurz |
| `nurNamen` | sichtbar, zweizeilig, Wortlaut gleich | Datenschutz-Ausweg |
| Fortschritt, Fehlersätze, `texterkennungLaeuft`, `bleibenHier`, Ziel, Umfang, `ordnerVerweigert`, `vorgangFehlt`, `schonInWlo`, `beschaeftigt` | sichtbar, unverändert | Stand, Fehler, Gründe |
| `alleIgnorieren(In)`, `wiederEinschliessen(In)` | entfallen → `verwenden`, `verwendenIn(name)`, `vonDateien(n, m)` | Kästchen |

Englisch: „Nothing is stored in WLO. Up to 10 files.“ · „Stays in your personal area in WLO.“ · „Folder and file names go to
the chat. “Read here” sends it the readable files; it keeps only their text, for up to 24 hours after last use, and its AI
model reads them. A draft made from them stays in your work in progress.“ · „Folder and file names go to the chat.
“Continue to preview” does not store anything yet. Stored files stay in WLO until you delete them.“ · „More“ · „Explain“ ·
„use“ / „Use files in {name}“ · „2 of 3 files“ · „name only“ · „not in WLO“ · „Selected files and roles“.

## 5 Arbeitspakete

Je Paket ein Commit, Tests zuerst (rot zeigen), danach `npx ng test ui-module` und die Upload-E2E. Pfade ab
`frontend/projects/ui-module/src/`, E2E ab `frontend/e2e/`. Umsetzung nach Nutzer-Vorgabe: Opus 5.6 mittel; UK-1 und
UK-6 sind einfach (Sonnet 5.6).

### UK-1 Stil nach SCSS, Linien als Baustein (ohne sichtbare Änderung)
- **Dateien:** neu `_baum/_linien.scss` (Mixin mit Selektoren für Gruppe, Eintrag, Zeile, offen, zu; Maße und Regeln aus
  `ui-strukturentwurf.element.scss`); `ui-strukturentwurf.element.scss` bindet ihn ein; `ui-upload/upload-stil.ts` →
  `ui-upload/ui-upload.element.scss` (1:1) mit erzeugter `ui-upload.stil.generated.ts`; `ui-upload.element.ts` (Import).
- **Prüfung:** `npm run module:register`, dann `git diff --exit-code` auf
  `ui-strukturentwurf/ui-strukturentwurf.stil.generated.ts` und `backend/src/boerdi/ui_module/manifeste.json` ohne
  Unterschied. Höhen des Upload-Moduls wie in §1. `strukturentwurf.spec.ts` und `themenbaum.spec.ts` grün.

### UK-2 Leer, Kopf, lose Dateien (B5, B9, B10)
- **Dateien:** `upload-ansicht.ts` (Fläche mit Knöpfen, Fehler über der Fläche, Kopfzeile, `zusammenfassung`), `upload-baum.ts`
  (Wurzel ohne Namen), `upload-texte.ts`, SCSS.
- **Tests zuerst:** Knöpfe liegen in `[data-ablage]`; Ablegen auf einem Knopf der Fläche wirkt; Fehler steht vor der
  Fläche und bekommt den Fokus; Kopf vor dem Baum mit „Andere Auswahl“; lose Datei ohne Zeile „Auswahl“, Kopf „1 Datei“,
  Antwort unverändert (`zahlen.ordner` 0); Grund `schonInWlo` direkt nach dem Kopf.
- **Ändern:** keine bestehende Prüfung bekannt; die Fokus-Tests „Befund 2“ müssen unverändert grün bleiben.

### UK-3 Baum (B2, B3, B4, B6)
- **Dateien:** `upload-baum.ts` (Pfeil als SVG aus Daten, Kästchen, Merkmal, Name + Größe in einer Zelle), neu
  `upload-merkmale.ts` (reine Regel: Nummer → Merkmal je gewähltem Ort, aus `lokaleAuswahl`-Regeln und `artVon`),
  `ui-upload.element.ts` (`beiAenderung` für das Kästchen, `offen` beim Übernehmen, Rollstand für alle rollenden
  Bereiche), `upload-texte.ts`, SCSS mit `linien`.
- **Tests zuerst:** Kästchen an/teils/aus/gesperrt; Klick auf „teils“ nimmt alle, Klick auf „an“ keine; Fokus bleibt;
  Name je Ordner; 8 Zeilen → alles offen, 9 → nur die Wurzel; Merkmal wechselt mit dem Ort; Rollstand bleibt nach einer
  Rollenänderung; `upload-merkmale.spec.ts`.
- **Ändern:** `ui-upload.element.spec.ts` „ein Ordner klappt per Knopf auf“ (Auswahl mit mehr als 8 Zeilen), „jeder
  Ignorieren-Knopf nennt seinen Ordner“ und „während des Hochladens ruhen Rollen …“ (Kästchen statt
  `button[data-ignorieren]`); `upload-texte.spec.ts` „P1-Review: … Sammelknöpfe“; `upload-erfassen.spec.ts` (E2E)
  „nur mit der Tastatur“ (Ordner ist schon offen: erst zu, dann auf).

### UK-4 Rollenzeile, Frage, Texte, Knöpfe (B1, B5)
- **Dateien:** neu `upload-mehr.ts` (Textknopf mit `aria-expanded` und verstecktem Bereich, für „Erklären“ und „Genauer“),
  `upload-orte-ansicht.ts` (Karten, `zeile()`, `kurzSatz()`), `upload-ansicht.ts` (Rollenzeile, Leiste),
  `ui-upload.element.ts` (Merker, was offen ist), `upload-texte.ts`, SCSS.
- **Tests zuerst:** je Ort (Chat, WLO mit/ohne Häkchen, ohne Flow, gesperrt, nur Namen) die sichtbaren Texte — sichtbar
  heißt: nicht in `[hidden]`; „Genauer“ zeigt die vollen Sätze, bleibt nach Ortswechsel offen, Fokus bleibt; `#u-legende`
  versteckt, `aria-describedby` zeigt darauf; Knopf „Nur die Dateinamen senden …“ mit unverändertem Text; OCR-Satz
  sichtbar; de und en.
- **Ändern:** `ui-upload.element.spec.ts`: Tests „nach der Auswahl: Frage …“, „WLO ohne Erschließung …“, „P2: der alte
  Schlüssel …“, „die Person wählt per Radioknopf“ (`u__chip--an` → `u__ort--an`), Block „Häkchen und Vorgaben“ (neue
  Zeilen; „erst „In WLO…““ → „Erst …“); `ui-upload-chat.element.spec.ts` „9: ohne Anmeldung“ (jetzt in „Genauer“);
  `ui-upload-uebertragen.element.spec.ts` „FE-3/U4“ und „in der Vorschau folgt der Datenschutz-Satz …“;
  `ui-upload-texterkennung.element.spec.ts` (OCR-Satz auf „sichtbar“ prüfen); `upload-texte.spec.ts` „U4: der
  Datenschutzsatz je Ort“ (WLO-Sätze); E2E `upload-bereitstellen.spec.ts`: 320-px-Test (Ziel ≥ 24 px an der Karte).
- **Zwei Fallen beim Ändern:** (1) `not.toContain('erst „In WLO ablegen und erschließen“')`
  (`ui-upload-uebertragen.element.spec.ts:641`) wäre mit dem neuen Satzanfang „Erst“ immer grün — mit umstellen.
  (2) Kurzer und versteckter voller Satz enthalten dieselben Wörter: `getByText('er behält nur ihren Text …')`
  (`upload-bereitstellen.spec.ts`) und `'Metadaten erzeugt WLO dabei nicht'` (`upload-uebertragen.spec.ts`) träfen zwei
  Knoten (Playwright: Fehler) — auf den kurzen Satz eingrenzen. In der Unit prüft ein Helfer `sichtbar(wurzel)` den Text
  ohne `[hidden]` und ohne zugeklappte `details`; `wurzel.textContent` allein beweist keine Sichtbarkeit mehr.

### UK-5 Läufe und Vorschau (B7, B8)
- **Dateien:** `upload-ansicht.ts` (`details` um Baum und Rollen, Satz vor den Knöpfen), `upload-chat-ansicht.ts`,
  `upload-uebertragen-ansicht.ts` (Satz als Eingabe, Größe in der Vorschau), `ui-upload.element.ts` (Merker,
  `fokusZurueck` überspringt Ziele in einem zugeklappten Bereich), SCSS.
- **Tests zuerst:** in Vorschau und Lauf `details` zu, nach „Abbrechen“ wieder offener Baum; der volle Satz steht im DOM
  **vor** dem Knopf `data-uebertragen="los"` und nicht in `[hidden]`/`details`; er folgt dem Wert des Servers; Größe statt
  „wartet“ nur in der Vorschau; Fokus nie auf `body`, auch wenn er vorher im Baum lag; „nur lesen“ mitten im Stapel
  unverändert.
- **Ändern:** keine bekannt; die Fokus- und Knopf-Tests in `upload-uebertragen.spec.ts` bleiben wörtlich.

### UK-6 Abnahme-E2E und Doku
- **Neu** `upload-ansicht.spec.ts` (E2E): Zustände aus §6 bei 320, 460 und 1100 px sowie 640 × 400 (200 % Zoom): kein
  seitlicher Überlauf, Obergrenze der Höhe (+10 %, weil die Schrift in der CI eine andere ist), Ziele ≥ 24 px (Textknöpfe
  im Satz ausgenommen), Lage der Linien wie in `strukturentwurf.spec.ts`; dazu rtl, dunkles Schema (Kontrast der kurzen
  Zeile auf der gewählten Karte ≥ 4,5:1), erzwungene Farben, `toHaveAccessibleDescription` des Rollenfelds bei
  zugeklappter Legende, ein Durchlauf nur mit der Tastatur.
- **Doku:** `ui-upload/README.md`, `docs/ui-module.md` §6 (Bedienung, Wortlaut-Tabelle, Rollen), neue Notiz
  `docs/aenderungen/2026-12-24-upload-kompakt.md`. `zz-ansicht.spec.ts` bleibt lokal.

### Prüfbefehle (in `frontend/`)
```
npm run module:register -- --pruefen
npx ng test ui-module
npm run lint && npm run check:tokens && npm run check:radii && npm run check:contrast
npm run build:widget
node scripts/check-module-budget.mjs && node scripts/check-widget-budget.mjs && node scripts/check-widget-huelle.mjs
npx playwright test upload- strukturentwurf themenbaum
BILDER=<Ordner> npx playwright test zz-ansicht        # lokal: Höhen und Bilder
git diff --exit-code -- ../backend projects/ui-module/src/ui-strukturentwurf/ui-strukturentwurf.stil.generated.ts
```
Danach unabhängiges Review (Schwerpunkt: Sichtbarkeit der Datenschutz-Sätze, Fokus), dann ganze CI.

## 6 Abnahme

Zielhöhen aus einer Wegwerf-Probe (HTML/CSS mit denselben Token, derselben Schrift und Breite), rund 4 % Luft.
„Vorher“ siehe §1. In der Auswahl mit vier Dateien sind künftig **alle** Dateien sichtbar, vorher war es eine.

| Zustand | 460 vorher | Probe | **Ziel ≤** | 320 vorher | Probe | **Ziel ≤** |
|---|---|---|---|---|---|---|
| leer | 237 | 171 | **180** | 351 | 244 | **255** |
| Auswahl angemeldet | 824 | 622 | **650** | 1167 | 880 | **920** |
| Auswahl anonym | 785 | 601 | **630** | 1032 | 862 | **900** |
| großer Ordner | 885 | 633 | **660** | 1282 | 848 | **885** |
| eine Datei, angemeldet | 792 | 466 | **490** | 1111 | 644 | **675** |
| „Hier lesen“ läuft | 550 | 285 | **300** | 739 | 375 | **395** |
| Vorschau WLO | 810 | 446 | **470** | 1202 | 608 | **640** |
| Ablegen läuft | 784 | 391 | **410** | 1122 | 483 | **505** |

Bei Fensterbreite 900 (Modul 316 px): angemeldet ≤ 690, anonym ≤ 655, groß ≤ 680.

Weiter muss gelten:
- Jeder Text aus §4 mit „sichtbar“ steht ohne Klick da, bevor etwas gesendet wird; in der Vorschau über dem Knopf.
- `git diff` zeigt nichts an Manifest, Backend, Seeds und am erzeugten Stil des Strukturentwurfs.
- `ui-upload` ≤ 27 000 B gzip (erwartet rund 26 500, geschätzt), alle Module ≤ 65 000 B.
- Alles mit der Tastatur bedienbar, Fokus nie auf `body`, kein Überlauf bei 320 px und 200 % Zoom.

## 7 Risiken

| Risiko | Umgang |
|---|---|
| Der am 20.11. vom Nutzer freigegebene Wortlaut der Erklärzeilen und die Legende sind nicht mehr ohne Klick zu sehen. | Voller Wortlaut unter „Genauer“/„Erklären“; Namen, Häkchen, Knöpfe und Sperrgründe unverändert. Im PR ausdrücklich nennen. |
| `kurzChat` sagt „sein KI-Modell liest darin“ statt „liest den Anfang jedes Inhalts“. | Bewusst weiter gefasst: die KI kann Gelesenes auch mit `dokument_lesen` öffnen. Der genaue Satz steht unter „Genauer“. |
| Aus- und Einhaken eines Ordners macht eine Gliederung zu Material (Regel von heute; ein Kästchen lädt eher dazu ein). | Regel bleibt; die Rollenzeile zeigt es sofort. Rolle merken wäre eine eigene Änderung an `upload-rollen.ts`. |
| Rollen im Rollen (Baum in der Chat-Liste) auf dem Handy. | Erst über 16/20rem; am Ende rollt die Seite weiter (kein `overscroll-behavior: contain`). |
| Fokusring wird vom rollenden Bereich abgeschnitten. | Im Baum `outline-offset: -2px` wie im Vorbild. |
| Vorleser und Browser lesen eine versteckte Beschreibung (`hidden`) unterschiedlich. | E2E prüft Chromium; mit einem Vorleser von Hand prüfen. |
| Andere Schrift bricht Zeilen anders um. | Höhen in der CI mit 10 % Luft, genaue Werte lokal. |
| Herauslösen der Linien ändert den Strukturentwurf. | Vergleich Byte für Byte in UK-1, vor jeder weiteren Änderung. |
