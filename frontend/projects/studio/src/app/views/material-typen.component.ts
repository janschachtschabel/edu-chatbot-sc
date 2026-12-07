/**
 * Materialformate (Paket 14, D3) — das Panel „Materialtypen“: Liste links, Detail rechts.
 *
 * Wie im alten Studio (`CanvasFormatsEditor.tsx`): Filter nach Kategorie, ein Eintrag je Typ,
 * Speichern der ganzen Liste. Neu sind Suche, die gerenderte Vorschau der Vorlage mit den
 * Querbezügen (Aliase, Vorrang) und das versionierte Speichern über den Bereichs-Endpunkt —
 * ein fremder Stand kommt als 409 und erscheint in der Konflikt-Komponente wie überall: der
 * Entwurf bleibt, „Neu laden“ verwirft ihn, „Trotzdem speichern“ schreibt gegen die gemeldete
 * Version (Plan §5.4).
 *
 * Ein ungespeicherter Entwurf sperrt die Liste: ein Wechsel verlöre ihn sonst ohne Rückfrage.
 *
 * Materialvorlagen 2026-12-07: darüber der Abschnitt „Gemeinsam“ — ob der Agent-Modus die Vorlagen
 * als Werkzeug bekommt (``agent_werkzeug``) und die gemeinsamen Regeln aller didaktischen Typen
 * (``global_rules``). Beide liegen im selben Bereich wie die Liste; ein eigenes Formular auf ihn gäbe
 * auf derselben Seite 409. Der Abschnitt hat seinen eigenen Entwurf und speichert getrennt.
 */
import {
  ChangeDetectionStrategy, Component, computed, effect, inject, input, signal, untracked,
} from '@angular/core';

import { describeApiError } from '../core/async-data';
import { type AreaDocument, ConfigApi, saveCondition } from '../core/config-api.service';
import { injectFocus } from '../core/inject-focus';
import { type MaterialTyp, pruefe } from '../core/material-types';
import { type SaveConflict, StudioApiError } from '../core/studio-api-error';
import { StudioLanguageService } from '../i18n/studio-language.service';
import type { CuratedPanelSection } from './curated-views';
import {
  type DetailReiter, type FeldAenderung, MaterialTypDetailComponent,
} from './material-typ-detail.component';
import { SaveConflictComponent } from './save-conflict.component';

const TYPEN = '05-canvas/material-types';
const ALIASE = '05-canvas/type-aliases';
const VORRANG = '05-canvas/persona-priorities';
const NEU = '__neu__';
const LEER: MaterialTyp = { id: '', label: '', label_en: '', emoji: '', category: '', structure: '' };

type Filter = 'alle' | 'didaktisch' | 'analytisch';
type Aktion = 'speichern' | 'loeschen' | 'gemeinsam';

@Component({
  selector: 'studio-material-typen',
  imports: [MaterialTypDetailComponent, SaveConflictComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './material-typen.component.html',
  styleUrl: './material-typen.component.scss',
})
export class MaterialTypenComponent {
  private readonly config = inject(ConfigApi);
  /** R3-g (WCAG 2.4.3): nach dem Speichern auf Statuszeile bzw. Fehler — nur, wenn der Fokus mit den
   *  gesperrten Knöpfen verloren ging; in einer zerstörten Ansicht gar nicht (NG0911). */
  private readonly fokusNachSpeichern = injectFocus({ nurWennVerloren: true });
  protected readonly t = inject(StudioLanguageService).t;

  readonly section = input.required<CuratedPanelSection>();
  readonly open = input(false);

  readonly doc = signal<AreaDocument | null>(null);
  readonly aliase = signal<Readonly<Record<string, string>>>({});
  readonly analytisch = signal<readonly string[]>([]);
  readonly laedt = signal(false);
  readonly ladeFehler = signal('');

  readonly filter = signal<Filter>('alle');
  readonly suche = signal('');
  readonly gewaehlt = signal('');
  readonly entwurf = signal<MaterialTyp | null>(null);
  readonly reiter = signal<DetailReiter>('mf-vorschau');
  readonly versucht = signal(false);
  readonly busy = signal(false);
  readonly fehler = signal('');
  readonly konflikt = signal<SaveConflict | null>(null);
  /** Was der Konflikt unterbrach — „Trotzdem speichern“ wiederholt genau das. */
  readonly unterbrochen = signal<Aktion | null>(null);
  /** Was gerade schreibt — der Knopf des anderen Abschnitts sagt dann nicht „Speichert …“. */
  readonly schreibt = signal<Aktion | null>(null);
  readonly meldung = signal('');
  readonly loeschFrage = signal(false);
  /** Review PR #18 (WCAG 2.4.3): die Knöpfe der Rückfrage verschwinden mit ihr. */
  private readonly focus = injectFocus();

  fragLoeschen(): void {
    this.loeschFrage.set(true);
    this.focus('.mf-frage .mf-abbrechen');
  }

  abbrechenLoeschen(): void {
    this.loeschFrage.set(false);
    this.focus('.mf-loeschen');
  }

  /** „Gemeinsam“: der gespeicherte Stand (ein fehlender Schalter heißt „an“, wie im Backend) … */
  readonly werkzeugAn = computed(() => this.doc()?.data['agent_werkzeug'] !== false);
  readonly regeln = computed(() => String(this.doc()?.data['global_rules'] ?? ''));
  /** … und der Entwurf darüber — ``null`` heißt: unverändert. */
  readonly werkzeugEntwurf = signal<boolean | null>(null);
  readonly regelnEntwurf = signal<string | null>(null);
  readonly werkzeugWert = computed(() => this.werkzeugEntwurf() ?? this.werkzeugAn());
  readonly regelnWert = computed(() => this.regelnEntwurf() ?? this.regeln());
  readonly gemeinsamDirty = computed(
    () => this.werkzeugWert() !== this.werkzeugAn() || this.regelnWert() !== this.regeln());
  readonly gemeinsamFehler = signal('');
  readonly gemeinsamMeldung = signal('');

  readonly typen = computed<readonly MaterialTyp[]>(
    () => (this.doc()?.data['material_types'] as MaterialTyp[] | undefined) ?? []);

  readonly anzahl = computed(() => ({
    alle: this.typen().length,
    didaktisch: this.typen().filter((t) => t.category === 'didaktisch').length,
    analytisch: this.typen().filter((t) => t.category === 'analytisch').length,
  }));
  readonly filterwerte: readonly Filter[] = ['alle', 'didaktisch', 'analytisch'];

  readonly liste = computed(() => {
    const filter = this.filter();
    const suche = this.suche().trim().toLowerCase();
    return this.typen()
      .filter((t) => filter === 'alle' || t.category === filter)
      .filter((t) => !suche || t.id.includes(suche) || t.label.toLowerCase().includes(suche));
  });

  readonly neu = computed(() => this.gewaehlt() === NEU);
  private readonly original = computed(
    () => (this.neu() ? LEER : this.typen().find((t) => t.id === this.gewaehlt()) ?? null));

  readonly dirty = computed(() => {
    const entwurf = this.entwurf();
    return !!entwurf && JSON.stringify(entwurf) !== JSON.stringify(this.original());
  });

  readonly pruefung = computed(() => {
    const entwurf = this.entwurf();
    return entwurf ? pruefe(this.typen(), entwurf, this.neu() ? null : this.gewaehlt()) : [];
  });
  readonly sichtbareFehler = computed(() => (this.versucht() ? this.pruefung() : []));

  private gestartet = false;

  constructor() {
    effect(() => {
      if (this.open()) untracked(() => this.ensureLoaded());
    });
  }

  onToggle(event: Event): void {
    if ((event.target as HTMLDetailsElement).open) this.ensureLoaded();
  }

  private ensureLoaded(): void {
    if (this.gestartet) return;
    this.gestartet = true;
    void this.laden();
  }

  async laden(): Promise<void> {
    this.laedt.set(true);
    this.ladeFehler.set('');
    try {
      const [typen, aliase, vorrang] = await Promise.all(
        [TYPEN, ALIASE, VORRANG].map((area) => this.config.data(area)));
      this.doc.set(typen);
      this.aliase.set((aliase.data['aliases'] as Record<string, string> | undefined) ?? {});
      this.analytisch.set((vorrang.data['analytical_personas'] as string[] | undefined) ?? []);
      this.zuruecksetzen(this.typen().some((t) => t.id === this.gewaehlt()) ? this.gewaehlt() : '');
    } catch (err) {
      this.ladeFehler.set(describeApiError(err, this.t));
    } finally {
      this.laedt.set(false);
    }
  }

  /** Die Abschnitte „Aliase“ und „Vorrang“ stehen auf derselben Seite (Review PR #18): nach
   *  ihrem Speichern liest die Liste beide neu — der Typen-Entwurf bleibt dabei unberührt. */
  async nebenbereicheNeu(): Promise<void> {
    if (!this.gestartet) return;
    try {
      const [aliase, vorrang] = await Promise.all(
        [ALIASE, VORRANG].map((area) => this.config.data(area)));
      this.aliase.set((aliase.data['aliases'] as Record<string, string> | undefined) ?? {});
      this.analytisch.set((vorrang.data['analytical_personas'] as string[] | undefined) ?? []);
    } catch (err) {
      this.meldung.set(describeApiError(err, this.t));
    }
  }

  waehle(id: string): void {
    if (this.dirty()) return;
    this.zuruecksetzen(id);
    this.reiter.set(id === NEU ? 'mf-bearbeiten' : 'mf-vorschau');
    this.meldung.set('');
  }

  aendere({ feld, wert }: FeldAenderung): void {
    this.entwurf.update((e) => (e ? { ...e, [feld]: wert } : e));
  }

  neuAnlegen(): void {
    this.waehle(NEU);
  }

  verwerfen(): void {
    this.zuruecksetzen(this.neu() ? '' : this.gewaehlt());
  }

  private zuruecksetzen(id: string): void {
    this.gewaehlt.set(id);
    const original = id === NEU ? LEER : this.typen().find((t) => t.id === id) ?? null;
    this.entwurf.set(original ? { ...original } : null);
    this.versucht.set(false);
    this.fehler.set('');
    // Ein Konflikt von „Gemeinsam“ gehört nicht zum Typ — ein Klick in der Liste räumt ihn nicht ab.
    if (this.unterbrochen() !== 'gemeinsam') {
      this.konflikt.set(null);
      this.unterbrochen.set(null);
    }
    this.loeschFrage.set(false);
  }

  async speichern(): Promise<void> {
    const entwurf = this.entwurf();
    if (!entwurf || this.busy()) return;
    this.versucht.set(true);
    if (this.pruefung().length > 0) {
      // Die Fehler stehen am Formular — von der Vorschau aus bliebe der Klick sonst stumm.
      this.reiter.set('mf-bearbeiten');
      return;
    }
    const liste = this.neu() ? [...this.typen(), entwurf]
      : this.typen().map((t) => (t.id === this.gewaehlt() ? entwurf : t));
    if (await this.schreibe({ material_types: liste }, 'speichern')) {
      this.zuruecksetzen(entwurf.id);
      this.meldung.set(this.t('materialFormate.gespeichert'));
      this.fokusNachSpeichern('.mf-meldung');
    }
  }

  async loeschen(): Promise<void> {
    const id = this.gewaehlt();
    if (await this.schreibe({ material_types: this.typen().filter((t) => t.id !== id) }, 'loeschen')) {
      this.zuruecksetzen('');
      this.meldung.set(this.t('materialFormate.geloescht'));
      this.focus('.mf-neu');
    }
  }

  setzeWerkzeug(an: boolean): void {
    this.werkzeugEntwurf.set(an);
    this.gemeinsamMeldung.set('');
  }

  setzeRegeln(text: string): void {
    this.regelnEntwurf.set(text);
    this.gemeinsamMeldung.set('');
  }

  verwerfenGemeinsam(): void {
    this.werkzeugEntwurf.set(null);
    this.regelnEntwurf.set(null);
    this.gemeinsamFehler.set('');
    if (this.unterbrochen() === 'gemeinsam') this.konflikt.set(null);
  }

  /** ``erzwungen``: nach „Trotzdem speichern“ auch dann, wenn der frische Stand zufällig gleich ist. */
  async speichernGemeinsam(erzwungen = false): Promise<void> {
    if ((!erzwungen && !this.gemeinsamDirty()) || this.busy()) return;
    const daten = { agent_werkzeug: this.werkzeugWert(), global_rules: this.regelnWert() };
    if (await this.schreibe(daten, 'gemeinsam')) {
      this.werkzeugEntwurf.set(null);
      this.regelnEntwurf.set(null);
      this.gemeinsamMeldung.set(this.t('materialFormate.gespeichert'));
      this.fokusNachSpeichern('.mf-gemeinsam-meldung');
    }
  }

  /** Nach einem Konflikt: dieselbe Aktion gegen den frischen Stand. Der Bereich trägt zwei
   *  Abschnitte — „Trotzdem“ überschreibt nur den eigenen, den anderen nimmt es frisch mit
   *  (Review m2); sonst drehte ein erzwungener Typ den Schalter einer anderen Person zurück. */
  async erzwingen(): Promise<void> {
    const aktion = this.unterbrochen();
    const doc = this.doc();
    if (!this.konflikt() || !aktion || !doc) return;
    this.busy.set(true);
    let frisch: AreaDocument;
    try {
      frisch = await this.config.data(TYPEN);
    } catch (err) {
      (aktion === 'gemeinsam' ? this.gemeinsamFehler : this.fehler).set(describeApiError(err, this.t));
      return;
    } finally {
      this.busy.set(false);
    }
    if (aktion === 'gemeinsam') {
      // Die Liste der anderen Person bleibt; der eigene Entwurf liegt in den Entwurfs-Signalen.
      this.doc.set(frisch);
      await this.speichernGemeinsam(true);
    } else {
      // Die eigene Liste überschreibt (wie bisher), Schalter und Regeln kommen frisch.
      this.doc.set({ ...frisch, data: { ...frisch.data, material_types: doc.data['material_types'] } });
      await (aktion === 'speichern' ? this.speichern() : this.loeschen());
    }
  }

  /** Schreibt den Bereich mit ``teil`` über dem geladenen Stand: die Liste und „Gemeinsam“
   *  lassen einander dabei stehen. */
  private async schreibe(teil: Record<string, unknown>, aktion: Aktion): Promise<boolean> {
    const doc = this.doc();
    if (!doc) return false;
    const gemeinsam = aktion === 'gemeinsam';
    this.busy.set(true);
    this.schreibt.set(aktion);
    (gemeinsam ? this.gemeinsamFehler : this.fehler).set('');
    // Eine Meldung gilt dem letzten Speichern — die des anderen Abschnitts wäre jetzt veraltet.
    (gemeinsam ? this.meldung : this.gemeinsamMeldung).set('');
    try {
      this.doc.set(await this.config.saveData(TYPEN, { ...doc.data, ...teil },
        saveCondition(doc.version)));
      this.konflikt.set(null);
      this.unterbrochen.set(null);
      return true;
    } catch (err) {
      if (err instanceof StudioApiError && err.status === 409) {
        this.konflikt.set(err.conflict ?? { version: null, updatedBy: null, updatedAt: null });
        this.unterbrochen.set(aktion);
      } else if (gemeinsam) {
        this.gemeinsamFehler.set(describeApiError(err, this.t));
        this.fokusNachSpeichern('.mf-gemeinsam-fehler');
      } else {
        this.fehler.set(describeApiError(err, this.t));
        this.fokusNachSpeichern('.mf-speicherfehler');
      }
      return false;
    } finally {
      this.busy.set(false);
      this.schreibt.set(null);
      this.loeschFrage.set(false);
    }
  }

  neuLaden(): void {
    if (this.unterbrochen() === 'gemeinsam') {
      void this.gemeinsamNeuLaden();
      return;
    }
    this.entwurf.set(null);
    void this.laden();
  }

  /** „Neu laden“ im Konflikt von „Gemeinsam“ verwirft nur dessen Entwurf — ein halb bearbeiteter
   *  Typ bleibt stehen (Review m3). */
  private async gemeinsamNeuLaden(): Promise<void> {
    this.busy.set(true);
    try {
      this.doc.set(await this.config.data(TYPEN));
      this.werkzeugEntwurf.set(null);
      this.regelnEntwurf.set(null);
      this.konflikt.set(null);
      this.unterbrochen.set(null);
    } catch (err) {
      this.gemeinsamFehler.set(describeApiError(err, this.t));
    } finally {
      this.busy.set(false);
    }
  }
}
