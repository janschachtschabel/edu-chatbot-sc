/**
 * Was eine Liste (`kind: 'list'`) an Bearbeitung kann — Einträge hinzufügen und
 * entfernen, Katalog-Namen als Chips (ST-2g), der hervorgehobene Eintrag
 * (ST-2i). Aus `SchemaFieldComponent` gelöst (Paket 6): die Komponente rendert
 * und rekursiert, die Regeln einer Liste stehen hier.
 *
 * Wie das Feld besitzt auch sie den Wert nicht: jede Änderung geht als
 * `FormEdit` über das Feld hinaus.
 */
import { computed, signal } from '@angular/core';

import type { ChoiceEntry } from '../core/choices-api.service';
import type { StudioLanguageService } from '../i18n/studio-language.service';
import type { ValuePath } from './form-value';
import { festArt, istFremd, nochFrei } from './katalog-auswahl';
import { eintragGruppen, eintragLabel, type KatalogSprache } from './katalog-label';
import type { DocumentEdit, FormEdit } from './schema-field.component';
import type { SchemaField } from './schema-to-fields';

/** Was die Liste von ihrem Feld liest — `SchemaFieldComponent` erfüllt es. */
export interface ListHost {
  readonly field: () => SchemaField;
  readonly path: () => ValuePath;
  readonly value: () => unknown;
  /** Der Wert des Nachbarfelds, das eine Zeile hervorhebt (ST-2i). */
  readonly markerValue: () => unknown;
  readonly groupLabel: () => string;
  readonly edit: { emit(edit: FormEdit): void };
  /** Paket C: die Einträge eines Katalogs (`ChoicesApi.geladen`) — für geschlossene Chip-Listen;
   *  `null`, solange er nicht geladen ist (Review Studio, Befund 3). */
  readonly katalog?: (name: string | undefined) => readonly ChoiceEntry[] | null;
}

export class ListItems {
  readonly items = computed<readonly unknown[]>(() => {
    const value = this.host.value();
    return Array.isArray(value) ? value : [];
  });

  /** Werkzeuge, Wissensbereiche … — je Wert ein Chip statt je Eintrag ein Feld. */
  readonly chipList = computed(() => {
    const field = this.host.field();
    return field.kind === 'list' && field.item?.kind === 'text' && !!field.item.catalog
      && !field.marker;
  });
  /** Ein doppelter Wert, beim Eingabefeld gemeldet statt still verworfen. */
  readonly chipError = signal('');

  // ── Paket C: Chips aus einem GESCHLOSSENEN Katalog (`katalog-auswahl.ts`) ──
  private readonly geladen = computed(
    () => this.host.katalog?.(this.host.field().item?.catalog) ?? null);
  private readonly eintraege = computed(() => this.geladen() ?? []);
  /** `auswahl`: hinzugefügt wird aus einer Auswahl · `vorschlag`: Feld mit Vorschlägen, nur Werte
   *  des Katalogs · `leer`: geladen, aber nichts zu wählen · `null`: offen (oder nicht geladen) —
   *  jeder Name darf hinein. */
  readonly chipFest = computed(() => festArt(this.host.field().item, this.geladen()));
  private readonly katalogSprache = computed<KatalogSprache>(
    () => ({ t: this.lang.t, sprache: this.lang.i18n.locale() }));
  /** Was sich noch hinzufügen lässt — ohne die schon gewählten; Beschriftung je Sprache, mehrere
   *  Arten in Gruppen (Review Studio, Befund 9). */
  readonly chipFrei = computed(
    () => eintragGruppen(nochFrei(this.eintraege(), this.items()), this.katalogSprache()));
  /** Befund 3: der geschlossene Katalog ist geladen, aber leer — der Satz dazu, sonst `null`. */
  readonly chipLeerText = computed(() => {
    if (this.chipFest() !== 'leer') return null;
    const eigen = `katalog.leer.${this.host.field().item?.catalog}`;
    return this.lang.t(this.lang.has(eigen) ? eigen : 'katalog.leer');
  });

  /** Was auf dem Chip steht: bei einem Eintrag des Katalogs seine Beschriftung (ein UI-Modul mit
   *  seinem Titel, Befund 6), sonst der Wert, wie er im Dokument steht. */
  chipLabel(item: unknown): string {
    const eintrag = this.eintraege().find((e) => e.value === item);
    return eintrag?.art === 'modul' ? eintragLabel(eintrag, this.katalogSprache()) : String(item);
  }

  /** Ein gespeicherter Wert, den der geschlossene Katalog nicht (mehr) kennt — markiert, nie
   *  verworfen. */
  chipFremd(item: unknown): boolean {
    return istFremd(this.chipFest(), this.eintraege(), item);
  }

  /** Der Name des hervorhebenden Nachbarfelds („Tour-Chip") für die Radios. */
  readonly markerLabel = computed(() => {
    const key = this.host.field().markerTextKey;
    return key && this.lang.has(`${key}.label`)
      ? this.lang.t(`${key}.label`)
      : (this.host.field().marker ?? '');
  });

  constructor(
    private readonly host: ListHost,
    private readonly lang: Pick<StudioLanguageService, 't' | 'has' | 'i18n'>,
  ) {}

  addItem(): void {
    this.setValue([...this.items(), structuredClone(this.host.field().item?.blank ?? null)]);
  }

  removeItem(index: number): void {
    const remove: DocumentEdit = { kind: 'remove', path: [...this.host.path(), index] };
    const unmark = this.isMarked(index) ? this.markEdit('') : null;
    // sonst zeigte der Tour-Chip auf eine Zeile, die es nicht mehr gibt
    this.host.edit.emit(unmark ? { kind: 'batch', edits: [remove, unmark] } : remove);
  }

  addChip(input: HTMLInputElement | HTMLSelectElement): void {
    const value = input.value.trim();
    if (!value) return;
    // Paket C: in einen geschlossenen Katalog kommt nur, was darin steht (das Filterfeld eines
    // langen Katalogs nähme sonst jeden getippten Namen).
    if (istFremd(this.chipFest(), this.eintraege(), value)) {
      this.chipError.set(this.lang.t('schemaField.chipNichtImKatalog', { value }));
      return;
    }
    if (this.items().includes(value)) {
      this.chipError.set(
        this.lang.t('schemaField.chipTaken', { value, group: this.host.groupLabel() }),
      );
      return;
    }
    this.chipError.set('');
    this.setValue([...this.items(), value]);
    input.value = '';
  }

  // ── ST-2i: EIN Eintrag der Liste ist hervorgehoben (`x-marker`) ──────

  /** Paket 15: ein gespeicherter Marker-Wert, der zu keiner Zeile passt (sonst `''`). */
  readonly markerVerwaist = computed(() => {
    const wert = this.host.markerValue();
    if (!this.host.field().marker || typeof wert !== 'string' || !wert) return '';
    return this.items().includes(wert) ? '' : wert;
  });

  /** Die Zeile trägt den Wert, den das Nachbarfeld hervorhebt. */
  isMarked(index: number): boolean {
    return !!this.host.field().marker && this.items()[index] === this.host.markerValue();
  }

  /** Schreibt den hervorgehobenen Wert ins Nachbarfeld — `''` hebt keinen hervor. */
  mark(value: unknown): void {
    const edit = this.markEdit(value);
    if (edit) this.host.edit.emit(edit);
  }

  /**
   * Eine Zeile wurde bearbeitet. War sie die hervorgehobene, wandert der Marker
   * mit — sonst verlöre eine Umbenennung des Tour-Chips still die Web-Tour.
   * `items()` trägt hier noch den ALTEN Wert: das Dokument ist noch nicht neu.
   */
  onItemEdit(index: number, edit: FormEdit): void {
    const follow = this.isMarked(index) && edit.kind === 'set'
      && edit.path.length === this.host.path().length + 1
      ? this.markEdit(edit.value)
      : null;
    this.host.edit.emit(
      follow && edit.kind === 'set' ? { kind: 'batch', edits: [edit, follow] } : edit,
    );
  }

  private markEdit(value: unknown): DocumentEdit | null {
    const marker = this.host.field().marker;
    const path = this.host.path();
    return marker ? { kind: 'set', path: [...path.slice(0, -1), marker], value } : null;
  }

  private setValue(value: unknown): void {
    this.host.edit.emit({ kind: 'set', path: this.host.path(), value });
  }
}
