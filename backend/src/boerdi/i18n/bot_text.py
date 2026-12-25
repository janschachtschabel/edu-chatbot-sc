"""What the bot says without asking a model (C1-f2b).

A second catalogue beside ``messages.py``, deliberately not merged with it: that
one carries the ``detail`` of an HTTP error, read by an editor in the studio,
and picks its language from ``Accept-Language``. These sentences are the bot's
own voice in the chat, read by the end user, and follow ``environment.locale``
— the same source as the LLM answer (C1-f1). Different audience, different
trigger; only the rendering is shared (``i18n/catalogue``).

Deliberately NOT in here:

* text that goes INTO a prompt rather than to the user — e.g. the
  ``"(Die Sammlung enthält aktuell keine Inhalte.)"`` placeholder that
  ``direct_actions`` hands to the curation LLM as the IST list. That is prompt
  material and stays German by the C1 decision.
* the regexes and keyword lists that READ German text. They are tools, not
  sentences — a regex has no translation, it has a per-language counterpart.
  Those that read OUR OWN output live beside their code
  (``i18n/output_patterns`` when two modules share them, otherwise next to
  their only consumer — ``services/canvas_fast_path``,
  ``domain/inline_rendering``); those that read the USER's message are still
  German-only, a known gap (C1-f2c).

**The quick replies are chips the user clicks, and the click sends their text
back as a message.** They still work in English because the pattern is chosen by
the classifier, not by matching the phrase: ``trigger_phrases`` is handed to the
model as data (``pattern_engine.py:243``), never matched as a pattern. Keep the
translations semantically equivalent anyway — the classifier maps meaning.

**A magic word stays in the original in every language.** ``material.askType``
tells the user to write "Automatisch" — that string is a key in
``05-canvas/type-aliases.yaml``, which ``resolve_material_type`` looks up, and
the table is German-only. Translated, the sentence would give an instruction the
system cannot carry out. Same rule as for proper nouns and quoted titles.

simplify: one flat module, by now for five surfaces — ``content.``/``action.``
(direct actions), ``material.``/``completion.`` (canvas), ``links.`` (the
type-focus search pointer), ``guide.`` (the bring-me-there labels) and
``inline.`` (the title above the inline box). The key
prefix is the seam to split along into a ``bot_text/`` package; the parity
guards in ``tests/test_i18n_bot_text.py`` survive that unchanged as long as the
package merges the parts back into one ``BOT_TEXT``. Worth doing once this file
passes ~500 lines — below that the split costs more attention than it saves.
"""

from typing import Final

from boerdi.i18n.catalogue import Catalogue, render
from boerdi.i18n.locale import Locale

BOT_TEXT: Final[Catalogue] = {
    "de": {
        # ── M17: Volltext eines Materials ──────────────────────────────
        "content.missingNode": "Mir fehlt die Angabe, welches Material ich öffnen soll.",
        "content.mcpUnreachable": (
            "Den Volltext konnte ich gerade nicht laden — die Materialsuche "
            "war nicht erreichbar. Versuch es bitte gleich noch einmal."
        ),
        # Zwei Schlüssel statt einer Komposition: die Anführungszeichen sind
        # sprachabhängig („…" vs “…”), und ein zusammengesetzter Satz würde sie
        # im Code festschreiben.
        "content.aboutMaterial": "Zum Material: ",
        "content.aboutMaterialNamed": "Zum Material „{title}“: ",
        "content.reason.accessDenied": (
            "Dieses Material ist **nicht frei zugänglich** — den Volltext gibt die "
            "Quelle nur angemeldeten Nutzer:innen heraus."
        ),
        "content.reason.noTextNoUrl": (
            "Zu diesem Material liegt kein Text vor, den ich anzeigen könnte — es "
            "gibt weder eine Textfassung noch eine abrufbare Quelle."
        ),
        "content.reason.extractionFailed": (
            "Der Text dieses Materials ließ sich gerade nicht auslesen. Das ist ein "
            "technisches Problem, kein Rechteproblem — ein zweiter Versuch kann "
            "klappen."
        ),
        "content.reason.nodeNotFound": (
            "Dieses Material finde ich nicht mehr — womöglich wurde es "
            "zurückgezogen oder verschoben."
        ),
        "content.reason.noEnvelope": (
            "Die Antwort der Materialsuche kam in einer Form, die ich nicht lesen "
            "konnte. Ich zeige den Inhalt lieber gar nicht als halb geraten."
        ),
        "content.reason.textUnreadable": (
            "Der Text dieses Materials ließ sich gerade nicht lesen — WLO hat nicht "
            "geantwortet. Versuch es bitte gleich noch einmal."
        ),
        "content.reason.unknown": "Den Volltext dieses Materials konnte ich nicht laden.",
        "content.source": "Quelle: {url}",
        "content.lead": "Hier ist der Inhalt von „{title}“.",
        "content.truncated": (
            " Der Text ist sehr lang und deshalb **gekürzt** — der Anfang "
            "steht vollständig da, das Ende fehlt."
        ),
        "content.fallbackTitle": "Inhalt",
        "content.qr.createOwn": "Erstell mir stattdessen ein eigenes Material dazu",
        "content.qr.freeAlternatives": "Suche frei zugängliche Alternativen",
        "content.qr.shorter": "Mach den Text kürzer",
        "content.qr.simpler": "Formuliere es einfacher",
        "content.qr.similar": "Ähnliche Materialien zeigen",
        # ── Direkt-Aktionen auf einer Sammlung ─────────────────────────
        "action.collectionFallbackTitle": "Sammlung",
        "action.missingCollectionId": "Keine Sammlungs-ID angegeben.",
        # Paket R3-a: das Werkzeug ist in diesem Zug nicht angeboten (Studio, Sperre, Einbettung)
        "action.browse.unavailable": (
            "Die Inhalte von „{title}“ kann ich hier gerade nicht anzeigen."),
        "action.browse.header": "**{title}** — Ergebnisse {range}{total}:",
        "action.browse.ofTotal": " von {total}",
        "action.browse.empty": 'In der Sammlung "{title}" habe ich leider keine Inhalte gefunden.',
        "action.browse.loadFailed": (
            'Fehler beim Laden der Inhalte von "{title}". Versuch es bitte noch einmal.'
        ),
        "action.browse.canvasTitle": "Inhalte: {title}",
        "action.browse.canvasTitleFallback": "Sammlungs-Inhalte",
        # Paket U1-e: „Unterthemen öffnen“ im Themenbaum (Direktaktion show_collection_tree).
        # Ohne Titel (Review U1-e, Befund 11): die Überschrift trägt der Block darunter.
        "action.tree.header": "Hier sind die Unterthemen:",
        "action.tree.loadFailed": (
            'Die Unterthemen von "{title}" ließen sich nicht laden. Versuch es bitte noch einmal.'
        ),
        # N5 (2026-11-14): das Repository gibt die Sammlung nicht heraus (auch ohne Anmeldung).
        "action.tree.notReadable": (
            'Die Unterthemen von "{title}" sind hier nicht zugänglich: nicht freigegeben oder '
            "nicht mehr vorhanden. Ob es welche gibt, kann ich nicht sagen."
        ),
        # Paket U1-f: der Themenbaum ist im Studio abgeschaltet (Seite „UI-Module“).
        "action.tree.inactive": (
            'Die Ansicht „Themenbaum“ ist abgeschaltet — die Unterthemen von "{title}" kann ich '
            "hier nicht öffnen."
        ),
        # Paket U2: „Als Entwurf bearbeiten“ im Themenbaum (Direktaktion edit_collection_as_draft).
        "action.draft.header": (
            'Die Gliederung von "{title}" als Entwurf — unten bearbeiten, herunterladen oder '
            "übernehmen."
        ),
        "action.draft.loadFailed": (
            'Die Gliederung von "{title}" ließ sich gerade nicht als Entwurf laden.'
        ),
        "action.draft.empty": '"{title}" hat keine Unterthemen, es gibt nichts zu bearbeiten.',
        "action.draft.unread": (
            "Bei einem Teil der Themen ließen sich die Unterthemen gerade nicht lesen; sie fehlen "
            "im Entwurf."
        ),
        "action.draft.refused": (
            "Bei einem Teil der Themen sind die Unterthemen nicht zugänglich; ob es dort welche "
            "gibt, kann ich nicht sagen."
        ),
        "action.draft.ohneTitel": "Gliederung aus edu-sharing",
        "action.draft.inactive": (
            'Entwürfe sind hier abgeschaltet — die Gliederung von "{title}" kann ich nicht als '
            "Entwurf öffnen."
        ),
        # Plan 2026-12-15 (TE-3): Themenbaum aus der Bearbeitungsansicht der Redaktion.
        "action.redaktion.header": (
            "Der Themenbaum aus der Bearbeitungsansicht — unten weiter bearbeiten, herunterladen "
            "oder übernehmen."
        ),
        "action.redaktion.invalid": (
            "Der Themenbaum aus der Bearbeitungsansicht passt nicht zum Entwurf und wurde nicht "
            "übernommen."
        ),
        "action.redaktion.inactive": (
            "Entwürfe sind hier abgeschaltet — den Themenbaum aus der Bearbeitungsansicht kann ich "
            "nicht öffnen."
        ),
        "action.redaktion.tooLarge": (
            "Der Themenbaum aus der Bearbeitungsansicht ist zu groß für einen Entwurf im Chat und "
            "wurde nicht übernommen — mit weniger Knoten oder kürzeren Beschreibungen geht es."
        ),
        # TV-8 (Review 2, MINOR 7): Hinweise der Übernahme (``themenbaum_v2/pruefung``).
        "redaktion.hinweis.titel": "Titel von „{titel}“ auf {deckel} Zeichen gekürzt.",
        "redaktion.hinweis.kurztitel": "Kurztitel von „{titel}“ auf {deckel} Zeichen gekürzt.",
        "redaktion.hinweis.beschreibung": (
            "Beschreibung von „{titel}“ auf {deckel} Zeichen gekürzt."
        ),
        "redaktion.hinweis.baumtitel": "Titel des Baums auf {deckel} Zeichen gekürzt.",
        "redaktion.hinweis.baumbeschreibung": (
            "Beschreibung des Baums auf {deckel} Zeichen gekürzt."
        ),
        "redaktion.hinweis.angabe": "„{titel}“: Angabe „{schluessel}“ wird nicht übernommen.",
        "redaktion.hinweis.schlagworte": (
            "„{titel}“: Schlagworte auf {anzahl} × {zeichen} Zeichen begrenzt."
        ),
        "redaktion.hinweis.werte": "„{titel}“: unbekannte Werte bei {schluessel} entfernt.",
        "redaktion.hinweis.rahmen": "Rahmen: {schluessel} auf {anzahl} Werte gekürzt.",
        "redaktion.hinweis.inhalte": (
            "{anzahl} Inhalte sind dem Chat nicht bekannt und wurden nicht übernommen."
        ),
        # Paket A1: Abläufe aus dem Katalog (``services/ablauf/zug``).
        "action.ablauf.unbekannt": "Diesen Ablauf gibt es hier nicht oder er ist ausgeschaltet.",
        "action.ablauf.wahlVeraltet": (
            "Diese Wahl gilt nicht mehr — der Ablauf steht inzwischen woanders."),
        # MS-Fix BE, Befund 10: „Antworten“ ohne Kästchen und ohne eigene Antwort
        "action.ablauf.anmeldung": "Für diesen Ablauf melde dich bitte bei WLO an.",
        "action.ablauf.server": (
            "Diesen Ablauf kann ich gerade nicht starten: der angebundene WLO-Dienst bietet ein "
            "Werkzeug dafür (noch) nicht an."),
        # Paket R2-b: die Voraussetzung dokument_lesen, und Lesen ist im Studio aus
        "action.ablauf.dokumentLesenAus": (
            "Dieser Ablauf liest ein Dokument – das ist hier gerade nicht eingeschaltet. Ich helfe "
            "dir gern ohne ihn weiter."),
        "action.ablauf.anmeldungHinweis": (
            "Für den geführten Ablauf „{titel}“ melde dich bitte bei WLO an — dann führt er dich "
            "Schritt für Schritt."),
        "action.ablauf.startdaten": (
            "Dieser Ablauf braucht passende Startdaten von der Seite, in die der Chat eingebettet "
            "ist — so kann er nicht starten."),
        "action.ablauf.laeuftSchon": (
            "Dieser Ablauf läuft hier schon — es geht weiter, wo er steht."),
        # AS-Ua: neutral — auch ein Vorschlag der KI löst die Rückfrage aus (AS-5).
        "action.ablauf.ersetzen": (
            "Ein Ablauf soll starten, aber in diesem Gespräch läuft noch einer. Ein Neustart "
            "beendet den laufenden (auch einen Auftrag, auf den er wartet). Willst du neu "
            "starten?"),
        "action.ablauf.keinLauf": "In diesem Gespräch läuft gerade kein Ablauf.",
        "action.ablauf.abbrechenFrage": (
            "Den Ablauf wirklich abbrechen? Das lässt sich nicht zurücknehmen; ein Auftrag, auf "
            "den er wartet, endet mit, eine offene Freigabe verfällt. Was schon gesammelt ist, "
            "bleibt im Arbeitsstand."),
        # Browser-Abnahme AS-U, L-2: neben den Chips des Schritts muss der Satz sagen, wofür sie
        # stehen, und der Knopf darf nicht wie eine zweite Zusage („Ja, …“) klingen.
        "action.ablauf.abbrechenFrageZurueck": (
            "Den Ablauf wirklich abbrechen? Das lässt sich nicht zurücknehmen; ein Auftrag, auf "
            "den er wartet, endet mit, eine offene Freigabe verfällt. Was schon gesammelt ist, "
            "bleibt im Arbeitsstand. Willst du lieber weitermachen, wähle eine andere Antwort."),
        "action.ablauf.abbrechenJa": "Ablauf abbrechen",
        "action.ablauf.abgebrochenPerson": "Der Ablauf ist abgebrochen.",
        "action.ablauf.neuStarten": "Neu starten",
        "action.ablauf.ersetzenOhneKnopf": (
            "Die Seite möchte einen Ablauf starten, aber in diesem Gespräch läuft noch einer. "
            "Beende ihn zuerst („Neues Vorhaben“), dann kann die Seite neu starten."),
        "action.ablauf.konflikt": (
            "Dein Arbeitsstand wurde gerade an anderer Stelle geändert. Bitte versuche es "
            "noch einmal."),
        "action.ablauf.fehler": "An dieser Stelle kommt der Ablauf nicht weiter.",
        "action.ablauf.weiter": "Weiter geht's.",
        "action.ablauf.fertig": "Der Ablauf ist abgeschlossen.",
        "action.ablauf.weiterKnopf": "Weiter im Ablauf",
        "action.ablauf.dochMitAblauf": "Doch mit Ablauf",
        "action.ablauf.auftragKnopf": "Stand prüfen",
        "action.ablauf.freigabeErneutKnopf": "Vorschau erneut zeigen",
        "action.ablauf.freigabeAbbrechenKnopf": "Ablauf abbrechen",
        "action.ablauf.freigabeAbgebrochen": (
            "Der Ablauf ist abgebrochen. An diesem Schritt wurde in edu-sharing nichts "
            "geändert."),
        "action.ablauf.freigabeAbgebrochenPlan": (
            "Der Ablauf ist abgebrochen. Was der Plan schon erledigt hat, bleibt in WLO; "
            "fortgesetzt wird er nicht."),
        "action.ablauf.freigabeOhneAnmeldung": (
            "Zum Ändern in edu-sharing brauche ich deine Anmeldung. Dieser Klick hat nichts "
            "geändert."),
        "action.ablauf.freigabeSpaeter": (
            "Die Vorschau ließ sich gerade nicht holen (WLO ausgelastet, keine Antwort oder die "
            "Anmeldung abgewiesen) — geändert wurde nichts. Versuche es gleich mit „Vorschau "
            "erneut zeigen“."),
        "action.ablauf.freigabeAbgelaufen": (
            "Die Vorschau ist abgelaufen — geändert wurde nichts. Hol sie dir mit „Vorschau "
            "erneut zeigen“ neu."),
        "action.ablauf.freigabeKonflikt": (
            "Die Änderung ist in WLO gespeichert, aber der Ablauf ließ sich gerade nicht "
            "fortschreiben — er endet hier. Starte ihn neu, falls noch Schritte fehlen."),
        "action.ablauf.freigabeNichtMehrOffen": (
            "Diese Vorschau gehört zu einem Ablauf, der nicht mehr darauf wartet (abgebrochen oder "
            "neu vorgelegt) — geändert wurde nichts."),
        # Folgerunde zum Bestätigungs-Review (Beobachtung a): „Freigeben“ kam nicht aus einem
        # Klick der Person (Gastseite, Tour- oder Seiten-Signal) — die Freigabe bleibt offen.
        "action.ablauf.freigabeNurKnopf": (
            "Freigeben kannst nur du selbst, mit dem Knopf in der Vorschau. Dieser Versuch hat "
            "nichts ausgelöst."),
        # Paket N4 (Plan 2026-11-19): die Freigabe-Box vor dem Start eines schreibenden Auftrags
        "action.ablauf.auftragFreigabeTitel": "Erschließung in edu-sharing freigeben",
        "action.ablauf.auftragFreigabeKopf": "{n} Inhalte werden in edu-sharing erschlossen",
        "action.ablauf.auftragFreigabeKopf1": "1 Inhalt wird in edu-sharing erschlossen",
        "action.ablauf.auftragFreigabeKopfFlow": "Dieser Auftrag schreibt in edu-sharing: {flow}",
        "action.ablauf.auftragFreigabeBitte": " – bitte prüfen und freigeben",
        "action.ablauf.auftragFreigabeAnzahl": "({n} Inhalte)",
        "action.ablauf.auftragFreigabeAnzahl1": "(1 Inhalt)",
        "action.ablauf.auftragFreigabeSatz": (
            "Überschrieben werden Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ "
            "und Sprache – je Inhalt als neue Version."),
        "action.ablauf.auftragFreigabeProbleme": (
            "{n} Inhalte gehen nicht mit:"),
        "action.ablauf.auftragFreigabeProbleme1": "1 Inhalt geht nicht mit:",
        "action.ablauf.auftragFreigabeWeitere": "… und {n} weitere",
        "action.ablauf.auftragFreigabeKnoepfe": (
            "Mit „Freigeben“ startet die Erschließung, mit „Abbrechen“ bleibt alles, wie es ist."),
        "action.ablauf.auftragVerworfen": (
            "Abgebrochen – mit dieser Vorschau wird in edu-sharing nichts überschrieben."),
        # Letzte Gegenprüfung: für diesen Lauf und Schritt ging schon einmal ein Start hinaus
        "action.ablauf.auftragVerworfenFrueher": (
            "Diese Vorschau ist abgebrochen. Deine frühere Freigabe kann schon Inhalte "
            "überschrieben haben."),
        # Review UE-E, Gegenprüfung: ein zweiter Klick auf eine Box, deren Entscheidung schon da
        # war (``ablauf/auftrag_vermerk``) — je Stand des Auftrags ein eigener Satz.
        "action.ablauf.auftragEntschieden.wasMetadaten": "die Erschließung",
        "action.ablauf.auftragEntschieden.wasAuftrag": "der Auftrag",
        "action.ablauf.auftragEntschieden.laeuft": "Deine Freigabe war schon da, {was} läuft.",
        "action.ablauf.auftragEntschieden.gestartet": (
            "Deine Freigabe war schon da, {was} ist gestartet. Den Stand kann ich gerade nicht "
            "abfragen."),
        "action.ablauf.auftragEntschieden.fertig": (
            "Deine Freigabe war schon da, {was} ist fertig."),
        "action.ablauf.auftragEntschieden.fehler": (
            "Deine Freigabe war schon da, {was} ist fehlgeschlagen. Einzelne Inhalte können "
            "trotzdem überschrieben sein."),
        "action.ablauf.auftragEntschieden.abgebrochen": (
            "Deine Freigabe war schon da, danach wurde hier abgebrochen. Inhalte können trotzdem "
            "überschrieben sein oder noch werden."),
        "action.ablauf.auftragEntschieden.beendet": (
            "Deine Freigabe war schon da, aber ich konnte den Stand nicht speichern. Der Auftrag "
            "läuft nicht mehr. Inhalte können schon überschrieben sein."),
        "action.ablauf.auftragEntschieden.unklar": (
            "Deine Freigabe war schon da. Ob {was} läuft, ist unklar. Sieh an den Inhalten in "
            "edu-sharing nach, bevor du neu freigibst."),
        "action.ablauf.auftragEntschieden.vorbei": (
            "Deine Freigabe war schon da und gilt nur einmal. Dieser Klick hat nichts ausgelöst."),
        "action.ablauf.auftragEntschieden.nichtAbgebrochen": (
            "Das Abbrechen hat nicht gewirkt. {satz}"),
        "action.ablauf.auftragEntschieden.stoppen": "Stoppen geht mit „{knopf}“.",
        "action.ablauf.auftragEntschieden.nichtGestartet": (
            "Deine Freigabe war schon da, {was} ist aber nicht gestartet. Überschrieben wurde "
            "damit nichts."),
        "action.ablauf.auftragEntschieden.verworfen": (
            "Das Abbrechen war schon da. Mit dieser Vorschau wurde nichts gestartet."),
        "action.ablauf.auftragEntschieden.verworfenFreigeben": (
            "Diese Vorschau hast du schon abgebrochen. Mit ihr wurde nichts gestartet."),
        "action.ablauf.auftragEntschieden.neu": (
            "Diese Vorschau war abgelaufen, es gibt eine neuere. Mit dieser wurde nichts "
            "gestartet."),
        "action.ablauf.auftragEntschieden.unbekannt": (
            "Dieser Klick hat nichts ausgelöst. Was aus dieser Vorschau wurde, weiß ich hier nicht "
            "mehr."),
        # Der Stand nach dem Start ließ sich nicht speichern: der Auftrag endete (abgebrochen oder
        # schon fertig) bzw. ist offen, ob er läuft (auch, ob er je startete)
        "action.ablauf.auftragNichtGespeichert.beendet": (
            "Ich konnte den Stand nicht speichern. Der Auftrag läuft nicht mehr. Inhalte können "
            "schon überschrieben sein."),
        "action.ablauf.auftragNichtGespeichert.unklar": (
            "Ich konnte den Stand nicht speichern. Ob {was} läuft, ist unklar. Sieh an den "
            "Inhalten in edu-sharing nach, bevor du neu freigibst."),
        "action.ablauf.auftragStartUnklar": (
            "Ob {was} gestartet ist, ist unklar. Sieh an den Inhalten in edu-sharing nach, bevor "
            "du neu freigibst."),
        "action.ablauf.auftragErneutWarnung": (
            "Achtung: Deine frühere Freigabe kann schon etwas gestartet haben. Gibst du neu frei, "
            "läuft es vielleicht ein zweites Mal."),
        "action.ablauf.freigabeAbgebrochenAuftrag": (
            "Der Ablauf ist abgebrochen. Deine Freigabe davor kann schon Inhalte überschrieben "
            "haben. Sieh bitte in edu-sharing nach."),
        "action.ablauf.auftragFreigabeNeu": (
            "Die Vorschau war abgelaufen. Hier ist sie neu – bitte noch einmal freigeben."),
        "action.ablauf.auftragFreigabeKeins": (
            "Keiner der Inhalte kann an die Erschließung gehen ({n} mit Problem). Sie startet "
            "nicht."),
        "action.ablauf.freigabeVorbereitet": (
            "Die Änderung ist vorbereitet, die Seite führt sie aus. Der Ablauf endet hier — starte "
            "ihn danach neu, falls noch Schritte fehlen."),
        "action.ablauf.auftragAbbrechenKnopf": "Auftrag abbrechen",
        "action.ablauf.auftragAbbrechenJa": "Ja, abbrechen",
        "action.ablauf.auftragAbbrechenFrage": (
            "Soll ich den laufenden Auftrag wirklich abbrechen? Sein Ergebnis kommt dann nicht "
            "mehr, und der Ablauf endet hier."),
        "action.ablauf.auftragAbgebrochen": "Der Auftrag ist abgebrochen, der Ablauf endet hier.",
        "action.ablauf.auftragSchonBeendet": "Dieser Auftrag läuft nicht mehr.",
        "action.ablauf.auftragNurHierAbgebrochen": (
            "Der Ablauf endet hier. Den Auftrag selbst konnte ich ohne deine Anmeldung nicht "
            "beenden — er läuft bis zu seinem Ende weiter, sein Ergebnis holt hier aber niemand "
            "mehr ab."),
        "action.vorgang.neuFrage": (
            "Gerade läuft noch ein Auftrag. Fängst du neu an, breche ich ihn ab, und sein Ergebnis "
            "kommt nicht mehr. Trotzdem neu beginnen?"),
        "action.vorgang.neuJa": "Ja, neu beginnen",
        "action.ablauf.auftragGesperrt": (
            "Während dieser Auftrag läuft, geht es hier erst weiter, wenn er fertig ist. Tippe auf "
            "„Stand prüfen“ — oder brich ihn ab."),
        "action.ablauf.auftragGestartet": "Ein Auftrag läuft im Hintergrund.",
        "action.vorgang.neu": (
            "Gut, wir fangen neu an. Dein bisheriger Arbeitsstand ist abgeschlossen."),
        "action.vorgang.geloescht": "Dein Arbeitsstand ist gelöscht.",
        "action.vorgang.keiner": "Gerade gibt es keinen Arbeitsstand.",
        "action.vorgang.neuKnopf": "Neues Vorhaben",
        "action.vorgang.loeschenKnopf": "Arbeitsstand löschen",
        "action.vorgang.loeschenFrage": (
            "Soll ich deinen Arbeitsstand wirklich löschen? Dazu gehören alle gespeicherten "
            "Vorhaben, auch abgeschlossene, und das hochgeladene Dokument dieser Sitzung. Das "
            "lässt sich nicht rückgängig machen."),
        "action.vorgang.loeschenJa": "Ja, löschen",
        "action.ablauf.auftragAbgewiesen": (
            "Den Stand dieses Auftrags darf ich mit deiner Anmeldung nicht abrufen. Melde dich "
            "bitte neu an und starte den Ablauf noch einmal."),
        # Plan 2026-11-16, Durchtest TG-7 (m5): der Start eines Auftrags wurde abgewiesen
        "action.ablauf.auftragAbgelehnt": "Der Dienst hat den Auftrag abgelehnt.",
        "action.ablauf.auftragAbgelehntKonto": (
            "Der Dienst hat den Auftrag abgelehnt: Dein Konto ist dort noch nicht "
            "freigeschaltet."),
        # Paket D (b-api seit 10.11.): 400 ``EDU_USER_REQUIRED`` — die b-api erkannte keine
        # angemeldete Person. Seit Paket K (Review A3) startet der MCP mit der Anmeldung der Person:
        # meist ist sie abgelaufen, neu anmelden hilft.
        "action.ablauf.auftragAbgelehntPerson": (
            "Der Dienst hat den Auftrag abgelehnt: Er hat keine angemeldete Person erkannt – "
            "vermutlich ist deine Anmeldung abgelaufen. Melde dich in WLO bitte neu an und "
            "versuch es noch einmal."),
        # Zweites Review K (Z1): ``EDU_USER_REQUIRED`` auf dem Direktweg — die b-api erkennt dort
        # nie eine Person, neu anmelden hilft nicht
        "action.ablauf.auftragAbgelehntDirekt": (
            "Der Dienst hat den Auftrag abgelehnt: Das geht nur über den WLO-Dienst mit deiner "
            "Anmeldung – hier ist er gerade nicht verfügbar."),
        # Paket D: 403 ``LEGACY_HEADERS`` — ein Fehler der Einrichtung, nicht der Person
        "action.ablauf.auftragAbgelehntTechnik": (
            "Der Dienst hat den Auftrag abgelehnt: Der Chatbot hat einen veralteten Kopf "
            "mitgeschickt (LEGACY_HEADERS). Das ist ein Fehler der Einrichtung — gib dem Team "
            "bitte kurz Bescheid."),
        "action.ablauf.auftragLaeuft": (
            "Der Auftrag läuft noch. Schau gern später wieder nach — tippe dann auf "
            "„Stand prüfen“."),
        # Paket R1: ein Auftrag in Teilen — der nächste läuft
        "action.ablauf.auftragTeil": (
            "Teil {fertig} von {n} ist erledigt, Teil {naechster} läuft. Tippe später auf "
            "„Stand prüfen“."),
        "action.ablauf.auftragTeile": "Das geht in {n} Teilen, einer nach dem anderen.",
        "action.ablauf.auftragTeilGescheitert": (
            "Teil {fertig} von {n} hat nicht geklappt, Teil {naechster} läuft trotzdem. Tippe "
            "später auf „Stand prüfen“."),
        "action.ablauf.auftragNichtAbrufbar": (
            "Den Stand des Auftrags kann ich gerade nicht abrufen. Versuch es bitte gleich noch "
            "einmal."),
        # Paket K (Plan 2026-11-17): Aufträge über den MCP
        "action.ablauf.auftragLaeuftFortschritt": (
            "Der Auftrag läuft noch – {fertig} von {gesamt} sind fertig. Schau gern später wieder "
            "nach – tippe dann auf „Stand prüfen“."),
        # Paket K7 (E16/E17): „Später weitermachen“ am gesperrten Auftragsschritt
        "action.ablauf.auftragSpaeterKnopf": "Später weitermachen",
        # Review B2: nicht „Meine Vorgänge“ — dort stehen nur andere Gespräche
        "action.ablauf.auftragSpaeter": (
            "Die Erschließung läuft in WLO weiter. Du kannst hier jederzeit „Stand prüfen“ wählen "
            "oder später wiederkommen – ich führe dich dann zurück. Das geht bis {datum}."),
        "action.ablauf.auftragOffen": (
            "Vom Start kam keine klare Antwort – der Auftrag kann trotzdem laufen. Ich starte ihn "
            "deshalb nicht noch einmal. Tippe später auf „Stand prüfen“, dann lese ich, was an "
            "den Materialien steht."),
        # Review A1: „Stand prüfen“ nach einem offenen Start (etwa 429) — er lief vielleicht nie
        "action.ablauf.auftragOffenGelesen": (
            "Ob der Auftrag gelaufen ist, kann ich nicht nachsehen – vielleicht war der Dienst "
            "ausgelastet. Ich lese, was jetzt an den Materialien steht; fehlt dort etwas, starte "
            "den Ablauf später noch einmal."),
        # Zweites Review K (Z2): ein Teil eines Stapels mit offenem Ausgang, weitere folgen
        "action.ablauf.auftragTeilUnklar": (
            "Ob Teil {teil} gelaufen ist, ist unklar – ich mache mit Teil {naechster} weiter."),
        # Zweites Review K (Z4): 429 beim Start ohne offenen Ausgang — nichts gestartet
        "action.ablauf.auftragVoll": (
            "Gerade laufen zu viele Aufträge gleichzeitig, gestartet wurde nichts. Versuch es "
            "bitte in etwa {minuten} Minuten noch einmal."),
        "action.ablauf.auftragVollOhneZeit": (
            "Gerade laufen zu viele Aufträge gleichzeitig, gestartet wurde nichts. Versuch es "
            "bitte in ein paar Minuten noch einmal."),
        # Review A4 (neutral seit dem zweiten Review, Z5): der Flow ist nicht freigegeben
        "action.ablauf.auftragNichtErlaubt": (
            "Dieser Auftrag ist hier nicht freigegeben – das ist eine Frage der Einrichtung."),
        "action.ablauf.auftragNichtVerfuegbar": (
            "Das ist gerade nicht verfügbar (der WLO-Dienst startet vielleicht neu). Versuch es "
            "bitte gleich noch einmal."),
        "action.ablauf.auftragNurUeberWlo": (
            "Dieser Auftrag schreibt in WLO und geht nur über den WLO-Dienst mit deiner "
            "Anmeldung – der ist hier gerade nicht verfügbar."),
        # Review F/G (G1): ein schreibender Flow an einem Schritt ohne den Vermerk ``repo_schreibt``
        "action.ablauf.auftragOhneVermerk": (
            "Dieser Auftrag würde in WLO schreiben, ist hier aber ohne deine Freigabe "
            "eingerichtet – ich starte ihn deshalb nicht. Das ist eine Frage der Einrichtung."),
        # Zweites Review K (Z3): nach einem Neustart des MCP kann der Auftrag noch laufen
        "action.ablauf.auftragStandWeg": (
            "Der Stand ist nicht mehr abrufbar. Ich lese, was schon an den Materialien steht – "
            "läuft der Auftrag noch, fehlen vielleicht Teile; dann später noch einmal lesen."),
        "action.ablauf.auftragBericht": "{n} Materialien erschlossen, {m} nicht.",
        # Durchtest Paket K (19.11.): ein gescheiterter Flow sagt es selbst, vor dem Ersatzweg —
        # ``code`` ist leer oder „ (FLOW_FAILED)“ (nur Codes aus ``auftrag_zug.FEHLERCODES``).
        # Drittes Review: neutral, er gilt für jeden Auftrag
        "action.ablauf.auftragFehlgeschlagen": "Der Auftrag in WLO ist fehlgeschlagen{code}.",
        # Durchtest Paket K (19.11.): „k von n fertig“ zählt gescheiterte getrennt
        "action.ablauf.auftragLaeuftFortschrittFehler": (
            "Der Auftrag läuft noch – {fertig} von {gesamt} sind fertig, {fehlgeschlagen} "
            "fehlgeschlagen. Schau gern später wieder nach – tippe dann auf „Stand prüfen“."),
        # Durchtest Paket K (19.11.): md/txt gehen nicht an den Metadaten-Flow
        "action.ablauf.metadatenOhneText": (
            "Für Markdown- und Textdateien kann WLO gerade keine Angaben erzeugen."),
        # TV-8 (Review 3, C): ``wlo_create_collection_tree`` nimmt oben höchstens {max} Punkte
        "action.ablauf.baumZuBreit": (
            "Der Entwurf hat oben {n} Knoten – WLO legt in einem Schritt höchstens {max} an. "
            "Fasse oben Knoten zusammen, dann geht es."),
        # Durchtest Paket K (19.11.): eine Wendung des laufenden Ablaufs an einer offenen Frage
        "action.ablauf.schonMitten": (
            "Du bist schon mitten in „{titel}“ – hier geht es weiter – oder „Neu starten“."),
        # Drittes Review: zurück an die offene Frage statt eines anderen Ablaufs
        "action.ablauf.hierWeiter": "Hier weitermachen",
        # Durchtest Paket K (19.11.): warum es „gründlich über WLO“ nicht gibt (Seed, ``schnell``)
        "action.ablauf.gruendlichNurAngemeldet": (
            "„Lesen und erschließen“ geht nur mit einer WLO-Anmeldung – dann erschließt "
            "WLO die Inhalte deiner Dateien."),
        "action.ablauf.gruendlichNichtDa": (
            "„Lesen und erschließen“ geht hier gerade nicht – der WLO-Dienst ist dafür "
            "nicht eingerichtet oder nicht erreichbar."),
        # Plan 2026-11-20, Paket H: „Gliederungsdatei in WLO behalten?“ — der Satz vor der Frage
        # (Dienst ``gliederung_in_wlo``) und je Datei einer nach dem Löschen
        # (``gliederung_bericht``); die Gründe sind die Codes von ``wlo_delete_own_content``
        "action.ablauf.gliederung.eine": (
            "Die Gliederungsdatei „{name}“ liegt in deinem persönlichen Bereich in WLO."),
        "action.ablauf.gliederung.mehrere": (
            "Diese Gliederungsdateien liegen in deinem persönlichen Bereich in WLO:"),
        "action.ablauf.gliederung.zeile": "„{name}“",
        "action.ablauf.gliederung.geloescht": "„{name}“ ist aus WLO gelöscht.",
        "action.ablauf.gliederung.behalten": "„{name}“ bleibt in WLO: {grund}.",
        "action.ablauf.gliederung.unbestaetigt": (
            "„{name}“: Das Löschen ist nicht bestätigt – sieh bitte in WLO nach."),
        "action.ablauf.gliederung.gescheitert": (
            "„{name}“ wurde nicht gelöscht – WLO hat einen Fehler gemeldet."),
        "action.ablauf.gliederung.offen": "„{name}“ ist noch nicht gelöscht.",
        "action.ablauf.gliederung.grund.not_found": (
            "sie wurde nicht gefunden (vielleicht ist sie schon gelöscht)"),
        "action.ablauf.gliederung.grund.not_own": "sie wurde nicht von dir angelegt",
        "action.ablauf.gliederung.grund.not_in_home": (
            "sie liegt nicht in deinem persönlichen Bereich"),
        "action.ablauf.gliederung.grund.in_use": "sie wird verwendet (etwa in einer Sammlung)",
        "action.ablauf.gliederung.grund.is_public": "sie ist öffentlich",
        "action.ablauf.gliederung.grund.is_reference": "sie ist eine Verknüpfung",
        "action.ablauf.gliederung.grund.not_checked": (
            "das ließ sich gerade nicht prüfen – versuch es später noch einmal"),
        "action.ablauf.gliederung.grund.is_a_collection": "das ist eine Sammlung, keine Datei",
        "action.ablauf.gliederung.grund.is_a_folder": "das ist ein Ordner, keine Datei",
        "action.ablauf.gliederung.grund.not_a_record": "das ist kein einzelner Datensatz",
        "action.ablauf.gliederung.grund.sonst": "sie wurde nicht gelöscht",
        # H-Review (Befund 1): der Löschschritt konnte nicht vorlegen — nie still zum Ende. Nach
        # einem angelaufenen Plan steht nicht fest, dass nichts gelöscht wurde.
        "action.ablauf.gliederung.nichtVorbereitet": (
            "Ich konnte das Löschen nicht vorbereiten – es wurde nichts gelöscht, alles liegt "
            "weiter in WLO."),
        "action.ablauf.gliederung.nichtVorbereitetPlan": (
            "Ich konnte das Löschen nicht weiter vorbereiten. Ein Teil kann schon gelöscht sein "
            "– sieh bitte in WLO nach."),
        # H-Review (Befund 2): beim Drücken des Knopfs stand die Bindung an den Ablauf nicht
        # mehr — gesendet wurde nichts, also hat WLO auch nichts „abgelehnt“.
        "action.ablauf.gliederung.nichtFreigegeben": (
            "Das Löschen wurde nicht ausgeführt – es wurde nichts gelöscht. Grund: {grund}."),
        "action.ablauf.gliederung.nichtFortgesetzt": (
            "Das Löschen wurde nicht fortgesetzt – mit diesem Klick wurde nichts gelöscht. "
            "Grund: {grund}."),
        "action.ablauf.gliederung.bindung.ohne_werkzeug": (
            "WLO bietet das Löschen eigener Inhalte gerade nicht an"),
        "action.ablauf.gliederung.bindung.ohne_anmeldung": "du bist nicht mehr angemeldet",
        "action.ablauf.gliederung.bindung.sonst": (
            "die Dateien lassen sich diesem Ablauf nicht mehr sicher zuordnen"),
        # H-Review (Befund 6): der Ausweg am wartenden Löschschritt
        "action.ablauf.gliederung.behaltenKnopf": "In WLO behalten",
        "action.ablauf.gliederung.behaltenGewaehlt": (
            "Gut – es wurde nichts gelöscht, alles bleibt in WLO."),
        "action.ablauf.gliederung.behaltenGewaehltPlan": (
            "Gut – es wird nichts weiter gelöscht. Was schon gelöscht ist, bleibt gelöscht."),
        "action.ablauf.auftragStandUnklar": (
            "Der Ablauf endet hier. Ob der Auftrag selbst abgebrochen ist, ist unklar – es kam "
            "keine Antwort. Sieh bitte im Vorgang bzw. an den Materialien in WLO nach, bevor du "
            "ihn neu startest."),
        "action.ablauf.auftragLaeuftWeiter": (
            "Der Ablauf endet hier. Den Auftrag selbst konnte ich gerade nicht beenden – er läuft "
            "bis zu seinem Ende weiter, sein Ergebnis holt hier aber niemand mehr ab."),
        "action.vorgang.auftragUnklar": (
            "Ob der laufende Auftrag abgebrochen ist, ist unklar – sieh bitte an den Materialien "
            "in WLO nach."),
        # Review A5: wie ``auftragLaeuftWeiter`` — hinter dem Satz zu Vorgang bzw. Neustart
        "action.vorgang.auftragLaeuftWeiter": (
            "Den laufenden Auftrag konnte ich gerade nicht beenden – er läuft bis zu seinem Ende "
            "weiter, sein Ergebnis holt hier aber niemand mehr ab."),
        "action.ablauf.dateienSpaeter": (
            "Der Auftrag ist fertig, aber seine Dateien konnte ich gerade nicht holen. Tippe bitte "
            "gleich noch einmal auf „Stand prüfen“."),
        "action.ablauf.fehltNoch": (
            "Für den nächsten Schritt fehlt noch etwas. Arbeite gern noch an diesem Schritt weiter "
            "und tippe dann wieder auf „Weiter im Ablauf“."),
        "action.curate.searchPill": "Fehlende Inhalte zu {title} suchen",
        "action.curate.searchPillPlain": "Fehlende Inhalte suchen",
        "action.curate.noCompendium": (
            'Die Sammlung „{title}" hat keinen kompendialen Text hinterlegt, '
            "daher kann ich nicht zuverlässig abgleichen, was inhaltlich noch "
            "fehlt. Ich kann dir aber die vorhandenen Inhalte zusammenfassen "
            "oder gezielt passende Materialien suchen."
        ),
        "action.lp.resetNotice": (
            "_Hinweis: Es waren keine neuen Inhalte verfügbar, "
            "deshalb wird die Auswahl jetzt wiederholt._"
        ),
        "action.lp.noContents": (
            'Leider keine Inhalte in der Sammlung "{title}" gefunden, '
            "aus denen ein Lernpfad erstellt werden koennte."
        ),
        "action.lp.failed": (
            'Fehler beim Erstellen des Lernpfads für "{title}". Versuch es bitte noch einmal.'
        ),
        # ── Material erstellen: Rückfragen, Fehler, Lösungen-Stub ───────
        # Das genannte Stichwort MUSS ein Alias aus
        # ``05-canvas/type-aliases.yaml`` sein, sonst gibt der Satz eine
        # Anweisung, die das System nicht ausführen kann. Bis C1-f2b6 hiess
        # es deshalb auch auf Englisch „Automatisch"; seit C1-g2e kennt die
        # Aliasliste ``automatic``, also darf der Satz sagen, was der Chip
        # daneben zeigt.
        "material.askType": (
            "Welches Material soll ich dir zum Thema **{topic}** erstellen? "
            "Waehle einen Typ aus den Vorschlaegen oder schreib \"Automatisch\", "
            "damit ich den passenden Typ selbst waehle."
        ),
        "material.askTopic": (
            "Gerne erstelle ich dir ein Material. Zu welchem **Thema**? "
            "Beispiel: \"Erstelle ein Arbeitsblatt zur Photosynthese für Klasse 6\"."
        ),
        "material.genFailed": (
            "Ich konnte das **{label}** zum Thema *{topic}* gerade "
            "nicht erstellen. Versuch es nochmal — "
            "meistens klappt es beim zweiten Anlauf. (Fehlernummer: {nummer})"
        ),
        "material.createFailed": "Fehler beim Erstellen (Fehlernummer: {nummer})",
        "material.solutionsStub": (
            "## Lösungen\n\n"
            "_Lösungen werden ergänzt — du kannst mir "
            "antworten mit \"Lösungen ergänzen\", "
            "dann fülle ich den Block aus._"
        ),
        # ── Fertig-Blasen für Material und Lernpfad ─────────────────────
        # Die ``.du``/``.sie``-Paare bilden die deutsche Höflichkeitsform ab
        # (``formality`` aus dem Pattern-Output). Englisch kennt sie nicht —
        # dort stehen absichtlich zweimal dieselben Sätze, damit der Aufrufer
        # nicht sprachabhängig verzweigen muss.
        "completion.canvas.lead.du": (
            "Ich habe dir ein **{label}** zum Thema *{topic}* erstellt."
        ),
        "completion.canvas.lead.sie": (
            "Ich habe Ihnen ein **{label}** zum Thema *{topic}* erstellt."
        ),
        "completion.sections": "Abschnitte:",
        "completion.tasks": "Enthält **{count} Aufgaben**.",
        "completion.tasksWithSolutions": "Enthält **{count} Aufgaben** mit Lösungen.",
        "completion.canvas.outro.du": (
            "Du siehst es rechts im Canvas — ich kann es direkt anpassen, "
            "wenn du z.B. \"mach die Aufgaben einfacher\" oder \"füge Lösungen "
            "hinzu\" schreibst."
        ),
        "completion.canvas.outro.sie": (
            "Sie sehen es rechts im Canvas — ich kann es direkt anpassen, "
            "wenn Sie z.B. \"machen Sie die Aufgaben einfacher\" oder "
            "\"fügen Sie Lösungen hinzu\" schreiben."
        ),
        "completion.inline.outro.du": (
            "Das Material steht direkt unter dieser Nachricht — du kannst "
            "es mit dem Druck-Button als PDF speichern. Sag mir gerne, was "
            "angepasst werden soll (z.B. *\"mach die Aufgaben einfacher\"* "
            "oder *\"füge Lösungen hinzu\"*)."
        ),
        "completion.inline.outro.sie": (
            "Das Material steht direkt unter dieser Nachricht — Sie können "
            "es mit dem Druck-Button als PDF speichern. Geben Sie bitte "
            "Bescheid, falls Sie Anpassungen wünschen (z.B. *\"machen Sie "
            "die Aufgaben einfacher\"* oder *\"fügen Sie Lösungen hinzu\"*)."
        ),
        "completion.lp.lead.canvas": (
            "Ich habe dir den **Lernpfad zu *{topic}*** im Canvas rechts aufgebaut."
        ),
        "completion.lp.lead.inline": (
            "Ich habe dir den **Lernpfad zu *{topic}*** direkt unter dieser "
            "Nachricht aufgebaut."
        ),
        "completion.lp.phases": "Er ist in diese Phasen gegliedert:",
        "completion.lp.outro.canvas": (
            "Du kannst ihn im Canvas drucken, als Markdown speichern oder mir "
            "sagen, was angepasst werden soll (z.B. *\"mach ihn für Klasse 5 "
            "einfacher\"* oder *\"füge einen Schritt zur Sicherung hinzu\"*)."
        ),
        "completion.lp.outro.inline": (
            "Du kannst ihn mit dem Druck-Button unten als PDF speichern oder "
            "mir sagen, was angepasst werden soll (z.B. *\"mach ihn für "
            "Klasse 5 einfacher\"* oder *\"füge einen Schritt zur Sicherung "
            "hinzu\"*)."
        ),
        # ── Suchverweis bei Typ-Fokus + Ersatz-Beschriftungen ───────────
        # Das fehlende schließende Anführungszeichen hinter ``{topic}`` ist
        # ALT-verbatim (``f" zu „{_topic_for_text}"" "`` — das ASCII-Zeichen
        # beendet dort die f-Zeichenkette, statt sie zu schließen). Nach der
        # Regel „ALT-Wortlaut schlägt Rechtschreibung" bleibt es stehen;
        # Englisch erbt den Fehler nicht.
        #
        # ``.sie`` (GV-EMB-2, 2026-09-27): die Sie-Fassung, die ``turn_links``
        # nach ``formality`` wählt (``_SIE_FASSUNG``). Ohne Endung steht
        # weiter der ALT-Wortlaut im Du — deshalb kein ``.du``/``.sie``-Paar
        # wie bei ``completion.``. Die Sie-Fassung hat kein ALT-Vorbild und
        # schließt das Anführungszeichen.
        "links.typeFocus.ctaTopic": (
            "Für {label} zu „{topic} schau in die Suche unten — dort findest "
            "du die gefilterten Treffer."
        ),
        "links.typeFocus.ctaTopic.sie": (
            "Für {label} zu „{topic}“ schauen Sie in die Suche unten — dort "
            "finden Sie die gefilterten Treffer."
        ),
        "links.typeFocus.ctaPlain": (
            "Für {label} zum Thema schau in die Suche unten — dort findest "
            "du die gefilterten Treffer."
        ),
        "links.typeFocus.ctaPlain.sie": (
            "Für {label} zum Thema schauen Sie in die Suche unten — dort "
            "finden Sie die gefilterten Treffer."
        ),
        "guide.label.sourcePage": "Quell-Seite",
        "guide.label.learnMore": "Mehr erfahren",
        # ── Ersatztexte des Anti-Halluzinations-Wächters ────────────────
        # Alle drei werden MITTEN in einen bestehenden Satz gesetzt bzw.
        # ersetzen einen ganzen Satz; die abschließenden Leerzeichen sind
        # ALT-verbatim und Teil der Fügung — nicht wegräumen. Die
        # ``.sie``-Fassungen (s. oben) tragen sie aus demselben Grund.
        "links.claim.typeFocusCta": (
            "Für {label} zum Thema klick auf die Suche unten — dort findest "
            "du die gefilterten Treffer. "
        ),
        "links.claim.typeFocusCta.sie": (
            "Für {label} zum Thema klicken Sie auf die Suche unten — dort "
            "finden Sie die gefilterten Treffer. "
        ),
        "links.claim.fallbackLabel": "Materialien",
        "links.claim.searchHits": "passende Treffer in der Suche",
        "links.claim.searchPointer": (
            "Schau in die verlinkte Suche unten — dort findest du passende "
            "Treffer zum Thema. "
        ),
        "links.claim.searchPointer.sie": (
            "Schauen Sie in die verlinkte Suche unten — dort finden Sie "
            "passende Treffer zum Thema. "
        ),
        # ── Titel der Inline-Box (M09/M10/M11) ─────────────────────────
        # Der Box-Titel entsteht aus diesem Wort plus dem Thema
        # (``f"{label}: {topic}"``, ALT-verbatim). Er steht über der Box und
        # wird gelesen — anders als der Material-Typ, den das Modell selbst
        # geschrieben hat und den wir unverändert übernehmen.
        "inline.title.learningPath": "Lernpfad",
        "inline.title.material": "Material",
        "inline.title.editedVersion": "Bearbeitete Version",
        "inline.title.content": "Inhalt",
        # Die Box sagt nicht, dass etwas geändert WURDE — das steht als erste
        # Zeile im Text des Servers und wäre hier doppelt. Sie sagt, was der
        # Kasten IST: die Sache, über die entschieden wird.
        "inline.title.writePreview": "Änderung zur Abnahme",
        # Die Frage hat ZWEI Ausgänge, und der zweite steht ausdrücklich da:
        # ohne ihn ist die Vorschau eine Ja/Nein-Sperre statt eines Angebots.
        "inline.writePreview.frist": "Die Freigabe gilt {minuten} Minuten ab dieser Vorschau.",
        "inline.writePreview.ask": (
            "Soll ich das so ausführen? Wenn etwas nicht stimmt, sag mir, "
            "was anders sein soll."
        ),
        # H-Review (Befund 6): die Box eines Werkzeugs, das nur ein Ablauf ruft
        # (``wlo_delete_own_content``) — hier lässt sich nichts ändern, nur wählen.
        "inline.writePreview.askNurKnopf": (
            "Zum Löschen drück „{ja}“ – das lässt sich nicht rückgängig machen. Sonst wähle "
            "„{behalten}“."),
        # Nur die Zustimmung bekommt einen Knopf. Ein „Ändern"-Knopf könnte nur
        # einen Satz senden, den der Nutzer selbst besser formuliert.
        "action.write.confirmChip": "Ja, so ausführen",
        # S1 (Plan 2026-11-20): der Chip gehört zu genau einer Vorschau. Ein Chip einer anderen
        # (älter, schon eingelöst, abgelaufen) führt nichts aus. Der Satz sagt nur, was feststeht:
        # DIESER Klick hat nichts ausgeführt — nach einem Doppelklick hat der erste geschrieben.
        "write.chipStale": (
            "Diese Vorschau gilt nicht mehr — mit diesem Klick wurde nichts ausgeführt."),
        # S1-Review (Befund 3): derselbe Klick kam noch einmal an (das Widget sendet neu, wenn
        # die Verbindung vor der Annahme abbricht) — die erste Übertragung ist verarbeitet.
        "write.chipDone": (
            "Das ist schon verarbeitet – das Ergebnis steht oben; sieh bei Bedarf in WLO nach."),
        "write.chipDoneOpen": (
            "Unten steht eine weitere Vorschau, die noch offen ist: soll ich sie so ausführen? "
            "Wolltest du etwas ändern, schreib es mir."),
        # S1-Review (Befund 1): die erneut gezeigte Kopie einer Vorschau endet am Deckel.
        "inline.writePreview.gekuerzt": "… (gekürzt)",
        # H-Review (Befund 5): ein unumkehrbares Löschen bestätigt nur der Knopf unter der
        # Vorschau — nie getippter Text.
        # Abschluss-Review H (A-3): „mit dieser Nachricht“ statt „bisher“ — nach einem
        # angelaufenen Plan hat ein früherer Abschnitt schon gelöscht.
        "write.confirmOnlyByButton": (
            "Zum Löschen bitte den Knopf unter der Vorschau drücken. Getippt führe ich das "
            "nicht aus – mit dieser Nachricht wurde nichts gelöscht."),
        # Bestätigungs-Review (Befund 2): getippter Text, der genau einer eben gezeigten
        # Schnellantwort gleicht („Ja“), ist vom Klick darauf nicht zu unterscheiden — die
        # Vorschau steht wieder darunter, bestätigt wird mit ihrem Knopf.
        "write.confirmByButton": "Bitte bestätige mit dem Knopf unter der Vorschau.",
        # Folgerunde (Befund 5): derselbe Fall ohne gemerkte Vorschau — kein Knopf zu zeigen,
        # und getippt wurde, nicht geklickt („write.chipStale“ sagte „mit diesem Klick“).
        "write.confirmNotByText": (
            "Mit dieser Nachricht konnte ich das nicht bestätigen – ausgeführt wurde nichts. "
            "Die Vorschau liegt nicht mehr bereit; bitte lass sie dir noch einmal zeigen."),
        # A-3: an einem Werkzeug nur im Ablauf (dem Löschen) lässt sich nichts ändern, und
        # getippter Text führt nichts aus — diese Fassungen laden nicht dazu ein.
        "write.chipStaleCurrentOnlyButton": (
            "Diese Vorschau gilt nicht mehr — mit diesem Klick wurde nichts ausgeführt. Unten "
            "steht die Vorschau, die jetzt gilt: zum Löschen drück bitte den Knopf darunter."),
        "write.chipDoneOpenOnlyButton": (
            "Unten steht eine weitere Vorschau, die noch offen ist: zum Löschen drück bitte "
            "den Knopf darunter."),
        "write.chipStaleCurrent": (
            "Diese Vorschau gilt nicht mehr — mit diesem Klick wurde nichts ausgeführt. Unten "
            "steht die Vorschau, die jetzt gilt: soll ich sie so ausführen? Wolltest du etwas "
            "ändern, schreib es mir."),
        # Paket 19 (Review 19-5): die freie Antwort auf die Vorschau ließ sich unter Last nicht
        # prüfen — die Vorschau steht erneut darunter, der Chip meint genau sie.
        "write.consentUnclear": (
            "Deine letzte Nachricht konnte ich deshalb nicht prüfen. Unten steht die Vorschau "
            "noch einmal — soll ich sie unverändert ausführen? Wolltest du etwas ändern, "
            "schreib es mir gleich noch einmal."
        ),
        # S5: die Abnahme lag vor, es kam keine bestätigte Rückmeldung.
        #
        # Der Satz sagte bis zum Review „es wurde nichts geändert" — eine
        # Behauptung, die an dieser Stelle **niemand belegen kann**: Ablehnung
        # und Zeitüberschreitung sehen für uns gleich aus (``transport`` macht
        # aus beidem dieselbe Fehler-Antwort). Bei einer Zeitüberschreitung NACH
        # dem Schreiben wäre der Satz falsch, die Person legte dieselbe Sache
        # ein zweites Mal an, und der kuratierte Bestand trüge eine Dublette.
        #
        # Deshalb sagt er jetzt genau so viel, wie feststeht — und nennt den
        # einen Schritt, der die Unsicherheit auflöst. Konservativ in die
        # richtige Richtung: nachsehen kostet eine Minute, eine Dublette bleibt.
        # Der Server hat geantwortet und abgelehnt. Hier DARF „nichts geändert"
        # stehen: der Beleg dafür ist seine Antwort. Seit Paket M2 folgt ein fachlicher
        # Grund (``write.rejectedReason``, nur für ``refused``/``invalid_input``/
        # ``not_found``/…); Repository-Interna bleiben im Protokoll.
        # Paket 10 (Kurzaudit S-1/S-3/S-4): Zustimmung zu einer Vorschau, die unter
        # einer anderen Anmeldung entstand (``services/abnahme_hinweis``).
        "write.callerChanged": (
            "Das kann ich hier nicht ausführen: Die Vorschau entstand unter einer "
            "WLO-Anmeldung, die in diesem Fenster gerade nicht gilt — etwa in einem neuen "
            "Tab oder nach einer abgelaufenen Anmeldung. Es wurde nichts geändert. Melde "
            "dich an und bitte mich dann noch einmal darum."
        ),
        "write.executeRejected": (
            "Das ist so nicht durchgegangen — WLO hat die Änderung abgelehnt, "
            "es wurde nichts geändert. Sag mir, was ich anders machen soll; "
            "dann lege ich sie dir erneut zur Abnahme vor."
        ),
        "write.confirmRenewed": (
            "Die Freigabe war nicht mehr gültig — es wurde nichts geändert. Unten steht die "
            "Vorschau noch einmal; bestätige sie bitte erneut."),
        "write.loginNeeded": (
            "Dafür braucht WLO deine eigene Anmeldung — es wurde nichts geändert. Melde dich "
            "an und bitte mich dann noch einmal darum."),
        "write.rejectedReason": "Grund: {grund}",
        "write.existsHint": (
            "Dazu gibt es schon einen Datensatz: „{titel}“ ({kennung}). Soll ich stattdessen "
            "mit diesem weiterarbeiten?"),
        "write.confirmExpired": (
            "Die Freigabe war nicht mehr gültig — es wurde nichts geändert. Bitte mich gleich "
            "noch einmal darum, dann lege ich dir die Änderung neu vor."),
        "write.nothingToChange": "Da gibt es nichts zu ändern — in WLO steht es schon so.",
        "write.planOpen": (
            "Noch nicht alles fertig — mit „Plan fortsetzen“ geht es ohne neue Bestätigung weiter "
            "(bis zu 30 Minuten nach der Freigabe)."),
        "write.planExpired": (
            "Der Plan ist abgelaufen oder nicht mehr bekannt — weiter geändert wurde nichts; was "
            "schon erledigt ist, bleibt. Stoße ihn neu an — die neue Vorschau zeigt, was schon "
            "da ist."),
        "write.planNone": "Gerade gibt es keinen offenen Plan, den ich fortsetzen könnte.",
        "write.timeoutNothingDone": (
            "WLO hat nicht rechtzeitig geantwortet — geändert wurde nichts. Bitte mich einfach "
            "noch einmal darum, dann lege ich dir die Vorschau neu vor."),
        # Paket AS-8a: Probe der Studio-Vorschau — das Werkzeug lief nicht.
        "probe.trocken": (
            "Trockenlauf: Hier wäre jetzt {werkzeug} gelaufen — geschrieben wurde nichts."),
        # Drittes Bestätigungs-Review (Befund 3): „Plan fortsetzen“ kam nicht aus einem Klick der
        # Person (Gastseite, Tour- oder Seiten-Signal) — der Plan bleibt offen, der Knopf steht da.
        "write.planOnlyButton": (
            "Fortsetzen kannst nur du selbst, mit dem Knopf „{knopf}“ – mit dieser Nachricht "
            "wurde nichts weiter ausgeführt."),
        "write.planStillOpen": (
            "Ein früherer Plan ist noch nicht fertig — es wurde nichts geändert. Führe ihn zuerst "
            "mit „Plan fortsetzen“ zu Ende; danach lege ich dir die neue Vorschau gern vor."),
        "write.planTooLarge": (
            "Dieser Plan ist zu groß, um ihn hier zu bestätigen — es wurde nichts geändert. Lass "
            "ihn uns in kleineren Teilen angehen."),
        "write.planUnclearStart": (
            "Von WLO kam keine Antwort — ob der Plan angelaufen ist, ist offen. „Plan fortsetzen“ "
            "setzt ihn fort, falls ja; sonst sage ich es dir."),
        "write.planUnclear": (
            "Vom Server kam keine Antwort. Der Plan bleibt bestehen; „Plan fortsetzen“ setzt ihn "
            "gefahrlos fort."),
        # Plan 2026-11-07 (CB-2/CB-4): nichts lief — die Abnahme bleibt liegen.
        "write.busy": (
            "WLO ist gerade ausgelastet — ausgeführt wurde noch nichts. Deine Freigabe gilt "
            "weiter: tippe gleich noch einmal auf „Ja, so ausführen“."),
        "write.busyWait": "WLO bittet, etwa {s} Sekunden zu warten.",
        "write.authUnclear": (
            "Deine Anmeldung ließ sich gerade nicht prüfen — ausgeführt wurde noch nichts. Deine "
            "Freigabe gilt weiter: tippe gleich noch einmal auf „Ja, so ausführen“."),
        "write.planBusy": (
            "WLO ist gerade ausgelastet — weiter geändert wurde noch nichts. Der Plan bleibt "
            "bestehen; „Plan fortsetzen“ setzt ihn gleich fort."),
        "write.tooManyPlans": (
            "Unter deiner Anmeldung laufen schon fünf unfertige Pläne — es wurde nichts geändert. "
            "Führe zuerst einen davon zu Ende; danach lege ich dir die Vorschau gern neu vor."),
        "write.planBlocked": (
            "Fortsetzen geht hier gerade nicht — das Werkzeug ist in diesem Zusammenhang nicht "
            "freigegeben. Weiter geändert wurde nichts."),
        "action.plan.weiterKnopf": "Plan fortsetzen",
        # Plan 2026-11-13, C2: eigene Sätze für neue Ablehnungen des MCP (statt Servertext)
        "write.grund.alreadyDecided": "Über diesen Vorschlag ist schon entschieden.",
        "write.grund.alreadySubmitted": "Der Inhalt ist schon zur Prüfung eingereicht.",
        "write.grund.isAFolder": "Das ist ein Ordner, kein einzelner Inhalt.",
        "write.grund.isACollection": "Das ist eine Sammlung, kein einzelner Inhalt.",
        "write.grund.notARecord": "Das ist kein einzelner Inhalt.",
        # SW-3 (2026-11-14): Gründe der Werkzeuge für Sammlungen
        "write.grund.isOriginal": (
            "Das Material liegt als Original direkt in dieser Sammlung. Herausnehmen würde es "
            "löschen — deshalb ist nichts geändert."),
        "write.grund.alreadyProposed": (
            "Das Material ist für diese Sammlung schon vorgeschlagen worden. Es liegt nicht in "
            "der Sammlung; ein zweiter Vorschlag ist nicht möglich."),
        "write.grund.noPendingProposal": (
            "Zu diesem Material gibt es keinen offenen Vorschlag an diese Sammlung."),
        "write.grund.noChange": "Es gibt nichts zu ändern: Der gewünschte Stand besteht schon.",
        "write.grund.confirmUsed": (
            "Diese Freigabe ist schon benutzt oder WLO kennt sie nicht mehr. Bitte die Änderung "
            "noch einmal anfragen."),
        # MR-1 (MCP-Stand 14.11.2026): Ablehnungen des Repositorys — der Satz statt dessen Text
        "write.grund.forbidden": "Dafür fehlt dieser Anmeldung in WLO das Recht.",
        "write.grund.notInCollection": "Das Material liegt nicht in dieser Sammlung.",
        "write.grund.notFound": (
            "WLO findet das Ziel nicht (mehr) — vielleicht wurde es verschoben oder gelöscht."),
        "write.grund.notChecked": (
            "WLO ließ sich dazu gerade nicht prüfen. Bitte mich gleich noch einmal darum."),
        "write.grund.refusedByWlo": "WLO hat die Anfrage so nicht angenommen.",
        "write.grund.notStored": (
            "WLO hat die Anfrage angenommen, aber nichts gespeichert — meist fehlt dieser "
            "Anmeldung das Recht dazu."),
        "write.proposalNotMarked": (
            "Das Material liegt jetzt in der Sammlung. Ob der Vorschlag als angenommen markiert "
            "ist, steht nicht fest; er kann noch als offen erscheinen. Bitte nicht noch einmal "
            "annehmen."),
        # Plan 2026-11-13, C2: der MCP meldet ``recordExists`` — angelegt, ein Folgeschritt offen
        "write.recordExists": (
            "Der Datensatz ist angelegt ({kennung}), aber ein Schritt danach ist nicht bestätigt "
            "zurückgekommen — zum Beispiel die Datei oder einzelne Angaben. Lege ihn bitte nicht "
            "noch einmal an. Sag mir, was ich nachtragen soll, oder sieh in WLO nach, was fehlt."),
        "write.recordExistsOhneKennung": (
            "Der Datensatz ist angelegt, aber ein Schritt danach ist nicht bestätigt "
            "zurückgekommen — zum Beispiel die Datei oder einzelne Angaben. Lege ihn bitte nicht "
            "noch einmal an. Sieh in WLO nach, was fehlt; dann trage ich es nach."),
        # MR-1: dasselbe für eine Sammlung (``wlo_create_collection``)
        "write.collectionExists": (
            "Die Sammlung ist angelegt ({kennung}), aber die Bestätigung dazu ist nicht "
            "zurückgekommen. Lege sie bitte nicht noch einmal an. Sieh in WLO nach, ob Titel "
            "und Beschreibung stimmen; sonst trage ich es nach."),
        "write.collectionExistsOhneKennung": (
            "Die Sammlung ist angelegt, aber die Bestätigung dazu ist nicht zurückgekommen. "
            "Lege sie bitte nicht noch einmal an. Sieh in WLO nach, ob Titel und Beschreibung "
            "stimmen; sonst trage ich es nach."),
        "write.executeUnconfirmed": (
            "Die Änderung ist nicht bestätigt zurückgekommen — ob sie "
            "angekommen ist, kann ich von hier aus nicht sagen. Sieh bitte in "
            "WLO nach, bevor du es noch einmal versuchst; sonst steht sie am "
            "Ende zweimal da."
        ),
        # ── Hinweise und Chips am Rand einer normalen Antwort ──────────
        # ``facets.narrowChip``: das Label kommt aus dem WLO-Vokabular und
        # bleibt, wie WLO es liefert — übersetzt wird nur das Wort davor.
        # Die Anführungszeichen im Filter-Hinweis stehen als eigener
        # Schlüssel, weil sie sprachabhängig sind (wie content.aboutMaterial).
        "facets.narrowChip": "Nur {label} ({count})",
        "facets.quotedValue": "„{value}“",
        "facets.unresolvedFilter": (
            "Hinweis: Nach {values} konnte ich nicht filtern und habe "
            "allgemeiner gesucht."
        ),
        "facets.unresolvedLicense": (
            "Hinweis: Die Lizenz {value} kenne ich nicht — mit ihr finde ich keine "
            "Materialien."),
        "facets.licenseSuggestion": "Meintest du {values}?",
        "qr.passQuality": "Hat das geholfen?",
        # Plan 2026-11-16, Review TG-3d–f, MINOR 1: Krisenmuster in Datei- oder Ordnernamen —
        # ein Hinweis an der Antwort, keine Sperre (die Nummern wie im Muster M01)
        "safety.krisenhilfeNamen": (
            "Falls dich das Thema gerade selbst betrifft: Die Telefonseelsorge ist kostenfrei "
            "und rund um die Uhr da — 0800 111 0 111, 0800 111 0 222 oder 116 123."
        ),
        # ── Was der Nutzer sieht, wenn etwas nicht geht ────────────────
        "error.safetyBlocked": (
            "Diese Anfrage konnte ich nicht bearbeiten — sie verletzt "
            "Sicherheits- oder Inhaltsregeln. Probier es bitte mit einer "
            "anderen Formulierung erneut."
        ),
        # Paket 18A: ``MODERATION_FAILURE_MODE=closed`` und die Inhaltsprüfung
        # fehlt — kein Vorwurf an die Person, sie hat nichts falsch gemacht.
        "error.moderationUnavailable": (
            "Ich kann deine Nachricht gerade nicht prüfen lassen und antworte "
            "deshalb lieber nicht. Versuch es bitte in ein paar Minuten noch einmal."
        ),
        # Paket 18C/D: die Fehlernummer (Anfang der Trace-ID) am Satzende statt der
        # Ausnahme-Klasse — sie führt im Studio zum Zug; die Auswertung erkennt den Satz davor.
        "error.internal": (
            "Da ist intern etwas schiefgelaufen. Versuch es nochmal — "
            "wenn es bestehen bleibt, gib mir kurz Bescheid. (Fehlernummer: {nummer})"
        ),
        "error.answerFailed": (
            "Ich konnte gerade keine Antwort erzeugen. Versuch es noch einmal "
            "— meistens klappt es beim zweiten Anlauf. (Fehlernummer: {nummer})"
        ),
        "error.retryChip": "Nochmal versuchen",
        # Paket D: die b-api weist das Delegations-Token ab (401) — es gilt nur für die Anfrage
        # der Seite; ein Neuladen holt ein frisches.
        "error.delegationExpired": (
            "Deine Anmeldung auf der Seite ist abgelaufen. Bitte lade die Seite neu."),
        # Paket D (E4): der Client legte auf, das Token endete — der Vermerk im Verlauf
        "error.connectionLost": (
            "Die Verbindung zur Seite brach ab, bevor meine Antwort fertig war. Schick deine "
            "Nachricht bitte noch einmal."),
        # Paket 18F: kein LLM-Platz binnen ``LLM_SLOT_WAIT_S`` — kein Fehler mit Nummer, sondern
        # Last; die Person soll es gleich noch einmal versuchen.
        "error.llmBusy": (
            "Gerade sind sehr viele Anfragen gleichzeitig unterwegs, und ich komme nicht "
            "durch. Versuch es bitte in einer Minute noch einmal."
        ),
        # ── A4c-2b: eine Maschine endet ohne eigenen Text ──────────────
        # ``AgentRun.text`` ist nur bei ``text``/``submit`` gefüllt; bei Frist,
        # Token-Budget, Iterationsdeckel, Stillstand und LLM-Fehler bleibt er
        # leer. Eine leere Blase ist der schlechtere von beiden Ausfällen.
        #
        # ``agent.failed`` dient seit 2026-08-21 BEIDEN Maschinen: der
        # Muster-Weg (``graph/nodes/respond``) sagt denselben Satz, wenn ein
        # Aussetzer des Anbieters auch die Wiederholungen überlebt hat. Es ist
        # derselbe Ausfall — zwei Formulierungen dafür wären zwei Wahrheiten.
        # Der Schlüssel behält den ``agent.``-Präfix, weil dort seine Heimat
        # ist; umbenennen hieße drei Aufrufstellen und zwei Sprachen anfassen.
        "agent.incomplete": (
            "Ich bin damit nicht fertig geworden — die Anfrage war zu "
            "umfangreich. Stell sie gern kleiner geschnitten noch einmal."
        ),
        "agent.failed": (
            "Ich konnte gerade keine Antwort erzeugen. Versuch es noch einmal "
            "— meistens klappt es beim zweiten Anlauf."
        ),
        # D3: Der Lauf endete an einem Deckel, hatte sein Ergebnis aber schon
        # geliefert — ihm fehlt nur der Begleitsatz. Die beiden Sätze darüber
        # würden von der Box widerlegt, die direkt darunter steht.
        "agent.delivered": "Hier ist das Ergebnis.",
        # U1-d1: Die KI stellt eine Frage mit Auswahlfeld (``ui_entscheidung``) und schreibt
        # selbst keinen Satz dazu — die Frage steht im Feld darunter.
        "agent.frage": "Bitte wähle unten aus.",
        "agent.entwurf": "Hier ist ein Entwurf — unten bearbeiten, herunterladen oder übernehmen.",
        # ── Kontext-Bestätigung: was ich in dieser Sammlung sehe ───────────
        # Nutzer-Vorgabe 2026-08-14: die Begrüßung soll ZEIGEN, dass der
        # Kontext angekommen ist, statt es zu behaupten. Drei Fassungen, weil
        # jede Zahl einzeln ausfallen darf (``services/context_facts``) —
        # fehlen beide, bleibt der Satz weg und es bleibt bei der Begrüßung.
        "context.stock.both": (
            "Ich sehe {materials} Materialien und {skills} freigegebene "
            "Skills dazu."
        ),
        "context.stock.materials": "Ich sehe {materials} Materialien darin.",
        "context.stock.skills": "Ich sehe {skills} freigegebene Skills dazu.",
        "curation.failed": "Die Kuratier-Analyse konnte nicht erstellt werden.",
        "curation.error": "Fehler bei der Kuratier-Analyse. Versuch es bitte noch einmal.",
        "learningPath.failed": "Lernpfad konnte nicht erstellt werden.",
        "learningPath.error": "Fehler beim Erstellen des Lernpfads. Versuch es bitte noch einmal.",
        # ── C5-c2: die Anmelde-Rückfrage ──────────────────────────────
        # Nur der ablehnende Chip steht hier. Der anmeldende trägt seine
        # Beschriftung im Widget-Katalog, weil er nichts absendet, sondern dort
        # eine Handlung auslöst (Begründung in ``domain/auth_qr``).
        # Formuliert als Satz des NUTZERS — der Klick schickt ihn ab.
        "auth.readOnly": "Such einfach, ohne Anmeldung",
    },
    "en": {
        "content.missingNode": "You have not told me which material to open.",
        "content.mcpUnreachable": (
            "I could not load the full text just now — the material search was "
            "unreachable. Please try again in a moment."
        ),
        "content.aboutMaterial": "About the material: ",
        "content.aboutMaterialNamed": "About the material “{title}”: ",
        "content.reason.accessDenied": (
            "This material is **not freely accessible** — the source releases the "
            "full text to signed-in users only."
        ),
        "content.reason.noTextNoUrl": (
            "There is no text I could show for this material — neither a written "
            "version nor a retrievable source."
        ),
        "content.reason.extractionFailed": (
            "The text of this material could not be extracted just now. That is a "
            "technical problem, not a rights problem — a second attempt may work."
        ),
        "content.reason.nodeNotFound": (
            "I cannot find this material any more — it may have been withdrawn or "
            "moved."
        ),
        "content.reason.noEnvelope": (
            "The material search answered in a shape I could not read. I would "
            "rather show nothing than half a guess."
        ),
        "content.reason.textUnreadable": (
            "The text of this material could not be read just now — WLO did not answer. "
            "Please try again in a moment."
        ),
        "content.reason.unknown": "I could not load the full text of this material.",
        "content.source": "Source: {url}",
        "content.lead": "Here is the content of “{title}”.",
        "content.truncated": (
            " The text is very long and has therefore been **shortened** — the "
            "beginning is complete, the end is missing."
        ),
        "content.fallbackTitle": "Content",
        "content.qr.createOwn": "Create your own material on this instead",
        "content.qr.freeAlternatives": "Search for freely accessible alternatives",
        "content.qr.shorter": "Make the text shorter",
        "content.qr.simpler": "Put it in simpler words",
        "content.qr.similar": "Show similar materials",
        "action.collectionFallbackTitle": "Collection",
        "action.missingCollectionId": "No collection ID was given.",
        "action.browse.unavailable": "I can't show the contents of “{title}” here right now.",
        "action.browse.header": "**{title}** — results {range}{total}:",
        "action.browse.ofTotal": " of {total}",
        "action.browse.empty": 'I found no content in the collection "{title}".',
        "action.browse.loadFailed": 'Failed to load the content of "{title}". Please try again.',
        "action.browse.canvasTitle": "Content of {title}",
        "action.browse.canvasTitleFallback": "Collection content",
        "action.tree.header": "Here are the subtopics:",
        "action.tree.loadFailed": (
            'Could not load the subtopics of "{title}". Please try again.'
        ),
        "action.tree.notReadable": (
            'The subtopics of "{title}" are not accessible here: not shared or no longer there. '
            "I cannot tell whether there are any."
        ),
        "action.tree.inactive": (
            'The topic tree view is switched off — I cannot open the subtopics of "{title}" here.'
        ),
        "action.draft.header": (
            'The structure of "{title}" as a draft — edit, download or accept it below.'
        ),
        "action.draft.loadFailed": (
            'Could not load the structure of "{title}" as a draft right now.'
        ),
        "action.draft.empty": '"{title}" has no subtopics, so there is nothing to edit.',
        "action.draft.unread": (
            "For some of the topics the subtopics could not be read right now; they are missing "
            "from the draft."
        ),
        "action.draft.refused": (
            "For some of the topics the subtopics are not accessible; I cannot tell whether there "
            "are any."
        ),
        "action.draft.ohneTitel": "Structure from edu-sharing",
        "action.draft.inactive": (
            'Drafts are switched off here — I cannot open the structure of "{title}" as a draft.'
        ),
        "action.redaktion.header": (
            "The topic tree from the editing view — keep editing below, download or apply it."
        ),
        "action.redaktion.invalid": (
            "The topic tree from the editing view does not fit the draft and was not applied."
        ),
        "action.redaktion.inactive": (
            "Drafts are switched off here — I cannot open the topic tree from the editing view."
        ),
        "action.redaktion.tooLarge": (
            "The topic tree from the editing view is too large for a draft in the chat and was not "
            "applied — it works with fewer nodes or shorter descriptions."
        ),
        "redaktion.hinweis.titel": 'Title of "{titel}" shortened to {deckel} characters.',
        "redaktion.hinweis.kurztitel": 'Short title of "{titel}" shortened to {deckel} characters.',
        "redaktion.hinweis.beschreibung": (
            'Description of "{titel}" shortened to {deckel} characters.'
        ),
        "redaktion.hinweis.baumtitel": "Title of the tree shortened to {deckel} characters.",
        "redaktion.hinweis.baumbeschreibung": (
            "Description of the tree shortened to {deckel} characters."
        ),
        "redaktion.hinweis.angabe": '"{titel}": the field "{schluessel}" is not taken over.',
        "redaktion.hinweis.schlagworte": (
            '"{titel}": keywords limited to {anzahl} × {zeichen} characters.'
        ),
        "redaktion.hinweis.werte": '"{titel}": unknown values removed from {schluessel}.',
        "redaktion.hinweis.rahmen": "Frame: {schluessel} limited to {anzahl} values.",
        "redaktion.hinweis.inhalte": (
            "{anzahl} materials are not known to the chat and were not taken over."
        ),
        "action.ablauf.unbekannt": "This workflow does not exist here or is switched off.",
        "action.ablauf.wahlVeraltet": "This choice no longer applies — the workflow has moved on.",
        "action.ablauf.anmeldung": "Please sign in to WLO for this workflow.",
        "action.ablauf.server": (
            "I can't start this workflow right now: the connected WLO service doesn't offer a "
            "tool it needs (yet)."),
        "action.ablauf.dokumentLesenAus": (
            "This workflow reads a document – that is not switched on here right now. I'm happy "
            "to help you without it."),
        "action.ablauf.anmeldungHinweis": (
            "For the guided workflow “{titel}”, please sign in to WLO — it then leads you step by "
            "step."),
        "action.ablauf.startdaten": (
            "This workflow needs suitable start data from the page that embeds the chat — it "
            "cannot start like this."),
        "action.ablauf.laeuftSchon": (
            "This workflow is already running here — it continues where it stands."),
        "action.ablauf.ersetzen": (
            "A workflow is about to start, but another one is still running in this "
            "conversation. A restart ends the running one (including a job it is waiting for). "
            "Do you want to restart?"),
        "action.ablauf.keinLauf": "No workflow is running in this conversation right now.",
        "action.ablauf.abbrechenFrage": (
            "Really cancel the workflow? This cannot be undone; a job it is waiting for ends "
            "too, an open approval lapses. What has been collected so far stays in your work "
            "state."),
        "action.ablauf.abbrechenFrageZurueck": (
            "Really cancel the workflow? This cannot be undone; a job it is waiting for ends "
            "too, an open approval lapses. What has been collected so far stays in your work "
            "state. To carry on instead, pick another answer."),
        "action.ablauf.abbrechenJa": "Cancel workflow",
        "action.ablauf.abgebrochenPerson": "The workflow has been cancelled.",
        "action.ablauf.neuStarten": "Restart",
        "action.ablauf.ersetzenOhneKnopf": (
            "The page wants to start a workflow, but another one is still running in this "
            "conversation. End it first (“new project”), then the page can start again."),
        "action.ablauf.konflikt": (
            "Your work was just changed elsewhere. Please try again."),
        "action.ablauf.fehler": "The workflow cannot continue at this point.",
        "action.ablauf.weiter": "Let's continue.",
        "action.ablauf.fertig": "The workflow is complete.",
        "action.ablauf.weiterKnopf": "Continue workflow",
        "action.ablauf.dochMitAblauf": "Use the workflow after all",
        "action.ablauf.auftragKnopf": "Check status",
        "action.ablauf.freigabeErneutKnopf": "Show the preview again",
        "action.ablauf.freigabeAbbrechenKnopf": "Cancel workflow",
        "action.ablauf.freigabeAbgebrochen": (
            "The workflow is cancelled. Nothing was changed in edu-sharing at this step."),
        "action.ablauf.freigabeAbgebrochenPlan": (
            "The workflow is cancelled. What the plan has already done stays in WLO; it will "
            "not be continued."),
        "action.ablauf.freigabeOhneAnmeldung": (
            "To change anything in edu-sharing I need you to be signed in. This click changed "
            "nothing."),
        "action.ablauf.freigabeSpaeter": (
            "The preview could not be fetched just now (WLO busy, no answer, or the sign-in was "
            "rejected) — nothing was changed. Try again shortly with “Show the preview again”."),
        "action.ablauf.freigabeAbgelaufen": (
            "The preview has expired — nothing was changed. Get a fresh one with “Show the "
            "preview again”."),
        "action.ablauf.freigabeKonflikt": (
            "The change is saved in WLO, but the workflow could not be updated just now — it "
            "ends here. Start it again if steps are still missing."),
        "action.ablauf.freigabeNichtMehrOffen": (
            "This preview belongs to a workflow that no longer waits for it (cancelled or shown "
            "again) — nothing was changed."),
        "action.ablauf.freigabeNurKnopf": (
            "Only you can approve this, with the button in the preview. This attempt did "
            "nothing."),
        # Paket N4 (Plan 2026-11-19): the approval box before a job that writes
        "action.ablauf.auftragFreigabeTitel": "Approve enrichment in edu-sharing",
        "action.ablauf.auftragFreigabeKopf": "{n} items will be enriched in edu-sharing",
        "action.ablauf.auftragFreigabeKopf1": "1 item will be enriched in edu-sharing",
        "action.ablauf.auftragFreigabeKopfFlow": "This job writes to edu-sharing: {flow}",
        "action.ablauf.auftragFreigabeBitte": " – please review and approve",
        "action.ablauf.auftragFreigabeAnzahl": "({n} items)",
        "action.ablauf.auftragFreigabeAnzahl1": "(1 item)",
        "action.ablauf.auftragFreigabeSatz": (
            "This overwrites title, description, keywords, subject, level, audience, type and "
            "language – each item as a new version."),
        "action.ablauf.auftragFreigabeProbleme": "{n} items cannot be included:",
        "action.ablauf.auftragFreigabeProbleme1": "1 item cannot be included:",
        "action.ablauf.auftragFreigabeWeitere": "… and {n} more",
        "action.ablauf.auftragFreigabeKnoepfe": (
            "“Approve” starts the enrichment, “Cancel” leaves everything as it is."),
        "action.ablauf.auftragVerworfen": (
            "Cancelled – this preview will not overwrite anything in edu-sharing."),
        "action.ablauf.auftragVerworfenFrueher": (
            "This preview is cancelled. Your earlier approval may already have overwritten "
            "items."),
        "action.ablauf.auftragEntschieden.wasMetadaten": "the enrichment",
        "action.ablauf.auftragEntschieden.wasAuftrag": "the job",
        "action.ablauf.auftragEntschieden.laeuft": (
            "Your approval had already arrived, {was} is running."),
        "action.ablauf.auftragEntschieden.gestartet": (
            "Your approval had already arrived, {was} has been started. I cannot check its status "
            "right now."),
        "action.ablauf.auftragEntschieden.fertig": (
            "Your approval had already arrived, {was} has finished."),
        "action.ablauf.auftragEntschieden.fehler": (
            "Your approval had already arrived, {was} failed. Some items may have been "
            "overwritten anyway."),
        "action.ablauf.auftragEntschieden.abgebrochen": (
            "Your approval had already arrived, and it was cancelled here afterwards. Items may "
            "have been overwritten anyway, or still be."),
        "action.ablauf.auftragEntschieden.beendet": (
            "Your approval had already arrived, but I could not save the state. The job is no "
            "longer running. Items may already have been overwritten."),
        "action.ablauf.auftragEntschieden.unklar": (
            "Your approval had already arrived. Whether {was} is running is unclear. Check the "
            "items in edu-sharing before you approve again."),
        "action.ablauf.auftragEntschieden.vorbei": (
            "Your approval had already arrived and counts only once. This click did nothing."),
        "action.ablauf.auftragEntschieden.nichtAbgebrochen": "Cancelling had no effect. {satz}",
        "action.ablauf.auftragEntschieden.stoppen": "To stop it, use “{knopf}”.",
        "action.ablauf.auftragEntschieden.nichtGestartet": (
            "Your approval had already arrived, but {was} did not start. It overwrote nothing."),
        "action.ablauf.auftragEntschieden.verworfen": (
            "It was already cancelled. Nothing was started with this preview."),
        "action.ablauf.auftragEntschieden.verworfenFreigeben": (
            "You have already cancelled this preview. Nothing was started with it."),
        "action.ablauf.auftragEntschieden.neu": (
            "This preview had expired and there is a newer one. Nothing was started with this "
            "one."),
        "action.ablauf.auftragEntschieden.unbekannt": (
            "This click did nothing. What became of this preview is no longer known here."),
        "action.ablauf.auftragNichtGespeichert.beendet": (
            "I could not save the state. The job is no longer running. Items may already have been "
            "overwritten."),
        "action.ablauf.auftragNichtGespeichert.unklar": (
            "I could not save the state. Whether {was} is running is unclear. Check the items in "
            "edu-sharing before you approve again."),
        "action.ablauf.auftragStartUnklar": (
            "Whether {was} started is unclear. Check the items in edu-sharing before you approve "
            "again."),
        "action.ablauf.auftragErneutWarnung": (
            "Careful: your earlier approval may already have started something. If you approve "
            "again, it may run a second time."),
        "action.ablauf.freigabeAbgebrochenAuftrag": (
            "The workflow is cancelled. Your earlier approval may already have overwritten items. "
            "Please check in edu-sharing."),
        "action.ablauf.auftragFreigabeNeu": (
            "The preview had expired. Here it is again – please approve once more."),
        "action.ablauf.auftragFreigabeKeins": (
            "None of the items can be enriched ({n} with a problem). The enrichment does not "
            "start."),
        "action.ablauf.freigabeVorbereitet": (
            "The change is prepared and the page carries it out. The workflow ends here — start "
            "it again afterwards if steps are still missing."),
        "action.ablauf.auftragAbbrechenKnopf": "Cancel job",
        "action.ablauf.auftragAbbrechenJa": "Yes, cancel",
        "action.ablauf.auftragAbbrechenFrage": (
            "Do you really want me to cancel the running job? Its result will not arrive, and the "
            "workflow ends here."),
        "action.ablauf.auftragAbgebrochen": "The job is cancelled, the workflow ends here.",
        "action.ablauf.auftragSchonBeendet": "This job is no longer running.",
        "action.ablauf.auftragNurHierAbgebrochen": (
            "The workflow ends here. Without your sign-in I could not stop the job itself — it "
            "keeps running until it finishes, but nobody collects its result here."),
        "action.vorgang.neuFrage": (
            "A job is still running. If you start afresh, I will cancel it and its result will not "
            "arrive. Start afresh anyway?"),
        "action.vorgang.neuJa": "Yes, start afresh",
        "action.ablauf.auftragGesperrt": (
            "While this job is running, we can only continue once it is done. Tap “Check "
            "status” — or cancel it."),
        "action.ablauf.auftragGestartet": "A job is running in the background.",
        "action.vorgang.neu": "Fine, let's start afresh. Your previous work is closed.",
        "action.vorgang.geloescht": "Your work in progress has been deleted.",
        "action.vorgang.keiner": "There is no work in progress right now.",
        "action.vorgang.neuKnopf": "New project",
        "action.vorgang.loeschenKnopf": "Delete work in progress",
        "action.vorgang.loeschenFrage": (
            "Do you really want me to delete your work in progress? This includes all saved "
            "projects, closed ones too, and the document uploaded in this session. This cannot "
            "be undone."),
        "action.vorgang.loeschenJa": "Yes, delete",
        "action.ablauf.auftragAbgewiesen": (
            "I am not allowed to fetch the status of this job with your sign-in. Please sign in "
            "again and start the workflow once more."),
        "action.ablauf.auftragAbgelehnt": "The service declined the job.",
        "action.ablauf.auftragAbgelehntKonto": (
            "The service declined the job: your account is not yet enabled there."),
        "action.ablauf.auftragAbgelehntPerson": (
            "The service declined the job: it did not recognise a signed-in person – your sign-in "
            "has probably expired. Please sign in to WLO again and try once more."),
        "action.ablauf.auftragAbgelehntDirekt": (
            "The service declined the job: this only works through the WLO service with your "
            "sign-in – which isn't available here right now."),
        "action.ablauf.auftragAbgelehntTechnik": (
            "The service declined the job: the chatbot sent an outdated header (LEGACY_HEADERS). "
            "This is a setup error — please let the team know."),
        "action.ablauf.auftragLaeuft": (
            "The job is still running. Feel free to check back later — then tap “Check status”."),
        "action.ablauf.auftragTeil": (
            "Part {fertig} of {n} is done, part {naechster} is running. Tap “Check status” "
            "later."),
        "action.ablauf.auftragTeile": "This runs in {n} parts, one after the other.",
        "action.ablauf.auftragTeilGescheitert": (
            "Part {fertig} of {n} did not work, part {naechster} is running anyway. Tap “Check "
            "status” later."),
        "action.ablauf.auftragNichtAbrufbar": (
            "I can't fetch the status of the job right now. Please try again in a moment."),
        "action.ablauf.auftragLaeuftFortschritt": (
            "The job is still running – {fertig} of {gesamt} are done. Feel free to check back "
            "later – then tap “Check status”."),
        "action.ablauf.auftragSpaeterKnopf": "Continue later",
        "action.ablauf.auftragSpaeter": (
            "The indexing continues in WLO. You can choose “Check status” here at any time or "
            "come back later – I'll take you back then. This works until {datum}."),
        "action.ablauf.auftragOffen": (
            "The start gave no clear answer – the job may be running anyway, so I won't start it "
            "again. Tap “Check status” later, then I'll read what the materials show."),
        "action.ablauf.auftragOffenGelesen": (
            "I can't check whether the job ran – the service may have been busy. I'll read what "
            "the materials show now; if something is missing there, start the workflow again "
            "later."),
        "action.ablauf.auftragTeilUnklar": (
            "Whether part {teil} ran is unclear – I'll carry on with part {naechster}."),
        "action.ablauf.auftragVoll": (
            "Too many jobs are running at once right now, nothing was started. Please try again "
            "in about {minuten} minutes."),
        "action.ablauf.auftragVollOhneZeit": (
            "Too many jobs are running at once right now, nothing was started. Please try again "
            "in a few minutes."),
        "action.ablauf.auftragNichtErlaubt": (
            "This job is not enabled here – this is a setup matter."),
        "action.ablauf.auftragNichtVerfuegbar": (
            "This isn't available right now (the WLO service may be restarting). Please try "
            "again in a moment."),
        "action.ablauf.auftragNurUeberWlo": (
            "This job writes to WLO and only runs through the WLO service with your sign-in – "
            "which isn't available here right now."),
        "action.ablauf.auftragOhneVermerk": (
            "This job would write to WLO but is set up here without your approval – so I "
            "won't start it. This is a setup matter."),
        "action.ablauf.auftragStandWeg": (
            "The status can no longer be fetched. I'll read what is already on the materials – if "
            "the job is still running, parts may be missing; then read again later."),
        "action.ablauf.auftragBericht": "{n} materials described, {m} not.",
        "action.ablauf.auftragFehlgeschlagen": "The job in WLO failed{code}.",
        "action.ablauf.auftragLaeuftFortschrittFehler": (
            "The job is still running – {fertig} of {gesamt} are done, {fehlgeschlagen} failed. "
            "Feel free to check back later – then tap “Check status”."),
        "action.ablauf.metadatenOhneText": (
            "WLO can't create details for Markdown and text files right now."),
        "action.ablauf.baumZuBreit": (
            "The draft has {n} top-level nodes – WLO creates at most {max} in one step. "
            "Merge some top-level nodes, then it works."),
        "action.ablauf.schonMitten": (
            "You're already in the middle of “{titel}” – let's continue here, or “Restart”."),
        "action.ablauf.hierWeiter": "Continue here",
        "action.ablauf.gruendlichNurAngemeldet": (
            "“Read and enrich” needs a WLO sign-in – then WLO indexes the content of your "
            "files."),
        "action.ablauf.gruendlichNichtDa": (
            "“Read and enrich” isn't available here right now – the WLO service is not set "
            "up for it or not reachable."),
        "action.ablauf.gliederung.eine": (
            "The outline file “{name}” is stored in your personal area in WLO."),
        "action.ablauf.gliederung.mehrere": (
            "These outline files are stored in your personal area in WLO:"),
        "action.ablauf.gliederung.zeile": "“{name}”",
        "action.ablauf.gliederung.geloescht": "“{name}” has been deleted from WLO.",
        "action.ablauf.gliederung.behalten": "“{name}” stays in WLO: {grund}.",
        "action.ablauf.gliederung.unbestaetigt": (
            "“{name}”: the deletion is not confirmed – please check in WLO."),
        "action.ablauf.gliederung.gescheitert": (
            "“{name}” was not deleted – WLO reported an error."),
        "action.ablauf.gliederung.offen": "“{name}” has not been deleted yet.",
        "action.ablauf.gliederung.grund.not_found": (
            "it was not found (it may already be deleted)"),
        "action.ablauf.gliederung.grund.not_own": "it was not created by you",
        "action.ablauf.gliederung.grund.not_in_home": "it is not in your personal area",
        "action.ablauf.gliederung.grund.in_use": "it is in use (for example in a collection)",
        "action.ablauf.gliederung.grund.is_public": "it is public",
        "action.ablauf.gliederung.grund.is_reference": "it is a link to another item",
        "action.ablauf.gliederung.grund.not_checked": (
            "this could not be checked right now – please try again later"),
        "action.ablauf.gliederung.grund.is_a_collection": "this is a collection, not a file",
        "action.ablauf.gliederung.grund.is_a_folder": "this is a folder, not a file",
        "action.ablauf.gliederung.grund.not_a_record": "this is not a single record",
        "action.ablauf.gliederung.grund.sonst": "it was not deleted",
        "action.ablauf.gliederung.nichtVorbereitet": (
            "I could not prepare the deletion – nothing was deleted, everything is still in "
            "WLO."),
        "action.ablauf.gliederung.nichtVorbereitetPlan": (
            "I could not prepare the rest of the deletion. Some files may already be deleted – "
            "please check in WLO."),
        "action.ablauf.gliederung.nichtFreigegeben": (
            "The deletion was not carried out – nothing was deleted. Reason: {grund}."),
        "action.ablauf.gliederung.nichtFortgesetzt": (
            "The deletion was not continued – nothing was deleted with this click. "
            "Reason: {grund}."),
        "action.ablauf.gliederung.bindung.ohne_werkzeug": (
            "WLO does not offer deleting your own items right now"),
        "action.ablauf.gliederung.bindung.ohne_anmeldung": "you are no longer signed in",
        "action.ablauf.gliederung.bindung.sonst": (
            "the files can no longer be safely matched to this workflow"),
        "action.ablauf.gliederung.behaltenKnopf": "Keep in WLO",
        "action.ablauf.gliederung.behaltenGewaehlt": (
            "Alright – nothing was deleted, everything stays in WLO."),
        "action.ablauf.gliederung.behaltenGewaehltPlan": (
            "Alright – nothing more will be deleted. What is already deleted stays deleted."),
        "action.ablauf.auftragStandUnklar": (
            "The workflow ends here. Whether the job itself was cancelled is unclear – there was "
            "no answer. Please check the project or the materials in WLO before you start it "
            "again."),
        "action.ablauf.auftragLaeuftWeiter": (
            "The workflow ends here. I couldn't stop the job itself just now – it keeps running "
            "until it finishes, but nobody collects its result here."),
        "action.vorgang.auftragUnklar": (
            "Whether the running job was cancelled is unclear – please check the materials in "
            "WLO."),
        "action.vorgang.auftragLaeuftWeiter": (
            "I couldn't stop the running job just now – it keeps running until it finishes, but "
            "nobody collects its result here."),
        "action.ablauf.dateienSpaeter": (
            "The job is done, but I couldn't fetch its files just now. Please tap “Check status” "
            "again in a moment."),
        "action.ablauf.fehltNoch": (
            "Something is still missing for the next step. Keep working on this step, then tap "
            "“Continue workflow” again."),
        "action.curate.searchPill": "Search for content missing from {title}",
        "action.curate.searchPillPlain": "Search for missing content",
        "action.curate.noCompendium": (
            'The collection “{title}” has no editorial summary on file, so I '
            "cannot reliably tell what is still missing. I can summarise the "
            "existing content for you, or search for fitting materials."
        ),
        "action.lp.resetNotice": (
            "_Note: no new content was available, so the selection starts over._"
        ),
        "action.lp.noContents": (
            'I found no content in the collection "{title}" that a learning path '
            "could be built from."
        ),
        "action.lp.failed": 'Failed to build the learning path for "{title}". Please try again.',
        "material.askType": (
            "Which kind of material should I create on **{topic}**? Pick a type "
            "from the suggestions, or write \"Automatic\" and I will choose a "
            "fitting one myself."
        ),
        "material.askTopic": (
            "I will gladly create a material for you. On which **topic**? "
            "For example: \"Create a worksheet on photosynthesis for year 6\"."
        ),
        "material.genFailed": (
            "I could not create the **{label}** on *{topic}* just now. "
            "Please try again — it usually works on the second attempt. (Error number: {nummer})"
        ),
        "material.createFailed": "Could not create this material (Error number: {nummer})",
        "material.solutionsStub": (
            "## Solutions\n\n"
            "_Solutions will be added — reply with \"add solutions\" and I "
            "will fill in this section._"
        ),
        "completion.canvas.lead.du": (
            "I have created a **{label}** on *{topic}* for you."
        ),
        "completion.canvas.lead.sie": (
            "I have created a **{label}** on *{topic}* for you."
        ),
        "completion.sections": "Sections:",
        "completion.tasks": "Contains **{count} exercises**.",
        "completion.tasksWithSolutions": "Contains **{count} exercises** with solutions.",
        "completion.canvas.outro.du": (
            "You can see it in the canvas on the right — I can adjust it "
            "directly if you write something like \"make the exercises easier\" "
            "or \"add solutions\"."
        ),
        "completion.canvas.outro.sie": (
            "You can see it in the canvas on the right — I can adjust it "
            "directly if you write something like \"make the exercises easier\" "
            "or \"add solutions\"."
        ),
        "completion.inline.outro.du": (
            "The material is right below this message — you can save it as a "
            "PDF with the print button. Just tell me what should change "
            "(e.g. *\"make the exercises easier\"* or *\"add solutions\"*)."
        ),
        "completion.inline.outro.sie": (
            "The material is right below this message — you can save it as a "
            "PDF with the print button. Just tell me what should change "
            "(e.g. *\"make the exercises easier\"* or *\"add solutions\"*)."
        ),
        "completion.lp.lead.canvas": (
            "I have built the **learning path on *{topic}*** in the canvas "
            "on the right."
        ),
        "completion.lp.lead.inline": (
            "I have built the **learning path on *{topic}*** right below "
            "this message."
        ),
        "completion.lp.phases": "It is structured into these phases:",
        "completion.lp.outro.canvas": (
            "You can print it from the canvas, save it as Markdown, or tell me "
            "what should change (e.g. *\"make it easier, for year 5\"* or "
            "*\"add a step for consolidation\"*)."
        ),
        "completion.lp.outro.inline": (
            "You can save it as a PDF with the print button below, or tell me "
            "what should change (e.g. *\"make it easier, for year 5\"* or "
            "*\"add a step for consolidation\"*)."
        ),
        "links.typeFocus.ctaTopic": (
            "For {label} on “{topic}” check the search below — that is where "
            "you will find the filtered results."
        ),
        "links.typeFocus.ctaTopic.sie": (
            "For {label} on “{topic}” check the search below — that is where "
            "you will find the filtered results."
        ),
        "links.typeFocus.ctaPlain": (
            "For {label} on this topic check the search below — that is where "
            "you will find the filtered results."
        ),
        "links.typeFocus.ctaPlain.sie": (
            "For {label} on this topic check the search below — that is where "
            "you will find the filtered results."
        ),
        "guide.label.sourcePage": "Source page",
        "guide.label.learnMore": "Learn more",
        "links.claim.typeFocusCta": (
            "For {label} on this topic, click the search below — that is "
            "where you will find the filtered results. "
        ),
        "links.claim.typeFocusCta.sie": (
            "For {label} on this topic, click the search below — that is "
            "where you will find the filtered results. "
        ),
        "links.claim.fallbackLabel": "materials",
        "links.claim.searchHits": "matching results in the search",
        "links.claim.searchPointer": (
            "Look at the linked search below — that is where you will find "
            "matching results on this topic. "
        ),
        "links.claim.searchPointer.sie": (
            "Look at the linked search below — that is where you will find "
            "matching results on this topic. "
        ),
        "inline.title.learningPath": "Learning path",
        "inline.title.material": "Material",
        "inline.title.editedVersion": "Edited version",
        "inline.title.content": "Content",
        "inline.title.writePreview": "Change awaiting your approval",
        "inline.writePreview.frist": (
            "This approval is valid for {minuten} minutes from this preview."),
        "inline.writePreview.ask": (
            "Shall I go ahead? If something is off, tell me what to change."
        ),
        "inline.writePreview.askNurKnopf": (
            "To delete, press “{ja}” – this cannot be undone. Otherwise choose “{behalten}”."),
        "action.write.confirmChip": "Yes, go ahead",
        "write.chipStale": (
            "That preview no longer applies — this click did not carry anything out."),
        "write.chipDone": (
            "That has already been processed – the result is above; check in WLO if needed."),
        "write.chipDoneOpen": (
            "Below is another preview that is still open: shall I carry it out as shown? If "
            "you wanted something changed, just tell me."),
        "inline.writePreview.gekuerzt": "… (shortened)",
        "write.confirmOnlyByButton": (
            "To delete, please press the button below the preview. I will not do this from "
            "typed text – this message did not delete anything."),
        "write.confirmByButton": "Please confirm with the button below the preview.",
        "write.confirmNotByText": (
            "I could not confirm that from this message – nothing was carried out. The preview "
            "is no longer available; please have it shown again."),
        "write.chipStaleCurrentOnlyButton": (
            "That preview no longer applies — this click did not carry anything out. The "
            "preview that applies now is below: to delete, please press the button below it."),
        "write.chipDoneOpenOnlyButton": (
            "Below is another preview that is still open: to delete, please press the button "
            "below it."),
        "write.chipStaleCurrent": (
            "That preview no longer applies — this click did not carry anything out. The "
            "preview that applies now is below: shall I carry it out as shown? If you wanted "
            "something changed, just tell me."),
        "write.consentUnclear": (
            "So I could not check your last message. The preview is below once more — shall "
            "I carry it out unchanged? If you wanted something changed, just tell me again."
        ),
        "write.callerChanged": (
            "I cannot carry that out here: the preview was made under a WLO sign-in that "
            "does not apply in this window right now — for example in a new tab or after "
            "the sign-in expired. Nothing was changed. Sign in, then ask me again."
        ),
        "write.executeRejected": (
            "That did not go through — WLO rejected the change, and nothing "
            "was modified. Tell me what to do differently and I will put it "
            "up for approval again."
        ),
        "write.confirmRenewed": (
            "The approval was no longer valid — nothing was changed. The preview is below "
            "once more; please confirm it again."),
        "write.loginNeeded": (
            "WLO needs your own sign-in for this — nothing was changed. Please sign in and "
            "then ask me again."),
        "write.rejectedReason": "Reason: {grund}",
        "write.existsHint": (
            "There is already a record for this: “{titel}” ({kennung}). Shall I work with "
            "that one instead?"),
        "write.confirmExpired": (
            "The approval was no longer valid — nothing was changed. Just ask me again and I "
            "will present the change anew."),
        "write.nothingToChange": "There is nothing to change — WLO already has it this way.",
        "write.planOpen": (
            "Not everything is done yet — “Continue” carries on without a new approval (up to 30 "
            "minutes after the approval)."),
        "write.planExpired": (
            "The plan has expired or is no longer known — nothing further was changed; what was "
            "already done stays. Start it again — the new preview shows what is already there."),
        "write.planNone": "There is no open plan I could continue right now.",
        "write.timeoutNothingDone": (
            "WLO did not answer in time — nothing was changed. Just ask me again and I will show "
            "you the preview anew."),
        "probe.trocken": "Dry run: {werkzeug} would have run here — nothing was written.",
        "write.planOnlyButton": (
            "Only you can continue this, with the “{knopf}” button – this message did not carry "
            "anything further out."),
        "write.planStillOpen": (
            "An earlier plan is not finished yet — nothing was changed. Finish it with “Continue” "
            "first; then I will gladly show you the new preview."),
        "write.planTooLarge": (
            "This plan is too large to confirm here — nothing was changed. Let us do it in "
            "smaller parts."),
        "write.planUnclearStart": (
            "WLO did not answer — whether the plan started is unclear. “Continue” resumes it if "
            "it did; otherwise I will tell you."),
        "write.planUnclear": (
            "The server did not answer. The plan remains; “Continue” resumes it safely."),
        "write.busy": (
            "WLO is busy right now — nothing has been carried out yet. Your approval still "
            "stands: tap “Yes, go ahead” again in a moment."),
        "write.busyWait": "WLO suggests waiting about {s} seconds.",
        "write.authUnclear": (
            "Your sign-in could not be checked just now — nothing has been carried out yet. Your "
            "approval still stands: tap “Yes, go ahead” again in a moment."),
        "write.planBusy": (
            "WLO is busy right now — nothing further has been changed yet. The plan remains; "
            "“Continue” resumes it in a moment."),
        "write.tooManyPlans": (
            "Five unfinished plans are already running under your sign-in — nothing was changed. "
            "Finish one of them first; then I will gladly show you the preview again."),
        "write.planBlocked": (
            "Continuing is not possible here right now — the tool is not enabled in this context. "
            "Nothing further was changed."),
        "action.plan.weiterKnopf": "Continue",
        "write.grund.alreadyDecided": "This suggestion has already been decided.",
        "write.grund.alreadySubmitted": "The item has already been submitted for review.",
        "write.grund.isAFolder": "That is a folder, not a single item.",
        "write.grund.isACollection": "That is a collection, not a single item.",
        "write.grund.notARecord": "That is not a single item.",
        "write.grund.isOriginal": (
            "The item sits in this collection as the original itself. Removing it would delete "
            "it — so nothing was changed."),
        "write.grund.alreadyProposed": (
            "The item has already been proposed for this collection. It is not in the "
            "collection; a second proposal is not possible."),
        "write.grund.noPendingProposal": (
            "There is no open proposal for this item in this collection."),
        "write.grund.noChange": "There is nothing to change: it is already as requested.",
        "write.grund.confirmUsed": (
            "This approval has already been used or WLO no longer knows it. Please request the "
            "change again."),
        "write.grund.forbidden": "This sign-in does not have the permission for that in WLO.",
        "write.grund.notInCollection": "The item is not in this collection.",
        "write.grund.notFound": (
            "WLO cannot find the target (any more) — it may have been moved or deleted."),
        "write.grund.notChecked": (
            "WLO could not be checked for this right now. Please ask me again in a moment."),
        "write.grund.refusedByWlo": "WLO did not accept the request as it is.",
        "write.grund.notStored": (
            "WLO accepted the request but stored nothing — usually this sign-in lacks the "
            "permission for it."),
        "write.proposalNotMarked": (
            "The item is now in the collection. Whether the proposal is marked as accepted is "
            "not certain; it may still show as open. Please do not accept it again."),
        "write.recordExists": (
            "The record has been created ({kennung}), but a step after that did not come back "
            "confirmed — for example the file or some of the details. Please do not create it "
            "again. Tell me what to add, or check in WLO what is missing."),
        "write.recordExistsOhneKennung": (
            "The record has been created, but a step after that did not come back confirmed — "
            "for example the file or some of the details. Please do not create it again. Check "
            "in WLO what is missing; then I will add it."),
        "write.collectionExists": (
            "The collection has been created ({kennung}), but its confirmation did not come "
            "back. Please do not create it again. Check in WLO whether title and description "
            "are right; otherwise I will add them."),
        "write.collectionExistsOhneKennung": (
            "The collection has been created, but its confirmation did not come back. Please "
            "do not create it again. Check in WLO whether title and description are right; "
            "otherwise I will add them."),
        "write.executeUnconfirmed": (
            "The change did not come back confirmed — from here I cannot tell "
            "whether it went through. Please check in WLO before trying again, "
            "otherwise it may end up there twice."
        ),
        "facets.narrowChip": "Only {label} ({count})",
        "facets.quotedValue": "“{value}”",
        "facets.unresolvedFilter": (
            "Note: I could not filter by {values} and searched more broadly "
            "instead."
        ),
        "facets.unresolvedLicense": (
            "Note: I do not know the licence {value}, so I find no materials with it."),
        "facets.licenseSuggestion": "Did you mean {values}?",
        "qr.passQuality": "Did that help?",
        "safety.krisenhilfeNamen": (
            "If this topic affects you personally right now: crisis support in Germany is free "
            "and available around the clock — 0800 111 0 111, 0800 111 0 222 or 116 123."
        ),
        "error.safetyBlocked": (
            "I could not process this request — it breaks our safety or "
            "content rules. Please try rephrasing it."
        ),
        "error.moderationUnavailable": (
            "I cannot have your message checked right now, so I would rather not "
            "answer. Please try again in a few minutes."
        ),
        "error.internal": (
            "Something went wrong on our side. Try again — if it "
            "keeps happening, let me know. (Error number: {nummer})"
        ),
        "error.answerFailed": (
            "I could not produce an answer just now. Try again — it usually "
            "works on the second attempt. (Error number: {nummer})"
        ),
        "error.retryChip": "Try again",
        "error.delegationExpired": (
            "Your sign-in on this page has expired. Please reload the page."),
        "error.connectionLost": (
            "The connection to the page dropped before my answer was finished. Please send your "
            "message again."),
        "error.llmBusy": (
            "There are a lot of requests at once right now, and I can't get through. "
            "Please try again in a minute."
        ),
        "agent.incomplete": (
            "I did not get through this one — the request was too broad. Try "
            "again with a narrower question."
        ),
        "agent.failed": (
            "I could not produce an answer just now. Try again — it usually "
            "works on the second attempt."
        ),
        "agent.delivered": "Here is the result.",
        "agent.frage": "Please choose below.",
        "agent.entwurf": "Here is a draft — edit, download or accept it below.",
        "context.stock.both": (
            "I can see {materials} materials and {skills} approved guides for it."
        ),
        "context.stock.materials": "I can see {materials} materials in it.",
        "context.stock.skills": "I can see {skills} approved guides for it.",
        "curation.failed": "The curation analysis could not be created.",
        "curation.error": "Error during the curation analysis. Please try again.",
        "learningPath.failed": "The learning path could not be created.",
        "learningPath.error": "Error while creating the learning path. Please try again.",
        "auth.readOnly": "Just search, no sign-in",
    },
}


def bot_text(locale: Locale, key: str, **params: object) -> str:
    """The bot's sentence for ``key`` in ``locale``, with ``params`` substituted."""
    return render(BOT_TEXT, locale, key, **params)
