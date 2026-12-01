/**
 * Abläufe als YAML austauschen (Plan 2026-12-01, IE-1 bis IE-4) — unter der Liste der Abläufe.
 *
 * - **Import:** eine YAML-Datei wählen → `POST /api/config/ablauf-import-vorbereiten` (liest,
 *   schaltet aus, prüft, schreibt nichts) → die Person sieht Titel, Befunde und ob die Kennung
 *   vergeben ist → „Importieren“, „Ersetzen“ oder „Als Kopie“. Gespeichert wird über
 *   `PUT /api/config/file` — derselbe Weg wie der Reiter „Rohtext“, mit denselben Prüfungen.
 * - **Anleitung für die KI:** `GET /api/config/ablauf-anleitung` herunterladen oder kopieren.
 * - **Export** des gewählten Ablaufs: {@link ablaufExportieren}, aufgerufen von der Gruppe.
 *
 * Die bestehende Bearbeitung bleibt unberührt; ein importierter Ablauf ist aus, bis die Redaktion
 * ihn testet und einschaltet.
 */
import {
  ChangeDetectionStrategy, Component, type ElementRef, Injector, afterNextRender, computed, inject,
  input, output, signal, viewChild,
} from '@angular/core';

import { AblaufApi, type ImportVorbereitet } from '../core/ablauf-api.service';
import { ConfigApi } from '../core/config-api.service';
import { saveBlob } from '../core/download';
import { StudioApiError } from '../core/studio-api-error';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { describeAreaError } from '../schema-form/area-doc-editor';

/** Wie `MAX_ZEICHEN` am Endpunkt — größere Dateien gar nicht erst schicken. */
export const IMPORT_MAX_ZEICHEN = 300_000;
const ANLEITUNG_DATEI = 'boerdi-ablauf-anleitung.md';

/** Den gespeicherten Stand eines Ablaufs als `<kennung>.yaml` herunterladen (IE-1). */
export async function ablaufExportieren(
  config: ConfigApi, key: string, kennung: string,
): Promise<void> {
  const datei = await config.fileText(`${key}.yaml`);
  saveBlob(new Blob([datei.content], { type: 'application/yaml' }), `${kennung}.yaml`);
}

let zaehler = 0;

@Component({
  selector: 'studio-ablauf-austausch',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './ablauf-austausch.component.scss',
  template: `
    <section class="ax" [attr.aria-labelledby]="id + '-titel'">
      <h4 class="ax-titel" [id]="id + '-titel'">{{ t('ablaufAustausch.titel') }}</h4>
      <p class="ax-hinweis">{{ t('ablaufAustausch.hinweis') }}</p>

      <input #datei type="file" class="ax-datei" accept=".yaml,.yml,application/yaml,text/yaml"
             [attr.aria-label]="t('ablaufAustausch.waehlen')" tabindex="-1"
             (change)="dateiGewaehlt($event)" />
      <div class="ax-knoepfe">
        <!-- zweites Review IE, Befund 9: der Grund der Sperre gehört zum gesperrten Knopf -->
        <button #importKnopf type="button" class="cs-btn" [disabled]="gesperrt() || busy()"
                [attr.aria-describedby]="sperrId()" (click)="datei.click()">{{ t('ablaufAustausch.importieren') }}</button>
        <button type="button" class="cs-btn" [disabled]="anleitungBusy()"
                (click)="anleitungLaden()">{{ t('ablaufAustausch.anleitungLaden') }}</button>
        <button type="button" class="cs-btn" [disabled]="anleitungBusy()"
                (click)="anleitungKopieren()">{{ t('ablaufAustausch.anleitungKopieren') }}</button>
      </div>
      @if (gesperrt() && sperrGrund()) {
        <p class="cs-state" [id]="id + '-sperre'">{{ sperrGrund() }}</p>
      }

      @if (vorbereitet(); as v) {
        <div #ergebnis class="ax-ergebnis" role="group" tabindex="-1"
             [attr.aria-labelledby]="id + '-ergebnis'">
          <p class="ax-name" [id]="id + '-ergebnis'">
            {{ t('ablaufAustausch.gelesen', { titel: v.titel, kennung: v.kennung }) }}</p>
          @if (v.pruefung.befunde.length > 0) {
            <p class="cs-state cs-state--error">
              {{ plural('ablaufAustausch.befunde', v.pruefung.befunde.length) }}</p>
            <ul class="ax-liste">
              @for (b of v.pruefung.befunde; track $index) { <li>{{ b.text }}</li> }
            </ul>
          } @else {
            @if (v.pruefung.warnungen.length > 0) {
              <p class="cs-state">{{ t('ablaufAustausch.warnungen') }}</p>
              <ul class="ax-liste">
                @for (w of v.pruefung.warnungen; track $index) { <li>{{ w }}</li> }
              </ul>
            }
            @if (v.vorhanden) {
              <p class="cs-state">{{ t('ablaufAustausch.vorhanden', { kennung: v.kennung }) }}</p>
            } @else {
              <p class="cs-state">{{ t('ablaufAustausch.neu') }}</p>
            }
          }
          <div class="ax-knoepfe">
            @if (v.pruefung.befunde.length === 0) {
              @if (v.vorhanden && rueckfrage()) {
                <!-- Review IE, Befund 8: Ersetzen nimmt einen womöglich eingeschalteten Ablauf aus
                     dem Betrieb — erst nach Rückfrage, der Fokus auf der harmlosen Wahl -->
                <p class="cs-state cs-state--error ax-frage" role="alert">
                  {{ t('ablaufAustausch.ersetzenFrage', { kennung: v.kennung }) }}</p>
                <button type="button" class="cs-btn cs-btn--danger" [disabled]="busy() || gesperrt()" [attr.aria-describedby]="sperrId()"
                        (click)="speichern('ersetzen')">{{ t('ablaufAustausch.ersetzenJa') }}</button>
                <button #neinKnopf type="button" class="cs-btn" [disabled]="busy()"
                        (click)="rueckfrage.set(false)">{{ t('ablaufAustausch.ersetzenNein') }}</button>
              } @else if (v.vorhanden) {
                <button type="button" class="cs-btn cs-btn--danger" [disabled]="busy() || gesperrt()" [attr.aria-describedby]="sperrId()"
                        (click)="ersetzenFragen()">{{ t('ablaufAustausch.ersetzen') }}</button>
                <button type="button" class="cs-btn cs-btn--primary" [disabled]="busy() || gesperrt()" [attr.aria-describedby]="sperrId()"
                        (click)="speichern('kopie')">
                  {{ t('ablaufAustausch.alsKopie', { kennung: freieKopie()(v.kennung) }) }}</button>
              } @else {
                <button type="button" class="cs-btn cs-btn--primary" [disabled]="busy() || gesperrt()" [attr.aria-describedby]="sperrId()"
                        (click)="speichern('neu')">{{ t('ablaufAustausch.anlegen') }}</button>
              }
            }
            <button type="button" class="cs-btn" [disabled]="busy()" (click)="abbrechen()">
              {{ t('action.cancel') }}</button>
          </div>
        </div>
      }
      @if (fehler()) {
        <p class="cs-state cs-state--error" role="alert">{{ fehler() }}</p>
      }
      <p class="cs-status" aria-live="polite">{{ meldung() }}</p>
    </section>
  `,
})
export class AblaufAustauschComponent {
  /** Solange gesperrt (die Gruppe arbeitet, oder ein Entwurf ist offen), wird nichts gespeichert. */
  readonly gesperrt = input(false);
  /** Warum gesperrt — steht unter den Knöpfen. */
  readonly sperrGrund = input('');
  /** Die nächste freie Kennung für eine Kopie (`GroupDocuments.freeCopyId`). */
  readonly freieKopie = input.required<(kennung: string) => string>();
  /** Nach dem Speichern: der Schlüssel (`06-ablaeufe/<id>`) — die Gruppe lädt neu und öffnet ihn. */
  readonly importiert = output<string>();

  private readonly api = inject(AblaufApi);
  private readonly config = inject(ConfigApi);
  private readonly lang = inject(StudioLanguageService);
  protected readonly t = this.lang.t;
  protected readonly plural = this.lang.plural;
  protected readonly id = `ax-${++zaehler}`;

  readonly vorbereitet = signal<ImportVorbereitet | null>(null);
  readonly fehler = signal('');
  readonly meldung = signal('');
  readonly busy = signal(false);
  readonly anleitungBusy = signal(false);
  /** Der Text der gewählten Datei — „Als Kopie“ bereitet ihn mit neuer Kennung noch einmal vor. */
  private text = '';
  private readonly ergebnis = viewChild<ElementRef<HTMLElement>>('ergebnis');
  private readonly importKnopf = viewChild<ElementRef<HTMLElement>>('importKnopf');
  private readonly neinKnopf = viewChild<ElementRef<HTMLElement>>('neinKnopf');
  /** Steht die Rückfrage vor dem Ersetzen offen? */
  readonly rueckfrage = signal(false);
  /** Die Kennung des Sperrgrunds — nur, solange er dasteht. */
  readonly sperrId = computed(() => (this.gesperrt() && this.sperrGrund() ? `${this.id}-sperre` : null));
  private readonly injector = inject(Injector);

  async dateiGewaehlt(event: Event): Promise<void> {
    const feld = event.target as HTMLInputElement;
    const datei = feld.files?.[0];
    // Dieselbe Datei soll ein zweites Mal wählbar sein (nach dem Korrigieren).
    feld.value = '';
    if (!datei) return;
    this.verwerfen();
    if (datei.size > IMPORT_MAX_ZEICHEN * 4) {
      this.fehler.set(this.t('ablaufAustausch.zuGross'));
      return;
    }
    this.busy.set(true);
    try {
      this.text = await datei.text();
      if (this.text.length > IMPORT_MAX_ZEICHEN) {
        this.fehler.set(this.t('ablaufAustausch.zuGross'));
        return;
      }
      this.vorbereitet.set(await this.api.importVorbereiten(this.text));
      // Das Ergebnis erscheint unter den Knöpfen — der Fokus holt es ins Bild und sagt es an.
      afterNextRender(() => this.ergebnis()?.nativeElement.focus(), { injector: this.injector });
    } catch (err) {
      this.fehler.set(describeAreaError(err, this.t));
    } finally {
      this.busy.set(false);
    }
  }

  async speichern(art: 'neu' | 'ersetzen' | 'kopie'): Promise<void> {
    let v = this.vorbereitet();
    if (!v || this.gesperrt()) return;
    this.busy.set(true);
    this.fehler.set('');
    try {
      if (art === 'kopie') {
        // Neu vorbereitet: der Server setzt die Kennung ins Dokument und prüft noch einmal.
        v = await this.api.importVorbereiten(this.text, this.freieKopie()(v.kennung));
        if (v.vorhanden) {
          // Zweites Review IE, Befund 7: die Kopie-Kennung ist inzwischen vergeben. Die alte
          // Vorschau bleibt — die neue böte „Ersetzen“ für einen Ablauf an, den niemand gewählt hat.
          this.fehler.set(this.t('ablaufAustausch.konflikt'));
          return;
        }
        if (v.pruefung.befunde.length > 0) {
          // Die Kopie besteht die Prüfung nicht: ihre Befunde zeigen. Die Knöpfe fallen weg — der
          // Fokus geht auf das Ergebnis (zweites Review IE, Befund 8; WCAG 2.4.3).
          this.vorbereitet.set(v);
          this.fehler.set(this.t('ablaufAustausch.kopieBefunde'));
          afterNextRender(() => this.ergebnis()?.nativeElement.focus(), { injector: this.injector });
          return;
        }
      }
      await this.config.saveFileText(v.pfad, v.inhalt,
        art === 'ersetzen' && v.version !== null ? { expected_version: v.version } : { create: true });
      const key = v.pfad.replace(/\.yaml$/, '');
      this.verwerfen();
      this.meldung.set(this.t('ablaufAustausch.gespeichert', { titel: v.titel }));
      this.importiert.emit(key);
      this.fokusAufImport();
    } catch (err) {
      this.fehler.set(err instanceof StudioApiError && err.status === 409
        ? this.t('ablaufAustausch.konflikt') : describeAreaError(err, this.t));
    } finally {
      this.busy.set(false);
    }
  }

  /** „Ersetzen“ fragt erst nach (Review IE, Befund 8). */
  ersetzenFragen(): void {
    this.rueckfrage.set(true);
    afterNextRender(() => this.neinKnopf()?.nativeElement.focus(), { injector: this.injector });
  }

  /** „Abbrechen“: das Ergebnis verschwindet samt Knopf — der Fokus geht zurück zum Import
   *  (Review IE, Befund 7; WCAG 2.4.3). */
  abbrechen(): void {
    this.verwerfen();
    this.fokusAufImport();
  }

  private fokusAufImport(): void {
    afterNextRender(() => this.importKnopf()?.nativeElement.focus(), { injector: this.injector });
  }

  verwerfen(): void {
    this.rueckfrage.set(false);
    this.vorbereitet.set(null);
    this.fehler.set('');
    this.meldung.set('');
  }

  async anleitungLaden(): Promise<void> {
    await this.mitAnleitung((text) => {
      saveBlob(new Blob([text], { type: 'text/markdown' }), ANLEITUNG_DATEI);
      return this.t('ablaufAustausch.anleitungGeladen');
    }, 'ablaufAustausch.anleitungLadenFehler');
  }

  async anleitungKopieren(): Promise<void> {
    await this.mitAnleitung(async (text) => {
      await navigator.clipboard.writeText(text);
      return this.t('ablaufAustausch.anleitungKopiert');
    }, 'ablaufAustausch.anleitungFehler');
  }

  /** `fehlerText`: was sonst schiefging (Zwischenablage, Download) — je Aktion (Review IE). */
  private async mitAnleitung(
    tun: (text: string) => string | Promise<string>, fehlerText: string,
  ): Promise<void> {
    this.anleitungBusy.set(true);
    this.fehler.set('');
    this.meldung.set('');
    try {
      this.meldung.set(await tun(await this.api.anleitung()));
    } catch (err) {
      this.fehler.set(err instanceof StudioApiError
        ? describeAreaError(err, this.t) : this.t(fehlerText));
    } finally {
      this.anleitungBusy.set(false);
    }
  }
}
