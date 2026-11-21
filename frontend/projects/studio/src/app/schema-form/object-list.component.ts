/**
 * Eine Liste oder Map von OBJEKTEN als Liste│Editor (ST-3).
 *
 * Bis ST-3 stand jedes Objekt voll aufgeklappt unter dem vorigen — 22
 * Gold-Flows samt ihrer Züge waren eine Wand, und wer den vierzehnten suchte,
 * scrollte. Links jetzt Zähler, Suche und je Eintrag ein Titel
 * (`entry-title.ts`), rechts der Editor genau eines Eintrags.
 *
 * Löschen fragt nicht nach: es ist eine Änderung am Formular wie jede andere,
 * und „Verwerfen" holt den Eintrag zurück. Erst Speichern schreibt.
 *
 * Die Auswahl merkt sich eine Kennung (Index bzw. Schlüssel), nicht das Objekt:
 * nach jeder Änderung reicht das Formular einen neuen Wert herein, und ein
 * gemerktes Objekt wäre dann ein veraltetes.
 *
 * AS-2b: Wählt jemand außerhalb der Liste einen Eintrag (das Ablaufbild einen
 * Schritt, `FORM_LISTENWAHL`), klappt die Liste die Abschnitte um sich auf,
 * hebt eine Suche auf, die ihn verbergen würde, und setzt den Fokus auf ihn.
 *
 * Paket D (Plan 2026-11-20): Eine Liste kann ihren gewählten Eintrag nach oben
 * und unten verschieben — die Reihenfolge trägt Bedeutung (ein Ablaufschritt
 * ohne „weiter“ fällt zum nächsten durch). Hat der Eintrag ein Art-Feld
 * (`entry-art.ts`), zeigt die Seitenliste die Art als Etikett, und „Neu“ fragt
 * zuerst nach ihr: der neue Eintrag zeigt dann nur die Felder seiner Art.
 * Paket C: ein neuer Schritt eines Ablaufs steht hinter dem offenen, nicht am Ende.
 * Paket B: `currentChange` meldet, welcher Eintrag offen ist (das Ablaufbild
 * markiert ihn).
 *
 * Review Studio (Plan 2026-11-20): Was aus der Liste wird, rechnen reine Funktionen
 * (`list-ops.ts`, Befund 15); hier stehen Wahl, Ansage und Meldung. „Neu“ liest die Stelle des
 * offenen Eintrags, BEVOR es die Suche aufhebt (Befund 1: der neue Schritt stand sonst hinter
 * Schritt 0 statt hinter dem sichtbaren). Verschieben hebt eine Suche auf und sagt es (Befund 20:
 * getauscht wird mit dem wirklichen Nachbarn, den die Suche verbergen kann). In den Schritten
 * eines Ablaufs nennt die Liste nach jeder Änderung der Reihenfolge die Schritte, deren
 * durchfallender Weg jetzt woandershin führt (Befund 13, `ablauf-durchfall.ts`). „Neu“ schaltet die
 * Art-Wahl, und wer einen anderen Eintrag wählt, schließt sie (Befund 19).
 */
import {
  afterNextRender, ChangeDetectionStrategy, Component, computed, effect, ElementRef, forwardRef, inject,
  Injector, input, output, signal, untracked,
} from '@angular/core';

import { pathKey } from '../core/field-problems';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { type DurchfallAenderung, durchfallAenderungen } from './ablauf-durchfall';
import { ArtWahlComponent } from './art-wahl.component';
import { artenZurWahl, artFeld, artFeldName, eintragZusatz } from './entry-art';
import { EntryListComponent, filterEntries } from './entry-list.component';
import { entryTitle } from './entry-title';
import { mitFreierKennung, nextFreeKey, safeIdPart } from './field-ids';
import { FORM_LISTENWAHL } from './form-listenwahl';
import type { ValuePath } from './form-value';
import { einfuegeStelle, eingefuegt, verschoben } from './list-ops';
import { type FormEdit, SchemaFieldComponent } from './schema-field.component';
import type { SchemaField } from './schema-to-fields';

type EntryId = number | string;

interface Entry {
  readonly id: EntryId;
  readonly title: string;
  /** Paket D: die Art als Etikett und ein Kurztext (`entry-art.ts`). */
  readonly badge?: string;
  readonly kurz?: string;
  readonly value: unknown;
  readonly path: ValuePath;
  /** Der Server hat an diesem Eintrag etwas abgewiesen (ST-2e). */
  readonly problem: boolean;
}

const NO_PROBLEMS: ReadonlyMap<string, string> = new Map();

@Component({
  selector: 'studio-object-list',
  // forwardRef: der Editor rechts ist wieder ein Schema-Feld, und das setzt für
  // eine Liste von Objekten wieder diese Komponente ein.
  imports: [ArtWahlComponent, EntryListComponent, forwardRef(() => SchemaFieldComponent)],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './object-list.component.html',
  styleUrls: ['./schema-form.scss', './object-list.component.scss'],
})
export class ObjectListComponent {
  private readonly lang = inject(StudioLanguageService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private readonly listenwahl = inject(FORM_LISTENWAHL, { optional: true });
  protected readonly t = this.lang.t;

  /** Das Listen- oder Map-Feld; sein `item` ist eine Gruppe. */
  readonly field = input.required<SchemaField>();
  readonly path = input.required<ValuePath>();
  readonly value = input<unknown>();
  /** Die Beschriftung der Sammlung — für die Namen von Suche und Knöpfen. */
  readonly label = input.required<string>();
  readonly idPrefix = input('sf');
  readonly problems = input<ReadonlyMap<string, string>>(NO_PROBLEMS);
  /** Paket E: was in der leeren Sammlung steht („optional – nichts eingetragen“); sonst der Rückfall. */
  readonly leerText = input<string | null>(null);
  readonly edit = output<FormEdit>();
  /** Paket B: die Kennung des offenen Eintrags (Index bzw. Schlüssel), `null` ohne Einträge. */
  readonly currentChange = output<EntryId | null>();

  readonly query = signal('');
  private readonly chosen = signal<EntryId | null>(null);
  readonly keyError = signal('');
  /** Paket D: „Neu“ wartet auf die Wahl der Art · die Ansage nach dem Verschieben („… Stelle 2 von 4“). */
  readonly artWahlOffen = signal(false);
  readonly moved = signal('');
  /** Befund 13: die Schritte, deren durchfallender Weg sich mit der letzten Änderung der Reihenfolge
   *  geändert hat — nur in den Schritten eines Ablaufs. */
  private readonly geaendert = signal<readonly DurchfallAenderung[]>([]);
  readonly istAblauf = computed(() => this.field().widget === 'ablauf-schritte');
  readonly wege = computed(() => this.geaendert().map((a) => (
    a.endet ? this.t('objectList.wegEndet', { id: a.id })
    : a.neu ? this.t('objectList.wegNeu', { id: a.id })
    : this.t('objectList.wegGeaendert', { id: a.id, ziel: a.ziel }))));

  readonly isMap = computed(() => this.field().kind === 'map');
  readonly baseId = computed(
    () => `${this.idPrefix()}-${this.path().map(safeIdPart).join('-')}-ol`);

  private readonly items = computed<readonly unknown[]>(() => {
    const value = this.value();
    return Array.isArray(value) ? value : [];
  });

  /** Paket D: das Feld, das die Art eines Eintrags bestimmt — nur Listen haben eines. */
  readonly art = computed(() => (this.isMap() ? null : artFeld(this.field().item)));
  readonly arten = computed(() => {
    const art = this.art();
    return art ? artenZurWahl(art, this.lang) : [];
  });
  readonly artWahlTitel = computed(
    () => this.t('objectList.artWahl', { group: this.label(), feld: artFeldName(this.art(), this.lang) }));

  readonly entries = computed<readonly Entry[]>(() => {
    const value = this.value();
    const problems = [...this.problems().keys()];
    const art = this.art();
    const make = (id: EntryId, entry: unknown, title: string): Entry => {
      const path = [...this.path(), id];
      const key = pathKey(path);
      return {
        id, value: entry, path, title,
        ...(art ? eintragZusatz(this.field(), art, entry, this.lang) : {}),
        problem: problems.some((p) => p === key || p.startsWith(`${key}.`)),
      };
    };
    if (this.isMap()) {
      if (typeof value !== 'object' || value === null || Array.isArray(value)) return [];
      return Object.entries(value as Record<string, unknown>).map(([key, entry]) =>
        make(key, entry, key));
    }
    const item = this.field().item!;
    return this.items().map((entry, index) => make(index, entry,
      entryTitle(item, entry, this.t('objectList.entry', { index: index + 1 }))));
  });

  readonly shown = computed<readonly Entry[]>(() => filterEntries(this.entries(), this.query()));

  /** Der gewählte Eintrag; ohne Wahl der erste sichtbare. */
  readonly current = computed<Entry | null>(() => {
    const chosen = this.chosen();
    return this.entries().find((entry) => entry.id === chosen) ?? this.shown()[0] ?? null;
  });

  private readonly currentId = computed<EntryId | null>(() => this.current()?.id ?? null);
  /** Paket B: nach außen melden, welcher Eintrag offen ist — nur wenn er wechselt. */
  private readonly currentMelden = effect(() => {
    const id = this.currentId();
    untracked(() => this.currentChange.emit(id));
  });

  /** Die Stelle des offenen Eintrags in einer Liste, sonst -1 (Map, leer). */
  private readonly stelle = computed(() => {
    const id = this.currentId();
    return !this.isMap() && typeof id === 'number' ? id : -1;
  });
  /** Paket D: verschieben geht nur in Listen und nicht über den Rand hinaus. */
  readonly kannHoch = computed(() => this.stelle() > 0);
  readonly kannRunter = computed(() => this.stelle() >= 0 && this.stelle() < this.items().length - 1);

  readonly countText = computed(() => {
    const total = this.entries().length;
    const shown = this.shown().length;
    return shown === total
      ? this.lang.plural('objectList.count', total)
      : this.t('objectList.countFiltered', { shown, count: total });
  });

  /** AS-2b: ein Wunsch von außen, der zu dieser Liste passt. */
  private readonly wunschAnnehmen = effect(() => {
    const wunsch = this.listenwahl?.wunsch();
    if (!wunsch || wunsch.pfad !== pathKey(this.path())) return;
    untracked(() => {
      this.listenwahl!.erledigt(wunsch.zaehler);
      if (!this.entries().some((entry) => entry.id === wunsch.id)) return;
      this.query.set('');
      this.waehlen(wunsch.id);
      afterNextRender(() => this.zeigen(), { injector: this.injector });
    });
  });

  /** Die Abschnitte um die Liste aufklappen und den gewählten Eintrag fokussieren. */
  private zeigen(): void {
    const host = this.host.nativeElement;
    for (let d = host.parentElement?.closest('details'); d; d = d.parentElement?.closest('details')) {
      d.open = true;
    }
    const eintrag = host.querySelector<HTMLElement>('.ol-side .ol-entry[aria-current="true"]');
    eintrag?.scrollIntoView?.({ block: 'nearest' });
    eintrag?.focus();
  }

  select(id: EntryId): void {
    this.chosen.set(id);
    this.keyError.set('');
  }

  /** Jemand wählt einen Eintrag (Klick in der Liste, das Ablaufbild): eine offene Art-Wahl schließt
   *  sich (Befund 19), und die Meldung zur vorigen Änderung ist erledigt. */
  waehlen(id: EntryId): void {
    this.artWahlOffen.set(false);
    this.geaendert.set([]);
    this.select(id);
  }

  /** Paket D: mit Art-Feld fragt „Neu“ zuerst die Art (`addMitArt`), sonst legt es sofort an.
   *  Befund 19: ein zweiter Klick schließt die Art-Wahl wieder. */
  add(): void {
    if (this.art()) {
      this.artWahlOffen.update((offen) => !offen);
      return;
    }
    this.anlegen(structuredClone(this.field().item?.blank ?? null), this.stelle());
  }

  /** Der neue Eintrag trägt seine Art von Anfang an — er zeigt nur ihre Felder. */
  addMitArt(wert: string): void {
    const art = this.art();
    const blank = structuredClone(this.field().item?.blank ?? null);
    if (!art) return;
    // Befund 1: die Stelle des offenen Eintrags lesen, BEVOR die Suche fällt — ohne eigene Wahl ist
    // der erste SICHTBARE Eintrag offen, und ohne Suche wäre das wieder Eintrag 0.
    const nach = this.stelle();
    this.artWahlOffen.set(false);
    this.query.set('');   // eine Suche verbärge den neuen Eintrag
    this.anlegen({ ...(blank && typeof blank === 'object' ? blank : {}), [art.key]: wert }, nach);
    // Die Auswahl verschwindet — der Fokus geht auf den neuen Eintrag in der Liste.
    afterNextRender(() => this.zeigen(), { injector: this.injector });
  }

  /** Abbruch der Art-Wahl: nichts angelegt, der Fokus zurück auf „Neu“. */
  artWahlZu(): void {
    this.artWahlOffen.set(false);
    this.host.nativeElement.querySelector<HTMLElement>('.ol-neu')?.focus();
  }

  /**
   * Paket D: den gewählten Eintrag eine Stelle nach oben (-1) oder unten (+1) tauschen. Befund 20:
   * getauscht wird mit dem wirklichen Nachbarn — eine Suche, die ihn verbirgt, fällt, und die
   * Ansage sagt es.
   */
  move(delta: -1 | 1): void {
    const entry = this.current();
    if (!entry || !(delta < 0 ? this.kannHoch() : this.kannRunter())) return;
    const von = entry.id as number;
    const items = verschoben(this.items(), von, delta);
    const gesucht = this.query().trim() !== '';
    if (gesucht) this.query.set('');
    this.select(von + delta);
    this.moved.set(this.t(gesucht ? 'objectList.movedSuche' : 'objectList.moved',
      { title: entry.title, position: von + delta + 1, count: items.length }));
    this.schreibe(items);
  }

  /** `nach`: die Stelle des Eintrags, der beim Klick auf „Neu“ offen war (-1: keiner). */
  private anlegen(blank: unknown, nach: number): void {
    if (this.isMap()) {
      const key = nextFreeKey(this.keys());
      this.select(key);
      this.edit.emit({ kind: 'set', path: [...this.path(), key], value: blank });
      return;
    }
    // Paket C: in den Schritten eines Ablaufs trägt die Reihenfolge Bedeutung (ohne „weiter“ folgt der
    // nächste) — der neue Schritt steht hinter dem offenen, nicht am Ende. Andere Listen hängen an.
    const at = einfuegeStelle(this.istAblauf(), nach, this.items().length);
    this.select(at);
    this.schreibe(eingefuegt(this.items(), at, blank));
  }

  /** Die neue Liste melden — in den Schritten eines Ablaufs zuvor, wessen Weg sich ändert (Befund 13). */
  private schreibe(items: readonly unknown[]): void {
    this.wegeMerken(items);
    this.edit.emit({ kind: 'set', path: this.path(), value: items });
  }

  private wegeMerken(nachher: readonly unknown[]): void {
    this.geaendert.set(this.istAblauf() ? durchfallAenderungen(this.items(), nachher) : []);
  }

  /** Die Kopie steht direkt hinter dem Original und ist danach gewählt. */
  duplicate(): void {
    const entry = this.current();
    if (!entry) return;
    const copy = structuredClone(entry.value);
    if (this.isMap()) {
      const key = nextFreeKey(this.keys(), `${entry.id}_kopie`);
      this.select(key);
      this.edit.emit({ kind: 'set', path: [...this.path(), key], value: copy });
      return;
    }
    const at = (entry.id as number) + 1;
    this.select(at);
    this.schreibe(eingefuegt(this.items(), at, mitFreierKennung(copy, this.items())));
  }

  remove(): void {
    const entry = this.current();
    if (!entry) return;
    // danach der Vorgänger — sonst sprang die Wahl nach jedem Löschen nach oben
    this.chosen.set(this.isMap() ? null : Math.max(0, (entry.id as number) - 1));
    if (!this.isMap()) this.wegeMerken(this.items().filter((_, nr) => nr !== entry.id));
    this.edit.emit({ kind: 'remove', path: entry.path });
  }

  /**
   * Schlüssel einer Map umbenennen — `change`, nicht `input`: ein halb getippter
   * Schlüssel („F", „FA") bliebe sonst als Spur im Dokument. Abgewiesen wird ein
   * leerer oder vergebener Name, und das Feld zeigt dann wieder den alten.
   */
  rename(event: Event): void {
    const entry = this.current();
    const input = event.target as HTMLInputElement;
    if (!entry) return;
    const from = String(entry.id);
    const to = input.value.trim();
    if (to === from) return;
    if (!to || this.keys().includes(to)) {
      input.value = from;
      this.keyError.set(to
        ? this.t('schemaField.keyTaken', { key: to })
        : this.t('schemaField.emptyKey'));
      return;
    }
    this.keyError.set('');
    this.select(to);
    this.edit.emit({ kind: 'rename', path: this.path(), from, to });
  }

  private keys(): string[] {
    return this.entries().map((entry) => String(entry.id));
  }
}
