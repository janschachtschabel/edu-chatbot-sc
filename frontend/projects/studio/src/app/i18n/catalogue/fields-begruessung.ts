/**
 * Feldtexte (ST-1) der Seiten Begrüßung (`01-base/welcome-config`) und
 * Kontext-Aktionen (`01-base/context-actions`).
 *
 * Schlüsselschema aller `fields-*.ts`: siehe `fields-layer-doc.ts`. Die
 * Wirkungen stammen aus dem Lader `services/config_loader/widget.py` (samt
 * Rückfällen), dem Widget (`ui/src/widget/guide-mode-config.ts`,
 * `ui/src/shell/lifecycle.ts`, `ui/src/shell/input-routing.ts`) und dem
 * Backend (`graph/nodes/context_greeting.py`, `domain/page_host.py`,
 * `services/direct_actions.py`). Nicht ausgewertet wird `ContextPill.url`: der Lader reicht
 * es nicht weiter. `ContextPill.params` ist seit Paket 15 aus dem Modell genommen.
 */
import type { CataloguePart } from './catalogue-part';

/**
 * Review R5b-5: wann ein Ablauf-Chip (Start-Chip oder Seiten-Pill) erscheint — dieselben
 * Bedingungen wie `services/ablauf/startchip.startbar` des Backends, an beiden Feldern gleich.
 */
const BEDINGUNGEN_DE =
  'Der Chip erscheint nur, wenn der Ablauf eingeschaltet ist, einen Knopf-Auslöser hat (Knopf, '
  + 'KI schlägt vor oder Seite), keine Pflichtfelder in den Startdaten verlangt und außer der '
  + 'Anmeldung keine offene Voraussetzung hat; sonst fehlt er. Ausgeschaltete Abläufe stehen in '
  + 'der Auswahl mit „ausgeschaltet“.';
const BEDINGUNGEN_EN =
  'The chip appears only if the workflow is switched on, has a button trigger (button, AI '
  + 'suggests or page), asks for no required fields in its start data and has no open '
  + 'precondition other than sign-in; otherwise it is missing. Switched-off workflows are marked '
  + '“switched off” in the list.';

export const FIELDS_BEGRUESSUNG: CataloguePart = {
  de: {
    // ── Begrüßung (01-base/welcome-config) ───────────────────────────
    'feld.WelcomeArea.welcome.label': 'Begrüßung',
    'feld.WelcomeArea.welcome.hint':
      'Begrüßungsblase und Start-Chips einer neuen Unterhaltung. Grüßt Boerdi auf einer erkannten '
      + 'Seite von selbst, entfallen sie; die Einbau-Attribute greeting und start-replies haben '
      + 'Vorrang.',
    'feld.WelcomeBlock.greeting.label': 'Begrüßungstext',
    'feld.WelcomeBlock.greeting.hint':
      'Text der Begrüßungsblase. Der Satz, dass hier eine KI antwortet, muss bleiben (EU AI Act); '
      + 'leer gilt ein eingebauter Text ohne diesen Satz.',
    'feld.WelcomeBlock.start_chips.label': 'Start-Chips',
    'feld.WelcomeBlock.start_chips.hint':
      'Chips unter der Begrüßung, in dieser Reihenfolge. „Text senden“ schickt die Beschriftung als '
      + 'Nachricht, „Ablauf starten“ startet den gewählten Ablauf (etwa die Führung über die '
      + 'Webseite). Leer: vier eingebaute Chips.',
    'feld.WelcomeBlock.greeting_en.label': 'Englischer Begrüßungstext',
    'feld.WelcomeBlock.greeting_en.hint':
      'Begrüßungstext für die englische Oberfläche; auch hier gehört der KI-Hinweis hinein. Leer: '
      + 'dort erscheint der deutsche Text.',

    // ── Start-Chips (StartChip) ──────────────────────────────────────
    'feld.StartChip.label.label': 'Beschriftung',
    'feld.StartChip.label.hint':
      'Text auf dem Chip. Bei „Text senden“ ist er zugleich die Nachricht, die der Klick sendet — '
      + 'als Bitte formulieren, die Boerdi versteht.',
    'feld.StartChip.label_en.label': 'Englische Beschriftung',
    'feld.StartChip.label_en.hint':
      'Chip-Text der englischen Oberfläche; bei „Text senden“ zugleich die gesendete Nachricht. '
      + 'Leer: deutscher Text.',
    'feld.StartChip.kind.label': 'Art',
    'feld.StartChip.kind.hint':
      '„Text senden“ schickt die Beschriftung als Nachricht, „Ablauf starten“ startet den gewählten '
      + 'Ablauf direkt — auch wenn die Beschriftung keiner seiner Wendungen gleicht.',
    'feld.StartChip.kind.wahl.text': 'Text senden',
    'feld.StartChip.kind.wahl.ablauf': 'Ablauf starten',
    'feld.StartChip.ablauf.label': 'Ablauf',
    'feld.StartChip.ablauf.hint':
      'Nur bei „Ablauf starten“. ' + BEDINGUNGEN_DE + ' Die Seite „Abläufe“ zeigt an jedem Ablauf, '
      + 'wo er als Start-Chip steht und ob er erscheint.',

    // ── Kontext-Aktionen (01-base/context-actions) ───────────────────
    'feld.ContextActionsArea.context_actions.label': 'Kontext-Aktionen',
    'feld.ContextActionsArea.context_actions.hint':
      'Begrüßung und Pills, mit denen sich Boerdi auf einer erkannten Seite von selbst meldet, '
      + 'einmal je Seite und Unterhaltung. Beim ersten Öffnen ersetzt das die normale Begrüßung.',
    'feld.ContextActionsBlock.enabled.label': 'Proaktive Begrüßung',
    'feld.ContextActionsBlock.enabled.hint':
      'Schaltet die Begrüßung samt Pills auf erkannten Seiten ein oder aus. Aus: Boerdi meldet '
      + 'sich nirgends von selbst, beim ersten Öffnen erscheint die normale Begrüßung.',
    'feld.ContextActionsBlock.report_url.label': 'Melde-Adresse',
    'feld.ContextActionsBlock.report_url.hint':
      'Ziel der Pills „Melden“. {node_id} wird durch die Kennung des Inhalts bzw. der '
      + 'Sammlung ersetzt, {collection_id} durch die der Sammlung. Leer: WLO-Formular „Inhalt '
      + 'vorschlagen“.',
    'feld.ContextActionsBlock.own_hosts.label': 'Eigene Hosts',
    'feld.ContextActionsBlock.own_hosts.hint':
      'Hostnamen der eigenen Websites, exakt oder als *.beispiel.de (nur Unterdomains). Eine '
      + 'Seite, die sonst nicht erkannt wird, gilt damit als eigene (home), sonst als fremd '
      + '(external). Leer: alles fremd.',
    'feld.ContextActionsBlock.greetings.label': 'Begrüßung je Seitentyp',
    'feld.ContextActionsBlock.greetings.hint':
      'Text je Seitentyp: collection, content, topic, search, home, external, editorial. '
      + 'Platzhalter: {title}, {bestand} (Satz mit Bestandszahlen), {query}, {host}. Leer: '
      + 'eingebauter Text.',
    'feld.ContextActionsBlock.greetings_en.label': 'Englische Begrüßungen',
    'feld.ContextActionsBlock.greetings_en.hint':
      'Begrüßung je Seitentyp für die englische Oberfläche, mit denselben Schlüsseln und '
      + 'Platzhaltern. Leer: deutscher Text.',
    'feld.ContextActionsBlock.pills.label': 'Pills je Seitentyp',
    'feld.ContextActionsBlock.pills.hint':
      'Pills unter der Begrüßung, je Seitentyp wie dort und in dieser Reihenfolge; höchstens acht '
      + 'erscheinen. Eine leere oder ungültige Liste bringt die eingebauten Pills zurück.',
    'feld.ContextActionsBlock.duplicate_greeting.label': 'Dubletten-Begrüßung',
    'feld.ContextActionsBlock.duplicate_greeting.hint':
      'Begrüßung auf einer fremden Seite, die WLO schon enthält, statt des Angebots, sie '
      + 'aufzunehmen. {title} ist der Titel des vorhandenen Eintrags. Leer: eingebauter Text.',
    'feld.ContextActionsBlock.duplicate_greeting_en.label': 'Englische Dubletten-Begrüßung',
    'feld.ContextActionsBlock.duplicate_greeting_en.hint':
      'Dubletten-Begrüßung für die englische Oberfläche, {title} wie dort. Leer: deutscher Text.',
    'feld.ContextActionsBlock.duplicate_pill_label.label': 'Dubletten-Pill',
    'feld.ContextActionsBlock.duplicate_pill_label.hint':
      'Text der einzigen Pill unter der Dubletten-Begrüßung; sie öffnet den vorhandenen Eintrag '
      + 'im Repository. Leer: eingebauter Text.',
    'feld.ContextActionsBlock.duplicate_pill_label_en.label': 'Englische Dubletten-Pill',
    'feld.ContextActionsBlock.duplicate_pill_label_en.hint':
      'Text dieser Pill für die englische Oberfläche. Leer: deutscher Text.',
    'feld.ContextActionsBlock.curate_prompt.label': 'Kuratier-Prompt',
    'feld.ContextActionsBlock.curate_prompt.hint':
      'Anweisung an das Sprachmodell für die Aktion curate_collection: das Soll laut Kompendium '
      + 'mit den vorhandenen Inhalten abgleichen. Ohne Kompendium kein Abgleich. Leer: eingebaute '
      + 'Anweisung.',

    // ── Pills je Seitentyp (ContextPill) ─────────────────────────────
    'feld.ContextPill.label.label': 'Beschriftung',
    'feld.ContextPill.label.hint':
      'Text auf der Pill. Bei „Text senden“ ist er zugleich die Nachricht, die der Klick sendet, '
      + 'also als Bitte formulieren, die Boerdi versteht. {title} wird durch Titel, Suchbegriff oder '
      + 'Host der Seite ersetzt.',
    'feld.ContextPill.label_en.label': 'Englische Beschriftung',
    'feld.ContextPill.label_en.hint':
      'Pill-Text für die englische Oberfläche; bei „Text senden“ zugleich die gesendete Nachricht. '
      + 'Leer: deutscher Text.',
    'feld.ContextPill.kind.wahl.text': 'Text senden',
    'feld.ContextPill.kind.wahl.action': 'Aktion ausführen',
    'feld.ContextPill.kind.wahl.report': 'Melden',
    'feld.ContextPill.kind.wahl.ablauf': 'Ablauf starten',
    'feld.ContextPill.kind.label': 'Art',
    'feld.ContextPill.kind.hint':
      'Art der Pill: „Text senden“ schickt die Beschriftung als Nachricht, „Aktion ausführen“ '
      + 'startet die gewählte Aktion direkt, „Melden“ öffnet die Melde-Adresse, „Ablauf starten“ '
      + 'startet den gewählten Ablauf. Ohne Art fällt die Pill weg.',
    'feld.ContextPill.action.label': 'Aktion',
    'feld.ContextPill.action.hint':
      'Nur bei „Aktion ausführen“; ohne Aktion fällt die Pill weg. browse_collection zeigt die '
      + 'Sammlungsinhalte, curate_collection prüft sie gegen das Kompendium, '
      + 'generate_learning_path baut einen Lernpfad, show_content_text holt den Volltext.',
    'feld.ContextPill.url.label': 'Adresse',
    'feld.ContextPill.url.hint':
      'Wird derzeit nicht ausgewertet: Pills „Melden“ führen immer zur Melde-Adresse.',
    'feld.ContextPill.ablauf.label': 'Ablauf',
    'feld.ContextPill.ablauf.hint':
      'Nur bei „Ablauf starten“: der Ablauf, den die Pill startet — derselbe Chip wie ein '
      + 'Start-Chip der Begrüßung. ' + BEDINGUNGEN_DE,
  },
  en: {
    'feld.WelcomeArea.welcome.label': 'Greeting',
    'feld.WelcomeArea.welcome.hint':
      'Greeting bubble and starting chips of a new conversation. If Boerdi greets on a recognised '
      + 'page of its own accord, they are left out; the embed attributes greeting and '
      + 'start-replies take precedence.',
    'feld.WelcomeBlock.greeting.label': 'Greeting text',
    'feld.WelcomeBlock.greeting.hint':
      'Text of the greeting bubble. The sentence saying that an AI is answering must stay (EU AI '
      + 'Act); if empty, a built-in text without that sentence applies.',
    'feld.WelcomeBlock.start_chips.label': 'Starting chips',
    'feld.WelcomeBlock.start_chips.hint':
      'Chips below the greeting, in this order. “Send text” sends the label as a message, “Start '
      + 'workflow” starts the chosen workflow (such as the guided tour of the website). Empty: four '
      + 'built-in chips.',
    'feld.WelcomeBlock.greeting_en.label': 'English greeting text',
    'feld.WelcomeBlock.greeting_en.hint':
      'Greeting text for the English interface; the AI notice belongs here too. Empty: the German '
      + 'text appears there.',
    'feld.StartChip.label.label': 'Label',
    'feld.StartChip.label.hint':
      'Text on the chip. For “Send text” it is also the message the click sends — phrase it as a '
      + 'request Boerdi understands.',
    'feld.StartChip.label_en.label': 'English label',
    'feld.StartChip.label_en.hint':
      'Chip text for the English interface; for “Send text” also the message that is sent. Empty: '
      + 'German text.',
    'feld.StartChip.kind.label': 'Kind',
    'feld.StartChip.kind.hint':
      '“Send text” sends the label as a message, “Start workflow” starts the chosen workflow '
      + 'directly — even if the label matches none of its phrases.',
    'feld.StartChip.kind.wahl.text': 'Send text',
    'feld.StartChip.kind.wahl.ablauf': 'Start workflow',
    'feld.StartChip.ablauf.label': 'Workflow',
    'feld.StartChip.ablauf.hint':
      'Only for “Start workflow”. ' + BEDINGUNGEN_EN + ' The Workflows page shows for each '
      + 'workflow where it is offered as a starting chip and whether it appears.',
    'feld.ContextActionsArea.context_actions.label': 'Context actions',
    'feld.ContextActionsArea.context_actions.hint':
      'Greeting and pills with which Boerdi speaks up on a recognised page of its own accord, '
      + 'once per page and conversation. On first opening this replaces the normal greeting.',
    'feld.ContextActionsBlock.enabled.label': 'Proactive greeting',
    'feld.ContextActionsBlock.enabled.hint':
      'Switches the greeting and its pills on recognised pages on or off. Off: Boerdi never '
      + 'speaks up of its own accord; on first opening the normal greeting appears.',
    'feld.ContextActionsBlock.report_url.label': 'Report address',
    'feld.ContextActionsBlock.report_url.hint':
      'Target of “Report” pills. {node_id} is replaced with the ID of the content or '
      + 'collection, {collection_id} with that of the collection. Empty: the WLO form for '
      + 'suggesting content.',
    'feld.ContextActionsBlock.own_hosts.label': 'Own hosts',
    'feld.ContextActionsBlock.own_hosts.hint':
      'Hostnames of our own websites, exact or as *.example.com (subdomains only). A page not '
      + 'recognised otherwise then counts as our own (home), else as foreign (external). Empty: '
      + 'all foreign.',
    'feld.ContextActionsBlock.greetings.label': 'Greeting per page kind',
    'feld.ContextActionsBlock.greetings.hint':
      'Text per page kind: collection, content, topic, search, home, external, editorial. '
      + 'Placeholders: {title}, {bestand} (sentence with holdings figures), {query}, {host}. '
      + 'Empty: built-in text.',
    'feld.ContextActionsBlock.greetings_en.label': 'English greetings',
    'feld.ContextActionsBlock.greetings_en.hint':
      'Greeting per page kind for the English interface, with the same keys and placeholders. '
      + 'Empty: German text.',
    'feld.ContextActionsBlock.pills.label': 'Pills per page kind',
    'feld.ContextActionsBlock.pills.hint':
      'Pills below the greeting, per page kind as there and in this order; at most eight appear. '
      + 'An empty or invalid list brings back the built-in pills.',
    'feld.ContextActionsBlock.duplicate_greeting.label': 'Duplicate greeting',
    'feld.ContextActionsBlock.duplicate_greeting.hint':
      'Greeting on a foreign page that WLO already holds, instead of the offer to add it. {title} '
      + 'is the title of the existing entry. Empty: built-in text.',
    'feld.ContextActionsBlock.duplicate_greeting_en.label': 'English duplicate greeting',
    'feld.ContextActionsBlock.duplicate_greeting_en.hint':
      'Duplicate greeting for the English interface, {title} as there. Empty: German text.',
    'feld.ContextActionsBlock.duplicate_pill_label.label': 'Duplicate pill',
    'feld.ContextActionsBlock.duplicate_pill_label.hint':
      'Text of the only pill below the duplicate greeting; it opens the existing entry in the '
      + 'repository. Empty: built-in text.',
    'feld.ContextActionsBlock.duplicate_pill_label_en.label': 'English duplicate pill',
    'feld.ContextActionsBlock.duplicate_pill_label_en.hint':
      'Text of this pill for the English interface. Empty: German text.',
    'feld.ContextActionsBlock.curate_prompt.label': 'Curation prompt',
    'feld.ContextActionsBlock.curate_prompt.hint':
      'Instruction to the language model for the curate_collection action: compare what the '
      + 'compendium calls for with the existing content. Without a compendium, no comparison. '
      + 'Empty: built-in instruction.',
    'feld.ContextPill.label.label': 'Label',
    'feld.ContextPill.label.hint':
      'Text on the pill. For “Send text” it is also the message the click sends, so phrase it as a '
      + 'request Boerdi understands. {title} is replaced with the title, search term or host of '
      + 'the page.',
    'feld.ContextPill.label_en.label': 'English label',
    'feld.ContextPill.label_en.hint':
      'Pill text for the English interface; for “Send text” also the message that is sent. Empty: '
      + 'German text.',
    'feld.ContextPill.kind.wahl.text': 'Send text',
    'feld.ContextPill.kind.wahl.action': 'Run action',
    'feld.ContextPill.kind.wahl.report': 'Report',
    'feld.ContextPill.kind.wahl.ablauf': 'Start workflow',
    'feld.ContextPill.kind.label': 'Kind',
    'feld.ContextPill.kind.hint':
      'Kind of pill: “Send text” sends the label as a message, “Run action” runs the chosen action '
      + 'directly, “Report” opens the report address, “Start workflow” starts the chosen workflow. '
      + 'Without a kind the pill is dropped.',
    'feld.ContextPill.action.label': 'Action',
    'feld.ContextPill.action.hint':
      'Only for “Run action”; without it the pill is dropped. browse_collection lists the '
      + 'collection, curate_collection checks it against the compendium, generate_learning_path '
      + 'builds a learning path, show_content_text gets the full text.',
    'feld.ContextPill.url.label': 'Address',
    'feld.ContextPill.url.hint':
      'Currently not evaluated: “Report” pills always lead to the report address.',
    'feld.ContextPill.ablauf.label': 'Workflow',
    'feld.ContextPill.ablauf.hint':
      'Only for “Start workflow”: the workflow the pill starts — the same chip as a starting chip '
      + 'of the greeting. ' + BEDINGUNGEN_EN,
  },
};
