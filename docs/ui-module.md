# UI-Module: Prinzip, Aufbau, neues Modul ergänzen

Entwicklerdoku für die UI-Module des Widgets (Paket U1). Sie erklärt, wie ein Modul gebaut ist,
wie ein Block in eine Antwort kommt, was beim Ergänzen von selbst geschieht und was Handarbeit
bleibt. Stand 2026-12-25 (Themenbaum und Entwurf im selben Format v2); alle Aussagen
sind am Quelltext geprüft.

| Vertiefung | Dokument |
|---|---|
| Plan mit allen Entscheiden und offenen Punkten | [`plans/2026-11-02-paket-u1-ui-module.md`](plans/2026-11-02-paket-u1-ui-module.md) |
| Paket U2: Bestand und Entwurf, Dienst, Brücke | [`plans/2026-11-04-paket-u2-themenbaum-entwurf.md`](plans/2026-11-04-paket-u2-themenbaum-entwurf.md) |
| Abläufe, die Module zeigen (Studio-Seite „Abläufe“, Querverweise Modul ↔ Ablauf) | [`plans/2026-11-09-ablaeufe-im-studio.md`](plans/2026-11-09-ablaeufe-im-studio.md) |
| Regeln für Modul-Autoren (kurz) | [`frontend/projects/ui-module/README.md`](../frontend/projects/ui-module/README.md) |
| Grafik: Einbindung und Nutzung | [interaktiv](architektur-grafiken/ui-module-einbindung.html) · [Bild (PNG)](architektur-grafiken/png/ui-module-einbindung.png) · [Quelle](architektur-grafiken/quellen/ui-module-einbindung.json) |
| Gesamtbild | [`architektur.md`](architektur.md) |
| Agent-Schleife | [`agent-modus.md`](agent-modus.md) |
| Evaluation mit UI-Modulen | [`../evals/README.md`](../evals/README.md#ui-module-paket-u1-g) |

---

## 1. Prinzip

Ein UI-Modul ist eine kleine Angular-Komponente, die das Widget in einer Bot-Antwort zeigt:
ein Dokument, eine Trefferliste, eine Auswahlfrage, einen Themenbaum. Die Antwort trägt dafür
**Blöcke** (`UiBlock`) im Feld `ui.ui_bloecke`; ein Block nennt Modul, Version, Daten und eine
Textfassung. Jedes Modul beschreibt sich in **einem Manifest** (`manifest.json`). Daraus
entstehen das Register im Widget, die Werkzeugbeschreibung für die KI, die Prüfung im Backend
und die Studio-Seite. Ein Modul **zeigt an** (`art: anzeigen`) oder **fragt ab** (`abfragen`,
die Antwort der Person geht in den nächsten Zug). Module greifen nie selbst nach außen: Drucken,
Links, Antworten und Nachladen laufen über einen **Host** je Block, der nur die Fähigkeiten aus
dem Manifest zulässt. Große Daten (Baum, Trefferliste) laufen nicht durch das Modell: Die KI
nennt nur Kennungen, das Backend holt die Daten über eine **Datenquelle**. Die meisten Module liegen
im einen Widget-Bündel; große oder seltene laden nach (§2.5: `ui_upload`, `ui_strukturabgleich`,
`ui_fortschritt`, `ui_strukturentwurf`, dazu das Debug-Panel als Widget-Teil). Die Grenze ist
**800 kB roh und 235 kB gzip** (Warnung ab 225 kB gzip; Nutzer-Entscheid 2026-12-07), geprüft von
`node scripts/check-widget-budget.mjs`; nachgeladene Module: §2.5.

---

## 2. Aufbau

### 2.1 Ordner eines Moduls

`frontend/projects/ui-module/src/ui-<name>/` — Ordner mit Bindestrich, Modulname mit
Unterstrich (`ui-themenbaum` → `ui_themenbaum`, Klasse `UiThemenbaum`).

| Datei | Zweck |
|---|---|
| `manifest.json` | Vertrag des Moduls: Beschreibung für die KI, `eingabe`/`antwort` als JSON Schema, Fähigkeiten, Textfassung, Platz, Beispiele |
| `ui-<name>.component.ts` | Standalone-Komponente mit den Eingaben `daten` und `kontext`; Texte de/en im Modul |
| `ui-<name>.component.scss` | Stil nur über Widget-Tokens (`--mat-sys-*`, M3-Radien); die Gates `check:tokens`/`check:radii` scannen mit |
| `ui-<name>.component.spec.ts` | rendert **jedes Beispiel** des Manifests (Angular hat keine Fehlergrenze je Komponente) |
| `README.md` | wofür, Grenzen, Beispiel |
| weitere `*.ts` | eigene Hilfen ohne Angular, z. B. `themenbaum-zweige.ts`, `inhaltsrahmen.ts` |

Ordner ohne `ui-`-Präfix sind keine Module; das Register übergeht sie. Neben `_vertrag/` ist das
seit U2 **`_baum/`**, der gemeinsame Baum-Kern von Bestand und Entwurf (Tastenregel
`baum-tasten.ts`, Ansage `baum-ansage.ts`, Fokus im rollenden Baum `baum-fokus.ts`, SCSS-Mixins
`_baum.scss`, `_ansicht.scss`, `_linien.scss` und `_bausteine.scss`; seit UE-B sehen Bestand und Entwurf damit gleich aus, seit UE-C
auch der Abgleich). `_bausteine.scss` (UE-E) nutzen alle Module: Kasten, Titel, Knöpfe, Fokusring,
Fortschrittsbalken und die Höhe `$verlauf`, ab der etwas in sich rollt. Module importieren einander
nicht (ESLint); Gemeinsames gehört nach `_baum/` oder `_vertrag/`.

Daneben der gemeinsame Vertrag `src/_vertrag/` (nur mit Plan ändern):

| Datei | Inhalt |
|---|---|
| `manifest.schema.json` | JSON Schema jedes Manifests — die eine Quelle |
| `manifest.ts` | Lesetyp `UiModulManifest`, `ModulFaehigkeit` |
| `ui-block.ts` | `UiBlock`, `ModulKontext` (spiegelt `backend/src/boerdi/api/schemas_ui.py`) |
| `modul-host.ts` | Token `MODUL_HOST`, Schnittstelle `ModulHost` |
| `kuerzen.ts` | `kuerze(text, zeichen)`: Text nach Codepunkten kürzen, nie mit `.slice(0, n)` (halbiert Emoji) |
| `register.ts` | Token `UI_MODUL_REGISTER`, Laufzeit-Felder des Manifests |
| `modul-namen.ts` | Namen, die Shell und Studio brauchen (`INHALTSRAHMEN`, `LINKBOX`, `TREFFERLISTE`) |

`src/register.generated.ts` ist erzeugt (siehe §4).

### 2.2 Manifest

| Feld | Bedeutung |
|---|---|
| `name` | `^ui_[a-z0-9_]{2,40}$`; zugleich Werkzeugname für die KI und Schlüssel im Register |
| `version` | Hauptversion 1–99; nur erhöhen, wenn alte Daten nicht mehr passen (altes Widget zeigt dann die Textfassung) |
| `art` | `anzeigen` oder `abfragen` (dann ist `antwort` Pflicht) |
| `titel` | `{de, en?}`, je 2–60 Zeichen; Studio und Register |
| `beschreibung`, `wann`, `nicht_wann` | werden die Werkzeugbeschreibung (`WANN:`/`NICHT:`-Liste) |
| `agent` | `true` = darf als Werkzeug angeboten werden |
| `eingabe` | JSON Schema der Block-Daten; ohne Datenquelle zugleich die Werkzeug-Parameter. **Jedes Feld braucht eine `description`** — die KI liest sie |
| `antwort` | JSON Schema der Antwort (nur `abfragen`) |
| `datenquelle` | `{werkzeug, argumente[], vorgaben?}` oder `null`: die KI nennt nur `argumente`, `vorgaben` setzt das Backend fest und überschreibt Werte der KI |
| `dienst` (U2) | `{name, parameter}` oder `null`: das Backend **erzeugt** die Daten (`ui_module/dienst.py`); die KI sieht nur `parameter` (den Auftrag). Schließt `datenquelle` aus |
| `faehigkeiten` | `antworten`, `auftrag` (K1b), `drucken`, `herunterladen`, `hochladen` (U3-2c), `nachladen`, `oeffnen` — nur diese schaltet der Host frei |
| `vorgang` (V2) | `schreibt: [Teil…]` — was eine geprüfte Antwort im Vorgang hinterlässt; `liest: [Teil…]` — was der Dienst des Moduls serverseitig liest. Teile reisen nie durch das Modell; Werkzeuge bekommen sie per `{"$teil": "<name>"}` (Plan `docs/plans/2026-11-05-vorgang-und-ablaeufe.md`) |
| `textfassung` | `{vorlage, feld?}`: Rückfall, wo das Widget das Modul nicht kennt (`markdown`, `nummerierte_liste`, `link_liste`, `zusammenfassung`) |
| `darstellung` | `platz`: `oben` (Vorgabe, vor den Trefferboxen) oder `unten` (danach); `breit` siehe §7 |
| `laden` (U3-0) | `sofort` (Vorgabe: Angular-Komponente im Haupt-Bündel) oder `bei_bedarf`: rahmenloses Custom Element in einem eigenen Bündel, das das Widget erst beim ersten Block lädt (§2.5) |
| `beispiele` | 1–10 `{titel, daten, antwort?}` für Spec, Studio-Vorschau und Backend-Prüfung |
| `x-nur-system` (an einem Feld) | Was nur das System setzt; geht nicht an die KI. Eine Liste nennt einzelne Werte (z. B. `ui_inhaltsrahmen.art`: `volltext`, `schreib_vorschau`), `true` sperrt das ganze Feld (z. B. `ui_inhaltsrahmen.freigabe`, Paket N4) |

Das Backend prüft beim Laden jedes Manifest gegen das Schema, `eingabe`/`antwort` als gültiges
JSON Schema, `textfassung.feld` als Feld der Eingabe und jedes Beispiel gegen `eingabe` und
`antwort` (`backend/src/boerdi/ui_module/katalog.py`).

### 2.3 Komponente und Host

```ts
export class UiBeispiel {
  readonly daten = input.required<BeispielDaten>();   // laut manifest.eingabe
  readonly kontext = input.required<ModulKontext>();  // blockId, sprache, nurLesen, antwort, schriftSkala, anzeigeRegeln
  private readonly host = inject(MODUL_HOST);         // nur über den Host nach außen
}
```

`kontext().nurLesen` ist `true` bei `beantwortet` oder `veraltet`: nur zeigen, nichts auslösen.

| Host-Methode | Fähigkeit | Wirkung |
|---|---|---|
| `herunterladen(datei, mime, inhalt)` | `herunterladen` | Datei im Browser speichern |
| `drucken(titel, markdown)` | `drucken` | Druckansicht des Widgets (auch „Als PDF speichern“) |
| `link(url)` | `oeffnen` | `{href, hinweis}` mit Sitzungs-Kennung bzw. Warnung; nur `http(s)`, sonst wie ohne Fähigkeit leer |
| `aktion(name, …)` | `oeffnen` | `volltext`, `sammlung`, `lernpfad`, `alsEntwurf` (U2), `mehrLaden` der Shell |
| `antworten(daten, text)` | `antworten` | nächster Zug mit `ui_antwort` |
| `vormerken(daten \| null)` (U2) | `antworten` | die nächste **getippte** Nachricht nimmt `daten` als `ui_antwort` mit, solange der Block offen ist (Block wird `beantwortet` statt `veraltet`); über dem Deckel `vormerken(null, zuGross)`: der Stand geht nicht mit, zählt aber als Änderung |
| `zweig(nodeId)` | `nachladen` | Daten ohne Zug nachladen (heute nur Themenbaum); ohne Fähigkeit Ablehnung mit `status: 403` |
| `hochladen(datei, onFortschritt?, rolle?)` | `hochladen` | Eine Datei ohne Zug „Nur lesen“ (U3-2c, Paket U: `POST /api/ui/dokumente`, `rolle` = `inhalt` \| `struktur` \| `beides` als Formularfeld, nur wenn angegeben); löst mit dem Befund auf, lehnt mit `status` und `code` ab |
| `ablegen(schritt)` | `hochladen` | Ein Schritt der Ablage im persönlichen Bereich (U3-3b, `POST /api/ui/ablage/*`), ohne Zug; `vorbereiten` bringt seit M6 die eigenen letzten Ablagen mit (`letzte`) |
| `auftrag(schritt)` | `auftrag` | K1b: `stand` fragt den Stand eines Ablauf-Auftrags ohne Zug (`POST /api/ui/auftrag/stand`, `{stand}`; 409 = kein wartender Auftrag); `abholen` lässt die Shell das Ergebnis im Zug holen (Direktaktion `ablauf_auftrag_pruefen`, ohne Nutzerblase) → `{gesendet}` |
| `markdown(text)`, `treffer()`, `beschaeftigt()` | immer | Darstellung; ohne `oeffnen` baut der Kontext von `treffer()` keine Adressen (`withBsid`/`externalLinkWarning` leer) |

Fehlt eine Fähigkeit, passiert nichts außer einer Warnung in der Konsole
(`frontend/projects/ui/src/ui-bloecke/block-modul-host.ts`).

`markdown()` hängt am Render-Cache der Shell: wechselt die Sprache oder kommen neue vertraute
Seiten dazu, rechnet ein `computed` darüber neu (`shell-render.ts`, Review U1 gesamt). Ob ein
Block sein Modul zeigt (Register, gleiche Hauptversion, Daten da), entscheidet eine Stelle
(`ui-bloecke/modul-darstellbar.ts`) — für den Platzhalter und für die Tore, die bisherige Boxen
(Trefferboxen, Webseiten-Box, Druckleiste) schweigen lassen; bei einer fremden Hauptversion
bleiben sie stehen.

### 2.4 Regeln je Antwort

- Höchstens **5 Blöcke**; Überzählige fallen mit Warnung weg (`domain/ui_bloecke.py`).
- Höchstens **ein offener abfragender** Block; ein zweiter Aufruf bekommt „Je Antwort nur eine
  Frage mit Auswahlfeld“.
- Je Block höchstens **256 000 Zeichen** Daten als JSON; nicht darstellbare Daten fallen weg.
  Ausnahme `ui_strukturentwurf`: höchstens **1 000 000 Bytes** (JSON in UTF-8,
  `ui_bloecke.DATEN_DECKEL_BYTES_JE_MODUL`) — 250 volle Punkte passen hinein.
- Fehlt das Modul im Register, passt die Hauptversion nicht oder fehlen die Daten, zeigt das
  Widget die **Textfassung** (`block.text`).
- Importe nur aus `_vertrag/` und Einzeldateien von `@boerdi/ui`, nie aus der Shell oder dem
  Sammel-Export (ESLint prüft das).
- Barrierefrei nach WCAG 2.2 AA, bedienbar ab 320 px, Texte de und en.
- **Ansagen:** Die Module stehen im Verlauf (`role="log"`). Er sagt ein Modul einmal an, wenn es erscheint, und wieder,
  wenn sich sein Status ändert; danach steht der Block auf `aria-live="off"` (`ui-bloecke.component.ts`). Was sich
  beim Bedienen ändert, sagt das Modul selbst über **eine bleibende** `role="status"`-Zeile, sonst hört es niemand.
  Bei nachgeladenen Modulen sagt der Platzhalter den Wechsel auf „nur lesen“ an: Das Modul markiert seinen Satz dazu
  mit `data-stand` und sagt ihn nicht noch einmal selbst.
- **Einheitlich** (e2e `module-bedienung.spec.ts`): der Titel ist eine `h3`, Überschriften darin liegen darunter; Kasten
  und Knöpfe aus `_bausteine.scss`. Ein Abschnitt zum Aufklappen trägt das Dreieck davor, ein Zusatztext im Satz den Pfeil
  dahinter; ein Klappknopf ohne `summary` sagt offen, dass er schließt („Liste ausblenden“). Was in edu-sharing liegt, heißt
  „Inhalt“, im Upload „Datei“.
- **Tasten:** Kombinationen mit Alt, Strg oder Cmd gehören dem Browser, außer das Modul belegt sie selbst.

---

### 2.5 Nachgeladene Module (`laden: "bei_bedarf"`, Paket U3-0)

Das Widget ist eine Datei mit festem Budget (`check-widget-budget.mjs`, Warnung ab 225 kB gzip).
Selten gebrauchte oder große Module kommen deshalb **nicht** ins Haupt-Bündel, sondern in ein eigenes:

- **Quelltext:** `ui-<name>/ui-<name>.element.ts` statt der Komponente — ein rahmenloses Custom Element
  `boerdi-ui-<name>` (kein `@angular`-Import; das Bündel-Skript weist ihn ab). **Pflicht:** nur
  definieren, wenn der Name frei ist (`if (!customElements.get(name)) customElements.define(…)`) — ein
  Bündel kann zweimal laufen (zwei Widgets mit verschiedener API-Basis, Skript nach Fristablauf). CSS-Dateien werden als
  Text importiert und in den Shadow Root gesetzt. Styles nur über die M3-Tokens (`--mat-sys-*`, erben in
  den Shadow Root). **SCSS (seit Paket BU-2):** eine `ui-<name>.element.scss` übersetzt
  `npm run module:register` mit dem dart-sass des Projekts nach `ui-<name>.stil.generated.ts` (`STIL`,
  eingecheckt; `--pruefen` in CI meldet einen veralteten Stand). So nutzt ein Element dieselben
  SCSS-Bausteine wie die Komponenten (etwa `_baum/_baum.scss`) statt eines Nachbaus als Zeichenkette.
- **Widget-Teile ohne Manifest (seit Paket BU-3):** Selten gebrauchte Teile des Widgets, die kein
  UI-Modul sind (kein KI-Werkzeug, nicht im Register), liegen unter
  `frontend/projects/ui/src/nachgeladen/ui-<name>/ui-<name>.element.ts`. Bau, Index, SRI, Pfad und
  Stil-Erzeugung sind dieselben wie bei den Modulen. Ein Name darf nur einmal vorkommen. Das erste
  ist das Debug-Panel (`ui-debug-panel`, Hülle `ui/src/debug/debug-panel-huelle.component.ts`).
  **Begriffe im Widget (Querschnitts-Review Q-12):** „Vorgang“ ist die gespeicherte Arbeit einer
  Person (Liste „Meine Vorgänge“); „Ablauf“ ist, was darin läuft (Leiste); „Auftrag“ ist ein Job bei
  der b-api. „Fortsetzen“ heißt immer: in das Gespräch eines Vorgangs wechseln — die Leiste klappt
  dagegen nur „Ein“/„Auf“. Ein neues Gespräch übernimmt nie still einen Vorgang (Entscheid E-F,
  2026-11-20; `docs/ablaeufe.md`, „Gespräch und Vorgang“): nur „Fortsetzen“ und „Meine Vorgänge“
  führen zurück. Die Bot-Texte „Neues Vorhaben“ (beginnt einen neuen Vorgang) und
  „Arbeitsstand löschen“ (alle Vorgänge **und** das hochgeladene Dokument) bleiben bewusst.
  **Dev-Server:** `ng serve widget` bindet den leeren `nachlade-index.ts` ein, dort lädt kein
  nachgeladener Teil (Module zeigen ihre Textfassung, das Debug-Panel seinen Ladefehler). Zum
  Ausprobieren `npm run build:widget` (tauscht den Index per `fileReplacements`).
- **Vertrag** (`ui-module/_nachladen/element-vertrag.ts`): Der Platzhalter setzt am Element die
  Eigenschaften `daten`, `kontext`, `host` und `beschaeftigt` — bei jeder Änderung neu, am **selben**
  Element (eigener Zustand bleibt). `host` ist eine eingefrorene Brücke mit den Methoden des Block-Hosts
  **ohne** `markdown` und `treffer` (beide hängen an Angular); die Fähigkeiten aus dem Manifest gelten wie
  bei Komponenten. Das Element zeichnet sich bei jeder Zuweisung neu.
- **Register:** `npm run module:register` trägt den gemeinsamen Platzhalter
  (`_nachladen/nachlade-platzhalter.component.ts`) und den Element-Namen ein; nichts vom Modul landet im
  Haupt-Bündel.
- **Build:** `npm run build:widget` ruft zuerst `scripts/build-nachlade-module.mjs`: esbuild (`iife`,
  klassisches Skript wie das Widget) → `dist/widget-module/ui-<name>.<sha256-8>.js` und der Index
  `ui/ui-bloecke/nachlade-index.build.ts` (Datei + SRI `sha384`, **nicht eingecheckt**), den der Build per
  `fileReplacements` statt des leeren `nachlade-index.ts` einbindet. Zuletzt setzt
  `scripts/build-widget-huelle.mjs` das Haupt-Bündel in eine Hülle (der Angular-Builder schreibt es ohne;
  Prüfung `npm run check:huelle`, auch für die Module). Budget: je Modul ≤ 30 kB gzip, für alle gleich (Nutzer-Entscheid
  16.12.2026; vorher 20 kB mit den Ausnahmen `ui-upload` 26 kB und `ui-strukturentwurf` 22 kB),
  zusammen ≤ 75 kB (vorher 70; `scripts/check-module-budget.mjs`, auch in CI).
- **Laden:** `ui/ui-bloecke/nachladen.ts` hängt beim ersten Block ein `<script>` mit `integrity` und
  `crossorigin="anonymous"` an; Adresse = API-Basis ohne `/api` + `/widget/module/<datei>`, jede Adresse
  **je Seite** einmal (auch bei zwei Widgets), Frist 10 s, nach einem Fehler darf ein späterer Block neu
  versuchen. Verlangt die Gastseite Trusted Types, geht die Adresse durch die Richtlinie
  `boerdi-ui-module` (eine je Seite), die nur gehashte Bündel unter `/widget/module/` zulässt. Scheitert etwas (Netz, SRI, CSP, kein Index-Eintrag), zeigt der Platzhalter
  die **Textfassung** des Blocks — wie bei einem unbekannten Modul.
- **Auslieferung:** `GET /widget/module/{datei}` (Backend `api/widget.py`): nur gehashte Namen aus
  dem Modul-Ordner, unveränderlich gecacht, CORS `*` (sonst prüft der Browser das SRI nicht),
  `nosniff`. Im Image ist das `widget_dist/module/` (das Dockerfile kopiert `dist/widget-module`
  dorthin); lokal zeigt `WIDGET_MODULE_DIR` direkt auf `frontend/dist/widget-module` — ein Ordner
  unter `dist/widget/browser` bräche die Einzeldatei-Schranke des Widget-Budgets. Die E2E-Harness muss
  die Bündel von dort mit CORS ausliefern (kommt mit dem ersten Modul, U3-1).
- **Einbettung mit strenger CSP:** `script-src` muss den Ursprung des Widgets erlauben (wie für das
  Widget selbst); Seiten, die nur Nonces oder Hashes zulassen, sehen die Textfassung.
- **Dev-Build, Tests, Studio:** der Index ist leer → Textfassung, solange niemand einen eigenen Lader
  setzt (Eingabe `nachladen` von `<boerdi-ui-bloecke>`).

## 3. Wie ein Block entsteht und ankommt

Drei Wege führen zu einem Block. Alle enden in `ui.ui_bloecke` der Antwort und im Verlauf.

**a) Die KI ruft ein Modul-Werkzeug** (`agent: true`, `ui_module/werkzeuge.py`)

- **Agent-Modus:** automatisch angeboten, wenn das Widget das Modul meldet
  (`environment.ui_module`) und das Studio es für den Agenten nicht abgeschaltet hat
  (`services/agent_tools.py`). Ein Widget von vor U1 meldet nichts und bekommt kein Modul.
- **Muster-Modus:** nur, wenn das Muster es unter `tools:` nennt, das Widget es meldet und es
  aktiv ist (`services/response_tool_selection.py`, U-F4). `phase3_modulate` trennt die Module
  als `ui_werkzeuge` von den MCP-Werkzeugen.
- Der Aufruf wird gegen `eingabe` geprüft; ein Fehler geht samt Pfad an die KI zurück.
- Anzeigend: Ergebnis „OK“, die Schleife läuft weiter. Abfragend: die Runde endet wie
  `respond_to_user`, ohne Schnellantworten (`services/agent_loop.py`,
  `services/tool_loop_module.py`).

**b) Abgeleitet an der API-Grenze** (`ui_module/abgeleitet.py`, `api/publikum.py`)

- `ui_trefferliste` aus `cards`, `query_metas` und `pagination`; `ui_linkbox` aus `web_links`.
  Live aus der fertigen Antwort, im Verlauf aus den gespeicherten Feldern.
- Das Muster wählt mit `ui_module: [ui_trefferliste, ui_linkbox]`; fehlt der Schlüssel, gelten
  alle, `[]` heißt keine. Im Agent-Modus gelten alle. Studio-Schalter wirken auch hier.
- Kennung = Hash aus Modul und Daten (siehe §7).

**c) Das System setzt den Block**

- `ui_inhaltsrahmen` entsteht im Trichter `services/turn_persist.py` aus jedem Dokument: dem
  Dokument-Werkzeug `ui_inhaltsrahmen` (Alias `zeige_dokument`), Volltext (M17),
  Lernpfad-Direktaktion und Schreib-Vorschau. Dokumente stehen vor allen anderen Blöcken.
- Die **Freigabe-Box** vor einem Kestra-Flow über den MCP (Paket N4) ist derselbe Block mit dem Feld
  `freigabe` (nur System). Sie entsteht nicht im Trichter, sondern im Ablauf
  (`services/ablauf/auftrag_freigabe.merken`, angehängt in `zug_basis.antwort`): Zahl, überschriebene Felder, Probleme, Liste eingeklappt, Knöpfe
  „Freigeben“/„Abbrechen“ (Direktaktionen `ablauf_auftrag_freigeben`/`ablauf_auftrag_verwerfen`).
  Die Box-Daten tragen weder nodeIds noch den Schlüssel der Vorschau; nach dem nächsten Zug ist die
  Box `veraltet`. Ablauf und Regeln: [`ablaeufe.md`](ablaeufe.md), „Aufträge, die schreiben“.
- Die Direktaktion `show_collection_tree` baut einen Themenbaum ohne KI (für ältere Widgets).

**Antwortweg abfragender Module**

1. Das Modul ruft `host.antworten(daten, text)`; die Shell sendet einen Zug mit
   `ui_antwort {block_id, daten}` und `text` als Nutzerblase.
2. `services/ui_antwort.py` schließt im ersten Knoten die offene Frage der Sitzung und prüft
   die Antwort gegen Frage und `antwort`-Schema (`ui_module/antwort.py`). Ungültig → still
   verworfen, der Text zählt wie getippt. Bei offener Schreib-Abnahme zählt sie als NEIN.
3. Die geprüfte Antwort steht gerahmt vor der Nachricht an die KI; ohne Antwort die
   übergangene Frage selbst. Gespeichert als `_ui_antwort` an der Nutzernachricht.
   Für die Sicherheitsprüfung sind Titel eines nicht bearbeiteten Entwurfs Namen, auch wenn er aus
   der Redaktion kam: Moderation, dazu ein Krisenwort als Hinweis mit Hilfsnummern, keine Sperre
   („Suizid-Prävention“ ist ein Thema). Erst was die Person hier bearbeitet, gilt als ihr Text.
   Weist der Server den Zug ab (Drosselung, Moderation ausgefallen), öffnet er die Frage wieder
   (`ui.frage_wieder_offen`); der Verlauf zeigt sie dann als `offen`.
4. Im Verlauf wird der Block `beantwortet` (mit Antwort) oder `veraltet`. Jeder andere Zug der
   Person macht offene Fragen im Widget sofort `veraltet` — auch Karten-Aktionen, „Weitere laden“
   und der Tour-Start; nicht Kontext-Ping, Tour-Tick und das Nachladen im Themenbaum (kein Zug).
   Lehnte der Server den Zug sicher ab (`frageNochOffen`: „beschäftigt“, 4xx außer 408, oder ein
   Netzfehler auf jedem versuchten Weg), öffnet das Widget genau die Fragen wieder, die dieser Zug
   schloss — nicht nach einem späteren Zug und nicht in einer anderen Sitzung. Ist es ungewiss (Frist,
   5xx, 408, oder „beschäftigt“ erst beim zweiten Versuch nach einem Netzfehler), bleiben sie zu; nur
   die eigene Modul-Antwort öffnet auch dann, damit die Person ihre Eingaben noch einmal senden kann.

**Datenquelle** (`ui_module/datenquelle.py`)

- Die KI sieht nur die `argumente` mit der Beschreibung aus dem MCP-Werkzeug-Katalog.
- Argumente, die der bereitgestellte MCP-Server nicht kennt, sieht sie nicht (N3, 2026-11-14):
  `collection` und das Fach dazu stehen im Manifest des Themenbaums, angeboten werden sie erst,
  wenn der Server sie führt (`services/mcp/faehigkeiten.py`).
- Angeboten wird das Modul nur, wenn sein Werkzeug im Zug verfügbar ist (Studio, Sperren,
  Modus der Einbettung).
- Das Backend ruft das MCP-Werkzeug selbst (`call_mcp_tool_status`, mit Cache und Zugang),
  formt die Daten und prüft sie gegen `eingabe`. Die KI bekommt nur eine Quittung ohne Knoten.
- Nachladen ohne Zug: `POST /api/ui/themenbaum/zweig` (`api/ui_themenbaum.py`) — öffentlich,
  gedrosselt, ohne KI, nichts gespeichert. **Betrieb:** Ein Proxy vor dem Backend (etwa die B-API)
  muss `/api/ui/*` durchreichen; sonst scheitert das Aufklappen („nicht geladen“), während
  `/api/chat` geht. Die Konsole des Widgets nennt dann den Status
  (`boerdi: Unterthemen nicht geladen — StreamHttpError status=404`).

**Dienst** (U2, `ui_module/dienst.py`, `ui_module/aufruf.py`)

- Die KI sieht nur den Auftrag (`dienst.parameter`); der Aufruf wird dagegen geprüft, der Dienst
  erzeugt die Block-Daten, das Backend prüft sie gegen `eingabe` und die Deckel des Moduls.
- Asynchron wie die Datenquelle: die Schleifen fragen `werkzeuge.ist_asynchron` und rufen
  `aufruf.asynchron(name, args, Umgebung)`. Die `Umgebung` trägt den Token-Zähler des Zugs, das
  Fristende des Laufs und den mitgeschickten Entwurf der Person (`vorlage`).
- Heute drei Dienste (`dienst._DIENSTE`): `upload_angebot` (Grenzen und Orte für `ui_upload`),
  `strukturabgleich` (Entwurf gegen eine Sammlung, ohne LLM) und `strukturentwurf` — **nur über
  das Verfahren v2** (Plan 2026-12-15, TV-4;
  Nachbau des Themenbaum-Generators, `services/strukturentwurf_v2.py`, Treiber
  `TOPIC_TREE_DRIVER` = `local` (Vorgabe) oder `generator`; ein alter Wert `classic` gilt als
  `local`, mit Warnung im Log). Jeder Fall — Thema, Dokument, Materialien, Ordner, beides,
  Vertiefen, Ergänzen, Ändern — wird über `themenbaum_v2/anfrage_bau.py` zu EINER Anfrage v2
  (Gliederungsdokumente als `items[].fulltext` mit `use: structure`, höchstens drei, je bis
  300 000 Zeichen; Materialien nur mit Metadaten als Items mit `use: content` und
  `options.assign_contents`; Ordner als `folders` bzw. `Item.path`; eine Vorlage als
  `current_tree` mit `mode: refine`). Eine Vorlage geht nur so weit hinaus, wie die
  Sicherheitsprüfung sie sah (`strukturentwurf_v2._schuetzen`, beim Vertiefen, Ergänzen und
  Ändern gleich): ohne Beschreibungen, Schlagworte, Kurztitel, Herkunft und Beschreibung des
  Entwurfs der Person, Punkte jenseits der Kompaktfassung gesperrt und ohne Titel, Kennungen
  ersetzt; danach kommt alles über den Schlüssel zurück. Der Parameter `ordnung` (nur über `agent.feste_argumente`
  eines Ablaufs): `beides` kombiniert Dokument, Ordner und Materialien; `ordner` (auch mit
  `vorlage`) ergänzt die Vorlage aus den Ordnern um Themen der Gliederung (`refine` mit dem
  Strukturdokument als Eingang). Was als Text ans Modell geht, ist vorher moderiert
  (`ui_module/dienst_quellen.py`): genau die Dokumenttexte der Anfrage ganz in Stücken
  (`dienst_ganztext`), ohne Urteil im Modus `open` nur ihre Überschriften; Ordner- und
  Dateinamen, die Angaben der Materialien und die Metadaten der Gliederungsdateien
  (`ui_module/dienst_dokument.gliederung_angaben`) je für sich — ein abgewiesener Zusatz fällt
  allein weg. Danach: Fundstellen (aus `origin`), `gelesen` (nur Anzeige,
  `ui_module/dienst_dokument.gelesen`; eine Vertiefung trägt es nicht weiter), Inhalte zurück aus
  der Anfrage, Vokabular, Schema und Deckel. Das Ergebnis ist ein Baum v2 (`wlo.themenbaum@2`,
  `themenbaum_v2/baum.py` liest, `baum_bau.py` baut); Chatbot-Angaben stehen unter
  `metadata.generation.boerdi`. Die Zuordnung der Materialien macht das Verfahren
  (`assign_contents`); was keinem Punkt zugeordnet ist, steht in `unassigned`. Fach und Stufe
  gleicht der Dienst mit dem WLO-Vokabular ab (`services/strukturentwurf_vokabular.py` über
  `services/mcp/vokabular_labels.py`, Paket N2); Unbekanntes verwirft er mit Hinweis.
- **Seit TV-6 entfernt:** das alte Erzeugungsverfahren (Ebenen 1–3 mit eigenen Prompts,
  `ausstehend`-Runde, Ganztext-Fenster, Vorwärmen, Zuordnung per Einbettung) und das alte Format
  `wlo.sammlungsstruktur@1` samt Lese-Adapter; seit TV-7 auch das Feld `ausstehend`
  („Unterthemen fehlen noch“) in Manifest, Modul und Kompaktfassung. Ein Entwurf im alten Format (Teil `draft`,
  mitgeschickte Vorlage, gemerkter Entwurf) gilt als keiner; das Widget zeigt alte Blöcke im
  Verlauf als Text.
- Den letzten Entwurf merkt sich die Sitzung (`ui_module/strukturentwurf_merken.py`, nach der
  Sicherheitsprüfung, die 5 Züge nach dem Antwort-Zug): als `vorlage` späterer Züge und als Rahmen
  `[DEIN LETZTER ENTWURF]`. Die Brücke „Als Entwurf bearbeiten“ vergisst ihn; über 60 000 Zeichen
  ohne Beschreibungen/Schlagworte gemerkt, dann lehnt `erneut_zeigen` ab (Vertiefen geht).

---

## 4. Neues Modul ergänzen — Schritt für Schritt

1. **Gerüst anlegen** (in `frontend/`):
   ```bash
   npm run module:neu -- merkliste              # anzeigend
   npm run module:neu -- bewertung --abfragen   # abfragend, mit antwort-Schema
   ```
   Legt `ui-<name>/` mit Manifest, Komponente, SCSS, Spec (rendert jedes Beispiel) und README
   an und erzeugt danach das Register. Vorgaben im Manifest: `agent: false`,
   `datenquelle: null`, Textfassung `markdown` aus Feld `text`, ein Beispiel.
2. **Manifest ausfüllen:** Beschreibung, `wann`/`nicht_wann`, `eingabe` mit `description` je
   Feld, `faehigkeiten`, `darstellung.platz`, mehrere Beispiele. `agent: true`, wenn die KI es
   rufen soll.
3. **Komponente bauen:** Texte de/en im Modul (nach `kontext().sprache`), alles nach außen über
   den Host, `nurLesen` beachten. Das Repository heißt in sichtbaren Texten edu-sharing, nicht WLO
   (`node --test scripts/ui-texte.test.mjs` prüft alle Module, auch in CI).
4. **Register erneuern:** `npm run module:register` schreibt
   - `frontend/projects/ui-module/src/register.generated.ts` (statischer Import, Laufzeit-Felder),
   - `backend/src/boerdi/ui_module/manifeste.json` (alle Manifeste vollständig),
   - `backend/src/boerdi/ui_module/manifest.schema.json` (Kopie des Schemas).
5. **Studio-Spec ergänzen:** das Manifest in
   `frontend/projects/studio/src/app/views/ui-modul-vorschau.component.spec.ts` importieren und
   in `MANIFESTE` aufnehmen (der Test verlangt es).
6. **Prüfen:** in `frontend/` `npx ng test ui-module`, `npx ng test studio`,
   `npm run module:register -- --pruefen`, `npm run budget`, `npm run check:tokens` und
   `npm run check:radii`; in `backend/` `uv run pytest tests/test_ui_modul_katalog.py` und bei
   neuem Werkzeug die Tests, die die Modul-Menge festschreiben (§4.2).
7. **README** des Moduls schreiben, Änderungsnotiz unter `docs/aenderungen/`.

### 4.1 Automatisch erkannt und eingebunden

| Was | Wo | Bedingung |
|---|---|---|
| Komponente im Widget-Bündel, Register-Eintrag | `register.generated.ts` | nach `module:register` |
| Widget meldet das Modul (`environment.ui_module`) | `chat-shell.component.ts` (`Object.keys` des Registers) | — |
| Backend-Katalog samt Schema- und Beispiel-Prüfung | `ui_module/katalog.py` liest `manifeste.json` | — |
| Darstellung im Platzhalter, Host mit den Fähigkeiten, Textfassung als Rückfall | `ui-bloecke.component.ts` | Fähigkeit im Vertrag vorhanden |
| Werkzeug für den Agenten aus dem Manifest, Prüfung gegen `eingabe`, Block, Quittung | `werkzeuge.py`, `agent_loop.py` | `agent: true`, ohne Datenquelle |
| Werkzeug im Muster-Modus, Auswahl im Studio-Katalog `tools` | `response_tool_selection.py`, `config_choices.py` | Muster nennt es unter `tools:` |
| Abfragend: Ende der Runde, offene Frage, Status im Verlauf, Veralten im Widget | `agent_loop.py`, `antwort.py`, `fragen-status.ts` | Antwortform wie `ui_entscheidung` (§7) |
| Studio-Seite „UI-Module“: Liste, Angaben, Vorschau mit echter Komponente, Schalter | `GET /api/config/ui-module`, `ui-module.component.ts` | — |
| Werkzeug-Übersicht und Prompt-Vorschau des Agenten | `agent_tool_overview.py`, `agent_prompt_preview.py` | `agent: true` |
| Evaluation: gemeldet in jedem Lauf, `ui_any`/`ui_none`, Modul-Nutzung | `evals/run_golden.py`, `services/eval/modul_nutzung.py` | — |
| CI-Wächter: Register aktuell | `.github/workflows/ci.yml` | schlägt fehl, wenn `module:register` fehlt |

### 4.2 Handarbeit nötig

| Fall | Was zu tun ist |
|---|---|
| Jedes Modul | Studio-Spec-Import (Schritt 5); Texte de/en im Modul; README |
| Abgeleitetes Modul (ohne Werkzeug aus der Antwort) | Bauregel in `ui_module/abgeleitet.py`, Name in `namen.ABGELEITETE`; Shell-Weiche, damit die alte Darstellung schweigt |
| Modul mit Datenquelle | Umformer in `datenquelle._UMFORMER` (Ergebnis → Block-Daten, Textfassung, Quittung) wie `ui_module/themenbaum.py`; das Werkzeug muss in `services/mcp/tool_defs.py` stehen. Ohne Umformer wird das Modul nicht angeboten |
| Nachladen ohne Zug für ein anderes Modul | eigener Endpunkt wie `api/ui_themenbaum.py` und eigene Host-Kette; `zweig` ist auf den Themenbaum zugeschnitten |
| Neue Fähigkeit oder Host-Aktion | Schema-Enum, `ModulFaehigkeit`, `ModulHost`, `BlockModulHost` (Freigabe), `WidgetModulHost` und Shell-Naht, `VorschauModulHost` im Studio, Studio-Text `uiModule.faehigkeit.<name>` |
| Abfragendes Modul mit anderer Antwortform | eine Datei wie `ui_module/strukturentwurf_antwort.py` und ein Eintrag (`Form`) in `antwort_formen.FORMEN`; `ui_module/antwort.py` bleibt unverändert; Gold-Zug `ui_antwort` in `evals/run_golden.py` kennt `ui_entscheidung` (`waehle`) und `ui_strukturentwurf` (`uebernehmen`) |
| Modul mit Dienst (U2) | Dienst in `ui_module/dienst._DIENSTE` eintragen (Auftrag prüfen, erzeugen, Block, Quittung); ohne Eintrag wird das Modul nicht angeboten. Ruft der Dienst MCP-Werkzeuge, nennt das Manifest sie unter `dienst.braucht` (U4) — sonst umginge das Modul deren Sperre. Ein Werkzeug, das der Dienst nur nebenbei nutzt, prüft er selbst gegen `Umgebung.verfuegbar` (die im Zug angebotenen Werkzeuge; U5). Im Muster-Weg sind das nur die `tools:` des Musters |
| Vom System gesetztes Modul | Code an der Stelle, die den Block baut (wie `turn_persist` oder `themenbaum_aktion`) |
| Textfassung `link_liste` oder `zusammenfassung` | eigene Textfassung bauen; der allgemeine Weg kennt nur `markdown` (Text-Feld) und `nummerierte_liste` |
| Muster soll das Modul nutzen | `tools:` (Werkzeug) oder `ui_module:` (abgeleitet) im Muster-Seed bzw. im Studio; heute nennt kein Seed ein Modul |
| KI soll das Modul gezielt wählen | Werkzeugbeschreibung schärfen **und** eine Regel in den Master-Skill (`docs/skills/vorgehen-knapp.md`, live im Knoten) oder die Rollen-Vorgabe, dann Golden-Lauf. Die Beschreibung allein reichte für `ui_entscheidung` nicht (Golden-Lauf 2026-11-03: der Agent wählte das Auswahlfeld erst mit der Master-Skill-Regel) |
| Tests, die die Modul-Menge festschreiben | z. B. `test_config_choices.py`, `test_agent_prompt_preview.py`, Golden-/Eval-Tests mit Modullisten |
| Gold-Abläufe | `ui_any`/`ui_none` in `evals/ui-module-flows.yaml` von Hand |

---

## 5. Wo eingliedern

| Ebene | Datei/Ort | Wann anfassen |
|---|---|---|
| Modul | `frontend/projects/ui-module/src/ui-<name>/` | immer |
| Vertrag | `frontend/projects/ui-module/src/_vertrag/` | neue Fähigkeit, neues Manifest-Feld, neue Host-Methode |
| Register (erzeugt) | `register.generated.ts`, `backend/src/boerdi/ui_module/manifeste.json` | nie von Hand; `npm run module:register` |
| Widget-Platzhalter und Host | `frontend/projects/ui/src/ui-bloecke/` | neue Fähigkeit oder Aktion |
| Shell | `frontend/projects/ui/src/shell/chat-shell.component.{ts,html}` | Host-Naht, alte Darstellung abschalten |
| Backend-Katalog, Werkzeuge, Schalter | `backend/src/boerdi/ui_module/` | Datenquelle, Ableitung, Antwortform |
| Schleifen | `services/agent_loop.py`, `services/tool_loop_module.py` | nur bei neuem Aufrufmuster |
| Muster | `backend/seeds/03-patterns/*` (`tools:`, `ui_module:`) | Modul im Muster-Modus nutzen |
| Schalter | Studio „UI-Module“ → `display_rules.ui_module {aus, agent_aus}` | Betrieb |
| Öffentliche API | `api/schemas_ui.py`, `docs/api/*` | nur bei Vertragsänderung (OpenAPI neu erzeugen) |
| Studio-Vorschau | `views/ui-modul-vorschau*.ts`, `i18n/catalogue/ui-module.ts` | Spec-Import; neue Fähigkeit |
| Evaluation | `evals/ui-module-flows.yaml`, `evals/run_golden.py` | Abläufe; neue Antwortform |

---

## 6. Aktuelle Module

| Modul | Art | Entsteht durch | Datenquelle | Fähigkeiten | Platz | seit |
|---|---|---|---|---|---|---|
| [`ui_inhaltsrahmen`](../frontend/projects/ui-module/src/ui-inhaltsrahmen/README.md) | anzeigen | System (Trichter): Dokument-Werkzeug, Volltext, Lernpfad, Schreib-Vorschau; Freigabe-Box vor Kestra aus dem Ablauf (N4) | — | drucken, herunterladen, auftrag | oben | U1-b |
| [`ui_linkbox`](../frontend/projects/ui-module/src/ui-linkbox/README.md) | anzeigen | abgeleitet aus `web_links` | — | oeffnen | unten | U1-c1 |
| [`ui_trefferliste`](../frontend/projects/ui-module/src/ui-trefferliste/README.md) | anzeigen | abgeleitet aus `cards`, `query_metas`, `pagination` | — | oeffnen | unten | U1-c2 |
| [`ui_entscheidung`](../frontend/projects/ui-module/src/ui-entscheidung/README.md) | abfragen | Modul-Werkzeug (`agent: true`) | — | antworten | oben | U1-d |
| [`ui_themenbaum`](../frontend/projects/ui-module/src/ui-themenbaum/README.md) | anzeigen | Modul-Werkzeug; Direktaktion `show_collection_tree` | `browse_collection_tree` (mit `order: "position"`, wenn der Server den Wert führt, SW-5) (`depth: 2`, `maxResults: 31`) | oeffnen, nachladen | oben | U1-e, U1-h |
| [`ui_strukturentwurf`](../frontend/projects/ui-module/src/ui-strukturentwurf/README.md) | abfragen, **nachgeladen** (seit BU-2) | Modul-Werkzeug mit **Dienst** `strukturentwurf`; Direktaktion `edit_collection_as_draft` (Brücke aus dem Themenbaum); mit `collection-tree-events` Abgleich mit der Bearbeitungsansicht der Gastseite (`collectionTreeProposed`/`…Confirmed`, Endpunkte `/api/ui/strukturentwurf/vorschlag` und `/redaktion`, Direktaktion `apply_collection_tree`, Format v2: Kurztitel, Vorgaben-Kopf Fach/Stufe/Zielgruppe, Status je Punkt — Plan 2026-12-15; Fach/Stufe/Zielgruppe als Mehrfachauswahl an Kopf und Punkt — MS-1, Plan 2026-12-16; Aufbau Kopf → Baum → einzeilige Umbau-Leiste mit Symbolknöpfen → zugeklappt „Knoten bearbeiten“ und „Vorgaben für alle Knoten“ — Gestaltung 2026-12-17); Werkzeug `strukturentwurf_aus_ordnern` im Ablauf „aus Ordnern“ (`quelle: ordner`; der Knopf in `ui_upload` ist seit TG-2 entfallen) | — | antworten, herunterladen | oben | U2 |
| [`ui_upload`](../frontend/projects/ui-module/src/ui-upload/README.md) | abfragen, **nachgeladen** (`laden: bei_bedarf`) | Modul-Werkzeug mit **Dienst** `upload_angebot` | — | antworten, hochladen, oeffnen | oben | U3-1, U3-2, U3-3, U (ein Upload-Weg) |
| [`ui_strukturabgleich`](../frontend/projects/ui-module/src/ui-strukturabgleich/README.md) | anzeigen, **nachgeladen** | Modul-Werkzeug mit **Dienst** `strukturabgleich` (ohne LLM; liest den Teil `draft`); mit `abdeckung: true` Lücken in ganz edu-sharing; seit UE-C (Plan 2026-12-24) als Baum mit einer Zeile je Punkt, groß zugeklappt mit Summe | `browse_collection_tree` im Dienst (`depth: 2`, mit Inhaltszahlen; `dienst.braucht`); führt der Server `list_collection_tree`, liest der Dienst damit bis Ebene 4 (SW-4); `count_wlo_content_matches` nur, wenn im Zug angeboten | oeffnen | oben | U4, U5 |
| [`ui_fortschritt`](../frontend/projects/ui-module/src/ui-fortschritt/README.md) | anzeigen, **nachgeladen** | nur der Ablauf-Treiber, wenn ein `auftrag`-Schritt startet (`agent: false`) | — | auftrag | oben | K1b, K2b (Abbrechen) |

**Ein Datenformat für beide Themenbäume (Plan 2026-12-25):** `ui_themenbaum` und `ui_strukturentwurf`
tragen einen Baum v2 (`wlo.themenbaum@2`: `metadata`, `collection[]` mit `key`, `title`, `nodeId`,
`subcollections`), ebenso die nachgeladenen Zweige. Was nur der Chatbot braucht, steht je Punkt unter
`metadata.generation.boerdi.knoten[key]`, alles optional: `inhalte_anzahl` (Inhalte **einschließlich
Unterthemen**, aus `contentsCount`, ohne Zusatzabruf), `url`, `mehr`, `nicht_lesbar`. Beide Module zeigen
die Anzahl neben dem Titel; sie gilt nur, solange der Punkt dieselbe `nodeId` trägt. Ein `key` gilt nur
in seiner Antwort. Die Typen stehen in `_baum/baum-format.ts`. Der Strukturabgleich zählt dagegen, was
**direkt** in einer Sammlung liegt. Das frühere Anzeigeformat (`titel`, `knoten`, `kinder`) ist
entfernt; Blöcke `ui_themenbaum` Version 1 in alten Chats zeigen ihre Textfassung mit Links.

**Zwei Anwendungsfälle, zwei Module (U2):** `ui_themenbaum` zeigt **nur Bestand** („Aus edu-sharing“) —
die Knoten laufen nie durchs Modell. `ui_strukturentwurf` ist eine **neue** Gliederung („Entwurf
(KI)“ bzw. „Entwurf (aus edu-sharing)“), bearbeitbar, herunterladbar, übernehmbar; ihr Stand geht kompakt
an die KI. Erkennung: Werkzeugbeschreibungen schließen sich aus, der Master-Skill regelt den
mehrdeutigen Fall („Themenbaum für <Fachportal>“ → Bestand + Schnellantwort „Neue Gliederung dazu
entwerfen“; „entwirf / gliedere / neue Struktur / Unterrichtsreihe“ → Entwurf).

**Ordner erfassen (U3-1):** `ui_upload` liest einen Ordner im Browser (Knopf oder Ablegen) und zeigt
ihn als Baum mit Dateizahlen; die Person setzt Rollen (seit Plan 2026-11-20, P1: „Gliederung“,
„Material“, „Gliederung und Material“, „Nicht verwenden“ — technisch `struktur`, `inhalt`, `beides`,
`ignorieren`; Einzelheiten unter „Ort, Rollen und Erschließung“ unten). Zurück
gehen Ordner- und Dateinamen mit Zahlen; hochgeladen wird nichts. Seit Plan 2026-11-16, TG-3a trägt
jeder Ordner seine Dateien (`dateiliste`: feste Nummer `i`, Name, Endung, Größe, Rolle) — daraus wird
der Teil `struktur` (`wlo.auswahl@1`), daneben bleibt `structure` (nur Ordner) als abgeleitete
Sicht. Die KI sieht davon nur eine Zusammenfassung („12 Dateien in 3 Ordnern, davon 1
Strukturdokument“), nie die Namen; die Sicherheitsprüfung liest sie gedeckelt. Beim Übertragen nach
WLO trägt jede Datei dieselbe Nummer `i` (TG-3b, Teil `ablage`). Seit Plan 2026-11-16
(TG-1/TG-2) ist das Feld **zielneutral** (`zweck: bereitstellen`): es stellt nur bereit, der Knopf
„Als Themenbaum-Entwurf übernehmen“ (Entwurf ohne LLM) ist entfallen. Die Rahmen `[ORDNER …]` und
`[DOKUMENT …]` sagen, was bereitliegt; die KI fragt, was die Person damit will, und schlägt Abläufe
vor. Alte Antworten (`ordner_als_entwurf`, `dokument.ziel`) hebt die Antwortform vor der
Schema-Prüfung an (`Form.rueckwaerts`). Die Antwortformen abfragender Module stehen seit U3-1 in
einem Verzeichnis (`ui_module/antwort_formen.py`).

**Strukturdokument lesen (U3-2; seit Paket U in „Nur lesen“ (damals „Hier im Chat“) aufgegangen, s. u. — der Knopf „Lesen
lassen“ ist entfallen, Lesewege und Ablage blieben):** Ist in `ui_upload` ein Strukturdokument markiert und erlaubt es
das System (Studio „UI-Module → Hochladen“, Bereich `01-base/upload-config`; ohne WLO-Anmeldung nur
mit `dokument_ohne_anmeldung`), lädt das Modul genau diese Datei über die Host-Fähigkeit `hochladen`
an `POST /api/ui/dokumente`. Das Backend wandelt sie um (Kindprozess, Frist), gliedert sie, lässt
Übersicht und Anfang moderieren und legt Markdown + Gliederung an der Sitzung ab
(`dokument_uploads`, Frist nach letzter Nutzung, Aufbewahrungslauf); die Rohdatei bleibt nicht
liegen. Das Modul antwortet auf „Lesen lassen“ mit dem Befund, ohne Ziel (TG-1); der Rahmen
`[DOKUMENT DER PERSON …]` sagt der KI nur, was bereitliegt. Plan 2026-11-16, TG-3d/TG-3e: bis zu
fünf Strukturdokumente je Sitzung (Migration 0023), nacheinander gelesen; der Teil
`strukturdokument` im Vorgang verweist auf alle (Quelle `chatbot` mit `dokument:<id>`, nach der
Ablage in WLO Quelle `wlo` mit der node_id), ein Leser (`services/dokumente/strukturdokument`) holt
den Text je Quelle. Mehrere werden für den Entwurf ein Dokument mit einem Abschnitt oberster Ebene je
Dokument (Kennungen `d1-a3`, Fundstelle „Dokument › Abschnitt“), alle Deckel gelten insgesamt. Will die Person einen Themenbaum
daraus, ruft ein Ablauf oder die KI `ui_strukturentwurf` mit `aus_dokument: true`. Der
Dienst liest das Dokument serverseitig über einen Lader in der Umgebung (`services/dokumente/stand`).
Seit TV-4 (Plan 2026-12-15) geht es ganz moderiert als `fulltext` an das Verfahren v2 (TV-4b:
bis zu drei Dokumente, je bis 300 000 Zeichen; ohne Urteil im Modus `open` nur seine
Überschriften, siehe „Dienst“ oben). Moderiert wird in Stücken, die die Moderation in einem Aufruf
ganz prüft (≈ 30 600 Zeichen, 200 Überlappung), **nacheinander** (ein Platz je Entwurf);
beanstandet → `abgewiesen`, ohne Urteil oder nur teilweise geprüft bei `closed` →
`pruefung_fehlt` (`ui_module/dienst_ganztext`, an die Frist gebunden). Ein ungeprüfter Text (aus
WLO) zeigt vorher Gliederung (≤ 8000) und Anfang (≤ 1500) der Moderation
(`ui_module/dienst_dokument.uebersicht_und_anfang`). Fundstellen kommen aus `origin` des
Verfahrens, der Entwurf trägt `quelle: dokument`. Er trägt `gelesen` (`x-nur-system`, nur
Anzeige: je Dokument Name, Zeichen, Weg `ganz`/`gliederung`, Anfang, Abschnittstitel; nie an die
KI, nicht gemerkt, nicht in Antwort, Download oder Vertiefung). Das alte Verfahren (Ebenen,
Auszüge, Weg „ganz“ mit Vorwärmen) ist seit TV-6 entfernt.

**Ein Upload-Weg — „Wo verarbeiten?“ (Plan 2026-11-17, Paket U; Vertrag Teil a, Oberfläche Teil b):** Statt
„Senden“, „Lesen lassen“ und „Übertragen“ wählt die Person nach der Auswahl einen **Ort** und klickt
den Knopf dieses Orts (seit Plan 2026-11-20, P2: „Dateien lesen“ bzw. „Zur Vorschau“ — ein Knopf
„Hochladen“ heißt so nicht mehr); klein daneben „Nur Namen lesen (Inhalte bleiben auf
deinem Gerät)“. Das Backend liefert die Daten dafür, die Oberfläche übersetzt nur Codes. Wortlaut,
Rollen, Vorauswahl und Häkchen: Abschnitt „Ort, Rollen und Erschließung“ unten.

*Eingabe (setzt das System, `x-nur-system`):*

- `orte` — gerechnet in `ui_module/upload_orte.orte()` im laufenden Zug (`schalter` bleibt daneben
  ein Satz von Wahrheitswerten):
  ```json
  {"vorauswahl": "wlo|chat|namen",
   "chat":  {"geht": true, "ueber_grenze": "ueber_grenze|ueber_grenze_anmelden", "texterkennung": true},
   "wlo":   {"geht": true, "hinweis": "ohne_erschliessung",
             "grund_erschliessung": "flow_nicht_freigegeben|dienst_nicht_erreichbar"},
   "namen": {"geht": true}}
  ```
  Je Ort `geht`; gesperrt mit `grund`: `aus` (Studio aus bzw. der MCP führt die Stapel-Ablage nicht),
  `nur_angemeldet` (geht nach der WLO-Anmeldung), `ablauf` (der Ablauf lässt den Ort nicht zu).
  `hinweis: ohne_erschliessung` = WLO geht als Ablage, aber ohne Kestra-Metadaten (der
  Metadaten-Flow ist nicht startbar). Seit Plan 2026-11-20 (Review P2, Befund 3) steht daneben der
  Grund `grund_erschliessung`: `flow_nicht_freigegeben` (der MCP trägt, der Flow ist aber nicht
  freigegeben — Oberfläche „in diesem Chat nicht freigegeben“) bzw. `dienst_nicht_erreichbar` (kein
  Träger: MCP fehlt oder ist kurz weg — „der Dienst dafür ist gerade nicht erreichbar“); unbekannte
  Codes lässt die Oberfläche weg.
  `chat.ueber_grenze`: der Code, den die Oberfläche zeigt, wenn die Auswahl die Grenzen überschreitet
  (dann ist „Nur lesen“ für diese Auswahl gesperrt) — `ueber_grenze_anmelden`, wenn eine
  Anmeldung den WLO-Weg öffnete, sonst `ueber_grenze`. `namen` geht immer.
  `chat.texterkennung: true` (Plan 2026-11-19, Paket C): gescannte PDF liest der Server per
  Texterkennung (`services/dokumente/ocr.aktiv`: Studio `ocr`, `DOCUMENT_OCR` nicht `off`, Anbieter
  mit Bildeingang). Die Oberfläche hängt dann an den Datenschutz-Satz „Gescannte Seiten gehen als
  Bild an das KI-Modell.“; liest der Server eine PDF länger als 5 s, sagt sie „Bei gescannten Seiten
  läuft eine Texterkennung – das kann bis zu anderthalb Minuten dauern.“ (sichtbar und angesagt; ob eine
  PDF gescannt ist, weiß erst der Server). Die Blase nennt danach „davon k per Texterkennung
  gelesen“ bzw. „per Texterkennung gelesen“/„alle …“ (Warnung `ocr` im Befund); in der Antwort
  steht davon nichts.
- Regeln (E13, seit Plan 2026-11-20 die Regel `auto`): angemeldet mit Ablage **und** Flow-Träger →
  Vorauswahl `wlo`, „chat“ Zweitwahl bis zur Grenze; ohne Anmeldung → `chat` bis zur Grenze, darüber
  nur `namen`; `wlo` ohne Anmeldung `nur_angemeldet`; angemeldet ohne Flow-Träger → `wlo` mit
  Hinweis, Vorauswahl `chat`. Sonst die erste wählbare von `chat`, `wlo`, `namen`. Liegt die
  Vorauswahl über der Grenze (chat), wählt die Oberfläche `wlo`, wenn es geht, sonst `namen`.
  **Welche Regel gilt, legt der Anwendungsfall fest (UO-5):** im freien Chat das Studio
  (`upload-config.vorauswahl`, Vorgabe `chat` — auch angemeldet), in einem Ablauf der Upload-Schritt
  (`vorauswahl`, Vorgabe `auto`). `wlo`/`chat` nehmen diesen Ort, wenn er geht, sonst gilt `auto`
  (`upload_orte.orte(vorzug=…)`). Die Sperrgründe bleiben globale Regeln im Code.
- `grenzen` zusätzlich `lokal_max_dateien` (Studio, 1–30, Vorgabe 10), `lokal_max_mb_gesamt` (1–200,
  Vorgabe 50) und `lokal_max_mb_datei` (= `max_mb`). Sie gelten **je Sitzung** für Inhalte und
  Strukturdokumente zusammen; das Backend erzwingt sie (s. u.). Seit Teil b dazu
  `lokal_aufbewahrung_h` (= Studio `aufbewahrung_h`, 1–72) — die Oberfläche nennt die Frist im kurzen
  Datenschutz-Satz und unter „Genauer“.
- Dienst-Argument `orte` (Liste aus `chat`, `wlo`, `namen`): schränkt die Orte ein, wirkt nur aus
  einem Ablauf (wie `vorauswahl`, `rolle_vorgabe` und `erschliessen`, s. u.); `namen` bleibt immer.

*Hochladen „Nur lesen“:* je lesbare Datei (pdf, docx, txt, md) `POST /api/ui/dokumente` mit
`session_id`, `block_id`, `datei` und neu `rolle` (`inhalt` | `struktur` | `beides`, Vorgabe `struktur`).
Antwort `{upload_id, name, format, befund, ueberschriften_vorschau, rolle, angaben?}` — `angaben`
nur bei Material (`inhalt`, `beides`): `{titel, beschreibung ≤ 400, schlagworte ≤ 8[, fach, stufe]}` (LLM über den
moderierten Anfang ≤ 4000 Zeichen; fehlt, wenn das LLM nichts lieferte — das Hochladen gilt
trotzdem). Nie der Text. Neue Fehlercodes: 409 `grenze_anzahl`, 413 `grenze_gesamt` (Grenzen der
Sitzung; vorab ohne Sperre, verbindlich unter der Sperre — es wird nichts verdrängt), dazu die
bekannten (`zu_gross`, `art_unbekannt`, `kein_text`, `abgewiesen`, `ausgelastet`, …). Paket C: eine
per Texterkennung gelesene PDF trägt im Befund die Warnung `ocr` (gekürzt: `gekuerzt`); fehlte jede
Seite (Anbieter, Frist), antwortet der Endpunkt 503 `ausgelastet`; ließ sich keine Seite rendern
(kaputt, Pixelbudget) 400 `unlesbar`; ist das Seitenbudget des Gesprächs aufgebraucht 429
`grenze_ocr`. Ein Format, das
nicht gelesen wird (etwa pptx), lädt die Oberfläche nicht hoch; es fehlt in `dateien`.

*Hochladen „In WLO“:* über `/api/ui/ablage/{vorbereiten,datei,abschluss}` (der Server
schreibt den Teil `ablage`); danach startet der Ablauf den Flow (Paket K). Seit Plan 2026-11-20 (P2,
P3) nimmt `vorbereiten` das Häkchen `erschliessen` (`StrictBool`, Vorgabe `false` — ältere Widgets
schicken nichts). Der Server hält es im Teil `ablage.erschliessen` nur fest, wenn die offene Frage ein
Häkchen zeigte (`haekchen`, gemerkt von `upload_antwort.merken`, wenn der Schritt `erschliessen`
ausdrücklich setzt) **und** der Metadaten-Flow startbar ist (`upload_orte.flow_da()`), und meldet den
festgehaltenen Wert in der Antwort zurück. Dazu trägt jeder Eintrag in `ablage.inhalte` `neu`
(`stand: stored`, auch `already` unter demselben Stapel-Schlüssel) und der Teil die Marke `aufrufer`
(Streuwert der Kennung des Aufrufers) — beides braucht die Zustimmung durch den Upload.
Sobald die erste Datei wirklich in WLO liegt (`stand: stored`), setzt der Server
`ablage.abgelegt_block` auf den `block_id` des Upload-Felds; nur danach verzweigt der Themenbaum auf
den Erschließungsweg (eine abgebrochene Vorschau mit anschließender Wahl „Nur lesen“
lässt den Weg unberührt)
(`docs/ablaeufe.md`, „Zustimmung durch den Upload“). Den Teil `ablage` schreibt nur der Server; die
Prüfung meldet jeden Ablauf-Schritt, der ihn füllen will (`ablage_reserviert`).

*Antwort:* `aktion: "bereitgestellt"` mit `ort` und wie immer `struktur`, `zahlen`,
`strukturdokument`, `warnungen`:

- `ort: "chat"` — `dateien: [{i, rolle, upload_id}]` je gelesener Datei (`i` = Nummer in
  `dateiliste`, Rolle wie dort);
- `ort: "wlo"` — `dateien: [{i, rolle}]` je abgelegter Datei und `ablage` (die Zahlen wie bei
  `uebertragen`);
- `ort: "namen"` — weder `dateien` noch `ablage`.

Über das Schema hinaus (`ui_module/upload_bereitgestellt.grund`): `ort` nur mit `bereitgestellt`;
`dateien` nur bei `chat`/`wlo`, `ablage` nur bei `wlo`, `upload_id` nur bei `chat`; jede Datei mit
derselben Rolle in der Auswahl, keine doppelt. Die alten Aktionen `erfasst`, `dokument`, `uebertragen`
(und rückwärts `ordner_als_entwurf`) nimmt das Backend weiter an.

*Teile im Vorgang (E11, ein Datenstrom):* immer `structure`/`struktur`; bei `chat` zusätzlich
`strukturdokument` (`quelle: chatbot`, je gelesenem Strukturdokument) und `metadaten`
(`wlo.metadaten@1`, `quelle: chatbot`, nur Inhalte: gelesene mit Titel, Beschreibung, Schlagworte,
`faecher`/`stufen` aus den gespeicherten Kurzangaben, `lesbar: true`, `upload_id`; nicht lesbare mit
Titel aus dem Namen und `lesbar: false`). Beide rechnet bzw. prüft der Server beim Speichern selbst
(`arbeitsstand._speichern`, `services/dokumente/metadaten_lokal`) — Angaben des Browsers gelten nie.
Bei `wlo` schreibt der Ablage-Endpunkt `ablage`, bei `namen` gibt es nur die Auswahl. Die KI sieht
nur den Rahmen `[BEREITGESTELLT VON DER PERSON …]` mit Zahlen (bei `wlo` `[ABLAGE …]`, bei `namen`
`[ORDNER …]`); lesen kann sie hier gelesene Inhalte und Strukturdokumente mit `dokument_lesen`.

*Bedienung (Teil b, Modul `ui-upload/upload-orte*.ts`, `upload-chat*.ts`; kompakt seit Plan 2026-12-24):*
Ohne Auswahl trägt die Ablagefläche beide Knöpfe („Ordner wählen“, „Dateien wählen“). Danach von oben:
die Zahlen mit „Andere Auswahl“, Warnungen, der Baum (bis 8 Zeilen ganz offen, darüber nur die Wurzel;
ab 20rem, höchstens 60 % des Verlaufs, rollt er in sich; Baumlinien; je Ordner ein Kästchen „verwenden“, je Datei Größe,
Merkmal und Rollenfeld), die Rollenzeile mit „Erklären“, dann die Frage **„Was soll mit den
Dateien passieren?“** als zwei Karten — echte Radioknöpfe in `fieldset`/`legend` (Pfeiltasten wählen,
gesperrte überspringt der Browser), gewählt mit Radiokreis und kräftiger Umrandung (nicht nur Farbe).
Je Karte eine kurze Zeile (`aria-describedby`); Wortlaut im Abschnitt „Ort, Rollen und Erschließung“
unten. Der Ort heißt **Lesen und erschließen** nur, wenn der Ablauf-Schritt das Häkchen vorsieht
und der Metadaten-Flow da ist; sonst **In edu-sharing ablegen** (nur ablegen). Die frühere Regel „auf dem
Dokument-Weg (`einzeldatei_als_struktur`) nur ablegen“ (Plan 2026-11-20 §8, E3) ist aufgehoben (UO-6).
Ein gesperrter Ort bleibt sichtbar und nennt den Grund als Text („nicht wählbar – melde dich über den
Konto-Knopf unten an“, „… zu viele Dateien für hier (höchstens {n}) – mit Anmeldung geht es über edu-sharing“, „… gerade
ausgeschaltet“, „… in diesem Ablauf nicht vorgesehen“; nur in der Oberfläche gerechnet: mehr als 200
Dateien bzw. keine übertragbare Art für WLO). Die Grenzen `lokal_*` prüft das Modul gegen die lesbaren
Dateien der Auswahl (Material und Gliederungen zusammen); darüber ist „Nur lesen“ gesperrt
und die Vorauswahl wechselt (s. o.).
Darunter Hinweise zum Ort (nicht lesbare Dateien: „nur der Name geht mit“; was WLO nicht annimmt) und
ein kurzer Datenschutz-Satz zum Ort, ohne Klick sichtbar; „Genauer“ dahinter zeigt die vollen Sätze.
**Ein Hauptknopf je Ort** — „Dateien lesen“ bzw. „Zur Vorschau“ —, daneben ohne Rahmen „Nur
Namen lesen (Inhalte bleiben auf deinem Gerät)“; geht kein Ort, ist er der Hauptknopf. Läuft ein
Weg oder steht die Vorschau, liegen Baum und Rollenzeile zugeklappt in „Ausgewählte Dateien und Rollen“.
In der Vorschau steht der volle Datenschutz-Satz direkt über den Knöpfen, davor, was WLO nicht annimmt
(Art, Größe); das steht auch beim Ablegen. „Dateien lesen“
lädt die lesbaren Dateien **nacheinander** mit Rolle hoch (`host.hochladen(datei, fortschritt, rolle)`
— der Host-Vertrag `_vertrag/modul-host.ts` und die Widget-Kette reichen `rolle` als Formularfeld
durch), „Datei k von n“, Fehler je Datei als Satz mit dem Namen, „Noch einmal versuchen“ nur, wo es
hilft, und „Ohne diese weiter“. *Review der Oberfläche (19.11.):* `grenze_anzahl` **beendet** den Lauf
(jede weitere Datei scheiterte ebenso) — dann „Mit den gelesenen weiter“ (Antwort mit den bisher
gelesenen) und „Nur Namen lesen“; `grenze_gesamt` lässt „Ohne diese weiter“ zu (eine kleinere Datei
passt vielleicht). Während des Hochladens „Nach dieser Datei anhalten“; danach „Mit den gelesenen
weiter“ oder „Andere Auswahl“. Ein entferntes Element (Widget zu) lädt nach der laufenden Datei nichts
mehr hoch und antwortet nicht im Verborgenen. Nach Fehler oder Ende mit gelesenen Dateien: „Bereits
gelesene Dateien bleiben bis zu {h} Stunden hier im Chat.“ Dateien über `grenzen.lokal_max_mb_datei`
gehen wie nicht lesbare nur mit dem Namen; ohne lesbare Datei ist „Nur lesen“ gesperrt (eigener
Grund). Dieselbe Datei (Name, Größe, Rolle; im Browser zusätzlich das Änderungsdatum) geht einmal hoch
und teilt die `upload_id`; Dubletten zählen einmal gegen die Grenzen. Schickt
das Backend den Rest der Sitzung (`grenzen.lokal_frei_dateien`, `lokal_frei_mb`) bzw. den Sperrgrund
`grenze_sitzung`, sperrt das Modul „Nur lesen“ schon vorher mit eigenem Text; fehlen sie, gilt nur
die Grenze je Auswahl. Angesagt (`aria-live`) werden nur die erste, jede zehnte und die letzte Datei.
„Zur Vorschau“ (Ort WLO) beginnt die Übertragung (prüfen → Vorschau des Servers mit
**„In edu-sharing ablegen und erschließen“** bzw. **„In edu-sharing ablegen“** — je nachdem, ob der Server
`erschliessen` festhielt; vorher „Jetzt übertragen“ — und „Abbrechen“ → je Datei → Abschluss);
„Zur Vorschau“ legt noch nichts ab. Ein Fehler vor dem Senden bringt die Frage zurück. Ohne `orte` (älteres Backend, Studio-Vorschau) leitet das Modul die Orte aus `schalter` ab.
Ältere Antworten (`dokument`, `uebertragen`) zeigt es „nur lesend“ weiter.

*Vertrag nach dem Backend-Review (19.11., Ergänzung):*

- **Sitzung voll:** `upload_angebot` zählt die nicht abgelaufenen Uploads der Sitzung (beide Rollen,
  jeder Aufrufer; `dokumente/ablage.belegung`, im Zug über `Umgebung.belegung` — freier Chat,
  Agent-Weg und Ablauf). Neu in `grenzen`: `lokal_frei_dateien` (0–30) und `lokal_frei_mb` (0–200,
  abgerundet auf 0,1) — fehlen sie, wurde nicht gezählt (Studio-Vorschau, Fehler beim Zählen).
  Ist einer davon 0, steht `orte.chat` auf `{"geht": false, "grund": "grenze_sitzung"}`; die
  Vorauswahl fällt auf `wlo` bzw. `namen`. Der Server löscht dafür nichts; verbindlich bleiben
  409 `grenze_anzahl`/413 `grenze_gesamt` beim Hochladen. Reihenfolge der Gründe: `aus`,
  `nur_angemeldet`, `grenze_sitzung`, dann `ablauf`.
- **`ueber_grenze_anmelden`** nur, wenn die Anmeldung den ganzen WLO-Weg öffnete: Ablage da,
  Metadaten-Flow startbar und `wlo` vom Ablauf erlaubt — sonst `ueber_grenze`.
- **`schalter.dokument_ohne_anmeldung`** (Studio): „Nur lesen“ geht auch ohne Anmeldung — der
  Satz unter „Genauer“ nennt „ohne Anmeldung“ nur dann.
- **Orte des Ablaufs serverseitig:** die offene Frage merkt sich die erlaubten Orte (`orte`, aus
  den mit `ablauf` gesperrten; andere Sperrgründe binden nicht). Eine Antwort `bereitgestellt` an
  einem anderen Ort wird verworfen; `POST /api/ui/dokumente` antwortet dann 403
  `ort_nicht_erlaubt`, ebenso `POST /api/ui/ablage/vorbereiten` für `wlo`. Eine offene Frage von
  vorher (ohne `orte`) erlaubt alle.
- **Dubletten:** dieselbe `upload_id` darf für mehrere `i` stehen, wenn diese Dateien in
  `dateiliste` gleichen Namen, gleiche Größe und gleiche Rolle haben (die Oberfläche lädt sie einmal
  hoch und prüft im Browser zusätzlich das Änderungsdatum); sonst bleibt „upload_id doppelt“ ein Grund zum Verwerfen. `metadaten` trägt dann je `i`
  einen Eintrag mit denselben Angaben.
- **Datenschutz:** geht ein hier gelesener Inhalt (Löschen, Ersetzen, Ablauf der Frist,
  „Arbeitsstand löschen“), fallen seine Einträge im Teil `metadaten` jedes Vorgangs auf „nur Name“
  zurück (`lesbar: false`, ohne Angaben des LLM, ohne `upload_id`; Titel und Ordnerpfad aus der
  Auswahl) — wie der Eintrag im Teil `strukturdokument`.
- **Rahmen für die KI:** nennt je nicht gelesener Datei den Grund (Format, zu groß, Grenze der
  Sitzung oder Fehler beim Lesen), für Inhalte und Strukturdokumente; nie Namen.

**Ort, Rollen und Erschließung (Plan 2026-11-20, Upload-Ort und Erschließung, P1–P6):** Mit
WLO-Anmeldung ist „Lesen und erschließen“ der Normalfall, auch für Lehrpläne; „Nur
lesen“ ist der Weg ohne Anmeldung und für Dateien, die nicht nach WLO sollen. Was vorausgewählt
ist, legt der Anwendungsfall fest (Studio bzw. Ablauf-Schritt), nicht der Code.

*Zwei Orte und ein Nebenknopf (Wortlaut de; en sinngemäß, `upload-texte.ts`; sichtbar heißt das Repository
seit Plan 2026-12-24, UE-1 edu-sharing — in Codes und Schlüsseln bleibt `wlo`):*

| Stelle | Text |
|---|---|
| Frage | Was soll mit den Dateien passieren? |
| WLO (mit Häkchen im Schritt, Flow da) | **Lesen und erschließen** — Karte: „Die Dateien bleiben in deinem Bereich in edu-sharing, bis du sie löschst.“ Unter „Genauer“: „Deine Dateien werden Inhalte in deinem persönlichen Bereich in edu-sharing und bleiben dort. Eine KI liest den Text und erzeugt daraus Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache. Das dauert ein paar Minuten.“ |
| WLO ohne Häkchen im Schritt | **In edu-sharing ablegen** — Karte wie oben; unter „Genauer“ ohne den Teil über die Metadaten |
| WLO ohne Flow (`ohne_erschliessung`) | **In edu-sharing ablegen** — Karte: „… Metadaten lassen sich gerade nicht erzeugen ({Grund}).“ mit dem Grund aus `grund_erschliessung` (ohne Code ohne Klammer) |
| WLO ohne Anmeldung | ausgegraut: „nicht wählbar – melde dich über den Konto-Knopf unten an“ (das Modul hat keine eigene Anmelde-Aktion) |
| Chat | **Nur lesen** — Karte: „Nichts wird in edu-sharing abgelegt. Bis {n} Dateien.“ Unter „Genauer“: „Nichts wird in edu-sharing abgelegt[, keine Anmeldung nötig]. Der Chat liest den Text [(auch von Scans)]. {h} Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht. Bis {n} Dateien.“ |
| Kurzer Satz, Chat | „Der Chat und sein KI-Modell lesen Ordner- und Dateinamen und den Text; die Dateien selbst speichert er nicht. {h} Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht, ein Entwurf daraus bleibt.“ (bei Texterkennung: „Gescannte Seiten gehen als Bild an das KI-Modell.“) |
| Kurzer Satz, WLO | „Die Vorschau legt noch nichts ab. Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.“ (ohne Häkchen im Schritt: „Metadaten entstehen dabei nicht.“), dazu der Entwurfs-Satz |
| Entwurfs-Satz, WLO | „Für einen Entwurf liest das Chat-Modell danach auch die Metadaten und den Text der Gliederung.“ — „die Metadaten“ nur mit Erschließung, „den Text der Gliederung“ nur, wenn eine Datei mit Rolle Gliederung bzw. Gliederung und Material nach WLO geht (auch ohne Häkchen: `dokumente/strukturdokument` liest den Volltext für jeden Entwurf aus dem Dokument, im Ablauf wie im freien Chat; vom Material gehen nur die Angaben an das Modell); keins von beiden: kein Satz. Er steht am kurzen Satz, in der Vorschau über dem Knopf und ab dem Senden, am Ende nur für eine abgelegte Gliederung |
| Vorschau, über dem Knopf | „Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. „In edu-sharing ablegen und erschließen“ legt die Dateien in deinem Bereich in edu-sharing ab; dort bleiben sie, bis du sie löschst. Eine KI liest ihren Text und setzt Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu.“ bzw. „… „In edu-sharing ablegen“ legt …; … Metadaten entstehen dabei nicht.“ |
| Ab dem Senden | „Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst. Metadaten entstehen erst im nächsten Schritt.“ bzw. „…; Metadaten entstehen dabei nicht.“ Liegt am Ende keine Datei in WLO: nur „Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.“; ist das unklar (keine Antwort, kein Netz, allgemeiner Fehler): dazu „Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst.“ |
| Nebenknopf | Nur Namen lesen (Inhalte bleiben auf deinem Gerät) |
| Knöpfe | Chat „Dateien lesen“; WLO „Zur Vorschau“, in der Vorschau „In edu-sharing ablegen und erschließen“ bzw. „In edu-sharing ablegen“ |

*Häkchen „Metadaten erzeugen“:* ein echtes Kontrollkästchen in der **gewählten** Karte
WLO, mit der Hinweiszeile „Eine KI liest den Text und setzt Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und
Sprache neu.“ (abgewählt: „Ohne Häkchen entstehen keine Metadaten.“). Es
erscheint **nur**, wenn der Ablauf-Schritt `erschliessen` ausdrücklich setzt (`true` oder `false` als
Vorgabe) — damit erklärt der Ablauf, dass ein späterer Schritt die Wahl nutzt (Auftragsschritt mit
`zustimmung: upload`, `docs/ablaeufe.md`) — **und** der Metadaten-Flow da ist. Ohne die Angabe (freier
Chat, Schritt ohne sie) gibt es kein Häkchen: der Ort heißt „In edu-sharing ablegen“, `vorbereiten` schickt
`erschliessen: false`, der kurze Satz und die Sätze unter „Genauer“ sagen „nur ablegen“. Die Wahl der Person bleibt
über eine neue Auswahl im selben Block erhalten; gesperrt, solange ein Zug läuft. In der Vorschau gilt
der Wert, den der Server festhielt (Knopf und Datenschutz-Satz folgen ihm). Im freien Chat hat das
Häkchen bewusst keinen Verbraucher — darum zeigt es sich dort nicht.

*Rollen je Datei (UO-4):* Auswahl in Klartext; unter dem Baum steht „Rollen: 1 Gliederung · 3 Material“,
die Legende hinter „Erklären“ (`#u-legende`, mit `hidden` im DOM; jedes Auswahlfeld verweist per
`aria-describedby`): „Gliederung: liefert die Struktur, wird nicht einsortiert ·
Material: wird in den Baum einsortiert · Gliederung und Material: beides“.

| Anzeige | Wert | Wirkung |
|---|---|---|
| Gliederung | `struktur` | Strukturdokument für den Entwurf; wird nicht als Material einsortiert |
| Material | `inhalt` | wird in den Baum einsortiert; bekommt Kurzangaben bzw. Metadaten |
| Gliederung und Material | `beides` | beides; beim MCP als `structure` abgelegt, im Teil `ablage` bleibt `beides` |
| Nicht verwenden | `ignorieren` | geht nicht mit (je Ordner das Kästchen „verwenden“; wieder angehakt bekommt jede Datei ihre letzte Rolle zurück) |

Höchstzahl 5 und die lesbaren Formate gelten für `struktur` und `beides`. Im Backend fragen alle
Lesestellen `ui_module/rollen.py` (`ist_gliederung`: `struktur`, `beides`; `ist_material`: `inhalt`,
`beides`). `zahlen.strukturdokumente` zählt `struktur` + `beides`, `zahlen.inhalte` nur `inhalt` (so
bleibt die Summe die Zahl der verwendeten Dateien). Alte Einträge mit `inhalt`/`struktur` bleiben
gültig; keine Migration. Achtung bei Auswahlen im Ablauf: `wo: {rolle: struktur}` vergleicht genau und
ließe `beides` weg.

*Schritt-Parameter (Dienst `upload_angebot`, `dienst.parameter` im Manifest; wirken nur aus einem
Ablauf — die KI setzt keinen davon):*

| Parameter | Werte | Bedeutung |
|---|---|---|
| `vorauswahl` | `auto` (Vorgabe), `wlo`, `chat` | vorgewählter Ort; `auto` = Regel E13 (WLO, wenn angemeldet und der Metadaten-Flow da ist, sonst Chat); `wlo`/`chat` gelten, wenn der Ort geht, sonst `auto`. Im Ablauf ohne Angabe gilt `auto`, nicht das Studio |
| `rolle_vorgabe` | `auto` (Vorgabe), `gliederung`, `material`, `beides` | mit welcher Rolle die Dateien beginnen; `auto` = ein Lehrplan-Name in der Wurzel wird Gliederung, sonst Material; `gliederung`/`beides` gibt jeder nutzbaren lesbaren Datei die Rolle (höchstens 5, der Rest Material); `material` lässt auch einen Lehrplan-Namen Material |
| `erschliessen` | `true`, `false` | Vorgabe des Häkchens (s. o.); ohne Angabe kein Häkchen |
| `orte` | Liste aus `chat`, `wlo`, `namen` | schränkt die Orte ein (unverändert) |
| `einzeldatei_als_struktur` | `true` | älterer Schalter, bleibt gültig: wird beim Lesen zu `rolle_vorgabe: gliederung`; schaltet nichts mehr auf „nur ablegen“ und steht nicht mehr in den Block-Daten |

Das Themenbaum-Angebot nach dem Lesen (`upload_rahmen._themenbaum_angeboten`) fragt
`rolle_vorgabe ∈ {gliederung, beides}`. Das Studio zeigt diese Parameter unter „Daten des Moduls“
(Abläufe, Schritt `typ: modul`) samt erlaubten Werten; „Prüfen“ meldet unbekannte Namen (`modul_feld`)
und unpassende Werte (`dienst_daten_wert`) — `docs/ablaeufe.md`, „Bausteine“.

*Freier Chat:* Studio **„UI-Module → Hochladen“**, Feld **„Vorgewählter Ort im freien Chat“**
(`upload-config.vorauswahl`: `chat` — Vorgabe, auch angemeldet —, `wlo` oder `auto`). Abläufe legen die
Vorauswahl je Upload-Schritt selbst fest; der Studio-Wert gilt dort nicht.

*Rahmen für die KI:* nach einer Ablage in WLO sagt `[ABLAGE …]` aus dem festgehaltenen
`ablage.erschliessen`, ob die Person die Metadaten gewählt hat („… sag nicht, sie seien schon da“)
oder nur ablegte („… biete sie nicht an und behaupte keine“); ältere Widgets ohne den Wert: keine Zeile.

`ui_inhaltsrahmen` ist im Studio fest (nicht abschaltbar); seine Anzeige steuert
`display_rules.inline_documents.enabled`.

---

## 7. Generisch und Kompromisse

**Voll generisch nach dem neuen Schema:** ein Feld `ui_bloecke` statt eines Felds je Fläche;
ein Platzhalter mit zwei Plätzen; Register und Backend-Katalog aus den Manifesten; Werkzeug
samt Prüfung aus dem Manifest für beide Maschinen; Host je Block mit Fähigkeiten aus dem
Manifest; Regeln je Antwort; Textfassung als Rückfall; Studio-Liste, -Vorschau und -Schalter;
Evaluation (`ui_any`/`ui_none`, Modul-Nutzung); CI-Wächter.

| Kompromiss | Warum | Ausweg / Plan |
|---|---|---|
| Alte Felder `cards`, `web_links`, `inline_documents`, `ui.dokumente` werden weiter gesendet bzw. bleiben im Vertrag (veraltet markiert) | Host-Ereignisse, `page_action`, Folgezug, Evals, ältere Widgets lesen sie (U-F5) | Wegfall je Feld nach Gleichwertigkeits-Liste; eigener Entscheid |
| Trefferliste ist ein Adapter um `result-groups`/`card-list` | gleiche Darstellung ohne Kopie; die Komponenten liegen in `@boerdi/ui` | später eigenständiges Modul |
| Abgeleitete Blöcke haben Hash-Kennungen, eindeutig nur je Nachricht | live und Verlauf sollen dieselbe Kennung haben | Aktionen nutzen die Nachrichten-ID (`nachrichtId`), nicht die Block-Kennung |
| Ableitung ist Code je Modul (`abgeleitet.py`) | jede Quelle (Karten, Links) hat eigene Regeln | bei neuen abgeleiteten Modulen bewusst ergänzen |
| Inhaltsrahmen fest, eigener Werkzeugweg | trägt Systemarten; Schreib-Vorschau muss vor einer Freigabe sichtbar sein | bleibt so (F-4) |
| Datenquelle kennt nur `browse_collection_tree`; Fehlertexte und Zählung sind auf den Baum zugeschnitten | erste und einzige Datenquelle | beim zweiten Fall verallgemeinern |
| Dienst-Verzeichnis (`dienst._DIENSTE`) ist fest im Code: `strukturentwurf`, `strukturabgleich`, `upload_angebot` (Auftrag, Fehlertexte, Frist im Dienst selbst) | drei eigene Dienste | bei Kestra/B-API-Jobs eine zweite Umsetzung derselben Schnittstelle |
| Nachladen (`zweig`) und Endpunkt `/api/ui/themenbaum/zweig` nur für den Themenbaum | kleinste öffentliche Fläche ohne LLM (H-1) | allgemeiner Endpunkt erst bei Bedarf |
| Nachgeladene Unterthemen gelten nur bis zum Neuladen | Speichern hieße die Nachricht ohne Zug ändern (H-8) | Entscheid Nutzer offen |
| Antwortformen abfragender Module stehen im Code (`antwort_formen.FORMEN`: Strukturentwurf, Upload; ohne Eintrag gilt die Wahl aus Kennungen) | jede Form prüft und rahmt anders | bleibt so |
| Allgemeine Textfassung nur für `markdown` und `nummerierte_liste` | Themenbaum und abgeleitete bauen ihre eigene | bei Bedarf weitere Vorlagen umsetzen |
| `darstellung.breit` wird nirgends ausgewertet | Vertrag vorbereitet, Größer-Knopf nicht angebunden | anbinden, sobald ein Modul es braucht |
| ~~Alle Module statisch im Haupt-Bündel~~ | erledigt: Nachladen seit U3-0 (§2.5), Widget-Teile ohne Manifest seit BU-3 | — |
| Studio-Vorschau-Spec importiert Manifeste von Hand | JSON-Import im Test; `module:neu` legt ihn nicht an | Gerüst-Skript erweitern |
| `tool_mode` am Zweig-Endpunkt kommt vom Aufrufer | Modus der Einbettung, keine Berechtigung; heute sperrt kein Modus `browse_*` | Sperren gegen Missbrauch sind Drosselung, Sitzungsprüfung, Studio-Schalter |
| Evaluation kann nicht klicken (Aktionen, Aufklappen) | Gold-Züge kennen nur Text und `ui_antwort` | Zug-Schlüssel `aktion` (U1-g, offen) |
| Kein Seed-Muster nennt Module in `tools:` oder `ui_module:` | Entscheid Nutzer je Muster (z. B. M03) | im Studio je Muster wählen |
| Gespeicherte Blöcke abgeschalteter Module bleiben im Verlauf | Verlauf ist Protokoll (F-2) | Widget-Regel „leere Daten → Textfassung“ bei Bedarf |
| Studio-Probelauf meldet keine Module | Probe zeigt keine Blöcke | Studio-Widget-Vorschau nutzt das echte Bündel |

---

## 8. Häufige Fallen

- **Register vergessen:** Ohne `npm run module:register` fehlt das Modul im Widget und im
  Backend; die CI bricht mit `--pruefen` ab. `register.generated.ts` und `manifeste.json` nie
  von Hand ändern.
- **Fehler beim Rendern** reißt das Widget mit (kein Error-Boundary je Modul). Deshalb rendert
  die Spec jedes Beispiel — gute Beispiele sind Pflicht.
- **Injector je Block** bleibt stabil (Kennung + Modul). Ein neuer Injector erzeugt das Modul
  neu und löscht dessen Zustand (etwa „mehr anzeigen“).
- **Abgeleitete Kennung** ist über Nachrichten nicht eindeutig: Aktionen über die
  Nachrichten-ID führen, nie über `block_id` suchen.
- **Modul-Aufrufe nach `respond_to_user`:** Die Schleifen behandeln Module in einer Vorrunde.
  Scheitert eine Datenquelle, wird die Antwort derselben Runde verworfen — sonst stünde „hier
  ist der Baum“ ohne Baum da.
- **Server meldet keine Kürzung oben:** Der Themenbaum holt `maxResults: 31` für 30 gezeigte
  Knoten; der 31. zeigt „es gibt mehr“.
- **Muster ohne `mcp` in `sources`** bekommt die Regel „Rufe KEINE Tools auf“; die KI ruft das
  Modul dann kaum.
- **`ui_module:` im Muster** nimmt nur abgeleitete Module; `tools:` weist Inhaltsrahmen und
  abgeleitete ab.
- **Studio-Vorschau:** Links fängt sie in der Capture-Phase ab, weil Kacheln ihren Klick
  anhalten. Neue klickbare Elemente in der Vorschau prüfen.
- **DB-Tests ohne Postgres** werden übersprungen; Katalog- und Muster-Tests mit Postgres laufen
  lassen, bevor man „alles grün“ meldet.
- **Altes Widget-Bündel im Cache:** neues Modul erst nach Neubau des Bündels und hartem
  Neuladen sichtbar.

---

## 9. Weiterlesen

- Plan: [§3 Aufbau](plans/2026-11-02-paket-u1-ui-module.md#3-aufbau),
  [§6 Entscheide](plans/2026-11-02-paket-u1-ui-module.md#6-entscheide-nutzer-2026-11-02),
  [§14 Entscheidung](plans/2026-11-02-paket-u1-ui-module.md#14-u1-d-entscheidung-im-einzelnen-tests-zuerst-je-teil-ein-review),
  [§15 Themenbaum](plans/2026-11-02-paket-u1-ui-module.md#15-u1-e-themenbaum-im-einzelnen-tests-zuerst-review-danach),
  [§16 Studio](plans/2026-11-02-paket-u1-ui-module.md#16-u1-f-studio-seite-im-einzelnen-tests-zuerst),
  [§17 Evaluation](plans/2026-11-02-paket-u1-ui-module.md#17-u1-g-ui-module-in-der-evaluation-tests-zuerst),
  [§18 Aufklappen](plans/2026-11-02-paket-u1-ui-module.md#18-u1-h-unterthemen-im-baum-aufklappen-tests-zuerst).
- Änderungsnotizen: [`aenderungen/2026-11-02-paket-u1a.md`](aenderungen/2026-11-02-paket-u1a.md)
  bis [`aenderungen/2026-11-03-paket-u1h.md`](aenderungen/2026-11-03-paket-u1h.md).
- Offene Punkte: [`offene-befunde-und-todo.md`](offene-befunde-und-todo.md) (Abschnitte „Paket U1“).
