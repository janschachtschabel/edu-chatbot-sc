/**
 * Karte „Werk und eigene Fassung“ der Ansicht „Sicherung“ (Paket 12).
 *
 * Die Werksfassung kommt mit jeder Version aus dem Repository (Seed im Abbild); die gelebte steht
 * in der Datenbank. Die Sätze versprechen nur, was der Server tut: Umschalten verliert nichts (die
 * andere Fassung liegt still), der Werksabgleich fasst Angepasstes nie an.
 */
import type { CataloguePart } from './catalogue-part';

export const FASSUNGEN: CataloguePart = {
  de: {
    'fassungen.title': 'Werk und eigene Fassung',
    'fassungen.lead':
      'Fast jeder Bereich hat eine Werksfassung (sie kommt mit jeder neuen Version) und, sobald Sie '
      + 'etwas ändern, eine eigene Fassung. Hier sehen Sie, welche gerade gilt, und können '
      + 'wechseln. Unveränderte Bereiche übernehmen eine neue Werksfassung beim nächsten Start von '
      + 'selbst, Ihre eigenen Fassungen bleiben, wie sie sind.',
    'fassungen.unavailable':
      'Dieses Abbild bringt keine Werksfassung mit (CONFIG_SEED_DIR zeigt auf kein Verzeichnis).',
    'fassungen.summary':
      '{werk} auf der Werksfassung · {eigen} angepasst, davon {neu} mit neuer Werksfassung',
    'fassungen.filter.legend': 'Anzeigen',
    'fassungen.filter.angepasst': 'Angepasst',
    'fassungen.filter.neu': 'Neue Werksfassung',
    'fassungen.filter.alle': 'Alle',
    'fassungen.empty.angepasst': 'Nichts angepasst — alle Bereiche stehen auf der Werksfassung.',
    'fassungen.empty.neu': 'Keine angepasste Fassung wartet auf eine neue Werksfassung.',
    'fassungen.empty.alle': 'Keine Bereiche.',
    'fassungen.status.werk': 'Werk',
    'fassungen.status.werk-veraltet': 'Werk · neue Fassung kommt beim nächsten Start',
    'fassungen.status.eigen': 'Angepasst',
    'fassungen.status.eigen-neues-werk': 'Angepasst · neue Werksfassung verfügbar',
    'fassungen.status.nur-eigen': 'Nur eigene Fassung (keine Werksfassung vorhanden)',
    'fassungen.status.werk-entfernt': 'Im Studio gelöscht',
    'fassungen.status.werk-fehlt': 'Fehlt noch',
    'fassungen.eigeneLiegt': 'Ihre eigene Fassung ist abgelegt.',
    'fassungen.zweiteLiegt': 'Eine zweite eigene Fassung ist abgelegt.',
    'fassungen.aktiv': 'Gilt jetzt:',
    'fassungen.wahl.werk': 'Werksfassung',
    'fassungen.wahl.eigen': 'Eigene Fassung',
    'fassungen.schalterHint':
      'Mit Haken: Diese Fassung benutzt der Chatbot gerade. Beim Wechsel wird die andere abgelegt, '
      + 'nicht gelöscht – Sie können jederzeit zurück.',
    'fassungen.ohneEigene':
      'Noch keine eigene Fassung — sie entsteht, sobald Sie den Bereich im Editor ändern.',
    'fassungen.aktualisieren': 'Jetzt aktualisieren',
    'fassungen.keinWerk': 'Für diesen Bereich gibt es keine Werksfassung.',
    'fassungen.zweiEigene':
      'Hier gibt es zwei eigene Fassungen: Eine gilt, eine ist abgelegt. Abgelegt werden kann nur '
      + 'eine. Für den Wechsel zur Werksfassung löschen Sie zuerst die abgelegte. Möchten Sie lieber '
      + 'die abgelegte behalten, tauschen Sie die beiden vorher.',
    'fassungen.tauschen': 'Die beiden eigenen Fassungen tauschen',
    'fassungen.verwerfen': 'Abgelegte Fassung löschen',
    'fassungen.verwerfenFrage':
      'Abgelegte Fassung von {area} endgültig löschen? Die Fassung, die gerade gilt, bleibt.',
    'fassungen.verwerfenJa': 'Endgültig löschen',
    'fassungen.verwerfenNein': 'Behalten',
    'fassungen.verworfen':
      '{area}: abgelegte Fassung gelöscht. Sie können jetzt zur Werksfassung wechseln.',
    'fassungen.verworfenNurEigen': '{area}: abgelegte Fassung gelöscht.',
    'fassungen.verwerfenLaeuft': 'Wird gelöscht …',
    'fassungen.imEditor': 'Im Editor öffnen',
    'fassungen.felderCaption.gelebt': 'Unterschiede je Feld',
    'fassungen.felderCaption.eigene': 'Abgelegte Fassung je Feld',
    'fassungen.felderRegion.gelebt': 'Unterschiede je Feld für {area}',
    'fassungen.felderRegion.eigene': 'Abgelegte Fassung von {area} je Feld',
    'fassungen.spalte.feld': 'Feld',
    'fassungen.spalte.werk': 'Werksfassung',
    'fassungen.spalte.gelebt': 'Eigene Fassung',
    'fassungen.spalte.eigene': 'Abgelegt',
    'fassungen.feldFehlt': '— fehlt',
    'fassungen.felderWeitere.one': '{count} weiteres Feld weicht ab — siehe Rohansicht.',
    'fassungen.felderWeitere.other': '{count} weitere Felder weichen ab — siehe Rohansicht.',
    'fassungen.rohansicht.gelebt': 'Rohansicht (Zeilen-Vergleich)',
    'fassungen.rohansicht.eigene': 'Rohansicht der abgelegten Fassung',
    'fassungen.restore': 'Werksfassung wiederherstellen',
    'fassungen.diffShow': 'Unterschied zeigen',
    'fassungen.diffHide': 'Unterschied ausblenden',
    'fassungen.diffLegend': '− Werksfassung · + geltende Fassung',
    'fassungen.diffNone': 'Kein Unterschied.',
    'fassungen.diffRegion': 'Unterschied für {area}',
    'fassungen.diffEigeneLegend': 'Abgelegte Fassung gegen die Werksfassung (− Werksfassung · + abgelegt)',
    'fassungen.diffEigeneRegion': 'Abgelegte Fassung von {area}',
    'fassungen.switching': 'Wird umgeschaltet …',
    'fassungen.switchedWerk': '{area}: Die Werksfassung gilt jetzt, Ihre eigene Fassung ist abgelegt.',
    'fassungen.updatedWerk': '{area}: auf die aktuelle Werksfassung aktualisiert.',
    'fassungen.switchedGeprueft':
      '{area}: Ihre Fassung bleibt, die aktuelle Werksfassung gilt als gesehen.',
    'fassungen.markGeprueft': 'Als geprüft markieren',
    'fassungen.geprueftHint':
      '„Als geprüft markieren“ behält Ihre Fassung und merkt die aktuelle Werksfassung als gesehen — bis zur nächsten neuen.',
    'fassungen.switchedEigen': '{area}: Ihre eigene Fassung gilt wieder.',
    'fassungen.restored': '{area}: Werksfassung wiederhergestellt.',
    'fassungen.abgleich': 'Werksabgleich starten',
    'fassungen.abgleichRunning': 'Werksabgleich läuft …',
    'fassungen.abgleichHint':
      'Geschieht auch bei jedem Start von selbst: Fehlende Bereiche kommen dazu, unveränderte '
      + 'übernehmen die neue Werksfassung, unveränderte ohne Werksfassung fallen weg. Angepasste '
      + 'und gelöschte Bereiche bleiben, wie sie sind.',
    'fassungen.abgleichDone':
      'Werksabgleich: {neu} neu, {aktualisiert} aktualisiert, {neues_werk} angepasst mit '
      + 'neuer Werksfassung.',
    'fassungen.abgleichOhneWerk':
      'Nicht mehr im Werk: {entfernt} entfernt, {verwaist} angepasst und deshalb behalten.',
    'fassungen.abgleichNachtrag':
      '{uebersprungen} übersprungen (inzwischen geändert — der nächste Abgleich sieht sie neu), '
      + '{konflikt} nicht angelegt, weil ihre Kennung nicht verwendbar ist (schon vergeben '
      + 'oder ungültig).',
    'fassungen.backupHinweis':
      'Sicherungen und Snapshots enthalten nur die Fassung, die gerade gilt, nicht die abgelegte.',
  },
  en: {
    'fassungen.title': 'Factory and own version',
    'fassungen.lead':
      'Almost every area has a factory version (it ships with each release) and, once you change '
      + 'something, an own version. Here you see which one is in use and can switch. Unchanged '
      + 'areas take over a new factory version on the next start; your own versions stay as they '
      + 'are.',
    'fassungen.unavailable':
      'This image ships no factory version (CONFIG_SEED_DIR points to no directory).',
    'fassungen.summary':
      '{werk} on the factory version · {eigen} customized, {neu} of them with a new factory '
      + 'version',
    'fassungen.filter.legend': 'Show',
    'fassungen.filter.angepasst': 'Customized',
    'fassungen.filter.neu': 'New factory version',
    'fassungen.filter.alle': 'All',
    'fassungen.empty.angepasst': 'Nothing customized — every area is on the factory version.',
    'fassungen.empty.neu': 'No customized version is waiting for a new factory version.',
    'fassungen.empty.alle': 'No areas.',
    'fassungen.status.werk': 'Factory',
    'fassungen.status.werk-veraltet': 'Factory · new version arrives on the next start',
    'fassungen.status.eigen': 'Customized',
    'fassungen.status.eigen-neues-werk': 'Customized · new factory version available',
    'fassungen.status.nur-eigen': 'Own version only (no factory version)',
    'fassungen.status.werk-entfernt': 'Deleted in the studio',
    'fassungen.status.werk-fehlt': 'Not there yet',
    'fassungen.eigeneLiegt': 'Your own version is set aside.',
    'fassungen.zweiteLiegt': 'A second own version is set aside.',
    'fassungen.aktiv': 'In use:',
    'fassungen.wahl.werk': 'Factory version',
    'fassungen.wahl.eigen': 'Own version',
    'fassungen.schalterHint':
      'With a check mark: the chatbot is using this version. Switching sets the other one aside, it '
      + 'is not deleted – you can go back at any time.',
    'fassungen.ohneEigene':
      'No own version yet — it appears once you change the area in the editor.',
    'fassungen.aktualisieren': 'Update now',
    'fassungen.keinWerk': 'There is no factory version of this area.',
    'fassungen.zweiEigene':
      'There are two own versions here: one is in use, one is set aside. Only one can be set aside. '
      + 'To switch to the factory version, delete the one set aside first. If you would rather keep '
      + 'that one, swap the two before.',
    'fassungen.tauschen': 'Swap the two own versions',
    'fassungen.verwerfen': 'Delete the version set aside',
    'fassungen.verwerfenFrage':
      'Permanently delete the version of {area} set aside? The version in use stays.',
    'fassungen.verwerfenJa': 'Delete permanently',
    'fassungen.verwerfenNein': 'Keep it',
    'fassungen.verworfen':
      '{area}: version set aside deleted. You can now switch to the factory version.',
    'fassungen.verworfenNurEigen': '{area}: version set aside deleted.',
    'fassungen.verwerfenLaeuft': 'Deleting …',
    'fassungen.imEditor': 'Open in editor',
    'fassungen.felderCaption.gelebt': 'Differences per field',
    'fassungen.felderCaption.eigene': 'Version set aside, per field',
    'fassungen.felderRegion.gelebt': 'Differences per field for {area}',
    'fassungen.felderRegion.eigene': 'Version of {area} set aside, per field',
    'fassungen.spalte.feld': 'Field',
    'fassungen.spalte.werk': 'Factory version',
    'fassungen.spalte.gelebt': 'Own version',
    'fassungen.spalte.eigene': 'Set aside',
    'fassungen.feldFehlt': '— missing',
    'fassungen.felderWeitere.one': '{count} more field differs — see the raw view.',
    'fassungen.felderWeitere.other': '{count} more fields differ — see the raw view.',
    'fassungen.rohansicht.gelebt': 'Raw view (line comparison)',
    'fassungen.rohansicht.eigene': 'Raw view of the version set aside',
    'fassungen.restore': 'Restore factory version',
    'fassungen.diffShow': 'Show differences',
    'fassungen.diffHide': 'Hide differences',
    'fassungen.diffLegend': '− factory version · + version in use',
    'fassungen.diffNone': 'No differences.',
    'fassungen.diffRegion': 'Differences for {area}',
    'fassungen.diffEigeneLegend': 'Version set aside against the factory version (− factory · + set aside)',
    'fassungen.diffEigeneRegion': 'Version of {area} set aside',
    'fassungen.switching': 'Switching …',
    'fassungen.switchedWerk': '{area}: the factory version is in use now, your own version is set aside.',
    'fassungen.updatedWerk': '{area}: updated to the current factory version.',
    'fassungen.switchedGeprueft':
      '{area}: your version stays, the current factory version counts as seen.',
    'fassungen.markGeprueft': 'Mark as reviewed',
    'fassungen.geprueftHint':
      '“Mark as reviewed” keeps your version and records the current factory version as seen — until the next new one.',
    'fassungen.switchedEigen': '{area}: your own version is in use again.',
    'fassungen.restored': '{area}: factory version restored.',
    'fassungen.abgleich': 'Run factory sync',
    'fassungen.abgleichRunning': 'Factory sync running …',
    'fassungen.abgleichHint':
      'Also happens on every start: missing areas are added, unchanged ones take over the new '
      + 'factory version, unchanged ones without a factory version are dropped. Customized and '
      + 'deleted areas stay as they are.',
    'fassungen.abgleichDone':
      'Factory sync: {neu} new, {aktualisiert} updated, {neues_werk} customized with a new '
      + 'factory version.',
    'fassungen.abgleichOhneWerk':
      'No longer in the factory version: {entfernt} removed, {verwaist} customized and '
      + 'therefore kept.',
    'fassungen.abgleichNachtrag':
      '{uebersprungen} skipped (changed meanwhile — the next sync sees them again), {konflikt} '
      + 'not created because their id cannot be used (already taken or invalid).',
    'fassungen.backupHinweis':
      'Backups and snapshots hold only the version in use, not the one set aside.',
  },
};
