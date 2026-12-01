# Themenbaum: Thema ausdrücklich und kombinierbar (2026-12-01)

Rückmeldung: Im Ablauf „Themenbaum erstellen“ gab es keine ausdrückliche Frage nach dem Thema — ein
Thema entstand nur, wenn man es statt eines Knopfs tippte, und mit Unterlagen gar nicht. Ziel (mit
Blick auf den Klick-Prototyp v4-1): die vier Grundlagen Thema, Inhalte, Gliederungsdokument und
Ordnerstruktur und ihre Kombinationen. Plan: `docs/plans/2026-12-01-themenbaum-thema-und-kombination.md`.

## Was sich ändert

| Wo | Vorher | Jetzt |
|---|---|---|
| Frage `grundlage` | Dokument, Ordner, Dateien; Thema nur getippt | **„Ein Thema“** zuerst, dazu **„Mehreres davon“**; getippt bleibt es das Thema |
| neu: `thema` | — | „Zu welchem Thema soll der Themenbaum entstehen?“ → Teil `thema` |
| neu: `alles_laden` | — | ein Upload für Ordner, Gliederung und Dateien (`rolle_vorgabe: auto`) |
| neu: `thema_frage` | — | nach Unterlagen: Thema oder Schwerpunkt, sonst „Aus meinen Unterlagen ableiten“ |
| Vorbelegung (`services/ablauf/vorbelegung.py`) | getippte Grundlage → Dokumenttitel → Daten | **Teil `thema`** zuerst, dann wie bisher |
| neue Grundlage | verwarf die Antworten | verwirft auch `thema`; „Nochmal auswählen“ und „Ohne Dokument weiter“ behalten es |

Damit gilt für den Entwurf:

- **Thema allein:** wie bisher, jetzt auch per Knopf.
- **Thema plus Gliederung, Ordner oder Material:** neu. Das Thema gibt die Richtung, die Unterlagen
  bleiben die Grundlage.
- **Ordner plus Gliederung plus Material:** in einem Upload mischbar („Mehreres davon“).

54 Schritte statt 51.

## Nicht geändert

- Die Ausschlüsse des Generators: `aus_dokument` und `aus_inhalten` gemeinsam gehen nicht, das
  läuft weiter über `ordnung: beides`.
- Eine echte Mehrfachauswahl am Einstieg (Chips): nicht nötig mit „Mehreres davon“. Sie kommt, wenn
  weitere Quellen dazukommen (Moodle, Sammlungsbaum kopieren, Inhalte anderer Redaktionen).

## Deploy

- `import-config --werksabgleich`. Wer eine eigene Fassung von „Themenbaum erstellen“ hat: im Studio
  unter Sicherung → „Werk und eigene Fassung“ auf die Werksfassung stellen. Laufende Abläufe der alten
  Fassung setzen nicht fort.
- Kein neues Image-Merkmal außer der Vorbelegung; keine Migration.

## Tests

- **Seed:** 20 Selbsttests. 14 Upload-Wege antworten jetzt an `thema_frage`, einer davon mit
  getipptem Thema (Lehrplan plus Thema).
- **Neu:** `tests/test_themenbaum_thema.py` mit diesen Fällen:
  - Knopf „Ein Thema“ und „Doch etwas mitbringen“,
  - Thema nach Unterlagen: getippt und abgeleitet,
  - „Mehreres davon“ mit Gliederung und Material,
  - Vorbelegung,
  - welche Wahlen das Thema verwerfen.
- **Nachgezogen** (die Wege laufen jetzt über `thema_frage`):
  - `test_p4_themenbaum_erschliessen`
  - `test_paket_u6_themenbaum`
  - `test_themenbaum_alle_angaben`
  - `test_themenbaum_durchtest_r3`
  - `test_themenbaum_quellen_frage`
  - `test_themenbaum_review2`
  - `test_tg6_nachpruefung` (Freitext-Schritte)

## Review

Erstes Review: 3 MAJOR, 2 MINOR, 3 NIT. Alle behoben, NIT 7 bewusst später.

- **MAJOR 1:** Absagen an der Themenfrage wurden zum Thema („Nein danke“).
  - Mehr ganze Absagen als Synonyme von „Aus meinen Unterlagen ableiten“.
  - Die Vorbelegung verwirft zusätzlich ein Thema, das nur aus Absagewörtern besteht (`_nur_absage`).
- **MAJOR 2:** „Mehreres davon“ schnappte Themen weg („Mehrere Sprachen lernen“, „Zusammen leben“). Es
  bleiben nur eindeutige Wendungen (`mehreres`, `mehreres davon`, `alles zusammen`, `several of these`).
- **MAJOR 3:** Auf dem Material-Weg sagte der Hinweis der KI, das Thema selbst zu bestimmen. Jetzt
  sagt er „thema ist vorbelegt, wenn die Person eins nannte“.
- **MINOR 4:** „Ja, verwenden“ verwirft ein Thema aus einem früheren Lauf im selben Vorgang.
- **MINOR 5:** Tests für den Vorrang vor dem Ordnernamen, für Absagen und für Synonym-Fehltreffer.
- **NIT 6:** „Doch etwas mitbringen“ trifft auch „mitbringen“ und „zurück“; der Hinweis am Thema-Entwurf
  nennt den Rückfall „sonst aus dem Gespräch“.
- **NIT 8:** Upload-Tabelle im Handbuch vollständig (`ordner_chat`).
- **Offen (NIT 7):** Ein Satz mit mehreren Quellen („Ordner und Lehrplan“) zeigt weiter den Hinweis,
  statt auf „Mehreres davon“ zu lenken. Das braucht eine Änderung an der Engine.
- **Offen, vorbestehend:** Ein alter `umfang` im selben Vorgang überspringt nach „Ja, verwenden“ die
  Fragen.

Zweites Review: 1 MAJOR, 5 MINOR, 3 NIT. Alle behoben.

- **MAJOR 1:** Weitere Absagen wurden zum Thema („Mir egal“, „Nein, weiter“, „passt so“, „nö“).
  - `vorbelegung.nur_absage` zerlegt jetzt wie der Treiber (Wörter per `\w+`), mit erweitertem Wortschatz.
  - Die häufigen ganzen Absagen sind Synonyme von „ableiten“.
- **MINOR 2:** Ein getipptes „Thema“ oder „Ich habe ein Thema“ an der Grundlage ist kein Thema.
- **MINOR 3:** Eine Absage an der Frage „Zu welchem Thema …?“ führt zurück zur Grundlage. Der Hinweis
  am Thema-Entwurf sagt „thema steht in [VORBELEGT], sonst frag die Person“.
- **MINOR 4:** Die Vorgaben des Generators auf dem Material-Weg: „Nennt der Auftrag ein Thema der
  Person, gilt es für Titel und Richtung.“
- **MINOR 5:** „Ohne Dokument weiter“ behält das genannte Thema.
- **MINOR 6:** Tests für echte Themen, für Absagen, für die Zusammenführung mit dem Argument der KI
  (`vorbelegt`) und für die Vorgaben.
- **NIT 7:** Doku-Wortlaut zu `thema_frage` (vor Zweck, Stufe und Umfang, nur ohne Thema und Umfang).
- **NIT 8:** „alles zusammen“ als Synonym gestrichen.
- **NIT 9:** `[ABLAUFDATEN]` zeigt keine verworfene Absage.

## Nebenbei: Audit-Gate (tar)

Das npm-Audit-Gate meldete GHSA-25mm-r35j-6hgm (high) in `tar` 7.5.22. Betroffen ist jede 7er-Version,
behoben erst in 8.x. `tar` hängt nur am Lizenz-Prüfer (`license-checker-rseidelsohn` → `pacote`,
`node-gyp`), ist also ein reines Entwicklungswerkzeug. Override auf `tar` 8.0.4
(`frontend/package.json`). `npm run licenses` läuft damit weiter, das Gate ist grün. `tar` 8 braucht
Node 22; CI und Docker nutzen Node 22.
