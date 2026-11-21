/**
 * Paket D (Plan 2026-11-20): „Neu“ fragt zuerst die Art — die Auswahl dazu.
 *
 * Je Art ein Knopf mit ihrem Namen und einem Satz, was sie tut (`entry-art.ts`). Darstellend: die
 * Liste legt an, diese Komponente meldet nur die Wahl oder den Abbruch. Beim Öffnen steht der Fokus
 * auf der ersten Art; Escape bricht ab (den Fokus zurück zu „Neu“ setzt die Liste).
 */
import { afterNextRender, ChangeDetectionStrategy, Component, ElementRef, inject, input, output } from '@angular/core';

import { StudioLanguageService } from '../i18n/studio-language.service';
import type { ArtWahl } from './entry-art';

@Component({
  selector: 'studio-art-wahl',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./schema-form.scss', './art-wahl.component.scss'],
  template: `
    <div class="ol-artwahl" role="group" [attr.aria-labelledby]="titelId()">
      <p class="sf-legend ol-artwahl-titel" [id]="titelId()">{{ titel() }}</p>
      <ul class="ol-arten">
        @for (art of arten(); track art.wert) {
          <li>
            <button type="button" class="ol-art" (click)="waehlen.emit(art.wert)" (keydown.escape)="abbrechen.emit()">
              <span class="ol-art-name">{{ art.label }}</span>
              @if (art.hinweis) {
                <span class="ol-art-hinweis">{{ art.hinweis }}</span>
              }
            </button>
          </li>
        }
      </ul>
      <button type="button" class="sf-add" (click)="abbrechen.emit()" (keydown.escape)="abbrechen.emit()">
        {{ t('objectList.artWahlAbbrechen') }}
      </button>
    </div>
  `,
})
export class ArtWahlComponent {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  protected readonly t = inject(StudioLanguageService).t;

  /** „Neu in Schritte: Art wählen“ — Überschrift und Name der Gruppe. */
  readonly titel = input.required<string>();
  readonly arten = input.required<readonly ArtWahl[]>();
  /** Die Kennung der Überschrift — sie benennt die Gruppe (Review Studio, Befund 19: `aria-label`
   *  mit demselben Text las ein Screenreader als zweiten Namen neben der Überschrift). */
  readonly titelId = input.required<string>();

  readonly waehlen = output<string>();
  readonly abbrechen = output<void>();

  constructor() {
    // Die Auswahl erscheint auf einen Klick hin — der Fokus geht mit, sonst bliebe er auf „Neu“.
    afterNextRender(() => this.host.nativeElement.querySelector<HTMLElement>('.ol-art')?.focus());
  }
}
