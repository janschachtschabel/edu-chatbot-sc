# 2026-12-17 – Baumlinien im Strukturentwurf wie im Dateibaum

Branch `themenbaum-linien`. Anlass: Rückmeldung zur Optik der Linien im UI-Modul „Strukturentwurf“
(Themenbaum-Entwurf im Widget): die Senkrechte stand links vom Pfeil des Elternpunkts (wirkte wie
eine Klammer „[“), die Äste endeten mit Lücke vor dem Text und ohne Pfeilspitze, und die Abdeckfläche
des letzten Punkts schnitt in die Hervorhebung.

**Was neu ist** (nur Zeichnung, Pseudo-Elemente; kein neuer DOM-Knoten)

- Die Senkrechte einer Gruppe läuft genau unter der Mitte des Aufklapp-Pfeils des Elternpunkts und
  beginnt knapp unter ihm. Sie ist jetzt je Punkt gezeichnet (`::before` am Eintrag); beim letzten
  Punkt endet sie am Ast (└) – ohne Abdeckfläche, die Hervorhebung (Hover/aktiv) bleibt ganz.
- Jeder Ast läuft von dort bis knapp (1,5 px) vor den Inhalt des Unterpunkts – vor das Zeichen ⌄/›,
  bei Blättern vor den Titel – und endet in einer Pfeilspitze (4 px, Ränder-Dreieck am `::before`
  der Zeile, Farbe `outline`; in erzwungenen Farben `CanvasText`).
- Das Pfeil-Zeichen sitzt jetzt genau mittig, auch gedreht (vorher 1,7 px versetzt, weil sein Kasten
  zeilenhoch war).
- Ein langer Titel rutscht im Entwurf nicht mehr unter den Pfeil (bei 320 px auf tiefer Ebene),
  sondern bricht neben ihm um.
- `_baum.scss` (gemeinsam mit dem Themenbaum-Bestand): Polster der Zeile logisch – von rechts nach
  links steht der Pfeil ebenso 2 px vom Anfang. Von links nach rechts unverändert.
- Unverändert: die oberste Ebene hat keine Linien (Wurzeln wie im Dateibaum); die Einrückung je Ebene
  und alle Boxen stehen wie ohne Linien.

**Tests:** `e2e/strukturentwurf.spec.ts` misst je Punkt die Lage (Senkrechte ±1 px unter dem
Eltern-Pfeil, Ast ab der Senkrechten, Spitze 4–5 px, höchstens 2 px vor dem Inhalt, └ endet am Ast)
bei 320 px, 200 % Zoom, rtl, erzwungenen Farben und dunklem Schema; neu: zugeklappter Punkt.

**Deploy:** Widget-Bundle neu bauen (Modulstil `ui-strukturentwurf.stil.generated.ts` erzeugt).

## Vorgaben-Felder in der Seitenleiste

Anlass: In der Seitenleiste (~460 px) standen Fach, Bildungsstufe und Zielgruppe nebeneinander; die
aufgeklappte Kästchenliste wurde rund 140 px schmal, Beschriftungen brachen mitten im Wort
(„Elementarbereic|h“) und zweizeilige Beschriftungen liefen in die nächste Zeile.

- Die drei Vorgaben-Felder stehen **immer untereinander** in voller Breite (auch bei breitem Widget).
  Die Felder je Punkt standen schon untereinander.
- Kästchenliste: die Zeilen wachsen mit ihrer Beschriftung (`grid-auto-rows: max-content` – vorher
  schrumpften sie in der rollenden Liste auf 24 px), Umbruch an Wortgrenzen (`overflow-wrap:
  break-word`, ein überlanges Wort notfalls mitten), das Kästchen steht an der ersten Zeile, jede
  Zeile mindestens 24 px. Die Liste behält ihre Höhe.
- Funktion und ARIA unverändert (nur Stil).

**Tests:** `e2e/strukturentwurf.spec.ts` „Vorgaben (460/660/320 px)“: Felder in gleicher Flucht
untereinander und voll breit; in der Bildungsstufen-Liste kein Überlappen, kein Wort über zwei Zeilen
(Range-Rechtecke je Wort), Kästchen an der ersten Zeile, Ziel ≥ 24 px, Liste nicht höher als vorher.

## Grenze 20 nur für die Generierung (MS-E7, Nutzer 17.12.)

Bisher galten höchstens 20 Werte je Feld (Fach, Bildungsstufe, Zielgruppe) überall – von Hand
gesetzte Werte und Werte vom Rückweg der Redaktion wurden gekürzt bzw. abgelehnt.

- **Generierung bleibt bei 20** (`se.RAHMEN_WERTE`): Werkzeug-Argumente `ui_strukturentwurf`,
  KI-Text (`se.abbildung`), Anfrage an das Verfahren (`anfrage_bau._frame`, gekürzt mit Hinweis –
  jetzt auch der Rahmen einer Vorlage, der vorher die Anfrage-Prüfung gesprengt hätte).
- **Gespeichert bis 500** (`se.GESPEICHERT_WERTE`, Schutzgrenze über den Vokabularen): Rückweg der
  Redaktion (`pruefung.VOKABULAR_WERTE`), Prüfung des Baums (`baum_bau.fehler`), Rahmen aus dem
  Verfahren (`strukturentwurf_v2_ergebnis._rahmen`), Modul-Schemas (`frame`, `properties` in
  `eingabe`/`antwort`), Modul-Regel `VOKABULAR_WERTE` (von Hand).
- KI-Angaben hängen höchstens 20 Werte an; ein vorhandener Rahmen (von Hand, aus der Redaktion)
  bleibt ganz (`strukturentwurf_vokabular._in_rahmen`).
- Unverändert 20: Anlegen in WLO über den MCP (`strukturentwurf_bestand.WERTE_JE_FELD`, Grenze des
  MCP).
- Doku: `docs/redaktion-themenbaum-anbindung.md` (bis 500 je Feld; Generierung höchstens 20),
  Plan MS-E7, README des Moduls.

**Tests:** `backend/tests/test_ms_e7_grenzen.py` (Rückweg mit 30 Fächern behält alle, Prüfung ohne
Fehler, Rahmen des Verfahrens behält 30, Anfrage aus Vorlage/Argumenten mit 30 → 20 + Hinweis,
KI-Angabe hängt an 30 vorhandene an); Frontend `entwurf-regeln.spec.ts` (alle bekannten Fächer
setzbar), Element-Spec (31. Fach von Hand).

## „Knoten“ statt „Punkt“ (Nutzer 17.12.)

Nutzersichtbar heißt ein Eintrag im Themenbaum jetzt einheitlich **Knoten** (Plural gleich:
„1 Knoten“, „91 Knoten“; Unterpunkt → Unterknoten), englisch **node(s)**. „Sammlung“ bleibt für
WLO-Sammlungen; Bezeichner im Code bleiben unverändert.

- Module: `ui-strukturentwurf/entwurf-texte.ts` (Kopf, Leiste, Vorgaben, Hinweise, „übernommen
  (n Knoten)“), `ui-strukturabgleich/abgleich-texte.ts`, Werkzeugbeschreibungen im
  `manifest.json` (→ `manifeste.json` neu erzeugt), Modul-READMEs.
- Backend: Bot-Texte (`i18n/bot_text.py`), Fehler-/Hinweistexte in `themenbaum_v2`
  (`baum_bau`, `pruefung`, `anfrage_vorlage`, `verfahren/abschluss`), `ui_module`
  (`dienst_fehler`, `dienst_strukturabgleich`, `strukturentwurf_antwort`, `strukturentwurf_text`),
  `arbeitsstand_teile`, `ablauf/anleitung`.
- Seeds (nur sichtbare Texte, keine Prompt-Anweisungen): `06-ablaeufe/themenbaum.yaml`,
  `sammlung_pruefen.yaml` — **Deploy: Seeds-Werksabgleich**.
- Studio: „Abdeckung je Knoten“; Demo `redaktion-baum-demo.html`; `docs/redaktion-themenbaum-anbindung.md`.
- Tests auf die neuen Texte umgestellt.

## Review-Befunde (17.12.)

1. **Vorlage mit mehr als 20 Werten nach Überarbeiten/Vertiefen** (MAJOR): Das Verfahren gab den
   auf 20 gekürzten Rahmen der Anfrage zurück, und alle Knoten mit den alten Werten wurden auf 20
   umgeschrieben. Jetzt behält `strukturentwurf_v2_ergebnis.aus_verfahren` den vollen Rahmen der
   Basis, wenn der gelieferte Rahmen genau ihren ersten 20 entspricht; neue Knoten der KI mit
   diesen 20 folgen dem vollen Rahmen. Der Redaktionsweg bleibt unverändert. Der Hinweis sagt
   jetzt „für die Erzeugung nur die ersten 20 berücksichtigt; der Entwurf behält alle“.
2. **`current_tree`** kürzt den früheren Rahmen auf 20, statt die ganze frühere `generation` zu
   verwerfen (vorher kam „passten nicht“).
3. **Englische Seed-Texte** (`themenbaum.yaml`, `sammlung_pruefen.yaml`): „node(s)“ /
   „child nodes“.
4. **`_in_rahmen`** meldet nur noch die Kürzung der KI-Werte auf 20; die Kürzung auf 500 ist
   unerreichbar (die Vokabulare haben weniger Werte).

Tests: `test_ms_e7_grenzen.py` (vier neue).
