/**
 * Paket B (Plan 2026-11-20): die Prozessansicht eines Ablaufs — über der Liste seiner Schritte.
 *
 * Oben „Verwendet“ (Werkzeuge, UI-Module, Kestra-Flows, Seiten), darunter das Ablaufbild in einer
 * rollbaren Fläche: immer sichtbar, auch bei 40 Schritten — die Schwelle von zwölf, ab der das Bild
 * zugeklappt unter „Prüfen“ stand, gibt es nicht mehr. Beides aus dem offenen Entwurf gerechnet.
 *
 * Tastatur: jeder Kasten ist ein Knopf; „Übersicht überspringen“ setzt den Fokus hinter das Bild,
 * damit niemand durch alle Kästen tabben muss, um zur Liste zu kommen. Wird in der Liste ein Schritt
 * geöffnet, rollt die Fläche seinen Kasten in Sicht — nur die Fläche, nie die Seite: wer unten im
 * Editor arbeitet, soll nicht nach oben gerissen werden.
 *
 * Bild-Nachtrag (Plan 2026-11-20): das Bild zeichnet nur die Wege EINES Schritts (des geöffneten, als
 * Vorschau den unter Zeiger oder Fokus). „Alle Wege zeigen“ holt die volle Ansicht zurück — zwei
 * Knöpfe mit `aria-pressed` statt eines Knopfs, der seinen Namen wechselt: so steht immer da, was
 * gilt UND was die andere Wahl wäre.
 *
 * Review Studio (Plan 2026-11-20):
 * - Befund 10: der Sprung steht VOR „Verwendet“ („Übersicht überspringen“) — dort steht je
 *   Verwendung ein Knopf, und der alte Sprung übersprang nur das Bild danach.
 * - Befund 12: Schrittfolge und „Verwendet“ sind mit einem Vergleich nach INHALT gerechnet. Jeder
 *   Tastendruck im Editor reicht ein neues Dokument herein; ändert er nichts, was Bild und Übersicht
 *   zeigen, bleiben beide stehen, wie sie sind.
 * - Befund 6: was ein UI-Modul ist (und wie es heißt), sagt der Katalog `ablauf_module`.
 * - Befund 22: die Legende erklärt auch „✎“ und „⚠“.
 */
import {
  afterNextRender, ChangeDetectionStrategy, Component, computed, effect, ElementRef, inject, Injector, input,
  output, signal, viewChild,
} from '@angular/core';

import { ChoicesApi } from '../core/choices-api.service';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { AblaufBildComponent } from './ablauf-bild.component';
import { schrittFolge } from './ablauf-folge';
import type { AnhangArt } from './ablauf-schritt';
import { markePfad } from './ablauf-symbole';
import { verwendetAus } from './ablauf-verwendet';
import { AblaufVerwendetComponent } from './ablauf-verwendet.component';

/** Die Marken der Legende, in fester Reihenfolge; `ki` zählt zu den Werkzeugen. */
const MARKEN: readonly AnhangArt[] = ['werkzeug', 'modul', 'flow', 'seite'];
const LUFT = 8;

/** Befund 12: gleich ist, was gleich aussieht — beide Werte sind reine Daten aus dem Entwurf. */
const inhaltsgleich = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b);

@Component({
  selector: 'studio-ablauf-uebersicht',
  imports: [AblaufBildComponent, AblaufVerwendetComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./schema-form.scss', './ablauf-uebersicht.component.scss'],
  template: `
    @if (folge().length) {
      <!-- Befund 10: vor „Verwendet“ — von hier führt der Sprung hinter das Bild -->
      <p class="au-sprung">
        <button type="button" class="sf-add" (click)="ueberspringen()">{{ t('ablaufBild.ueberspringen') }}</button>
      </p>
      <studio-ablauf-verwendet [verwendet]="verwendet()" [idBasis]="idBasis() + '-verwendet'"
        (waehlen)="waehlen.emit($event)" />
      <div class="ab-rahmen" role="group" [attr.aria-labelledby]="idBasis() + '-titel'">
        <div class="ab-kopf">
          <p class="sf-legend ab-titel" [id]="idBasis() + '-titel'">{{ t('ablaufBild.titel') }}</p>
          <p class="sf-desc ab-hinweis">{{ t('ablaufBild.hinweis') }}</p>
          @if (mitSpruengen()) {
            <div class="ab-wege" role="group" [attr.aria-label]="t('ablaufBild.wege')">
              <button type="button" class="sf-add ab-wege-knopf" [attr.aria-pressed]="!alleWege()"
                (click)="alleWege.set(false)">{{ t('ablaufBild.wegeGewaehlt') }}</button>
              <button type="button" class="sf-add ab-wege-knopf" [attr.aria-pressed]="alleWege()"
                (click)="alleWege.set(true)">{{ t('ablaufBild.wegeAlle') }}</button>
            </div>
          }
        </div>
        @if (legende().length || mitFehlerweg() || mitSpruengen() || mitSchreibt() || mitUnbekannt()) {
          <ul class="ab-legende" [attr.aria-label]="t('ablaufBild.legende')">
            @for (art of legende(); track art) {
              <li>
                <svg class="ab-marke" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path [attr.d]="marke(art)" /></svg>
                {{ t('ablaufBild.marke.' + art) }}
              </li>
            }
            @if (mitFehlerweg()) {
              <li><span class="ab-legende-strich" aria-hidden="true"></span>{{ t('ablaufBild.legendeFehler') }}</li>
            }
            @if (mitSpruengen()) {
              <li><span class="ab-legende-punkte" aria-hidden="true"></span>{{ t('ablaufBild.legendeEin') }}</li>
            }
            <!-- Befund 22: die beiden Zeichen im Bild, in Worten -->
            @if (mitSchreibt()) {
              <li><span class="ab-legende-zeichen">✎</span>&ngsp;{{ t('ablaufBild.legendeSchreibt') }}</li>
            }
            @if (mitUnbekannt()) {
              <li><span class="ab-legende-zeichen">⚠</span>&ngsp;{{ t('ablaufBild.legendeWarn') }}</li>
            }
          </ul>
        }
        <div class="ab-flaeche" #flaeche>
          <studio-ablauf-bild [folge]="folge()" [aktuell]="stelle()" [alleWege]="alleWege()"
            (waehlen)="waehlen.emit($event)" />
        </div>
        <!-- Ziel von „Übersicht überspringen“: von hier führt Tab in die Liste der Schritte -->
        <span class="ab-ende" tabindex="-1" #ende>{{ t('ablaufBild.ende') }}</span>
      </div>
    }
  `,
})
export class AblaufUebersichtComponent {
  private readonly injector = inject(Injector);
  private readonly lang = inject(StudioLanguageService);
  private readonly choices = inject(ChoicesApi);
  protected readonly t = this.lang.t;
  protected readonly marke = markePfad;

  /** Der Ablauf im Entwurf (`AblaufArea`) — gelesen werden seine `schritte`. */
  readonly ablauf = input.required<unknown>();
  /** Der in der Liste geöffnete Eintrag — die Stelle eines Schritts; alles andere markiert nichts. */
  readonly aktuell = input<number | string | null>(null);
  /** Macht die Kennungen der Überschriften eindeutig. */
  readonly idBasis = input.required<string>();
  /** Die Stelle des gewählten Schritts in `schritte`. */
  readonly waehlen = output<number>();

  private readonly flaeche = viewChild<ElementRef<HTMLElement>>('flaeche');
  private readonly ende = viewChild<ElementRef<HTMLElement>>('ende');

  /** Befund 6: die UI-Module des Katalogs, Name → Titel in der Sprache des Studios (`''` ohne) —
   *  `null`, solange der Katalog nicht geladen ist (dann gilt die Vorsilbe `ui_`). */
  private readonly module = computed(() => {
    const eintraege = this.choices.geladen('ablauf_module');
    if (!eintraege) return null;
    const sprache = this.lang.i18n.locale();
    return new Map(eintraege.map((e) => [e.value, e.titel?.[sprache] || e.titel?.['de'] || '']));
  });

  /** Befund 12: nach Inhalt verglichen — ein Tastendruck, der keinen Weg, keine Kennung und keinen
   *  Kurztext ändert, lässt das Bild stehen. */
  protected readonly folge = computed(() => schrittFolge(this.ablauf()), { equal: inhaltsgleich });
  protected readonly verwendet = computed(() => verwendetAus(this.ablauf(), this.module()), { equal: inhaltsgleich });
  protected readonly stelle = computed(() => {
    const aktuell = this.aktuell();
    return typeof aktuell === 'number' ? aktuell : null;
  });

  /** Die Legende nennt nur die Marken, die in diesem Ablauf vorkommen. */
  protected readonly legende = computed<readonly AnhangArt[]>(() => {
    const da = new Set<AnhangArt | undefined>(
      this.folge().map((z) => (z.anhang?.art === 'ki' ? 'werkzeug' : z.anhang?.art)));
    return MARKEN.filter((art) => da.has(art));
  });
  protected readonly mitFehlerweg = computed(
    () => this.folge().some((z) => z.pfeile.some((p) => p.art === 'fehler' && p.bekannt && p.ziel !== '')));
  /** Befund 22: „✎“ (ein Flow schreibt ins Repository) und „⚠“ (ein Ziel gibt es nicht) kommen vor. */
  protected readonly mitSchreibt = computed(() => this.folge().some((z) => z.anhang?.schreibt === true));
  protected readonly mitUnbekannt = computed(
    () => this.folge().some((z) => z.pfeile.some((p) => p.ziel !== '' && !p.bekannt)));

  /** Ein Schritt führt anderswohin als zum folgenden — nur dann gibt es Bögen und ihre Umschaltung. */
  protected readonly mitSpruengen = computed(() => this.folge().some((z) => z.pfeile.some(
    (p) => p.bekannt && p.ziel !== '' && (p.art === 'fehler' || p.ziel !== this.folge()[z.nr + 1]?.id))));
  /** Alle Bögen zeichnen statt nur die Wege des gewählten Schritts. */
  protected readonly alleWege = signal(false);

  /** Den Kasten des geöffneten Schritts in Sicht rollen — innerhalb der Fläche. */
  private readonly inSicht = effect(() => {
    if (this.stelle() === null) return;
    afterNextRender(() => {
      const flaeche = this.flaeche()?.nativeElement;
      const kasten = flaeche?.querySelector<HTMLElement>('.ab-kasten[aria-current="true"]');
      if (!flaeche || !kasten) return;
      const rahmen = flaeche.getBoundingClientRect();
      const ort = kasten.getBoundingClientRect();
      if (ort.top < rahmen.top) flaeche.scrollTop -= rahmen.top - ort.top + LUFT;
      else if (ort.bottom > rahmen.bottom) flaeche.scrollTop += ort.bottom - rahmen.bottom + LUFT;
    }, { injector: this.injector });
  });

  protected ueberspringen(): void {
    this.ende()?.nativeElement.focus();
  }
}
