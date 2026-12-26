/**
 * `<boerdi-ui-strukturentwurf>` — der Strukturentwurf (Paket U2, Plan 2026-11-04), seit Paket BU-2
 * ein nachgeladenes, rahmenloses Custom Element (`laden: "bei_bedarf"`, Vertrag
 * `_nachladen/element-vertrag.ts`). Verhalten wie zuvor als Komponente: eine NEUE Gliederung — von
 * der KI erzeugt, aus WLO, aus Ordnern oder aus einem Dokument —, die die Person hier bearbeitet.
 * Der Kopf sagt „Entwurf (…)“: ein Entwurf sieht nie aus wie der Bestand (`ui-themenbaum`).
 *
 * Bedienung nach APG „Tree View“ wie der Bestand; darunter die Umbau-Leiste (Hinzufügen mit Wort, Symbolknöpfe)
 * und zugeklappt „Knoten bearbeiten“ (Detailfeld des aktiven Punkts) und die Vorgaben (Gestaltung
 * 2026-12-17). Tasten im Baum: F2/Enter → Titelfeld, Entf/Rücktaste löschen, Alt+Umschalt+↑/↓
 * verschieben, Alt+Umschalt+→/← ein-/ausrücken, Strg+Z rückgängig. Jede Aktion sagt die
 * Statuszeile an, eine unmögliche ihren Grund. Aus der Leiste bleibt der Fokus am Knopf, aus dem
 * Baum am Punkt.
 *
 * Abfragend: „Übernehmen“ antwortet (`host.antworten`); außerdem merkt das Modul seinen Stand bei
 * jeder Änderung vor (`host.vormerken`) — eine getippte Nachricht nimmt ihn mit. Nur lesend und
 * nach dem Aushängen nimmt es die Vormerkung zurück. Herunterladen geht auch nur lesend.
 *
 * Zeichnen: nach jeder Bearbeitung neu, der Baum abgeglichen (`BaumZeichner`), die Statuszeile
 * bleibt dasselbe Element (sonst sagen Vorleser nichts an). Während ein Feld bearbeitet wird, bleibt
 * das Detailfeld stehen (Cursor, Eingabemethode). Der Fokus findet nach dem Neuzeichnen über `id`
 * bzw. `data-fokus` zurück.
 *
 * Plan 2026-12-15, TE-4: Vorgaben-Kopf und Vokabular je Punkt sind Auswahlfelder (`change`), jede
 * Wahl ein Rückgängig-Schritt mit Ansage. Seit MS-1 Mehrfachauswahl: ein Kästchen nimmt seinen Wert
 * zur Liste hinzu oder heraus, „Wie die Vorgaben“ leert die eigene Liste des Punkts. „Übernehmen“ ist gesperrt,
 * solange ein Punkt keinen Titel hat oder der Entwurf zu groß ist (Grund sichtbar). Kommt ein neuer Stand
 * aus der Redaktion (`uebernahme.zaehler`), übernimmt der Zustand ihn, und das Element merkt ihn wie jede Änderung vor. „In großer Ansicht bearbeiten“
 * gibt den Stand an die Gastseite (`host.grosseAnsicht`), nur wenn es sie gibt.
 */
import { jsonBytes, STRUKTUR_HOECHSTENS_BYTES } from '@boerdi/ui/host-events/json-groesse';

import { AnsageKern } from '../_baum/ansage-kern';
import { fokussiereEintrag, rolleImBaum } from '../_baum/baum-fokus';
import { tastenAktion } from '../_baum/baum-tasten';
import type { ElementHost, NachladeElement } from '../_nachladen/element-vertrag';
import type { ModulKontext } from '../_vertrag/ui-block';
import { alsJson, alsMarkdown, dateiname } from './entwurf-export';
import { gelesenAbschnitte } from './entwurf-gelesen';
import { eigeneWerte, type EntwurfKnoten, rahmenWerte, schlagwortListe, wirksameWerte } from './entwurf-regeln';
import {
  abschluss, aktualisiereDetails, BaumZeichner, details, el, nachDemBaum, unterDemBaum, vorDemBaum, vorgaben,
} from './entwurf-zeichnen';
import { VOKABULAR_FELDER, type VokabularFeld } from './entwurf-vokabular';
import { type Bewegung, EntwurfZustand, type Feld, type Fokus } from './entwurf-zustand';
import { STIL } from './ui-strukturentwurf.stil.generated';

export const ELEMENT = 'boerdi-ui-strukturentwurf';

const P = 'ui-strukturentwurf';
/** TV-8 (Review 2, MINOR 4): beim Tippen geht der Stand gesammelt an den Host (Vormerkung und Brücke
 *  zur Gastseite) — sofort bei Verlassen des Felds, Übernehmen, großer Ansicht und jedem anderen Zeichnen. */
export const VORMERKEN_MS = 200;

const BEWEGUNG: Readonly<Record<string, Bewegung>> = { ArrowUp: 'hoch', ArrowDown: 'runter', ArrowRight: 'ein', ArrowLeft: 'aus' };

/** `matches` ohne Ausnahme: eine Umgebung ohne den Selektor (alt, jsdom) sagt nein. */
function passt(e: Element, selektor: string): boolean {
  try {
    return e.matches(selektor);
  } catch {
    return false;
  }
}

/** Ein Bereich ohne eigenes Kästchen: seine Kinder sind Glieder der Spalte (`display: contents`). */
function bereich(): HTMLDivElement {
  return el('div', 'se-teil');
}

export class UiStrukturentwurfElement extends HTMLElement implements NachladeElement {
  host!: ElementHost;
  private _daten: Record<string, unknown> = {};
  private _kontext: ModulKontext | null = null;
  private _beschaeftigt = false;
  private readonly wurzel: ShadowRoot;
  private readonly statusZeile: HTMLParagraphElement;
  private readonly ansage: AnsageKern;
  private readonly zustand: EntwurfZustand;
  private readonly baum: BaumZeichner;
  private readonly teile: {
    vor: HTMLDivElement; nach: HTMLDivElement; details: HTMLDivElement; rahmen: HTMLDivElement; unten: HTMLDivElement;
    ende: HTMLDivElement;
  };
  /** Das Feld, das gerade bearbeitet wird — solange bleibt das Detailfeld stehen. */
  private feld: Feld | null = null;
  private detailsFuer = '';
  private statusFokus = false;
  /** Punkt und Stelle, zu denen der Baum zuletzt gerollt ist (EF-10). */
  private gerolltZu = '';
  private zeichnet = false;
  /** Die ausstehende, entprellte Vormerkung (beim Tippen). */
  private vormerkUhr: ReturnType<typeof setTimeout> | null = null;
  /** Wofür der Bereich vor dem Baum zuletzt gebaut wurde (Vorgaben-Kopf nur bei neuer Wurzel neu). */
  private vorFuer: readonly unknown[] = [];
  /** Esc für die Hinweise der Symbolknöpfe (am Fenster, im Einfangen). */
  private readonly escHinweis: (e: KeyboardEvent) => void;
  /** Wofür die Vorgaben zuletzt gebaut wurden (beim Tippen bleiben sie dieselben Elemente). */
  private rahmenFuer: readonly unknown[] = [];

  constructor() {
    super();
    this.wurzel = this.attachShadow({ mode: 'open' });
    const stil = el('style');
    stil.textContent = STIL;
    const section = el('section', P);
    const baum = el('ul', `${P}__baum ${P}__rollt`);
    baum.setAttribute('role', 'tree');
    this.baum = new BaumZeichner(baum);
    this.teile = { vor: bereich(), nach: bereich(), details: bereich(), rahmen: bereich(), unten: bereich(), ende: bereich() };
    this.statusZeile = el('p', `${P}__ansage`);
    this.statusZeile.setAttribute('role', 'status');
    this.statusZeile.setAttribute('aria-live', 'polite');
    this.ansage = new AnsageKern((t) => { this.statusZeile.textContent = t; });
    this.zustand = new EntwurfZustand((t) => this.ansage.sagen(t));
    // Gestaltung 2026-12-17: Kopf, Baum, Umbau-Leiste, dann die zugeklappten Bereiche (Knoten bearbeiten,
    // Vorgaben, nicht zugeordnet, Hinweise) und der Abschluss
    section.append(this.teile.vor, baum, this.teile.nach, this.teile.details, this.teile.rahmen, this.teile.unten,
      this.teile.ende, this.statusZeile);
    this.wurzel.append(stil, section);
    section.addEventListener('click', (e) => this.klick(e));
    section.addEventListener('keydown', (e) => this.taste(e));
    // Im Einfangen: `focus`/`blur` steigen nicht auf, und ein von Skript ausgelöstes `input` (etwa von
    // einer Eingabehilfe) auch nicht immer — so hört der Abschnitt sie trotzdem.
    section.addEventListener('input', (e) => this.eingabe(e), true);
    section.addEventListener('change', (e) => this.auswahl(e));
    section.addEventListener('focus', (e) => this.fokus(e), true);
    section.addEventListener('blur', (e) => this.verlassen(e), true);
    // der mit Esc ausgeblendete Hinweis eines Symbolknopfs kommt beim nächsten Zeigen wieder
    section.addEventListener('mouseleave', (e) => (e.target as HTMLElement).removeAttribute?.('data-still'), true);
    this.escHinweis = (e) => this.hinweisAusblenden(e);
  }

  set daten(d: Record<string, unknown>) {
    if (d === this._daten) return;
    this._daten = d ?? {};
    this.eingaben();
  }
  get daten(): Record<string, unknown> { return this._daten; }

  set kontext(k: ModulKontext) {
    if (k === this._kontext) return;
    this._kontext = k;
    this.eingaben();
    // Review BU-2, Befund 2: der Fokuswunsch nach „Übernehmen“ gilt nur dem nächsten Kontext — hat die
    // Shell die Antwort abgelehnt, holt eine spätere Statuszeile (veraltet) nicht den Fokus.
    this.statusFokus = false;
  }
  get kontext(): ModulKontext { return this._kontext as ModulKontext; }

  /** Nur der Übernehmen-Knopf hängt daran — kein Neuzeichnen (ein Feld bliebe sonst nicht stehen). */
  set beschaeftigt(b: boolean) {
    this._beschaeftigt = b;
    const haupt = this.wurzel.querySelector('[data-tat="uebernehmen"]');
    if (b || this.zustand.gesperrt) haupt?.setAttribute('aria-disabled', 'true');
    else haupt?.removeAttribute('aria-disabled');
  }
  get beschaeftigt(): boolean { return this._beschaeftigt; }

  connectedCallback(): void {
    // Review-Befund 2: im Einfangen am Fenster — ein Hover-Hinweis lässt sich auch ausblenden, wenn der
    // Fokus woanders liegt (das Widget hört Esc erst an seinem Host)
    window.addEventListener('keydown', this.escHinweis, true);
    this.zeichne();
  }

  /** Nach dem Aushängen gilt keine Vormerkung mehr (Review U2, Befund 12). */
  disconnectedCallback(): void {
    window.removeEventListener('keydown', this.escHinweis, true);
    this.uhrAus();
    this.gerolltZu = '';                                   // wieder eingehängt steht der Baum oben
    this.ansage.aufraeumen();
    this.host?.vormerken(null);
  }

  private kennung(teil: string): string {
    return `se-${this._kontext?.blockId ?? ''}-${teil}`;
  }

  private eingaben(): void {
    if (!this._kontext) return;
    const vorher = this.zustand.struktur;
    this.zustand.eingaben(this._daten, this._kontext);
    // Der Platzhalter setzt Daten und Kontext auch ohne Änderung neu — bleibt der Stand derselbe,
    // bleibt auch ein Feld stehen, in dem gerade getippt wird (Cursor, Eingabemethode).
    this.zeichne(null, this.zustand.struktur === vorher);
  }

  // ── Zeichnen ──────────────────────────────────────────────────────────────

  /** `feldStehen`: nur aus dem eigenen Tippen oder einem neuen Setzen ohne neuen Stand — dann bleibt
   *  ein bearbeitetes Detailfeld stehen; sonst zeigt es neu den Stand (Review BU-2, Befund 1). */
  private zeichne(fokus: Fokus = null, feldStehen = false, getippt = false): void {
    if (!this._kontext) return;
    const z = this.zustand;
    const k = (t: string) => this.kennung(t);
    if (z.ungueltig) {
      // Nicht lesbare Daten: nur der Satz — kein leerer Baum, kein Herunterladen (TV-8, NIT 11)
      this.vorFuer = this.rahmenFuer = [];
      this.baum.wurzel.hidden = true;
      for (const teil of Object.values(this.teile)) teil.replaceChildren();
      this.teile.nach.append(el('p', `${P}__status`, z.status));
      return this.merkeVor();
    }
    const vorher = this.wurzel.activeElement as HTMLElement | null;
    const schluessel = vorher ? (vorher.id ? `#${vorher.id}` : vorher.dataset['fokus'] ? `[data-fokus="${vorher.dataset['fokus']}"]` : '') : '';
    // MS-Fix (Review MAJOR 1): wie weit jede offene Mehrfachauswahl gerollt ist — neu gebaut stünde sie
    // oben (nur offene: sonst kostete jeder Tastendruck ein Layout)
    const listen = () => this.wurzel.querySelectorAll<HTMLElement>('[open]>[data-rollen]');
    const rollen = new Map([...listen()].map((g) => [g.dataset['rollen'], g.scrollTop]));
    this.zeichnet = true;
    try {
      // Plan 2026-11-19, A6: „Gelesener Text“ unter dem Kopf, vor dem Baum
      // TV-8 (Review 2, MINOR 4): nur neu, wenn sich etwas davon änderte — nicht bei jedem Tastendruck
      const vorFuer = [z.wurzel, z.daten, z.zahl, z.nurLesen, z.texte, this._kontext.blockId, z.uebernahmeHinweise,
        z.struktur.length > 0 && z.hatKinder, z.allesOffen, z.gelesenOffen];
      if (vorFuer.length !== this.vorFuer.length || vorFuer.some((w, i) => w !== this.vorFuer[i])) {
        this.vorFuer = vorFuer;
        this.teile.vor.replaceChildren(...vorDemBaum(z, k), ...gelesenAbschnitte(z));
      }
      this.baum.wurzel.setAttribute('aria-labelledby', k('kopf'));
      this.baum.wurzel.hidden = !z.struktur.length;
      this.baum.zeichne(z, k);
      this.teile.nach.replaceChildren(...nachDemBaum(z, k));
      this.zeichneDetails(feldStehen);
      const rahmenFuer = [z.wurzel, z.daten, z.nurLesen, z.texte, this._kontext.blockId, z.fremdeFaecher];
      if (rahmenFuer.some((w, i) => w !== this.rahmenFuer[i])) {
        this.rahmenFuer = rahmenFuer;
        this.teile.rahmen.replaceChildren(...vorgaben(z));
      }
      this.teile.unten.replaceChildren(...unterDemBaum(z));
      this.teile.ende.replaceChildren(...abschluss(z, this._beschaeftigt, k, this.grossMoeglich()));
      // … dorthin zurück — vor dem Fokus (der rollte sonst selbst), auch wenn ein Klick keinen Fokus
      // gab (Safari, Firefox macOS)
      for (const g of listen()) g.scrollTop = rollen.get(g.dataset['rollen']) ?? 0;
      // Ersetzt oder verschoben (auch ein verschobener Eintrag verliert den Fokus): zurückholen.
      if (vorher && this.wurzel.activeElement !== vorher && schluessel) {
        this.wurzel.querySelector<HTMLElement>(schluessel)?.focus({ preventScroll: this.baum.wurzel.contains(vorher) });
      }
      // EF-10: der Baum folgt dem gewählten Punkt — nur, wenn er wechselt oder wandert: beim Tippen bleibt
      // stehen, wohin die Person gerollt hat
      const eintrag = this.eintragVon(z.aktiv?.knoten.key);
      if (this.merkeStelle() && eintrag) rolleImBaum(eintrag);
      this.fokussiere(fokus);
      const status = this.teile.nach.querySelector<HTMLElement>('[data-fokus="status"]');
      if (this.statusFokus && status) {
        this.statusFokus = false;
        status.focus();                                    // Review U2, Befund 4
      }
    } finally {
      this.zeichnet = false;
    }
    if (getippt) this.merkeVorSpaeter();
    else this.merkeVor();
  }

  /** Das Detailfeld bleibt stehen, solange in ihm getippt wird und es demselben Punkt gilt. Jede andere
   *  Änderung (Rückgängig, Leiste bei fokussiertem Feld) baut es aus dem Stand neu. */
  private zeichneDetails(feldStehen: boolean): void {
    const z = this.zustand;
    const a = z.aktiv;
    const fuer = `${a?.knoten.key ?? ''}|${z.nurLesen}|${this._kontext?.sprache}|${this._kontext?.blockId}`;
    const box = this.teile.details.firstElementChild;
    if (feldStehen && this.feld && fuer === this.detailsFuer && box) {
      aktualisiereDetails(box, z, (t) => this.kennung(t));
      return;
    }
    this.detailsFuer = fuer;
    z.kwText = null;                                       // der Rohtext gälte dem alten Stand
    this.teile.details.replaceChildren(...details(z, (t) => this.kennung(t)));
  }

  /** Gibt es die große Bearbeitungsansicht? Ältere Hosts kennen die Frage nicht (dann: nein). */
  private grossMoeglich(): boolean {
    return this.host?.grosseAnsichtMoeglich?.() === true;
  }

  private uhrAus(): void {
    if (this.vormerkUhr !== null) clearTimeout(this.vormerkUhr);
    this.vormerkUhr = null;
  }

  private merkeVorSpaeter(): void {
    this.uhrAus();
    this.vormerkUhr = setTimeout(() => this.merkeVor(), VORMERKEN_MS);
  }

  /** Eine ausstehende Vormerkung jetzt abgeben (Verlassen des Felds). */
  private merkeVorJetzt(): void {
    if (this.vormerkUhr !== null) this.merkeVor();
  }

  private merkeVor(): void {
    this.uhrAus();
    if (!this.isConnected || !this.host) return;
    const z = this.zustand;
    const daten = z.nurLesen ? null : z.antwortDaten(false);
    // TV-8 (Review 2, MINOR 5): über dem Deckel ein sichtbarer Grund, und der Stand geht nirgends mit
    const zuGross = !!daten && jsonBytes(daten) > STRUKTUR_HOECHSTENS_BYTES;
    if (zuGross !== z.zuGross) {
      z.zuGross = zuGross;
      this.teile.ende.replaceChildren(...abschluss(z, this._beschaeftigt, (t) => this.kennung(t), this.grossMoeglich()));
      if (zuGross) this.ansage.sagen(z.texte.zuGross);
    }
    // … er zählt nur als Änderung, damit eine laufende Übernahme der Redaktion ihn nicht überschreibt
    if (zuGross) this.host.vormerken(null, daten);
    else this.host.vormerken(daten);
  }

  /** EF-10: den gewählten Knoten und seine Stelle merken; `true`, wenn es eine andere ist als zuletzt. */
  private merkeStelle(): boolean {
    const a = this.zustand.aktiv;
    const stelle = a ? `${a.knoten.key}|${a.pfad}` : '';
    const neu = stelle !== this.gerolltZu;
    this.gerolltZu = stelle;
    return neu;
  }

  private eintragVon(id?: string): HTMLElement | null {
    return id ? this.wurzel.getElementById(this.kennung(`k-${id}`)) : null;
  }

  private fokussiere(fokus: Fokus): void {
    if (fokus === 'baum') {
      const eintrag = this.eintragVon(this.zustand.aktiv?.knoten.key);
      if (eintrag) fokussiereEintrag(eintrag);
    } else if (fokus === 'titel') {
      // Gestaltung 2026-12-17: „Knoten bearbeiten“ ist zugeklappt — zum Umbenennen und nach dem Hinzufügen auf
      const bearbeiten = this.teile.details.firstElementChild as HTMLDetailsElement | null;
      if (bearbeiten && !bearbeiten.open) {
        bearbeiten.open = true;
        this.zustand.bearbeitenOffen = true;
      }
      const feld = this.wurzel.getElementById(this.kennung('titel')) as HTMLInputElement | null;
      feld?.focus();
      feld?.select();
    } else if (fokus === 'erster') {
      this.wurzel.getElementById(this.kennung('erster'))?.focus();
    }
  }

  private fokusInBaum(): boolean {
    const f = this.wurzel.activeElement;
    return !!f && this.baum.wurzel.contains(f);
  }

  // ── Ereignisse ────────────────────────────────────────────────────────────

  private klick(e: Event): void {
    const ziel = e.target as HTMLElement;
    const knopf = ziel.closest<HTMLElement>('[data-tat]');
    const tat = knopf?.dataset['tat'];
    if (tat === 'wie-oben') return this.wieOben(knopf?.dataset['wieoben'] as VokabularFeld);
    if (tat) {
      this.tat(tat);
      return;
    }
    const li = ziel.closest<HTMLElement>('[role="treeitem"]');
    const id = li?.dataset['id'];
    if (!id) return;
    const eintrag = this.zustand.sichtbar.find((s) => s.knoten.key === id);
    this.zustand.aktivieren(id);
    if (eintrag?.aufklappbar) this.zustand.setzeOffen([id], !this.zustand.istOffen(eintrag));
    this.gerolltZu = '';                                   // ein angeschnittener Eintrag rückt ganz ins Bild
    this.zeichne();
  }

  private tat(tat: string): void {
    const z = this.zustand;
    switch (tat) {
      case 'alles':
        z.allesUmschalten();
        this.gerolltZu = '';                               // der gewählte Knoten bleibt im Bild
        return this.zeichne();
      case 'kind': return this.zeichne(z.hinzufuegen('kind'));
      case 'danach': case 'erster': return this.zeichne(z.hinzufuegen('danach'));
      case 'hoch': case 'runter': case 'ein': case 'aus': return this.zeichne(z.bewegen(tat, true));
      case 'loeschen': return this.zeichne(z.loeschen(true));
      case 'rueckgaengig': return this.zeichne(z.rueckgaengig(this.fokusInBaum()));
      case 'fertig':
        z.bearbeitenOffen = false;
        return this.zeichne('baum');
      case 'uebernehmen': return this.uebernehmen();
      case 'gross':
        this.merkeVorJetzt();
        if (z.zuGross) return this.ansage.sagen(z.texte.zuGross);
        if (!z.nurLesen && this.grossMoeglich()) this.host.grosseAnsicht(z.antwortDaten(false));
        return;
      case 'json': case 'md': return this.herunterladen(tat);
    }
  }

  private uebernehmen(): void {
    const z = this.zustand;
    // Live am Host wie zuvor — der Spiegel `beschaeftigt` kommt erst mit dem Effekt des Platzhalters.
    this.merkeVorJetzt();                                  // kein Tastendruck geht verloren, auch abgelehnt
    if (this._beschaeftigt || this.host.beschaeftigt() || z.nurLesen) return;
    // RE-13a: ein Punkt ohne Titel sperrt — der Grund steht am Knopf und wird angesagt
    const leer = z.leereTitel.length;
    if (leer) {
      this.ansage.sagen(z.texte.gesperrt(leer));
      return;
    }
    if (z.zuGross) return this.ansage.sagen(z.texte.zuGross);
    // Review U2, Befund 4 (wie `ui-entscheidung`): der Knopf verschwindet mit dem neuen Kontext,
    // die Statuszeile erscheint — und bekommt dann den Fokus.
    this.statusFokus = true;
    this.host.antworten(z.antwortDaten(true), z.texte.uebernommenText(z.wurzel.title, z.zahl));
  }

  private herunterladen(art: 'json' | 'md'): void {
    const daten = this.zustand.herunterladDaten();
    const t = this.zustand.texte;
    const z = this.zustand;
    const labels = (f: VokabularFeld): string => z.labels(f, rahmenWerte(z.wurzel, f)).join(', ');
    // MS-1: alle Werte — im Kopf der Rahmen je Feld, am Punkt seine eigenen
    const punkt = (k: EntwurfKnoten): string => VOKABULAR_FELDER.flatMap((f) => {
      const eigene = eigeneWerte(k, z.wurzel, f);
      return eigene.length ? [`${t.vokabular[f]}: ${z.labels(f, eigene).join(', ')}`] : [];
    }).join(' · ');
    this.host.herunterladen(dateiname(daten.metadata.title, art), art === 'json' ? 'application/json' : 'text/markdown;charset=utf-8',
      art === 'json' ? alsJson(daten)
        : alsMarkdown(daten, { fach: t.fach, stufe: t.stufe, rolle: t.vokabular.rolle, schlagworte: t.schlagworte },
          { fach: labels('fach'), stufe: labels('stufe'), rolle: labels('rolle') }, punkt));
  }

  private taste(e: KeyboardEvent): void {
    const ziel = e.target as HTMLElement;
    const feld = ziel.dataset['feld'];
    if (feld) {
      // Esc oder Enter (im Titel) führt zurück in den Baum. Die Taste endet hier — Esc schlösse
      // sonst das ganze Chat-Fenster (`widget.component.ts`, Review U2, Befund 2).
      // Eingabemethode offen (229 = Safari nach `compositionend`): die Taste gehört ihr
      if (e.isComposing || e.keyCode === 229) return e.stopPropagation();
      if (e.key === 'Escape' || (e.key === 'Enter' && feld === 'titel')) {
        e.preventDefault();
        e.stopPropagation();
        this.fokussiere('baum');
      }
      return;
    }
    // Review-Befund 7: Strg+Z auch mit dem Fokus in der Leiste (nach „Löschen“ steht er auf dem Knopf, die
    // Ansage nennt Strg+Z); der Fokus bleibt am Knopf
    if (ziel.closest(`.${P}__aktionen`) && !this.zustand.nurLesen && (e.ctrlKey || e.metaKey) && !e.shiftKey
      && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      e.stopPropagation();
      this.zeichne(this.zustand.rueckgaengig(false));
      return;
    }
    if (ziel.getAttribute('role') !== 'treeitem') return;
    if (!this.bearbeitungsTaste(e)) {
      if (e.altKey || e.ctrlKey || e.metaKey) return;      // Alt+← (Zurück) und Strg+Pos1 gehören dem Browser
      const z = this.zustand;
      const aktion = tastenAktion(e.key, z.sichtbar, z.aktiv?.pfad ?? '0', (x) => z.istOffen(x));
      if (!aktion) return;                                 // Tab und alles andere: Verhalten des Browsers
      switch (aktion.art) {
        case 'fokus': {
          const neu = z.sichtbar.find((s) => s.pfad === aktion.pfad);
          if (neu) z.aktivieren(neu.knoten.key);
          this.fokussiere('baum');                         // der Fokus-Handler setzt Markierung und Leiste
          break;
        }
        case 'aufklappen': z.setzeOffen([aktion.eintrag.knoten.key], true); this.zeichne(); break;
        case 'zuklappen': z.setzeOffen([aktion.eintrag.knoten.key], false); this.zeichne(); break;
        case 'umschalten': z.setzeOffen([aktion.eintrag.knoten.key], !z.istOffen(aktion.eintrag)); this.zeichne(); break;
        // Enter auf einem Blatt: umbenennen — die Standardaktion eines Entwurfs.
        case 'inhalte': if (!z.nurLesen) this.fokussiere('titel'); break;
        case 'nichts': break;
      }
    }
    e.preventDefault();
    e.stopPropagation();
  }

  /** Gestaltung 2026-12-17 (WCAG 1.4.13): Esc blendet die SICHTBAREN Hinweise der Symbolknöpfe aus (bei
   *  Hover oder Tastaturfokus, nicht `content: none`) — nur dann endet die Taste hier (Review-Befund 1/2); ein
   *  zweites Esc geht wie bisher an das Widget. Im Feld hat dessen Esc (zurück in den Baum) Vorrang. */
  private hinweisAusblenden(e: KeyboardEvent): void {
    if (e.key !== 'Escape') return;
    // Der Tastaturfokus zählt nur, wenn er es schon beim Fokussieren war (`data-tastatur`): Chrome setzt
    // :focus-visible bei JEDEM Tastendruck — auch bei diesem Esc auf einem per Maus fokussierten Knopf.
    const aktiv = this.wurzel.activeElement;
    const sichtbar = [...this.wurzel.querySelectorAll<HTMLElement>('[data-hinweis]:not([data-still])')].filter((k) => {
      if (!passt(k, ':hover') && !(k === aktiv && k.hasAttribute('data-tastatur'))) return false;
      const inhalt = getComputedStyle(k, '::after');
      return inhalt.visibility === 'visible' && !['', 'none', 'normal'].includes(inhalt.content);
    });
    if (!sichtbar.length) return;
    for (const k of sichtbar) k.setAttribute('data-still', '');
    if ((e.composedPath()[0] as HTMLElement | undefined)?.dataset?.['feld']) return;
    // nur Tasten aus dem Widget enden hier — Esc auf der Gastseite gehört ihr
    const wurzel = this.getRootNode();
    if (wurzel instanceof ShadowRoot && !e.composedPath().includes(wurzel)) return;
    e.preventDefault();
    e.stopPropagation();
  }

  private bearbeitungsTaste(e: KeyboardEvent): boolean {
    const z = this.zustand;
    if (z.nurLesen) return false;
    if (e.altKey && e.shiftKey && BEWEGUNG[e.key]) this.zeichne(z.bewegen(BEWEGUNG[e.key], false));
    else if (e.key === 'F2') this.fokussiere('titel');
    // Rücktaste wie Entf: Mac-Tastaturen haben kein Entf (Review U2, Befund 14).
    else if (e.key === 'Delete' || e.key === 'Backspace') this.zeichne(z.loeschen(false));
    else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') this.zeichne(z.rueckgaengig(this.fokusInBaum()));
    else return false;
    return true;
  }

  private eingabe(e: Event): void {
    const ziel = e.target as HTMLInputElement | HTMLTextAreaElement;
    const feld = ziel.dataset['feld'] as Feld | undefined;
    if (!feld) return;
    this.feld ??= feld;
    this.zustand.feldAendern(feld, ziel.value);
    this.zeichne(null, true, true);
  }

  /** TE-4, MS-1: ein Kästchen einer Mehrfachauswahl (Vorgabe des Kopfs oder Vokabular des aktiven
   *  Punkts) — sein Wert kommt zur Liste hinzu oder heraus. Ändert sich nichts (abgelehnt, oder „wie
   *  Vorgabe“ bleibt), zeigt das Kästchen wieder den Stand. */
  private auswahl(e: Event): void {
    const ziel = e.target as HTMLInputElement;
    const gruppe = ziel.type === 'checkbox' ? ziel.closest('fieldset') : null;
    const vorgabe = gruppe?.dataset['vorgabe'] as VokabularFeld | undefined;
    const feld = vorgabe ?? gruppe?.dataset['vokabular'] as VokabularFeld | undefined;
    if (!feld || !VOKABULAR_FELDER.includes(feld)) return;
    const z = this.zustand;
    const a = z.aktiv;
    const bisher = vorgabe ? rahmenWerte(z.wurzel, feld) : a ? wirksameWerte(a.knoten, z.wurzel, feld) : [];
    const neu = ziel.checked ? [...bisher, ziel.value] : bisher.filter((u) => u !== ziel.value);
    const vorher = [z.struktur, z.wurzel];
    if (vorgabe) z.vorgabeSetzen(feld, neu);
    else z.vokabularSetzen(feld, neu);
    if (z.struktur === vorher[0] && z.wurzel === vorher[1]) ziel.checked = !ziel.checked;
    this.zeichne();
  }

  /** MS-1: „Wie die Vorgaben“ — der Knopf verschwindet, der Fokus geht ins Feld. */
  private wieOben(feld: VokabularFeld): void {
    const a = this.zustand.aktiv;
    if (!a || !VOKABULAR_FELDER.includes(feld) || !eigeneWerte(a.knoten, this.zustand.wurzel, feld).length) return;
    this.zustand.vokabularSetzen(feld, []);
    this.zeichne();
    const gruppe = this.teile.details.querySelector(`fieldset[data-vokabular="${feld}"]`);
    (gruppe?.querySelector<HTMLElement>('input:checked') ?? gruppe?.querySelector<HTMLElement>('input'))?.focus();
  }

  private fokus(e: Event): void {
    const ziel = e.target as HTMLElement;
    // Review-Befund 1: zeigt der Knopf seinen Hinweis wegen des Tastaturfokus? (siehe `hinweisAusblenden`)
    if (ziel.dataset?.['hinweis'] !== undefined) ziel.toggleAttribute('data-tastatur', passt(ziel, ':focus-visible'));
    const feld = ziel.dataset?.['feld'] as Feld | undefined;
    if (feld) {
      this.feld = feld;
      this.zustand.feldBetreten(feld);
      return;
    }
    // Ein Eintrag bekommt den Fokus (Pfeiltaste, Tab, Mausdruck): nur die Markierung und die
    // Leiste — der Eintrag selbst bleibt, damit ein folgender Klick ihn trifft.
    const id = ziel.getAttribute?.('role') === 'treeitem' ? ziel.dataset['id'] : undefined;
    if (!id || this.zeichnet) return;
    this.zustand.aktivieren(id);
    this.merkeStelle();                                    // sonst rollte das nächste Tippen hierher zurück
    this.baum.markiere(this.zustand.aktiv?.knoten.key ?? null);
    this.teile.nach.replaceChildren(...nachDemBaum(this.zustand, (t) => this.kennung(t)));
    this.zeichneDetails(false);
  }

  private verlassen(e: Event): void {
    (e.target as HTMLElement).removeAttribute?.('data-still');
    const feld = (e.target as HTMLElement).dataset?.['feld'];
    if (!feld) return;
    this.merkeVorJetzt();
    const z = this.zustand;
    const warSchlagworte = z.kwText !== null;
    z.feldGeschlossen();
    this.feld = null;
    // Die Schlagworte zeigen wieder die bereinigte Liste (ohne leere und doppelte).
    if (warSchlagworte && feld === 'keywords') {
      (e.target as HTMLInputElement).value = z.aktiv ? schlagwortListe(z.aktiv.knoten).join(', ') : '';
    }
  }
}

/** Pflicht aus dem Element-Vertrag: ein zweites Laden des Bündels definiert nicht noch einmal. */
export function definiere(): void {
  if (!customElements.get(ELEMENT)) customElements.define(ELEMENT, UiStrukturentwurfElement);
}

definiere();
