import {
  ChangeDetectionStrategy, Component, computed, effect, type ElementRef, inject, input, signal, untracked, viewChild,
} from '@angular/core';

import { MODUL_HOST } from '../_vertrag/modul-host';
import type { ModulKontext } from '../_vertrag/ui-block';
import { NACHLADE_ZIEL, type NachladeElement } from './element-vertrag';
import { hostBruecke } from './host-bruecke';

type Stand = 'laedt' | 'bereit' | 'fehler';

const TEXTE = {
  de: { laedt: 'Wird geladen …', fehler: 'Die interaktive Ansicht ließ sich nicht laden.', nochmal: 'Erneut versuchen',
    wieder: 'Die interaktive Ansicht ließ sich wieder nicht laden. Lade die Seite neu, wenn es dabei bleibt.',
    offen: 'Die Frage ist wieder offen.' },
  en: { laedt: 'Loading …', fehler: 'The interactive view could not be loaded.', nochmal: 'Try again',
    wieder: 'The interactive view could not be loaded again. Reload the page if this keeps happening.',
    offen: 'The question is open again.' },
} as const;

/** Der Satz, den das Element zu seinem neuen Stand zeichnete (`data-stand`). Hat er den Fokus bekommen, liest ein
 *  Vorleser ihn schon — dann nichts, sonst käme er zweimal. */
function neuerStand(element: HTMLElement): string {
  const satz = element.shadowRoot?.querySelector('[data-stand]');
  return satz && element.shadowRoot?.activeElement !== satz ? satz.textContent ?? '' : '';
}

/**
 * Der gemeinsame Platzhalter für alle nachgeladenen UI-Module (Paket U3-0).
 *
 * Steht im Register an Stelle der Komponente eines Moduls mit `laden: "bei_bedarf"`. Er lädt das
 * Bündel über die Shell (`NACHLADE_ZIEL.laden`), erzeugt danach das Custom Element einmal und
 * reicht ihm bei jeder Änderung Daten, Kontext und den Zustand „beschäftigt“ weiter — dasselbe
 * Element bleibt stehen, damit sein eigener Zustand (etwa eine Auswahl) nicht verloren geht.
 * Scheitert das Laden oder definiert das Bündel das Element nicht, steht die Textfassung des
 * Blocks: eine Antwort bleibt lesbar wie bei einem unbekannten Modul. Darunter lädt „Erneut versuchen“ noch
 * einmal; kommt das Bündel nach der Frist doch noch an, erscheint das Modul von selbst.
 */
@Component({
  selector: 'boerdi-nachlade-platzhalter',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (stand()) {
      @case ('laedt') {
        <p class="nachladen__stand" role="status" aria-busy="true">{{ t().laedt }}</p>
      }
      @case ('fehler') {
        <div class="nachladen__text" [innerHTML]="rueckfall()"></div>
        <div class="nachladen__fehler">
          <p role="status">{{ laedtNochmal() ? t().laedt : versuche() > 1 ? t().wieder : t().fehler }}</p>
          <button type="button" class="nachladen__nochmal" [attr.aria-disabled]="laedtNochmal() ? 'true' : null"
                  (click)="nochmal()">{{ t().nochmal }}</button>
        </div>
      }
    }
    <div #ort class="nachladen__ort" tabindex="-1"></div>
    <p class="nachladen__ansage" role="status">{{ ansage() }}</p>
  `,
  styleUrl: './nachlade-platzhalter.component.scss',
})
export class NachladePlatzhalter {
  readonly daten = input.required<Record<string, unknown>>();
  readonly kontext = input.required<ModulKontext>();

  private readonly host = inject(MODUL_HOST);
  private readonly ziel = inject(NACHLADE_ZIEL);
  private readonly bruecke = hostBruecke(this.host);
  private readonly ort = viewChild<ElementRef<HTMLElement>>('ort');
  private element: NachladeElement | null = null;

  protected readonly stand = signal<Stand>('laedt');
  /** Der Satz des Moduls zu einem neuen Stand — für alle nachgeladenen Module hier, denn der Block um sie herum ist
   *  für Vorleser still, sobald sie gezeichnet sind (Gegenprüfung UE-E). */
  protected readonly ansage = signal('');
  protected readonly laedtNochmal = signal(false);
  /** Gescheiterte Versuche. */
  protected readonly versuche = signal(0);
  protected readonly t = computed(() => TEXTE[this.kontext().sprache] ?? TEXTE.de);
  protected readonly rueckfall = computed(() => this.host.markdown(this.ziel.text));

  constructor() {
    this.lade();
    effect(() => {
      const ort = this.ort()?.nativeElement;
      if (this.stand() !== 'bereit' || !ort) return;
      const daten = this.daten();
      const kontext = this.kontext();
      const beschaeftigt = this.host.beschaeftigt();
      // Die Zuweisungen außerhalb der Verfolgung: das Element zeichnet sich dabei neu und liest
      // über die Brücke Signale der Shell (`link`, `beschaeftigt`) — die sollen den Effekt nicht
      // erneut auslösen. Er hängt nur an Daten, Kontext und „beschäftigt“.
      untracked(() => this.zuweisen(ort, daten, kontext, beschaeftigt));
    });
  }

  /** „Erneut versuchen“: Satz und Knopf bleiben stehen, damit der Fokus bleibt. */
  protected nochmal(): void {
    if (this.laedtNochmal()) return;
    this.laedtNochmal.set(true);
    this.lade();
  }

  private lade(): void {
    this.ziel.laden().then(
      () => (customElements.get(this.ziel.element) ? this.bereit() : this.gescheitert()),
      () => this.gescheitert(),
    );
  }

  private gescheitert(): void {
    if (this.stand() === 'bereit') return;
    this.versuche.update((n) => n + 1);
    this.laedtNochmal.set(false);
    this.stand.set('fehler');
    // Nach der Frist kann das Bündel noch ankommen — dann steht das Modul doch da.
    if (this.versuche() === 1) void customElements.whenDefined(this.ziel.element).then(() => this.bereit());
  }

  private bereit(): void {
    const ort = this.ort()?.nativeElement;
    const aktiv = (ort?.getRootNode() as Document | ShadowRoot | undefined)?.activeElement;
    // Textfassung und Knopf verschwinden — ihr Fokus geht an den Platz des Moduls statt verloren (WCAG 2.4.3).
    if (aktiv?.closest('.nachladen__text, .nachladen__fehler') && ort?.parentElement?.contains(aktiv)) ort.focus();
    this.stand.set('bereit');
  }

  private zuweisen(ort: HTMLElement, daten: Record<string, unknown>, kontext: ModulKontext, beschaeftigt: boolean): void {
    let element = this.element;
    if (!element) {
      element = ort.ownerDocument.createElement(this.ziel.element) as NachladeElement;
      element.host = this.bruecke;
    }
    const warNurLesen = this.element?.kontext.nurLesen;
    element.daten = daten;
    element.kontext = kontext;
    element.beschaeftigt = beschaeftigt;
    // Nur der Wechsel wird angesagt, nicht die erste Anzeige.
    if (warNurLesen !== undefined && warNurLesen !== kontext.nurLesen) {
      this.ansage.set(kontext.nurLesen ? neuerStand(element) : this.t().offen);
    }
    // Erst mit allen Eigenschaften einhängen: `connectedCallback` sieht schon Daten und Host.
    if (!this.element) {
      this.element = element;
      ort.appendChild(element);
      this.ziel.gezeichnet?.();
    }
  }
}
