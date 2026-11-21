/**
 * Eine Map einfacher Werte als Tabelle (Paket 15): Schlüssel │ Wert │ Entfernen statt dreier Ebenen
 * je Paar.
 *
 * Aus der Vorlage von `SchemaFieldComponent` gelöst (Review Studio, Befund 15, Plan 2026-11-20).
 * Verhalten und Aussehen sind unverändert: die Regeln einer Map (anlegen, umbenennen, entfernen)
 * stehen weiter in `map-entries.ts`; ein geänderter Wert geht als `FormEdit` hinaus, das Feld
 * reicht ihn weiter (`weiter` — es schreibt eine Vorgabe zuerst ins Dokument).
 */
import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';

import { pathKey } from '../core/field-problems';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { FieldControlComponent } from './field-control.component';
import type { ValuePath } from './form-value';
import type { MapEntries } from './map-entries';
import type { FormEdit } from './schema-field.component';
import type { SchemaField } from './schema-to-fields';

const NO_PROBLEMS: ReadonlyMap<string, string> = new Map();

@Component({
  selector: 'studio-map-tabelle',
  imports: [FieldControlComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './schema-form.scss',
  styles: ':host { display: block; }',
  template: `
    @if (map().entries().length === 0) {
      <p class="sf-empty">{{ leerText() ?? t('schemaField.emptyList') }}</p>
    } @else {
      <table class="sf-map">
        <thead>
          <tr>
            <th scope="col">{{ t('schemaField.key') }}</th>
            <th scope="col">{{ t('schemaField.wert') }}</th>
            <th scope="col"><span class="sr">{{ t('schemaField.aktion') }}</span></th>
          </tr>
        </thead>
        <tbody>
          @for (entry of map().entries(); track entry.key) {
            <tr>
              <td>
                <label class="sr" [for]="fieldId() + '-key-' + $index">
                  {{ t('schemaField.keyOf', { key: entry.key }) }}
                </label>
                <input
                  class="sf-input"
                  type="text"
                  [id]="fieldId() + '-key-' + $index"
                  [value]="entry.key"
                  [attr.aria-invalid]="map().keyError()?.key === entry.key ? 'true' : null"
                  [attr.aria-describedby]="
                    map().keyError()?.key === entry.key ? fieldId() + '-key-' + $index + '-err' : null
                  "
                  (change)="map().renameEntry(entry.key, $event)"
                />
                <p
                  class="sf-error live"
                  [id]="fieldId() + '-key-' + $index + '-err'"
                  aria-live="polite"
                >
                  @if (map().keyError()?.key === entry.key) {
                    {{ map().keyError()?.message }}
                  }
                </p>
              </td>
              <td>
                <label class="sr" [for]="fieldId() + '-wert-' + $index">{{ entry.key }}</label>
                <studio-field-control
                  [field]="field().item!"
                  [value]="entry.value"
                  [controlId]="fieldId() + '-wert-' + $index"
                  [idPrefix]="idPrefix()"
                  [invalid]="problem(entry.key) !== null"
                  [describedBy]="problem(entry.key) ? fieldId() + '-wert-' + $index + '-err' : null"
                  (valueChange)="setze(entry.key, $event)"
                />
                @if (problem(entry.key); as meldung) {
                  <p class="sf-error" [id]="fieldId() + '-wert-' + $index + '-err'">{{ meldung }}</p>
                }
              </td>
              <td>
                <button type="button" class="sf-remove"
                  [attr.aria-label]="t('schemaField.removeKey', { key: entry.key })"
                  (click)="map().removeEntry(entry.key)">{{ t('schemaField.remove') }}</button>
              </td>
            </tr>
          }
        </tbody>
      </table>
    }
    <button type="button" class="sf-add"
      [attr.aria-label]="t('schemaField.addTo', { group: groupLabel() })"
      (click)="map().addEntry()">{{ t('schemaField.add') }}</button>
  `,
})
export class MapTabelleComponent {
  protected readonly t = inject(StudioLanguageService).t;

  /** Das Map-Feld; sein `item` ist der Wert eines Schlüssels. */
  readonly field = input.required<SchemaField>();
  readonly path = input.required<ValuePath>();
  /** Die Regeln der Map (`map-entries.ts`) — vom Feld gehalten, hier nur gelesen und bedient. */
  readonly map = input.required<MapEntries>();
  readonly fieldId = input.required<string>();
  readonly idPrefix = input('sf');
  /** Die Beschriftung der Map — für den Namen des Knopfs „+ Eintrag“. */
  readonly groupLabel = input.required<string>();
  /** Die kurze Zeile in der leeren Map („optional – nichts eingetragen“), `null` ohne. */
  readonly leerText = input<string | null>(null);
  readonly problems = input<ReadonlyMap<string, string>>(NO_PROBLEMS);
  readonly edit = output<FormEdit>();

  /** Die Meldung zu einem Wert der Tabelle (dort gibt es kein Kindfeld, das sie zeigt). */
  protected problem(key: string): string | null {
    return this.problems().get(pathKey([...this.path(), key])) ?? null;
  }

  protected setze(key: string, value: unknown): void {
    this.edit.emit({ kind: 'set', path: [...this.path(), key], value });
  }
}
