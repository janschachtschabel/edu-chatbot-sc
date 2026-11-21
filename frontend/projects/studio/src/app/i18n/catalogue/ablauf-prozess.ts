/**
 * Die Prozessansicht eines Ablaufs und die Liste seiner Schritte (Plan 2026-11-20, Pakete B und D):
 * das Ablaufbild mit Art und Anhang je Kasten, die Übersicht „Verwendet“, das Verschieben in
 * Objektlisten und die Frage nach der Art bei „Neu“.
 *
 * Die älteren Texte des Bilds (`ablaufBild.titel`, `.zumSchritt`, `.modul` …) stehen weiter in
 * `ablaeufe-seite.ts`, die der Objektliste in `area-editor.ts`.
 *
 * `artWahl.<Auswahl-Schlüssel>.<wert>`: ein Satz je Art in der Auswahl bei „Neu“. Bewusst nicht
 * unter `feld.…`: dort lässt der Wächter in `fields.spec.ts` nur Beschriftung, Hilfetext und
 * Auswahlwerte zu. Dass jede Art ihren Satz hat, hält `ablauf-prozess.spec.ts` fest.
 */
import type { CataloguePart } from './catalogue-part';

export const ABLAUF_PROZESS: CataloguePart = {
  de: {
    // ── Ablaufbild ──────────────────────────────────────────────────
    'ablaufBild.label': 'Ablaufbild: die Schritte in ihrer Reihenfolge',
    'ablaufBild.hinweis':
      'Jeder Kasten ist ein Schritt: oben, was die Person dort liest oder was geschieht, darunter Art '
      + 'und Kennung. Gezeichnet ist der Weg zum nächsten Schritt; andere Wege stehen im Kasten '
      + '(„Ja → Ziel“), „← 4“ zählt die Schritte, die hierher springen. Ein Klick auf einen Kasten '
      + 'öffnet den Schritt in der Liste darunter und zeichnet seine Wege.',
    // Review Studio und Bedienbarkeit (U1, U2, Befunde 5 und 22)
    'ablaufBild.start': 'Start',
    'ablaufBild.textZitat': '„{text}“',
    'ablaufBild.endet.keine-regel': 'endet hier, wenn keine Regel greift',
    'ablaufBild.endet.ohne-ende': 'endet ohne Ende-Schritt',
    'ablaufBild.wenn.teil': 'Teil {name} da',
    'ablaufBild.wenn.gewaehlt': '{wert} gewählt',
    'ablaufBild.wenn.seite': 'Seite {muster}',
    'ablaufBild.legendeSchreibt': 'schreibt ins Repository',
    'ablaufBild.legendeWarn': 'dieses Ziel gibt es nicht',
    // Bild-Nachtrag: Ziele im Kasten, Wege eines Schritts, „Alle Wege zeigen“
    'ablaufBild.ziele': 'Schritt {id} führt zu',
    'ablaufBild.zielWege': 'Zum Schritt {id} – {wege}',
    'ablaufBild.zielFehlerName': 'Bei Fehler zum Schritt {id}',
    'ablaufBild.zielFehlt': 'Das Ziel {id} gibt es nicht',
    'ablaufBild.mehrZiele.one': '{count} weiteres Ziel zeigen',
    'ablaufBild.mehrZiele.other': '{count} weitere Ziele zeigen',
    'ablaufBild.wenigerZiele': 'Weniger Ziele zeigen',
    'ablaufBild.mehr': '+{count} weitere',
    'ablaufBild.weniger': 'weniger',
    'ablaufBild.von.one': '{count} Schritt springt hierher: {liste}',
    'ablaufBild.von.other': '{count} Schritte springen hierher: {liste}',
    'ablaufBild.wege': 'Wege im Bild',
    'ablaufBild.wegeGewaehlt': 'Nur Wege des gewählten Schritts',
    'ablaufBild.wegeAlle': 'Alle Wege zeigen',
    'ablaufBild.legendeEin': 'gepunktet: führt zum gewählten Schritt',
    // Befund 10: der Sprung steht vor „Verwendet“ und führt hinter das Bild
    'ablaufBild.ueberspringen': 'Übersicht überspringen',
    'ablaufBild.ende': 'Ende der Übersicht',
    'ablaufBild.schritt': 'Schritt {id}',
    'ablaufBild.schrittOhneKennung': 'Schritt ohne Kennung',
    'ablaufBild.ohneArt': 'ohne Art',
    'ablaufBild.ki.one': 'KI: {count} Werkzeug',
    'ablaufBild.ki.other': 'KI: {count} Werkzeuge',
    'ablaufBild.schreibt': 'schreibt ins Repository',
    'ablaufBild.zielUnbekannt': 'ein Ziel ist unbekannt',
    'ablaufBild.legende': 'Legende',
    'ablaufBild.marke.werkzeug': 'Werkzeug',
    'ablaufBild.marke.modul': 'UI-Modul',
    'ablaufBild.marke.flow': 'Kestra-Flow',
    'ablaufBild.marke.seite': 'Seite',
    'ablaufBild.legendeFehler': 'gestrichelt: bei Fehler',
    'ablaufBild.oben':
      'Das Ablaufbild steht oben im Abschnitt „Schritte“. Wohin ein Schritt führt, steht hier als Text.',

    // ── „Verwendet“ ─────────────────────────────────────────────────
    'ablaufVerwendet.titel': 'Verwendet',
    'ablaufVerwendet.werkzeuge': 'Werkzeuge',
    'ablaufVerwendet.module': 'UI-Module',
    'ablaufVerwendet.flows': 'Kestra-Flows',
    'ablaufVerwendet.seiten': 'Seiten',
    'ablaufVerwendet.schritte.one': '{count} Schritt',
    'ablaufVerwendet.schritte.other': '{count} Schritte',
    // Befund 10: mehr als fünf Schritte je Eintrag stehen hinter einem Aufklapper
    'ablaufVerwendet.schritteZeigen.one': '{count} Schritt zeigen',
    'ablaufVerwendet.schritteZeigen.other': '{count} Schritte zeigen',
    'ablaufVerwendet.schreibt': 'schreibt ins Repository',
    'ablaufVerwendet.seitenZahl.one': '{count} Seite',
    'ablaufVerwendet.seitenZahl.other': '{count} Seiten',
    'ablaufVerwendet.ersteSeite': 'Zur ersten Seite',

    // ── Objektliste: verschieben, „Neu“ mit Art ─────────────────────
    'objectList.moveUp': 'Nach oben',
    'objectList.moveUpEntry': '{title} nach oben verschieben',
    'objectList.moveDown': 'Nach unten',
    'objectList.moveDownEntry': '{title} nach unten verschieben',
    'objectList.moved': '{title}: jetzt Stelle {position} von {count}',
    // Review Studio, Befund 20: verschoben bei aktiver Suche — sie fällt, und die Ansage sagt es
    'objectList.movedSuche': '{title}: jetzt Stelle {position} von {count}. Die Suche ist aufgehoben.',
    // Befund 13: ein Schritt ohne „weiter“ fällt zum folgenden durch — die Reihenfolge ändert Wege
    'objectList.wegeTitel': 'Geänderte Wege — die Reihenfolge bestimmt, wohin ein Schritt ohne „weiter“ führt:',
    'objectList.wegGeaendert': '„{id}“ führt jetzt zu „{ziel}“.',
    'objectList.wegNeu': '„{id}“ führt jetzt zum neuen Schritt.',
    'objectList.wegEndet': '„{id}“ ist jetzt der letzte Schritt — der Ablauf endet dort ohne Ende-Schritt.',
    'objectList.artWahl': 'Neu in {group}: {feld} wählen',
    'objectList.artWahlAbbrechen': 'Abbrechen',

    // ── Ein Satz je Art eines Schritts ──────────────────────────────
    'artWahl.feld.Schritt.typ.nachricht': 'Zeigt einen Text — auf Wunsch mit Schnellantworten oder einer Frage.',
    'artWahl.feld.Schritt.typ.modul': 'Zeigt ein UI-Modul im Chat, etwa eine Auswahl oder den Upload.',
    'artWahl.feld.Schritt.typ.werkzeug': 'Ruft einen Dienst oder ein WLO-Werkzeug auf und speichert das Ergebnis als Teil.',
    'artWahl.feld.Schritt.typ.verzweigung': 'Entscheidet nach Regeln, mit welchem Schritt es weitergeht.',
    'artWahl.feld.Schritt.typ.agent': 'Die KI arbeitet mit der Person — nur mit den genannten Werkzeugen.',
    'artWahl.feld.Schritt.typ.auftrag': 'Startet einen Kestra-Flow über die b-api und holt sein Ergebnis.',
    'artWahl.feld.Schritt.typ.seite': 'Führt mit einem Chip auf eine Seite; auf Wunsch wartet der Ablauf, bis die Person dort ist.',
    'artWahl.feld.Schritt.typ.ende': 'Beendet den Ablauf.',
  },
  en: {
    'ablaufBild.label': 'Flow chart: the steps in their order',
    'ablaufBild.hinweis':
      'Each box is a step: on top what the person reads there or what happens, below its kind and id. '
      + 'The chart draws the path to the next step; other paths are listed in the box (“Yes → target”), '
      + '“← 4” counts the steps that jump here. Clicking a box opens the step in the list below and '
      + 'draws its paths.',
    'ablaufBild.start': 'Start',
    'ablaufBild.textZitat': '“{text}”',
    'ablaufBild.endet.keine-regel': 'ends here if no rule applies',
    'ablaufBild.endet.ohne-ende': 'ends without an end step',
    'ablaufBild.wenn.teil': 'part {name} exists',
    'ablaufBild.wenn.gewaehlt': '{wert} chosen',
    'ablaufBild.wenn.seite': 'page {muster}',
    'ablaufBild.legendeSchreibt': 'writes to the repository',
    'ablaufBild.legendeWarn': 'this target does not exist',
    'ablaufBild.ziele': 'Step {id} leads to',
    'ablaufBild.zielWege': 'Go to step {id} – {wege}',
    'ablaufBild.zielFehlerName': 'On error, go to step {id}',
    'ablaufBild.zielFehlt': 'The target {id} does not exist',
    'ablaufBild.mehrZiele.one': 'Show {count} more target',
    'ablaufBild.mehrZiele.other': 'Show {count} more targets',
    'ablaufBild.wenigerZiele': 'Show fewer targets',
    'ablaufBild.mehr': '+{count} more',
    'ablaufBild.weniger': 'fewer',
    'ablaufBild.von.one': '{count} step jumps here: {liste}',
    'ablaufBild.von.other': '{count} steps jump here: {liste}',
    'ablaufBild.wege': 'Paths in the chart',
    'ablaufBild.wegeGewaehlt': 'Only the paths of the selected step',
    'ablaufBild.wegeAlle': 'Show all paths',
    'ablaufBild.legendeEin': 'dotted: leads to the selected step',
    'ablaufBild.ueberspringen': 'Skip overview',
    'ablaufBild.ende': 'End of the overview',
    'ablaufBild.schritt': 'Step {id}',
    'ablaufBild.schrittOhneKennung': 'Step without id',
    'ablaufBild.ohneArt': 'no kind',
    'ablaufBild.ki.one': 'AI: {count} tool',
    'ablaufBild.ki.other': 'AI: {count} tools',
    'ablaufBild.schreibt': 'writes to the repository',
    'ablaufBild.zielUnbekannt': 'a target is unknown',
    'ablaufBild.legende': 'Legend',
    'ablaufBild.marke.werkzeug': 'Tool',
    'ablaufBild.marke.modul': 'UI module',
    'ablaufBild.marke.flow': 'Kestra flow',
    'ablaufBild.marke.seite': 'Page',
    'ablaufBild.legendeFehler': 'dashed: on error',
    'ablaufBild.oben':
      'The flow chart is at the top of the “Steps” section. Where a step leads is stated here as text.',

    'ablaufVerwendet.titel': 'In use',
    'ablaufVerwendet.werkzeuge': 'Tools',
    'ablaufVerwendet.module': 'UI modules',
    'ablaufVerwendet.flows': 'Kestra flows',
    'ablaufVerwendet.seiten': 'Pages',
    'ablaufVerwendet.schritte.one': '{count} step',
    'ablaufVerwendet.schritte.other': '{count} steps',
    'ablaufVerwendet.schritteZeigen.one': 'Show {count} step',
    'ablaufVerwendet.schritteZeigen.other': 'Show {count} steps',
    'ablaufVerwendet.schreibt': 'writes to the repository',
    'ablaufVerwendet.seitenZahl.one': '{count} page',
    'ablaufVerwendet.seitenZahl.other': '{count} pages',
    'ablaufVerwendet.ersteSeite': 'Go to the first page',

    'objectList.moveUp': 'Move up',
    'objectList.moveUpEntry': 'Move {title} up',
    'objectList.moveDown': 'Move down',
    'objectList.moveDownEntry': 'Move {title} down',
    'objectList.moved': '{title}: now position {position} of {count}',
    'objectList.movedSuche': '{title}: now position {position} of {count}. The search has been cleared.',
    'objectList.wegeTitel': 'Changed paths — the order decides where a step without “next” leads:',
    'objectList.wegGeaendert': '“{id}” now leads to “{ziel}”.',
    'objectList.wegNeu': '“{id}” now leads to the new step.',
    'objectList.wegEndet': '“{id}” is now the last step — the workflow ends there without an end step.',
    'objectList.artWahl': 'New in {group}: choose {feld}',
    'objectList.artWahlAbbrechen': 'Cancel',

    'artWahl.feld.Schritt.typ.nachricht': 'Shows a text — optionally with quick replies or a question.',
    'artWahl.feld.Schritt.typ.modul': 'Shows a UI module in the chat, such as a choice or the upload.',
    'artWahl.feld.Schritt.typ.werkzeug': 'Calls a service or a WLO tool and stores the result as a part.',
    'artWahl.feld.Schritt.typ.verzweigung': 'Decides by rules which step comes next.',
    'artWahl.feld.Schritt.typ.agent': 'The AI works with the person — using only the listed tools.',
    'artWahl.feld.Schritt.typ.auftrag': 'Starts a Kestra flow via the b-api and fetches its result.',
    'artWahl.feld.Schritt.typ.seite': 'Leads to a page with a chip; optionally the workflow waits until the person is there.',
    'artWahl.feld.Schritt.typ.ende': 'Ends the workflow.',
  },
};
