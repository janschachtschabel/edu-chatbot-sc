/**
 * Der Baum des Abgleichs (Plan 2026-12-24, UE-C): je Punkt des Entwurfs eine Zeile, Muster und Tasten wie in
 * Bestand und Entwurf (`_baum/`). Alles wird einmal gezeichnet; Klappen schaltet nur `aria-expanded` und
 * `hidden` — Fokus und Rollstand bleiben.
 *
 * Links stehen in den Zeilen; in der Tab-Folge ist nur, was zum aktiven Eintrag gehört.
 */
import { fokussiereEintrag, rolleImBaum } from '../_baum/baum-fokus';
import { type BaumEintrag, flach, tastenAktion } from '../_baum/baum-tasten';
import { PFEIL, svgSymbol } from '../_baum/pfeil';
import { heisstGleich, istUngewiss, type Knoten, summe, text, zahl } from './abgleich-daten';
import { el, fremd, link, type Umfeld } from './abgleich-dom';

/** Bis so viele Zeilen steht der Baum offen da (wie im Upload-Modul), sonst beginnt er zugeklappt. */
const ALLES_OFFEN_BIS = 8;

/** Was die Person am Baum eingestellt hat — überlebt das Neuzeichnen (Sprachwechsel). */
export interface BaumStand { offen: Set<string>; aktiv: string }

export function neuerStand(wurzeln: Knoten[]): BaumStand {
  const alle = flach(wurzeln);
  return { offen: new Set(alle.length <= ALLES_OFFEN_BIS ? alle.filter((k) => k.kinder.length).map((k) => k.pfad) : []), aktiv: '0' };
}

export class AbgleichBaum {
  readonly baum: HTMLUListElement;
  /** Fehlt, wenn es nichts zu klappen gibt. */
  readonly alles: HTMLButtonElement | null = null;
  private readonly eintraege = new Map<string, HTMLLIElement>();
  private readonly klappbar: string[];

  /** `mitTreffern`: gezählt wurde — dann trägt jede Zeile ihre Treffer oder „nicht gezählt“. */
  constructor(private readonly wurzeln: Knoten[], private readonly stand: BaumStand, private readonly u: Umfeld,
    private readonly mitTreffern: boolean) {
    this.klappbar = flach(wurzeln).filter((k) => k.kinder.length).map((k) => k.pfad);
    this.baum = this.gruppe(wurzeln, 1);
    this.baum.className = 'a__baum a__rollt';
    this.baum.setAttribute('role', 'tree');
    this.baum.setAttribute('aria-label', u.t.baum);
    this.baum.addEventListener('keydown', (e) => this.taste(e));
    this.baum.addEventListener('click', (e) => this.klick(e));
    this.baum.addEventListener('focusin', (e) => this.setzeAktiv(this.pfadVon(e)));
    if (this.klappbar.length) {
      this.alles = el('button', 'a__knopf a__alles');
      this.alles.type = 'button';
      this.alles.addEventListener('click', () => {
        this.stand.offen = new Set(this.allesOffen() ? [] : this.klappbar);
        this.zeige();
        rolleImBaum(this.eintraege.get(this.stand.aktiv)!);        // der gewählte Eintrag bleibt im Bild
      });
    }
    this.zeige();
  }

  fokussiere(ruhig = false): void {
    const li = this.eintraege.get(this.stand.aktiv);
    if (li) fokussiereEintrag(li, ruhig);
  }

  private allesOffen(): boolean {
    return this.klappbar.every((p) => this.stand.offen.has(p));
  }

  private gruppe(knoten: Knoten[], ebene: number): HTMLUListElement {
    const ul = el('ul', 'a__gruppe', ...knoten.map((k, i) => {
      const li = this.eintrag(k);
      li.setAttribute('aria-level', String(ebene));
      li.setAttribute('aria-setsize', String(knoten.length));
      li.setAttribute('aria-posinset', String(i + 1));
      if (k.kinder.length) li.append(this.gruppe(k.kinder, ebene + 1));
      return li;
    }));
    ul.setAttribute('role', 'group');
    return ul;
  }

  private eintrag(k: Knoten): HTMLLIElement {
    const z = k.zeile;
    const t = this.u.t;
    const gleich = z.art !== 'neu' && !!z.wlo && heisstGleich(z);
    const ungewiss = istUngewiss(z);
    const titel = gleich ? el('span', 'a__titel', link(this.u, text(z.titel), z.wlo?.url)) : fremd(text(z.titel), 'a__titel');

    // Leerzeichen zwischen den Teilen: die Beschreibung für Vorleser ist der zusammengezogene Text
    const angaben = el('span', 'a__angaben', el('span', `a__art a__art--${ungewiss ? 'ungewiss' : z.art}`, ungewiss ? t.nichtGefunden : t.art[z.art]));
    const dazu = (e: Node) => angaben.append(' ', e);
    const zahlen = [...(gleich ? this.fundort(z.wlo!) : []), this.treffer(k)].filter(Boolean);
    if (zahlen.length) dazu(el('span', 'a__neben', zahlen.join(' · ')));
    if (z.abdeckung?.luecke === true && this.mitTreffern) dazu(el('span', 'a__art a__art--luecke', t.luecke));
    if (k.kinder.length) dazu(el('span', 'a__neben a__summe', t.summe(summe(k))));
    if (z.wlo && z.art !== 'neu' && !gleich) {
      const p = el('span', 'a__neben a__anders', `${t.inEdu} `, link(this.u, text(z.wlo.titel), z.wlo.url));
      for (const teil of this.fundort(z.wlo)) p.append(` · ${teil}`);
      dazu(p);
    }
    angaben.id = `a${k.pfad}`;

    const pfeil = el('span', 'a__pfeil');
    pfeil.setAttribute('aria-hidden', 'true');
    if (k.kinder.length) pfeil.append(el('span', 'bb-icon', svgSymbol(PFEIL)));
    const li = el('li', 'a__eintrag', el('span', 'a__zeile', pfeil, el('span', 'a__text', titel, ' ', angaben)));
    li.dataset['pfad'] = k.pfad;
    li.setAttribute('role', 'treeitem');
    li.setAttribute('aria-label', text(z.titel));
    li.setAttribute('aria-describedby', angaben.id);
    this.eintraege.set(k.pfad, li);
    return li;
  }

  /** „unter Mechanik“ (nur ohne zugeordneten Elternpunkt gefunden) und die Zahl der Inhalte. */
  private fundort(w: NonNullable<Knoten['zeile']['wlo']>): string[] {
    const { t } = this.u;
    return [...(text(w.eltern_titel) ? [t.unter(text(w.eltern_titel))] : []),
      ...(typeof w.anzahl === 'number' ? [t.inhalte(zahl(w.anzahl))] : [])];
  }

  /** Paket U5: Treffer in ganz edu-sharing. „ebene“ (nach Regel nicht gezählt) steht einmal unter „Genauer“. */
  private treffer({ zeile: z }: Knoten): string {
    if (!this.mitTreffern || z.abdeckung_fehlt === 'ebene') return '';
    if (!z.abdeckung) return this.u.t.nichtGezaehlt;
    return this.u.t.treffer(zahl(z.abdeckung.total)) + (z.abdeckung.geraten?.length ? ` ${this.u.t.geraten}` : '');
  }

  /** Klappstand ins DOM; steckt der aktive Eintrag in einem zugeklappten Zweig, wird es dessen Knoten. */
  private zeige(): void {
    const sichtbar = flach(this.sicht()).map((e) => e.pfad);
    let aktiv = this.stand.aktiv;
    while (!sichtbar.includes(aktiv) && aktiv.includes('-')) aktiv = aktiv.slice(0, aktiv.lastIndexOf('-'));
    for (const pfad of this.klappbar) {
      const li = this.eintraege.get(pfad)!;
      const offen = this.stand.offen.has(pfad);
      li.setAttribute('aria-expanded', String(offen));
      li.querySelector('.a__pfeil')!.classList.toggle('a__pfeil--offen', offen);
      (li.lastElementChild as HTMLElement).hidden = !offen;
    }
    if (this.alles) this.alles.textContent = this.allesOffen() ? this.u.t.allesZu : this.u.t.allesAuf;
    this.setzeAktiv(aktiv);
  }

  private setzeAktiv(pfad: string): void {
    this.stand.aktiv = pfad;
    for (const [p, li] of this.eintraege) {
      li.tabIndex = p === pfad ? 0 : -1;
      for (const a of li.firstElementChild!.querySelectorAll('a')) a.tabIndex = li.tabIndex;
    }
  }

  private sicht(knoten = this.wurzeln): BaumEintrag[] {
    return knoten.map((k) => ({
      pfad: k.pfad, eltern: k.eltern, aufklappbar: k.kinder.length > 0,
      kinder: this.stand.offen.has(k.pfad) ? this.sicht(k.kinder) : [],
    }));
  }

  private pfadVon(e: Event): string {
    return (e.target as Element).closest<HTMLElement>('[role="treeitem"]')?.dataset['pfad'] ?? this.stand.aktiv;
  }

  private umschalten(pfad: string): void {
    if (!this.stand.offen.delete(pfad)) this.stand.offen.add(pfad);
    this.zeige();
  }

  private klick(e: Event): void {
    const ziel = e.target as Element;
    if (ziel.closest('a') || !ziel.closest('.a__zeile')) return;
    this.setzeAktiv(this.pfadVon(e));
    this.eintraege.get(this.stand.aktiv)!.focus({ preventScroll: true });
    if (this.klappbar.includes(this.stand.aktiv)) this.umschalten(this.stand.aktiv);
  }

  private taste(e: KeyboardEvent): void {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if ((e.target as Element).closest('a') && (e.key === 'Enter' || e.key === ' ')) return;
    const a = tastenAktion(e.key, flach(this.sicht()), this.stand.aktiv, (x) => this.stand.offen.has(x.pfad));
    if (!a) return;
    e.preventDefault();
    if (a.art === 'fokus') {
      this.setzeAktiv(a.pfad);
      this.fokussiere();
    } else if (a.art === 'inhalte') {
      this.eintraege.get(this.stand.aktiv)!.querySelector('a')?.click();
    } else if (a.art !== 'nichts') {
      this.umschalten(a.eintrag.pfad);
      this.fokussiere();                          // stand der Fokus auf einem Link, bleibt er beim Eintrag
    }
  }
}
