import {
  afterNextRender, ChangeDetectionStrategy, Component, computed, ElementRef, inject, Injector, input, signal,
} from '@angular/core';

import { MODUL_HOST } from '../_vertrag/modul-host';
import type { ModulKontext } from '../_vertrag/ui-block';
import {
  anzahlTreffer, type FreigabeDaten, gruppen, PROBLEME_SICHTBAR, SEITE, sichtbar, TEXTE_FREIGABE,
} from './freigabe';

let naechsteKennung = 0;

/**
 * Paket N4: der Rumpf der Freigabe-Box im Inhaltsrahmen (Art `schreib_vorschau` mit `freigabe`).
 * Kompakt: Kopfzeile, ein Satz, Probleme des MCP getrennt; die Liste eingeklappt (Disclosure),
 * aufgeklappt nach Ordner gruppiert, ab mehr als {@link SEITE} Einträgen mit Filterfeld und
 * seitenweise. „Freigeben“/„Abbrechen“ gehen als Direktaktion über den Host (`auftrag`); danach —
 * oder nur lesend (nächster Zug, Verlauf) — bleibt eine Zeile als Quittung (`role="status"`).
 */
@Component({
  selector: 'ui-freigabe-liste',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './freigabe-liste.component.scss',
  template: `
    @if (!quittung()) {
      <p class="freigabe__kopf">{{ kopf() }}</p>
      @if (freigabe().metadaten) {
        <p class="freigabe__satz">{{ t().satz }}</p>
      }
      @if (freigabe().probleme.length) {
        <div class="freigabe__probleme">
          <p>{{ t().probleme(freigabe().probleme.length) }}</p>
          <ul [id]="problemeId">
            @for (p of problemeGezeigt(); track $index) {
              <li><bdi>{{ p.titel }}</bdi> – {{ t().grund(p.grund) }}</li>
            }
          </ul>
          @if (freigabe().probleme.length > problemeSichtbar) {
            <button type="button" class="freigabe__mehr" [attr.aria-expanded]="alleProbleme()"
                    [attr.aria-controls]="problemeId" (click)="alleProbleme.set(!alleProbleme())">{{
              alleProbleme() ? t().wenigerZeigen : t().alleZeigen(freigabe().probleme.length) }}</button>
          }
        </div>
      }
      @if (freigabe().eintraege.length) {
        <button type="button" class="freigabe__auf" [attr.aria-expanded]="offen()"
                [attr.aria-controls]="offen() ? listeId : null" (click)="offen.set(!offen())">
          <span>{{ offen() ? t().listeAus : t().liste(freigabe().eintraege.length) }}</span>
        </button>
        @if (offen()) {
          <div class="freigabe__liste" [id]="listeId">
            @if (mitFilter()) {
              <label class="freigabe__filter-label" [for]="filterId">{{ t().filter }}</label>
              <input type="search" class="freigabe__filter" [id]="filterId" [value]="filter()"
                     [attr.aria-describedby]="trefferId" (input)="filtern($event)" />
              <p class="freigabe__treffer" [id]="trefferId" aria-live="polite">
                {{ t().treffer(gezeigt().length, treffer()) }}
              </p>
            }
            @for (g of gruppiert(); track g.ordner) {
              <div class="freigabe__gruppe" [attr.data-ordner]="g.ordner">
                <p class="freigabe__ordner"><bdi>{{ g.ordner || t().ohneOrdner }}</bdi></p>
                <ul>
                  @for (e of g.eintraege; track $index) {
                    <li class="freigabe__eintrag"><bdi>{{ e.titel }}</bdi></li>
                  }
                </ul>
              </div>
            }
            @if (gezeigt().length < treffer()) {
              <button type="button" class="freigabe__mehr" (click)="mehr()">{{ t().mehr }}</button>
            }
          </div>
        }
      }
    }
    <!-- Bleibt stehen: eine Statuszeile, die erst mit ihrem Text entsteht, sagen Vorleser nicht sicher an. -->
    <p [class]="quittung() ? 'freigabe__quittung' : 'freigabe__hinweis'" role="status" tabindex="-1">{{ quittung() ?? hinweis() }}</p>
    @if (!quittung()) {
      <div class="freigabe__knoepfe">
        <button type="button" class="freigabe__knopf freigabe__knopf--haupt" data-schritt="freigeben" [disabled]="sendet()"
                [attr.aria-disabled]="beschaeftigt() ? 'true' : null"
                (click)="entscheiden('freigeben')">{{ t().freigeben }}</button>
        <button type="button" class="freigabe__knopf" data-schritt="verwerfen" [disabled]="sendet()"
                [attr.aria-disabled]="beschaeftigt() ? 'true' : null"
                (click)="entscheiden('verwerfen')">{{ t().abbrechen }}</button>
      </div>
    }
  `,
})
export class FreigabeListe {
  readonly freigabe = input.required<FreigabeDaten>();
  readonly kontext = input.required<ModulKontext>();

  private readonly host = inject(MODUL_HOST);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private readonly kennung = ++naechsteKennung;
  protected readonly listeId = `freigabe-liste-${this.kennung}`;
  protected readonly filterId = `freigabe-filter-${this.kennung}`;
  protected readonly trefferId = `freigabe-treffer-${this.kennung}`;
  protected readonly problemeId = `freigabe-probleme-${this.kennung}`;
  protected readonly problemeSichtbar = PROBLEME_SICHTBAR;
  protected readonly alleProbleme = signal(false);

  protected readonly offen = signal(false);
  protected readonly filter = signal('');
  protected readonly seiten = signal(1);
  protected readonly sendet = signal(false);
  /** Während ein Zug läuft, gesperrt — `aria-disabled`, damit der Fokus bleibt (wie in `ui_entscheidung`). */
  protected readonly beschaeftigt = computed(() => this.host.beschaeftigt?.() ?? false);
  protected readonly hinweis = signal('');
  private readonly entschieden = signal<'freigeben' | 'verwerfen' | null>(null);

  protected readonly t = computed(() => TEXTE_FREIGABE[this.kontext().sprache]);
  protected readonly mitFilter = computed(() => this.freigabe().eintraege.length > SEITE);
  protected readonly gezeigt = computed(() => sichtbar(this.freigabe().eintraege, this.filter(), this.seiten()));
  protected readonly treffer = computed(() => anzahlTreffer(this.freigabe().eintraege, this.filter()));
  protected readonly gruppiert = computed(() => gruppen(this.gezeigt()));
  protected readonly problemeGezeigt = computed(() =>
    (this.alleProbleme() ? this.freigabe().probleme : this.freigabe().probleme.slice(0, PROBLEME_SICHTBAR)));
  /** Review N4 (7): beim Metadaten-Flow „N Inhalte werden erschlossen“, sonst neutral mit dem
   *  Flow — die Zahl nur, wenn es Einträge gibt. */
  protected readonly kopf = computed(() => {
    const f = this.freigabe();
    return f.metadaten === false ? this.t().kopfFlow(f.flow ?? '', f.anzahl) : this.t().kopf(f.anzahl);
  });

  /** Die eine Zeile nach der Entscheidung bzw. im Verlauf — sonst `null` (die ganze Box). Review N4
   *  (2): neutral „Entscheidung gesendet“ — was daraus wurde (gestartet, abgelaufen, nicht mehr
   *  offen, abgelehnt), sagt die Antwort darunter. */
  protected readonly quittung = computed(() => {
    const t = this.t();
    const wahl = this.entschieden();
    if (wahl) return t.gesendet(wahl);
    return this.kontext().nurLesen ? t.vorbei(this.freigabe().anzahl) : null;
  });

  protected filtern(ereignis: Event): void {
    this.filter.set((ereignis.target as HTMLInputElement).value);
    this.seiten.set(1);
  }

  /** Mit dem letzten „Weitere zeigen“ verschwindet der Knopf — der Fokus geht an den ersten neuen Eintrag (WCAG
   *  2.4.3). Nach Ordnern gruppiert ist das nicht unbedingt der erste hinter den bisherigen. */
  protected mehr(): void {
    const vorher = new Set(this.gezeigt());
    this.seiten.update((n) => n + 1);
    if (this.gezeigt().length < this.treffer()) return;
    const stelle = this.gruppiert().flatMap((g) => g.eintraege).findIndex((e) => !vorher.has(e));
    afterNextRender(() => {
      const neu = this.element.nativeElement.querySelectorAll<HTMLElement>('.freigabe__eintrag')[stelle];
      if (!neu) return;
      neu.tabIndex = -1;
      neu.focus();
    }, { injector: this.injector });
  }

  protected async entscheiden(schritt: 'freigeben' | 'verwerfen'): Promise<void> {
    if (this.sendet() || this.beschaeftigt()) return;
    this.sendet.set(true);
    this.hinweis.set('');
    try {
      const f = this.freigabe();
      const antwort = await this.host.auftrag({ schritt, ablauf: f.ablauf, freigabe: f.id });
      if (antwort['gesendet'] === true) {
        this.entschieden.set(schritt);
        // Die Knöpfe verschwinden — der Fokus geht auf die Quittung statt verloren (WCAG 2.4.3)
        setTimeout(() => this.element.nativeElement.querySelector<HTMLElement>('.freigabe__quittung')?.focus());
      }
      else this.gescheitert(schritt, antwort['unklar'] === true);
    } catch {
      this.gescheitert(schritt, false);
    } finally {
      this.sendet.set(false);
    }
  }

  /** Review UE-E, Befund 1: die Shell hat die Box beim Senden geschlossen und wieder geöffnet — der Knopf ist
   *  neu gebaut. Ging der Fokus dabei verloren (WCAG 2.4.3), geht er an ihn zurück; steht er woanders, bleibt er dort. */
  private gescheitert(schritt: 'freigeben' | 'verwerfen', unklar: boolean): void {
    this.hinweis.set(unklar ? this.t().unklar : this.t().fehlgeschlagen);
    setTimeout(() => {
      const el = this.element.nativeElement;
      const aktiv = (el.getRootNode() as Document | ShadowRoot).activeElement;
      if (aktiv && aktiv !== document.body) return;
      el.querySelector<HTMLElement>(`[data-schritt="${schritt}"]`)?.focus();
    });
  }
}
