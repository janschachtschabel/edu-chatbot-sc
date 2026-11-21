/**
 * AS-2b (Plan 2026-11-09): das Ablaufbild — die Schrittfolge als Zeichnung (`ablauf-bild.ts`).
 *
 * Paket B (Plan 2026-11-20): Die Kästen sind Knöpfe in einer benannten Liste — per Tab erreichbar,
 * Enter und Leertaste öffnen den Schritt, Pfeiltasten, Pos1 und Ende tragen den Fokus von Kasten zu
 * Kasten. Was nicht in den Kasten passt, steht ungekürzt im Namen für Screenreader und im Tooltip.
 * Der in der Liste geöffnete Schritt ist markiert (`aria-current`, breiter Rand).
 *
 * Bild-Nachtrag (Plan 2026-11-20): gezeichnet ist in der Grundansicht nur der gerade Weg zum
 * folgenden Schritt. Wohin ein Schritt springt, steht im Kasten — je Ziel ein Knopf (der Klick
 * öffnet das Ziel), dazu „← 4“: so viele Schritte springen hierher. Bögen gibt es für EINEN
 * Schritt: den geöffneten, oder als Vorschau den unter Zeiger oder Fokus — hinaus kräftig und
 * beschriftet (ein Stamm mit Ästen zu den Zielen), herein fein gepunktet. `alleWege` zeichnet
 * wieder alle.
 *
 * Review Studio und Bedienbarkeit (Plan 2026-11-20):
 * - U1: der Kasten spricht in dem, was die Person sieht — oben die ersten Wörter des Texts (ohne
 *   Text: was am Schritt hängt, sonst die Kennung), darunter klein Art und Kennung. Ein Ziel sagt,
 *   WIE man dorthin kommt: „Ja → grundlage“, „Teil ablage da → …“, „sonst → …“.
 * - U2: der erste Kasten heißt „Start“, ein `ende`-Schritt hat einen doppelten Rand.
 * - Befund 5: ein Lauf, der an einem Schritt ausläuft, steht als Zeile da („endet hier, wenn keine
 *   Regel greift“) — kein Knopf, mit eigenem Zeichen, und im Namen des Kastens.
 * - Befund 4: alle Maße kommen aus der Grundschrift (`masse`, einmal gelesen) — die Schrift der
 *   Kästen steht in `rem`, die Kästen wachsen mit (SC 1.4.4).
 * - Befund 12: alles, was die Vorlage zeigt, ist EINMAL je Bild gerechnet (`sicht`) — vorher rief
 *   sie `name(k)` und `zielName(z)` bei jedem Durchlauf für jeden Kasten.
 *
 * Die Bögen bleiben Schmuck (`aria-hidden`): dieselbe Auskunft tragen die Ziel-Knöpfe und die
 * Schrittfolge unter „Prüfen und Schrittfolge“. Bögen „bei Fehler“ sind gestrichelt, nicht nur
 * andersfarbig; ein Kasten mit unbekanntem Ziel hat einen kräftigeren Rand und ein ⚠.
 *
 * Kästen als HTML über der Zeichnung statt als SVG-Gruppen: ein echter Knopf bringt Fokus, Tastatur
 * und Auslassungspunkte mit. Darum stehen sie mit `left`/`top` an den Koordinaten der Zeichnung —
 * physisch, nicht logisch: die Bögen kennen keine Schreibrichtung.
 */
import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, ElementRef, inject, input, output, signal } from '@angular/core';

import { StudioLanguageService } from '../i18n/studio-language.service';
import { bildAus, type Kasten, masse, schriftFaktor, spurenVon, wegeVon } from './ablauf-bild';
import type { FolgeZeile } from './ablauf-folge';
import { type AnhangArt, anhangKurz, anhangVoll } from './ablauf-schritt';
import { markePfad, symbolPfad } from './ablauf-symbole';
import type { KastenZiel, ZielWeg } from './ablauf-wege';

/** Die Wege des gezeigten Schritts stehen allein da — ihre Beschriftung darf länger sein. */
const ZEICHEN = 30;
/** … neben dem geraden Weg ist nur Platz bis zur Kante des Kastens. */
const ZEICHEN_GERADE = 22;
let naechste = 0;

interface Bogen {
  readonly von: number;
  readonly nach: number;
  readonly spur: number;
  readonly fehler: boolean;
  /** Ein Weg des gezeigten Schritts hinaus … */
  readonly aktiv: boolean;
  /** … oder zu ihm herein. */
  readonly ein: boolean;
}

/** Ein Ziel, wie es im Kasten steht. */
interface ZielSicht {
  /** Die Stelle des Ziels; `null`: das Ziel gibt es nicht (markierter Text statt Knopf). */
  readonly nach: number | null;
  readonly fehler: boolean;
  readonly ziel: string;
  /** Wie man dorthin kommt: „Ja · Text“, „sonst“, „bei Fehler“ — `''`, wo es nichts zu sagen gibt. */
  readonly wie: string;
  /** Name und Tooltip: wohin — und über welche Wahl oder Regel, ungekürzt. */
  readonly name: string;
}

/** Ein Kasten mit allem, was die Vorlage von ihm zeigt — einmal gerechnet (Befund 12). */
interface KastenSicht {
  readonly k: Kasten;
  readonly art: string;
  /** Die Hauptzeile — und woher sie kommt: der Text des Schritts, sein Anhang, sonst die Kennung. */
  readonly haupt: string;
  readonly hauptAus: 'text' | 'anhang' | 'id';
  /** Der Anhang als Schild in der zweiten Zeile — `null`, wenn er schon die Hauptzeile ist (oder fehlt). */
  readonly schild: string | null;
  /** Vor dem Anhang in der Hauptzeile steht die Marke seiner Sorte. */
  readonly mitMarke: boolean;
  readonly name: string;
  readonly vonText: string;
  readonly ziele: readonly ZielSicht[];
  readonly fehlerZiel: ZielSicht | null;
  /** Befund 5: „endet hier, wenn keine Regel greift“ — `null`, wo der Lauf nicht ausläuft. */
  readonly endet: string | null;
  readonly zieleName: string;
  readonly mehrName: string;
  readonly mehrText: string;
}

@Component({
  selector: 'studio-ablauf-bild',
  imports: [NgTemplateOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './ablauf-bild.component.scss',
  templateUrl: './ablauf-bild.component.html',
})
export class AblaufBildComponent {
  private readonly lang = inject(StudioLanguageService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  protected readonly t = this.lang.t;
  protected readonly plural = this.lang.plural;
  /** Je Bild eine eigene Pfeilspitze — zwei Bilder auf einer Seite teilen sonst eine Kennung. */
  protected readonly marke = `ab-spitze-${++naechste}`;
  /**
   * Befund 4: die Maße folgen der Grundschrift des Browsers — einmal gelesen, beim Anlegen des
   * Bilds. Wer sie umstellt, lädt die Seite ohnehin neu; ein Beobachter je Bild wäre mehr Aufwand
   * als Nutzen.
   */
  protected readonly m = masse(schriftFaktor(getComputedStyle(document.documentElement).fontSize));
  protected readonly zielHoehe = this.m.zielH - this.m.zielAbstand;

  readonly folge = input.required<readonly FolgeZeile[]>();
  /** Die Stelle des Schritts, der in der Liste gerade offen ist — er ist im Bild markiert. */
  readonly aktuell = input<number | null>(null);
  /** Alle Bögen zeichnen statt nur die Wege eines Schritts. */
  readonly alleWege = input(false);
  /** Die Stelle des gewählten Schritts in `schritte`. */
  readonly waehlen = output<number>();

  /** Kästen, deren Ziele aufgeklappt sind („+n“). */
  protected readonly offen = signal<ReadonlySet<number>>(new Set());
  /** Vorschau: der Kasten unter dem Zeiger bzw. mit dem Fokus. */
  protected readonly schwebt = signal<number | null>(null);
  protected readonly fokus = signal<number | null>(null);

  readonly bild = computed(() => bildAus(this.folge(), this.offen(), this.m));
  /** Der Schritt, dessen Wege gezeichnet sind: die Vorschau vor dem geöffneten. */
  protected readonly gezeigt = computed(() => {
    const nr = this.schwebt() ?? this.fokus() ?? this.aktuell();
    return nr !== null && nr < this.bild().kaesten.length ? nr : null;
  });
  protected readonly breite = computed(() => {
    const bild = this.bild();
    return this.alleWege() ? Math.max(bild.breite, bild.breiteWege) : bild.breiteWege;
  });

  /** Befund 12: je Kasten alles, was die Vorlage zeigt — einmal je Bild (und Sprache). */
  protected readonly sicht = computed<readonly KastenSicht[]>(() => {
    const kaesten = this.bild().kaesten;
    return kaesten.map((k) => this.kastenSicht(k, kaesten));
  });

  /** Der gerade Weg zum folgenden Schritt — immer gezeichnet; der Pfad steht schon dabei. */
  protected readonly gerade = computed(() => {
    const k = this.bild().kaesten;
    return this.bild().linien.filter((l) => l.gerade).map((l) => {
      const x = k[l.von].x + this.m.kastenB / 2;
      return { von: l.von, d: `M ${x} ${k[l.von].y + k[l.von].hoehe} V ${k[l.von + 1].y - 1}` };
    });
  });

  /** Die Striche vor den Zweigen — mittig im Abstand zum Kasten darüber. */
  protected readonly zweige = computed(() => {
    const k = this.bild().kaesten;
    return k.filter((kasten) => kasten.zweig).map((kasten) => {
      const darueber = k[kasten.nr - 1];
      return { nr: kasten.nr, x1: kasten.x, x2: kasten.x + kasten.breite, y: (darueber.y + darueber.hoehe + kasten.y) / 2 };
    });
  });

  /** Die Bögen: die Wege des gezeigten Schritts — mit `alleWege` alle, seine zuletzt (obenauf). */
  protected readonly boegen = computed<readonly (Bogen & { readonly d: string })[]>(() => {
    const bild = this.bild();
    const nr = this.gezeigt();
    const mitPfad = (b: Bogen) => ({ ...b, d: this.bogenD(b, bild.kaesten) });
    if (!this.alleWege()) {
      if (nr === null) return [];
      return wegeVon(bild, nr).filter((w) => !w.gerade).map((w) => mitPfad({
        von: w.von, nach: w.nach, spur: w.spur, fehler: w.fehler,
        aktiv: w.richtung === 'aus', ein: w.richtung === 'ein' }));
    }
    const alle = bild.linien.filter((l) => !l.gerade).map((l) => mitPfad({
      von: l.von, nach: l.nach, spur: l.spur, fehler: l.art === 'fehler',
      aktiv: l.von === nr, ein: l.nach === nr && l.von !== nr }));
    return [...alle.filter((b) => !b.aktiv && !b.ein), ...alle.filter((b) => b.ein), ...alle.filter((b) => b.aktiv)];
  });

  /**
   * Die Beschriftungen der Wege. Am geraden Weg steht IMMER, welche Wahl oder Regel ihn geht (U1,
   * Sichtprüfung: „Ja“ führte zum folgenden Schritt, im Kasten stand nur „Nein → ende“) — je Abstand
   * zwischen zwei Kästen höchstens ein Wort, sie überdecken sich nie. An den Bögen stehen sie nur
   * für den gezeigten Schritt: am Ziel, rechts der Bögen.
   */
  protected readonly beschriftungen = computed(() => {
    const bild = this.bild();
    const nr = this.gezeigt();
    const { m } = this;
    const aus: { x: number; y: number; text: string }[] = [];
    for (const kasten of bild.kaesten) {
      const gerade = kasten.naechster ? this.wegeText(kasten.naechster, ZEICHEN_GERADE) : '';
      if (gerade) aus.push({ x: kasten.x + m.kastenB / 2 + 12, y: kasten.y + kasten.hoehe + m.zeile + 1, text: gerade });
    }
    if (nr === null) return aus;
    const k = bild.kaesten[nr];
    const x = k.x + m.kastenB + ((this.alleWege() ? bild.spuren : spurenVon(k)) + 1) * m.spur;
    const jeZiel = new Map<number, number>();
    for (const z of k.ziele) {
      const text = z.nach === null ? '' : this.wegeText(z);
      if (!text) continue;
      const zeile = jeZiel.get(z.nach!) ?? 0;
      jeZiel.set(z.nach!, zeile + 1);
      aus.push({ x, y: this.mitte(bild.kaesten[z.nach!]) + m.versatz + 4 + zeile * m.zeile, text });
    }
    return aus;
  });

  private bogenD(b: Bogen, k: readonly Kasten[]): string {
    const { m } = this;
    const x = k[b.von].x + m.kastenB;
    return `M ${x} ${this.mitte(k[b.von]) - m.versatz} H ${x + (b.spur + 1) * m.spur} `
      + `V ${this.mitte(k[b.nach]) + m.versatz} H ${x + 2}`;
  }

  protected readonly symbol = symbolPfad;
  protected readonly markeVon = (art: AnhangArt): string => markePfad(art);

  private kastenSicht(k: Kasten, kaesten: readonly Kasten[]): KastenSicht {
    const art = this.art(k);
    const anhang = k.anhang ? anhangKurz(k.anhang, this.lang) : '';
    // U1: was die Person liest — sonst was am Schritt hängt, sonst die Kennung
    const hauptAus = k.kurz ? 'text' : anhang ? 'anhang' : 'id';
    const haupt = hauptAus === 'text' ? k.kurz : hauptAus === 'anhang' ? anhang : (k.id || '—');
    const endet = k.endet ? this.t(`ablaufBild.endet.${k.endet}`) : null;
    const vonText = k.von.length
      ? this.plural('ablaufBild.von', k.von.length, { liste: k.von.map((nr) => kaesten[nr].id || '—').join(', ') })
      : '';
    return {
      k, art, haupt, hauptAus, schild: hauptAus === 'text' && anhang ? anhang : null, endet, vonText,
      // die Marke vor dem Anhang nur, wo sie etwas anderes zeigt als das Zeichen der Art daneben
      // (am KI-Abschnitt das Sechseck der Werkzeuge; am Werkzeug-Schritt wäre es dasselbe zweimal)
      mitMarke: !!k.anhang && markePfad(k.anhang.art) !== symbolPfad(k.typ),
      ziele: k.sichtbar.map((z) => this.zielSicht(z)),
      fehlerZiel: k.fehlerZiel ? this.zielSicht(k.fehlerZiel) : null,
      // „Start, Schritt {id}, {Art}, „{Text}“, {Anhang}, …“ — ungekürzt, für Screenreader und als Tooltip
      name: [
        k.start ? this.t('ablaufBild.start') : '',
        k.id ? this.t('ablaufBild.schritt', { id: k.id }) : this.t('ablaufBild.schrittOhneKennung'),
        art,
        k.kurz ? this.t('ablaufBild.textZitat', { text: k.kurz }) : '',
        k.anhang ? anhangVoll(k.anhang, this.lang) : '',
        k.unbekannt ? this.t('ablaufBild.zielUnbekannt') : '',
        endet ?? '',
        vonText,
      ].filter(Boolean).join(', '),
      zieleName: this.t('ablaufBild.ziele', { id: k.id || '—' }),
      mehrName: k.mehr ? this.plural('ablaufBild.mehrZiele', k.mehr) : this.t('ablaufBild.wenigerZiele'),
      mehrText: k.mehr ? this.t('ablaufBild.mehr', { count: k.mehr }) : this.t('ablaufBild.weniger'),
    };
  }

  /** Die Art als Wort — wie in der Auswahl am Schritt; ohne Art sagt der Kasten es. */
  private art(k: Kasten): string {
    if (!k.typ) return this.t('ablaufBild.ohneArt');
    const key = `feld.Schritt.typ.wahl.${k.typ}`;
    return this.lang.has(key) ? this.t(key) : k.typ;
  }

  private zielSicht(z: KastenZiel): ZielSicht {
    const voll = this.wegeText(z, null, false);
    const name = z.nach === null ? this.t('ablaufBild.zielFehlt', { id: z.ziel })
      : z.fehler ? this.t('ablaufBild.zielFehlerName', { id: z.ziel })
      : voll ? this.t('ablaufBild.zielWege', { id: z.ziel, wege: voll }) : this.t('ablaufBild.zumSchritt', { id: z.ziel });
    return { nach: z.nach, fehler: z.fehler, ziel: z.ziel, wie: this.wegeText(z, null, true), name };
  }

  /**
   * Die Pfeile zu einem Ziel als Text, jede Aussage einmal: „Ja · Text“, „sonst“, „Teil x da“.
   * `zeichen`: die Länge, ab der gekürzt wird (`null`: nie); `kurz`: ein Vergleich nennt nur seinen Wert.
   */
  private wegeText(z: KastenZiel, zeichen: number | null = ZEICHEN, kurz = true): string {
    const text = [...new Set(z.wege.map((w) => this.wegText(w, kurz)).filter(Boolean))].join(' · ');
    return zeichen !== null && text.length > zeichen ? `${text.slice(0, zeichen - 1)}…` : text;
  }

  private wegText(w: ZielWeg, kurz: boolean): string {
    if (w.wert) return this.vergleichText(w.wert, kurz);
    if (w.art === 'fehler') return this.t('ablaufBild.fehler');
    if (w.art === 'freitext') return this.t('ablaufBild.freitext');
    switch (w.bedingung) {
      case 'sonst': return this.t('weiter.bedingung.sonst');
      // U1: die Bedingung als kurzer Satz — ein nackter Name sähe aus wie eine Schnellantwort
      case 'teil': return this.t('ablaufBild.wenn.teil', { name: w.beschriftung });
      case 'gewaehlt': return this.t('ablaufBild.wenn.gewaehlt', { wert: w.beschriftung });
      case 'seite': return this.t('ablaufBild.wenn.seite', { muster: w.beschriftung });
      default: return w.beschriftung;
    }
  }

  /** „teil.x ist gleich „Ordner““ wie in der Schrittfolge; kurz (am Bogen, im Kasten) nur der
   *  verglichene Wert — dort unterscheiden sich die Regeln einer Verzweigung, die Quelle ist meist
   *  dieselbe. */
  private vergleichText(w: NonNullable<ZielWeg['wert']>, kurz: boolean): string {
    const wert = w.wert ? this.t('weiter.wert', { wert: w.wert }) : '';
    if (kurz && wert) return wert;
    const key = `weiter.vergleich.${w.vergleich}`;
    return [w.quelle, this.lang.has(key) ? this.t(key) : w.vergleich, wert].filter(Boolean).join(' ');
  }

  /** Die Ziele sind per Tab nur dort erreichbar, wo der Fokus steht oder der Schritt geöffnet ist —
   *  40 Kästen mit je drei Zielen wären sonst über hundert Tab-Stopps. */
  protected tab(nr: number): 0 | -1 {
    return nr === this.fokus() || nr === this.aktuell() ? 0 : -1;
  }

  protected fokusAus(event: FocusEvent): void {
    const bleibt = event.relatedTarget instanceof Node
      && (event.currentTarget as HTMLElement).contains(event.relatedTarget);
    if (!bleibt) this.fokus.set(null);
  }

  /** Ein Ziel-Knopf: den Schritt öffnen. Die Vorschau endet — gezeigt sind dann SEINE Wege. */
  protected springen(nach: number): void {
    this.schwebt.set(null);
    this.waehlen.emit(nach);
  }

  protected umschalten(nr: number): void {
    this.offen.update((alt) => {
      const neu = new Set(alt);
      if (!neu.delete(nr)) neu.add(nr);
      return neu;
    });
  }

  /** Pfeiltasten, Pos1 und Ende: der Fokus wandert, ohne durch alle Kästen zu tabben. */
  protected taste(event: KeyboardEvent, nr: number): void {
    const letzter = this.bild().kaesten.length - 1;
    const ziel = event.key === 'ArrowDown' ? Math.min(nr + 1, letzter)
      : event.key === 'ArrowUp' ? Math.max(nr - 1, 0)
      : event.key === 'Home' ? 0
      : event.key === 'End' ? letzter : null;
    if (ziel === null) return;
    event.preventDefault();   // sonst rollt die Fläche zusätzlich
    this.host.nativeElement.querySelectorAll<HTMLElement>('.ab-kasten')[ziel]?.focus();
  }

  /** Die Mitte des Kopfs — dort setzen die Bögen an, auch wenn darunter Ziele stehen. */
  private mitte(k: Kasten): number {
    return k.y + this.m.kastenH / 2;
  }
}
