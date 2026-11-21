# Änderungsnotiz — Führung als Ablauf richtigstellen, Abläufe im Studio verständlich machen

Stand 2026-11-20 (nachts) · Basis: der Stand nach PR #93 · noch nicht committet (Staging-Kopie)
Plan und Log: [`docs/plans/2026-11-20-fuehrung-und-studio-prozessansicht.md`](../plans/2026-11-20-fuehrung-und-studio-prozessansicht.md)

Diese Notiz sagt je Paket **was** sich geändert hat, **wo** (Dateien) und **warum**. Sie deckt die
Pakete **F0, A, B, D, F, G** und beide Review-Runden F0/A ab. **E, C** und die Review-Runde der
Studio-Pakete stehen im Nachtrag am Ende („Studio-Pakete B, C, D, E und ihre Review-Runde“).

Anlass (Rückmeldung nach dem Deploy von PR #93, Plan §1): Die Führung als Ablauf sprang auf die
Domain des Chatbots statt auf die Zielseite (FS-1); der Tour-Chip der Begrüßung startete
„teilweise gar nicht“ (FS-2); den Ablauf einzuschalten überschrieb die eingebaute Tour nicht, und
nirgends stand, welche Führung gilt (FS-3); Abläufe wirkten im Studio schwer verständlich (FS-4);
freigegebene Kestra-Flows sollen sagen, ob sie ins Repository schreiben (FS-6).

## Was Betrieb und Deploy wissen müssen

- **Keine Migration, keine neue Umgebungsvariable.**
- **Image neu bauen** (Backend mit Seeds, Studio, Widget), danach Hard-Reload im Browser.
- **Werksabgleich** (`import-config --werksabgleich`, läuft im `migrate`-Dienst) in einer ruhigen
  Zeit: Die Werksfassung `06-ablaeufe/fuehrung` ändert sich (volle Adressen statt Pfade). Wartende
  Läufe der Führung enden dabei. Eine im Studio angepasste Führung (auch nur eingeschaltet) bleibt
  stehen — dann unter Sicherung → „Werk und eigene Fassung“ „Werksfassung verwenden“.
- **Die Adressen der Führung zeigen auf die Testseite.** Der Werks-Seed trägt
  `https://wp-test.wirlernenonline.de` (der `base_host` des Tour-Seeds) an jedem Chip und in jedem
  Link, 359-mal. Auf der Produktion führte jeder Chip auf die Testseite. Vor dem Einschalten dort:
  - `uv run python scripts/fuehrung_aus_tour.py --base-host https://<Host der Produktion>` (in
    einer Arbeitskopie; das Skript liegt nicht im Image) und die erzeugte Datei als einzelnen
    Bereich einspielen, **oder**
  - die Adressen im Studio ändern („Abläufe → Führung durch WLO“).
  - Schritt für Schritt: `docs/uebergabe-betrieb.md` §15. „Prüfen“ im Studio zeigt den Host als
    Hinweis („Seiten führen zu: wp-test.wirlernenonline.de (34 Schritte)“).
- **Ein Ablauf mit Tour-Chip ersetzt die eingebaute Tour, sobald er eingeschaltet ist** — auch wenn
  die Tour unter „Tour & Lotse“ an bleibt. Der Tour-Chip startet dann ihn. Ausnahmen: eine schon
  laufende Tour läuft zu Ende; wer den Ablauf nicht starten kann (etwa ohne Anmeldung), bekommt
  die Tour; eine getippte Bitte geht nur an den Ablauf, wenn er sie als eigene Wendung trägt, sonst
  an die Tour. Welche Führung gilt, zeigt die Liste der Abläufe im Studio.
- **Neues Studio-Feld:** „Abläufe → Kestra-Flows freigeben → Davon: schreiben ins Repository“
  (`kestra.schreibende_flows`). Ohne Eintrag gilt die Mindestmenge aus dem Code. Das Speichern
  weist die Kennzeichnung ab, solange ein eingeschalteter Ablauf den Flow ohne `repo_schreibt`
  startet.
  - Kennzeichnen lässt sich ein freigegebener Flow: aus der Studio-Liste, bei leerer Liste aus
    `B_API_JOBS_FLOWS` (Review F/G).
  - **Verhalten ändert sich** (Review F/G): Ein Auftragsschritt ohne „Flow schreibt ins
    Repository“ startet einen schreibenden Flow nicht mehr, auch wenn der Ablauf an der Prüfung
    vorbei in den Bestand kam (Wiederherstellen, Werksabgleich, `import-config`). Der Chat sagt
    es, das Log nennt Ablauf und Schritt, der Ablauf nimmt seinen Ersatzweg.
- **`GET /api/config/ablaeufe`** trägt je Ablauf neue Felder (`tour_chip`, `tour_stand`,
  `wendungen`, `wendung_beispiel`, `seiten_muster`, `start_module`, `werkzeuge`, `ui_module`,
  `flows`, `flow_schreibt`); `POST /api/config/ablauf-pruefen` liefert neue Hinweise unter
  `warnungen`. Nur Studio-Endpunkte, nur Zusätze.
- **Bündel des Widgets:** roh 698,97 kB von 700 kB (vor dem Paket 696,04; nach der ersten
  Review-Runde 698,91), gzip 203,23 kB von 210 kB. Es bleiben 1,03 kB — die nächste
  Widget-Änderung braucht voraussichtlich Platz (etwas nachladen, nicht die Grenze heben).
  **Nach der Review-Runde S1 (unten): roh 699,43 kB (699 432 B), gzip 203,37 kB — es bleiben
  568 B.**
- **Review-Runde S1 braucht Backend-Image UND Widget-Bündel** (S1 selbst nur das Backend): das
  Widget kennzeichnet Züge aus einem Chip-Klick (`environment.eingabe: "chip"`), der Server nimmt
  solchen Text nie als Zustimmung zu einer Schreib-Vorschau. Ein altes, im Browser
  zwischengespeichertes Bündel sendet das Merkmal nicht — seine Text-Chips zählen bis zum
  Hard-Reload wie getippt (der Stand von vorher, kein Fehler). **Öffentlicher Vertrag:**
  `Environment.eingabe` ist neu in `docs/api/openapi-public.json` (nur ein Zusatz).
- **Verhalten ändert sich für Einbindungen (Abschluss-Review, 21.11.):** Eine Gastseite kann eine
  Schreib-Vorschau **nicht mehr anstelle der Person bestätigen.** Text, den die Seite schickt
  (`startTask`, `setHostInstruction` mit `trigger: 'now'` — der Zug trägt `from_host`), ist auf
  dem Server nie eine Zustimmung, auch nicht „ok“, „Passt“ oder „Ja, so ausführen“; eine offene
  Vorschau fällt dadurch weg. Bestätigt wird nur über den Knopf unter der Vorschau oder mit Text,
  den die Person selbst tippt oder spricht. Wer eine Einbindung betreibt, die eine Vorschau per
  `startTask` „durchwinkt“, muss das ändern.
- **Das alte, zwischengespeicherte Widget-Bündel zählt nicht mehr wie getippt** (Abschluss-Review):
  der Server erkennt den Text einer eben gezeigten Schnellantwort auch ohne das Merkmal. Der
  Hard-Reload bleibt sinnvoll, ist dafür aber keine Voraussetzung mehr. Je Zug mit
  Text-Schnellantworten liest und schreibt der Server die Sitzung einmal mehr.
- **Abschluss-Review braucht nur das Backend-Image und das Studio-Bündel** (drei Typnamen in der
  Sicht „Daten“). Kein Widget-Bündel, keine Migration, keine Variable, kein Werksabgleich.
- **Unter einer Schreib-Vorschau steht der Bestätigungs-Knopf jetzt auch bei `max_count: 0`**
  (drittes Bestätigungs-Review): kein Deckel der Schnellantworten streicht ihn mehr. Wer die
  Schnellantworten bewusst auf null gedeckelt hat, sieht dort trotzdem diesen einen Knopf.

## Pakete und Themen

Hochgeladen als ein Branch `fuehrung-und-studio-prozessansicht` mit Commits je Thema. Dateien, die
mehrere Themen berühren, liegen im Commit des späteren Themas.

| Commit | Thema | Pakete |
|---|---|---|
| `fix(fuehrung)` | volle Adressen je Schritt, aktiver Ablauf ersetzt die eingebaute Tour, Links in festen Ablauf-Texten | F0 · FS-1, A, B-1 |
| `fix(widget)` | Chip-Klick während der Seiten-Begrüßung, `eingabe: chip`, Widget-Seite der gebundenen Bestätigung | F0 · FS-2, S1 |
| `feat(studio)` Ablauf als Prozess | Ablaufbild, „Verwendet“, Schrittliste, Leerzustände, Sprachzeilen, Kataloge | B, C, D, E |
| `feat(studio)` Übersicht | „Startet durch“ und „Verwendet“ in der Liste, Stand der Tour | F |
| `feat(kestra)` | schreibende Flows vermerken, Sperre ohne Vermerk | G |
| `feat(themenbaum)` | Gliederungsdatei nach dem Lauf aus WLO löschen | H |
| `fix(zustimmung)` | Bestätigung an die Vorschau gebunden, Chip-Text ist keine Zustimmung | S1 und alle Review-Runden dazu |
| `chore` | erzeugte Dateien (Studio-Fixture, OpenAPI) | — |
| `docs` | Plan, diese Notiz, Abläufe-Doku, Betrieb, MCP-Antwort, MCP-Abstimmung | — |

Die Tabelle darunter beschreibt die Pakete in der Reihenfolge, in der sie entstanden.

| # | Paket | Was | Wo (Kern) |
|---|---|---|---|
| 1 | F0 · FS-1 | Der Erzeuger behält `base_host`: jeder `seite`-Schritt, jeder Umschau-Chip und jeder Link in den Texten trägt die volle Adresse wie die Tour; `ankunft` und Umschau-Muster bleiben Pfade. Kein neues Feld (Entscheid des Nutzers: volle Adressen je Schritt statt `seiten_basis`). Seed neu erzeugt (38 Schritte) | `backend/scripts/fuehrung_aus_tour.py`, `backend/seeds/06-ablaeufe/fuehrung.yaml`, `tests/test_fuehrung_wie_tour.py`, `test_fuehrung_durchspiel.py`, `test_fuehrung_graph_pg.py`, Studio-Hinweis `url`, `docs/ablaeufe.md` |
| 2 | F0 · FS-2 | Ein Chip-Klick während eines ladenden Zugs verfiel still (Tour-Chip und gewöhnliche Chips; nachgestellt mit `e2e/chip-waehrend-laden.spec.ts`). Jetzt wird er vorgemerkt und nach dem Laden eingelöst — seit den Reviews nur in einem Hintergrund-Zug, der nichts Neues öffnen kann (Kontext-Gruß; Tour-Tick und Seiten-Ping, solange sie still bleiben); sichtbar als gedrückter Chip (`aria-pressed`, Beschreibung und Ansage de/en). Serverseite ausgeschlossen (Wächter-Test im Graph) | `frontend/projects/ui` (`ChatShellComponent.onQuickReply`, Schnellantworten), `chat-shell-turn.spec.ts`, `quick-replies.component.spec.ts` |
| 3 | A · FS-3 | Vorrang umgedreht: `ausloeser.ersetzt_tour` — der aktive, über den Chip startbare Ablauf mit `tour_chip` ersetzt die eingebaute Tour; der Tour-Knoten tritt für neue Starts zurück. Eine laufende Tour läuft zu Ende; der Chip in einer laufenden Tour beendet sie. Hinweise der Prüfung, Studio-Texte, `AblaufZeile.tour_chip` | `services/ablauf/ausloeser.py`, `graph/nodes/tour.py`, `services/ablauf/zug.py`, `pruefung.py`, `pruefung_texte.py`, `api/config_ablauf.py`, `tests/test_tour_node.py`, `test_ablauf_g2_fuehrung.py`, `test_ablauf_dokumente.py`, Studio `fields-ablaeufe.ts`, `fields-tour.ts`, `fields-begruessung.ts` |
| 4 | B | Prozessansicht: „Verwendet“ (Werkzeuge, UI-Module, Kestra-Flows mit „schreibt ins Repository“, Seiten mit Host) und das Ablaufbild stehen oben im Abschnitt „Schritte“, immer sichtbar. Kästen sind Knöpfe mit Art-Zeichen (Form statt Farbe) und Anhang; Bögen teilen sich Spuren; Legende nur für Vorkommendes | Studio `schema-form/ablauf-uebersicht.component.ts`, `ablauf-verwendet*.ts`, `ablauf-schritt.ts`, `ablauf-symbole.ts`, `ablauf-bild*`, `i18n/catalogue/ablauf-prozess.ts` |
| 5 | D | Schrittliste: Eintrag mit Kennung, Art-Etikett und Kurztext; „Neu“ fragt zuerst die Art (acht Knöpfe mit einem Satz); Verschieben ↑ ↓ für jede Liste; Seitenliste wächst nicht mehr auf den längsten Kurztext | Studio `schema-form/entry-list*`, `entry-art.ts`, `art-wahl.component.ts`, `object-list*` |
| 6 | F | Liste der Abläufe: Etikett an/aus, „Startet durch: …“ (Knopf, Tour-Chip mit Stand, getippt mit Zahl und Beispiel, KI, Modul-Antwort, Gastseite, Seite) und „Verwendet: …“ (Flows vorn, „schreibt ins Repository“). Gerechnet am Server, die Dokumente gehen nicht mit. `tour_stand`: `ersetzt` / `eingebaut` / `anderer` (seit dem Review F/G sechs Stände, siehe „Review-Runde F/G“) | `services/ablauf/uebersicht.py` (neu), `api/config_ablauf.py`, `docs/api/` (OpenAPI), Studio `views/ablauf-notiz.ts`, `i18n/catalogue/ablaeufe-seite.ts`, `tests/test_ablauf_uebersicht.py` |
| 7 | G · FS-6 | Kestra-Freigabe: zweite Liste `kestra.schreibende_flows` (Teilmenge von `kestra.flows`; seit dem Review F/G bei leerer Liste Teilmenge der Freigabe der Umgebung). Wirksam ist `SCHREIBENDE_FLOWS` (Code, Mindestmenge) ∪ Studio. Wächter beim Speichern (`kestra.ohne_vermerk`). Die Zustimmung durch den Upload bleibt auf `node-metadata-write` beschränkt | `domain/config_models/kestra_flows.py`, `services/auftraege/client.py`, Lader, `pruefung.py`, Studio `ablaeufe-seite.ts`, Bereichs-Schemas, `tests/test_g_schreibende_flows.py`, `docs/mcp-rueckmeldung-2026-11-20-flows-freigabe.md` |
| 8 | Review F0/A | Backend-Befunde und Studio-Texte behoben (unten) | siehe „Review-Runde F0/A“ |
| 9 | Zweites Review F0/A | Vorgemerkter Chip verfällt, wenn Seiten-Ping oder Tour-Tick eine Antwort zeigt; getippte Tour-Bitte startet die Führung auch nach einem Ausstieg; Gesprächswechsel sperrt Chips; Ansage nennt den Chip; `--base-host` nimmt nur Host-Zeichen | siehe „Zweite Review-Runde F0/A“ |

## Entscheide (Auswahl; vollständig im Plan §7–§9)

- **Volle Adressen je Schritt, kein Basis-Feld** (Nutzer, 20.11. abends): wenige Adressen sind so
  gut zu pflegen wie Pfade, und volle Adressen erlauben den Wechsel zwischen Domains
  (Webseite ↔ Repositorium). Relative Pfade bleiben erlaubt (Einbettung auf der Zielseite).
- **Eine laufende Tour läuft zu Ende**, wenn die Redaktion den Ablauf einschaltet; der Tour-Chip in
  einer laufenden Tour ist ein neuer Start (Ablauf beginnt, Tour endet).
- **Getippte Bitten gehen an die Wendungen des Ablaufs**, nicht an die Phrasen der Tour — und seit
  dem Review (Befund 5) nur dann: eine Phrase, die nur die Tour kennt, bleibt bei der Tour.
- **`tour_stand` mit drei Werten** statt „ersetzt ja/nein“, aus Sicht einer nicht angemeldeten
  Person (das Studio hat keine). Seit dem Review F/G sechs Werte (unten).
- **`schreibende_flows` als zweite Liste**, nicht als Objektliste: `flows` behält seine Form, ein
  Bestand ohne das Feld bleibt gültig, keine Migration.

## Review-Runde F0/A

Ergebnis: **0 CRITICAL, 1 MAJOR, 9 MINOR, 4 NIT.**

- **Widget (Befunde 1–4, Plan §10), behoben:**
  - **1 MAJOR, sicherheitsrelevant — die Chip-Vormerkung griff zu breit:** vorgemerkt wurde in
    JEDEM ladenden Zug. Ein alter Chip („Ja, so ausführen“), gedrückt während eine neue Vorschau
    rechnete, löste nach der Antwort die Freigabe für etwas ein, das die Person nie sah. Jetzt
    merkt nur ein ausdrücklich als Hintergrund gemeldetes Laden vor (Kontext-Gruß, Tour-Tick,
    Seiten-Ping, Gesprächswechsel); jedes andere Laden gilt als Zug der Person — die Chips sind
    dann sichtbar gesperrt (`aria-disabled`, weiter in der Tab-Folge). Ein vorgemerkter Chip
    verfällt, sobald ein Zug der Person beginnt.
  - **2 MINOR:** der Doppelklick-Schutz war nur ein 700-ms-Fenster — entfällt durch Befund 1.
  - **3 MINOR:** der Eintrag behielt das Gespräch des ersten Klicks — er verfällt beim
    Gesprächswechsel.
  - **4 MINOR:** Barrierefreiheit von „vorgemerkt“ — Beschreibung am Knopf, Live-Region mit
    Ansagen, ein zweiter Klick hebt auf.
- **Backend und Studio-Texte (Befunde 5–9, 11–13), behoben — Tests zuerst rot, dann grün:**

| Befund | Was war falsch | Behebung | Wo |
|---|---|---|---|
| 5 MINOR | Die Tour trat für jede getippte Phrase aus IHRER Liste zurück, der Ablauf startet aber nur auf SEINE Wendungen. Laufen die Listen auseinander (beide im Studio pflegbar), startete auf eine getippte Bitte keine von beiden | Die Tour tritt für eine getippte Phrase nur zurück, wenn der ersetzende Ablauf sie selbst trägt (`ausloeser.trifft_text`); sonst nimmt die Tour sie wie bisher. Der Chip (`tour_action: start`) geht unverändert an den Ablauf | `graph/nodes/tour.py`, `tests/test_tour_node.py` (+2) |
| 6 MINOR | Prüfauftrag: nutzt die Notiz der Liste `tour_stand`? | Ja (`views/ablauf-notiz.ts`, `tourText`: `ersetzt`/`eingebaut`/`anderer`) — keine Änderung nötig | — |
| 7 MINOR | Hinweis „Tour aktiv“: der Ablauf ersetze die Tour „in jedem Fall“ | Neu gefasst (de/en): der Ablauf übernimmt den Tour-Chip; drei Ausnahmen genannt; „Abläufe → Liste zeigt, welche Führung gilt“. Der Hinweis „Startet über den Tour-Chip“ folgt Befund 5 | Studio `i18n/catalogue/fields-tour.ts`, `fields-tour.spec.ts` (neu), `fields-ablaeufe.ts` |
| 8 MINOR | Der Werks-Seed trägt die Testseite 359-mal; auf der Produktion führte jeder Chip dorthin | (a) `fuehrung_aus_tour.py --base-host https://…` (geprüfte `https`-Herkunft, Vorgabe: `base_host` der Tour), das Skript nennt die geschriebenen Hosts; (b) Hinweis von „Prüfen“: „Seiten führen zu: Host (n Schritte)“ für Chips und Links in den Texten; (c) Deploy-Hinweis | `scripts/fuehrung_aus_tour.py`, `services/ablauf/seiten_hosts.py` (neu), `api/config_ablauf.py`, `tests/test_fuehrung_wie_tour.py` (+16), `tests/test_ablauf_seiten_hosts.py` (neu), `docs/uebergabe-betrieb.md` §15 |
| 9 MINOR | `url_ok` nimmt jeden `https`-Host, das Widget verweigert einen nicht vertrauten still | Hinweis von „Prüfen“ je Host außerhalb der Kern-Domains des Widgets und der „Vertrauten Domains“ des Studios („kann vom Widget blockiert werden, wenn die Einbettung den Host nicht freigibt“, de/en). Die Kernliste steht im Backend an einer Stelle (`seiten_hosts.KERN_DOMAINS`); ein Test liest `trusted-host.ts` und schlägt fehl, wenn die Listen auseinanderlaufen | `services/ablauf/seiten_hosts.py`, `pruefung_texte.py`, `tests/test_ablauf_seiten_hosts.py` |
| 11 NIT | Kommentar an `tour_chip`: „wenn die eingebaute Tour aus ist“ | Kommentar berichtigt (kein Schema-Unterschied) | `domain/config_models/ablauf.py` |
| 12 NIT | `tour_chip_inaktiv` nannte die eingebaute Tour auch, wenn sie aus ist; `tour_chip_ersetzt` versprach getippte Bitten und stand auch am zweiten Ablauf mit Tour-Chip | Ist die Tour aus: „keine Führung aktiv“ (`tour_chip_inaktiv_ohne_tour`). „Ersetzt“ gilt dem Chip; getippt nur über eigene Wendungen. Nur der erste Ablauf mit Tour-Chip bekommt „ersetzt“, der andere die Warnung „tragen auch“. `tour_chip_ohne_wendung` folgt Befund 5 | `services/ablauf/pruefung.py`, `pruefung_texte.py`, `tests/test_ablauf_g2_fuehrung.py` (+3) |
| 13 NIT | Die Menge „über einen Knopf startbar“ stand dreimal ausgeschrieben | Eine Konstante `KNOPF_ARTEN`, benutzt von `ausloeser.per_knopf` und beiden Stellen der Prüfung. Sie steht in `pruefung`, weil `ausloeser` dieses Modul einführt (umgekehrt wäre es ein Kreis) | `services/ablauf/pruefung.py`, `ausloeser.py` |

- **Befund 10** (Testlücken) ist durch die späteren Runden geschlossen: Chip während eines Zugs
  der Person und Gesprächswechsel (`chat-shell-turn.spec.ts`), Chip durch den ganzen Zug
  (`test_fuehrung_graph_pg.py`), Tour-Phrase ohne Wendung des Ablaufs (`test_tour_node.py`),
  Führung nur für Angemeldete (`test_ablauf_uebersicht.py`). Befund 14 ist diese Notiz.

## Zweite Review-Runde F0/A

Nach der Behebung lief ein zweites, unabhängiges Review (Regel: nach einem sicherheitsrelevanten Umbau).
Ergebnis: **0 CRITICAL, 1 MAJOR, 1 MINOR, 3 NIT** — alle behoben (Plan §14). Beide Runden zusammen:
erste 0 CRITICAL, 1 MAJOR, 9 MINOR, 4 NIT; zweite 0 CRITICAL, 1 MAJOR, 1 MINOR, 3 NIT.

| Befund | Was war falsch | Behebung | Wo |
|---|---|---|---|
| 1 MAJOR, sicherheitsrelevant | Der Seiten-Ping ist ein Hintergrund-Zug: ein währenddessen gedrückter Chip ging nach seiner Antwort ab. Die Antwort führt aber den Ablauf weiter — bis zu einer Schreib-Vorschau mit offener Freigabe oder einer neuen Frage. Ein alter „Ja, so ausführen“ löste die Freigabe für eine Vorschau ein, die die Person nie sah. Ebenso ein Tour-Tick, der die Tour weiterführt | Zeigt ein Seiten-Ping oder Tour-Tick eine Antwort, verfällt der vorgemerkte Chip (angesagt: „Vormerkung aufgehoben“). Gesendet wird er weiter nach einem stillen Ping oder Tick und nach dem Kontext-Gruß | `frontend/projects/ui` (`controllers/seiten-ping.ts`, `tour.controller.ts`, Kommentar in `chat-shell.component.ts`), `chat-shell-turn.spec.ts`, `seiten-ping.spec.ts`, `tour.controller.spec.ts`, `e2e/chip-waehrend-laden.spec.ts` (+2) |
| 2 MINOR | Nach einem Ausstieg („Abbrechen“) startete die getippte Bitte „starte die Tour“ drei Züge lang nichts: die Tour trat für die Phrase zurück, der Vorlauf ließ den eben verlassenen Ablauf aus | Die getippte Wendung des Ablaufs, der die Tour ersetzt, startet ihn trotz Ausstiegs-Marke — ausdrücklich wie der Tour-Chip. Jeder andere Ablauf behält die Regel | `services/ablauf/zug.py` (`text_ausloeser`), `tests/test_tw4_ausstieg.py` (+2), `test_preflight_node.py` (+2), `test_fuehrung_graph_pg.py` (+1), `docs/ablaeufe.md` |
| 3 NIT | Der Verlauf eines Gesprächswechsels galt als Hintergrund-Zug, obwohl ihn noch niemand gesehen hat | `wechseln` lädt als Zug der Person: Chips sind so lange gesperrt, nichts wird vorgemerkt | `shell/lifecycle.ts`, `lifecycle.spec.ts`, `chat-shell-turn.spec.ts` |
| 4 NIT | Ersetzte ein zweiter Chip den vorgemerkten, blieb der Text der Live-Region gleich — nichts wurde angesagt | Die Ansage nennt den Chip („Zeig mir Mathe: Vorgemerkt – …“) | `shell/chat-shell.component.ts`, `chat-shell-turn.spec.ts` |
| 5 NIT | `--base-host` ließ im Host-Teil einen Rückstrich, einen senkrechten Strich, einen leeren Port und Zeichen ohne Breite durch | Nur Host-Zeichen (Buchstaben, Ziffern, Punkt, Bindestrich) oder IPv6 in Klammern, dazu ein Port aus Ziffern; ASCII-genau | `scripts/fuehrung_aus_tour.py`, `tests/test_fuehrung_wie_tour.py` (+15) |

- **Als offener Punkt aufgenommen** (`docs/offene-befunde-und-todo.md` §1, empfohlen als nächstes
  kleines Sicherheitspaket): die Schreib-Freigabe an die gezeigte Vorschau binden — heute löst ein
  kurzer Zustimmungstext im Folgezug sie ein; ein Bestätigungs-Chip mit der Kennung der Vorschau
  schlösse die ganze Klasse auf dem Server. Dazu: Wahl-Chips an den Lauf binden.

## Prüfung

- **Tests zuerst** in jedem Paket (rot gesehen, dann grün) — Einzelheiten je Paket im Plan
  (§7 „Tests rot → grün“, §8, §9).
- **F0/A:** `test_tour_node.py` (+9), `test_fuehrung_graph_pg.py` (+2 durch den ganzen Zug),
  `chat-shell-turn.spec.ts` (+7), E2E `chip-waehrend-laden.spec.ts` 2/2.
- **Review F0/A, Widget:** `npx ng test ui --watch=false` 124 Dateien, 1615 Tests; `ng test widget`
  4 Dateien, 98 Tests; E2E mit 3 Arbeitern 138/138; `check:a11y`, `check:contrast`,
  `check:tokens` grün.
- **Zweites Review F0/A:** `ng test ui` 124 Dateien, 1619 Tests; `ng test widget` 4 Dateien,
  98 Tests; eslint auf die geänderten Dateien, `check:a11y` grün; E2E `chip-waehrend-laden`,
  `write-preview`, `fuehrung` 12/12; Backend 8 Dateien rund um Tour, Führung, Vorlauf und Ausstieg
  365 bestanden, 5 weitere 140 bestanden; `ruff check` auf die geänderten Dateien sauber.
- **B und D:** `npx ng test studio --watch=false` 187 Dateien, 2260 Tests (vorher 179 / 2186);
  `npm run lint`, `check:tokens`, `check:a11y`, `check:contrast`, `check:radii`, `build:studio`
  grün; Sichtprüfung des gebauten Studios in Chromium mit Attrappen (40 und 38 Schritte).
- **F und G:** Auswahl des Auftrags 522 bestanden, breitere Auswahl (125 Dateien) 2416 bestanden;
  `ruff check` sauber; Studio 15 Dateien, 140 Tests.
- **Review F0/A, Backend:** die Auswahl rund um Tour, Führung, Prüfung, Übersicht, Schemas und
  OpenAPI (25 Dateien) 564 bestanden; breiter (63 Dateien: alle `test_ablauf*`, Seed-Wächter,
  i18n, Lotse, Vorlauf) 1203 bestanden, 1 übersprungen. `ruff check src tests scripts` sauber,
  `export_openapi.py --check` und `export_area_schemas.py --check` unverändert.
- **Nicht gelaufen (Stand dieser Runde):** die ganze Backend-Suite, die Browser-Abnahme im echten
  Studio (mit Backend). Die Läufe über den Endstand stehen unter „Schlussprüfung“ am Ende.

## Offen

- ~~Pakete E und C hier noch nicht beschrieben.~~ Stehen unten („Studio-Pakete B, C, D, E“).
- ~~Review-Befund 10.~~ Geschlossen (oben).
- ~~Sicherheit: Schreib-Freigabe an die gezeigte Vorschau binden.~~ Umgesetzt als S1 (unten). Offen
  bleibt: `plan_weiter` ohne Plan-Kennung (`docs/offene-befunde-und-todo.md` §1).
- Die Liste der Abläufe ist noch nicht „zwei kurze Zeilen“ (Kennzeile bricht in der Seitenliste um;
  Abhilfe liegt in `entry-list`, Plan §9 „Offen“).
- Sichtprüfung im echten Studio: Screenreader, Zoom 200 %, dunkles Schema.
- Andere stille Abweisungen während eines Zugs (Karten-Aktionen, Modul-Antworten, „Abbrechen“ in
  der Ablauf-Leiste) — eigenes kleines Paket.
- ~~`ablaeufe.start.tour.aus` („eingebaute Tour gilt: Ablauf aus“) nennt die eingebaute Tour auch,
  wenn sie ausgeschaltet ist.~~ Erledigt im Review F/G (F7): die Liste kennt
  `website_tour.enabled` und sagt dann „keine Führung aktiv“.
- Der Erzeuger schreibt immer nach `seeds/06-ablaeufe/fuehrung.yaml`; für eine Führung je Anlage
  wäre ein Ziel-Argument der kürzere Weg (heute: Arbeitskopie danach zurücksetzen).
- MCP: Wunsch `WLO_BAPI_FLOWS=*` an den MCP-Entwickler
  (`docs/mcp-rueckmeldung-2026-11-20-flows-freigabe.md`).

## Paket H — „Gliederungsdatei in WLO behalten?“ (21.11.)

**Was sich ändert:** Hat jemand in „Themenbaum erstellen“ eine reine Gliederungsdatei (Rolle
„Gliederung“, etwa einen Lehrplan) in WLO abgelegt, fragt der Ablauf nach dem Entwurf: „Die
Gliederungsdatei „…“ liegt in deinem persönlichen Bereich in WLO. Behalten oder aus WLO löschen?“.
„In WLO behalten“ beendet den Ablauf wie bisher. „Aus WLO löschen (nicht rückgängig)“ zeigt die
Vorschau des MCP in der Freigabe-Box; gelöscht wird erst nach „Freigeben“. Danach steht je Datei ein
Satz da (gelöscht; bleibt, weil sie verwendet wird, öffentlich ist, nicht von dir stammt …).

**Grenzen (Absicht):** nur mit persönlicher Anmeldung; nur wenn der MCP `wlo_delete_own_content`
führt (ab 1.6.0 — sonst erscheint die Frage nicht); nur Dateien mit Rolle „Gliederung“ aus dem
eigenen WLO-Upload dieses Laufs (nie „Gliederung und Material“, nie Material, nichts Älteres);
höchstens 10 Dateien. Die KI kann das Werkzeug nie rufen. Das allgemeine Löschen bleibt in Abläufen
gesperrt.

**Technik:** `services/ablauf/gliederung_loeschen.py` (Bindung, Dienste `gliederung_in_wlo` und
`gliederung_bericht`), `services/mcp/eigene_loeschung.py` (Wache am MCP-Client: ohne Erlaubnis des
Ablaufs wird nichts gesendet), `domain/write_confirm.py` (`NUR_IM_ABLAUF`), Katalog und
Argumentmodell, `treiber` (merkt den WLO-Upload am Lauf, prüft vor dem Vorlegen), `preflight` und
`preflight_ablauf` (prüfen vor dem Einlösen), Prüfung (45 Schritte je Ablauf statt 40; Ersatzweg
statt Voraussetzung für dieses Werkzeug), Seed `06-ablaeufe/themenbaum` (44 Schritte) und Registry
`05-knowledge/mcp-servers`, Texte de/en, Studio-Sperrgrund „nur im Ablauf“. Entwurf, Bedrohungen und
Entscheide: Plan §15 „H umgesetzt“; Bedienung: `docs/ablaeufe.md` („Eigene Gliederungsdatei aus WLO
löschen“).

**Deploy:** keine Migration, keine Variable; MCP ≥ 1.6.0 auf der Anlage; Werksabgleich für den
Ablauf und die Registry; wartende Läufe der alten Fassung von „Themenbaum erstellen“ enden.

**Tests:** `tests/test_h_gliederung_loeschen.py` (81); Auswahl des Auftrags 1162 bestanden (51 Dateien); breiter
4480 bestanden; `ruff` sauber; Schema- und OpenAPI-Abzug unverändert; Studio-Spec 16 bestanden.

**Offen:** zweites Review (sicherheitsrelevant), Live-Probe auf Staging, die Leiste zählt die
möglichen Halte am Ende mit.

## Dritte Review-Runde F0/A — Warteschlange der Chips vereinfacht (21.11.)

Dritte Review-Runde (Widget): **0 CRITICAL, 1 MAJOR, 3 MINOR, 1 NIT.** Drei Runden fanden je einen
Weg, auf dem ein vorgemerkter Chip etwas beantwortete, das die Person nie sah. Statt den nächsten
Weg zu flicken, ist die Regel verkleinert (Plan „Drittes Review: Warteschlange vereinfacht“).

**Was sich ändert:**

- Ein Chip-Klick wartet nur noch, während der **Kontext-Gruß** lädt (die zweite Blase „Du bist
  gerade in …“ am Gesprächsanfang, auch nach einem Sprachwechsel). Er wird gesendet, wenn der Gruß
  gelungen ist — scheitert der Gruß (Serverfehler, Frist), verfällt er mit der Ansage „Vormerkung
  aufgehoben“.
- Während **Seiten-Ping** (Ankunft in einer Führung) und **Tour-Tick** sind die Chips gesperrt wie
  in jedem anderen Zug: gedämpft, `aria-disabled`, weiter in der Tab-Folge. Ein Klick bleibt
  wirkungslos und wird nicht nachgeholt. (Vorher: vorgemerkt und nach einem stillen Ping gesendet.)
- Nach einer Antwort, um die niemand bat (Kontext-Gruß, Seiten-Ping, Tour-Tick, automatisch
  abgeholter Auftrag), bleiben die Chips noch 0,6 Sekunden gesperrt — ein Klick, der schon unterwegs
  war, trifft so keine Vorschau, die niemand lesen konnte.
- Unverändert: zweiter Klick hebt die Vormerkung auf, Anmelde-Chip und Lotsen-Chips gehen sofort,
  Texte (de/en).

**Technik:** `shell/chat-shell.component.ts` (`onQuickReply`, `_laden`, `_ungefragt`,
`CHIP_FRIST_MS`; der Chip steht nicht mehr in der Reihe der wartenden Aufträge),
`controllers/context-greeting.controller.ts` (meldet „gelungen“), `controllers/seiten-ping.ts`
(`SeitenPingContext`), `controllers/tour.controller.ts`, `controllers/collection-actions.ts`,
`shell/shell-contexts.ts`. Kein Backend, keine Texte, keine Konfiguration.

**Deploy:** nur das Widget-Bündel (keine Migration, keine Variable).

**Tests:** `ng test ui` 124 Dateien / 1634 Tests, `ng test widget` 98 Tests, eslint und `check:a11y`
ohne Befund; E2E `chip-waehrend-laden.spec.ts` 12 Tests (vorher 6; neu: Gruß scheitert, Seiten-Ping
und Tour-Tick je drei Ausgänge, Klick im Augenblick des Erscheinens), ganze E2E-Suite 146/146.
Bündel roh 698 975 B von 700 000 (+7 B), gzip 203 213 B (−18 B).

**Folgt als eigenes Paket:** die Bindung des Bestätigungs-Chips an die gezeigte Vorschau auf dem
Server (`docs/offene-befunde-und-todo.md` §1) — erst sie schließt die Klasse ganz.

## Studio-Pakete B, C, D, E und ihre Review-Runde (21.11.)

Nachtrag zu „Pakete und Themen“: die vier Studio-Pakete, die oben noch fehlten, samt dem Review
(**0 CRITICAL, 1 MAJOR, 14 MINOR, 7 NIT** — alle behoben) und fünf Punkten zur Bedienbarkeit.
Einzelheiten und Entscheide: Plan §8 (B, D), §11 (E, Bild-Nachtrag), §13 (C, Sprachen) und der
Abschnitt „Studio-Review behoben und Bedienbarkeit“.

**Was sich für die Redaktion ändert**

- **B — Prozessansicht.** Über der Liste der Schritte stehen „Verwendet“ (Werkzeuge, UI-Module,
  Kestra-Flows, Seiten — je mit den Schritten, die sie nutzen) und das Ablaufbild, immer sichtbar.
  Jeder Kasten sagt oben, was die Person an dem Schritt liest (sonst was an ihm hängt), darunter
  Art und Kennung. Je Ziel eine Zeile mit dem Weg dorthin („Ja → grundlage“, „sonst → …“, „bei
  Fehler → …“); am Pfeil zum nächsten Schritt steht, welche Wahl ihn geht. Der erste Kasten heißt
  „Start“, ein Ende hat einen doppelten Rand, und wo ein Lauf ausläuft, steht es da („endet hier,
  wenn keine Regel greift“).
- **C — Auswahl statt Freitext.** Modul, Werkzeug, Flow und die Werkzeuge eines KI-Schritts sind
  Auswahlen aus dem, was es gibt. Die Werkzeuge stehen in Gruppen (Dienste, lesende, schreibende mit
  Freigabe); ein UI-Modul steht mit seinem Titel da. Ist kein Flow freigegeben, sagt das Feld es und
  nennt den Ort der Freigabe — vorher war es still ein Freitextfeld.
- **D — Schrittliste.** Art als Etikett, Kurztext, Verschieben, „Neu“ fragt zuerst die Art. Nach
  jedem Verschieben, Anlegen, Kopieren oder Löschen steht da, wessen Weg sich dadurch geändert hat
  („‹a› führt jetzt zu ‹b›“) — ein Schritt ohne „Weiter“ fällt zum folgenden durch.
- **E — Leerzustände und Sprachen.** „optional – nichts eingetragen“ statt „(0)“; ein freiwilliger
  Block (Freitext, Aufteilen …) zeigt „Anlegen“ statt aufgeklappter Pflichtfelder. Texte je Sprache
  haben feste Zeilen Deutsch und Englisch.
- **Auftragsschritt.** Startet er einen Flow, der als schreibend freigegeben ist, ohne den Vermerk
  „Flow schreibt ins Repository“, steht es am Schalter, mit „Vermerk setzen“. Die Argumente sagen
  unter jeder Zeile in Worten, was sie aus dem Vorgang lesen. Umgebungsvariablen stehen hinter
  „Technischer Hinweis“.
- **Ein Begriff:** „Repository“ (vorher teils „Repositorium“).

**Was ohne das Review schiefging (und jetzt nicht mehr)**

- „Neu“ bei aktiver Suche legte den Schritt hinter Schritt 0 statt hinter den sichtbaren — eine
  stille Änderung des Ablaufs (MAJOR).
- Wer die letzte Sprache eines Texts leerte, speicherte `{}`; „Weitere Sprache“ speicherte `fr: ''`.
  Beides änderte die Fassung des Ablaufs und beendete wartende Läufe. Jetzt steht im Dokument weder
  eine leere Map noch eine leere Sprache.
- Das Ablaufbild rechnete in Pixeln, seine Schrift in `rem`: bei größerer Grundschrift lief Text aus
  den Kästen. Die Maße folgen jetzt der Grundschrift.
- Ein UI-Modul, das die KI als Werkzeug bekommt, stand unter „Werkzeuge“ UND unter „UI-Module“.
- Am Eintrag einer Schnellantwort stand als Hilfetext der Docstring des Modells („AS-3a (Plan …)“).

**Technik** (`frontend/projects/studio/src/app`, soweit nicht anders genannt)

- Neu: `schema-form/roh.ts`, `list-ops.ts`, `ablauf-durchfall.ts`, `katalog-label.ts`,
  `feld-hinweis.ts`, `flow-vermerk.ts`, `chip-liste.component.ts`, `map-tabelle.component.ts`,
  `ablauf-uebersicht.component.scss`, `ablauf-verwendet.component.scss`, `_ablauf-marke.scss`.
- Geändert: `schema-form/ablauf-{folge,wege,bild,schritt,verwendet}.ts`, die drei Komponenten der
  Prozessansicht, `object-list`, `art-wahl`, `entry-list`, `schema-field`, `field-control`,
  `list-items`, `sprach-map*`, `sammlung-anzeige`, `katalog-auswahl`, `teil-werte*`,
  `schema-to-fields`, `weiter-regeln`; `core/choices-api.service.ts` (`geladen`, die Einzelangaben
  eines Eintrags); Texte in `i18n/catalogue/{ablauf-prozess,area-editor,fields-ablaeufe,
  ablaeufe-seite}.ts` (de/en) und „Repository“ in weiteren Katalogen.
- Backend: `backend/src/boerdi/api/config_choices.py` — die Kataloge eines Ablaufs liefern
  zusätzlich `art`, `schreibt` und `titel` je Sprache. `value`, `label`, `area` bleiben an jedem
  Eintrag: wer den Endpunkt sonst liest, merkt nichts. `docs/api/openapi-v1.json` neu erzeugt (nur
  das Schema `Choice`).
- `frontend/scripts/check-a11y-structure.mjs` prüft jetzt auch `schema-form/` und die
  Inline-Vorlagen der Komponenten.

**Deploy:** Backend- und Studio-Image neu bauen (kein Widget, keine Migration, keine Variable,
keine Seeds). Ein älteres Studio am neuen Backend und umgekehrt verträgt sich: die neuen Angaben
sind zusätzlich, ohne sie zeigt das Studio die bisherige Beschriftung.

**Tests:** `ng test studio` 203 Dateien / 2454 Tests (vor dem Review 197 / 2371); eslint,
`check:tokens`, `check:a11y` (289 Vorlagen), `check:contrast`, `check:radii`, `build:studio` ohne
Befund. Backend: `test_config_choices.py`, `test_c_auswahl_im_ablauf.py`,
`test_openapi_contract.py` 38 bestanden, `export_openapi.py --check` unverändert. Sichtprüfung des
gebauten Studios ohne Backend (Attrappen), auch bei 20 px Grundschrift.

**Offen:** Prüfung im echten Studio mit Screenreader, Zoom 200 % und dunklem Schema;
`schema-field.component.ts` (506 Zeilen) und `object-list.component.ts` (354) bleiben groß.

## Review-Runde F/G (21.11.)

Ergebnis: **0 CRITICAL, 0 MAJOR, 5 MINOR, 7 NIT.** Alle bearbeitet (Plan §18), Tests zuerst rot,
dann grün.

**Was sich ändert:**

- **Ein schreibender Flow startet nur noch mit dem Vermerk** (G1, berührt die Freigabe-Invariante).
  Vorher entschied zur Laufzeit allein „Flow schreibt ins Repository“ am Schritt, ob der Auftrag
  über den MCP mit Freigabe-Box oder den Direktweg ging; die Kennzeichnung der Freigabe prüfte nur
  das Speichern. Ein Ablauf, der über Wiederherstellen, Werksabgleich oder `import-config` ohne den
  Vermerk in den Bestand kam, hätte den Flow ohne Rückfrage gestartet. Jetzt startet er nicht:
  Satz im Chat, Warnung im Log, Ersatzweg des Schritts.
- **Kennzeichnen geht auch ohne Studio-Liste** (G2): bei leerer Liste „Freigegebene Flows“ gilt die
  Freigabe des Servers (`B_API_JOBS_FLOWS`, sonst die Werksvorgabe). Die Abweisung steht am Feld,
  de/en (G4); vorgeschlagen werden die freigegebenen Flows.
- **Die Texte sagen, was die Kennzeichnung ist** (G3, G5): eine Angabe der Redaktion, die nichts
  freigibt; ein schreibender Flow, der fehlt, startet ohne Freigabe. Ein Wort: „Repository“.
- **Die Liste der Abläufe sagt die Führung genauer** (F6–F8): „ersetzt die eingebaute Tour nur für
  Angemeldete“, „keine Führung aktiv“ bei ausgeschalteter Web-Tour, „ein früherer Ablauf mit
  Tour-Chip geht vor“ auch, wenn der frühere nicht startet; ein ausgeschalteter Ablauf hinter
  einem anderen steht ohne Zusatz da. `tour_stand` trägt dafür sechs Stände (`docs/ablaeufe.md`).
- **Kleines** (F9, F11, F12): Wendungen zählen, wie der Zug vergleicht; „mindestens einer schreibt
  ins Repository“ bei mehreren Flows; ein Kommentar zum Abstand zwischen Datenbank und
  Zwischenspeicher. F10: der Server zählt UI-Module schon nach dem Katalog (Test dazu).

**Technik:** `services/ablauf/treiber.py` (`_starter_fuer`, `_OHNE_VERMERK`), `i18n/bot_text.py`,
`api/config_guards.py` (`_assert_kennzeichnung_ist_freigegeben`), `domain/config_models/kestra_flows.py`
(Regel raus, Katalog `ablauf_flows`), `i18n/messages.py`, `services/ablauf/uebersicht.py`
(`TourLage`), `services/ablauf/ausloeser.py` (`tour_lage`), `api/config_ablauf.py`,
`seeds/01-base/kestra-flows.yaml` (Kommentar); Studio `views/ablauf-notiz.ts`,
`i18n/catalogue/ablaeufe-seite.ts`, `core/ablauf-api.service.ts` (Kommentar),
`schema-form/area-schemas.fixture.ts` (erzeugt, eine Zeile). Tests: `tests/test_fg_review.py` (neu),
`test_ablauf_uebersicht.py`, `test_ablauf_dokumente.py`, `test_g_schreibende_flows.py`,
`ablauf-notiz.spec.ts`, `i18n/catalogue/ablaeufe-seite.spec.ts` (neu). Doku: `docs/ablaeufe.md`,
`docs/uebergabe-betrieb.md`, `docs/mcp-rueckmeldung-2026-11-20-flows-freigabe.md`.

**Deploy:** Backend und Studio neu bauen. Keine Migration, keine Variable. Nach dem Deploy das Log
auf `Auftrag nicht gestartet: schreibender Flow ohne den Vermerk repo_schreibt` ansehen — die Zeile
nennt einen Ablauf, dessen Schritt den Vermerk braucht.

**Tests:** Backend-Auswahl (25 Dateien) 441 bestanden; breitere Auswahl (135 Dateien) 2589
bestanden, 1 rot (Meldungs-Wächter, behoben und in den 441 grün; die 135 liefen danach nicht
erneut); `ruff` sauber; OpenAPI unverändert, Bereichs-Schemas neu erzeugt. Studio: 15 Dateien, 99
Tests, `eslint` sauber. Keine ganze Suite, kein Build, kein Browser.

**Offen:** die Prüfung eines Satzes Bereiche rechnet die Kestra-Wächter nicht gegen Satz und
Bestand zusammen (der Rückhalt beim Start deckt es); Sichtprüfung der Kennzeichnungs-Liste im
Studio (Chips zeigen jetzt die Beschriftung des Katalogs).

## S1 — Schreib-Freigabe an die gezeigte Vorschau gebunden (21.11.)

**Was sich ändert:** Der Chip „Ja, so ausführen“ unter einer Schreib-Vorschau gilt nur noch der
Vorschau, unter der er steht. Bisher war er gewöhnlicher Text, und jeder kurze Zustimmungstext
löste die Abnahme ein, die gerade offen war — auch eine neuere, die die Person nie sah (alter,
vorgemerkter oder verspäteter Chip, zweites Fenster). Jetzt trägt jede offene Abnahme eine
zufällige Kennung, der Chip schickt sie als Direkt-Aktion mit, und der Server löst nur ein, wenn sie
passt. Für die Person sieht alles aus wie vorher: dieselbe Beschriftung, dieselbe Blase im Verlauf.

- Chip einer anderen Vorschau: „Diese Vorschau gilt nicht mehr — mit diesem Klick wurde nichts
  ausgeführt.“ Ist eine andere Abnahme offen, steht ihre Vorschau erneut darunter, mit ihrem Chip.
- Zweiter Klick auf denselben Chip (Doppelklick, zwei Fenster): derselbe Satz, nichts doppelt.
  (Seit der Review-Runde S1, unten: „Das ist schon verarbeitet …“.)
- Getippt („ja“, „mach das“) gilt wie bisher — der bewusste Tastaturweg, **nicht** an die Vorschau
  gebunden (er gilt der Abnahme, die offen ist; jeder andere Zug verwirft sie).
- Gilt für die Werkzeuge der KI im Chat, den `werkzeug`-Schritt eines Ablaufs mit `freigabe` und
  die Vorschau eines Plans. Die Freigabe-Box eines Auftrags war schon gebunden.

**Technik:** neu `domain/abnahme_chip.py` (Kennung, Chip, Vergleich) und
`services/abnahme_chip_zug.py` (der Chip-Zug, der nichts einlöst); `domain/write_confirm.py`
(`remember_pending` vergibt die Kennung), `services/write_approval.py` (`chip_kennung`,
`bestaetigungs_chip`, Urteil in `discard_stale_approval`, eigene Prüfung in
`redeem_write_approval`, `_zustimmung_unklar` zeigt nach einem alten Chip die aktuelle Vorschau),
`graph/nodes/preflight.py` (der Chip geht den Weg des getippten Ja), `services/turn_persist.py`,
`services/ablauf/freigabe_zug.py` (`knoepfe`, `_LIEGT_BEREIT`), `services/ablauf/zug_basis.py`
(eine Zeile), Texte de/en (`write.chipStale`, `write.chipStaleCurrent`). **Kein Widget-Code** — das
Widget leitet Aktions-Pillen schon allgemein weiter. Entwurf, Bedrohungen, Entscheide: Plan §19
„S1 umgesetzt“; Bedienung: `docs/ablaeufe.md` („Der Bestätigungs-Chip gehört zu seiner Vorschau“).

**Deploy:** nur das Backend-Image; keine Migration, keine Variable, kein neues Widget-Bündel.
OpenAPI unverändert. Offene Abnahmen von vor dem Deploy (höchstens 10 Minuten alt) nehmen keinen
Chip, getippt gilt; die Person bekommt Satz und Vorschau neu.

**Tests:** `tests/test_s1_freigabe_an_vorschau.py` (35, rot gesehen: 21 von 32 vor dem Code);
Auswahl des Auftrags 36 Dateien / 1109 bestanden; breiter 198 Dateien, 4933 bestanden, 1 übersprungen; `ruff` sauber;
OpenAPI-Abzug unverändert; E2E `write-preview.spec.ts` 2/2 (der Test, der das alte Verhalten
festhielt, ist auf den neuen Vertrag umgestellt). Bündel nicht neu gebaut (roh 698 975 B, wie
zuvor).

**Offen:** ~~zweites Review (sicherheitsrelevant)~~ — erfolgt und behoben, siehe „Review-Runde
S1“ unten (dort auch: die Review-Runde braucht ein neues Widget-Bündel und ergänzt den Vertrag um
`Environment.eingabe`); die getippte Zustimmung bleibt ungebunden; „Plan fortsetzen“ und die
Wahl-Chips tragen keine Kennung von Plan bzw. Lauf; ob der Chip dem Deckel der Schnellantworten
entzogen wird (`docs/offene-befunde-und-todo.md` §1).

## Review-Runde H — „Gliederungsdatei in WLO behalten oder löschen“ (21.11.)

Zweites, unabhängiges Review zu Paket H: **0 CRITICAL, 1 MAJOR, 7 MINOR, 4 NIT** — alle behoben
(Plan §20 „H-Review behoben“, dort die Tabelle je Befund, die Entscheide HR-E1…E8 und die Läufe).

**Was sich für die Person ändert:**

- Die Frage „Behalten oder aus WLO löschen?“ erscheint nur noch, wenn das Löschen hier auch
  vorbereitet werden kann — nicht, wenn das Werkzeug im Studio ausgeschaltet ist, die Einbettung
  nur lesen lässt oder das Schreibrecht fehlt (MAJOR: vorher führte „Aus WLO löschen“ dann wortlos
  zum Ende, und die Datei galt als gelöscht).
- Lässt sich das Löschen nach der Wahl doch nicht vorbereiten, steht da: „Ich konnte das Löschen
  nicht vorbereiten – es wurde nichts gelöscht, alles liegt weiter in WLO.“
- **Gelöscht wird nur über den Knopf „Ja, so ausführen“ unter der Vorschau.** Ein getipptes „ja“
  löscht nichts; die Vorschau erscheint erneut mit dem Hinweis auf den Knopf. Kein Sprachmodell
  entscheidet über dieses Löschen.
- Neuer Knopf **„In WLO behalten“** an der Vorschau und nach einem Nein — der Ablauf endet, nichts
  wird gelöscht. Die Vorschau lädt an dieser Stelle nicht mehr zu Änderungen ein.
- Gilt die Freigabe beim Drücken nicht mehr (der MCP bietet das Löschen nicht mehr an, die Ablage
  hat sich geändert), steht da „Das Löschen wurde nicht ausgeführt – es wurde nichts gelöscht.
  Grund: …“ statt „WLO hat die Änderung abgelehnt“; der Ablauf wartet weiter.
- Der Bericht je Datei sagt „bleibt in WLO“ nur, wenn WLO das gemeldet hat; sonst „nicht bestätigt
  – sieh bitte in WLO nach“.
- Die Leiste zeigt am Entwurf den letzten Schritt als letzten („8 von 8“ statt „8 von 10“), solange
  keine Frage zur Gliederungsdatei kommt.
- Studio: „1 bis 45 Schritte“ (vorher 40) am Feld der Schritte.

**Technik:** `services/ablauf/gliederung_loeschen.py` (Auskunft `vorlegbar`, Bericht, Bindung beim
Einlösen ohne Aufruf, Ergebnis nach abgebrochenem Plan), `services/ablauf/treiber.py`
(`Umgebung.vorlegbar`, der Satz vor `bei_fehler`, Ablage nach dem Löschen),
`services/ablauf/freigabe_zug.py` (`vorlegbar`, „In WLO behalten“, Text der Box, gescheiterter
Plan), `services/ablauf/zug_basis.py`, `services/ablauf/werkzeuge.py`,
`services/ablauf/fortschritt.py` (Leiste), `services/zustimmung_pruefen.py` und
`services/write_approval.py` (nur der Knopf), `services/mcp/transport.py` (Wache am untersten
gemeinsamen Weg — vier Module gingen am Client vorbei), `services/mcp/eigene_loeschung.py` (die
Erlaubnis endet mit ihrem Block), `services/mcp/client.py` (Log ohne Kennungen),
`services/ablage/vorgang_teil.py` (`stand: geloescht`), `graph/nodes/preflight*.py`,
`services/turn_assembly.py`, `domain/wahl_knopf.py`, Texte de/en, Seed `06-ablaeufe/themenbaum`
(der Text nennt den Knopf beim Namen), Studio `i18n/catalogue/fields-ablaeufe.ts` (zwei Texte).

**Deploy:** zusammen mit Paket H, nichts Zusätzliches: Backend-Image mit Seeds, Studio-Bündel neu
(zwei Texte), ein Werksabgleich für `06-ablaeufe/themenbaum`. Keine Migration, keine Variable, kein
neues Widget-Bündel. Wartende Läufe der alten Fassung enden wie bei jeder Schritt-Änderung.

**Tests:** neu `tests/test_h_review.py` (54; rot gesehen: 43 von 50 vor dem Code), fünf
Gegenproben; Auswahl des Auftrags 45 Dateien, 1208 bestanden; gezielt die Tests der berührten Module (88 Dateien,
alle grün nach einer Anpassung am Wächter der Steuer-Knöpfe); `ruff` sauber; Schema- und
OpenAPI-Abzug unverändert; Prüfung der Werks-Abläufe leer, Selbsttests 7/7, 5/5, 20/20. Nicht
gelaufen: die ganze Suite, `*_pg`, `ng test`, E2E; kein Server, kein echter MCP.

**Offen:** drittes Review (sicherheitsrelevant) und Live-Probe; der Name in der Frage ist der
Dateiname, nicht der Titel aus WLO; der Satz „abgelehnt, nichts geändert“ nach einem gescheiterten
„Plan fortsetzen“ (alle Plan-Werkzeuge, vorbestehend); Ablage nach einem halben Plan mit Abbruch;
`gliederung_loeschen.py` und `freigabe_zug.py` sind groß geworden (Plan §20 „Offen“).

## Review-Runde S1 — was zustimmt, und die Schonfrist der Chips (21.11.)

Zweites, unabhängiges Review zu S1 und zur Warteschlange der Chips: **0 CRITICAL, 1 MAJOR, 5 MINOR,
3 NIT** — alle behoben, dazu eine vorbestehende Stelle derselben Klasse (Plan §21 „S1-Review
behoben“: die Tabelle je Befund, die Entscheide SR-E1…E10 und die Läufe).

**Was einer Schreib-Vorschau zustimmt — genau zwei Dinge:**

1. der Chip „Ja, so ausführen“ unter der Vorschau (Aktion mit ihrer Kennung);
2. getippter oder gesprochener Text („ja“, „mach das“) — wie bisher.

**Nicht mehr:** Text, den ein Klick auf eine Schnellantwort sendet — „Ja, bitte“ oder „Okay“ unter
einer älteren Blase, ein vom Modell vorgeschlagener Chip, ein Chip der Gastseite. Bisher löste so
ein Klick ein, was gerade offen war. Die offene Vorschau fällt dann wie nach jedem anderen Knopf;
kommt das Anliegen wieder, gibt es eine neue Vorschau.

**Was sich für die Person sonst ändert:**

- Nach einem alten Chip steht die Vorschau, die jetzt gilt, nur noch dann mit ihrem Chip darunter,
  wenn sie ganz gemerkt ist. Über 4000 Zeichen war die gemerkte Kopie still abgeschnitten (MAJOR:
  die Person hätte einem langen Plan über einem Ausschnitt zugestimmt, den sie zum ersten Mal sah).
  Dann bleibt es beim Satz „Diese Vorschau gilt nicht mehr …“, und die Abnahme fällt.
- Wird eine Vorschau erneut gezeigt, weil die Zustimmung nicht geprüft werden konnte oder das
  Werkzeug den Knopf verlangt, endet eine gekürzte Kopie sichtbar mit „… (gekürzt)“.
- Derselbe Klick noch einmal (Doppelklick; oder das Widget überträgt nach einem
  Verbindungsabbruch neu): „Das ist schon verarbeitet – das Ergebnis steht oben; sieh bei Bedarf in
  WLO nach.“ statt „mit diesem Klick wurde nichts ausgeführt“.
- Ein getipptes „ok“ mit einem Zusatz in anderer Schrift („ok нет не надо“, „不 ok“) gilt nicht
  mehr als glattes Ja; darüber urteilt die Zustimmungsprüfung wie über jeden freien Text.
- Nach einer Antwort, um die die Person nicht bat, bleiben die Chips 600 ms gesperrt — jetzt auch
  nach Aufträgen der Gastseite, nach „Stand prüfen“ und nach dem Start eines Ablaufs, den das
  Widget selbst auslöst; ebenso die Knöpfe in den Blöcken (etwa „Freigeben“). Die Frist zählt, ab
  wann die Antwort im Bild steht.

**Technik:** Backend — `domain/write_anzeige.py` (Merkmal „gekürzt“), `domain/abnahme_chip.py`
(Kennung nur als kurzer ASCII-Text), `domain/zustimmung.py` (Buchstaben außerhalb der Wortlisten),
`services/write_approval.py` (`chip_kennung` mit genauer Beschriftung und Modul-Antwort,
`text_per_chip`, `schon_verarbeitet`, `_abnahme_zuletzt`, Chip nur über der ganzen Vorschau),
`services/abnahme_chip_zug.py`, `graph/nodes/preflight.py`, `services/tool_loop.py` (der
Fingerabdruck-Weg nur nach einem Ja), `services/turn_persist.py` (Kommentar), `api/schemas.py`
(`Environment.eingabe`), Texte de/en (`write.chipDone`, `write.chipDoneOpen`,
`inline.writePreview.gekuerzt`). Widget — `stream/chat-api.ts` (Feld), `shell/chat-shell.component.ts`
(Merkmal am Chip-Zug, `_ungebeten`, Schonfrist ab dem nächsten Bild, eigener Kontext des
Seiten-Pings, `beschaeftigt` der Blöcke). Keine neuen Texte im Widget.

**Deploy:** Backend-Image und Widget-Bündel neu, danach Hard-Reload. Keine Migration, keine
Variable. `docs/api/openapi-v1.json` und `openapi-public.json` neu erzeugt (je +12 Zeilen:
`Environment.eingabe`); eingetragen in `docs/api/bewusste-vertragszusaetze.md`.

**Tests:** neu `tests/test_s1_review.py` (73; rot gesehen: 33 vor dem Code), fünf Gegenproben;
angepasst `test_s1_freigabe_an_vorschau.py` (zweiter Klick), `test_write_confirm.py` (2),
`test_mcp_vertrag_m5.py` (1). Auswahl des Auftrags 22 Dateien, 972 bestanden; breiter 149 Dateien,
3904 bestanden, 22 übersprungen; `ruff` sauber; OpenAPI- und Schema-Abzug nach dem Neuerzeugen
unverändert. Widget: neu `chat-shell-s1-review.spec.ts` (17; rot gesehen: 14 von 16) und ein Fall
in `chat-api.spec.ts`, angepasst `chat-shell-turn.spec.ts` (2); `ng test ui` 125 Dateien / 1652,
`ng test widget` 4 / 98, eslint und `check:a11y` ohne Befund; E2E `chip-waehrend-laden` +
`write-preview` 15/15 (ein neuer Test), fünf Nachbar-Specs 24/24. **Bündel: roh 699 432 B von
700 000 (+457 B), gzip 203 365 B von 210 000.** Nicht gelaufen: die ganze Backend-Suite, `*_pg`,
die ganze E2E-Suite; kein Server.

**Offen:** ein weiteres unabhängiges Review (sicherheitsrelevant, ein MAJOR); die getippte
Zustimmung bleibt ungebunden; Clients ohne das Merkmal zählen wie getippt; die Freigabe-Box eines
Auftrags zeigt die Sperre nicht sichtbar; „schon verarbeitet“ kennt den Weg über die
Werkzeug-Schleife nicht; 568 B bis zur Grenze des Bündels (Plan §21 „Offen“,
`docs/offene-befunde-und-todo.md` §1).

## Abschluss-Review H und S1 (21.11.)

Abschließendes, unabhängiges Sicherheits-Review: **H: 0 CRITICAL, 0 MAJOR, 1 MINOR, 3 NIT — S1:
0 CRITICAL, 1 MAJOR, 3 MINOR, 2 NIT.** Alle zehn Befunde behoben, dazu zwei rote Tests der Suite
(Plan §22 „Abschluss-Review behoben“: die Tabelle je Befund, die Entscheide AR-E1…E8, die Läufe).
Alle Review-Runden dieses Pakets zu H: 0/1/7/4, dann 0/0/1/3; zu S1: 0/1/5/3, dann 0/1/3/2.

**Was einer Schreib-Vorschau zustimmt — weiter genau zwei Dinge:** der Knopf „Ja, so ausführen“
unter der Vorschau; Text, den die Person selbst tippt oder spricht.

**Was jetzt nicht mehr zustimmt:**

- **Text der Gastseite** (MAJOR). Ein `startTask('ok')` oder ein Hinweis der Seite mit sofortigem
  Auslöser führte bei offener Vorschau die Änderung aus — die Seite bestätigte anstelle der Person.
- **Der Text einer Schnellantwort aus einem alten Widget-Bündel** (ohne das Merkmal aus der
  Review-Runde S1): der Server merkt sich, welche Text-Schnellantworten er in den letzten drei
  Antworten gezeigt hat, und erkennt sie selbst. Wer genau so einen Text tippt, wird wie ein Klick
  behandelt — dann bestätigt der Knopf.
- **Der Tour-Chip und andere Züge mit Tour- oder Seiten-Signal** — ohne dass ein Modell gefragt
  wird.
- **Verkleidete Absagen:** „ja ⓝⓔⓘⓝ“, „ok ₙₒ“, „ja №“, „ok 👎“, „ja ❌“ galten als glattes Ja. Die
  Prüfung liest jetzt die Unicode-Normalform; Absage-Zeichen sind ein Veto.

**Was sich für die Person sonst ändert:**

- Nach „WLO ist gerade ausgelastet“ und einem späteren Nein sagt ein alter Chip „Diese Vorschau
  gilt nicht mehr“ — nicht mehr „Das ist schon verarbeitet – das Ergebnis steht oben“.
- Kommt derselbe Klick noch einmal an, während schon die nächste Freigabe eines Ablaufs offen ist,
  steht unter ihr nur ihr Knopf — nicht zusätzlich „Vorschau erneut zeigen“.
- Am Löschschritt („Gliederungsdatei aus WLO löschen“): nach dem Löschen nennt auch die Liste der
  Strukturdokumente die Datei nicht mehr (der nächste Lauf bot sie sonst zum Lesen an); „In WLO
  behalten“ gilt nur der Vorschau, unter der der Knopf steht; die Hinweise laden dort nicht mehr
  zum Ändern ein, und „bisher wurde nichts gelöscht“ heißt „mit dieser Nachricht wurde nichts
  gelöscht“.
- Studio, Sicht „Daten“ eines Ablaufs: die drei Typen des Löschschritts tragen Namen
  („Gliederungsdateien in WLO“, „Gelöschte eigene Dateien“, „Bericht zum Löschen der
  Gliederungsdateien“; englisch entsprechend).

**Technik:** `services/write_approval.py` (`nicht_getippt` — die eine Stelle; `text_per_chip`
ohne Rand und Groß/Klein; `schon_verarbeitet` mit dem Zustand des Zugs; `_liegen_lassen`; Sätze
am Werkzeug nur im Ablauf), `services/schnellantwort_merker.py` (neu), `api/chat.py` (zwei
Aufrufe neben der Verbrauchsbuchung), `domain/zustimmung.py` (NFKC, Absage-Zeichen, Buchstaben als
Symbol), `services/ablauf/freigabe_zug.py` (`_LIEGT_BEREIT`, Kennung am Knopf „In WLO behalten“),
`services/ablauf/zug_basis.py`, `services/ablauf/treiber.py` und `services/ablage/vorgang_teil.py`
(`mit_folgeteil`), `services/ablauf/gliederung_loeschen.py`, `services/abnahme_chip_zug.py`,
`obs/log_inhalt.py` (`filterwerte(nur_anzahl=…)`) und `services/mcp/client.py`, Texte de/en
(`write.chipStaleCurrentOnlyButton`, `write.chipDoneOpenOnlyButton`, geändert
`write.confirmOnlyByButton`). Studio: `schema-form/ablauf-daten.component.ts`,
`i18n/catalogue/ablaeufe-seite.ts`. Doku: `docs/api/bewusste-vertragszusaetze.md` (berichtigt:
„Gastseite zählt wie getippt“), `docs/browser-plugin-einbindung.md`, `docs/ablaeufe.md`,
`docs/offene-befunde-und-todo.md`. **Kein Widget-Code, kein neues Feld im Vertrag.**

**Deploy:** Backend-Image und Studio-Bündel. Keine Migration, keine Variable, kein Werksabgleich,
kein neues Widget-Bündel (unverändert roh 699 432 B von 700 000).

**Tests:** neu `tests/test_abschluss_review.py` (95; rot gesehen vor dem Code: 25, 26 und 14 je Abschnitt), `tests/test_abschluss_review_pg.py` (2, echtes Postgres, Wegwerf-Datenbank), vier Fälle in `test_log_inhalt.py`; sieben Gegenproben und eine am Postgres-Test; angepasst `test_h_review.py` (1: „In WLO behalten“ drückt den gezeigten Knopf). Die beiden roten Tests der Suite (`test_log_ohne_inhalt`, `test_restbefunde_rb2`) sind grün — der Wächter über die Logzeilen ist unverändert. Auswahl des Auftrags 41 Dateien, 1133 bestanden; breiter 313 Dateien, 7494 bestanden, 2 übersprungen. Die ganze Backend-Suite auf dem Endstand (689 Testdateien, mit `*_pg`): 12958 bestanden, 5 übersprungen, in 29:00 min. `ruff` sauber; OpenAPI- und Schema-Abzug unverändert; Studio 14 Dateien / 73 Tests. Nicht gelaufen: `ng test ui`/`widget`, E2E; kein Server, kein echter MCP.

**Offen:** ein weiteres unabhängiges Review (wieder ein MAJOR in einem sicherheitsrelevanten
Teil); die Liste der Schnellantworten reicht drei Antworten zurück und kennt die Start-Pillen der
Begrüßung nicht; die getippte Zustimmung bleibt ungebunden; `write_approval.py` (1158 Zeilen),
`freigabe_zug.py` (739) und `treiber.py` (1350) teilen; Live-Probe am Löschschritt (Plan §22
„Offen“, `docs/offene-befunde-und-todo.md` §1).

## Durchtest-Befund B-1 — Links in festen Ablauf-Texten bleiben im Text (21.11.)

**Was war:** seit die Führung volle Adressen trägt (FS-1), nahm der Nachlauf fürs Widget ihren
Texten die Links: Aufzählungszeilen mit Link fielen weg (die Überschrift stand ohne Liste da), die
Links kamen in `web_links` (höchstens 5) und in eine Linkbox (zeigt 3) — 18 von 111 Zügen wichen
von der eingebauten Tour ab, und nach dem Neuladen sah dieselbe Blase anders aus als live.

**Was jetzt gilt:** der feste Text eines Ablauf-Schritts (`ui.fester_text`) bleibt, wie die
Redaktion ihn schrieb — für jeden Ablauf, auch für im Studio geschriebene Schritt-Texte mit Links.
Antworten der KI (auch KI- und Agent-Schritte eines Ablaufs) werden weiter ausgelagert. Karten,
Deckel der Schnellantworten und die Sperre der Suche sind unverändert.

**Geändert:** `backend/src/boerdi/services/widget_postprocess.py` (eine Bedingung an der
Link-Auslagerung). **Kein Widget-Code, kein Seed, kein neues Feld im Vertrag, keine Migration, keine
Variable.** Deploy: nur das Backend-Image.

**Tests:** zwei in `tests/test_widget_postprocess_orchestrator.py`; der Vergleich Führung gegen Tour
jetzt auch an der HTTP-Grenze — alle 35 Wege in `tests/test_fuehrung_durchspiel.py` (vor der
Korrektur 12 rot) und zwei Fälle am echten Zug-Graphen mit Postgres in
`tests/test_fuehrung_graph_pg.py` (Führung = Tour; live = Verlauf). Einzelheiten: Plan, „Durchtest-Befund
B-1 behoben“.

**Offen:** die 111 Züge des Durchtests noch einmal über echtes HTTP fahren (hier kein Server
gestartet).

## Bestätigungs-Review H und S1 (21.11.)

Unabhängiges Bestätigungs-Review nach dem Abschluss-Review: **0 CRITICAL, 1 MAJOR, 3 MINOR, 4 NIT.**
Alle acht Befunde behoben (Plan §23 „Bestätigungs-Review behoben“: die Tabelle je Befund, die
Entscheide BR-E1…E7, die Läufe). Alle Review-Runden dieses Pakets zu H und S1 zusammen: H
0/1/7/4, dann 0/0/1/3; S1 0/1/5/3, dann 0/1/3/2; Bestätigung (beide) 0/1/3/4.

**Was einer Schreib-Vorschau zustimmt — weiter genau zwei Dinge:** der Knopf „Ja, so ausführen“
unter der Vorschau; Text, den die Person selbst tippt oder spricht.

**Was sich für die Person ändert:**

- **„In WLO behalten“ nach einem abgelaufenen Plan wirkt wieder** (MAJOR). Lief beim Löschen der
  Gliederungsdatei ein Plan an und war er beim „Plan fortsetzen“ abgelaufen, wies der Server den
  dann gezeigten Knopf ab („Diese Wahl gilt nicht mehr“), und der Ablauf blieb stehen. Geschrieben
  wurde dabei nichts. Jetzt endet der Ablauf wie gewählt.
- **Ein getipptes „Ja“ verliert die Vorschau nicht mehr still**, wenn eine der letzten drei
  Antworten „Ja“ als Schnellantwort angeboten hat. Der Server kann getippt und geklickt dann nicht
  unterscheiden: er führt nichts aus, zeigt die Vorschau aber noch einmal und bittet „Bitte
  bestätige mit dem Knopf unter der Vorschau.“ Vorher kam wortlos eine neue Vorschau — bei jedem
  „Ja“ wieder.
- **Zeichen neben einem „ja“:** glatt (ohne Sprachmodell) ist eine Zustimmung nur noch mit
  Buchstaben, gewöhnlichen Satzzeichen und wenigen Zustimmungs-Zeichen (👍 ✅ ✔ ☑ 🙂 😊 👌 🆗 🙏).
  „ja ✕“, „ok ✗“, „ja ✋“, „ja 🤔“, „¬ja“ oder ein „ja“ mit unsichtbaren Zeichen dahinter galten
  bisher als glattes Ja; jetzt urteilt darüber das Sprachmodell. Das trifft auch harmlose Zusätze
  („ja 🎉“): ein kurzer Aufruf mehr, kein anderes Ergebnis.

**Was sich für Einbindungen ändert:** nichts am Vertrag. Ein Zug mit `from_host`, der die Aktion
des Bestätigungs-Knopfs trägt, gilt nicht als dieser Knopf (das Widget sendet das nie). Die Doku
sagt jetzt genau, was gemeint ist: die Einbindungs-API kann eine Vorschau nicht bestätigen — eine
Sicherheitsgrenze gegen ein Skript im selben Dokument ist das nicht.

**Technik:** `services/ablauf/freigabe_zug.py` (`nach_plan`: Kennung der Vorlage am Knopf),
`services/write_approval.py` (`_mit_merkmal`, Urteil `NUR_KNOPF` für den Text einer Schnellantwort,
`chip_kennung` ohne `from_host`, Satz je Werkzeug), `services/schnellantwort_merker.py`
(`_als_text` für kaputte Aktions-Chips, `auffrischen`, Rollback und kurze Sperrfrist in
`festhalten`), `services/db_sessions.py` (`sitzung_entities_frisch(sperr_frist_s=…)`),
`domain/zustimmung.py` (`_fremde_zeichen`, Erlaubnisliste der Zeichen), `services/tool_loop.py`
(liest das gespeicherte Urteil), `services/zustimmung_pruefen.py` (Kommentare), Texte de/en
(`write.confirmByButton`). Doku: `docs/browser-plugin-einbindung.md`, `docs/ablaeufe.md`,
`docs/api/bewusste-vertragszusaetze.md`, `docs/offene-befunde-und-todo.md`. **Kein Widget-Code,
kein Studio-Code, kein neues Feld im Vertrag.**

**Deploy:** nur das Backend-Image. Keine Migration, keine Variable, kein Werksabgleich, kein neues
Widget- oder Studio-Bündel.

**Tests:** neu `tests/test_bestaetigungs_review.py` (133; rot gesehen vor dem Code: 60 von 132,
dazu der Test zur Wiederholung) und `tests/test_bestaetigungs_review_pg.py` (1, echtes Postgres,
Wegwerf-Datenbank); der Quelltext-Test in `tests/test_abschluss_review.py` ist durch zwei
Verhaltens-Tests ersetzt (ein Zug durch `POST /api/chat` und durch den Strom). Angepasst, weil
sich das Verhalten ändert: `test_abschluss_review.py` (2 Fälle), `test_write_confirm.py`,
`test_s1_review.py`, `test_mcp_vertrag_m5.py` (die Tests der Werkzeug-Schleife setzen das
gespeicherte Urteil, wie der erste Knoten des Zugs es tut). Auswahl des Auftrags: 34 Dateien, 1163
bestanden. Die ganze Backend-Suite: 13131 bestanden, 5 übersprungen, in 28:43 min. `ruff` sauber;
OpenAPI- und Schema-Abzug unverändert. Nicht gelaufen: `ng test`, E2E; kein Server, kein echter MCP.

**Offen:** ob ein weiteres unabhängiges Review folgt (wieder ein MAJOR in diesem Teil, diesmal in
die sichere Richtung); vom Gastgeber gesetzte Aktions-Chips werden nicht gefiltert und „Plan
fortsetzen“ trägt keine Kennung des Plans; der Agent-Weg mit `write_mode: execute` bestätigt im
selben Lauf; die getippte Zustimmung bleibt ungebunden; `write_approval.py` (1198 Zeilen) teilen
(Plan §23 „Offen“, `docs/offene-befunde-und-todo.md` §1).

## Folgerunde zum Bestätigungs-Review (21.11.)

Unabhängiges Review der Korrekturen aus dem Bestätigungs-Review: **0 CRITICAL, 1 MAJOR, 1 MINOR,
5 NIT**, dazu vier Beobachtungen — eine davon hat sich als eigener Befund bestätigt. Alles behoben
(Plan §24 „Folgerunde zum Bestätigungs-Review“: Tabelle je Befund, Entscheide FR-E1…E9, Läufe).

**Was einer Schreib-Vorschau zustimmt — weiter genau zwei Dinge:** der Knopf „Ja, so ausführen“
unter der Vorschau; Text, den die Person selbst tippt oder spricht.

**Was jetzt gilt:**

- **Ein alter Schnellantwort-Text löst auch nach mehreren Zügen nicht ein** (MAJOR). Bot eine
  Antwort vor der Vorschau „Ja“ und „Okay“ an, führte aus einem Widget ohne Klick-Merkmal die
  Folge „Ja“, „Ja“, „Okay“ die Änderung aus: der Server merkte sich die gezeigten Texte nur für
  drei Antworten, und solange die Vorschau offen blieb, alterten sie weg. Jetzt trägt die offene
  Vorschau selbst, was seit ihr (und kurz davor) als Schnellantwort gezeigt wurde — das wächst
  nur und endet mit ihr.
- **Die Freigabe eines Auftrags gilt nur als Klick der Person** (eigener Befund aus der Prüfung).
  „Freigeben“ an der Box startet einen schreibenden Auftrag (Erschließung in WLO). Der Server
  nahm die Aktion auch aus einem Zug der Gastseite oder mit Tour- oder Seiten-Signal. Jetzt
  startet so ein Zug nichts; die Freigabe bleibt offen, die Antwort sagt „Freigeben kannst nur du
  selbst, mit dem Knopf in der Vorschau“. Dasselbe gilt für den Bestätigungs-Knopf einer
  Schreib-Vorschau mit Tour- oder Seiten-Signal.
- **Zeichen neben einem „ja“:** ein Gesicht aus Satzzeichen („ja :(“, „ok ;-)“) und Ziffern
  fremder Schriften („ja ٠“) sind keine glatte Zustimmung mehr (dann urteilt das Sprachmodell);
  das griechische Fragezeichen, das wie „;“ aussieht, zählt als Fragezeichen.
- **Getippt statt geklickt:** bittet der Server um den Knopf und liegt die Vorschau nicht mehr
  vor, sagt die Antwort nicht mehr „mit diesem Klick wurde nichts ausgeführt“.
- **„Nochmal versuchen“** unter einer Fehlermeldung gilt bei offener Vorschau als Klick, nicht als
  getippter Text.

**Technik:** `services/schnellantwort_merker.py` (`_binden`, `merken`, `war_schnellantwort`,
`uebernehmen`; `auffrischen` entfällt; Felder `qr` und `qr_voll` an `_pending_write`, Deckel 200;
`_als_text` fängt `RecursionError`), `services/write_approval.py` (`nicht_von_der_person`,
`chip_kennung`, `_neu_vorgelegt` erbt die Menge, Satz ohne gemerkte Vorschau, Kommentar im Kopf),
`services/ablauf/auftrag_freigabe_zug.py` (`freigeben`), `domain/zustimmung.py` (`_GESICHT`,
griechisches Fragezeichen, `isalnum`), `services/db_sessions.py` (Sperrfrist mindestens 1 ms),
`api/chat.py` (`_fehlerblase` merkt ihren Chip), Texte de/en (`write.confirmNotByText`,
`action.ablauf.freigabeNurKnopf`). Doku: `docs/ablaeufe.md`, `docs/browser-plugin-einbindung.md`,
`docs/api/bewusste-vertragszusaetze.md`, `docs/offene-befunde-und-todo.md`. **Kein Widget-Code,
kein Studio-Code, kein neues Feld im Vertrag.**

**Deploy:** nur das Backend-Image. Keine Migration, keine Variable, kein Werksabgleich, kein neues
Bündel.

**Tests:** neu `tests/test_bestaetigung_folgerunde.py` (71; rot gesehen vor dem Code: 38 von 69)
— mit einer Test-Welt, die Speicher und Datenbank trennt. Angepasst, weil sich das Verhalten
ändert: je ein Fall in `test_abschluss_review.py` und `test_abschluss_review_pg.py` (die offene
Abnahme trägt ihr neues Feld). Auswahl rund um Zustimmung und Abnahme: 55 Dateien, 1667 bestanden. Die ganze
Backend-Suite: 13202 bestanden, 5 übersprungen, in 27:00 min. `ruff` sauber;
OpenAPI- und Schema-Abzug unverändert. Nicht gelaufen: `ng test`, E2E; kein Server, kein echter
MCP, kein echtes Kestra.

**Offen:** ein weiteres unabhängiges Review (wieder ein MAJOR, dazu der eigene Befund);
empfohlen als eigenes Paket: ein positives Merkmal für getippte Eingaben (`eingabe: "getippt"`),
ohne das kein Text zustimmt — braucht eine Widget-Änderung (568 B frei) und die Umstellung der
Test- und Eval-Züge; eine andere neue Vorschau erbt die gemerkten Texte der alten nicht;
Begrüßungs-Chips kennt der Server nicht (Plan §24 „Offen“, `docs/offene-befunde-und-todo.md` §1).

## Drittes Bestätigungs-Review (21.11.)

Unabhängiges Review der Folgerunde: **0 CRITICAL, 1 MAJOR, 2 MINOR, 2 NIT.** Alles behoben (Plan
§25 „Drittes Bestätigungs-Review“: Tabelle je Befund, Entscheide DR-E1…E6, Läufe).

**Was jetzt gilt:**

- **Der Bestätigungs-Knopf steht immer unter der Schreib-Vorschau** (MAJOR). Der Deckel der
  Schnellantworten (ab Werk 2) strich ihn, sobald Steuer-Knöpfe neben ihm standen: am Löschschritt
  („In WLO behalten“, „Ablauf abbrechen“) fehlte der einzige Knopf, der dort bestätigt — die
  Gliederungsdatei ließ sich mit Werkseinstellung nie löschen. Jetzt ist er ein Steuer-Knopf, den
  kein Deckel streicht, auch nicht `max_count: 0`. Der frühere Entscheid „bei `max_count: 0` ist
  die Zustimmung ein Satz“ ist aufgehoben.
- **Text-Schnellantworten, die sich der Server nicht merken konnte, zeigt er nicht.** Fällt das
  Merken am Ende eines Zugs aus (Sperrfrist, Datenbankfehler), geht die Antwort ohne ihre
  Text-Chips hinaus; Aktions- und Steuer-Knöpfe bleiben. Das gilt auch für „Nochmal versuchen“
  unter einer Fehlermeldung.
- **„Plan fortsetzen“ gilt nur als Klick der Person.** Ein Zug der Gastseite oder mit Tour- oder
  Seiten-Signal setzt keinen Plan fort (auch keinen Löschplan); die Antwort sagt es, der Knopf
  steht wieder da.
- **Studio, Sitzungsansicht:** an einer offenen Abnahme steht die Zahl der gemerkten
  Schnellantworten, nicht mehr die Liste der Abdrücke.

**Technik:** `domain/wahl_knopf.py` (`_STEUER_AKTIONEN`), `services/schnellantwort_merker.py`
(`festhalten` meldet den Ausfall, `ohne_text_chips`), `api/chat.py` (`_schnellantworten_merken`
für POST, Strom und Fehlerblase), `services/plan_fortsetzen.py` (`weiter`),
`domain/write_anzeige.py` (`entities_for_display`), Texte de/en (`write.planOnlyButton`). Doku:
`docs/ablaeufe.md`, `docs/browser-plugin-einbindung.md`, `docs/offene-befunde-und-todo.md`.
**Kein Widget-Code, kein Studio-Code, kein neues Feld im Vertrag.**

**Deploy:** nur das Backend-Image. Keine Migration, keine Variable, kein Werksabgleich.

**Tests:** neu `tests/test_abnahme_chip_deckel.py` (17) und `tests/test_bestaetigung_runde3.py`
(20), zwei Fälle mehr in `tests/test_bestaetigung_folgerunde.py`; angepasst die Tests der
Steuer-Knöpfe und des Deckels (drei Dateien) und die Endpunkt-Tests mit Sentinel-Sitzung
(`test_chat_endpoint.py`, `test_chat_stream.py`). Auswahl: 49 Dateien, 1511 bestanden. Die ganze Backend-Suite:
13241 bestanden, 5 übersprungen, in 28:34 min. `ruff` sauber; OpenAPI- und
Schema-Abzug unverändert. Nicht gelaufen: `ng test`, E2E; kein Server, kein echter MCP.

**Offen:** ein weiteres unabhängiges Review (wieder ein MAJOR); der Strukturschritt
`eingabe: "getippt"` als eigenes Paket — das Widget lässt die Chips jeder Blase des laufenden
Gesprächs anklickbar, das Fenster des Servers reicht nur drei Antworten zurück (Plan §25 „Offen“,
`docs/offene-befunde-und-todo.md` §1).

## Gegenprüfung der dritten Runde (21.11.)

Ergebnis: **0 CRITICAL, 0 MAJOR, 1 MINOR, 5 NIT.** Die Behebungen tragen. Offen bleibt ein
vorbestehender Fall ohne Schreibwirkung (Direktstart und Schreib-Vorschau im selben Zug) und vier
Kleinigkeiten — geführt in `docs/offene-befunde-und-todo.md` §1. Geändert wurde nur ein veralteter
Kommentar in `services/turn_persist.py`.

## Schlussprüfung über den Endstand (21.11.)

- **Backend:** volle Suite `13241 passed, 5 skipped` (28:34 min, nach dem dritten
  Bestätigungs-Review); `ruff check` sauber;
  `export_openapi.py --check` und `export_area_schemas.py --check` unverändert.
- **Frontend, alle Schritte der CI lokal:** Lint und alle `check:*`-Wächter grün; Unit-Tests ui 1652,
  ui-module 555, widget 98, studio 2454; `build:widget`, `build:studio`, Modul- und Hüllen-Wächter
  grün; E2E 147 bestanden.
- **Budgets:** Widget roh 699 432 B von 700 000 B (frei 568 B), gzip 203 365 B von 210 000 B
  (Warnschwelle 200 000 B überschritten); `ui-upload` 25 200 B gzip von 26 000 B. Jede weitere
  Änderung am Widget braucht vorher eine Auslagerung in ein Nachlade-Modul.
- **Durchtest gegen eine Wegwerf-DB (21.11.):** Vorrang Ablauf vor Tour, Studio-Endpunkte,
  Themenbaum, Merkmale der Zustimmung grün; Befund B-1 gefunden und behoben.
- **Nicht geprüft:** der Zustimmungsweg mit echtem Kestra, das Löschen mit einem echten MCP ≥ 1.6.0
  (nur mit Attrappen; der Staging-MCP meldet seit dem 21.11. Version 1.6.0), die Sichtprüfung im
  echten Studio mit Screenreader und Zoom 200 %.
