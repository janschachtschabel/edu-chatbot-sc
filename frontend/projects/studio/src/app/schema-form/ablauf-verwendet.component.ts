/**
 * Paket B (Plan 2026-11-20, Nachtrag): „Verwendet“ — die Werkzeuge, UI-Module und Kestra-Flows eines
 * Ablaufs auf einen Blick, je Eintrag die Schritte, die ihn nutzen, als Knöpfe zum Schritt; dazu die
 * Seiten einer Führung (Zahl, Rechner der Adressen, Knopf zur ersten Seite).
 *
 * Darstellend: die Übersicht rechnet der Aufrufer (`ablauf-verwendet.ts`), die Wahl eines Schritts
 * geht als `waehlen` hinaus. Leere Gruppen fehlen; setzt der Ablauf nichts ein, steht nichts da.
 * Je Gruppe die Marke ihrer Sorte — dieselbe Form wie am Kasten im Ablaufbild, daneben das Wort.
 * Ein Flow, der ins Repository schreibt, sagt es als Text.
 *
 * Review Studio (Plan 2026-11-20): ein UI-Modul steht mit seinem Titel da, der technische Name
 * klein dahinter (Befund 6). Nutzen mehr als fünf Schritte einen Eintrag, stehen ihre Knöpfe hinter
 * einem Aufklapper — sonst wären es vor dem Bild Dutzende Tab-Stopps (Befund 10).
 */
import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';

import { StudioLanguageService } from '../i18n/studio-language.service';
import type { AnhangArt } from './ablauf-schritt';
import { markePfad } from './ablauf-symbole';
import { type Verwendet, verwendetLeer, type Verwendung } from './ablauf-verwendet';

interface Gruppe {
  /** Katalog-Schlüssel der Überschrift: `ablaufVerwendet.<sorte>`. */
  readonly sorte: 'werkzeuge' | 'module' | 'flows';
  readonly marke: string;
  readonly eintraege: readonly Verwendung[];
}

const GRUPPEN: readonly { sorte: Gruppe['sorte']; art: AnhangArt }[] = [
  { sorte: 'werkzeuge', art: 'werkzeug' }, { sorte: 'module', art: 'modul' }, { sorte: 'flows', art: 'flow' },
];

/** Bis zu so vielen Schritten stehen die Knöpfe eines Eintrags offen da (Befund 10). */
const SCHRITTE_OFFEN_BIS = 5;

@Component({
  selector: 'studio-ablauf-verwendet',
  imports: [NgTemplateOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./schema-form.scss', './ablauf-verwendet.component.scss'],
  template: `
    @if (!leer()) {
      <div class="av" role="group" [attr.aria-labelledby]="idBasis() + '-titel'">
        <p class="sf-legend av-titel" [id]="idBasis() + '-titel'">{{ t('ablaufVerwendet.titel') }}</p>
        <dl class="av-gruppen">
          @for (g of gruppen(); track g.sorte) {
            <div class="av-gruppe">
              <dt class="av-art">
                <svg class="ab-marke" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path [attr.d]="g.marke" /></svg>
                {{ t('ablaufVerwendet.' + g.sorte) }} <span class="av-zahl">({{ g.eintraege.length }})</span>
              </dt>
              <dd class="av-werte">
                <ul class="av-liste">
                  @for (e of g.eintraege; track e.name) {
                    <li class="av-eintrag">
                      @if (e.titel) {
                        <span class="av-klar">{{ e.titel }}</span>
                      }
                      <span class="av-name">{{ e.name }}</span>
                      @if (e.schreibt) {
                        <span class="av-schreibt"><span aria-hidden="true">✎ </span>{{ t('ablaufVerwendet.schreibt') }}</span>
                      }
                      @if (e.schritte.length > offenBis) {
                        <details class="av-mehr">
                          <summary>{{ plural('ablaufVerwendet.schritteZeigen', e.schritte.length) }}</summary>
                          <span class="av-knoepfe">
                            <ng-container *ngTemplateOutlet="knoepfe; context: { $implicit: e.schritte }" />
                          </span>
                        </details>
                      } @else {
                        <span class="av-schritte">{{ plural('ablaufVerwendet.schritte', e.schritte.length) }}:</span>
                        <ng-container *ngTemplateOutlet="knoepfe; context: { $implicit: e.schritte }" />
                      }
                    </li>
                  }
                </ul>
              </dd>
            </div>
          }
          @if (verwendet().seiten; as seiten) {
            <div class="av-gruppe">
              <dt class="av-art">
                <svg class="ab-marke" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path [attr.d]="seitenMarke" /></svg>
                {{ t('ablaufVerwendet.seiten') }}
              </dt>
              <dd class="av-werte av-seiten">
                <span>{{ plural('ablaufVerwendet.seitenZahl', seiten.schritte.length) }}@if (seiten.hosts.length) { · {{ seiten.hosts.join(', ') }} }</span>
                @let erste = seiten.schritte[0];
                <button type="button" class="av-schritt"
                  [attr.aria-label]="t('ablaufBild.zumSchritt', { id: erste.id || t('ablaufPruefen.ohneKennung') })"
                  (click)="waehlen.emit(erste.nr)">{{ t('ablaufVerwendet.ersteSeite') }}</button>
              </dd>
            </div>
          }
        </dl>
      </div>
    }

    <!-- Je Schritt, der den Eintrag nutzt, ein Knopf dorthin. -->
    <ng-template #knoepfe let-schritte>
      @for (s of schritte; track s.nr) {
        <button type="button" class="av-schritt"
          [attr.aria-label]="t('ablaufBild.zumSchritt', { id: s.id || t('ablaufPruefen.ohneKennung') })"
          (click)="waehlen.emit(s.nr)">{{ s.id || '—' }}</button>
      }
    </ng-template>
  `,
})
export class AblaufVerwendetComponent {
  private readonly lang = inject(StudioLanguageService);
  protected readonly t = this.lang.t;
  protected readonly plural = this.lang.plural;
  protected readonly seitenMarke = markePfad('seite');
  protected readonly offenBis = SCHRITTE_OFFEN_BIS;

  readonly verwendet = input.required<Verwendet>();
  /** Macht die Kennung der Überschrift eindeutig (zwei Abläufe auf einer Seite). */
  readonly idBasis = input.required<string>();
  /** Die Stelle des gewählten Schritts in `schritte`. */
  readonly waehlen = output<number>();

  protected readonly leer = computed(() => verwendetLeer(this.verwendet()));
  protected readonly gruppen = computed<readonly Gruppe[]>(() => GRUPPEN
    .map(({ sorte, art }) => ({ sorte, marke: markePfad(art), eintraege: this.verwendet()[sorte] }))
    .filter((g) => g.eintraege.length > 0));
}
