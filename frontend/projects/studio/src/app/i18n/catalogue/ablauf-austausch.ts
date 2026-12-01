/**
 * Plan 2026-12-01 (IE-1…IE-4): Abläufe als YAML importieren und exportieren, Anleitung für die KI
 * (`views/ablauf-austausch.component.ts`).
 */
import type { CataloguePart } from './catalogue-part';

export const ABLAUF_AUSTAUSCH: CataloguePart = {
  de: {
    'ablaufAustausch.titel': 'Als YAML austauschen',
    'ablaufAustausch.hinweis':
      'Einen Ablauf als YAML-Datei importieren — etwa einen, den eine KI mit der Anleitung '
      + 'geschrieben hat. Er wird geprüft und ist aus, bis du ihn testest und einschaltest.',
    'ablaufAustausch.waehlen': 'YAML-Datei wählen',
    'ablaufAustausch.importieren': 'YAML importieren …',
    'ablaufAustausch.anleitungLaden': 'Anleitung für KI herunterladen',
    'ablaufAustausch.anleitungKopieren': 'Anleitung kopieren',
    'ablaufAustausch.anleitungGeladen': 'Anleitung heruntergeladen.',
    'ablaufAustausch.anleitungKopiert':
      'Anleitung kopiert — füge sie in den Chat mit der KI ein und beschreibe deinen Ablauf.',
    'ablaufAustausch.anleitungFehler':
      'Die Anleitung ließ sich nicht kopieren. Lade sie stattdessen herunter.',
    'ablaufAustausch.gelesen': 'Gelesen: „{titel}“ ({kennung})',
    'ablaufAustausch.befunde.one':
      'Die Prüfung meldet einen Befund — so lässt sich der Ablauf nicht speichern. Korrigiere '
      + 'die Datei (etwa mit der KI) und importiere sie erneut.',
    'ablaufAustausch.befunde.other':
      'Die Prüfung meldet {count} Befunde — so lässt sich der Ablauf nicht speichern. Korrigiere '
      + 'die Datei (etwa mit der KI) und importiere sie erneut.',
    'ablaufAustausch.warnungen': 'Hinweise (sperren den Import nicht):',
    'ablaufAustausch.neu': 'Neuer Ablauf. Er wird ausgeschaltet angelegt.',
    'ablaufAustausch.vorhanden':
      'Den Ablauf „{kennung}“ gibt es schon. Ersetzen überschreibt ihn und schaltet ihn aus — '
      + 'oder lege eine Kopie an.',
    'ablaufAustausch.anlegen': 'Importieren (ausgeschaltet)',
    'ablaufAustausch.ersetzen': 'Vorhandenen ersetzen',
    'ablaufAustausch.ersetzenFrage':
      '„{kennung}“ wirklich ersetzen? Der vorhandene Ablauf wird überschrieben und ist danach aus — '
      + 'auch wenn er gerade eingeschaltet ist.',
    'ablaufAustausch.ersetzenJa': 'Ja, ersetzen und ausschalten',
    'ablaufAustausch.ersetzenNein': 'Nicht ersetzen',
    'ablaufAustausch.kopieBefunde': 'Die Kopie besteht die Prüfung nicht — siehe die Befunde.',
    'ablaufAustausch.anleitungLadenFehler': 'Die Anleitung ließ sich nicht herunterladen.',
    'ablaufAustausch.alsKopie': 'Als Kopie „{kennung}“ anlegen',
    'ablaufAustausch.gespeichert': 'Importiert: {titel}. Er ist aus — teste ihn und schalte ihn dann ein.',
    'ablaufAustausch.konflikt':
      'Den Ablauf hat inzwischen jemand gespeichert oder angelegt. Bitte die Datei erneut importieren.',
    'ablaufAustausch.zuGross': 'Die Datei ist zu groß für einen Ablauf.',
    'ablaufAustausch.gesperrt':
      'Erst die offenen Änderungen speichern oder verwerfen — dann importieren.',
    'ablaufAustausch.exportieren': 'Als YAML herunterladen',
    'ablaufAustausch.exportierenEintrag': '„{title}“ als YAML herunterladen',
    'ablaufAustausch.exportiert': 'Heruntergeladen: {datei} (gespeicherter Stand).',
  },
  en: {
    'ablaufAustausch.titel': 'Exchange as YAML',
    'ablaufAustausch.hinweis':
      'Import a workflow as a YAML file — for example one an AI wrote with the guide. It is '
      + 'checked and stays off until you test it and switch it on.',
    'ablaufAustausch.waehlen': 'Choose a YAML file',
    'ablaufAustausch.importieren': 'Import YAML …',
    'ablaufAustausch.anleitungLaden': 'Download guide for AI',
    'ablaufAustausch.anleitungKopieren': 'Copy guide',
    'ablaufAustausch.anleitungGeladen': 'Guide downloaded.',
    'ablaufAustausch.anleitungKopiert':
      'Guide copied — paste it into the chat with the AI and describe your workflow.',
    'ablaufAustausch.anleitungFehler': 'The guide could not be copied. Download it instead.',
    'ablaufAustausch.gelesen': 'Read: “{titel}” ({kennung})',
    'ablaufAustausch.befunde.one':
      'The check reports one finding — the workflow cannot be saved like this. Fix the file '
      + '(for example with the AI) and import it again.',
    'ablaufAustausch.befunde.other':
      'The check reports {count} findings — the workflow cannot be saved like this. Fix the file '
      + '(for example with the AI) and import it again.',
    'ablaufAustausch.warnungen': 'Notes (do not block the import):',
    'ablaufAustausch.neu': 'New workflow. It is created switched off.',
    'ablaufAustausch.vorhanden':
      'The workflow “{kennung}” already exists. Replacing overwrites it and switches it off — '
      + 'or create a copy.',
    'ablaufAustausch.anlegen': 'Import (switched off)',
    'ablaufAustausch.ersetzen': 'Replace existing',
    'ablaufAustausch.ersetzenFrage':
      'Really replace “{kennung}”? The existing workflow is overwritten and switched off — even '
      + 'if it is currently on.',
    'ablaufAustausch.ersetzenJa': 'Yes, replace and switch off',
    'ablaufAustausch.ersetzenNein': 'Do not replace',
    'ablaufAustausch.kopieBefunde': 'The copy does not pass the check — see the findings.',
    'ablaufAustausch.anleitungLadenFehler': 'The guide could not be downloaded.',
    'ablaufAustausch.alsKopie': 'Create as copy “{kennung}”',
    'ablaufAustausch.gespeichert': 'Imported: {titel}. It is off — test it, then switch it on.',
    'ablaufAustausch.konflikt':
      'Someone has saved or created this workflow in the meantime. Please import the file again.',
    'ablaufAustausch.zuGross': 'The file is too large for a workflow.',
    'ablaufAustausch.gesperrt': 'Save or discard the open changes first — then import.',
    'ablaufAustausch.exportieren': 'Download as YAML',
    'ablaufAustausch.exportierenEintrag': 'Download “{title}” as YAML',
    'ablaufAustausch.exportiert': 'Downloaded: {datei} (saved version).',
  },
};
