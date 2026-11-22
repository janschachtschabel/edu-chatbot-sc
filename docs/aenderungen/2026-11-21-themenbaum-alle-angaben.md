# Themenbaum nimmt alles, was die Person bereitstellt (2026-11-21)

Plan: `docs/plans/2026-11-21-themenbaum-alle-angaben.md` (E1–E5, Abschnitt „Umsetzung“). Keine
Migration, keine neue Variable, kein Schema- oder Vertragswechsel, kein Widget-Bau.

## Warum

Rückmeldung 21.11.: Im Ablauf „Themenbaum erstellen“ wählt die Person „Meine Ordner“, lädt nur
**eine** Datei mit Rolle „Gliederung“ und lässt sie „Hier im Chat“ lesen — der Ablauf endet in
`ohne_daten` („Damit komme ich noch nicht weiter …“). Über „Ein Dokument mit Gliederung“ klappt
derselbe Upload. Ursache: drei Verzweigungen nach dem Upload, jede fragte nur, was ihr Knopf
erwartete (`ordner_geladen` zählte `struktur.zahlen.inhalte`, die eine Gliederung nicht zählt).
Vorgabe: Für den Themenbaum geht immer alles ein, was die Person bereitstellt.

## Was und wo

- **E1/E2 — ein Schritt `nach_upload`** (Seed `backend/seeds/06-ablaeufe/themenbaum.yaml`) statt
  `dokument_gelesen`, `ordner_geladen` und `dateien_weg`. `dokument_laden`, `ordner_laden`,
  `dateien_laden` und `dokument_chat` führen dorthin (`weiter`), ebenso `daten` nach „Ja,
  verwenden“ mit Dateien. Reihenfolge: in WLO abgelegt (`abgelegt_block` dieser Auswahl) →
  `erschliessen_weg`; Gliederung gelesen (`strukturdokument`) → Fragen; Ordner mit Unterordnern →
  `aus_ordnern`; Material gelesen (`metadaten` dieser Auswahl) → Fragen; Dateien mit Namen →
  `aus_dateien`; alter Teil `document` → Fragen; sonst `ohne_daten`. Die Bindung an die Auswahl
  (`block_id`) bleibt. 42 statt 44 Schritte (Stand der Erweiterung und der Review-Runde 1: unten).
- **E4 — `zum_entwurf` und `nach_lesen` nach dem Inhalt.** Gliederung in der Auswahl
  (`struktur.zahlen.strukturdokumente > 0`) → `entwurf_dokument` bzw. die Fragen; dann Material
  dieser Auswahl → `inhalte_menge`; der gewählte Knopf nur noch als Rückfall. `nach_lesen` nahm
  die Gliederung vor den Unterordnern — **durch die Erweiterung (E6) aufgehoben**: Ordner gehen vor,
  die Person entscheidet (siehe unten).
- **E3 — der Dokument-Entwurf nimmt die Materialien mit.**
  `backend/src/boerdi/services/strukturentwurf_zuordnung.py`: neu `zum_dokument` (Materialien des
  Teils `metadaten` derselben Auswahl an die Punkte) und in `zuordnen` der Schalter
  `abschnitte_sind_materialien` — im Dokument-Entwurf nennen `abschnitte` Abschnitte des Dokuments
  (`a1` …, dieselbe Form wie die Kennungen der Materialien), darum ordnet dort nur die Einbettung
  zu; der Rest steht unter `nicht_zugeordnet`. `backend/src/boerdi/ui_module/dienst.py`
  (`_strukturentwurf`): der Aufruf nach einem Entwurf `aus_dokument`. Die Quelle bleibt `dokument`;
  ohne solche Materialien bleibt der Entwurf unverändert.
- **E5 — „Nochmal auswählen“ verwirft auch `strukturdokument`** (`ohne_daten`, Option `nochmal`).
  Die übrigen Wahlen, die die Auswahl verwerfen, taten es schon über das Paar
  `document`/`strukturdokument` (`typen.ALIAS_PAARE`).
- **Nachtrag — vorbelegtes Thema bei Gliederung + Material**
  (`backend/src/boerdi/services/ablauf/vorbelegung.py::_thema_aus_daten`): lag `metadaten` vor,
  bekam `entwurf_dokument` kein `thema`, obwohl sein Hinweis „thema ist vorbelegt“ sagt und
  `thema` Pflicht ist. Trägt die Auswahl eine Gliederung (`struktur.zahlen.strukturdokumente > 0`,
  wie `zum_entwurf`), gilt jetzt der Name des ersten Strukturdokuments (ohne Endung) wie im reinen
  Dokument-Weg; der reine Material-Weg bleibt ohne vorbelegtes Thema.
- **Nachtrag — Rückgriff auf die Ablage nur für diese Auswahl**
  (`backend/src/boerdi/services/dokumente/strukturdokument.py::im_vorgang`): ohne Teil
  `strukturdokument` las der Entwurf die Gliederungen aus `ablage` — nach E4/E5 erreichbar mit
  einer früheren WLO-Ablage, „Anderes wählen“ und einem neuen Upload nur mit Namen (Gliederung +
  Material): `entwurf_dokument` las die Gliederung der früheren Auswahl. Liegt eine Auswahl
  (`struktur`) da, gilt der Rückgriff jetzt nur für deren Ablage (`arbeitsstand_teile.gebunden`);
  ohne Auswahl (Vorgang vor TG-3a) bleibt er.
- **Tests:** neu `backend/tests/test_themenbaum_alle_angaben.py` (Wege je Kombination durch die
  Simulation, E5) und `backend/tests/test_themenbaum_alle_angaben_entwurf.py` (E3). Selbsttest
  „Nichts Brauchbares hochgeladen, nochmal“: der zweite Upload ist jetzt der gemeldete Fall
  (höchstens 20 Selbsttests; der frühere zweite Upload — ein Ordner mit Unterordnern — steht im
  neuen pytest). Bestandstests mit den alten Schritt-IDs nachgezogen (`test_tg6_themenbaum`,
  `test_tg6_review`, `test_tg6_review2`, `test_p4_themenbaum_erschliessen`,
  `test_paket_u6_themenbaum`, `test_paket_e_volltext_ehrlich`).
- **Doku:** `docs/ablaeufe.md` („Beispiel: Themenbaum erstellen“, Punkte 3–5).

## Verhalten, das sich ändert

- „Meine Ordner“ oder „Meine Dateien“ mit einer gelesenen Gliederung → Entwurf aus dem Dokument
  (bisher `ohne_daten` bzw. Entwurf aus den Dateinamen). Liegt daneben Material, steht es an den
  Punkten.
- ~~Ordner mit Unterordnern **und** Gliederung → Entwurf aus der Gliederung~~ — **durch die
  Erweiterung (E6) aufgehoben**: dann fragt der Ablauf, woraus die Struktur entsteht.
- „Ein Dokument mit Gliederung“ mit nur Material → Entwurf aus den Inhalten (bisher `ohne_daten`
  bzw. ein Dokument-Entwurf ohne Dokument).
- „Meine Dateien“ mit Ordnern mit Unterordnern → Entwurf aus den Ordnern (wie „Meine Ordner“;
  bisher Entwurf aus den Inhalten).
- „Nur die Dateinamen senden“ mit Gliederung und Material → die Dateinamen gehen in den Vorgang, der
  Entwurf versucht das Dokument und bietet ohne Text „hier im Chat lesen lassen“ an.

## Deploy

1. Backend-Image bauen und ausrollen.
2. `import-config --werksabgleich` (die Werksfassung des Ablaufs „Themenbaum erstellen“ ändert sich).
3. Hat Staging eine eigene Fassung von „Themenbaum erstellen“: im Studio „Werksfassung verwenden“ —
   sonst gilt dort die alte Verzweigung weiter. Ein wartender Lauf der alten Fassung setzt nicht
   fort (die Fassung hängt an den Schritten, `treiber.fassung`); der Ablauf lässt sich neu starten.

## Erweiterung (21.11. abends, Nutzer-Freigabe): E6–E10, E2 aufgehoben

- **E6/E7 — die Person entscheidet, woraus die Struktur entsteht**
  (`backend/seeds/06-ablaeufe/themenbaum.yaml`). Ordner mit Unterordnern gehen in `nach_upload` und
  `nach_lesen` jetzt **vor** der Gliederung (E2 aufgehoben): Ordner-Entwurf, Prüfpunkt, dann
  `ordner_frage` (neu): mit Gliederung der Auswahl `ordnung_frage` (neu, E6: „Beides zusammen
  nutzen (empfohlen)“, „Meine Ordnerstruktur übernehmen“, „Das Gliederungsdokument gibt die
  Struktur vor“), sonst `ordner_weiter` (E7, ersetzt „So lassen / Mit deinen Angaben
  verfeinern“: „Meine Ordnerstruktur übernehmen (empfohlen)“, „Ordner übernehmen, mit Materialien
  verbessern“, „Neu aus den Materialien ordnen“). Die Erklärungen stehen im Fragetext (Labels
  höchstens 60 Zeichen). `zum_entwurf` liest die Antworten. Neuer KI-Schritt `entwurf_beides`. 45
  Schritte (die Obergrenze). Neuer Teil `ordnung` (die Antwort auf E6), verworfen wie `ordnerweg`.
- **E8 — kombinierter Entwurf.** `ui_strukturentwurf` kennt den Parameter `ordnung`
  (`beides` | `ordner`; Manifest `frontend/projects/ui-module/src/ui-strukturentwurf/manifest.json`,
  `node scripts/module-register.mjs` schrieb `backend/src/boerdi/ui_module/manifeste.json` neu — das
  Widget-Register blieb unverändert, es trägt nur Laufzeitfelder). Ihn setzen nur
  `agent.feste_argumente` (`entwurf_beides`: `aus_dokument` + `beides`; `entwurf_ordner`: `ordner`,
  gilt auch mit `vorlage` — `ui_module/dienst.aufruf`). Die Quellen liest der Server aus den Teilen
  derselben Auswahl (`backend/src/boerdi/ui_module/dienst_quellen.py`, neu):
  - `beides`: Umriss der Ordner (`struktur`) und Übersicht der Materialien (`metadaten`, Titel,
    Beschreibung, Schlagworte — Inhalte aus WLO nur mit Metadaten, hier im Chat gelesene auch mit ihrem lokal gewandelten Text, Gliederungen mit Volltext und Metadaten) gehen an Ebene 1 (`Auftrag.zusatz`,
    `strukturentwurf_prompt.oben_aus_dokument`), vorher durch `_ebene_eins_pruefen`; danach die
    Zuordnung (E3).
  - `ordner` + `vorlage`: trägt die Auswahl eine Gliederung, ergänzt ein Aufruf die Vorlage um ihre
    fehlenden Themen als neue, leere Punkte (`backend/src/boerdi/services/strukturentwurf_quellen.py`,
    neu; `strukturentwurf_dienst.erzeugen(ergaenzen=…)`), die Gliederung vorher moderiert.
  - `aus_inhalten` (E7 „neu“): hat die Auswahl Unterordner, geht ihr Umriss als Hinweis mit.
- **E9 — „Gliederung und Material“ (`beides`)** zählt als Material: der Teil `struktur` trägt
  serverseitig `material` (`inhalt` und `beides`, `arbeitsstand_teile`); `nach_upload` fragt danach
  (das Widget zählt `beides` nur bei `zahlen.strukturdokumente`).
- **E10 — Lücken bleiben:** die `vorgaben` aller KI-Schritte behalten dünne Punkte als sichtbare
  Lücke, statt sie zusammenzulegen oder wegzulassen.
- **Tests:** neu `backend/tests/test_themenbaum_quellen_frage.py` (E6/E7/E9/E10 durch die
  Simulation) und `backend/tests/test_themenbaum_kombiniert.py` (E8). Nachgezogen:
  Seed-Selbsttests (neue Knöpfe, `ordner_frage` im Weg), `test_tg6_nachpruefung`,
  `test_tg6_review`, `test_tg6_review2`, `test_tg6_themenbaum` (neue Labels, Regeln, KI-Schritt);
  aus `test_themenbaum_alle_angaben.py` fielen die zwei E2-Wege (jetzt E6).
- **Doku:** `docs/ablaeufe.md`, `docs/ui-module.md` (Strukturentwurf).

Deploy wie oben: Backend-Image (es trägt `manifeste.json`), `import-config --werksabgleich`, auf
Staging ggf. „Werksfassung verwenden“. Kein Widget-Bau (das Register ist unverändert).

## Review-Runde 1 der Erweiterung (21.11. nachts)

Unabhängiges Review: 0 CRITICAL, 2 MAJOR, 6 MINOR, 2 NIT, 1 vorbestehender MINOR — alle behoben.

- **Dokument ohne Text nach E6 (MAJOR):** `entwurf_dokument` und `entwurf_beides` gehen bei einem
  Fehler zu `dokument_fehlt` (neu): mit Ordnern dieser Auswahl `ohne_dokumenttext_ordner` (neu) —
  „Ohne Gliederung weiter, mit meinen Ordnern“ (Prüfpunkt mit den Ordnern, dann E7; nur Dokument
  und Antwort E6 werden verworfen; die Marke `ohne_gliederung` lenkt an E6 vorbei) oder „Ordner
  samt Gliederung hier im Chat lesen“ (`ordner_chat`, neu: der ganze Ordner kommt wieder, nur im
  Chat); ohne Ordner wie bisher `ohne_dokumenttext`.
- **Materialien beim Übernehmen der Ordner (MAJOR):** mit `ordnung: ordner` (E6 „Ordner“, E7
  „verbessern“) geht die Übersicht der Materialien derselben Auswahl (nur Metadaten, moderiert)
  als Daten an jede Vertiefung (`strukturentwurf_prompt.unterthemen(materialien=…)`); der Text von
  E7 sagt es jetzt.
- **Ergänzen ohne Text / abgewiesen (MINOR 3, 4):** ohne Volltext der Satz `ohne_volltext`, bei
  abgewiesener Gliederung ein eigener Hinweis — der Entwurf bleibt die Vorlage
  (`ui_module/dienst_quellen.Quellen.hinweis`). Ergänzt wird nur mit gelesener Gliederung
  (Teil `strukturdokument`).
- **„Beides“ nimmt die geprüften Ordner (MINOR 5):** der in `ordner_pruefen` bearbeitete Entwurf
  dieser Auswahl (`quelle: ordner`, `quelle_block`) statt des rohen Ordnerbaums.
- **Ordner beim Einsortieren (MINOR 6):** der Ordnerpfad einer Datei geht in ihren Text für die
  Einbettung (`strukturentwurf_zuordnung.ordnerpfade`, bei `zum_dokument`).
- **Gliederung nur mit Namen (MINOR 7):** `nach_upload` führt dann zu `ohne_dokumenttext` („hier
  im Chat lesen lassen“) statt zu `ohne_daten`; Selbsttest „Dokument nicht gelesen, nochmal“
  umgestellt.
- **Schrittzahl (MINOR 8):** `pruefung.MAX_SCHRITTE` 60 statt 45 (Konstante, Docstrings,
  Studio-Hinweis `fields-ablaeufe.ts` de/en, Kommentar `body_limit`; die Selbsttests des Seeds
  brauchen 1,0 s von 5 s Budget, ihre Grenze bleibt 20). Der Themenbaum hat 48 Schritte.
- **Vorbestehend (`strukturdokument_teil.aus_ablage`):** liegt eine Auswahl vor, nehmen
  `mit_ablage` (`ablage/vorgang_teil.mit_folgeteil`) und der Rückgriff in `im_vorgang` keine
  Knoten ersetzter Stapel (`frueher`) mehr mit.
- **Einstieg:** „Ja, neue Struktur“ und „Anderes wählen“ verwerfen auch `ordnerweg`, `ordnung`,
  `ohne_gliederung`, `soll_ist` — ein wartender Lauf desselben Ablaufs ohne Ablage behält seinen
  Vorgang (`zug._ziel_vorbereiten`).
- **Wortlaut (NIT):** E6 spricht von „einer Gliederung“ (auch mehrere Dokumente), der Knopf heißt
  „Die Gliederung gibt die Struktur vor“; E7 nennt das echte Label.
- **Tests:** neu `backend/tests/test_themenbaum_review1.py`; nachgezogen
  `test_themenbaum_alle_angaben.py` (Gliederung nur mit Namen), `test_h_gliederung_loeschen.py`
  (Grenze 60), Seed-Selbsttest „Dokument nicht gelesen, nochmal“.

Deploy zusätzlich: Studio-Bau nur für den Hinweistext „1 bis 60 Schritte“ (kosmetisch).

## Review-Runde 2 (22.11.)

Zweites Review: 0 CRITICAL, 4 MAJOR, 8 MINOR, 6 NIT — behoben bis auf NIT 17 (siehe unten).
Strukturentscheid (Plan, „Review-Runde 2“): **ein Signal je Quelle** — die Gliederung gilt nur über
den Teil `strukturdokument` (gelesen; abgewählt = verworfen), Material über `metadaten` dieser
Auswahl, Ordner über `structure`; `zahlen.strukturdokumente` heißt nur noch „eine Gliederung kam
mit Namen“. Die Simulation schreibt wie der Betrieb: eine Eingabe an einem Modul-Schritt darf
`teile` mitbringen (`ablage`, `strukturdokument` beim Ablegen in WLO).

- **MAJOR 1:** `zum_entwurf`, `nach_lesen`, `ordner_frage` lesen die Gliederung am Teil
  `strukturdokument` — nach „Ohne Gliederung weiter, …“ gilt sie nirgends mehr (die Marke
  `ohne_gliederung` lenkt eine nur mit Namen gesendete am Versuch vorbei).
- **MAJOR 2:** `dokumente/stand.laden` greift mit einer Auswahl (`struktur`) nicht mehr auf alle
  Gliederungen der Sitzung zurück.
- **MAJOR 3:** `daten` prüft Ordner mit Unterordnern vor „bereit: Dokument“ — auch nach „Ja,
  verwenden“ kommen Ordner-Entwurf und E6.
- **MAJOR 4:** `dokument_fehlt` kennt ohne Ordner das Material: `ohne_dokumenttext_material` (neu)
  — „Ohne Gliederung weiter, mit meinen Materialien“ (verwirft nur die Gliederung) oder „Alles hier
  im Chat lesen lassen“ (`ordner_chat`, jetzt für Ordner und Dateien).
- **MINOR 5:** `fragen_da` (neu): liegt `umfang` vor, geht es ohne zweite Fragen zum Entwurf;
  Einstieg, „Anderes wählen“, „Andere Grundlage“, „Nochmal auswählen“ verwerfen `umfang`.
- **MINOR 6:** Ordner-Umriss und Material-Übersicht werden einzeln geprüft; ein abgewiesener Zusatz
  fällt weg, mit Hinweis — der Entwurf bleibt.
- **MINOR 7:** ein Schritt mit festem `aus_dokument` weist `vorlage: true` auf den
  Ordner-Entwurf (`quelle: ordner`) ab (`dienst._strukturentwurf`); den eigenen Entwurf zu
  vertiefen bleibt erlaubt (Review A, MAJOR 1, `test_ablauf_feste_argumente`).
- **MINOR 8:** E7 „verbessern“ geht über `angaben_da` (ohne gelesene Angaben die Dateinamen).
- **MINOR 9:** die Vertiefung bekommt höchstens 1500 Zeichen der Übersicht
  (`prompt.VERTIEFUNG_MATERIAL`), vor den Daten des Punkts (gleicher Anfang für den Cache).
- **MINOR 10:** E6 benennt den Unterschied („eigene Punkte“ bzw. „nur die Punkte der Gliederung“);
  Material nur „liegt es bei“.
- **MINOR 11:** „Nochmal auswählen“ verwirft auch `ohne_gliederung`, `ordnerweg`, `ordnung`,
  `soll_ist`, `umfang`.
- **MINOR 12:** E7 „neu“ nimmt den geprüften Ordner-Entwurf als Umriss.
- **NIT 13:** die Kniffe für Attrappen sind entfernt (Attrappen nachgezogen); die Zuordnung nach
  `aus_inhalten` steht mit der nach `aus_dokument` in `dienst_quellen.nachher` — `dienst.py`
  293 Zeilen. **NIT 14–16, 18:** Kommentar in `scripts/fuehrung_aus_tour.py`, Knopfname im
  Docstring, Satz „nur mit Namen“ bei E6 „Ordner“, „sehr kleiner Abschnitt bleibt ein Punkt“ in
  der Aufforderung. **NIT 17** (Vorbelegung des Themas bei E7 „neu“) bleibt: nur über das Label
  zu erkennen, kosmetisch.
- **Beobachtung BEREITSTELLUNG:** bestätigt — Lehrplan A und Material eines zweiten Felds:
  `zum_entwurf` nahm bis dahin das Material und überging A. Mit dem Strukturentscheid entsteht der
  Entwurf aus A, das Material wird einsortiert (beides, was die Person bereitgestellt hat).
- **Volltext-Regel (Nutzer 22.11., endgültig):** Inhalt in WLO/edu-sharing → nur Metadaten
  (Titel, Beschreibung, Schlagworte von Kestra), nie der WLO-Volltext (geprüft: kein Pfad liest
  ihn — `metadaten_lesen` liefert nur Metadaten, Volltext liest nur `strukturdokument`). Inhalt
  hier im Chat → **neu** der lokal gewandelte Text an Ebene 1 von `aus_inhalten` und `beides`
  (`ui_module/dienst_quellen._lokale_texte`): nur die Sitzungsdokumente, deren `upload_id` im Teil
  `metadaten` dieser Auswahl steht (Lader `dokumente/stand.texte_lader` an der Umgebung,
  `inhalt_texte`), zusammen höchstens 40 000 Zeichen, je Datei anteilig (höchstens 8 000); was
  nicht passt, bleibt bei den Kurzangaben, die Antwort sagt es; geprüft wie der ganze Text einer
  Gliederung (in Stücken, mit Frist), abgewiesen ohne Text. Einsortieren und Vertiefung bleiben
  bei den Kurzangaben. Bis dahin ging nur die Kurzangabe ein. Gliederung/beides → Volltext und
  **neu** ihre Metadaten, falls gebildet (`angaben` an Ebene 1, aus `metadaten` mit `rolle:
  struktur` derselben Auswahl); `beides` steht zugleich als Material in der Übersicht (E9).
- **Tests:** neu `backend/tests/test_themenbaum_review2.py` (18, zuerst alle rot) und
  `test_themenbaum_volltext.py` (6, je Zeile der Regel; 5 zuerst rot); nachgezogen die
  Selbsttests (`fragen_da`, `angaben_da`, WLO-Lehrplan mit `strukturdokument` beim Ablegen),
  `test_themenbaum_*` (Wege), `test_themenbaum_kombiniert` (MINOR 6, 7), Attrappen in
  `test_paket_k_durchtest`, `test_tb_t1_…`, `test_tg4_…`, `test_tg5_…`, `test_tg7_…`.

## Review-Runde 3 (22.11.)

Drittes Review: 0 CRITICAL, 2 MAJOR, 6 MINOR, 4 NIT, ein vorbestehender — behoben.

- **MAJOR 1:** „Material liegt vor“ zählt der Server (`struktur.material`, `inhalt` + `beides`;
  alte Teile `zahlen.inhalte`) — in `dokument_fehlt` und `inhalte_menge` (vorbestehend: zählte über
  `metadaten.inhalte.4` in WLO auch Gliederungen). Ein Lehrplan-Scan in WLO allein landet wieder
  beim Scan-Ausweg `ohne_dokumenttext`.
- **MAJOR 2:** `strukturentwurf_quellen.gliederung_angaben` nimmt `ist_gliederung` (auch
  `beides`, in WLO wie lokal); mit `ordnung: beides` steht `beides` nur in der Material-Übersicht.
- **MINOR 3:** `nach_lesen` führt eine Gliederung über `angaben_da`: ohne Angaben aus WLO erst die
  Dateinamen (`aus_dateien`); scheitert das (keine Materialien), geht es über `dateien_fehlt`
  (neu) mit der Gliederung weiter. 51 Schritte.
- **MINOR 4:** beim Ergänzen (E6 „Ordner“) gehen die Angaben der Gliederung mit; der Volltext
  bewusst nicht (das Ergänzen bleibt knapp: Übersicht und Anfang).
- **MINOR 5:** im Dokument-Weg gehen `beides`-Dateien nicht zusätzlich als Materialtext ein.
- **MINOR 6:** `stand.texte_lader` liest in SQL nur die genannten Kennungen
  (`ablage.nach_kennungen`) und vermerkt die Nutzung (`beruehren`).
- **MINOR 7:** die Simulation nimmt an Modul-Schritten nur `ablage` und `metadaten` an und leitet
  `strukturdokument` daraus ab (`simulation._server_teile`, wie `vorgang_teil.mit_folgeteil`); die
  WLO-Lehrplan-Selbsttests bringen die Ablage jetzt beim Ablegen mit (Rolle `struktur`).
- **MINOR 8:** Tests für `texte_lader` gegen Postgres, für die Nähte (`respond`, `respond_agent`,
  `tool_loop_module`, `agent_loop`) und für 1–3.
- **Beobachtung (Entscheid):** die lokalen Texte gehen auch im reinen Dokument-Weg an Ebene 1, in
  einem gemeinsamen Budget: Ebene 1 trägt zusammen höchstens 120 000 Zeichen
  (`dienst_quellen.EBENE1_ZEICHEN`), der ganze Text der Gliederung geht vor, die Materialtexte
  nehmen den Rest (höchstens 40 000).
- **NIT 9–12:** der Deckel rechnet die Überschriften mit; Sätze nach Grund (abgewiesen bzw. ohne
  Urteil) und Zahl (Singular/Plural); veraltete Kommentare; „Andere Grundlage“ an beiden Auswegen.
- **Vorbestehend:** `entwurf_ordner` setzt `vorlage: true` fest (sonst entstand ohne das Argument
  der KI ein freier Entwurf); `pruefung_feste` erlaubt `vorlage` fest, nur nicht neben
  `aus_dokument`/`aus_inhalten`. Bestandstest `test_ablauf_feste_argumente::test_vorlage_…_nie_fest`
  entsprechend umgestellt (das alte „nie fest“ war hier der Fehler).
- **Tests:** neu `backend/tests/test_themenbaum_review3.py`.

### Durchtest mit echten Zügen (22.11., in Runde 3)

- **B-1:** schickt die KI den Zweck („Unterricht planen“), einen Platzhalter („Stoff-Soll aus den
  bereitgestellten Materialien“) oder kein Thema, gilt das vom Server berechnete
  (`vorbelegung.vorbelegt`, `strukturentwurf_platzhalter.nicht_fachlich`; die Vorbelegung trägt
  den Zweck als `_zweck`, der nie ein Argument wird). Ein Sachthema der KI geht weiter vor.
  `platzhalter_thema` kennt „Stoff-Soll“, „Gliederung“, „Dokument“; ein Dateiname wird sprechend
  (`sprechend`: ohne Endung, Datum und Trenner). Der Metadaten-Titel der Gliederung aus WLO ging
  schon vor (`_aus_strukturdokumenten`); die erste Überschrift des Dokuments ist nicht eingebaut.
- **B-2:** ein KI-Schritt nimmt `bei_fehler`, wenn er keinen **neuen** Teil `ausgabe`
  hervorbrachte — der Treiber merkt sich beim Eintritt einen Abdruck (`lauf.ausgabe_vorher`,
  `treiber._abdruck`). Bis dahin zählte ein schon vorhandener Ordner-Entwurf als Ergebnis, und
  „Weiter im Ablauf“ endete mit ihm statt bei den Auswegen.
- **B-3:** `kein_dokument` sagt im Ablauf (feste Argumente) „Weiter im Ablauf“ statt „im
  Auswahlfeld noch einmal wählen“ (`dienst_fehler.kein_dokument_ablauf`).
- **B-4:** offen (`docs/offene-befunde-und-todo.md`, §1).
- **B-5:** die Auswege ohne Text sagen „ließ sich kein Entwurf erstellen“.
- **B-6:** das Log nennt je Entwurf Zahl und Zeichen der lokalen Texte an Ebene 1 (keine Inhalte).
- **Tests:** neu `backend/tests/test_themenbaum_durchtest_r3.py` (9, zuerst alle rot).
- **Nachgeschärft nach der vollen Suite:** B-2 gilt nur für KI-Schritte **mit** `bei_fehler`
  (ein Schritt ohne Ausweg, dessen Ausgabe ein Modul davor schrieb, geht weiter — eigene Abläufe,
  `test_ablauf_zug`); MINOR 3 nimmt die Dateinamen nur, wenn die Auswahl Material trägt
  (`struktur.material`, sonst `zahlen.inhalte`) — eine Gliederung allein geht wie in P4 (UO-6)
  ohne Dateinamen zu den Fragen (`test_p4_…`, umgestellt). Bestandstest `test_tg7_durchtest`
  erwartet den sprechenden Namen („Lehrplan Biologie Sek1“).

### Nachtest und Review 4 (22.11.)

- **N-1 (MAJOR, durch B-2):** „gescheitert“ am KI-Schritt heißt jetzt: weder ein Entwurf entstanden
  noch einer übernommen. `zug.nach_uebernahme` reicht `uebernommen=True` an `treiber.weiter_ki` —
  eine Übernahme ist nie ein Scheitern; ein Schritt mit fester `vorlage` hat mit ihr ein Ergebnis
  (auch bei `nichts_zu_vertiefen`); sonst zählt der Abdruck vom Eintritt (nur mit `bei_fehler`).
  Abweichung von „Erfolgs-Kennzeichen statt Abdruck“: ein KI-Entwurf wird erst mit der Übernahme
  zum Teil, der Treiber sieht die Blöcke des KI-Zugs nicht — für „Weiter“ ohne Übernahme bleibt der
  Abdruck das kleinste verlässliche Zeichen. `ausgabe_vorher` entfällt nach dem Schritt.
- **MINOR 3:** `_zweck` nur, wenn der Zweck ein Label der Frage `wofuer` ist (getippter Zweck
  verdrängt kein Sachthema).
- **MINOR 4:** der Platz der Materialtexte zieht Umriss, Übersicht und Angaben ab; ohne ganzen Text
  der Gliederung rechnet er mit Gliederung und Anfang (9 500 Zeichen). Bleiben nach der Prüfung des
  ganzen Texts weniger als 35 s bis zum Fristende, gelten die Kurzangaben (mit Satz).
- **MINOR 5:** an Modul-Schritten nimmt die Simulation nur `ablage`.
- **NIT:** `pruefung_feste` ohne doppeltes Tupel, Simulations-Meldung zweisprachig, `sprechend`
  (erst Trenner, dann Datum), `inhalte_menge`-Rückfälle nur ohne Zähler, eindeutige
  Test-Erwartung. Nicht umgesetzt: Naht-Tests als Verhaltens-Test und die Aufrufer-Bindung im
  Postgres-Test von `texte_lader` (bleiben Quelltext- bzw. Sitzungs-Prüfung).
- **A-1:** der Metadaten-Titel einer Gliederung aus WLO geht schon vor (`_aus_strukturdokumenten`);
  im Chat gelesene reine Gliederungen haben keine Kurzangaben — der aufbereitete Dateiname bleibt.
- **Tests:** neu `backend/tests/test_themenbaum_review4.py` (12, zuerst alle rot).
