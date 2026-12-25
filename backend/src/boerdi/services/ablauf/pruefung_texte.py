"""Die Befundtexte der Ablauf-Prüfung (aus ``pruefung`` gelöst, Querschnitts-Review 2026-11-06,
Q4) — Deutsch und Englisch, der Sprache des Studios folgend.
"""

from __future__ import annotations

from typing import Any, Final

_T: Final[dict[str, dict[str, str]]] = {
    "anzahl": {"de": "1 bis {max} Schritte erwartet, {n} gefunden",
               "en": "1 to {max} steps expected, {n} found"},
    "doppelt": {"de": "Schritt-IDs doppelt: {ids}", "en": "Duplicate step ids: {ids}"},
    "optionen_anzahl": {"de": "Schritt {s}: höchstens {max} Schnellantworten",
                        "en": "Step {s}: at most {max} quick replies"},
    "wahl_platzhalter": {"de": "Schritt {s}: {{wahl.{n}}} — diesen Teil schreibt kein Schritt "
                               "mit Schnellantworten",
                         "en": "Step {s}: {{wahl.{n}}} — no step with quick replies writes this "
                               "part"},
    "seite_hinweis_ohne_ankunft": {"de": "Schritt {s}: abweichung und umsehen wirken nur mit "
                                         "ankunft (der Schritt wartet sonst nicht)",
                                   "en": "Step {s}: abweichung and umsehen only work with ankunft "
                                         "(otherwise the step does not wait)"},
    "seite_abweichung_text": {"de": "Schritt {s}: abweichung braucht einen deutschen Text",
                              "en": "Step {s}: abweichung needs a German text"},
    "seite_hinweis_platzhalter": {"de": "Schritt {s}: in abweichung und umsehen gibt es keine "
                                        "Platzhalter",
                                  "en": "Step {s}: abweichung and umsehen take no placeholders"},
    "seite_umsehen_ankunft": {"de": "Schritt {s}: ein Muster von umsehen trifft schon die ankunft "
                                    "— dort geht der Lauf weiter, der Text käme nie",
                              "en": "Step {s}: an umsehen pattern already hits ankunft — the "
                                    "run continues there, the text would never show"},
    "seite_umsehen_text": {"de": "Schritt {s}: umsehen braucht Seiten und einen deutschen Text",
                           "en": "Step {s}: umsehen needs pages and a German text"},
    "kein_treffer_platzhalter": {"de": "Schritt {s}: im Hinweis ohne Treffer gibt es keine "
                                       "Platzhalter",
                                 "en": "Step {s}: the hint without a hit takes no placeholders"},
    "text_antworten": {"de": "Schritt {s}: text_antworten brauchen Schnellantworten, keinen "
                             "Freitext, den Hinweis kein_treffer und einen deutschen Text, und "
                             "sie treffen keine Option",
                       "en": "Step {s}: text_antworten need quick replies, no free text, the "
                             "kein_treffer hint and a German text, and they match no option"},
    # MS-3 (Plan 2026-12-16): Mehrfachauswahl
    "mehrfach_optionen": {"de": "Schritt {s}: Mehrfachauswahl gibt es nur an einer nachricht mit "
                                "{min} bis {max} Schnellantworten (sie fragt mit ui_entscheidung)",
                          "en": "Step {s}: multiple choice only works on a nachricht with {min} to "
                                "{max} quick replies (it asks with ui_entscheidung)"},
    "mehrfach_text": {"de": "Schritt {s}: bei Mehrfachauswahl ist der Text die Frage des "
                            "Auswahlfelds — höchstens {max} Zeichen",
                      "en": "Step {s}: with multiple choice the text is the question of the "
                            "choice field — at most {max} characters"},
    "mehrfach_ziel": {"de": "Schritt {s}: bei Mehrfachauswahl führen alle Schnellantworten zum "
                            "selben Ziel (der Knopf „Antworten“ schließt für alle ab)",
                      "en": "Step {s}: with multiple choice all quick replies lead to the same "
                            "target (the “Answer” button completes them all)"},
    "mehrfach_schreibend": {"de": "Schritt {s}: eine Mehrfachauswahl führt ohne Halt zu {z}, der "
                                  "ins Repositorium schreibt — ihr Knopf „Antworten“ ist keine "
                                  "Zustimmung; setze eine Frage mit klarer Folge dazwischen",
                            "en": "Step {s}: a multiple choice leads straight to {z}, which writes "
                                  "to the repository — its “Answer” button is no consent; put a "
                                  "question with a clear outcome in between"},
    "mehrfach_verwirft": {"de": "Schritt {s}: bei Mehrfachauswahl verwirft keine Schnellantwort "
                                "Teile",
                          "en": "Step {s}: with multiple choice no quick reply discards parts"},
    "kein_treffer": {"de": "Schritt {s}: kein_treffer braucht Schnellantworten, keinen Freitext "
                           "(außer mit synonyme_im_satz) und einen deutschen Text",
                     "en": "Step {s}: kein_treffer needs quick replies, no free text (unless "
                           "synonyme_im_satz) and a German text"},
    "auftrag_synonym": {"de": "Schritt {s}: die Antwort {o} führt zu einem Flow, der ins "
                              "Repositorium schreibt — ohne Synonym: ein getipptes Teilwort "
                              "(„nicht erzeugen“) gälte sonst als Zustimmung",
                        "en": "Step {s}: the answer {o} leads to a flow that writes to the "
                              "repository — without a synonym: a typed partial word (“do not "
                              "create”) would otherwise count as consent"},
    "knopf_nichtssagend": {"de": "Schritt {s}: der Knopf „{l}“ ({o}) sagt nicht, was geschieht — "
                                 "er steht vor {z}, der ins Repositorium schreibt; nenne die "
                                 "Folge (etwa „In edu-sharing ablegen und erschließen“)",
                           "en": "Step {s}: the button “{l}” ({o}) does not say what happens — "
                                 "it comes before {z}, which writes to the repository; name the "
                                 "outcome (such as “Store in edu-sharing and enrich”)"},
    "optionen_doppelt": {"de": "Schritt {s}: Kennungen der Schnellantworten doppelt: {ids}",
                         "en": "Step {s}: duplicate quick reply ids: {ids}"},
    "optionen_label_doppelt": {"de": "Schritt {s}: Schnellantworten gleich beschriftet: {l}",
                               "en": "Step {s}: quick replies with the same label: {l}"},
    "optionen_label": {"de": "Schritt {s}: Schnellantwort {o} braucht eine Beschriftung "
                             "(mindestens auf Deutsch)",
                       "en": "Step {s}: quick reply {o} needs a label (at least in German)"},
    "verweis_teil": {"de": "Schritt {s}: liest den Teil {t} — den schreibt kein Schritt und kein "
                           "Modul",
                     "en": "Step {s}: reads the part {t} — no step or module writes it"},
    "verweis_text": {"de": "Schritt {s}: Pfad oder Auswahl im Teil {t} — der Teil ist Text, darin "
                           "findet der Lauf keine Stelle",
                     "en": "Step {s}: path or selection in the part {t} — the part is text, the "
                           "run finds no field in it"},
    "dienst_auswahl": {"de": "Schritt {s}: das Argument {a} ist eine Auswahl (eine Liste), der "
                             "Dienst {w} erwartet dort ein Objekt — einen ganzen Teil oder pfad "
                             "nehmen",
                       "en": "Step {s}: argument {a} is a selection (a list); the service {w} "
                             "expects an object there — use a whole part or pfad"},
    "auswahl_einzeln": {"de": "Schritt {s}: das Argument {a} von {w} nimmt einen einzelnen Wert, "
                              "eine Auswahl ergibt eine Liste — pfad nehmen",
                        "en": "Step {s}: argument {a} of {w} takes a single value, a selection "
                              "yields a list — use pfad"},
    "auswahl_liste": {"de": "Schritt {s}: die Auswahl im Teil {t} sucht die Liste {l} — der Teil "
                            "trägt {k}",
                      "en": "Step {s}: the selection in the part {t} looks for the list {l} — the "
                            "part has {k}"},
    "verweis_typ": {"de": "Schritt {s}: der Teil {t} hat den Typ {i}, erwartet ist {e}",
                    "en": "Step {s}: the part {t} has type {i}, expected is {e}"},
    "verweis_spaeter": {"de": "Schritt {s}: liest den Teil {t}, den der Ablauf erst nach diesem "
                              "Schritt schreibt — er kommt nur aus einem früheren Gespräch",
                        "en": "Step {s}: reads the part {t}, which the workflow only writes after "
                              "this step — it can only come from an earlier conversation"},
    "verweis_gespraech": {"de": "Schritt {s}: liest den Teil {t}, den der Ablauf nicht selbst "
                                "schreibt — er muss aus dem Gespräch im Vorgang liegen, sonst "
                                "scheitert der Schritt (Bei Fehler, falls gesetzt)",
                          "en": "Step {s}: reads the part {t}, which the workflow does not write "
                                "itself — it must come from the conversation, otherwise the step "
                                "fails (on error, if set)"},
    "verweis_form": {"de": "Schritt {s}: Verweis auf {t} hat keine gültige Form ($teil mit pfad "
                           "oder mit liste/wo/feld)",
                     "en": "Step {s}: reference to {t} is malformed ($teil with pfad or with "
                           "liste/wo/feld)"},
    "daten_auswahl": {"de": "Schritt {s}: eine Auswahl ergibt eine Liste, Moduldaten sind ein "
                            "Objekt — die Auswahl unter einem Feld eintragen",
                      "en": "Step {s}: a selection yields a list, module data is an object — put "
                            "the selection under a field"},
    "auswahl_form": {"de": "Schritt {s}: Auswahl aus {t} — ungültig: {f}",
                     "en": "Step {s}: selection from {t} — invalid: {f}"},
    "platzhalter_form": {"de": "Schritt {s}: Platzhalter {p} hat keine gültige Form "
                               "({{teil.name}}, {{teil.name.pfad}} oder {{start.feld}})",
                         "en": "Step {s}: placeholder {p} is malformed "
                               "({{teil.name}}, {{teil.name.pfad}} or {{start.feld}})"},
    "platzhalter_start": {"de": "Schritt {s}: Platzhalter {p} — kein Feld der Startdaten heißt {t}",
                          "en": "Step {s}: placeholder {p} — no start data field is called {t}"},
    "auftrag_rueckfrage": {"de": "Schritt {s}: der Flow schreibt ins Repositorium — direkt davor "
                                 "gehört auf jedem Weg eine Rückfrage an die Person (eine Wahl, "
                                 "deren Antwort zu ihm führt, oder eine Freigabe)",
                           "en": "Step {s}: the flow writes to the repository — on every path a "
                                 "question to the person must come directly before it (a choice "
                                 "leading to it, or an approval)"},
    # Plan 2026-11-20, P3: der Upload-Klick als Zustimmung braucht seine Quelle
    # Review P3, Befund 1: nur am Metadaten-Flow
    "zustimmung_upload": {
        "de": "Schritt {s}: „Zustimmung durch den Upload“ gilt nur für den Metadaten-Flow "
              "(node-metadata-write) mit „Flow schreibt ins Repositorium“, mit den Knoten aus dem "
              "Teil ablage (liste: inhalte) und einem Upload-Schritt (ui_upload) davor",
        "en": "Step {s}: “consent by the upload” only works for the metadata flow "
              "(node-metadata-write) with “flow writes to the repository”, with the nodes from "
              "the part ablage (liste: inhalte) and an upload step (ui_upload) before it"},
    # Review P3, Befund 6: der Nachweis der Zustimmung durch den Upload
    "ablage_reserviert": {
        "de": "Schritt {s}: nur der Server schreibt beim Ablegen in WLO den Teil {t} — kein "
              "Schritt darf ihn füllen",
        "en": "Step {s}: only the server writes the part {t} when storing in WLO — no step may "
              "fill it"},
    # Paket K, Review A4/A7: ein bekannt schreibender Flow ohne Vermerk ginge den Direktweg
    "auftrag_repo_schreibt": {
        "de": "Schritt {s}: der Flow {f} schreibt ins Repositorium — der Schritt braucht "
              "„schreibt ins Repositorium“ (repo_schreibt); nur dann startet ihn der WLO-MCP mit "
              "der Anmeldung der Person",
        "en": "Step {s}: the flow {f} writes to the repository — the step needs “writes to the "
              "repository” (repo_schreibt); only then does the WLO MCP start it with the person's "
              "sign-in"},
    "direkt_nur_agent": {"de": "Auslöser {a}: modus direkt gibt es nur am Auslöser agent",
                         "en": "Trigger {a}: mode direkt exists only for the trigger agent"},
    "direkt_schreibt": {"de": "Auslöser agent mit modus direkt: der Ablauf schreibt (Werkzeug "
                              "oder Auftrag ohne Rückfrage direkt davor) — er startet daher nie "
                              "direkt, die KI schlägt ihn per Knopf vor",
                        "en": "Trigger agent with mode direkt: the workflow writes (tool, or job "
                              "without a question directly before it) — so it never starts "
                              "directly, the AI offers a button"},
    "start_doppelt": {"de": "Startdaten: Feld doppelt: {f}",
                      "en": "Start data: duplicate field: {f}"},
    "start_pflicht_ausloeser": {"de": "Auslöser {a} startet nie: Pflichtfelder in den Startdaten "
                                      "kommen nur von der Gastseite oder der KI",
                                "en": "Trigger {a} never starts: required start data fields only "
                                      "come from the host page or the AI"},
    "start_feld": {"de": "Schritt {s}: Verweis auf start.{f} — kein Feld der Startdaten heißt {f}",
                   "en": "Step {s}: reference to start.{f} — no start data field is called {f}"},
    "start_auftrag": {"de": "Schritt {s}: Startdaten der Gastseite gehen ohne Rückfrage in den "
                            "Auftrag — eine Wahl oder ein Modul davor zeigt sie der Person erst",
                      "en": "Step {s}: start data from the host page go into the job without a "
                            "check-back — a choice or a module before it shows them to the person "
                            "first"},
    "start_reserviert": {"de": "Schritt {s}: der Teil start ist für die Startdaten reserviert",
                         "en": "Step {s}: the part start is reserved for the start data"},
    "start_pflicht": {"de": "Pflichtfelder in den Startdaten brauchen den Auslöser extern "
                            "(Gastseite) oder agent (KI) — sonst startet der Ablauf nie",
                      "en": "Required start data fields need the trigger extern (host page) or "
                            "agent (AI) — otherwise the workflow never starts"},
    "agent_zu_viele": {"de": "{n} aktive Abläufe schlägt die KI vor — ein Zug bekommt höchstens "
                             "{m} als Werkzeug, die übrigen bietet er nie an",
                       "en": "{n} active workflows are suggested by the AI — a turn gets at most "
                             "{m} as tools, it never offers the others"},
    "start_beschreibung": {"de": "Startdaten: Feld {f} ohne Beschreibung — mit dem Auslöser agent "
                                 "ist sie die Anleitung für die KI",
                           "en": "Start data: field {f} has no description — with the trigger "
                                 "agent it is the instruction for the AI"},
    "platzhalter_teil": {"de": "Schritt {s}: Platzhalter {p} — kein Schritt und kein Modul "
                               "schreibt den Teil {t}",
                         "en": "Step {s}: placeholder {p} — no step or module writes the part "
                               "{t}"},
    "platzhalter_spaeter": {"de": "Schritt {s}: Platzhalter {p} — der Teil {t} entsteht erst "
                                  "nach diesem Schritt",
                            "en": "Step {s}: placeholder {p} — the part {t} is only created "
                                  "after this step"},
    "wert_allein": {"de": "Schritt {s}: wenn_wert steht allein — nicht zusammen mit wenn_teil "
                          "oder wenn_gewaehlt",
                    "en": "Step {s}: wenn_wert stands alone — not together with wenn_teil or "
                          "wenn_gewaehlt"},
    "wert_quelle": {"de": "Schritt {s}: Quelle {q} — erwartet teil.<name> oder "
                          "teil.<name>.<pfad>",
                    "en": "Step {s}: source {q} — expected teil.<name> or teil.<name>.<pfad>"},
    "wert_teil": {"de": "Schritt {s}: Quelle {q} — kein Schritt und kein Modul schreibt den Teil "
                        "{t}",
                  "en": "Step {s}: source {q} — no step or module writes the part {t}"},
    "wert_spaeter": {"de": "Schritt {s}: Quelle {q} — der Teil {t} entsteht erst nach diesem "
                           "Schritt",
                     "en": "Step {s}: source {q} — the part {t} is only created after this "
                           "step"},
    "wert_fehlt": {"de": "Schritt {s}: der Vergleich {v} braucht einen Wert",
                   "en": "Step {s}: the comparison {v} needs a value"},
    "wert_ohne": {"de": "Schritt {s}: der Vergleich {v} prüft ohne Wert — Wert leer lassen",
                  "en": "Step {s}: the comparison {v} checks without a value — leave it empty"},
    "wert_zahl": {"de": "Schritt {s}: der Vergleich {v} braucht eine Zahl als Wert",
                  "en": "Step {s}: the comparison {v} needs a number as value"},
    "wert_stelle": {"de": "Schritt {s}: Wert {w} — eine Stelle als Wert heißt {{teil.<name>}} "
                          "oder {{teil.<name>.<pfad>}}",
                    "en": "Step {s}: value {w} — a location as value reads {{teil.<name>}} or "
                          "{{teil.<name>.<pfad>}}"},
    "verwirft": {"de": "Schritt {s}: Antwort {o} verwirft den Teil {t}, den der Ablauf nicht "
                        "kennt (kein Schritt schreibt ihn, oder es sind Startdaten)",
                 "en": "Step {s}: answer {o} discards part {t}, which the workflow does not know "
                       "(no step writes it, or it is the start data)"},
    "verwirft_repo": {"de": "Schritt {s}: Antwort {o} darf den Teil {t} nicht verwerfen — er "
                             "verweist auf Knoten im Repositorium",
                      "en": "Step {s}: answer {o} must not discard part {t} — it points to nodes "
                            "in the repository"},
    "platzhalter_label": {"de": "Schritt {s}: in Beschriftungen von Schnellantworten wirken "
                                "Platzhalter nicht",
                          "en": "Step {s}: placeholders do not work in quick reply labels"},
    "wahl_typ": {"de": "Schritt {s}: Schnellantworten und Freitext gibt es nur an nachricht und "
                       "modul",
                 "en": "Step {s}: quick replies and free text only exist on nachricht and modul"},
    "wahl_weiter": {"de": "Schritt {s}: mit Schnellantworten entscheidet die Wahl — weiter "
                          "bleibt leer",
                    "en": "Step {s}: with quick replies the choice decides — leave weiter "
                          "empty"},
    "wahl_abfragend": {"de": "Schritt {s}: das Modul {m} ist abfragend und wartet selbst auf die "
                             "Antwort — keine Schnellantworten daneben",
                       "en": "Step {s}: module {m} asks and waits for its own answer — no quick "
                             "replies next to it"},
    "text": {"de": "Schritt {s}: Text (de) fehlt", "en": "Step {s}: text (de) missing"},
    "modul": {"de": "Schritt {s}: Modul {m!r} gibt es nicht",
              "en": "Step {s}: module {m!r} does not exist"},
    "daten": {"de": "Schritt {s}: Daten passen nicht zum Modul {m} ({f})",
              "en": "Step {s}: data do not fit module {m} ({f})"},
    "modul_feld": {"de": "Schritt {s}: Modul {m} kennt das Feld {a} nicht (erlaubt: {e}; "
                         "Grenzen und Schalter setzt das System)",
                   "en": "Step {s}: module {m} does not know the field {a} (allowed: {e}; "
                         "limits and switches are set by the system)"},
    "modul_feld_fehlt": {"de": "Schritt {s}: Modul {m} braucht das Feld {a}",
                         "en": "Step {s}: module {m} needs the field {a}"},
    "dienst_daten_wert": {"de": "Schritt {s}: Modul {m}, Feld {a} — der Wert passt nicht "
                                "(erwartet: {e})",
                          "en": "Step {s}: module {m}, field {a} — the value does not fit "
                                "(expected: {e})"},
    # Review P5/P6, NIT 7: Stücke von {e} bei einer Liste
    "erwartet_liste": {"de": "Liste: {w}", "en": "list: {w}"},
    "erwartet_anzahl": {"de": "{n} Einträge", "en": "{n} entries"},
    "erwartet_mindestens": {"de": "mindestens {n} Einträge", "en": "at least {n} entries"},
    "erwartet_hoechstens": {"de": "höchstens {n} Einträge", "en": "at most {n} entries"},
    # Zweites Review P4–P6, NIT 5: Einzahl und Typen in Worten statt JSON-Schema-Namen
    "erwartet_mindestens_1": {"de": "mindestens 1 Eintrag", "en": "at least 1 entry"},
    "erwartet_hoechstens_1": {"de": "höchstens 1 Eintrag", "en": "at most 1 entry"},
    "erwartet_text_max": {"de": "Text ≤ {n} Zeichen", "en": "text ≤ {n} characters"},
    "typ_boolean": {"de": "Wahrheitswert (true/false)", "en": "true/false"},
    "typ_string": {"de": "Text", "en": "text"},
    "typ_integer": {"de": "ganze Zahl", "en": "whole number"},
    "typ_number": {"de": "Zahl", "en": "number"},
    "typ_object": {"de": "Objekt", "en": "object"},
    "typ_array": {"de": "Liste", "en": "list"},
    "typ_null": {"de": "leer (null)", "en": "empty (null)"},
    "erwartet_ohne_doppelte": {"de": "ohne Doppelte", "en": "no duplicates"},
    "erwartet_oder": {"de": "oder", "en": "or"},
    "schreibend": {"de": "Schritt {s}: Werkzeug {w} ist schreibend — das geht nur in einem "
                         "werkzeug-Schritt mit Freigabe, mit einem bestätigbaren WLO-Werkzeug, das "
                         "nicht löscht",
                   "en": "Step {s}: tool {w} writes — only possible in a werkzeug step with "
                         "approval, with a confirmable WLO tool that does not delete"},
    "schluessel_fest": {"de": "Schritt {s}: argumente dürfen keinen Schlüssel tragen ({f}) — den "
                              "setzt nur die Freigabe der Person",
                        "en": "Step {s}: arguments must not carry a key ({f}) — only the person's "
                              "approval sets it"},
    "freigabe_typ": {"de": "Schritt {s}: freigabe gibt es nur an einem werkzeug-Schritt",
                     "en": "Step {s}: freigabe only exists on a werkzeug step"},
    "freigabe_fehlt": {"de": "Schritt {s}: das schreibende Werkzeug {w} braucht eine Freigabe (der "
                             "Satz über der Vorschau, mindestens auf Deutsch)",
                       "en": "Step {s}: the writing tool {w} needs an approval (the sentence above "
                             "the preview, at least in German)"},
    "freigabe_lesend": {"de": "Schritt {s}: eine Freigabe gibt es nur an einem schreibenden "
                              "Werkzeug ({w} schreibt nicht)",
                        "en": "Step {s}: an approval only exists on a writing tool ({w} does not "
                              "write)"},
    "freigabe_anmeldung": {"de": "Schreibende Schritte brauchen die Voraussetzung Anmeldung",
                           "en": "Writing steps need the requirement sign-in"},
    "werkzeug": {"de": "Schritt {s}: Werkzeug {w!r} ist unbekannt",
                 "en": "Step {s}: tool {w!r} is unknown"},
    "dienst_argument": {"de": "Schritt {s}: Dienst {w} kennt das Argument {a} nicht "
                              "(erwartet: {e})",
                        "en": "Step {s}: service {w} does not know the argument {a} (expected: "
                              "{e})"},
    "dienst_argument_fehlt": {"de": "Schritt {s}: Dienst {w} braucht das Argument {a}",
                              "en": "Step {s}: service {w} needs the argument {a}"},
    "mcp_teil": {"de": "Schritt {s}: lesende WLO-Werkzeuge bekommen keine Teile des Vorgangs — "
                       "nur eine Kennung aus den Startdaten (Feld vom Typ Knoten-Kennung, als "
                       "ganzes Argument, mit dem Auslöser Gastseite)",
                 "en": "Step {s}: read-only WLO tools get no parts of the work item — only an id "
                       "from the start data (field of type node id, as a whole argument, "
                       "with the trigger host page)"},
    "teil": {"de": "Schritt {s}: Teil {t!r} hat keine gültige Form",
             "en": "Step {s}: part {t!r} has no valid form"},
    "dateien_holen": {"de": "Schritt {s}: dateien_holen gibt es nur an einem Auftragsschritt",
                      "en": "Step {s}: dateien_holen only exists on a job step"},
    "pfad": {"de": "Schritt {s}: Pfad {p!r} in Teil {t!r} hat keine gültige Form "
                   "(höchstens acht Glieder mit Punkt getrennt, je 1 bis 64 Zeichen aus A–Z, "
                   "a–z, 0–9, _ und -)",
             "en": "Step {s}: path {p!r} in part {t!r} has no valid form "
                   "(at most eight segments separated by dots, each 1 to 64 characters from "
                   "A–Z, a–z, 0–9, _ and -)"},
    "argumente_ganz": {"de": "Schritt {s}: argumente können kein ganzer Verweis sein — nur die "
                             "einzelnen Werte (ein ganzer Verweis geht nur bei daten)",
                       "en": "Step {s}: arguments cannot be a whole reference — only the single "
                             "values (a whole reference only works for data)"},
    "zu_tief": {"de": "Schritt {s}: Verweis auf Teil {t!r} liegt tiefer als {max} Ebenen — der "
                      "Lauf setzt ihn nicht ein",
                "en": "Step {s}: reference to part {t!r} is nested deeper than {max} levels — "
                      "the run does not fill it in"},
    "regeln_fehlen": {"de": "Schritt {s}: Verzweigung braucht Regeln (Liste unter weiter)",
                      "en": "Step {s}: branch needs rules (a list under next)"},
    "regeln_falsch": {"de": "Schritt {s}: Regeln unter weiter gibt es nur bei einer Verzweigung",
                      "en": "Step {s}: rules under next only exist for a branch"},
    "regel_dann": {"de": "Schritt {s}: jede Regel braucht entweder Bedingung und dann oder sonst",
                   "en": "Step {s}: each rule needs either a condition with then, or else (sonst)"},
    "sonst": {"de": "Schritt {s}: Verzweigung ohne sonst als letzte Regel",
              "en": "Step {s}: branch without sonst as the last rule"},
    "ziel": {"de": "Schritt {s}: Ziel {z!r} gibt es nicht",
             "en": "Step {s}: target {z!r} does not exist"},
    # Plan 2026-12-11 (Tour-Rückbau): Startchips der Begrüßung und Seiten-Knöpfe
    "startchip_aus": {"de": "Als Startchip angeboten ({wo}), der Ablauf ist aber aus — der Chip "
                            "erscheint erst, wenn er eingeschaltet ist.",
                      "en": "Offered as a start chip ({wo}), but the workflow is switched off — "
                            "the chip only appears once it is switched on."},
    "startchip_ohne_knopf": {"de": "Als Startchip angeboten ({wo}), aber ohne Auslöser knopf, "
                                   "agent oder seite — der Chip startet ihn nicht und erscheint "
                                   "nicht.",
                             "en": "Offered as a start chip ({wo}), but without a knopf, agent or "
                                   "seite trigger — the chip cannot start it and does not appear."},
    "startchip_pflicht": {"de": "Als Startchip angeboten ({wo}), aber mit Pflichtfeldern in den "
                                "Startdaten — ein Chip bringt keine Daten, er erscheint nicht.",
                          "en": "Offered as a start chip ({wo}), but with required start fields — "
                                "a chip brings no data, so it does not appear."},
    "startchip_voraussetzung": {"de": "Als Startchip angeboten ({wo}), aber {grund} — der Chip "
                                      "erscheint nicht.",
                                "en": "Offered as a start chip ({wo}), but {grund} — the chip "
                                      "does not appear."},
    # Gründe aus ``ausloeser.fehlt`` außer der Anmeldung (die zeigt den Chip; der Start sagt es)
    "startchip_grund_dokument_lesen": {"de": "das Lesen von Dokumenten ist im Studio aus",
                                       "en": "reading documents is switched off in the Studio"},
    "startchip_grund_server": {"de": "der angebundene MCP-Server führt ein Werkzeug des Ablaufs "
                                     "nicht",
                               "en": "the connected MCP server lacks a tool of the workflow"},
    "startchip_grund_unbekannt": {"de": "eine Voraussetzung ist unbekannt",
                                  "en": "a precondition is unknown"},
    "startchip_ort_begruessung": {"de": "Begrüßung", "en": "welcome"},
    "startchip_ort_seite": {"de": "Seiten-Pill {art}", "en": "page pill {art}"},
    "wendung_doppelt": {"de": "Die Wendung „{w}“ überschneidet sich mit: {andere} — es gilt die "
                               "längere Wendung, bei gleicher Länge der Ablauf mit der kleinsten "
                               "Kennung",
                        "en": "The phrase “{w}” overlaps with: {andere} — the longer phrase wins, "
                              "with equal length the workflow with the smallest id"},
    "startknopf_zeichen": {"de": "Schritt {s}: der Startknopf darf kein | enthalten und nicht "
                                 "mit __ beginnen (er erschiene sonst nicht)",
                           "en": "Step {s}: the start button must not contain | or start with __ "
                                 "(it would not appear)"},
    "ende": {"de": "Kein Schritt ende — der Lauf hätte kein Ende",
             "en": "No end step — the run would never end"},
    "auslaufen": {"de": "Schritt {s}: der Lauf liefe ohne Ende aus (letzter Schritt ohne weiter)",
                  "en": "Step {s}: the run would stop without an end step (last step, no next)"},
    "unerreichbar": {"de": "Schritt {s}: nicht erreichbar", "en": "Step {s}: unreachable"},
    "schleife": {"de": "Schleife ohne wartenden Schritt — der Treiber käme nicht zum Halt",
                 "en": "Loop without a waiting step — the driver would never stop"},
    "zu_lang": {"de": "Ab Schritt {s} mehr als {max} Schritte ohne Halt",
                "en": "From step {s} more than {max} steps without a stop"},
    "voraussetzung": {"de": "Voraussetzung {v!r} gibt es nicht",
                      "en": "Requirement {v!r} does not exist"},
    "ausloeser": {"de": "Auslöser modul: Modul {m!r} gibt es nicht",
                  "en": "Trigger module: module {m!r} does not exist"},
    "wendung": {"de": "Auslöser text: 1 bis {max} Wendungen mit je 4 bis 80 Zeichen erwartet",
                "en": "Trigger text: 1 to {max} phrases of 4 to 80 characters each expected"},
    "modul_schritt": {"de": "Auslöser modul: kein Schritt mit diesem Modul {m!r} (gefolgt von "
                            "einem weiteren)",
                      "en": "Trigger module: no step with this module {m!r} (followed by another)"},
    "ausloeser_teil": {"de": "Auslöser: Teil {t!r} hat keine gültige Form",
                       "en": "Trigger: part {t!r} has no valid form"},
    "auftrag_flow": {"de": "Schritt {s}: Art auftrag braucht einen Flow",
                     "en": "Step {s}: kind auftrag needs a flow"},
    # Paket KF: freigegeben wird im Studio (Abläufe → Kestra-Flows freigeben)
    "auftrag_frei": {"de": "Schritt {s}: Flow {f!r} ist nicht freigegeben (Abläufe → "
                           "Kestra-Flows freigeben)",
                     "en": "Step {s}: flow {f!r} is not enabled (Workflows → Enable Kestra flows)"},
    # Rückmeldung 16.11.: eingeschaltet, aber mit Ersatzweg — ein Hinweis, keine Sperre
    "auftrag_frei_ersatz": {"de": "Schritt {s}: Flow {f!r} ist nicht freigegeben (Abläufe → "
                                  "Kestra-Flows freigeben) — bis dahin nimmt der Schritt den "
                                  "Ersatzweg {b!r}",
                            "en": "Step {s}: flow {f!r} is not enabled (Workflows → Enable Kestra "
                                  "flows) — until then the step takes the fallback {b!r}"},
    "auftrag_schreibt": {"de": "Schritt {s}: Ergebnis-Teil (schreibt) fehlt",
                         "en": "Step {s}: result part (schreibt) missing"},
    # Paket R1: Teilaufträge
    "aufteilen_argument": {"de": "Schritt {s}: aufteilen nennt das Argument {a!r}, das es unter "
                                 "argumente nicht gibt",
                           "en": "Step {s}: aufteilen names argument {a!r}, which is not among "
                                 "argumente"},
    "aufteilen_liste": {"de": "Schritt {s}: aufteilen braucht unter {a!r} eine Liste oder einen "
                              "$teil-Verweis — ein fester Wert teilt nie",
                        "en": "Step {s}: aufteilen needs a list or a $teil reference under {a!r} — "
                              "a fixed value never splits"},
    "sprache_ort": {"de": "Schritt {s}: {{\"$sprache\": true}} wirkt nur auf oberster Ebene der "
                          "argumente eines auftrag-Schritts",
                    "en": "Step {s}: {{\"$sprache\": true}} only works at the top level of the "
                          "argumente of an auftrag step"},
    "aufteilen_dateien": {"de": "Schritt {s}: aufteilen geht nicht zusammen mit dateien_holen "
                                "(die Dateien gleicher Kennung der Teile überschrieben einander)",
                          "en": "Step {s}: aufteilen does not work together with dateien_holen "
                                "(files of the parts with the same id would overwrite each other)"},
    "bei_fehler_typ": {"de": "Schritt {s}: bei_fehler wirkt bei der Art {typ} nicht (nur bei "
                             "modul, werkzeug, agent und auftrag)",
                       "en": "Step {s}: bei_fehler has no effect on kind {typ} (only on modul, "
                             "werkzeug, agent and auftrag)"},
    "warten": {"de": "Schritt {s}: warten gilt nur an Schritten der Art auftrag",
               "en": "Step {s}: warten only applies to steps of kind auftrag"},
    "wahl_schreibt": {"de": "Schritt {s}: schreibt an einer Nachricht braucht Schnellantworten "
                            "(das Label der Wahl wird der Teil)",
                      "en": "Step {s}: schreibt on a message needs quick replies (the label of "
                            "the choice becomes the part)"},
    "auftrag_anmeldung": {"de": "Aufträge brauchen die Voraussetzung Anmeldung",
                          "en": "Jobs need the requirement sign-in"},
    # Plan 2026-11-16, TG-6 (``stumme_enden``): ein Hinweis, kein Befund
    "ende_stumm": {"de": "Schritt {s}: ein Ende ohne Ausstieg, das der Lauf ohne Ergebnis und "
                         "ohne Wahl der Person erreichen kann (etwa nach bei_fehler) — biete davor "
                         "einen Ausweg an („Nochmal“, „Frei weiter“) oder markiere es als Ausstieg",
                   "en": "Step {s}: an end without exit that the run can reach without a result "
                         "and without the person's choice (e.g. after bei_fehler) — offer a way "
                         "out before it (“Try again”, “Continue freely”) or mark it as exit"},
    "metadaten_teil": {"de": "Schritt {s}: der Teil heißt {t} — ui_strukturentwurf liest mit "
                             "aus_inhalten nur den Teil metadaten",
                       "en": "Step {s}: the part is called {t} — ui_strukturentwurf with "
                             "aus_inhalten only reads the part metadaten"},
    "metadaten_anmeldung": {"de": "Das Werkzeug metadaten_lesen braucht die Voraussetzung "
                                  "Anmeldung",
                            "en": "The tool metadaten_lesen needs the requirement sign-in"},
    "agent_fehlt": {"de": "Schritt {s}: Art agent braucht den Block agent",
                    "en": "Step {s}: kind agent needs the agent block"},
    "agent_werkzeuge": {"de": "Schritt {s}: 1 bis {max} Werkzeuge erwartet",
                        "en": "Step {s}: 1 to {max} tools expected"},
    "agent_werkzeug": {"de": "Schritt {s}: Werkzeug {w!r} ist unbekannt oder für die KI gesperrt",
                       "en": "Step {s}: tool {w!r} is unknown or not allowed for the AI"},
    "agent_hinweis": {"de": "Schritt {s}: Hinweis an die KI höchstens {max} Zeichen je Sprache",
                      "en": "Step {s}: hint to the AI at most {max} characters per language"},
    "agent_zuege": {"de": "Schritt {s}: 1 bis {max} Züge erwartet",
                    "en": "Step {s}: 1 to {max} turns expected"},
    # Plan 2026-11-19, A2 (E4): feste Argumente am KI-Schritt (``pruefung_feste``)
    "feste_werkzeug": {"de": "Schritt {s}: feste_argumente nennt {w!r} — das Werkzeug steht nicht "
                             "unter den Werkzeugen des Schritts",
                       "en": "Step {s}: feste_argumente names {w!r} — the tool is not among the "
                             "step's tools"},
    "feste_dienst": {"de": "Schritt {s}: feste_argumente für {w!r} wirken nicht — sie gelten nur "
                           "für UI-Module mit Dienst (etwa ui_strukturentwurf)",
                     "en": "Step {s}: feste_argumente for {w!r} have no effect — they only apply "
                           "to UI modules with a service (such as ui_strukturentwurf)"},
    "feste_argument": {"de": "Schritt {s}: feste_argumente für {w}: {a!r} ist kein Argument des "
                             "Werkzeugs (erlaubt: {e})",
                       "en": "Step {s}: feste_argumente for {w}: {a!r} is not an argument of the "
                             "tool (allowed: {e})"},
    # Review A, NIT 11: widersprüchliche oder unwirksame feste Argumente
    "feste_nie": {"de": "Schritt {s}: feste_argumente für {w}: {a} gehört zu einem mitgeschickten "
                        "Entwurf und kann nicht fest sein",
                  "en": "Step {s}: feste_argumente for {w}: {a} belongs to a draft sent along and "
                        "cannot be fixed"},
    "feste_ausschluss": {"de": "Schritt {s}: feste_argumente für {w}: {a} schließen sich aus",
                         "en": "Step {s}: feste_argumente for {w}: {a} exclude each other"},
    "feste_wert": {"de": "Schritt {s}: feste_argumente für {w}: der Wert von {a} passt nicht ({f})",
                   "en": "Step {s}: feste_argumente for {w}: the value of {a} does not fit ({f})"},
    "modus": {"de": "Auslöser: Modus {m!r} gibt es nicht",
              "en": "Trigger: mode {m!r} does not exist"},
    # AS-7a (Plan 2026-11-09 §5m): Führungen
    "seite_url": {"de": "Schritt {s}: url muss ein Pfad mit / oder eine https-Adresse ohne "
                        "Zugangsdaten sein",
                  "en": "Step {s}: url must be a path starting with / or an https address "
                        "without credentials"},
    "seite_label": {"de": "Schritt {s}: label (Aufschrift des Chips) fehlt auf Deutsch",
                    "en": "Step {s}: label (text of the chip) is missing in German"},
    "seite_felder": {"de": "Schritt {s}: url, label und ankunft gibt es nur bei Art seite",
                     "en": "Step {s}: url, label and arrival only exist for kind page"},
    "seite_muster": {"de": "{wo}: Muster {m!r} ungültig ({f}) — erwartet ein Pfad mit / und * als "
                           "Platzhalter",
                     "en": "{wo}: pattern {m!r} invalid ({f}) — expected a path with / and * as "
                           "wildcard"},
    "seite_anzahl": {"de": "{wo}: höchstens {max} Muster",
                     "en": "{wo}: at most {max} patterns"},
    "seite_unerreichbar": {"de": "Schritt {s}: das Ziel (url) passt zu keinem Muster der ankunft — "
                                  "der Lauf wartete für immer",
                            "en": "Step {s}: the target (url) matches no arrival pattern — the run "
                                  "would wait forever"},
    # F0/A-Review (Plan 2026-11-20), Befunde 8 und 9 — ``seiten_hosts.warnungen``
    "seiten_hosts": {"de": "Seiten führen zu: {liste}", "en": "Pages lead to: {liste}"},
    "seiten_host_eins": {"de": "{h} (1 Schritt)", "en": "{h} (1 step)"},
    "seiten_host_mehr": {"de": "{h} ({n} Schritte)", "en": "{h} ({n} steps)"},
    "seite_host_fremd": {"de": "Der Host {h} (an: {s}) gehört nicht zu den Domains, die das "
                               "Widget von sich aus kennt, und steht nicht unter „Vertraute "
                               "Domains“ (Tour & Lotse) — der Chip kann vom Widget blockiert "
                               "werden, wenn die Einbettung den Host nicht freigibt (Attribut "
                               "trusted-domains).",
                         "en": "The host {h} (at: {s}) is neither one of the domains the widget "
                               "knows by itself nor listed under “Trusted domains” (Tour & guide) "
                               "— the chip may be blocked by the widget unless the embedding "
                               "allows the host (attribute trusted-domains)."},
    "muster_leer": {"de": "leer", "en": "empty"},
    "muster_lang": {"de": "länger als 200 Zeichen", "en": "longer than 200 characters"},
    "muster_form": {"de": "beginnt nicht mit / oder enthält Zeichen außer Pfad und *",
                    "en": "does not start with / or contains characters other than path and *"},
    "seite_allein": {"de": "Schritt {s}: wenn_seite steht allein in seiner Regel",
                     "en": "Step {s}: wenn_seite stands alone in its rule"},
    "schritt_wo": {"de": "Schritt {s}", "en": "Step {s}"},
    "ausloeser_wo": {"de": "Auslöser seite", "en": "Trigger page"},
    "seite_ausloeser": {"de": "Auslöser seite: 1 bis {max} Muster erwartet",
                        "en": "Trigger page: 1 to {max} patterns expected"},
}


def hat(schluessel: str) -> bool:
    """Gibt es einen Text unter ``schluessel``?"""
    return schluessel in _T


def t(lang: str, schluessel: str, **werte: Any) -> str:
    vorlagen = _T[schluessel]
    return (vorlagen.get(lang) or vorlagen["de"]).format(**werte)


#: Plan 2026-12-01 (zweites Review IE, Befund 3): Texte, die als Hinweis kommen (``warnungen`` —
#: sperren das Speichern nicht). Für die Anleitung der KI; ``tests/test_ablauf_import_export.py``
#: hält die Menge an den Aufrufern fest.
HINWEISE: Final = frozenset({
    "agent_zu_viele", "auftrag_frei_ersatz", "ende_stumm", "metadaten_teil", "seite_host_fremd",
    "seiten_hosts", "start_auftrag", "startchip_aus", "startchip_ohne_knopf", "startchip_pflicht",
    "startchip_voraussetzung",
    "wendung_doppelt", "verweis_gespraech", "verweis_spaeter",
})
#: Textbausteine anderer Texte (Typen, Grenzen, Gründe, Orte) — keine eigene Regel.
BAUSTEINE: Final = frozenset(
    k for k in _T
    if k.startswith(("typ_", "erwartet_", "muster_", "seiten_host_", "startchip_ort_",
                         "startchip_grund_"))
    or k.endswith("_wo"))
