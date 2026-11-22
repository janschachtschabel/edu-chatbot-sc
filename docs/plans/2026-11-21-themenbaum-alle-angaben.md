# Plan 2026-11-21: Themenbaum nimmt alles, was die Person bereitstellt

## Anlass (Rückmeldung 21.11.)

Im Ablauf „Themenbaum erstellen“ wählt die Person „Meine Ordner“, lädt aber nur **eine Datei** hoch,
markiert sie als **Gliederung** und lässt sie „Hier im Chat“ lesen. Der Ablauf endet in `ohne_daten`
(„Damit komme ich noch nicht weiter …“). Derselbe Upload über „Ein Dokument mit Gliederung“ klappt.

Nutzer-Vorgabe: Der Ablauf muss so etwas abfangen. **Für die Erstellung des Themenbaums werden immer
alle Informationen übergeben, die die Person bereitstellt.**

## Befund

Es ist ein Fehler der Ablaufsteuerung, nicht der Texterkennung (die Datei wurde gelesen).

| Verzweigung nach dem Upload | fragt | Gliederungsdatei allein |
|---|---|---|
| `dokument_gelesen` | WLO-Ablage → `strukturdokument` → `document` | ✔ |
| `ordner_geladen` | WLO-Ablage → Unterordner → `struktur.zahlen.inhalte` | ✘ (`inhalte` zählt Gliederung nicht) |
| `dateien_weg` | `metadaten` → WLO-Ablage → `struktur.zahlen.inhalte` | ✘ |

Dazu:
- `zum_entwurf` und `nach_lesen` wählen den Entwurf nach dem **gewählten Knopf** (`teil.grundlage`),
  nicht nach dem, was bereitliegt.
- Der Entwurf nimmt genau eine Quelle: `aus_dokument` (Gliederung) **oder** `aus_inhalten` (Material)
  **oder** `vorlage` (Ordner). Lädt die Person Gliederung **und** Material hoch, gehen die Materialien
  im Dokument-Weg verloren.
- Das gelesene `strukturdokument` verwerfen „Nochmal auswählen“, „Andere Grundlage“, „Anderes
  wählen“ und „Ja, neue Struktur“ nicht — ein früher gelesenes Dokument wirkte in eine neue Auswahl.
- „Sammlung prüfen“ (ab Werk aus) hat nur ein Ordner-Feld ohne Rollen — nicht betroffen.

## Entscheide

- **E1 — Eine Entscheidung nach jedem Upload (`nach_upload`), nach dem Inhalt.** Die drei
  Verzweigungen werden eine; die drei Upload-Felder führen dorthin. Reihenfolge:
  1. in WLO abgelegt (diese Auswahl) → `erschliessen_weg` (wie heute)
  2. Gliederungsdokument gelesen → Fragen, dann Entwurf aus dem Dokument (E3)
  3. Ordner mit Unterordnern → Entwurf aus den Ordnern (wie heute)
  4. Material gelesen (`metadaten` dieser Auswahl) → Fragen, Entwurf aus Inhalten
  5. Dateien mit Namen → `aus_dateien` (wie heute)
  6. altes `document` → Fragen
  7. sonst `ohne_daten`
- **E2 — Die Gliederung ist die Zielstruktur.** Liegt ein Gliederungsdokument vor, geht es vor
  Ordnern: „Eingangsstruktur ist nicht Zielstruktur“. Ordner und Material sind dann Herkunft der
  Materialien.
- **E3 — Alle Angaben in den Entwurf.** Der Entwurf aus dem Dokument ordnet danach die gelesenen
  Materialien derselben Auswahl den Punkten zu (dieselbe Zuordnung wie `aus_inhalten`, Paket N3).
  So gehen Gliederung **und** Materialien ein; Ordnernamen gehen über die Materialien mit.
- **E4 — `zum_entwurf` und `nach_lesen` nach dem Inhalt**, der gewählte Knopf nur noch als
  Rückfall: Gliederungsdokument → `entwurf_dokument`; Ordnerweg → `entwurf_ordner`; Material →
  `inhalte_menge`; sonst wie heute.
- **E5 — `strukturdokument` gehört zur Auswahl.** Alle Wahlen, die die Auswahl verwerfen, verwerfen
  auch `strukturdokument`; „Ja, verwenden“ (bereitgestellt) behält es.

## Prüfung

- Tests je Kombination: Zweig (Dokument, Ordner, Dateien) × Inhalt (Gliederung allein, Material
  allein, beides, Ordner mit Unterordnern + Gliederung) × Ort (Chat, WLO) — Weg bis zum Entwurf.
  Der gemeldete Fall zuerst (rot).
- Entwurf aus Dokument mit Materialien: die Materialien stehen an Punkten.
- Verwerfen: nach „Nochmal auswählen“ wirkt ein früheres Dokument nicht mehr.
- Seed-Tests (`tests:` im Seed), Prüfung des Ablaufs, volle Backend-Suite.

## Deploy

Backend-Image; `import-config --werksabgleich`. Hat Staging eine eigene Fassung von
„Themenbaum erstellen“: im Studio „Werksfassung verwenden“.

## Umsetzung (21.11.)

Änderungsnotiz: `docs/aenderungen/2026-11-21-themenbaum-alle-angaben.md`.

- **E1/E2:** Seed `06-ablaeufe/themenbaum.yaml` — `nach_upload` ersetzt `dokument_gelesen`,
  `ordner_geladen` und `dateien_weg`; die vier Upload-Felder und `daten` (bereit `dateien`) führen
  dorthin. Regeln in der Reihenfolge des Entscheids; „Gliederung gelesen“ ist der Teil
  `strukturdokument` (nur hier im Chat — eine Gliederung, von der nur der Name kam, zählt nicht),
  „Material gelesen“ `metadaten.block_id` gleich `{teil.struktur.block_id}`. 42 Schritte.
- **E4:** `zum_entwurf` und `nach_lesen` erkennen die Gliederung an
  `struktur.zahlen.strukturdokumente > 0` — nicht am Teil `strukturdokument`. Entscheid: die Auswahl
  ist an dieses Feld gebunden; der Teil `strukturdokument` kann nach einer WLO-Ablage auch Knoten
  früherer Stapel tragen (`strukturdokument_teil.aus_ablage` nimmt `frueher`), und die Selbsttests
  des WLO-Wegs kennen ihn nicht (die Simulation schreibt keine Ablage). In `zum_entwurf` stehen
  nach der Gliederung „Material dieser Auswahl“ und dann erst der Knopf „Dokument“ (Rückfall).
  Folge: „Nur die Dateinamen senden“ mit Gliederung und Material versucht den Dokument-Entwurf und
  bietet ohne Text „hier im Chat lesen lassen“ an (Test
  `test_gliederung_nur_mit_namen_und_material_versucht_das_dokument`).
- **E3:** `strukturentwurf_zuordnung.zum_dokument` (gerufen in `ui_module/dienst._strukturentwurf`
  nach `aus_dokument`). `zuordnen` mit den `abschnitte` des Dokument-Entwurfs hätte falsch
  zugeordnet: dort heißen die Abschnitte des Dokuments `a1`, `a2` … wie die Materialien. Kleinste
  Anpassung: der Schalter `abschnitte_sind_materialien=False` — dann ordnet nur die Einbettung zu,
  der Rest steht unter `nicht_zugeordnet`. `quelle` bleibt `dokument`; `quelle_block` kommt dazu
  (so verknüpft das Speichern die node_ids der Ablage, `arbeitsstand._entwurf_mit_knoten`).
- **E5:** nur „Nochmal auswählen“ fehlte `strukturdokument` — „Ja, neue Struktur“, „Anderes
  wählen“, „Andere Grundlage“ und die Auswege des Dokument-Entwurfs verwerfen `document` und damit
  über `typen.ALIAS_PAARE` auch `strukturdokument` (der Befund oben traf für sie nicht zu). Ein
  Wächter-Test prüft: jede Wahl, die `structure` verwirft, verwirft `strukturdokument`.
- **Abweichungen:** Der Seed trägt höchstens 20 Selbsttests (`AblaufArea.tests`, `max_length=20`)
  und hatte 20. Statt die Grenze zu heben (Schema, Studio, Zeitbudget der Simulation) zeigt der
  Selbsttest „Nichts Brauchbares hochgeladen, nochmal“ jetzt nach „Nochmal auswählen“ den gemeldeten
  Fall; sein früherer zweiter Upload (Ordner mit Unterordnern) und die übrigen Kombinationen
  (Dateien mit Gliederung allein, Ordner mit Unterordnern und Gliederung, Gliederung und Material im
  Chat, WLO-Ablage mit Gliederung und Ordnern, Material in WLO, nur Namen) laufen in
  `backend/tests/test_themenbaum_alle_angaben.py` durch dieselbe Simulation. „Meine Dateien“ mit
  Ordnern mit Unterordnern geht jetzt den Ordner-Weg (E1, Regel 3) — bisher der Entwurf aus den
  Inhalten.
- **Nachtrag 1 — vorbelegtes Thema:** `vorbelegung._thema_aus_daten` gab neben `metadaten` kein
  `thema` (der Material-Weg leitet es aus den Inhalten ab) — auch auf `entwurf_dokument`, dessen
  Hinweis „thema ist vorbelegt“ sagt (`thema` ist Pflicht). Trägt die Auswahl eine Gliederung
  (`struktur.zahlen.strukturdokumente > 0`, dieselbe Erkennung wie E4), gilt der Name des ersten
  Strukturdokuments; ohne Gliederung bleibt es beim Material-Weg ohne Thema (Gegenprobe im Test).
  Auf dem WLO-Weg kommt das Thema wie bisher zuerst aus den Metadaten der abgelegten Gliederung
  (`_aus_strukturdokumenten`, Titel).
- **Nachtrag 2 — Rückgriff auf die Ablage:** erreichbar, darum geschlossen. Eine frühere
  WLO-Ablage mit Gliederung bleibt im Vorgang (`ablage` ist nicht verwerfbar); „Anderes wählen“
  bzw. „Andere Grundlage“ verwerfen `strukturdokument`; ein neuer Upload „Nur die Dateinamen
  senden“ mit Gliederung und Material führt über E4 zu `entwurf_dokument`, und
  `strukturdokument.im_vorgang` las ohne Teil die Gliederung der früheren Ablage. Kleinste
  Änderung: liegt eine Auswahl (`struktur`) da, nur die Ablage, die an sie gebunden ist
  (`arbeitsstand_teile.gebunden`, dieselbe Bindung wie die node_ids); ohne Auswahl (Vorgang vor
  TG-3a/TG-3d) bleibt der Rückgriff, wie Review Paket E, MINOR 2 ihn festhielt. Tests
  `test_ein_dokument_einer_frueheren_auswahl_wird_nicht_gelesen` (Weg durch die Simulation, dann
  der Leser) und `test_der_rueckgriff_bleibt_fuer_die_eigene_ablage_und_alte_vorgaenge`.

## Erweiterung nach Rückmeldung (21.11. abends, Nutzer-Freigabe „ja passt so“)

Nutzer-Vorgabe: Liegt nur eine Gliederung vor → die Gliederung; nur eine Ordnerstruktur → die Ordner;
**Ordnerstruktur und Gliederung → aus beidem ein kombinierter Vorschlag, im Zweifel fragen** (die
Person nicht entmündigen; die Formulierung muss klar sagen, was gemeint ist). Unstrukturierte Dateien
(Rolle Material) gehen mit ihren **Metadaten, nicht ihren Volltexten** ein — auch zusammen mit Ordnern
und Gliederung. Die Frage nach dem Zweck bleibt leitend.

E2 („Gliederung geht vor Ordnern“) ist damit **aufgehoben** und durch E6/E7 ersetzt.

- **E6 — Frage bei Ordnerstruktur + Gliederung** (Schritt vor dem Entwurf; nur wenn beides vorliegt):
  „Woraus soll die Struktur deines Themenbaums entstehen?“
  - `beides` **Ordnerstruktur und Gliederungsdokument zusammen nutzen (empfohlen)** — das Dokument gibt
    die Ordnung vor, deine Ordner fließen ein, die Materialien werden einsortiert.
  - `ordner` **Meine Ordnerstruktur übernehmen** — das Gliederungsdokument ergänzt nur fehlende Themen.
  - `dokument` **Das Gliederungsdokument gibt die Struktur vor** — die Ordner dienen nur zum Einsortieren
    der Materialien.
- **E7 — Frage bei Ordnern mit Material ohne Gliederung** (ersetzt „So lassen / Mit deinen Angaben
  verfeinern“): „Woraus soll die Struktur entstehen?“
  - `uebernehmen` **Meine Ordnerstruktur übernehmen (empfohlen)** — jede Datei bleibt in ihrem Ordner.
  - `verbessern` **Ordnerstruktur übernehmen und mit den Materialien verbessern** — Vorschläge, nichts
    wird automatisch umsortiert.
  - `neu` **Neu aus den Materialien ordnen** — die Ordner zählen nur als Hinweis.
- **E8 — Kombinierter Entwurf.** Der Entwurf kann mehrere Quellen zugleich nehmen: Gliederungsdokument,
  Ordnerstruktur (als Vorlage bzw. Hinweis je nach Antwort E6/E7) und eine Übersicht der Materialien
  (Titel, Beschreibung, Schlagworte aus `metadaten` derselben Auswahl; Inhalte aus WLO nur mit Metadaten, hier im Chat gelesene auch mit ihrem lokal gewandelten Text, Gliederungen mit Volltext und Metadaten). Danach werden die
  Materialien den Punkten zugeordnet (Paket N3, E3). Die Antwort auf E6/E7 bestimmt, welche Quelle die
  Ordnung vorgibt.
- **E9 — Rolle „Gliederung und Material“ (`beides`)** zählt als Gliederung und als Material.
- **E10 — Lücken behalten.** In den Entwurfsregeln: dünne Punkte bleiben und werden als Lücke sichtbar,
  statt zusammengelegt zu werden (Gestaltungsregel „Lücken bleiben sichtbar“); „keine Einzelkinder“
  bleibt als Regel für die Form, ein Einzelkind wird nicht durch Weglassen gelöst.
- Nur Gliederung, nur Ordner, nur Material: **keine Zusatzfrage**.
- Später, eigene Pakete: „Was bringst du mit?“ als Mehrfachauswahl, Ort/Öffentlichkeit/Rechte/
  Befüllen/Nacharbeiten (hängt am Entscheid Schreiben in Sammlungen A/B), Vorbelegung im Upload-Widget
  nach Namen (Widget-Bündel hat 568 B frei), Strukturprofil als Block, „Ordnung der Ebenen“ als Frage.

## Umsetzung der Erweiterung: Form (vor dem Bau festgelegt, 21.11. abends)

Rahmen: höchstens 45 Schritte (heute 42), Labels höchstens 60 Zeichen (`Schnellantwort.label`) —
die Erklärungen des Plans stehen darum im Text der Frage, die Knöpfe sind kurz.

**Ablauf (Seed).**
- E2 entfällt: in `nach_upload` und `nach_lesen` kommen Ordner mit Unterordnern **vor** der
  Gliederung. Ordner führen immer zuerst zum Ordner-Entwurf und zum Prüfpunkt `ordner_pruefen` —
  die Person sieht ihre Ordner als Baum, bevor sie gefragt wird.
- Neu `ordner_frage` (Verzweigung nach `ordner_pruefen`): Gliederung in der Auswahl
  (`struktur.zahlen.strukturdokumente > 0`, wie E4; hier im Chat wie in WLO) → `ordnung_frage`
  (E6), sonst `ordner_weiter` (E7). Nur wenn beides vorliegt, kommt E6; ohne Ordner keine Frage.
- Neu `ordnung_frage` (E6, schreibt `ordnung`): „Beides zusammen nutzen (empfohlen)“, „Meine
  Ordnerstruktur übernehmen“, „Das Gliederungsdokument gibt die Struktur vor“ → je zu den Fragen.
- `ordner_weiter` wird E7 (schreibt weiter `ordnerweg`): „Meine Ordnerstruktur übernehmen
  (empfohlen)“ → `gliederung_wlo` (wie „So lassen“); „Ordner übernehmen, mit Materialien verbessern“
  → Fragen → `entwurf_ordner` (wie „verfeinern“: die geprüfte Vorlage wird vertieft, nichts
  umsortiert); „Neu aus den Materialien ordnen“ → `angaben_da` (Angaben dieser Auswahl, sonst die
  Dateinamen) → Fragen → `entwurf_inhalte`.
- `zum_entwurf` liest die Antworten am Label (wie `grundlage`): E7 „verbessern“ und E6 „Ordner“ →
  `entwurf_ordner`; E6 „beides“ → neuer KI-Schritt `entwurf_beides`; E6 „Dokument“ fällt auf die
  Inhaltsregel (Gliederung → `entwurf_dokument`, mit E3); E7 „neu“ auf „Material dieser Auswahl“.
- 42 + `ordner_frage` + `ordnung_frage` + `entwurf_beides` = 45 Schritte.

**Dienst (E8) — ein Parameter `ordnung` (`beides` | `ordner`) im Manifest von
`ui_strukturentwurf`, gesetzt nur über `agent.feste_argumente` der Schritte; die Quellen liest der
Server aus den Teilen derselben Auswahl, nie aus Argumenten.**
- `entwurf_beides`: `feste_argumente {aus_dokument: true, ordnung: beides}`. Ebene 1 bekommt neben
  Gliederung/Text des Dokuments den Umriss der Ordner (nur Namen, aus `struktur`) und eine Übersicht
  der Materialien (Titel, Beschreibung, Schlagworte aus `metadaten` derselben `block_id`, nie
  Volltexte); das Dokument gibt die Ordnung vor, Themen aus Ordnern und Materialien, die es nicht
  nennt, werden eigene Punkte. Danach die Zuordnung der Materialien (E3, `zum_dokument`).
- `entwurf_ordner`: `feste_argumente {ordnung: ordner}`. `dienst.aufruf` setzt feste Argumente mit
  `vorlage` bisher gar nicht (Review A, MAJOR 1: `aus_dokument` schlösse sich mit `vorlage` aus);
  `ordnung` allein schließt nichts aus und gilt darum auch mit `vorlage`. Mit einer Gliederung der
  Auswahl (nur E6 „Ordner“ führt mit Gliederung hierher) ergänzt ein Aufruf die Vorlage um Themen
  des Dokuments, die in keinem Punkt vorkommen (neue, leere Punkte — sichtbare Lücken, E10); dann
  vertieft er wie bisher. Ohne Gliederung (E7 „verbessern“) bleibt alles wie heute.
- `entwurf_inhalte` (E7 „neu“): trägt die Auswahl Unterordner, bekommt Ebene 1 ihren Umriss als
  Hinweis („Herkunft, keine Punkte“) — am Inhalt erkannt, ohne Parameter.
- Moderation: was neu an Ebene 1 geht (Ordner-Umriss, Material-Übersicht, die Gliederung beim
  Ergänzen), geht vorher durch `_ebene_eins_pruefen` — wie die Materialien bei `aus_inhalten`.
- Warum so: der Ablauf kann einen Wert nur statisch je Schritt festlegen; ein Parameter, den nur
  `feste_argumente` setzen, hält die Wahl beim Ablauf (die KI entwirft weiter nie frei:
  `aus_dokument` bleibt fest), und der Dienst hängt nicht an Labels des Seeds. Ein eigenes
  Schrittfeld wäre ein Schema-Wechsel (Studio); die Labels im Dienst zu lesen, koppelte Code an Text.
  Die Werkzeugbeschreibung nennt `ordnung` als „setzt der Ablauf“; setzt die KI es im freien Chat,
  kommen nur die eigenen Daten der Person dazu.
- Neue Logik in eigenen Dateien (`services/strukturentwurf_quellen.py`: Umriss, Übersicht,
  Ergänzen; `ui_module/dienst_quellen.py`: Lesen aus den Teilen, Moderation) — `dienst.py` hat ~300
  Zeilen.

**E9.** `zahlen.inhalte` zählt im Widget nur reines Material (`beides` steht bei
`strukturdokumente`, `upload-antwort.ts`). Der Teil `struktur` bekommt darum serverseitig
`material` (`upload_antwort.material_zahl`: `inhalt` und `beides`); `nach_upload` fragt zuerst
danach (alte Teile ohne das Feld: weiter `zahlen.inhalte`). Gliederung (`zahlen.strukturdokumente`,
`strukturdokument`) und `metadaten` zählen `beides` schon mit.

**E10.** Die `vorgaben` aller Entwurfsschritte: dünne Punkte bleiben als sichtbare Lücke, statt
zusammengelegt oder weggelassen zu werden; „kein Punkt mit nur einem Unterpunkt“ bleibt als Regel
der Form und wird nicht durch Weglassen gelöst.

## Umsetzung der Erweiterung (21.11. abends)

Wie in der Form oben gebaut. Ergänzend entschieden:
- Labels der Knöpfe gekürzt (höchstens 60 Zeichen): E6 „Beides zusammen nutzen (empfohlen)“,
  „Meine Ordnerstruktur übernehmen“, „Das Gliederungsdokument gibt die Struktur vor“; E7 „Meine
  Ordnerstruktur übernehmen (empfohlen)“, „Ordner übernehmen, mit Materialien verbessern“, „Neu aus
  den Materialien ordnen“; der volle Wortlaut des Plans steht im Fragetext.
- E6 wird nach dem Ordner-Prüfpunkt gefragt (die Person sieht ihre Ordner als Baum); E6 „Ordner“
  geht so mit der geprüften Vorlage in `entwurf_ordner`. Gefragt wird, wenn die Auswahl eine
  Gliederung trägt (`zahlen.strukturdokumente`, auch nur mit Namen) — dann versuchen „beides“ und
  „Dokument“ das Dokument und bieten ohne Text „hier im Chat lesen lassen“ an (wie E4).
- `entwurf_ordner` behält in den `vorgaben` „nur, was die Ordner tragen“; ergänzte Punkte aus dem
  Dokument bleiben ausdrücklich als Lücke.
- Kompatibilität: `dienst.py` übergibt `ergaenzen` nur, wenn es gesetzt ist, und
  `strukturentwurf_dokument` liest `zusatz` mit `getattr` — Attrappen der Bestandstests kennen das
  Feld nicht.
- Seed-Selbsttests bleiben 20; die neuen Fälle laufen in `tests/test_themenbaum_quellen_frage.py`.
- Offen, eigene Pakete (wie oben): „Was bringst du mit?“ als Mehrfachauswahl, Ort/Rechte/Befüllen,
  Vorbelegung im Upload-Widget, Strukturprofil, „Ordnung der Ebenen“.

## Review-Runde 1 der Erweiterung (21.11. nachts)

Befunde am Code gegengeprüft — alle zutreffend; Behebung in der Änderungsnotiz. Entscheide:
- **Befund 8 (Grenze):** `MAX_SCHRITTE` 60. Betroffen sind nur die Konstante, Docstrings, der
  Studio-Hinweis und Tests; die Selbsttests des Themenbaums brauchen 1,0 s von 5 s
  (`simulation.BUDGET_S`); Body-Limit 2 MiB (der Seed als YAML ~100 KB). Die Grenze der
  Selbsttests (20) bleibt.
- **Befund 1:** „mit meinen Ordnern“ führt über den Prüfpunkt `ordner_pruefen`, nicht direkt zu E7:
  die Prüfung `stumme_enden` sieht im Graphen sonst einen Weg zu `ende` ohne Ergebnis (E7
  „übernehmen“ → `gliederung_wlo` scheitert → `ende`). Der Prüfpunkt zeigt die Ordner wieder und
  ist das Ergebnis; die Marke `ohne_gliederung` (ein Teil der Wahl) lenkt `ordner_frage` danach zu
  E7. „hier im Chat lesen“ bekommt ein eigenes Feld für den ganzen Ordner (`ordner_chat`, nur der
  Ort Chat, Rollen-Vorgabe `auto`); danach entscheidet die Person E6 neu.
- **Befund 6:** der Ordnerpfad geht billig in den Einbettungstext (`ordnerpfade` aus dem Teil
  `struktur`, nur bei `zum_dokument`) — so macht der Text von E6 „Die Gliederung gibt die Struktur
  vor — die Ordner helfen beim Einsortieren“ keine leere Zusage. Der Weg `aus_inhalten` (N3) bleibt
  unverändert.
- **Befund 3/4:** Ergänzen ist ein Zusatz — ohne Text oder abgewiesen bleibt der Entwurf die
  Vorlage, mit einem Satz dazu; der Entwurf scheitert nicht mehr am Ergänzen.
- **Beobachtung `einstieg`:** zutreffend für einen wartenden Lauf desselben Ablaufs ohne Ablage
  (`frisch=False` in `zug._ziel_vorbereiten` behält den Vorgang); in einen neuen Vorgang gehen
  diese Antworten nicht über (`BEREITSTELLUNG`). Darum mit verworfen.

## Review-Runde 2 (22.11.): Strukturentscheid vor dem Bau

Befund: drei der vier MAJOR kommen daher, dass Regeln die Gliederung an `struktur.zahlen.
strukturdokumente` erkennen (zählt auch eine abgewählte oder nur mit Namen gesendete) statt am
Teil `strukturdokument` (gelesen, gehört zur Auswahl, verschwindet beim Verwerfen). Grund war ein
Artefakt der Simulation: sie schreibt beim Ablegen in WLO kein `strukturdokument`, der Betrieb
schon (`ablage/vorgang_teil.mit_folgeteil` → `sd.mit_ablage`).

Erwogen: ein Dienst `quellenlage`, der je Auswahl die Lage rechnet und als Teil schreibt. Verworfen
— er bräuchte ein neues Werkzeug samt Studio-Katalog und vier zusätzliche Schritte (nach jedem
Upload, nach dem Lesen, vor dem Entwurf, an den Auswegen), und die Antworten der Person blieben
trotzdem Labels. Kleiner und robuster: **ein Signal je Quelle, überall dasselbe**:

- **Gliederung gilt** = Teil `strukturdokument` (gelesen; abgewählt = verworfen). Nur „eine
  Gliederung kam nur mit Namen“ liest `zahlen.strukturdokumente` (Ausweg „hier lesen lassen“,
  die Frage E6 bei Ordnern).
- **Material gilt** = `metadaten` mit `block_id` dieser Auswahl.
- **Ordner** = `structure.struktur.kinder`.
- **Quellenwahl der Person** = die Antworten E6/E7 (Labels, wie `grundlage`) und Verwerfen;
  die Marke `ohne_gliederung` nur noch dort, wo eine Gliederung nur mit Namen sonst erneut E6
  auslöste.
- Die Simulation schreibt wie der Betrieb: eine Eingabe an einem Modul-Schritt darf `teile`
  mitbringen (was der Server dabei schreibt, etwa `ablage` und `strukturdokument` beim Ablegen) —
  so prüfen die Selbsttests des WLO-Wegs die echte Regel.
- **Fragen nur einmal:** ein Schritt `fragen_da` (liegt `umfang` vor → `zum_entwurf`, sonst
  `wofuer`) hinter jeder Rückkehr zu den Daten; „Andere Grundlage“ und der Einstieg verwerfen
  `umfang` mit.

## Review-Runde 2: Volltext-Regel des Nutzers (22.11.), Form vor dem Bau

Regel: **Inhalt, in WLO/edu-sharing verarbeitet** → nur Metadaten (Titel, Beschreibung,
Schlagworte von Kestra), nie der WLO-Volltext. **Inhalt, „hier im Chat“ (lokal) verarbeitet** →
der lokal gewandelte Volltext, dazu die Kurzangaben vom Upload. **Gliederung / beides** → Volltext
und die Metadaten der Datei, falls gebildet (auch in WLO: Volltext aus WLO, Metadaten von Kestra).

Stand am Code: WLO-Inhalte bekommen schon nur Metadaten (`metadaten._knapp`); Volltext liest nur
`strukturdokument` (Rollen Gliederung/beides; `aus_ablage`, `_hier_gelesen`); `beides` steht als
Material in `metadaten` (E9) und als Gliederung in `strukturdokument`. Es fehlen (a) die Metadaten
reiner Gliederungen (in WLO im Teil `metadaten` mit `rolle: struktur`, von `materialien` zu Recht
ausgelassen) und (b) der lokale Volltext von Inhalten.

Form:
- (a) Bei `aus_dokument` gehen die gebundenen Metadaten der Gliederungsdatei(en) als Zusatz
  `angaben` an Ebene 1 (Titel, Beschreibung, Schlagworte, moderiert wie die übrigen Zusätze, als
  Daten). Im Chat gelesene reine Gliederungen haben keine Kurzangaben im Teil (`metadaten_lokal`
  nimmt nur Material) — dort gilt „falls gebildet“: nichts.
- (b) **Quelle:** nur die Sitzungsdokumente, deren `upload_id` im Teil `metadaten` DIESER Auswahl
  (`block_id` wie `struktur`, `quelle: chatbot`) steht — ein neuer Lader `inhalt_texte` an der
  Umgebung des Dienstes (neben `dokument`), der nur diese Kennungen dieser Sitzung liest (nie andere
  Sitzungsdokumente, vgl. MAJOR 2). **Deckel:** zusammen höchstens `INHALTE_TEXT_ZEICHEN` (40 000,
  ein Teil von `GANZTEXT_ZEICHEN`), je Datei anteilig (höchstens 8 000); Dateien darüber bleiben
  bei ihren Kurzangaben, die Antwort nennt ihre Zahl. **Moderation** wie der ganze Text der
  Gliederung (`dienst_ganztext.in_frist`, in Stücken, mit Frist); ohne Urteil oder abgewiesen fällt
  der Text weg (Kurzangaben bleiben, mit Hinweis). **Wirkt** an Ebene 1 von `aus_inhalten` (E7
  „neu“, Dateien) und `beides`; beim Einsortieren und in der Vertiefung (die Ordner-Wege haben keine
  Ebene 1, je Punkt ein Aufruf) reichen die Kurzangaben. **Kosten:** ein Aufruf (Ebene 1) trägt die
  Texte, am Ende der Daten — Systemteil und Anfang der Daten bleiben gleich (Prompt-Cache).

## Umsetzung der Review-Runde 2 (22.11.)

Wie in den beiden Formen oben gebaut (Strukturentscheid, Volltext-Regel); Einzelheiten in der
Änderungsnotiz. Abweichungen: die Ordner-Wege (E6 „Ordner“, E7 „verbessern“) bekommen die lokalen
Texte nicht (keine Ebene 1; die Vertiefung läuft je Punkt — sie bleiben bei den Kurzangaben,
gedeckelt, MINOR 9). NIT 17 (Thema bei E7 „neu“) bleibt offen: nur über das Label zu erkennen.
50 Schritte.

## Review-Runde 3 (22.11.)

Befunde am Code gegengeprüft, alle zutreffend; Behebung in der Änderungsnotiz. Entscheide:
- **„Material liegt vor“** heißt überall der Zähler des Servers `struktur.material` (gebunden über
  die Auswahl), nicht `metadaten` — der WLO-Teil `metadaten` trägt auch reine Gliederungen.
- **Abweichung (MINOR 4):** beim Ergänzen der Ordner-Vorlage gehen die Angaben der Gliederung mit,
  ihr Volltext nicht — das Ergänzen nennt nur fehlende Themen und bleibt knapp (Übersicht, Anfang).
- **Beobachtung — gemeinsames Budget an Ebene 1:** lokale Materialtexte gehen auch im reinen
  Dokument-Weg ein. Größe: der ganze Text einer Gliederung bis 100 000 Zeichen
  (`GANZTEXT_ZEICHEN`), dazu Materialtexte bis 40 000 — ohne Deckel bis ~148 000 bei E6 „beides“
  (mit Umriss und Übersicht). Gemessen (Plan 2026-11-19, A7): Ebene 1 mit 95 000 Zeichen brauchte
  19 s bei 40 s Frist je Aufruf; linear geschätzt 120 000 ≈ 24 s, 148 000 ≈ 30 s — zu nah an der
  Frist. Darum ein gemeinsames Budget von 120 000 Zeichen (`EBENE1_ZEICHEN`): die Gliederung geht
  vor, die Materialtexte bekommen den Rest (höchstens 40 000). Bei kleiner Gliederung kommen alle
  40 000 hinzu; bei einer Gliederung über ~110 000 keine (dann gelten die Kurzangaben, mit Satz).
  Die Moderation der Materialtexte läuft in Stücken mit der Frist des Dienstes wie der ganze Text.
- **Durchtest B-1 (Entscheid):** an KI-Schritten mit Vorbelegung gilt das vom Server berechnete
  Thema, wenn die KI den Zweck der Person, einen Platzhalter oder nichts schickt — die Regel „die
  KI geht vor“ (TG-5) gilt nur noch für ein Sachthema. Der Zweck kommt aus den Antworten des Laufs
  (kein Label im Code).
- **Durchtest B-2 (Entscheid):** „hat der KI-Schritt etwas hervorgebracht“ heißt „hat sich sein
  Teil `ausgabe` seit dem Eintritt geändert“ (Abdruck im Lauf). Wer sich auf das alte Verhalten
  stützte: kein Werks-Ablauf — die übrigen KI-Schritte haben vorher keinen eigenen Teil `draft`
  (Thema, Dokument, Inhalte) bzw. vertiefen ihn (`entwurf_ordner`, dann ändert er sich).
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
