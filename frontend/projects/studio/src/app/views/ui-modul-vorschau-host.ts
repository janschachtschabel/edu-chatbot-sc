/**
 * Der Modul-Host der Studio-Vorschau (Paket U1-f, Plan §16 F-7).
 *
 * Module wirken nach außen nur über ihren Host (`MODUL_HOST`, Plan U-E7). Hier tut keine Methode
 * etwas außerhalb der Seite: Herunterladen, Drucken, Aktionen und Antworten werden über `melde`
 * angesagt. Links bekommen ihre echte Adresse (zum Ansehen); das Öffnen fängt die Vorschau-
 * Komponente beim Klick ab. Darstellung (`markdown`, `treffer`) läuft wie im Widget. Nachladen im
 * Themenbaum (U1-h, `zweig`) ruft kein Backend: angesagt, mit zwei Beispiel-Unterthemen.
 */
import type { SafeHtml } from '@angular/platform-browser';

import type { AblageRolle, AblageSchritt, AuftragSchritt, KartenAktion, ModulHost, TrefferUmgebung } from '@boerdi/ui-module';

/** Was die Vorschau ansagt: Katalog-Schlüssel und Werte. */
export type Melden = (key: string, params: Readonly<Record<string, string>>) => void;

export class VorschauModulHost implements ModulHost {
  /** Zählt die Beispiel-Uploads: je Datei eine eigene `upload_id` (Review der Oberfläche zu Paket U, 12). */
  private hochgeladen = 0;

  constructor(
    private readonly melde: Melden,
    private readonly render: (text: string) => SafeHtml,
    private readonly umgebung: () => TrefferUmgebung,
  ) {}

  herunterladen(dateiname: string): void {
    this.melde('uiModule.vorschau.herunterladen', { datei: dateiname });
  }

  drucken(titel: string): void {
    this.melde('uiModule.vorschau.drucken', { titel });
  }

  markdown(text: string): SafeHtml {
    return this.render(text);
  }

  link(url: string): { readonly href: string; readonly hinweis: string } {
    return { href: url, hinweis: '' };
  }

  treffer(): TrefferUmgebung {
    return this.umgebung();
  }

  aktion(name: KartenAktion, parameter: { readonly nodeId: string; readonly title: string }): void;
  aktion(name: 'mehrLaden', parameter: { readonly blockId: string }): void;
  aktion(name: KartenAktion | 'mehrLaden'): void {
    this.melde('uiModule.vorschau.aktion', { aktion: name });
  }

  beschaeftigt(): boolean {
    return false;
  }

  zweig(nodeId: string): Promise<Record<string, unknown>> {
    this.melde('uiModule.vorschau.zweig', { knoten: nodeId });
    return Promise.resolve({
      metadata: { title: '', generation: { boerdi: { quelle: 'wlo' } } },
      collection: [1, 2].map((n) => ({
        key: `k${n}`, title: `Beispiel-Unterthema ${n}`, nodeId: `vorschau-${nodeId}-${n}`.slice(0, 80),
      })),
    });
  }

  /** U3-2c: nichts wird hochgeladen — angesagt, mit einem Beispiel-Befund. Paket U4: mit der Rolle
   *  wie das Backend (bei `inhalt` Beispiel-Angaben) und je Datei einer eigenen `upload_id`. */
  hochladen(datei: File, onFortschritt?: (anteil: number) => void, rolle: AblageRolle = 'struktur'): Promise<Record<string, unknown>> {
    this.melde('uiModule.vorschau.hochladen', { datei: datei.name });
    onFortschritt?.(1);
    const nr = (this.hochgeladen++ % 1e12).toString(16).padStart(12, '0');
    return Promise.resolve({
      upload_id: `00000000-0000-4000-8000-${nr}`, name: datei.name, format: 'pdf', rolle,
      befund: { seiten: 12, woerter: 3400, abschnitte: 9, gliederung_art: 'nummeriert', warnungen: [] },
      ueberschriften_vorschau: ['Beispiel-Abschnitt 1', 'Beispiel-Abschnitt 2'],
      ...(rolle === 'inhalt' ? { angaben: { titel: datei.name, beschreibung: 'Beispiel-Beschreibung', schlagworte: [] } } : {}),
    });
  }

  /** U3-3b: nichts wird abgelegt — angesagt, mit einer Beispiel-Vorschau und „abgelegt“ je Datei. */
  ablegen(schritt: AblageSchritt): Promise<Record<string, unknown>> {
    this.melde('uiModule.vorschau.ablegen', { schritt: schritt.schritt });
    if (schritt.schritt === 'vorbereiten') {
      return Promise.resolve({
        batch_token: 'vorschau-0000000000', layout: 'folder', ordner: schritt.ordner,
        gesamt: schritt.eintraege.reduce((s, e) => s + e.groesse, 0),
        eintraege: schritt.eintraege.map((e, index) => ({ index, titel: e.titel, art: e.art, groesse: e.groesse,
          name: `${e.titel}.${e.art}` })),
        // P2: die Vorschau hält das Häkchen fest, wie es kam — der Knopf heißt wie im Betrieb
        erschliessen: schritt.erschliessen === true,
      });
    }
    if (schritt.schritt === 'datei') {
      schritt.onFortschritt?.(1);
      return Promise.resolve({ index: schritt.index, stand: 'stored', node_id: null, link: null,
        ordner_verweigert: false, bereits: false });
    }
    return Promise.resolve({ stand: 'stored', bereits: false });
  }

  /** K1b: kein Auftrag läuft wirklich — der Stand bleibt „läuft“ (still, er wird wiederholt
   *  gefragt); Abholen wird angesagt und geht nicht hin. */
  auftrag(schritt: AuftragSchritt): Promise<Record<string, unknown>> {
    if (schritt.schritt === 'stand') return Promise.resolve({ stand: 'laeuft' });
    this.melde('uiModule.vorschau.auftrag', {});
    return Promise.resolve({ gesendet: false });
  }

  antworten(_daten: Record<string, unknown>, text: string): void {
    this.melde('uiModule.vorschau.antworten', { text });
  }

  /** U2: die Vormerkung des Strukturentwurfs ändert sich bei jeder Bearbeitung — keine Ansage. */
  vormerken(): void {
    // In der Vorschau gibt es keine nächste Nachricht.
  }

  /** Plan 2026-12-15 (TE-2): in der Vorschau gibt es keine Gastseite mit großer Ansicht. */
  grosseAnsichtMoeglich(): boolean {
    return false;
  }

  grosseAnsicht(): void {
    // keine Gastseite
  }
}
