# Ablauf „Themenbaum erstellen“ – Ist-Stand (maschinenlesbar)

Erzeugt aus `backend/seeds/06-ablaeufe/themenbaum.yaml` (Werksfassung, Stand Plan 2026-12-01 „Thema ausdrücklich und kombinierbar“)
mit `ablauf_mermaid.py`. 54 Schritte. Die Engine führt Schritte in Listenreihenfolge aus, außer ein
Schritt nennt `weiter`, `bei_fehler` oder das Ziel einer Antwort. In einer Verzweigung gilt die **erste**
passende Regel (Nummer an der Kante), `sonst` zuletzt.

## Kurzbeschreibung

Ein geführter Weg zum Themenbaum: zuerst die Grundlage (ein Thema, ein Dokument wie ein Lehrplan, eigene Ordner oder Dateien, auch mehreres zusammen und mit einem Thema), dann kurze Fragen und ein bearbeitbarer Entwurf im Chat. Bereitgestellte Ordner, Dateien und Dokumente übernimmt er.

**Phasen:**
1. **Einstieg:** schon bereitgestellte Dateien/Ordner übernehmen (`bereit`) oder neu beginnen; Ausstieg „frei im Chat“ jederzeit.
2. **Grundlage wählen** (`grundlage`): „Ein Thema“ (eigene Frage `thema`), Dokument mit Gliederung, eigene Ordner,
   eigene Dateien oder „Mehreres davon“ (ein Upload für alles, `alles_laden`); getippt ist es gleich das Thema.
3. **Daten laden:** Modul `ui_upload` (Rolle je Datei: Gliederung / Material / beides; Ort: hier im Chat oder in WLO).
   - In WLO: Ablage über den WLO-MCP; optional Kestra-Flow `node-metadata-write` (Zustimmung = Upload-Klick,
     Eingabe gesperrt, Aufteilen in Aufträge zu höchstens 50 Dateien); danach `metadaten_lesen`.
   - Hier im Chat: Umwandlung, Texterkennung, Kurzangaben im Chatbot (`inhalte_aus_dateien`).
   - Ordner: `strukturentwurf_aus_ordnern` → Entwurf aus der Ordnerstruktur, Prüfung im Modul `ui_strukturentwurf`.
4. **Rückfragen:** vor Zweck, Stufe und Umfang `thema_frage` (Thema oder Schwerpunkt, sonst aus den Unterlagen
   ableiten — so ist ein Thema mit jeder Grundlage kombinierbar; nur ohne Thema und Umfang); Ordner + Gliederung → `ordnung_frage` (beides / Ordner / Gliederung); nur Ordner + Material →
   `ordner_weiter` (übernehmen / verbessern / neu); viele oder wenige Materialien → Soll oder Ist; dann Zweck,
   Stufe, Umfang, Hinweise (je Wahl oder Freitext).
5. **Entwurf** (`zum_entwurf` wählt einen von fünf KI-Schritten): Thema, Dokument (`aus_dokument`), Inhalte
   (`aus_inhalten`), Ordner (`vorlage`, `ordnung=ordner`), Dokument + Ordner (`ordnung=beides`). Jeder ruft das
   Modul `ui_strukturentwurf` einmal; Ergebnis ist der Teil `draft` (Baum v2, `wlo.themenbaum@2`; seit TV-6 kein `wlo.sammlungsstruktur@1` mehr).
   Scheitert der Entwurf: Auswege `ohne_entwurf`, `dokument_fehlt` → `ohne_dokumenttext*`.
6. **Abschluss:** Hat dieser Lauf reine Gliederungsdateien frisch in WLO abgelegt, fragt `gliederung_frage`:
   behalten oder löschen (Löschen nur nach Freigabe der Person). Sonst liefert `gliederung_wlo` nichts, und der
   Fehlerweg führt direkt zu `ende`. Sammlungen werden in diesem Ablauf **nicht** angelegt.

**Datenteile** (Vorgang des Laufs, Name → Inhalt): `bereit` (schon Bereitgestelltes), `grundlage`, `thema`
(ausdrücklich genanntes Thema, geht in der Vorbelegung vor), `vorhaben`,
`structure` (Ordnerbaum), `struktur` (Auswahl mit Zahlen, `block_id`, `material`), `strukturdokument`
(Gliederungstext), `ablage` (abgelegte Dateien mit `node_id`, `stand`, `erschliessen`), `metadatenlauf`
(Kestra-Bericht), `metadaten` (Angaben je Material), `ordnung`, `ordnerweg`, `ohne_gliederung`, `soll_ist`,
`zweck`, `stufe`, `umfang`, `hinweise`, `draft` (Entwurf), `gliederung_wlo`, `gliederung_geloescht`,
`gliederung_bericht`.

**Legende Formen:** Frage/Nachricht = abgerundet · Modul = Doppelrahmen · Werkzeug (ohne LLM, oder WLO-Werkzeug) =
Rechteck · Kestra-Auftrag = Parallelogramm · Verzweigung = Raute · KI-Schritt = Sechseck · Ende = Stadion.
Gestrichelt: Fehlerweg oder `sonst`.

## Ablauf (Mermaid)

```mermaid
flowchart TD
  bereit["bereit<br/>Werkzeug bereitgestellt"]:::werkzeug
  vorhanden{"vorhanden<br/>Verzweigung"}:::verzweigung
  einstieg("einstieg<br/>Frage: Gern baue ich mit dir einen Themenbaum. I…"):::nachricht
  einstieg_mit("einstieg_mit<br/>Frage: Gern baue ich mit dir einen Themenbaum. D…"):::nachricht
  grundlage("grundlage<br/>Frage: Worauf soll dein Themenbaum aufbauen? Wäh…"):::nachricht
  thema("thema<br/>Frage: Zu welchem Thema soll der Themenbaum ents…"):::nachricht
  daten{"daten<br/>Verzweigung"}:::verzweigung
  dokument_laden[["dokument_laden<br/>Modul ui_upload · Rolle gliederung"]]:::modul
  ordner_laden[["ordner_laden<br/>Modul ui_upload · Rolle material"]]:::modul
  aus_ordnern["aus_ordnern<br/>Werkzeug strukturentwurf_aus_ordnern"]:::werkzeug
  ordner_pruefen[["ordner_pruefen<br/>Modul ui_strukturentwurf"]]:::modul
  ordner_frage{"ordner_frage<br/>Verzweigung"}:::verzweigung
  ordnung_frage("ordnung_frage<br/>Frage: Du hast Ordner und eine Gliederung bereit…"):::nachricht
  ordner_weiter("ordner_weiter<br/>Frage: Woraus soll die Struktur entstehen? „Mein…"):::nachricht
  dateien_laden[["dateien_laden<br/>Modul ui_upload · Rolle material"]]:::modul
  alles_laden[["alles_laden<br/>Modul ui_upload · Rolle auto"]]:::modul
  nach_upload{"nach_upload<br/>Verzweigung"}:::verzweigung
  aus_dateien["aus_dateien<br/>Werkzeug inhalte_aus_dateien"]:::werkzeug
  dateien_fehlt{"dateien_fehlt<br/>Verzweigung"}:::verzweigung
  erschliessen_weg{"erschliessen_weg<br/>Verzweigung"}:::verzweigung
  metadaten[/"metadaten<br/>Kestra node-metadata-write"/]:::auftrag
  lesen["lesen<br/>Werkzeug metadaten_lesen"]:::werkzeug
  nach_lesen{"nach_lesen<br/>Verzweigung"}:::verzweigung
  angaben_da{"angaben_da<br/>Verzweigung"}:::verzweigung
  fragen_da{"fragen_da<br/>Verzweigung"}:::verzweigung
  thema_frage("thema_frage<br/>Frage: Gibt es ein Thema oder einen Schwerpunkt …"):::nachricht
  wofuer("wofuer<br/>Frage: Wofür ist der Baum? Wähle aus oder schrei…"):::nachricht
  stufe("stufe<br/>Frage: Für wen ist er – welche Stufe? Wähle aus …"):::nachricht
  umfang("umfang<br/>Frage: Wie fein soll er werden?"):::nachricht
  hinweise("hinweise<br/>Frage: Muss etwas unbedingt vorkommen oder wegfa…"):::nachricht
  zum_entwurf{"zum_entwurf<br/>Verzweigung"}:::verzweigung
  inhalte_menge{"inhalte_menge<br/>Verzweigung"}:::verzweigung
  soll_ist("soll_ist<br/>Frage: Soll der Baum alles zeigen, was zum Stoff…"):::nachricht
  soll_wenig("soll_wenig<br/>Frage: Mit so wenigen Dateien wird der Baum sehr…"):::nachricht
  entwurf_thema{{"entwurf_thema<br/>KI-Schritt Entwurf (Thema)"}}:::agent
  entwurf_dokument{{"entwurf_dokument<br/>KI-Schritt Entwurf (aus_dokument=True)"}}:::agent
  entwurf_inhalte{{"entwurf_inhalte<br/>KI-Schritt Entwurf (aus_inhalten=True)"}}:::agent
  entwurf_ordner{{"entwurf_ordner<br/>KI-Schritt Entwurf (vorlage=True, ordnung=ordner)"}}:::agent
  entwurf_beides{{"entwurf_beides<br/>KI-Schritt Entwurf (aus_dokument=True, ordnung=beides)"}}:::agent
  gliederung_wlo["gliederung_wlo<br/>Werkzeug gliederung_in_wlo"]:::werkzeug
  gliederung_frage("gliederung_frage<br/>Frage: Behalten oder aus WLO löschen? Gelöschtes…"):::nachricht
  gliederung_loeschen["gliederung_loeschen<br/>Werkzeug wlo_delete_own_content"]:::werkzeug
  gliederung_bericht["gliederung_bericht<br/>Werkzeug gliederung_bericht"]:::werkzeug
  ende(["ende<br/>Ende"]):::ende
  frei(["frei<br/>Ende (Ausstieg frei)"]):::ende
  ohne_entwurf("ohne_entwurf<br/>Frage: Diesmal ist kein Entwurf entstanden. Soll…"):::nachricht
  ohne_dokumenttext("ohne_dokumenttext<br/>Frage: Aus deinem Dokument ließ sich kein Entwur…"):::nachricht
  dokument_fehlt{"dokument_fehlt<br/>Verzweigung"}:::verzweigung
  ohne_dokumenttext_ordner("ohne_dokumenttext_ordner<br/>Frage: Aus deiner Gliederung ließ sich kein Entw…"):::nachricht
  ohne_dokumenttext_material("ohne_dokumenttext_material<br/>Frage: Aus deiner Gliederung ließ sich kein Entw…"):::nachricht
  ordner_chat[["ordner_chat<br/>Modul ui_upload · Rolle auto"]]:::modul
  dokument_chat[["dokument_chat<br/>Modul ui_upload · Rolle gliederung"]]:::modul
  ohne_daten("ohne_daten<br/>Frage: Damit komme ich noch nicht weiter: Es feh…"):::nachricht
  ohne_metadaten("ohne_metadaten<br/>Frage: Wie soll es ohne die Angaben aus WLO weit…"):::nachricht
  bereit --> vorhanden
  bereit -.->|"Fehler"| einstieg
  vorhanden -->|"1: bereit.art vorhanden"| einstieg_mit
  vorhanden -.->|"2: sonst"| einstieg
  einstieg -->|"Ja, neue Struktur mit Unterstützung"| grundlage
  einstieg -->|"Ohne Führung, frei im Chat"| frei
  einstieg_mit -->|"Ja, verwenden"| daten
  einstieg_mit -->|"Anderes wählen"| grundlage
  einstieg_mit -->|"Ohne Führung, frei im Chat"| frei
  grundlage -->|"Ein Thema"| thema
  grundlage -->|"Ein Dokument mit Gliederung, etwa ein L…"| dokument_laden
  grundlage -->|"Meine Ordner"| ordner_laden
  grundlage -->|"Meine Dateien"| dateien_laden
  grundlage -->|"Mehreres davon"| alles_laden
  grundlage -->|"Freitext"| wofuer
  thema -->|"Doch etwas mitbringen"| grundlage
  thema -->|"Freitext"| wofuer
  daten -->|"1: grundlage = Ein Dokument mit Gliederung, …"| dokument_laden
  daten -->|"2: grundlage = Meine Ordner"| ordner_laden
  daten -->|"3: grundlage = Meine Dateien"| dateien_laden
  daten -->|"4: grundlage = Mehreres davon"| alles_laden
  daten -->|"5: grundlage vorhanden"| wofuer
  daten -->|"6: structure.struktur.kinder vorhanden"| aus_ordnern
  daten -->|"7: bereit.art = dokument"| fragen_da
  daten -->|"8: bereit.art = ordner"| ordner_laden
  daten -->|"9: bereit.art = dateien"| nach_upload
  daten -.->|"10: sonst"| wofuer
  dokument_laden --> nach_upload
  ordner_laden --> nach_upload
  aus_ordnern --> ordner_pruefen
  aus_ordnern -.->|"Fehler"| ohne_daten
  ordner_pruefen --> ordner_frage
  ordner_frage -->|"1: ohne_gliederung enthält Ohne Gliederung weit…"| ordner_weiter
  ordner_frage -->|"2: Teil strukturdokument da"| ordnung_frage
  ordner_frage -->|"3: struktur.zahlen.strukturdokumente > 0"| ordnung_frage
  ordner_frage -.->|"4: sonst"| ordner_weiter
  ordnung_frage -->|"Beides zusammen nutzen (empfohlen)"| fragen_da
  ordnung_frage -->|"Meine Ordnerstruktur übernehmen"| fragen_da
  ordnung_frage -->|"Die Gliederung gibt die Struktur vor"| fragen_da
  ordner_weiter -->|"Meine Ordnerstruktur übernehmen (empfoh…"| gliederung_wlo
  ordner_weiter -->|"Ordner übernehmen, mit Materialien verb…"| angaben_da
  ordner_weiter -->|"Neu aus den Materialien ordnen"| angaben_da
  dateien_laden --> nach_upload
  alles_laden --> nach_upload
  nach_upload -->|"1: ablage.abgelegt_block = {teil.struktur.block…"| erschliessen_weg
  nach_upload -->|"2: structure.struktur.kinder vorhanden"| aus_ordnern
  nach_upload -->|"3: Teil strukturdokument da"| fragen_da
  nach_upload -->|"4: metadaten.block_id = {teil.struktur.block_id}"| fragen_da
  nach_upload -->|"5: struktur.material > 0"| aus_dateien
  nach_upload -->|"6: struktur.zahlen.inhalte > 0"| aus_dateien
  nach_upload -->|"7: Teil document da"| fragen_da
  nach_upload -->|"8: struktur.zahlen.strukturdokumente > 0"| ohne_dokumenttext
  nach_upload -.->|"9: sonst"| ohne_daten
  aus_dateien --> fragen_da
  aus_dateien -.->|"Fehler"| dateien_fehlt
  dateien_fehlt -->|"1: Teil strukturdokument da"| fragen_da
  dateien_fehlt -.->|"2: sonst"| ohne_daten
  erschliessen_weg -->|"1: ablage.erschliessen = ja"| metadaten
  erschliessen_weg -.->|"2: sonst"| lesen
  metadaten --> lesen
  metadaten -.->|"Fehler"| ohne_metadaten
  lesen --> nach_lesen
  lesen -.->|"Fehler"| ohne_metadaten
  nach_lesen -->|"1: structure.struktur.kinder vorhanden"| aus_ordnern
  nach_lesen -->|"2: struktur.material > 0"| angaben_da
  nach_lesen -->|"3: struktur.zahlen.inhalte > 0"| angaben_da
  nach_lesen -->|"4: Teil strukturdokument da"| fragen_da
  nach_lesen -->|"5: grundlage = Ein Dokument mit Gliederung, …"| fragen_da
  nach_lesen -.->|"6: sonst"| angaben_da
  angaben_da -->|"1: metadaten.block_id = {teil.struktur.block_id}"| fragen_da
  angaben_da -.->|"2: sonst"| aus_dateien
  fragen_da -->|"1: umfang vorhanden"| zum_entwurf
  fragen_da -->|"2: Teil thema da"| wofuer
  fragen_da -.->|"3: sonst"| thema_frage
  thema_frage -->|"Aus meinen Unterlagen ableiten"| wofuer
  thema_frage -->|"Freitext"| wofuer
  wofuer -->|"Unterricht planen"| stufe
  wofuer -->|"Material finden"| stufe
  wofuer -->|"Teilen oder Redaktion"| stufe
  wofuer -->|"Überblick für eine Webseite"| stufe
  wofuer -->|"Freitext"| stufe
  stufe -->|"Elementarbereich"| umfang
  stufe -->|"Grundschule"| umfang
  stufe -->|"Sekundarstufe I"| umfang
  stufe -->|"Sekundarstufe II"| umfang
  stufe -->|"Berufliche Bildung"| umfang
  stufe -->|"Hochschule"| umfang
  stufe -->|"Erwachsenenbildung"| umfang
  stufe -->|"Fortbildung"| umfang
  stufe -->|"Für alle"| umfang
  stufe -->|"Freitext"| umfang
  umfang -->|"Kompakt (1 Ebene, etwa 6 Punkte)"| hinweise
  umfang -->|"Mittel (2 Ebenen, etwa 10 oben)"| hinweise
  umfang -->|"Ausführlich (3 Ebenen, etwa 12 oben)"| hinweise
  umfang -->|"Sehr ausführlich (4 Ebenen, etwa 6 oben)"| hinweise
  umfang -->|"Freitext"| hinweise
  hinweise -->|"Nein, weiter"| zum_entwurf
  hinweise -->|"Freitext"| zum_entwurf
  zum_entwurf -->|"1: ordnerweg = Ordner übernehmen, mit Materi…"| entwurf_ordner
  zum_entwurf -->|"2: ordnung = Meine Ordnerstruktur übernehm…"| entwurf_ordner
  zum_entwurf -->|"3: ordnung = Beides zusammen nutzen (empfo…"| entwurf_beides
  zum_entwurf -->|"4: Teil strukturdokument da"| entwurf_dokument
  zum_entwurf -->|"5: Teil soll_ist da"| entwurf_inhalte
  zum_entwurf -->|"6: ohne_gliederung enthält Ohne Gliederung weit…"| inhalte_menge
  zum_entwurf -->|"7: struktur.zahlen.strukturdokumente > 0"| entwurf_dokument
  zum_entwurf -->|"8: metadaten.block_id = {teil.struktur.block_id}"| inhalte_menge
  zum_entwurf -->|"9: grundlage = Ein Dokument mit Gliederung, …"| entwurf_dokument
  zum_entwurf -->|"10: grundlage = Meine Dateien"| inhalte_menge
  zum_entwurf -->|"11: grundlage = Meine Ordner"| inhalte_menge
  zum_entwurf -->|"12: grundlage = Mehreres davon"| inhalte_menge
  zum_entwurf -->|"13: grundlage vorhanden"| entwurf_thema
  zum_entwurf -->|"14: bereit.art = dokument"| entwurf_dokument
  zum_entwurf -.->|"15: sonst"| entwurf_thema
  inhalte_menge -->|"1: struktur.material > 4"| soll_ist
  inhalte_menge -->|"2: struktur.material > 0"| soll_wenig
  inhalte_menge -->|"3: struktur.material vorhanden"| entwurf_thema
  inhalte_menge -->|"4: metadaten.inhalte.4 vorhanden"| soll_ist
  inhalte_menge -->|"5: Teil metadaten da"| soll_wenig
  inhalte_menge -.->|"6: sonst"| entwurf_thema
  soll_ist -->|"Alles, was zum Stoff gehört"| entwurf_inhalte
  soll_ist -->|"Nur, was meine Dateien abdecken"| entwurf_inhalte
  soll_wenig -->|"Nach Stoff (Soll)"| entwurf_inhalte
  soll_wenig -->|"Trotzdem nur meine Dateien"| entwurf_inhalte
  entwurf_thema --> gliederung_wlo
  entwurf_thema -.->|"Fehler"| ohne_entwurf
  entwurf_dokument --> gliederung_wlo
  entwurf_dokument -.->|"Fehler"| dokument_fehlt
  entwurf_inhalte --> gliederung_wlo
  entwurf_inhalte -.->|"Fehler"| ohne_entwurf
  entwurf_ordner --> gliederung_wlo
  entwurf_ordner -.->|"Fehler"| ohne_entwurf
  entwurf_beides --> gliederung_wlo
  entwurf_beides -.->|"Fehler"| dokument_fehlt
  gliederung_wlo --> gliederung_frage
  gliederung_wlo -.->|"Fehler"| ende
  gliederung_frage -->|"In WLO behalten"| ende
  gliederung_frage -->|"Aus WLO löschen (nicht rückgängig)"| gliederung_loeschen
  gliederung_loeschen --> gliederung_bericht
  gliederung_loeschen -.->|"Fehler"| ende
  gliederung_bericht --> ende
  gliederung_bericht -.->|"Fehler"| ende
  ohne_entwurf -->|"Nochmal versuchen"| zum_entwurf
  ohne_entwurf -->|"Andere Grundlage"| grundlage
  ohne_entwurf -->|"Frei weiter"| frei
  ohne_dokumenttext -->|"Dokument hier im Chat lesen lassen"| dokument_chat
  ohne_dokumenttext -->|"Ohne Dokument weiter"| grundlage
  ohne_dokumenttext -->|"Frei weiter"| frei
  ohne_dokumenttext -->|"Nochmal, falls es eben ausgelastet war"| zum_entwurf
  dokument_fehlt -->|"1: structure.struktur.kinder vorhanden"| ohne_dokumenttext_ordner
  dokument_fehlt -->|"2: struktur.material > 0"| ohne_dokumenttext_material
  dokument_fehlt -->|"3: struktur.zahlen.inhalte > 0"| ohne_dokumenttext_material
  dokument_fehlt -.->|"4: sonst"| ohne_dokumenttext
  ohne_dokumenttext_ordner -->|"Ohne Gliederung weiter, mit meinen Ordn…"| ordner_pruefen
  ohne_dokumenttext_ordner -->|"Ordner samt Gliederung hier im Chat les…"| ordner_chat
  ohne_dokumenttext_ordner -->|"Andere Grundlage"| grundlage
  ohne_dokumenttext_ordner -->|"Frei weiter"| frei
  ohne_dokumenttext_ordner -->|"Nochmal, falls es eben ausgelastet war"| zum_entwurf
  ohne_dokumenttext_material -->|"Ohne Gliederung weiter, mit meinen Mate…"| zum_entwurf
  ohne_dokumenttext_material -->|"Alles hier im Chat lesen lassen"| ordner_chat
  ohne_dokumenttext_material -->|"Andere Grundlage"| grundlage
  ohne_dokumenttext_material -->|"Frei weiter"| frei
  ohne_dokumenttext_material -->|"Nochmal, falls es eben ausgelastet war"| zum_entwurf
  ordner_chat --> nach_upload
  dokument_chat --> nach_upload
  ohne_daten -->|"Nochmal auswählen"| daten
  ohne_daten -->|"Andere Grundlage"| grundlage
  ohne_daten -->|"Frei weiter"| frei
  ohne_metadaten -->|"Von WLO erschließen lassen (dieselben D…"| metadaten
  ohne_metadaten -->|"Angaben aus WLO lesen"| lesen
  ohne_metadaten -->|"Ohne Angaben aus WLO weiter"| nach_lesen
  ohne_metadaten -->|"Frei weiter"| frei
  classDef nachricht fill:#fff6a6,stroke:#c9b34a
  classDef modul fill:#cfe0fb,stroke:#6f9be0
  classDef werkzeug fill:#e7e7e7,stroke:#888
  classDef auftrag fill:#c8dbfb,stroke:#3d6fc4,stroke-width:2px
  classDef verzweigung fill:#ffffff,stroke:#888
  classDef agent fill:#d9cdfa,stroke:#8b72e0
  classDef ende fill:#cdf29a,stroke:#7fb33f
```

## Schritte

| # | Schritt | Typ | Was | liest Teile | schreibt Teil | Text an die Person (gekürzt) |
|---|---|---|---|---|---|---|
| 1 | `bereit` | werkzeug | Werkzeug bereitgestellt |  | bereit |  |
| 2 | `vorhanden` | verzweigung | Verzweigung | bereit |  |  |
| 3 | `einstieg` | nachricht | Frage: Gern baue ich mit dir einen Themenbaum. I… |  | vorhaben | Gern baue ich mit dir einen Themenbaum. Ich frage nach der Grundlage und kurz nach Zweck und Umfang, dann ent… |
| 4 | `einstieg_mit` | nachricht | Frage: Gern baue ich mit dir einen Themenbaum. D… | bereit | vorhaben | Gern baue ich mit dir einen Themenbaum. Du hast schon {teil.bereit.name} bereitgestellt. Soll ich das verwend… |
| 5 | `grundlage` | nachricht | Frage: Worauf soll dein Themenbaum aufbauen? Wäh… |  | grundlage | Worauf soll dein Themenbaum aufbauen? Wähle, was du mitbringst – „Mehreres davon“, wenn du Ordner, ein Dokume… |
| 6 | `thema` | nachricht | Frage: Zu welchem Thema soll der Themenbaum ents… |  | thema | Zu welchem Thema soll der Themenbaum entstehen? Schreib es in ein paar Worten, etwa „Optik in Klasse 8“ oder … |
| 7 | `daten` | verzweigung | Verzweigung | bereit, grundlage, structure |  |  |
| 8 | `dokument_laden` | modul | Modul ui_upload · Rolle gliederung |  |  | Wähle das Dokument (etwa einen Lehrplan, auch mehrere) und was damit passieren soll: „Lesen und erschließen“ … |
| 9 | `ordner_laden` | modul | Modul ui_upload · Rolle material |  |  | Wähle den Ordner mit deinen Unterlagen und was damit passieren soll: „Lesen und erschließen“ (nur angemeldet)… |
| 10 | `aus_ordnern` | werkzeug | Werkzeug strukturentwurf_aus_ordnern | structure | draft |  |
| 11 | `ordner_pruefen` | modul | Modul ui_strukturentwurf | draft |  | So sehen deine Ordner als Themenbaum aus; je Punkt sind die Dateien seines Ordners gemerkt. Ordner sind dein … |
| 12 | `ordner_frage` | verzweigung | Verzweigung | ohne_gliederung, struktur, strukturdokument |  |  |
| 13 | `ordnung_frage` | nachricht | Frage: Du hast Ordner und eine Gliederung bereit… |  | ordnung | Du hast Ordner und eine Gliederung bereitgestellt. Woraus soll die Struktur deines Themenbaums entstehen? „Be… |
| 14 | `ordner_weiter` | nachricht | Frage: Woraus soll die Struktur entstehen? „Mein… |  | ordnerweg | Woraus soll die Struktur entstehen? „Meine Ordnerstruktur übernehmen“: jede Datei bleibt in ihrem Ordner. „Or… |
| 15 | `dateien_laden` | modul | Modul ui_upload · Rolle material |  |  | Wähle deine Dateien oder einen Ordner und was damit passieren soll: „Lesen und erschließen“ (nur angemeldet) … |
| 16 | `alles_laden` | modul | Modul ui_upload · Rolle auto |  |  | Wähle alles, was du mitbringst – Ordner, ein Dokument mit Gliederung (etwa einen Lehrplan) und Dateien, auch … |
| 17 | `nach_upload` | verzweigung | Verzweigung | ablage, document, metadaten, structure, struktur, strukturdokument |  |  |
| 18 | `aus_dateien` | werkzeug | Werkzeug inhalte_aus_dateien | struktur | metadaten |  |
| 19 | `dateien_fehlt` | verzweigung | Verzweigung | strukturdokument |  |  |
| 20 | `erschliessen_weg` | verzweigung | Verzweigung | ablage |  |  |
| 21 | `metadaten` | auftrag | Kestra node-metadata-write | ablage (inhalte[{'stand': 'stored'}].node_id) | metadatenlauf | Die abgelegten Dateien werden erschlossen – das dauert ein paar Minuten. Du kannst warten oder später unter … |
| 22 | `lesen` | werkzeug | Werkzeug metadaten_lesen | ablage | metadaten |  |
| 23 | `nach_lesen` | verzweigung | Verzweigung | grundlage, structure, struktur, strukturdokument |  |  |
| 24 | `angaben_da` | verzweigung | Verzweigung | metadaten, struktur |  |  |
| 25 | `fragen_da` | verzweigung | Verzweigung | thema, umfang |  |  |
| 26 | `thema_frage` | nachricht | Frage: Gibt es ein Thema oder einen Schwerpunkt … |  | thema | Gibt es ein Thema oder einen Schwerpunkt für den Themenbaum? Schreib es mir, etwa „Optik in Klasse 8“ – sonst… |
| 27 | `wofuer` | nachricht | Frage: Wofür ist der Baum? Wähle aus oder schrei… |  | zweck | Wofür ist der Baum? Wähle aus oder schreib es in eigenen Worten. |
| 28 | `stufe` | nachricht | Frage: Für wen ist er – welche Stufe? Wähle aus … |  | stufe | Für wen ist er – welche Stufe? Wähle aus oder schreib es mir. |
| 29 | `umfang` | nachricht | Frage: Wie fein soll er werden? |  | umfang | Wie fein soll er werden? |
| 30 | `hinweise` | nachricht | Frage: Muss etwas unbedingt vorkommen oder wegfa… |  | hinweise | Muss etwas unbedingt vorkommen oder wegfallen? Schreib es mir – oder weiter ohne. |
| 31 | `zum_entwurf` | verzweigung | Verzweigung | bereit, grundlage, metadaten, ohne_gliederung, ordnerweg, ordnung, soll_ist, struktur, strukturdokument |  |  |
| 32 | `inhalte_menge` | verzweigung | Verzweigung | metadaten, struktur |  |  |
| 33 | `soll_ist` | nachricht | Frage: Soll der Baum alles zeigen, was zum Stoff… |  | soll_ist | Soll der Baum alles zeigen, was zum Stoff gehört – auch wo dir noch Material fehlt –, oder nur, was deine Dat… |
| 34 | `soll_wenig` | nachricht | Frage: Mit so wenigen Dateien wird der Baum sehr… |  | soll_ist | Mit so wenigen Dateien wird der Baum sehr klein. Lieber nach Stoff (Soll) aufbauen? |
| 35 | `entwurf_thema` | agent | KI-Schritt Entwurf (Thema) |  |  | Danke! Ich erstelle jetzt den Entwurf zu deinem Thema – klick auf „Entwurf erstellen“ oder schreib mir noch e… |
| 36 | `entwurf_dokument` | agent | KI-Schritt Entwurf (aus_dokument=True) |  |  | Danke! Ich erstelle den Entwurf aus deinem Dokument – klick auf „Entwurf erstellen“ oder schreib mir noch etw… |
| 37 | `entwurf_inhalte` | agent | KI-Schritt Entwurf (aus_inhalten=True) |  |  | Ich habe, was zu deinen Dateien vorliegt – ihre Angaben oder ihre Namen. Ich ordne sie zu Themen – klick auf … |
| 38 | `entwurf_ordner` | agent | KI-Schritt Entwurf (vorlage=True, ordnung=ordner) |  |  | Danke! Ich verfeinere deinen Entwurf aus den Ordnern – klick auf „Entwurf verfeinern“ oder schreib mir noch e… |
| 39 | `entwurf_beides` | agent | KI-Schritt Entwurf (aus_dokument=True, ordnung=beides) |  |  | Danke! Ich erstelle den Entwurf aus deinem Dokument und deinen Ordnern und sortiere deine Materialien ein – k… |
| 40 | `gliederung_wlo` | werkzeug | Werkzeug gliederung_in_wlo |  | gliederung_wlo |  |
| 41 | `gliederung_frage` | nachricht | Frage: Behalten oder aus WLO löschen? Gelöschtes… |  |  | Behalten oder aus WLO löschen? Gelöschtes lässt sich nicht wiederherstellen. |
| 42 | `gliederung_loeschen` | werkzeug | Werkzeug wlo_delete_own_content | gliederung_wlo (dateien[].node_id) | gliederung_geloescht |  |
| 43 | `gliederung_bericht` | werkzeug | Werkzeug gliederung_bericht | gliederung_geloescht, gliederung_wlo | gliederung_bericht |  |
| 44 | `ende` | ende | Ende |  |  | Dein Themenbaum-Entwurf ist gespeichert. Als Nächstes kannst du ihn hier im Chat weiter bearbeiten oder herun… |
| 45 | `frei` | ende | Ende (Ausstieg frei) |  |  | Gut, dann ohne Führung – wir machen frei im Chat weiter. |
| 46 | `ohne_entwurf` | nachricht | Frage: Diesmal ist kein Entwurf entstanden. Soll… |  |  | Diesmal ist kein Entwurf entstanden. Soll ich es noch einmal versuchen? |
| 47 | `ohne_dokumenttext` | nachricht | Frage: Aus deinem Dokument ließ sich kein Entwur… |  |  | Aus deinem Dokument ließ sich kein Entwurf erstellen – oft, weil sich sein Text nicht lesen ließ. Du kannst e… |
| 48 | `dokument_fehlt` | verzweigung | Verzweigung | structure, struktur |  |  |
| 49 | `ohne_dokumenttext_ordner` | nachricht | Frage: Aus deiner Gliederung ließ sich kein Entw… |  | ohne_gliederung | Aus deiner Gliederung ließ sich kein Entwurf erstellen – deine Ordner und Materialien sind noch da. Du kannst… |
| 50 | `ohne_dokumenttext_material` | nachricht | Frage: Aus deiner Gliederung ließ sich kein Entw… |  | ohne_gliederung | Aus deiner Gliederung ließ sich kein Entwurf erstellen – deine Materialien sind noch da. Du kannst mit deinen… |
| 51 | `ordner_chat` | modul | Modul ui_upload · Rolle auto |  |  | Wähle deine Auswahl noch einmal – Ordner bzw. Dateien mit Material und der Gliederung – und klick auf „Dateie… |
| 52 | `dokument_chat` | modul | Modul ui_upload · Rolle gliederung |  |  | Wähle das Dokument noch einmal und klick auf „Dateien lesen“ – es wird nur hier im Chat gelesen, nichts wird … |
| 53 | `ohne_daten` | nachricht | Frage: Damit komme ich noch nicht weiter: Es feh… |  |  | Damit komme ich noch nicht weiter: Es fehlt ein gelesenes Dokument, ein Ordner mit Unterordnern oder Dateien … |
| 54 | `ohne_metadaten` | nachricht | Frage: Wie soll es ohne die Angaben aus WLO weit… |  |  | Wie soll es ohne die Angaben aus WLO weitergehen? |
