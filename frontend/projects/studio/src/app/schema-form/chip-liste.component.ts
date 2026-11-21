/**
 * Katalog-Namen als Chips (ST-2g) — Werkzeuge, Wissensbereiche, die Werkzeuge eines KI-Schritts.
 *
 * Aus der Vorlage von `SchemaFieldComponent` gelöst (Review Studio, Befund 15, Plan 2026-11-20): die
 * stand bei 470 Zeilen, und der Chip-Block war ihr größter zusammenhängender Teil. Verhalten und
 * Aussehen sind unverändert — die Regeln einer Chip-Liste stehen weiter in `list-items.ts`, diese
 * Komponente zeichnet nur.
 *
 * EIN Eingabefeld mit der Vorschlagsliste des Katalogs; ein Name, der noch in keinem (offenen)
 * Katalog steht, darf trotzdem hinein (vgl. `field-control`). Ein geschlossener Katalog (Paket C)
 * bietet eine Auswahl dessen, was noch nicht dabei ist; ist er geladen, aber leer, sagt er es
 * (Befund 3). Ein gespeicherter Wert außerhalb steht als markierter Chip da — als Wort, nicht nur
 * als Farbe.
 */
import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';

import { StudioLanguageService } from '../i18n/studio-language.service';
import type { ListItems } from './list-items';

@Component({
  selector: 'studio-chip-liste',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './schema-form.scss',
  styles: ':host { display: block; }',
  template: `
    @if (list().items().length === 0) {
      @if (leerText(); as leer) { <p class="sf-empty">{{ leer }}</p> }
    } @else {
      <ul class="sf-chips" role="list">
        @for (item of list().items(); track $index) {
          <li class="sf-chip" [class.sf-chip--fremd]="list().chipFremd(item)">
            <span class="sf-chip-text">{{ list().chipLabel(item) }}</span>
            @if (list().chipFremd(item)) {
              <!-- Paket C: nicht (mehr) im geschlossenen Katalog — als Wort, nicht nur als Farbe -->
              <span class="sf-chip-warn" aria-hidden="true">⚠</span>
              <span class="sf-chip-fremd">{{ t('schemaField.chipFremd') }}</span>
            }
            <button
              type="button"
              class="sf-chip-remove"
              [attr.aria-label]="t('schemaField.removeChip', { value: '' + item, group: groupLabel() })"
              (click)="list().removeItem($index)"
            >×</button>
          </li>
        }
      </ul>
    }
    <div class="sf-chip-add">
      @if (list().chipFest() === 'auswahl' || list().chipFest() === 'leer') {
        <!-- Paket C: ein geschlossener Katalog — gewählt wird aus dem, was noch nicht dabei ist.
             Die Wahl allein schreibt nichts (Pfeiltasten wechseln sie), erst der Knopf.
             Befund 3: ein geladener, leerer Katalog sperrt die Auswahl und sagt warum. -->
        <select
          #wahl
          class="sf-input"
          [id]="fieldId() + '-neu'"
          [disabled]="list().chipFest() === 'leer'"
          [attr.aria-label]="t('schemaField.addTo', { group: groupLabel() })"
          [attr.aria-describedby]="list().chipLeerText() ? fieldId() + '-neu-leer' : null"
        >
          <option value="">{{ t('schemaField.chipWaehlen') }}</option>
          @for (gruppe of list().chipFrei(); track $index) {
            @if (gruppe.label) {
              <optgroup [label]="gruppe.label">
                @for (option of gruppe.optionen; track option.value) {
                  <option [value]="option.value">{{ option.label }}</option>
                }
              </optgroup>
            } @else {
              @for (option of gruppe.optionen; track option.value) {
                <option [value]="option.value">{{ option.label }}</option>
              }
            }
          }
        </select>
        @if (list().chipLeerText(); as leer) {
          <p class="sf-katalog-leer" [id]="fieldId() + '-neu-leer'">{{ leer }}</p>
        } @else {
          <button type="button" class="sf-add" (click)="list().addChip(wahl)">
            {{ t('schemaField.add') }}
          </button>
        }
      } @else {
        <input
          #neu
          class="sf-input"
          type="text"
          [id]="fieldId() + '-neu'"
          [attr.list]="idPrefix() + '-cat-' + catalog()"
          [attr.aria-label]="t('schemaField.addTo', { group: groupLabel() })"
          (keydown.enter)="$event.preventDefault(); list().addChip(neu)"
        />
        <button type="button" class="sf-add" (click)="list().addChip(neu)">
          {{ t('schemaField.add') }}
        </button>
      }
      <p class="sf-error live" aria-live="polite">{{ list().chipError() }}</p>
    </div>
  `,
})
export class ChipListeComponent {
  protected readonly t = inject(StudioLanguageService).t;

  /** Die Regeln der Liste (`list-items.ts`) — vom Feld gehalten, hier nur gelesen und bedient. */
  readonly list = input.required<ListItems>();
  /** Die Kennung des Listen-Felds; das Eingabeelement hängt `-neu` an. */
  readonly fieldId = input.required<string>();
  readonly idPrefix = input('sf');
  /** Die Beschriftung der Liste — für die Namen von Eingabe und Knöpfen. */
  readonly groupLabel = input.required<string>();
  /** Der Katalog, aus dem die Vorschläge kommen (`x-catalog` des Elements). */
  readonly catalog = input<string | undefined>(undefined);
  /** Die kurze Zeile in der leeren Liste („optional – nichts eingetragen“), `null` ohne. */
  readonly leerText = input<string | null>(null);
}
