/**
 * Materialformate (Paket 14, Phase D): Liste mit Filter und Suche, Detail mit gerenderter
 * Vorschau der Vorlage, Bearbeiten mit Live-Vorschau, Querbezüge zu Aliasen und Vorrang.
 */
import type { CataloguePart } from './catalogue-part';

export const MATERIAL_FORMATE: CataloguePart = {
  de: {
    'curated.materialFormate.typen.label': 'Materialtypen',
    'curated.materialFormate.typen.hint':
      'Was der Chatbot als Material erzeugen kann — je Typ die Vorlage, die das Modell als '
      + 'Gliederung bekommt.',
    'materialFormate.laedt': 'Materialtypen werden geladen …',
    'materialFormate.leer': 'Noch kein Materialtyp — mit „Neuer Materialtyp“ anlegen.',
    'materialFormate.liste': 'Materialtypen',
    'materialFormate.filter': 'Kategorie',
    'materialFormate.filter.alle': 'Alle ({n})',
    'materialFormate.filter.didaktisch': 'Didaktisch ({n})',
    'materialFormate.filter.analytisch': 'Analytisch ({n})',
    'materialFormate.suche': 'Name oder Kennung suchen',
    'materialFormate.keinTreffer': 'Kein Materialtyp passt zur Suche.',
    'materialFormate.neu': 'Neuer Materialtyp',
    'materialFormate.erstSpeichern':
      'Erst speichern oder verwerfen — dann lässt sich ein anderer Typ wählen.',
    'materialFormate.waehlen': 'Einen Materialtyp in der Liste wählen.',
    'materialFormate.kategorie.didaktisch': 'Didaktisch',
    'materialFormate.kategorie.analytisch': 'Analytisch',
    'materialFormate.reiter': 'Ansicht des Materialtyps',
    'materialFormate.reiter.vorschau': 'Vorschau',
    'materialFormate.reiter.bearbeiten': 'Bearbeiten',
    'materialFormate.vorlage': 'Vorlage',
    'materialFormate.vorlageLeer': 'Keine Vorlage hinterlegt — das Modell gliedert dann frei.',
    'materialFormate.angebot': 'So bietet der Chatbot ihn an',
    'materialFormate.chip': 'Chip-Text: {text}',
    'materialFormate.chipEn': 'Chip-Text (englisch): {text}',
    'materialFormate.aliase': 'Erkannt auch als: {liste}',
    'materialFormate.keineAliase': 'Kein Alias zeigt auf diesen Typ.',
    'materialFormate.aliasFehlt':
      'Zu „{text}“ zeigt kein Alias auf diesen Typ — die Wahl fiele auf „Automatisch“. '
      + 'Den Alias unter „Aliase und Vorrang“ ergänzen.',
    'materialFormate.vorrang.nur': 'Steht vorn für: {liste}',
    'materialFormate.vorrang.ausser': 'Steht vorn für alle Zielgruppen außer: {liste}',
    'materialFormate.vorrang.alle': 'Steht für alle Zielgruppen gleich vorn.',
    'materialFormate.vorrang.keine':
      'Steht für keine Zielgruppe vorn — unter „Aliase und Vorrang“ ist keine analytische '
      + 'Zielgruppe eingetragen.',
    'materialFormate.feld.id': 'Kennung',
    'materialFormate.feld.idHinweis': 'Nur a–z, Ziffern und _ — nach dem Anlegen fest.',
    'materialFormate.feld.label': 'Name',
    'materialFormate.feld.labelEn': 'Name (englisch)',
    'materialFormate.feld.labelEnHinweis': 'Leer: der deutsche Name gilt auch auf Englisch.',
    'materialFormate.feld.emoji': 'Symbol',
    'materialFormate.feld.kategorie': 'Kategorie',
    'materialFormate.feld.vorlage': 'Vorlage (Markdown, Anweisung an das Modell)',
    'materialFormate.livevorschau': 'Vorschau der Vorlage',
    // Der Widget-Renderer warnt bei externen Links mit diesem Schlüssel (`@boerdi/ui`).
    'link.external': 'Achtung! Externe URL.',
    'link.externalSr': 'externer Link, öffnet in neuem Tab',
    'materialFormate.fehler.id.format': 'Die Kennung darf nur a–z, Ziffern und _ enthalten.',
    'materialFormate.fehler.id.doppelt': 'Diese Kennung gibt es schon.',
    'materialFormate.fehler.label.leer': 'Bitte einen Namen angeben.',
    'materialFormate.fehler.kategorie': 'Bitte eine Kategorie wählen.',
    'materialFormate.speichern': 'Speichern',
    'materialFormate.anlegen': 'Anlegen',
    'materialFormate.speichert': 'Speichert …',
    'materialFormate.verwerfen': 'Verwerfen',
    'materialFormate.loeschen': 'Löschen',
    'materialFormate.loeschenFrage': 'Den Materialtyp „{name}“ wirklich löschen?',
    'materialFormate.loeschenJa': 'Ja, löschen',
    'materialFormate.abbrechen': 'Abbrechen',
    'materialFormate.gespeichert': 'Gespeichert.',
    'materialFormate.geloescht': 'Gelöscht.',
    'materialFormate.ungespeichert': 'Ungespeicherte Änderungen',
    'materialFormate.gemeinsam': 'Gemeinsam für alle Materialtypen',
    'materialFormate.gemeinsam.speichern': 'Einstellungen speichern',
    'materialFormate.gemeinsam.verwerfen': 'Einstellungen verwerfen',
    'materialFormate.agentWerkzeug': 'Im Agentenmodus als Werkzeug anbieten',
    'materialFormate.agentWerkzeug.hinweis':
      'Der Agent holt vor dem Schreiben neuen Materials die passende Vorlage (Werkzeug '
      + '„material_vorlage“). Aus: er schreibt Material ohne Vorlage.',
    'materialFormate.globalRules': 'Gemeinsame Regeln',
    'materialFormate.globalRules.hinweis':
      'Gelten für jeden didaktischen Typ — im Mustermodus vor den Vorgaben des Typs, im '
      + 'Agentenmodus mit jeder Vorlage. Leer: keine gemeinsamen Regeln.',
  },
  en: {
    'curated.materialFormate.typen.label': 'Material types',
    'curated.materialFormate.typen.hint':
      'What the chatbot can create as material — per type the template the model receives '
      + 'as its outline.',
    'materialFormate.laedt': 'Loading material types …',
    'materialFormate.leer': 'No material type yet — add one with “New material type”.',
    'materialFormate.liste': 'Material types',
    'materialFormate.filter': 'Category',
    'materialFormate.filter.alle': 'All ({n})',
    'materialFormate.filter.didaktisch': 'Didactic ({n})',
    'materialFormate.filter.analytisch': 'Analytical ({n})',
    'materialFormate.suche': 'Search name or ID',
    'materialFormate.keinTreffer': 'No material type matches the search.',
    'materialFormate.neu': 'New material type',
    'materialFormate.erstSpeichern':
      'Save or discard first — then another type can be chosen.',
    'materialFormate.waehlen': 'Choose a material type in the list.',
    'materialFormate.kategorie.didaktisch': 'Didactic',
    'materialFormate.kategorie.analytisch': 'Analytical',
    'materialFormate.reiter': 'View of the material type',
    'materialFormate.reiter.vorschau': 'Preview',
    'materialFormate.reiter.bearbeiten': 'Edit',
    'materialFormate.vorlage': 'Template',
    'materialFormate.vorlageLeer': 'No template — the model then structures freely.',
    'materialFormate.angebot': 'How the chatbot offers it',
    'materialFormate.chip': 'Chip text: {text}',
    'materialFormate.chipEn': 'Chip text (English): {text}',
    'materialFormate.aliase': 'Also recognised as: {liste}',
    'materialFormate.keineAliase': 'No alias points to this type.',
    'materialFormate.aliasFehlt':
      'No alias points from “{text}” to this type — the choice would fall back to '
      + '“Automatic”. Add the alias under “Aliases and priority”.',
    'materialFormate.vorrang.nur': 'Comes first for: {liste}',
    'materialFormate.vorrang.ausser': 'Comes first for every audience except: {liste}',
    'materialFormate.vorrang.alle': 'Comes first for every audience alike.',
    'materialFormate.vorrang.keine':
      'Comes first for no audience — no analytical audience is listed under “Aliases and '
      + 'priority”.',
    'materialFormate.feld.id': 'ID',
    'materialFormate.feld.idHinweis': 'Only a–z, digits and _ — fixed once created.',
    'materialFormate.feld.label': 'Name',
    'materialFormate.feld.labelEn': 'Name (English)',
    'materialFormate.feld.labelEnHinweis': 'Empty: the German name applies in English too.',
    'materialFormate.feld.emoji': 'Symbol',
    'materialFormate.feld.kategorie': 'Category',
    'materialFormate.feld.vorlage': 'Template (Markdown, instruction to the model)',
    'materialFormate.livevorschau': 'Template preview',
    'link.external': 'Caution! External URL.',
    'link.externalSr': 'external link, opens in a new tab',
    'materialFormate.fehler.id.format': 'The ID may only contain a–z, digits and _.',
    'materialFormate.fehler.id.doppelt': 'This ID already exists.',
    'materialFormate.fehler.label.leer': 'Please enter a name.',
    'materialFormate.fehler.kategorie': 'Please choose a category.',
    'materialFormate.speichern': 'Save',
    'materialFormate.anlegen': 'Create',
    'materialFormate.speichert': 'Saving …',
    'materialFormate.verwerfen': 'Discard',
    'materialFormate.loeschen': 'Delete',
    'materialFormate.loeschenFrage': 'Really delete the material type “{name}”?',
    'materialFormate.loeschenJa': 'Yes, delete',
    'materialFormate.abbrechen': 'Cancel',
    'materialFormate.gespeichert': 'Saved.',
    'materialFormate.geloescht': 'Deleted.',
    'materialFormate.ungespeichert': 'Unsaved changes',
    'materialFormate.gemeinsam': 'Shared by all material types',
    'materialFormate.gemeinsam.speichern': 'Save settings',
    'materialFormate.gemeinsam.verwerfen': 'Discard settings',
    'materialFormate.agentWerkzeug': 'Offer as a tool in agent mode',
    'materialFormate.agentWerkzeug.hinweis':
      'Before writing new material, the agent fetches the matching template (tool '
      + '“material_vorlage”). Off: it writes material without a template.',
    'materialFormate.globalRules': 'Shared rules',
    'materialFormate.globalRules.hinweis':
      'Apply to every didactic type — in pattern mode before the type’s outline, in agent '
      + 'mode with every template. Empty: no shared rules.',
  },
};
