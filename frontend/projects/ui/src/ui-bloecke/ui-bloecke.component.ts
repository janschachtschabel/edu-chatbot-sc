import { NgComponentOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy, Component, computed, DestroyRef, effect, inject, Injector, input, signal, type StaticProvider,
  type Type,
} from '@angular/core';
import type { SafeHtml } from '@angular/platform-browser';

import {
  MODUL_HOST, NACHLADE_ZIEL, UI_MODUL_REGISTER, type ModulKontext, type NachladeZiel, type UiBlock,
} from '@boerdi/ui-module';

import type { GroupingContext } from '../grouping/result-grouping';
import type { TranslateFn } from '../i18n/i18n';
import { BlockModulHost } from './block-modul-host';
import { blockDarstellbar } from './modul-darstellbar';
import { schriftProzent } from './schrift-skala';
import { type ShellAntworten, type ShellGrosseAnsicht, type ShellTreffer, type ShellVormerken, WidgetModulHost } from './widget-modul-host';

/** So lange nach der Anzeige gehört ein Modul noch zum Verlauf: Vorleser lesen die Region erst kurz nach dem
 *  Einfügen aus — sofort auf „off“, und die erste Anzeige bliebe stumm. */
const ANSAGE_MS = 1000;

interface Darstellung {
  readonly block: UiBlock;
  readonly text: string;
  /** Was angesagt wird: neu bei jedem Status, damit etwa die beantwortete Frage nicht verstummt. Bei
   *  nachgeladenen Modulen sagt der Platzhalter den neuen Stand an (sie zeichnen dabei alles neu) — für sie zählt
   *  hier nur die erste Anzeige. */
  readonly anzeige: string;
  readonly nachgeladen: boolean;
  /** `null` = Textfassung (Modul fehlt oder Version passt nicht). */
  readonly komponente: Type<unknown> | null;
  readonly eingaben: { daten: Record<string, unknown>; kontext: ModulKontext };
  /** Eigener Modul-Host des Blocks (U1-d1); `undefined` bei der Textfassung. */
  readonly injector: Injector | undefined;
}

/**
 * Der eine Platzhalter für alle UI-Module einer Antwort (Paket U1-a).
 *
 * Je Block das registrierte Modul, in der Reihenfolge der Antwort. Fehlt das Modul im Register,
 * passt die Hauptversion nicht oder fehlen die Daten, steht die Textfassung — so bleibt eine Antwort lesbar, wenn
 * Backend und eingebettetes Widget verschieden alt sind. Beantwortete und veraltete Blöcke
 * bekommen `nurLesen`. Den Modul-Host stellt dieser Platzhalter bereit (mit den Seams der Shell:
 * Übersetzer, Markdown-Renderer); Module sehen nur ihn.
 *
 * Seit U1-d1 je Block einen eigenen (`BlockModulHost` über den Injector des Outlets): mit der
 * Block-Kennung und nur den Fähigkeiten aus dem Manifest. Der Injector bleibt je Block derselbe,
 * solange Kennung und Modul gleich sind — ein neuer erzeugte das Modul neu, und eigener Zustand
 * (etwa „mehr anzeigen“ der Trefferliste) ginge verloren.
 *
 * Der Verlauf ist eine Live-Region. Ein Modul gehört nur bei seiner Anzeige dazu; danach `aria-live="off"`, sonst
 * läse ein Vorleser nach jedem Klick alles vor, was das Modul neu zeichnet. Was zu sagen ist, sagen die eigenen
 * Statuszeilen der Module (`role="status"`, sie gehen vor).
 */
@Component({
  selector: 'boerdi-ui-bloecke',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [NgComponentOutlet],
  styleUrl: './ui-bloecke.component.scss',
  // Ein Platz ohne Blöcke nimmt keinen Raum ein (Rand und Lücke des Hosts).
  host: { '[hidden]': '!darstellungen().length', '[class.ui-bloecke--unten]': 'platz() === "unten"' },
  template: `
    @for (d of darstellungen(); track d.block.block_id) {
      <div class="ui-block" [attr.data-modul]="d.block.modul" [attr.aria-live]="still().has(d.anzeige) ? 'off' : null">
        @if (d.komponente) {
          <ng-container *ngComponentOutlet="d.komponente; inputs: d.eingaben; injector: d.injector" />
        } @else {
          <div class="ui-block__text" [innerHTML]="renderMarkdown()(d.text)"></div>
        }
      </div>
    }
  `,
})
export class UiBloeckeComponent {
  readonly bloecke = input.required<readonly UiBlock[]>();
  readonly sprache = input.required<'de' | 'en'>();
  /** Render-Seam der Shell: fertig sanitisierter Markdown (wie bei den Bot-Antworten). */
  readonly renderMarkdown = input.required<(content: string) => SafeHtml>();
  /** Übersetzer der Shell — für die Sprachauszeichnung der Druckansicht. */
  readonly translate = input.required<TranslateFn>();
  /** Anzeige-Regeln der Nachricht; `inline_documents.font_size_percent` setzt die Schriftskala. */
  readonly displayRules = input<Record<string, unknown> | null>(null);
  /** Link-Regeln der Shell (`render.groupingCtx`) für `host.link()`. */
  readonly verweise = input.required<Pick<GroupingContext, 'withBsid' | 'externalLinkWarning'>>();
  /** `oben` vor den Trefferboxen, `unten` danach (`darstellung.platz` im Manifest). Module
   *  ohne Angabe und unbekannte Module (Textfassung) stehen oben. */
  readonly platz = input<'oben' | 'unten'>('oben');
  /** Trefferdarstellung der Shell für die Trefferliste (U1-c2). */
  readonly treffer = input.required<ShellTreffer>();
  /** Die Nachricht, zu der diese Blöcke gehören (für Aktionen wie „mehr laden“). */
  readonly nachrichtId = input.required<string>();
  /** Antwort-Weg der Shell für abfragende Module (U1-d1). */
  readonly antworten = input.required<ShellAntworten>();
  /** U2: Vormerkung für die nächste getippte Nachricht (Strukturentwurf); ohne: keine. */
  readonly vormerken = input<ShellVormerken | null>(null);
  /** Plan 2026-12-15 (TE-2): Weg zur großen Ansicht der Gastseite; ohne: keine. */
  readonly grosseAnsicht = input<ShellGrosseAnsicht | null>(null);
  /** U3-0: lädt das Bündel eines nachgeladenen Moduls; ohne: solche Module zeigen die Textfassung. */
  readonly nachladen = input<((modul: string) => Promise<void>) | null>(null);

  private readonly register = inject(UI_MODUL_REGISTER);
  private readonly injector = inject(Injector);
  /** Der gemeinsame Host mit den Seams der Shell; Module sehen nur ihren `BlockModulHost`. */
  private readonly basis = new WidgetModulHost(this);
  private readonly hosts = new Map<string, Injector>();

  /** Anzeigen, die ein Vorleser schon bekommen hat. */
  protected readonly still = signal<ReadonlySet<string>>(new Set());
  private readonly wartend = new Map<string, ReturnType<typeof setTimeout>>();
  /** Die Anzeige, die je Block zuletzt dastand. */
  private readonly letzte = new Map<string, string>();

  constructor() {
    effect(() => {
      // Ein nachgeladenes Modul ist erst da, wenn es sich meldet (`gezeichnet`).
      for (const d of this.darstellungen()) {
        if (d.nachgeladen) continue;
        // Kehrt ein Stand wieder (eine Frage ist wieder offen), ist er für Vorleser neu.
        if (this.letzte.get(d.block.block_id) !== d.anzeige) this.wiederLaut(d.anzeige);
        this.letzte.set(d.block.block_id, d.anzeige);
        this.stillNachAnsage(d.anzeige);
      }
    });
    inject(DestroyRef).onDestroy(() => this.wartend.forEach((uhr) => clearTimeout(uhr)));
  }

  private stillNachAnsage(anzeige: string): void {
    if (this.wartend.has(anzeige)) return;
    this.wartend.set(anzeige, setTimeout(() => this.still.update((s) => new Set(s).add(anzeige)), ANSAGE_MS));
  }

  private wiederLaut(anzeige: string): void {
    clearTimeout(this.wartend.get(anzeige));
    if (!this.wartend.delete(anzeige)) return;
    this.still.update((s) => new Set([...s].filter((a) => a !== anzeige)));
  }

  /** Der Injector eines Blocks — einmal je Kennung und Modul angelegt. */
  private blockInjector(block: UiBlock): Injector {
    const schluessel = `${block.block_id} ${block.modul}`;
    let injector = this.hosts.get(schluessel);
    if (!injector) {
      const eintrag = this.register[block.modul];
      const host = new BlockModulHost(this.basis, block.block_id, eintrag?.manifest.faehigkeiten);
      const providers: StaticProvider[] = [{ provide: MODUL_HOST, useValue: host }];
      if (eintrag?.element) providers.push({ provide: NACHLADE_ZIEL, useValue: this.nachladeZiel(block, eintrag.element) });
      injector = Injector.create({ providers, parent: this.injector });
      this.hosts.set(schluessel, injector);
    }
    return injector;
  }

  /** U3-0: was der Platzhalter eines nachgeladenen Moduls braucht. Der Lader wird erst beim
   *  Laden gelesen — die Shell setzt ihn als Eingabe, die sich nach dem Erzeugen ändern kann. */
  private nachladeZiel(block: UiBlock, element: string): NachladeZiel {
    return {
      element,
      text: block.text ?? '',
      gezeichnet: () => this.stillNachAnsage(block.block_id),
      laden: () => {
        const lader = this.nachladen();
        return lader ? lader(block.modul) : Promise.reject(new Error('Kein Lader für nachgeladene Module'));
      },
    };
  }

  private readonly schriftSkala = computed(() => schriftProzent(this.displayRules()) / 100);

  protected readonly darstellungen = computed<Darstellung[]>(() =>
    this.bloecke()
      .filter((block) => (this.register[block.modul]?.manifest.darstellung?.platz ?? 'oben') === this.platz())
      .map((block) => {
      // Ohne Daten (alter Verlauf) bekäme das Modul nichts zu zeigen — dann die Textfassung. Dieselbe
      // Regel lesen die Tore der Shell (`modul-darstellbar.ts`).
      const passt = blockDarstellbar(block, this.register);
      const nachgeladen = passt && !!this.register[block.modul].element;
      return {
        block,
        text: block.text ?? '',               // alter Verlauf: kann trotz Typ fehlen
        nachgeladen,
        anzeige: nachgeladen ? block.block_id : `${block.block_id} ${block.status ?? ''}`,
        komponente: passt ? this.register[block.modul].komponente : null,
        injector: passt ? this.blockInjector(block) : undefined,
        eingaben: {
          daten: block.daten ?? {},
          kontext: {
            blockId: block.block_id,
            sprache: this.sprache(),
            nurLesen: block.status === 'beantwortet' || block.status === 'veraltet',
            antwort: block.antwort ?? null,
            schriftSkala: this.schriftSkala(),
            anzeigeRegeln: this.displayRules(),
          },
        },
      };
    }),
  );
}
