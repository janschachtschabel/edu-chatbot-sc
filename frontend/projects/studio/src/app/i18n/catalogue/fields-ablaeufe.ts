/**
 * Paket A1: Feldtexte eines Ablaufs (`06-ablaeufe/<id>`, seit AS-0 ein Dokument je Ablauf auf der
 * Seite „Abläufe“; vorher ein Abschnitt der Seite „UI-Module“). Gelesen vom lokalen Treiber (`backend/src/boerdi/services/ablauf`); beim Speichern prüft
 * das Backend, ob jeder Ablauf sicher läuft (Ziele, Ende, Module, nur lesende Werkzeuge, Teilnamen).
 *
 * Schlüsselschema wie in `fields-layer-doc.ts`; Auswahlwerte `feld.<Modell>.<feld>.wahl.<wert>`.
 */
import type { CataloguePart } from './catalogue-part';

export const FIELDS_ABLAEUFE: CataloguePart = {
  de: {
    'feld.AblaufArea.id.label': 'Kennung',
    'feld.AblaufArea.id.hint': 'Kleinbuchstaben, Ziffern, Unterstrich — so startet ein Knopf ihn (ablauf_starten). Sie ist zugleich der Schlüssel des Dokuments; zum Umbenennen eine Kopie anlegen.',
    'feld.AblaufArea.titel.label': 'Titel',
    'feld.AblaufArea.titel.hint': 'Je Sprache (de, en).',
    'feld.AblaufArea.beschreibung.label': 'Beschreibung',
    'feld.AblaufArea.beschreibung.hint': 'Was der Ablauf tut, für die Redaktion.',
    'feld.AblaufArea.wann.label': 'Wann',
    'feld.AblaufArea.wann.hint': 'Wofür er gedacht ist — mit dem Auslöser „KI schlägt vor“ Teil der Beschreibung ihres Werkzeugs (mit „Nicht für“ zusammen höchstens rund 400 Zeichen, je die Hälfte; der Rest wird gekürzt).',
    'feld.AblaufArea.nicht_wann.label': 'Wann nicht',
    'feld.AblaufArea.nicht_wann.hint': 'Wofür er nicht gedacht ist.',
    'feld.AblaufArea.aktiv.label': 'Eingeschaltet',
    'feld.AblaufArea.endet_bei_text.label': 'Endet bei eigenem Text',
    'feld.AblaufArea.endet_bei_text.hint':
      'An: Tippt die Person an einer Frage oder auf dem Weg zu einer Seite etwas, das der Ablauf nicht nimmt, endet er still, und der Chat antwortet. An einer Frage ohne Freitext zählt dann auch eine Wendung dieses Ablaufs als getippter Text (erst der Hinweis ohne Treffer). Für Führungen, die nicht unter jeder Antwort stehen bleiben sollen.',
    'feld.AblaufArea.aktiv.hint': 'Aus = startet nicht. Neue Abläufe sind aus.',
    // Review G2 (Plan 2026-11-20)
    'feld.AblaufArea.tour_chip.label': 'Startet über den Tour-Chip',
    // Paket A (FS-3): der Vorrang steht hier, nicht nur in einer stillen Regel
    'feld.AblaufArea.tour_chip.hint': 'An und Ablauf eingeschaltet: Dieser Ablauf ersetzt die eingebaute Web-Tour (Tour & Lotse) – der Tour-Chip der Begrüßung startet ihn wie sein Knopf (Auslöser „Knopf“, „Vorschlag der KI“ oder „Seite“ nötig), getippte Bitten starten ihn über seine eigenen Wendungen (Auslöser „Wendung“; eine Phrase, die nur die Tour kennt, bleibt bei der Tour), auch wenn die Tour dort eingeschaltet ist. Eine schon laufende Tour läuft zu Ende; ein zweiter Druck beginnt neu an der aktuellen Seite. Aus oder Ablauf ausgeschaltet: die eingebaute Tour gilt. Nur ein aktiver Ablauf sollte es tragen.',
    'feld.Schritt.text_erneut.label': 'Text beim erneuten Zeigen',
    'feld.Schritt.text_erneut.hint': 'Je Sprache: erscheint statt des Texts, wenn der wartende Schritt auf eine Wendung hin noch einmal gezeigt wird. Leer: der Text.',
    'feld.AblaufArea.ausloeser.label': 'Auslöser',
    'feld.AblaufArea.ausloeser.hint': 'Womit der Ablauf startet: Knopf, Vorschlag der KI, Wendung, Modul-Antwort, Gastseite (mit Startdaten) oder Seite (Angebot unter der Begrüßung).',
    'feld.AblaufArea.voraussetzungen.label': 'Voraussetzungen',
    'feld.AblaufArea.voraussetzungen.hint': 'Anmeldung: nur für angemeldete WLO-Personen. Dokument im Chat: nur, wenn „Datei-Upload“ das Lesen erlaubt (ist es dort nur für Angemeldete, braucht es auch die Anmeldung).',
    'feld.AblaufArea.voraussetzungen.wahl.anmeldung': 'WLO-Anmeldung',
    'feld.AblaufArea.voraussetzungen.wahl.dokument_lesen': 'Dokument im Chat (Datei-Upload)',
    'feld.AblaufArea.schritte.label': 'Schritte',
    'feld.AblaufArea.schritte.hint': '1 bis 45 Schritte, der Reihe nach, wenn kein „weiter“ etwas anderes sagt.',
    'feld.Ausloeser.art.label': 'Art',
    'feld.Ausloeser.art.hint':
      'Knopf (Direktaktion), KI (schlägt vor), Wendung (in der Nachricht), Modul (dessen Antwort startet), Gastseite (Widget, bringt Startdaten mit) oder Seite (Angebot unter der Begrüßung, wenn die Seite passt).',
    'feld.Ausloeser.art.wahl.knopf': 'Knopf',
    'feld.Ausloeser.art.wahl.text': 'Wendung in der Nachricht',
    'feld.Ausloeser.wendungen.label': 'Wendungen',
    'feld.Ausloeser.wendungen.hint':
      'Bei „Wendung“: 1 bis 10 Wendungen, je 4 bis 80 Zeichen. Kommt eine in der Nachricht vor '
      + '(Groß-/Kleinschreibung egal), startet der Ablauf — ohne Platzhalter oder Muster.',
    'feld.Ausloeser.art.wahl.agent': 'KI schlägt vor',
    'feld.Ausloeser.art.wahl.modul': 'Antwort eines Moduls',
    'feld.Ausloeser.art.wahl.extern': 'Gastseite (Widget)',
    'feld.Ausloeser.art.wahl.seite': 'Seite (Angebot unter der Begrüßung)',
    'feld.Ausloeser.muster.label': 'Seiten',
    'feld.Ausloeser.muster.hint':
      'Pfadmuster mit * als Platzhalter, etwa /mitmachen/* — passt die Seite beim Öffnen, bietet das Widget den Ablauf unter der Begrüßung an.',
    'feld.AblaufArea.start.label': 'Startdaten',
    'feld.AblaufArea.start.hint': 'Was die Gastseite (Auslöser „Gastseite“) oder die KI (Auslöser „KI schlägt vor“: die Felder sind die Angaben ihres Werkzeugs, dann braucht jedes eine Beschreibung) beim Start mitgibt: je Feld Name, Typ und ob es Pflicht ist. Im Text als {start.name}. Startdaten sind Eingaben, nie Rechte — Kennungen an lesende Werkzeuge nur von der Gastseite.',
    'feld.StartFeld.name.label': 'Name',
    'feld.StartFeld.name.hint': 'Kleinbuchstaben, Ziffern, Unterstrich; im Text als {start.name}.',
    'feld.StartFeld.typ.label': 'Typ',
    'feld.StartFeld.typ.hint': 'Was die Prüfung annimmt; anderes wird abgewiesen, der Ablauf startet nicht.',
    'feld.StartFeld.typ.wahl.text': 'Text',
    'feld.StartFeld.typ.wahl.nodeid': 'Kennung eines WLO-Knotens',
    'feld.StartFeld.typ.wahl.zahl': 'Zahl',
    'feld.StartFeld.typ.wahl.ja_nein': 'Ja/Nein',
    'feld.StartFeld.pflicht.label': 'Pflicht',
    'feld.StartFeld.pflicht.hint': 'Ohne dieses Feld startet der Ablauf nicht.',
    'feld.StartFeld.beschreibung.label': 'Beschreibung',
    'feld.StartFeld.beschreibung.hint': 'Je Sprache (de, en): was das Feld bedeutet — auch für die KI, wenn der Ablauf ein Werkzeug ist.',
    'feld.StartFeld.max_zeichen.label': 'Höchstens Zeichen',
    'feld.StartFeld.max_zeichen.hint': 'Nur bei Text: längere Texte werden abgewiesen. Im Text zeigt {start.name} höchstens 200 Zeichen.',
    'feld.Ausloeser.modus.label': 'Modus',
    'feld.Ausloeser.modus.hint': 'Bei „KI“: vorschlagen — unter der Antwort erscheint ein Knopf, die Person startet. '
      + 'direkt — der Ablauf startet nach der Antwort von selbst; nur für Abläufe, die nichts schreiben.',
    'feld.Ausloeser.modus.wahl.vorschlagen': 'vorschlagen',
    'feld.Ausloeser.modus.wahl.direkt': 'direkt',
    'feld.Ausloeser.modul.label': 'Modul',
    'feld.Ausloeser.modul.hint':
      'Bei „Modul“: dessen geprüfte Antwort startet den Ablauf nach seinem Schritt mit diesem Modul. '
      + 'Zur Wahl stehen die UI-Module des Katalogs.',
    'feld.Ausloeser.wenn_teil.label': 'Wenn Teil vorhanden',
    'feld.Ausloeser.wenn_teil.hint': 'Nur starten, wenn dieser Teil danach im Vorgang liegt. Vorschläge: die Teile, die Module schreiben.',
    'feld.Schritt.id.label': 'Kennung',
    'feld.Schritt.id.hint': 'Eindeutig im Ablauf; Ziel von „weiter“ und „bei Fehler“.',
    'feld.Schritt.typ.label': 'Art',
    'feld.Schritt.typ.hint':
      'Nachricht, Modul, Werkzeug, Verzweigung, KI-Abschnitt, Auftrag (b-api/Kestra), Seite (Führung) oder Ende.',
    'feld.Schritt.typ.wahl.auftrag': 'Auftrag (b-api)',
    'feld.Schritt.typ.wahl.seite': 'Seite (Führung)',
    'feld.Schritt.url.label': 'Ziel',
    // FS-1 (Plan 2026-11-20, Entscheid 20.11. abends): volle Adressen je Schritt
    'feld.Schritt.url.hint': 'Wohin der Chip führt: die volle https-Adresse der Seite (etwa https://wirlernenonline.de/mitmachen/) – auch auf einer anderen Domain, wenn sie auf der Vertrauensliste steht. Ein Pfad mit / (etwa /mitmachen/) öffnet die Seite auf dem Host, auf dem der Chat gerade läuft; richtig nur, wenn er auf der Zielseite selbst eingebettet ist.',
    'feld.Schritt.label.label': 'Aufschrift',
    'feld.Schritt.label.hint': 'Text des Chips je Sprache, etwa „Zur Mitmach-Seite“.',
    'feld.Schritt.ankunft.label': 'Ankunft',
    'feld.Schritt.ankunft.hint':
      'Pfadmuster mit *. Gesetzt: der Ablauf wartet, bis die Person dort ist. Leer: der Chip steht da, und es geht gleich weiter.',
    'feld.Schritt.abweichung.label': 'Hinweis auf einer anderen Seite',
    'feld.Schritt.abweichung.hint':
      'Je Sprache: Landet die Person auf einer anderen Seite, während der Schritt wartet, erscheint dieser Text mit demselben Chip. Leer: es erscheint nichts. Nur mit Ankunft.',
    'feld.Schritt.umsehen.label': 'Umschauen',
    'feld.Schritt.umsehen.hint':
      'Seiten, auf denen sich die Person in Ruhe umsieht (etwa Angebote): dort statt des Hinweises dieser Text, mit demselben Chip. Nur mit Ankunft.',
    'feld.Umsehen.muster.label': 'Seiten',
    'feld.Umsehen.muster.hint': 'Pfadmuster mit *, höchstens 10.',
    'feld.Umsehen.text.label': 'Text',
    'feld.Umsehen.text.hint': 'Je Sprache; mindestens Deutsch.',
    'feld.Schritt.flow.label': 'Flow',
    // Bedienbarkeit U3 (Plan 2026-11-20): der Hauptsatz sagt, was das Feld tut; Umgebungsvariablen
    // und der Weg über den MCP stehen hinter „Technischer Hinweis“ (`.technik`).
    'feld.Schritt.flow.hint':
      'Welchen Kestra-Flow der Schritt startet. Zur Auswahl stehen die freigegebenen Flows '
      + '(Abläufe › „Kestra-Flows freigeben“); die Auswahl sagt, welcher ins Repository schreibt. '
      + 'Ein Auftrag braucht die Voraussetzung „WLO-Anmeldung“; „Stand prüfen“ holt sein Ergebnis.',
    'feld.Schritt.flow.technik':
      'Der Flow läuft in Kestra hinter der b-api. Mit Anmeldung startet ihn der WLO-MCP — welche '
      + 'Flows der MCP wirklich startet, legt dort WLO_BAPI_FLOWS fest.',
    'feld.Schritt.warten.label': 'Während der Auftrag läuft',
    'feld.Schritt.warten.hint':
      'Nur bei „Auftrag“. „Frei“: das Gespräch geht weiter. „Gesperrt“: bis der Auftrag fertig ist, '
      + 'nimmt das Widget nur „Stand prüfen“, „Später weitermachen“ und „Auftrag abbrechen“ an. '
      + '„Später weitermachen“ hebt die Sperre für diese Sitzung auf; „Stand prüfen“ setzt sie wieder, '
      + 'solange der Auftrag läuft.',
    'feld.Schritt.warten.wahl.frei': 'Frei',
    'feld.Schritt.warten.wahl.gesperrt': 'Gesperrt',
    'feld.Schritt.typ.wahl.agent': 'KI-Abschnitt',
    'feld.Schritt.agent.label': 'KI-Abschnitt',
    'feld.Schritt.agent.hint':
      'Bei „KI-Abschnitt“: die KI arbeitet mit der Person, nur mit diesen Werkzeugen; „Weiter im Ablauf“ '
      + 'setzt fort.',
    'feld.AgentSchritt.werkzeuge.label': 'Werkzeuge',
    'feld.AgentSchritt.werkzeuge.hint':
      '1 bis 10: lesende WLO-Werkzeuge oder UI-Module, die die KI nutzen darf — nie schreibende. '
      + 'Die Auswahl bietet an, was die Prüfung erlaubt.',
    'feld.AgentSchritt.hinweis.label': 'Hinweis an die KI',
    'feld.AgentSchritt.hinweis.hint': 'Je Sprache: was die KI in diesem Schritt tun soll und was nicht.',
    'feld.AgentSchritt.ausgabe.label': 'Ergebnis-Teil',
    'feld.AgentSchritt.ausgabe.hint':
      'Teil, der vorliegen muss, bevor „Weiter“ fortsetzt; fehlt er: „Bei Fehler“ oder weiter warten. '
      + 'Vorschläge: bekannte Teile — ein neuer Name darf getippt werden.',
    'feld.AgentSchritt.zuege.label': 'Züge',
    'feld.AgentSchritt.zuege.hint':
      '1 bis 20: danach bittet die KI die Person, mit „Weiter im Ablauf“ fortzufahren.',
    'feld.AgentSchritt.vorgaben.label': 'Vorgaben für die Module',
    'feld.AgentSchritt.vorgaben.hint':
      'Je Sprache, höchstens 2000 Zeichen: redaktionelles Wissen für Module dieses Schritts, etwa wie der Strukturentwurf gliedern soll. Geht an den Generator des Moduls (vor dessen allgemeinen Regeln, nicht vor dem Antwortformat); er sieht nur, was die KI ihm übergibt — Anweisungen an die KI gehören in den Hinweis.',
    'feld.AgentSchritt.startknopf.label': 'Startknopf',
    'feld.AgentSchritt.startknopf.hint':
      'Je Sprache, höchstens 60 Zeichen, ohne | und nicht mit __ am Anfang: eine Schnellantwort beim Eintritt in den Schritt (und wenn „Weiter“ zu früh kam). Ihr Text geht als Nachricht der Person an die KI.',
    'feld.AgentSchritt.vorbelegen.label': 'Antworten vorbelegen',
    'feld.AgentSchritt.vorbelegen.hint':
      'An: die Antworten dieses Laufs belegen den Strukturentwurf vor — Umfang wird Tiefe und Breite (kompakt 1/6, mittel 2/10, ausführlich 3/12), Stufe die Bildungsstufe, Thema das Thema; Zweck, für wen, Soll oder Ist und Hinweise gehen als Zeilen in die Hinweise. Was die KI selbst angibt, geht vor.',
    'feld.AgentSchritt.feste_argumente.label': 'Feste Argumente',
    'feld.AgentSchritt.feste_argumente.hint':
      'Je Werkzeug ein Objekt, etwa ui_strukturentwurf → {"aus_dokument": true}: der Server setzt diese Argumente in jeden Aufruf des Werkzeugs in diesem Schritt — anders als „Antworten vorbelegen“ geht hier der Ablauf vor der KI. Sie gelten für neue Entwürfe, nicht beim Vertiefen oder erneuten Zeigen eines Entwurfs (vorlage). Nur Werkzeuge des Schritts, die UI-Module mit Dienst sind, und nur Argumente aus deren Schema („Prüfen“ meldet Abweichungen).',
    'feld.Schritt.typ.wahl.nachricht': 'Nachricht',
    'feld.Schritt.typ.wahl.modul': 'Modul',
    'feld.Schritt.typ.wahl.werkzeug': 'Werkzeug',
    'feld.Schritt.typ.wahl.verzweigung': 'Verzweigung',
    'feld.Schritt.typ.wahl.ende': 'Ende',
    'feld.Schritt.text.label': 'Text',
    'feld.Schritt.text.hint': 'Je Sprache; bei einem Modul der Satz darüber. {teil.name} oder {teil.name.pfad} setzt einen Wert aus dem Vorgang ein, {start.name} einen der Startdaten (als Text, gekürzt; fehlt er: —).',
    'feld.Schritt.modul.label': 'Modul',
    'feld.Schritt.modul.hint': 'Das UI-Modul, das der Schritt zeigt, z. B. ui_upload — aus den Modulen des Katalogs.',
    'feld.Schritt.daten.label': 'Daten',
    // Bedienbarkeit U4: der Hauptsatz sagt, was die Tabelle ist; die JSON-Formen stehen technisch
    'feld.Schritt.daten.hint': 'Was das Modul mitbekommt — je Zeile ein Name und ein Wert: ein fester Text, ein Teil des Vorgangs oder JSON. Nimmt das Modul die Daten als Parameter (etwa ui_upload), stehen diese mit erlaubten Werten darunter, und „Prüfen“ meldet unbekannte Namen und Werte; sonst sind es Blockdaten, die „Prüfen“ mit der Eingabe des Moduls vergleicht.',
    'feld.Schritt.daten.technik': 'Im Dokument steht JSON: {"$teil": "name"} liest einen Teil des Vorgangs.',
    'feld.Schritt.werkzeug.label': 'Werkzeug',
    'feld.Schritt.werkzeug.hint': 'Ein Dienst des Chatbots (etwa metadaten_lesen, bereitgestellt) oder ein WLO-Werkzeug — ein schreibendes nur mit Freigabe. Die Auswahl nennt bei jedem Eintrag, was er ist.',
    'feld.Schritt.argumente.label': 'Argumente',
    'feld.Schritt.argumente.hint': 'Was das Werkzeug oder der Flow mitbekommt — je Zeile ein Name und ein Wert: ein fester Text, ein Teil des Vorgangs oder JSON. Unter einer Zeile, die aus dem Vorgang liest, steht in Worten, was sie liest.',
    'feld.Schritt.argumente.technik': 'Im Dokument steht JSON: {"$teil": "name"} setzt einen Teil des Vorgangs ein. Eine Auswahl filtert eine Liste und zieht ein Feld heraus: {"$teil": "ablage", "liste": "inhalte", "wo": {"stand": "stored"}, "feld": "node_id"}. {"$sprache": true} (nur am Auftrag, oberste Ebene) wird die Sprache der Person (de/en).',
    'feld.Schritt.schreibt.label': 'Ergebnis als Teil',
    'feld.Schritt.schreibt.hint':
      'Name des Teils, unter dem das Ergebnis gespeichert wird. An einer Nachricht mit Schnellantworten: das Label der gewählten Antwort. Vorschläge: bekannte Teile — ein neuer Name darf getippt werden.',
    'feld.Schritt.freigabe.label': 'Freigabe (Satz über der Vorschau)',
    'feld.Schritt.freigabe.hint':
      'Nur bei einem schreibenden WLO-Werkzeug: der Schritt zeigt diesen Satz und die Vorschau des Servers und wartet, bis die Person zustimmt. Mindestens auf Deutsch. Platzhalter wie {teil.name} gehen auch hier.',
    'feld.Schritt.ausstieg.label': 'Ausstieg aus dem Ablauf',
    'feld.Schritt.ausstieg.hint':
      'Ankreuzen, wenn die Person hier ohne den Ablauf weiterarbeiten will. Danach startet er nicht wieder von selbst (Wendung, Modul, KI) — ein Knopf startet ihn weiter.',
    'feld.Schritt.repo_schreibt.label': 'Flow schreibt ins Repository',
    'feld.Schritt.repo_schreibt.hint':
      'Einschalten, wenn der Flow in WLO schreibt (Metadaten, Sammlungen …). Der Chatbot sieht nicht '
      + 'in den Flow — hier steht es für alle sichtbar, und die Person wird vor dem Start gefragt '
      + '(„Zustimmung zum Start“). Der Flow arbeitet mit den Rechten der angemeldeten Person.',
    'feld.Schritt.repo_schreibt.technik':
      'Das Repository weist die Person nach (Start über seinen Proxy). Nur Schritte mit diesem '
      + 'Vermerk startet der WLO-MCP; der Flow muss dort auch in WLO_BAPI_FLOWS stehen — ab Werk nur '
      + 'node-metadata-write. Ohne den Vermerk geht der Flow den direkten Weg zur b-api.',
    'feld.Schritt.zustimmung.label': 'Zustimmung zum Start',
    // U3: kurze Namen in der Auswahl (sie wurden abgeschnitten), die Erklärung der gewählten
    // darunter (`.dazu.<wert>`)
    'feld.Schritt.zustimmung.hint':
      'Wie die Person dem Start zustimmt — nur bei einem Flow, der ins Repository schreibt. '
      + 'Vorgabe ist die Freigabe-Box.',
    'feld.Schritt.zustimmung.technik':
      'Der Upload-Klick gilt nur für den Metadaten-Flow node-metadata-write. Die Knoten kommen aus '
      + 'dem Teil ablage (liste: inhalte); ein Upload-Schritt liegt davor.',
    'feld.Schritt.zustimmung.wahl.freigabe': 'Freigabe-Box',
    'feld.Schritt.zustimmung.wahl.upload': 'Upload-Klick',
    'feld.Schritt.zustimmung.dazu.freigabe':
      'Die Person sieht die Liste der Inhalte und klickt „Freigeben“.',
    'feld.Schritt.zustimmung.dazu.upload':
      'Der Klick „In WLO ablegen und erschließen“ ist die Zustimmung — nur für Inhalte, die genau '
      + 'dieser Upload im selben Lauf neu angelegt hat, mit Häkchen „Metadaten von WLO erzeugen '
      + 'lassen“ und derselben Anmeldung. Passt etwas nicht (andere oder schon vorhandene Inhalte), '
      + 'kommt doch die Freigabe-Box.',
    // Bedienbarkeit U5: was ein Eintrag ist — am Element einer Liste stand sonst der Docstring des
    // Modells („AS-3a (Plan 2026-11-09, D2): …“). Wächter: `schema-form/feld-hinweis.spec.ts`.
    'modell.Schritt.hint':
      'Ein Schritt des Ablaufs. Seine Art bestimmt, was er tut und welche Felder er zeigt; ohne '
      + '„Weiter“ folgt der nächste Schritt der Liste.',
    'modell.Schnellantwort.hint':
      'Ein Knopf unter dem Text des Schritts: die Person tippt darauf, und der Ablauf geht beim '
      + 'Zielschritt weiter.',
    'modell.TextAntwort.hint':
      'Ein Knopf, der wie getippter Text zählt — keine Wahl mit eigenem Ziel. Der Schritt nimmt ihn '
      + 'wie jede Eingabe im Textfeld.',
    'modell.Ausloeser.hint':
      'Ein Weg, auf dem der Ablauf startet: ein Knopf, ein Vorschlag der KI, eine getippte Wendung, '
      + 'die Antwort eines Moduls, die Gastseite oder eine Seite.',
    'modell.StartFeld.hint':
      'Eine Angabe, die der Ablauf beim Start mitbekommt (von der Gastseite oder von der KI). Im Text '
      + 'eines Schritts steht sie als {start.name}.',
    'modell.AblaufTest.hint':
      'Ein Testfall: der Ablauf wird mit diesen Eingaben durchgespielt — ohne KI, ohne WLO und ohne '
      + 'Kestra — und mit dem verglichen, was danach gelten soll.',
    'modell.TestEingabe.hint':
      'Was der Testfall an einem wartenden Schritt eingibt — je nach Wartepunkt genau eines davon.',
    'feld.Schritt.dateien_holen.label': 'Dateien holen',
    'feld.Schritt.dateien_holen.hint':
      'Bis zu drei Dateien des Ergebnisses (ihre outputId), die beim Abholen geholt und wie ein Upload '
      + 'geprüft werden. Ihr Text steht im Teil unter texte.<outputId> — etwa volltext.texte.report.',
    'feld.Schritt.aufteilen.label': 'Aufteilen',
    'feld.Schritt.aufteilen.hint':
      'Eine lange Liste in Teilaufträgen schicken (nacheinander, je „Stand prüfen“ der nächste, '
      + 'höchstens 20 Teile). Nicht zusammen mit „Dateien holen“.',
    'feld.Aufteilen.argument.label': 'Argument mit der Liste',
    'feld.Aufteilen.argument.hint': 'Der Name unter „Argumente“, etwa node_ids.',
    'feld.Aufteilen.hoechstens.label': 'Höchstens je Auftrag',
    'feld.Aufteilen.hoechstens.hint': 'Einträge je Teilauftrag (1 bis 200).',
    'feld.Schritt.weiter.label': 'Weiter',
    'feld.Schritt.weiter.hint': 'Nächster Schritt — oder bei einer Verzweigung Regeln (gewählt ist, Teil vorhanden, Wert vergleichen → Ziel, zuletzt sonst).',
    'feld.Schritt.optionen.label': 'Schnellantworten',
    'feld.Schritt.optionen.hint':
      'Bis zu 12 Knöpfe unter dem Text; jeder führt zu einem Schritt. Mit ihnen wartet der Schritt auf die Wahl — „Weiter“ bleibt leer.',
    'feld.Schritt.freitext.label': 'Freitext',
    'feld.Schritt.freitext.hint':
      'Getippter Text gilt hier als Antwort: er wird ein Teil, dann geht es zum Ziel. Ohne Freitext geht getippter Text an die KI, und die Knöpfe bleiben.',
    'feld.Schritt.synonyme_im_satz.label': 'Synonyme im Satz',
    'feld.Schritt.synonyme_im_satz.hint':
      'Nur mit Freitext: An: ein Synonym trifft auch als ganzes Wort mitten im Satz („aus meinem Lehrplan“) — nicht verneint im selben Satzteil („kein Lehrplan“, „Lehrplan nicht“). Trifft der Satz mehrere Optionen, ist er weder Wahl noch Freitext: es erscheint der Hinweis ohne Treffer. Aus: ein Synonym trifft nur, wenn der ganze Text gleich ist.',
    'feld.Schnellantwort.id.label': 'Kennung',
    'feld.Schnellantwort.id.hint': 'Kleinbuchstaben, Ziffern, Unterstrich — eine folgende Verzweigung prüft sie mit „gewählt ist“.',
    'feld.Schnellantwort.label.label': 'Beschriftung',
    'feld.Schnellantwort.label.hint': 'Je Sprache, höchstens 60 Zeichen; mindestens Deutsch.',
    'feld.Schnellantwort.ziel.label': 'Ziel',
    'feld.Schnellantwort.ziel.hint': 'Der Schritt nach dieser Wahl.',
    'feld.Schnellantwort.synonyme.label': 'Synonyme',
    'feld.Schnellantwort.synonyme.hint':
      'Wörter, mit denen getippter Text diese Antwort trifft, auch mitten im Satz (ohne Groß/Klein, je 3 bis 60 Zeichen, höchstens 30). Mit Synonymen trifft auch die Beschriftung als Teilwort; zuerst gilt ein genauer Treffer, dann die erste passende Antwort von oben — die Reihenfolge der Antworten entscheidet. Synonyme gelten in jeder Sprache: englische Wörter in dieselbe Liste.',
    // Plan 2026-11-16, zweites Review TG-2 (MAJOR 1)
    'feld.Schnellantwort.verwirft.label': 'Verwirft Teile',
    'feld.Schnellantwort.verwirft.hint':
      'Namen von Teilen, die diese Wahl aus dem Vorgang entfernt, bevor es weitergeht — etwa „document“ an „Anderes wählen“, damit nicht still das alte Dokument weiterläuft. Nur Teile, die der Ablauf kennt (Kleinbuchstaben, Ziffern, Unterstrich; höchstens 10).',
    'feld.Schritt.kein_treffer.label': 'Hinweis ohne Treffer',
    'feld.Schritt.kein_treffer.hint':
      'Je Sprache: Trifft getippter Text keine Schnellantwort, erscheint dieser Text einmal mit denselben Knöpfen. Danach geht getippter Text an die KI, der Ablauf wartet weiter. Nur mit Schnellantworten und ohne Freitext — außer mit „Synonyme im Satz“: dann erscheint er, wenn ein Satz mehrere Optionen trifft (jedes Mal). Der Text steht wörtlich da, ohne Platzhalter.',
    // Plan 2026-11-20, G2a
    'feld.Schritt.text_antworten.label': 'Antworten als Text',
    'feld.Schritt.text_antworten.hint':
      'Knöpfe hinter den Schnellantworten, die wie getippter Text zählen (höchstens 3) — etwa „Bin mir nicht sicher“: erst der Hinweis ohne Treffer, beim zweiten Mal geht der Text an die KI (mit „Endet bei eigenem Text“ endet der Ablauf). Die Beschriftung darf keine Schnellantwort treffen. Nur mit Schnellantworten und Hinweis ohne Treffer, ohne Freitext.',
    'feld.TextAntwort.label.label': 'Beschriftung',
    'feld.TextAntwort.label.hint': 'Je Sprache, höchstens 60 Zeichen; mindestens Deutsch. Sie wird beim Klick als Nachricht geschickt.',
    'feld.Freitext.ziel.label': 'Ziel',
    'feld.Freitext.ziel.hint': 'Der Schritt nach dem getippten Text.',
    'feld.Freitext.schreibt.label': 'Schreibt Teil',
    'feld.Freitext.schreibt.hint': 'Unter diesem Namen steht der Text im Vorgang (Kleinbuchstaben, Ziffern, Unterstrich). Vorschläge: bekannte Teile — ein neuer Name darf getippt werden.',
    'feld.Schritt.bei_fehler.label': 'Bei Fehler',
    'feld.Schritt.bei_fehler.hint': 'Schritt, wenn Daten fehlen oder das Werkzeug nichts liefert. „— keiner —“: der Ablauf endet dann.',
    'feld.AblaufArea.tests.label': 'Tests',
    'feld.AblaufArea.tests.hint': 'Testfälle, die „Tests ausführen“ mit dem echten Ablauf durchspielt — ohne KI, WLO und Kestra. Ändern die Fassung eines laufenden Ablaufs nicht.',
    'feld.AblaufTest.name.label': 'Name',
    'feld.AblaufTest.name.hint': 'Wofür der Testfall steht, etwa „Ordner ohne Unterordner“.',
    'feld.AblaufTest.teile.label': 'Teile vor dem Start',
    'feld.AblaufTest.teile.hint': 'Teilname → Wert, als lägen sie schon im Vorgang (etwa ein Entwurf unter draft).',
    'feld.AblaufTest.werkzeuge.label': 'Ergebnisse der Werkzeuge',
    'feld.AblaufTest.werkzeuge.hint': 'Schritt-Kennung → was das Werkzeug dort liefert; null = liefert nichts (dann gilt „Bei Fehler“). Dienste ohne Netz rechnet der Test selbst, ein Eintrag hier ersetzt das.',
    'feld.AblaufTest.eingaben.label': 'Eingaben',
    'feld.AblaufTest.eingaben.hint': 'Je wartendem Schritt eine Eingabe, in der Reihenfolge des Laufs.',
    'feld.AblaufTest.erwartet.label': 'Erwartet',
    'feld.AblaufTest.erwartet.hint': 'Was nach den Eingaben gelten soll — nur Gesetztes wird verglichen.',
    'feld.AblaufTest.angemeldet.label': 'Angemeldet',
    'feld.AblaufTest.angemeldet.hint': 'Aus = ohne Anmeldung: ein Ablauf mit der Voraussetzung Anmeldung startet nicht, Aufträge und Freigaben gehen zu „Bei Fehler“.',
    'feld.AblaufTest.ab.label': 'Beginnen ab',
    'feld.AblaufTest.ab.hint': 'Schritt, ab dem der Testfall beginnt — wie ein Modul-Auslöser nach dem beantworteten Modul. „— keiner —“ = ab dem ersten Schritt.',
    'feld.AblaufTest.gewaehlt.label': 'Gewählt',
    'feld.AblaufTest.gewaehlt.hint': 'Die Wahl des Moduls, nach dem der Testfall beginnt (mit „Beginnen ab“).',
    'feld.AblaufTest.seite.label': 'Seite beim Start',
    'feld.AblaufTest.seite.hint': 'Auf welcher Seite die Person ist (für Bedingungen „Seite“ und die Ankunft).',
    'feld.AblaufTest.start.label': 'Startdaten',
    'feld.AblaufTest.start.hint': 'Wie von der Gastseite oder der KI (siehe Herkunft) — sie gehen durch dieselbe Prüfung wie im Betrieb.',
    'feld.AblaufTest.quelle.label': 'Herkunft der Startdaten',
    'feld.AblaufTest.quelle.hint': 'Gastseite (Auslöser „Gastseite“; Kennungen dürfen an lesende Werkzeuge) oder KI (Auslöser „KI schlägt vor“; ohne diese Rechte) — wie im Betrieb.',
    'feld.AblaufTest.quelle.wahl.gastseite': 'Gastseite',
    'feld.AblaufTest.quelle.wahl.ki': 'KI',
    'feld.TestErwartung.status.wahl.nicht_gestartet': 'nicht gestartet',
    'feld.TestEingabe.bei.label': 'Bei Schritt',
    'feld.TestEingabe.bei.hint': 'Der Schritt, an dem der Lauf dann wartet.',
    'feld.TestEingabe.antwort.label': 'Antwort des Moduls',
    'feld.TestEingabe.antwort.hint': 'Die Daten der Antwort, etwa {"gewaehlt": ["a"]} für ein Auswahlfeld.',
    'feld.TestEingabe.ergebnis.label': 'Ergebnis',
    'feld.TestEingabe.ergebnis.hint': 'Was ein Auftrag oder eine eingelöste Freigabe zurückgibt. Ein Auftrag liefert {"outputs": {…}, "dateien": [...], "texte": {…}} — Folgeschritte lesen etwa pfad outputs.x oder texte.<id>.',
    'feld.TestEingabe.fehler.label': 'Gescheitert',
    'feld.TestEingabe.fehler.hint': 'Der Auftrag ist gescheitert bzw. der Server lehnt die Freigabe ab.',
    'feld.TestEingabe.freigabe.label': 'Freigabe',
    'feld.TestEingabe.freigabe.hint': 'Antwort der Person auf die Vorschau eines schreibenden Schritts.',
    'feld.TestEingabe.freigabe.wahl.ja': 'Ja',
    'feld.TestEingabe.freigabe.wahl.nein': 'Nein',
    'feld.TestEingabe.option.label': 'Schnellantwort',
    'feld.TestEingabe.option.hint': 'Die Kennung der Schnellantwort, die die Person wählt.',
    'feld.TestEingabe.text.label': 'Getippter Text',
    'feld.TestEingabe.text.hint': 'Was die Person tippt — gleich einer Beschriftung ist es diese Wahl, sonst Freitext.',
    'feld.TestEingabe.seite.label': 'Seite',
    'feld.TestEingabe.seite.hint': 'Auf welcher Seite die Person ankommt (an einem wartenden Schritt „Seite“).',
    'feld.TestEingabe.teile.label': 'Teile der KI',
    'feld.TestEingabe.teile.hint': 'Was die KI an einem KI-Schritt hinterlässt (Teilname → Wert).',
    'feld.TestErwartung.weg.label': 'Weg',
    'feld.TestErwartung.weg.hint': 'Die besuchten Schritte in genau dieser Reihenfolge.',
    'feld.TestErwartung.status.label': 'Status',
    'feld.TestErwartung.status.hint': 'Wie der Lauf am Ende steht.',
    'feld.TestErwartung.status.wahl.fertig': 'fertig',
    'feld.TestErwartung.status.wahl.fehler': 'mit Fehler beendet',
    'feld.TestErwartung.status.wahl.wartet_person': 'wartet auf die Person',
    'feld.TestErwartung.status.wahl.wartet_ki': 'wartet auf die KI',
    'feld.TestErwartung.status.wahl.wartet_auftrag': 'wartet auf einen Auftrag',
    'feld.TestErwartung.status.wahl.wartet_freigabe': 'wartet auf eine Freigabe',
    'feld.TestErwartung.status.wahl.wartet_wahl': 'wartet auf eine Wahl',
    'feld.TestErwartung.status.wahl.wartet_seite': 'wartet auf den Seitenwechsel',
    'feld.TestErwartung.ende.label': 'Ende',
    'feld.TestErwartung.ende.hint': 'Der Schritt, an dem der Lauf zuletzt steht.',
    'feld.TestErwartung.teile.label': 'Teile am Ende',
    'feld.TestErwartung.teile.hint': 'Teilnamen, die es am Ende geben muss.',
  },
  en: {
    'feld.AblaufArea.id.label': 'Id',
    'feld.AblaufArea.id.hint': 'Lowercase letters, digits, underscore — a button starts it with this (ablauf_starten). It is also the document key; to rename, create a copy.',
    'feld.AblaufArea.titel.label': 'Title',
    'feld.AblaufArea.titel.hint': 'Per language (de, en).',
    'feld.AblaufArea.beschreibung.label': 'Description',
    'feld.AblaufArea.beschreibung.hint': 'What the workflow does, for editors.',
    'feld.AblaufArea.wann.label': 'When',
    'feld.AblaufArea.wann.hint': 'What it is meant for — with the trigger “AI suggests” part of the description of its tool (together with “Not for” at most about 400 characters, half each; the rest is cut).',
    'feld.AblaufArea.nicht_wann.label': 'When not',
    'feld.AblaufArea.nicht_wann.hint': 'What it is not meant for.',
    'feld.AblaufArea.aktiv.label': 'Switched on',
    'feld.AblaufArea.endet_bei_text.label': 'Ends on own text',
    'feld.AblaufArea.endet_bei_text.hint':
      'On: if the person types something at a question or on the way to a page that the workflow does not take, it ends quietly and the chat answers. At a question without free text, a phrase of this workflow then also counts as typed text (first the hint without a hit). For tours that should not linger under every answer.',
    'feld.AblaufArea.aktiv.hint': 'Off = does not start. New workflows are off.',
    'feld.AblaufArea.tour_chip.label': 'Started by the tour chip',
    'feld.AblaufArea.tour_chip.hint': 'On and workflow switched on: this workflow replaces the built-in web tour (Tour & guide) – the welcome tour chip starts it like its button (needs the “button”, “AI suggestion” or “page” trigger), typed requests start it through its own phrases (“phrase” trigger; a phrase only the tour knows stays with the tour), even while the tour is switched on there. A tour already running finishes; a second press starts over at the current page. Off, or workflow switched off: the built-in tour applies. Only one active workflow should carry it.',
    'feld.Schritt.text_erneut.label': 'Text when shown again',
    'feld.Schritt.text_erneut.hint': 'Per language: shown instead of the text when the waiting step appears again after a phrase. Empty: the text.',
    'feld.AblaufArea.ausloeser.label': 'Triggers',
    'feld.AblaufArea.ausloeser.hint': 'What starts the workflow: button, AI suggestion, phrase, module answer or host page (with start data) or page (offer below the greeting).',
    'feld.AblaufArea.voraussetzungen.label': 'Requirements',
    'feld.AblaufArea.voraussetzungen.hint': 'Sign-in: only for people signed in to WLO. Document in chat: only if “File upload” allows reading (if only for signed-in people there, sign-in is needed too).',
    'feld.AblaufArea.voraussetzungen.wahl.anmeldung': 'WLO sign-in',
    'feld.AblaufArea.voraussetzungen.wahl.dokument_lesen': 'Document in chat (file upload)',
    'feld.AblaufArea.schritte.label': 'Steps',
    'feld.AblaufArea.schritte.hint': '1 to 45 steps, in order unless “next” says otherwise.',
    'feld.Ausloeser.art.label': 'Kind',
    'feld.Ausloeser.art.hint':
      'Button (direct action), AI (suggests), phrase (in the message), module (its answer starts it) host page (widget, brings start data) or page (offer below the greeting when the page matches).',
    'feld.Ausloeser.art.wahl.knopf': 'Button',
    'feld.Ausloeser.art.wahl.text': 'Phrase in the message',
    'feld.Ausloeser.wendungen.label': 'Phrases',
    'feld.Ausloeser.wendungen.hint':
      'For “phrase”: 1 to 10 phrases of 4 to 80 characters. If one occurs in the message (case does '
      + 'not matter), the workflow starts — no wildcards or patterns.',
    'feld.Ausloeser.art.wahl.agent': 'AI suggests',
    'feld.Ausloeser.art.wahl.modul': 'Answer of a module',
    'feld.Ausloeser.art.wahl.extern': 'Host page (widget)',
    'feld.Ausloeser.art.wahl.seite': 'Page (offer below the greeting)',
    'feld.Ausloeser.muster.label': 'Pages',
    'feld.Ausloeser.muster.hint':
      'Path patterns with * as wildcard, such as /mitmachen/* — if the page matches on opening, the widget offers the workflow below the greeting.',
    'feld.AblaufArea.start.label': 'Start data',
    'feld.AblaufArea.start.hint': 'What the host page (trigger “host page”) or the AI (trigger “AI suggests”: the fields are the arguments of its tool, then each needs a description) passes at the start: per field its name, type and whether it is required. In texts as {start.name}. Start data are input, never rights — ids reach read-only tools only from the host page.',
    'feld.StartFeld.name.label': 'Field name',
    'feld.StartFeld.name.hint': 'Lower-case letters, digits, underscore; in texts as {start.name}.',
    'feld.StartFeld.typ.label': 'Type',
    'feld.StartFeld.typ.hint': 'What the check accepts; anything else is rejected and the workflow does not start.',
    'feld.StartFeld.typ.wahl.text': 'Free text',
    'feld.StartFeld.typ.wahl.nodeid': 'Id of a WLO node',
    'feld.StartFeld.typ.wahl.zahl': 'Number',
    'feld.StartFeld.typ.wahl.ja_nein': 'Yes/no',
    'feld.StartFeld.pflicht.label': 'Required',
    'feld.StartFeld.pflicht.hint': 'Without this field the workflow does not start.',
    'feld.StartFeld.beschreibung.label': 'Description',
    'feld.StartFeld.beschreibung.hint': 'Per language (de, en): what the field means — also for the AI when the workflow is a tool.',
    'feld.StartFeld.max_zeichen.label': 'Maximum characters',
    'feld.StartFeld.max_zeichen.hint': 'Text only: longer texts are rejected. In texts {start.name} shows at most 200 characters.',
    'feld.Ausloeser.modus.label': 'Mode',
    'feld.Ausloeser.modus.hint': 'For “AI”: suggest — a button appears below the answer, the person starts. '
      + 'direct — the workflow starts by itself after the answer; only for workflows that write nothing.',
    'feld.Ausloeser.modus.wahl.vorschlagen': 'suggest',
    'feld.Ausloeser.modus.wahl.direkt': 'direct',
    'feld.Ausloeser.modul.label': 'Module',
    'feld.Ausloeser.modul.hint':
      'For “module”: its checked answer starts the workflow after its step with this module. '
      + 'The list offers the UI modules of the catalogue.',
    'feld.Ausloeser.wenn_teil.label': 'If part present',
    'feld.Ausloeser.wenn_teil.hint': 'Only start if this part is in the work item afterwards. Suggestions: the parts modules write.',
    'feld.Schritt.id.label': 'Id',
    'feld.Schritt.id.hint': 'Unique within the workflow; target of “next” and “on error”.',
    'feld.Schritt.typ.label': 'Kind',
    'feld.Schritt.typ.hint': 'Message, module, tool, branch, AI section, job (b-api/Kestra), page (guided tour) or end.',
    'feld.Schritt.typ.wahl.auftrag': 'Job (b-api)',
    'feld.Schritt.typ.wahl.seite': 'Page (guided tour)',
    'feld.Schritt.url.label': 'Target',
    'feld.Schritt.url.hint': 'Where the chip leads: the full https address of the page (e.g. https://wirlernenonline.de/mitmachen/) – also on another domain if it is on the trusted list. A path starting with / (e.g. /mitmachen/) opens the page on the host the chat is currently running on; only right when it is embedded on the target page itself.',
    'feld.Schritt.label.label': 'Caption',
    'feld.Schritt.label.hint': 'Text of the chip per language, such as “To the page”.',
    'feld.Schritt.ankunft.label': 'Arrival',
    'feld.Schritt.ankunft.hint':
      'Path patterns with *. Set: the workflow waits until the person is there. Empty: the chip is shown and it continues right away.',
    'feld.Schritt.abweichung.label': 'Hint on another page',
    'feld.Schritt.abweichung.hint':
      'Per language: if the person lands on another page while the step waits, this text appears with the same chip. Empty: nothing appears. Only with arrival.',
    'feld.Schritt.umsehen.label': 'Looking around',
    'feld.Schritt.umsehen.hint':
      'Pages where the person looks around at leisure (such as offers): there this text instead of the hint, with the same chip. Only with arrival.',
    'feld.Umsehen.muster.label': 'Pages',
    'feld.Umsehen.muster.hint': 'Path patterns with *, at most 10.',
    'feld.Umsehen.text.label': 'Wording',
    'feld.Umsehen.text.hint': 'Per language; German at least.',
    'feld.Schritt.flow.label': 'Kestra flow',
    'feld.Schritt.flow.hint':
      'Which Kestra flow the step starts. You can choose from the enabled flows (Workflows › “Enable '
      + 'Kestra flows”); the list says which one writes to the repository. A job needs the requirement '
      + '“WLO sign-in”; “Check status” fetches its result.',
    'feld.Schritt.flow.technik':
      'The flow runs in Kestra behind the b-api. With a sign-in the WLO MCP starts it — which flows '
      + 'the MCP actually starts is set there by WLO_BAPI_FLOWS.',
    'feld.Schritt.warten.label': 'While the job runs',
    'feld.Schritt.warten.hint':
      'Only for “job”. “Open”: the conversation goes on. “Locked”: until the job is done, the widget '
      + 'only accepts “Check status”, “Continue later” and “Cancel job”. “Continue later” lifts the '
      + 'lock for this session; “Check status” sets it again while the job is running.',
    'feld.Schritt.warten.wahl.frei': 'Open',
    'feld.Schritt.warten.wahl.gesperrt': 'Locked',
    'feld.Schritt.typ.wahl.agent': 'AI section',
    'feld.Schritt.agent.label': 'AI section',
    'feld.Schritt.agent.hint':
      'For “AI section”: the AI works with the person, only with these tools; “Continue workflow” '
      + 'moves on.',
    'feld.AgentSchritt.werkzeuge.label': 'Tools',
    'feld.AgentSchritt.werkzeuge.hint':
      '1 to 10: read-only WLO tools or UI modules the AI may use — never writing ones. '
      + 'The list offers what the check allows.',
    'feld.AgentSchritt.hinweis.label': 'Hint to the AI',
    'feld.AgentSchritt.hinweis.hint': 'Per language: what the AI should and should not do in this step.',
    'feld.AgentSchritt.ausgabe.label': 'Result part',
    'feld.AgentSchritt.ausgabe.hint':
      'Part that must exist before “Continue” moves on; if missing: “On error” or keep waiting. '
      + 'Suggestions: known parts — a new name may be typed.',
    'feld.AgentSchritt.zuege.label': 'Turns',
    'feld.AgentSchritt.zuege.hint':
      '1 to 20: then the AI asks the person to go on with “Continue workflow”.',
    'feld.AgentSchritt.vorgaben.label': 'Guidance for modules',
    'feld.AgentSchritt.vorgaben.hint':
      'Per language, at most 2000 characters: editorial knowledge for the modules of this step, e.g. how the structure draft should organise. Goes to the module\'s generator (before its general rules, not before the answer format); it only sees what the AI passes on — instructions to the AI belong in the hint.',
    'feld.AgentSchritt.startknopf.label': 'Start button',
    'feld.AgentSchritt.startknopf.hint':
      'Per language, at most 60 characters, no | and not starting with __: a quick reply when the step is entered (and when “Continue” came too early). Its text is sent to the AI as the person’s message.',
    'feld.AgentSchritt.vorbelegen.label': 'Prefill answers',
    'feld.AgentSchritt.vorbelegen.hint':
      'On: the answers of this run prefill the structure draft — scope becomes depth and breadth (compact 1/6, medium 2/10, detailed 3/12), level the educational level, topic the topic; purpose, audience, target or actual and notes go into the hints as lines. What the AI sets itself takes precedence.',
    'feld.AgentSchritt.feste_argumente.label': 'Fixed arguments',
    'feld.AgentSchritt.feste_argumente.hint':
      'One object per tool, e.g. ui_strukturentwurf → {"aus_dokument": true}: the server sets these arguments in every call of the tool in this step — unlike “Prefill answers”, the workflow takes precedence over the AI. They apply to new drafts, not when a draft is deepened or shown again (vorlage). Only tools of the step that are UI modules with a service, and only arguments from their schema (“Check” reports deviations).',
    'feld.Schritt.typ.wahl.nachricht': 'Message',
    'feld.Schritt.typ.wahl.modul': 'Module',
    'feld.Schritt.typ.wahl.werkzeug': 'Tool',
    'feld.Schritt.typ.wahl.verzweigung': 'Branch',
    'feld.Schritt.typ.wahl.ende': 'End',
    'feld.Schritt.text.label': 'Message text',
    'feld.Schritt.text.hint': 'Per language; for a module the sentence above it. {teil.name} or {teil.name.pfad} inserts a value from the case, {start.name} one of the start data (as text, shortened; if missing: —).',
    'feld.Schritt.modul.label': 'Module',
    'feld.Schritt.modul.hint': 'The UI module the step shows, e.g. ui_upload — from the modules of the catalogue.',
    'feld.Schritt.daten.label': 'Data',
    'feld.Schritt.daten.hint': 'What the module receives — one name and one value per row: a fixed text, a part of the work item or JSON. If the module takes the data as parameters (such as ui_upload), they are listed below with allowed values and “Check” reports unknown names and values; otherwise they are block data that “Check” compares with the module’s input.',
    'feld.Schritt.daten.technik': 'The document holds JSON: {"$teil": "name"} reads a part of the work item.',
    'feld.Schritt.werkzeug.label': 'Tool',
    'feld.Schritt.werkzeug.hint': 'A service of the chatbot (such as metadaten_lesen, bereitgestellt) or a WLO tool — a writing one only with approval. The list says for each entry what it is.',
    'feld.Schritt.argumente.label': 'Arguments',
    'feld.Schritt.argumente.hint': 'What the tool or the flow receives — one name and one value per row: a fixed text, a part of the work item or JSON. Below a row that reads from the work item, a sentence says what it reads.',
    'feld.Schritt.argumente.technik': 'The document holds JSON: {"$teil": "name"} inserts a part of the work item. A selection filters a list and extracts a field: {"$teil": "ablage", "liste": "inhalte", "wo": {"stand": "stored"}, "feld": "node_id"}. {"$sprache": true} (auftrag only, top level) becomes the language of the person (de/en).',
    'feld.Schritt.schreibt.label': 'Result as part',
    'feld.Schritt.schreibt.hint':
      'Name of the part the result is stored under. On a message with quick replies: the label of the chosen reply. Suggestions: known parts — a new name may be typed.',
    'feld.Schritt.freigabe.label': 'Approval (sentence above the preview)',
    'feld.Schritt.freigabe.hint':
      'Only for a writing WLO tool: the step shows this sentence and the server preview and waits until the person agrees. At least in German. Placeholders such as {teil.name} work here too.',
    'feld.Schritt.ausstieg.label': 'Exit from the workflow',
    'feld.Schritt.ausstieg.hint':
      'Tick if the person wants to continue without the workflow here. It then does not start again by itself (phrase, module, AI) — a button still starts it.',
    'feld.Schritt.repo_schreibt.label': 'Flow writes to the repository',
    'feld.Schritt.repo_schreibt.hint':
      'Switch on if the flow writes to WLO (metadata, collections …). The chatbot cannot see into the '
      + 'flow — this makes it visible to everyone, and the person is asked before the start (“Consent '
      + 'to the start”). The flow acts with the rights of the signed-in person.',
    'feld.Schritt.repo_schreibt.technik':
      'The repository vouches for the person (start via its proxy). Only steps with this mark are '
      + 'started by the WLO MCP; the flow must also be listed there in WLO_BAPI_FLOWS — by default '
      + 'only node-metadata-write. Without the mark the flow goes straight to the b-api.',
    'feld.Schritt.zustimmung.label': 'Consent to the start',
    'feld.Schritt.zustimmung.hint':
      'How the person consents to the start — only for a flow that writes to the repository. '
      + 'The default is the approval box.',
    'feld.Schritt.zustimmung.technik':
      'The upload click applies only to the metadata flow node-metadata-write. The nodes come from '
      + 'the part ablage (liste: inhalte); an upload step comes before.',
    'feld.Schritt.zustimmung.wahl.freigabe': 'Approval box',
    'feld.Schritt.zustimmung.wahl.upload': 'Upload click',
    'feld.Schritt.zustimmung.dazu.freigabe':
      'The person sees the list of contents and clicks “Approve”.',
    'feld.Schritt.zustimmung.dazu.upload':
      'The click “Store and index in WLO” is the consent — only for content that exactly this upload '
      + 'newly created in the same run, with the tick “Let WLO create metadata” and the same sign-in. '
      + 'If anything does not fit (other or existing content), the approval box comes after all.',
    'modell.Schritt.hint':
      'One step of the workflow. Its kind decides what it does and which fields it shows; without '
      + '“next”, the following step in the list comes next.',
    'modell.Schnellantwort.hint':
      'A button below the step’s text: the person taps it and the workflow continues at the target '
      + 'step.',
    'modell.TextAntwort.hint':
      'A button that counts as typed text — not a choice with its own target. The step takes it like '
      + 'any input in the text field.',
    'modell.Ausloeser.hint':
      'One way the workflow starts: a button, a suggestion by the AI, a typed phrase, the answer of a '
      + 'module, the host page or a page.',
    'modell.StartFeld.hint':
      'A value the workflow receives at the start (from the host page or from the AI). In a step’s '
      + 'text it is written as {start.name}.',
    'modell.AblaufTest.hint':
      'A test case: the workflow is run with these inputs — without AI, WLO or Kestra — and compared '
      + 'with what should hold afterwards.',
    'modell.TestEingabe.hint':
      'What the test case enters at a waiting step — exactly one of these, depending on the waiting '
      + 'point.',
    'feld.Schritt.dateien_holen.label': 'Fetch files',
    'feld.Schritt.dateien_holen.hint':
      'Up to three files of the result (their outputId), fetched on pick-up and checked like an upload. '
      + 'Their text is in the part under texte.<outputId> — e.g. volltext.texte.report.',
    'feld.Schritt.aufteilen.label': 'Split',
    'feld.Schritt.aufteilen.hint':
      'Send a long list in partial jobs (one after another, the next on each “Check status”, '
      + 'at most 20 parts). Not together with “Fetch files”.',
    'feld.Aufteilen.argument.label': 'Argument holding the list',
    'feld.Aufteilen.argument.hint': 'The name under “Arguments”, e.g. node_ids.',
    'feld.Aufteilen.hoechstens.label': 'At most per job',
    'feld.Aufteilen.hoechstens.hint': 'Entries per partial job (1 to 200).',
    'feld.Schritt.weiter.label': 'Next',
    'feld.Schritt.weiter.hint': 'Next step — or for a branch, rules (chosen is, part exists, compare value → target, otherwise last).',
    'feld.Schritt.optionen.label': 'Quick replies',
    'feld.Schritt.optionen.hint':
      'Up to 12 buttons under the text; each leads to a step. With them the step waits for the choice — leave “Next” empty.',
    'feld.Schritt.freitext.label': 'Free text',
    'feld.Schritt.freitext.hint':
      'Typed text counts as the answer here: it becomes a part, then the flow goes to the target. Without free text, typed text goes to the AI and the buttons stay.',
    'feld.Schritt.synonyme_im_satz.label': 'Synonyms within a sentence',
    'feld.Schritt.synonyme_im_satz.hint':
      'Only with free text: On: a synonym also matches as a whole word within a sentence (“from my curriculum”) — not negated in the same clause (“no curriculum”, “curriculum not”). If the sentence matches several options it is neither a choice nor free text: the hint without a hit appears. Off: a synonym only matches if the whole text is equal.',
    'feld.Schnellantwort.id.label': 'Id',
    'feld.Schnellantwort.id.hint': 'Lowercase letters, digits, underscore — a later branch checks it with “chosen is”.',
    'feld.Schnellantwort.label.label': 'Label',
    'feld.Schnellantwort.label.hint': 'Per language, at most 60 characters; German at least.',
    'feld.Schnellantwort.ziel.label': 'Target',
    'feld.Schnellantwort.ziel.hint': 'The step after this choice.',
    'feld.Schnellantwort.synonyme.label': 'Synonyms',
    'feld.Schnellantwort.synonyme.hint':
      'Words that make typed text hit this reply, even inside a sentence (case-insensitive, 3 to 60 characters each, at most 30). With synonyms the label also hits as part of a word; an exact hit comes first, then the first matching reply from the top — the order of the replies decides. Synonyms apply in every language: put English words in the same list.',
    'feld.Schnellantwort.verwirft.label': 'Discards parts',
    'feld.Schnellantwort.verwirft.hint':
      'Names of parts this choice removes from the record before going on — for example “document” on “Choose another”, so the old document does not silently carry on. Only parts the workflow knows (lowercase letters, digits, underscore; at most 10).',
    'feld.Schritt.kein_treffer.label': 'Hint without a hit',
    'feld.Schritt.kein_treffer.hint':
      'Per language: if typed text hits no quick reply, this text appears once with the same buttons. After that, typed text goes to the AI and the flow keeps waiting. Only with quick replies and without free text — except with “Synonyms within a sentence”: then it appears whenever a sentence matches several options. The text is shown as written, without placeholders.',
    'feld.Schritt.text_antworten.label': 'Replies as text',
    'feld.Schritt.text_antworten.hint':
      'Buttons after the quick replies that count as typed text (at most 3) — for example “I’m not sure”: first the hint without a hit, the second time the text goes to the AI (with “Ends on own text” the workflow ends). The label must not hit a quick reply. Only with quick replies and the hint without a hit, without free text.',
    'feld.TextAntwort.label.label': 'Label',
    'feld.TextAntwort.label.hint': 'Per language, at most 60 characters; German at least. A click sends it as the message.',
    'feld.Freitext.ziel.label': 'Target',
    'feld.Freitext.ziel.hint': 'The step after the typed text.',
    'feld.Freitext.schreibt.label': 'Writes part',
    'feld.Freitext.schreibt.hint': 'The name under which the text is kept in the case (lowercase letters, digits, underscore). Suggestions: known parts — a new name may be typed.',
    'feld.Schritt.bei_fehler.label': 'On error',
    'feld.Schritt.bei_fehler.hint': 'Step if data is missing or the tool returns nothing. “— none —”: the workflow then ends.',
    'feld.AblaufArea.tests.label': 'Test cases',
    'feld.AblaufArea.tests.hint': 'Test cases that “Run tests” plays through the real workflow — without AI, WLO and Kestra. They do not change the version of a running workflow.',
    'feld.AblaufTest.name.label': 'Case name',
    'feld.AblaufTest.name.hint': 'What the case stands for, e.g. “folder without subfolders”.',
    'feld.AblaufTest.teile.label': 'Parts before the start',
    'feld.AblaufTest.teile.hint': 'Part name → value, as if already in the work item (e.g. a draft under draft).',
    'feld.AblaufTest.werkzeuge.label': 'Tool results',
    'feld.AblaufTest.werkzeuge.hint': 'Step id → what the tool returns there; null = returns nothing (then “on error” applies). The test computes services without network itself; an entry here replaces that.',
    'feld.AblaufTest.eingaben.label': 'Inputs',
    'feld.AblaufTest.eingaben.hint': 'One input per waiting step, in the order of the run.',
    'feld.AblaufTest.erwartet.label': 'Expected',
    'feld.AblaufTest.erwartet.hint': 'What should hold after the inputs — only what is set is compared.',
    'feld.AblaufTest.angemeldet.label': 'Signed in',
    'feld.AblaufTest.angemeldet.hint': 'Off = not signed in: a workflow requiring sign-in does not start, jobs and approvals go to “on error”.',
    'feld.AblaufTest.ab.label': 'Start at',
    'feld.AblaufTest.ab.hint': 'Step where the case starts — like a module trigger after the answered module. “— none —” = from the first step.',
    'feld.AblaufTest.gewaehlt.label': 'Chosen',
    'feld.AblaufTest.gewaehlt.hint': 'The choice of the module after which the case starts (with “Start at”).',
    'feld.AblaufTest.seite.label': 'Page at start',
    'feld.AblaufTest.seite.hint': 'Which page the person is on (for conditions “page” and the arrival).',
    'feld.AblaufTest.start.label': 'Start data',
    'feld.AblaufTest.start.hint': 'As from the host page or the AI (see origin) — they go through the same check as in operation.',
    'feld.AblaufTest.quelle.label': 'Origin of the start data',
    'feld.AblaufTest.quelle.hint': 'Host page (trigger “host page”; ids may reach read-only tools) or AI (trigger “AI suggests”; without these rights) — as in operation.',
    'feld.AblaufTest.quelle.wahl.gastseite': 'Host page',
    'feld.AblaufTest.quelle.wahl.ki': 'AI',
    'feld.TestErwartung.status.wahl.nicht_gestartet': 'not started',
    'feld.TestEingabe.bei.label': 'At step',
    'feld.TestEingabe.bei.hint': 'The step the run then waits at.',
    'feld.TestEingabe.antwort.label': 'Module answer',
    'feld.TestEingabe.antwort.hint': 'The answer data, e.g. {"gewaehlt": ["a"]} for a choice box.',
    'feld.TestEingabe.ergebnis.label': 'Result',
    'feld.TestEingabe.ergebnis.hint': 'What a job or a redeemed approval returns. A job returns {"outputs": {…}, "dateien": [...], "texte": {…}} — later steps read e.g. pfad outputs.x or texte.<id>.',
    'feld.TestEingabe.fehler.label': 'Failed',
    'feld.TestEingabe.fehler.hint': 'The job failed or the server rejects the approval.',
    'feld.TestEingabe.freigabe.label': 'Approval',
    'feld.TestEingabe.freigabe.hint': 'The person’s answer to the preview of a writing step.',
    'feld.TestEingabe.freigabe.wahl.ja': 'Yes',
    'feld.TestEingabe.freigabe.wahl.nein': 'No',
    'feld.TestEingabe.option.label': 'Quick reply',
    'feld.TestEingabe.option.hint': 'The id of the quick reply the person picks.',
    'feld.TestEingabe.text.label': 'Typed text',
    'feld.TestEingabe.text.hint': 'What the person types — equal to a label it is that choice, otherwise free text.',
    'feld.TestEingabe.seite.label': 'Page',
    'feld.TestEingabe.seite.hint': 'Which page the person arrives on (at a waiting “page” step).',
    'feld.TestEingabe.teile.label': 'Parts from the AI',
    'feld.TestEingabe.teile.hint': 'What the AI leaves at an AI step (part name → value).',
    'feld.TestErwartung.weg.label': 'Path',
    'feld.TestErwartung.weg.hint': 'The visited steps in exactly this order.',
    'feld.TestErwartung.status.label': 'Run status',
    'feld.TestErwartung.status.hint': 'How the run stands at the end.',
    'feld.TestErwartung.status.wahl.fertig': 'finished',
    'feld.TestErwartung.status.wahl.fehler': 'ended with an error',
    'feld.TestErwartung.status.wahl.wartet_person': 'waits for the person',
    'feld.TestErwartung.status.wahl.wartet_ki': 'waits for the AI',
    'feld.TestErwartung.status.wahl.wartet_auftrag': 'waits for a job',
    'feld.TestErwartung.status.wahl.wartet_freigabe': 'waits for an approval',
    'feld.TestErwartung.status.wahl.wartet_wahl': 'waits for a choice',
    'feld.TestErwartung.status.wahl.wartet_seite': 'waits for a page change',
    'feld.TestErwartung.ende.label': 'End',
    'feld.TestErwartung.ende.hint': 'The step the run stands at last.',
    'feld.TestErwartung.teile.label': 'Parts at the end',
    'feld.TestErwartung.teile.hint': 'Part names that must exist at the end.',
  },
};
