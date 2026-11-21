/**
 * Paket E (Plan 2026-11-20): ein Text je Sprache als feste Zeilen (`sprach-map.ts`).
 *
 * „Deutsch (de)“ und „Englisch (en)“ stehen immer da; eine leere Zeile ist nicht gesetzt — ihr
 * Schlüssel fehlt im Dokument. Andere vorhandene Schlüssel bleiben als eigene Zeilen mit
 * „Entfernen“ (auch ein liegen gebliebenes `neuer_eintrag`: nichts verschwindet still). Eine weitere
 * Sprache ist ein Nebenweg hinter einem Aufklapper, mit Sprachkürzel statt freiem Schlüssel.
 *
 * Review Studio, Befund 2 (Plan 2026-11-20): im Dokument steht nie eine leere Sprache und nie eine
 * leere Map. Wer die letzte Sprache leert, nimmt die Map selbst heraus (`leerenZiel`) — `{}` statt
 * „nicht gesetzt“ änderte die Fassung eines Ablaufs, und wartende Läufe endeten. „Weitere Sprache“
 * legt nur die ZEILE an (`offene`); gespeichert wird sie mit dem ersten Zeichen, und geleert geht
 * ihr Schlüssel wieder — die Zeile bleibt zum Weiterschreiben stehen, bis „Entfernen“ sie nimmt.
 *
 * Das Bedienelement je Zeile ist das des Eintrags (`studio-field-control`): ein mehrzeiliger Text
 * behält seine Textfläche. Wie jedes Feld besitzt die Komponente den Wert nicht — jede Änderung
 * geht als `FormEdit` hinaus.
 */
import {
  afterNextRender, ChangeDetectionStrategy, Component, computed, inject, Injector, input, output, signal,
} from '@angular/core';

import { pathKey } from '../core/field-problems';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { FieldControlComponent } from './field-control.component';
import { safeIdPart } from './field-ids';
import type { ValuePath } from './form-value';
import type { FormEdit } from './schema-field.component';
import type { SchemaField } from './schema-to-fields';
import {
  FESTE_SPRACHEN, leerenZiel, sprachKuerzel, sprachName, sprachZeilen, type SprachZeile,
} from './sprach-map';

const NO_PROBLEMS: ReadonlyMap<string, string> = new Map();

@Component({
  selector: 'studio-sprach-map',
  imports: [FieldControlComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./schema-form.scss', './sprach-map.component.scss'],
  template: `
    @for (z of zeilen(); track z.key) {
      <div class="sf-row sm-zeile">
        <label class="sf-label" [for]="id(z.key)">{{ name(z.key) }}</label>
        <div class="sm-feld">
          <studio-field-control
            [field]="field().item!"
            [value]="z.wert"
            [controlId]="id(z.key)"
            [idPrefix]="idPrefix()"
            [invalid]="problem(z.key) !== null"
            [describedBy]="problem(z.key) ? id(z.key) + '-err' : null"
            (valueChange)="setze(z, $event)"
          />
          @if (!z.fest) {
            <button type="button" class="sf-remove"
              [attr.aria-label]="t('sprachMap.entfernen', { name: name(z.key) })"
              (click)="entfernen(z.key)">{{ t('schemaField.remove') }}</button>
          }
        </div>
        @if (problem(z.key); as meldung) {
          <p class="sf-error" [id]="id(z.key) + '-err'">{{ meldung }}</p>
        }
      </div>
    }
    <details class="sm-weitere">
      <summary>{{ t('sprachMap.weitere') }}</summary>
      <div class="sm-neu">
        <label class="sf-label" [for]="fieldId() + '-neu'">{{ t('sprachMap.kuerzel') }}</label>
        <input #kuerzel class="sf-input sm-kuerzel" type="text" maxlength="12" autocapitalize="none"
          autocomplete="off" spellcheck="false"
          [id]="fieldId() + '-neu'"
          [attr.aria-invalid]="fehler() ? 'true' : null"
          [attr.aria-describedby]="fieldId() + '-neu-err'"
          (keydown.enter)="$event.preventDefault(); hinzufuegen(kuerzel)" />
        <button type="button" class="sf-add" (click)="hinzufuegen(kuerzel)">{{ t('sprachMap.hinzufuegen') }}</button>
        <p class="sf-error live" [id]="fieldId() + '-neu-err'" aria-live="polite">{{ fehler() }}</p>
      </div>
    </details>
  `,
})
export class SprachMapComponent {
  private readonly lang = inject(StudioLanguageService);
  private readonly injector = inject(Injector);
  protected readonly t = this.lang.t;

  /** Das Map-Feld; sein `item` ist der Text einer Sprache. */
  readonly field = input.required<SchemaField>();
  readonly path = input.required<ValuePath>();
  readonly value = input<unknown>();
  /** Die Kennung des Map-Felds — die Zeilen hängen ihren Schlüssel an, wie ein Kindfeld. */
  readonly fieldId = input.required<string>();
  readonly idPrefix = input('sf');
  readonly problems = input<ReadonlyMap<string, string>>(NO_PROBLEMS);
  readonly edit = output<FormEdit>();

  /** Weitere Sprachen mit Zeile, aber ohne Text — je Pfad: eine Instanz zeigt nacheinander die
   *  Felder mehrerer Einträge (Liste mit Auswahl), und die Zeile gehört dem, an dem sie entstand. */
  private readonly offene = signal<{ readonly pfad: string; readonly keys: readonly string[] }>({ pfad: '', keys: [] });
  private readonly offeneHier = computed(() => {
    const { pfad, keys } = this.offene();
    return pfad === pathKey(this.path()) ? keys : [];
  });
  protected readonly zeilen = computed(() => sprachZeilen(this.value(), this.offeneHier()));
  /** Warum das eingegebene Kürzel keine weitere Sprache wurde — sonst leer. */
  protected readonly fehler = signal('');

  protected id(key: string): string {
    return `${this.fieldId()}.${safeIdPart(key)}`;
  }

  /** „Deutsch (de)“; eine weitere Sprache mit ihrem Namen in der Sprache des Studios, sonst ihr Schlüssel. */
  protected name(key: string): string {
    if (FESTE_SPRACHEN.includes(key)) return this.t(`sprachMap.${key}`);
    const klar = sprachName(key, this.lang.i18n.locale());
    return klar ? `${klar} (${key})` : key;
  }

  protected problem(key: string): string | null {
    return this.problems().get(pathKey([...this.path(), key])) ?? null;
  }

  /** Eine geleerte Zeile ist „nicht gesetzt“: ihr Schlüssel geht aus dem Dokument — mit dem letzten
   *  die Map selbst. Die Zeile einer weiteren Sprache bleibt dabei stehen: sie verschwände sonst
   *  mitten im Tippen. */
  protected setze(zeile: SprachZeile, wert: unknown): void {
    if (wert !== '') {
      this.edit.emit({ kind: 'set', path: [...this.path(), zeile.key], value: wert });
      return;
    }
    if (!zeile.fest) this.merke([...this.offeneHier(), zeile.key]);
    this.leeren(zeile.key);
  }

  protected entfernen(key: string): void {
    this.merke(this.offeneHier().filter((k) => k !== key));
    this.leeren(key);
  }

  /** Den Schlüssel aus dem Dokument nehmen — steht er nicht darin (eine offene Zeile), nichts. */
  private leeren(key: string): void {
    const ziel = leerenZiel(this.field(), this.path(), this.value(), key);
    if (ziel === 'map') this.edit.emit({ kind: 'remove', path: this.path() });
    else if (ziel === 'schluessel') this.edit.emit({ kind: 'remove', path: [...this.path(), key] });
  }

  private merke(keys: readonly string[]): void {
    this.offene.set({ pfad: pathKey(this.path()), keys: [...new Set(keys)] });
  }

  protected hinzufuegen(eingabe: HTMLInputElement): void {
    const ergebnis = sprachKuerzel(eingabe.value, this.zeilen().map((z) => z.key));
    if ('fehler' in ergebnis) {
      this.fehler.set(ergebnis.fehler === 'form'
        ? this.t('sprachMap.kuerzelForm')
        : this.t('sprachMap.kuerzelVergeben', { key: eingabe.value.trim().toLowerCase() }));
      return;
    }
    this.fehler.set('');
    eingabe.value = '';
    // Befund 2: nur die Zeile — `fr: ''` im Dokument wäre eine leere Sprache
    this.merke([...this.offeneHier(), ergebnis.key]);
    // Der Fokus geht in die neue Zeile — dort wird weitergeschrieben.
    afterNextRender(() => document.getElementById(this.id(ergebnis.key))?.focus(), { injector: this.injector });
  }
}
