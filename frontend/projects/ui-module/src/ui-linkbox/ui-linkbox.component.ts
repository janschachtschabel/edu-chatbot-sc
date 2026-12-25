import {
  afterNextRender, ChangeDetectionStrategy, Component, computed, ElementRef, inject, Injector, input, signal,
} from '@angular/core';

import { ICONS } from '@boerdi/ui/icons/icons';
import { SafeSvgPipe } from '@boerdi/ui/icons/safe-svg.pipe';

import { MODUL_HOST } from '../_vertrag/modul-host';
import type { ModulKontext } from '../_vertrag/ui-block';

/** Eingabe laut manifest.json (`eingabe`). */
export interface UiLinkboxDaten {
  readonly links: readonly { readonly titel: string; readonly url: string }[];
}

const TEXTE = {
  de: { ueberschrift: 'Webseiten-Inhalte', eintrag: (t: string) => `${t} (Webseite)`, ohne: 'Webseite', alle: 'Alle zeigen', weniger: 'Weniger zeigen' },
  en: { ueberschrift: 'Web page contents', eintrag: (t: string) => `${t} (web page)`, ohne: 'Web page', alle: 'Show all', weniger: 'Show less' },
} as const;

/** So viele Links stehen offen da, der Rest hinter „Alle zeigen“. */
const SICHTBAR = 8;

/** Ein Link ohne Titel heißt nach seiner Seite: „www.“ sagt nichts, eine unlesbare Adresse gibt keinen Namen her. */
function seite(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return '';
  }
}

/**
 * Die Webseiten einer Antwort als Linkliste (Paket U1-c1) — Nachfolger der Box
 * `boerdi-web-links`, mit gleichem DOM und demselben Stil-Partial. Adresse und Warnhinweis
 * liefert der Host (Sitzungs-Kennung bei vertrauten Seiten, Hinweis bei fremden); die Daten
 * leitet das Backend aus `web_links` ab (Grenze `webseiten_max`, nur http/https).
 */
@Component({
  selector: 'ui-linkbox',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SafeSvgPipe],
  styleUrl: './ui-linkbox.component.scss',
  template: `
    <div class="result-groups">
      <div class="result-group result-group--web">
        <h3 class="result-group__heading">
          <span class="bb-icon" aria-hidden="true" [innerHTML]="symbol | safeSvg"></span>
          {{ texte().ueberschrift }}
        </h3>
        <div class="result-group__items" [id]="listeId()">
          @for (link of gezeigt(); track $index) {
            <!-- Ohne http(s)-Adresse kein Link (sonst <a href=""> auf die eigene Seite; Review 2026-11-07). -->
            @if (link.href) {
              <a class="result-group__item" [href]="link.href" target="_blank" rel="noopener noreferrer"
                 [attr.title]="link.tooltip">
                <span class="result-group__item-icon" aria-hidden="true" [innerHTML]="symbol | safeSvg"></span>
                <span class="result-group__item-title">{{ link.titel }}</span>
              </a>
            } @else {
              <span class="result-group__item" [attr.title]="link.tooltip">
                <span class="result-group__item-icon" aria-hidden="true" [innerHTML]="symbol | safeSvg"></span>
                <span class="result-group__item-title">{{ link.titel }}</span>
              </span>
            }
          }
        </div>
        @if (eintraege().length > sichtbar) {
          <button type="button" class="mehr" [attr.aria-expanded]="alle()" [attr.aria-controls]="listeId()"
                  (click)="umschalten()">{{ alle() ? texte().weniger : texte().alle + ' (' + eintraege().length + ')' }}</button>
        }
      </div>
    </div>
  `,
})
export class UiLinkbox {
  readonly daten = input.required<UiLinkboxDaten>();
  readonly kontext = input.required<ModulKontext>();

  private readonly host = inject(MODUL_HOST);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  protected readonly symbol = ICONS.language;
  protected readonly sichtbar = SICHTBAR;
  protected readonly alle = signal(false);
  protected readonly listeId = computed(() => `links-${this.kontext().blockId}`);
  protected readonly texte = computed(() => TEXTE[this.kontext().sprache]);

  /** Tooltip wie bisher (`itemTooltip`): Beschriftung, bei fremden Seiten „— Hinweis“. */
  protected readonly eintraege = computed(() => (this.daten().links ?? []).map((l) => {
    const { href, hinweis } = this.host.link(l.url);
    const name = l.titel || seite(l.url);
    const label = name ? this.texte().eintrag(name) : this.texte().ohne;
    return { titel: name || this.texte().ohne, href, tooltip: hinweis ? `${label} — ${hinweis}` : label };
  }));
  protected readonly gezeigt = computed(() => (this.alle() ? this.eintraege() : this.eintraege().slice(0, SICHTBAR)));

  /** Aufgeklappt geht der Fokus an den ersten neuen Eintrag; beim Einklappen bleibt er am Knopf. */
  protected umschalten(): void {
    this.alle.update((a) => !a);
    if (!this.alle()) return;
    afterNextRender(() => {
      const neu = this.element.nativeElement.querySelectorAll<HTMLElement>('.result-group__item')[SICHTBAR];
      if (!neu) return;
      if (!neu.matches('a')) neu.tabIndex = -1;
      neu.focus();
    }, { injector: this.injector });
  }
}
