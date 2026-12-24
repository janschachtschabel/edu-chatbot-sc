/**
 * `<boerdi-ui-strukturabgleich>` — der Strukturentwurf gegen eine Sammlung in edu-sharing (Paket U4), nachgeladen
 * als rahmenloses Custom Element (`laden: "bei_bedarf"`, Vertrag `_nachladen/element-vertrag.ts`).
 *
 * Nur Anzeige (seit Plan 2026-12-24, UE-C): Kopf und Zahlen, der Entwurf als Baum mit einer Zeile je Punkt
 * (`abgleich-baum.ts`), darunter zugeklappt Lücken, Sammlungen nur in edu-sharing und die Zählregeln
 * (`abgleich-abschnitte.ts`). Links laufen über `host.link` (nur geprüfte Ziele), Fremdtext steht immer als
 * `textContent`.
 */
import { svgSymbol } from '../_baum/pfeil';
import type { ElementHost, NachladeElement } from '../_nachladen/element-vertrag';
import type { ModulKontext } from '../_vertrag/ui-block';
import { genauer, hinweis, luecken, nurDort, zaehlung } from './abgleich-abschnitte';
import { AbgleichBaum, type BaumStand, neuerStand } from './abgleich-baum';
import { baumAus, istUngewiss, liste, text, type Wlo, zahl, type Zeile } from './abgleich-daten';
import { el, fremd, link, type Umfeld } from './abgleich-dom';
import { type Art, texte } from './abgleich-texte';
import { STIL } from './ui-strukturabgleich.stil.generated';

export const ELEMENT = 'boerdi-ui-strukturabgleich';

const ARTEN: readonly Art[] = ['vorhanden', 'aehnlich', 'neu'];
/** Zwei Pfeile gegeneinander: vergleichen. */
const VERGLEICH = {
  viewBox: '0 -960 960 960',
  d: 'M320-160 120-360l200-200 56 56-104 104h368v80H272l104 104-56 56Zm320-240-56-56 104-104H320v-80h368L584-744l56-56 200 200-200 200Z',
};

export class UiStrukturabgleichElement extends HTMLElement implements NachladeElement {
  private _daten: Record<string, unknown> = {};
  private _kontext: ModulKontext | null = null;
  private _beschaeftigt = false;
  /** Klappstand der Abschnitte und des Baums: bleibt beim Neuzeichnen; neue Daten beginnen den Baum von vorn. */
  private readonly abschnitte = new Map<string, boolean>();
  private stand: BaumStand | null = null;
  host!: ElementHost;
  private readonly inhalt = el('div', 'a');

  constructor() {
    super();
    this.attachShadow({ mode: 'open' }).append(el('style', '', STIL), this.inhalt);
  }

  set daten(d: Record<string, unknown>) {
    if (d === this._daten) return;
    this._daten = d ?? {};
    this.stand = null;
    this.zeichne();
  }
  get daten(): Record<string, unknown> { return this._daten; }
  // Gelesen werden nur Sprache und nurLesen — nur deren Änderung zeichnet neu.
  set kontext(k: ModulKontext) {
    if (this._kontext && this._kontext.sprache === k.sprache && this._kontext.nurLesen === k.nurLesen) return;
    this._kontext = k;
    this.zeichne();
  }
  get kontext(): ModulKontext { return this._kontext as ModulKontext; }
  // Nur Anzeige: nichts hängt am laufenden Zug.
  set beschaeftigt(b: boolean) { this._beschaeftigt = b; }
  get beschaeftigt(): boolean { return this._beschaeftigt; }

  private zeichne(): void {
    const t = texte(this._kontext?.sprache === 'en' ? 'en' : 'de');
    const u: Umfeld = { t, host: this.host };
    const d = this._daten;
    const sammlung = (d['sammlung'] ?? {}) as Partial<Wlo>;
    const zahlen = (d['zahlen'] ?? {}) as Record<string, unknown>;
    const zeilen = liste<Zeile>(d['zeilen']).filter((z) => ARTEN.includes(z?.art));
    const nur = liste<Wlo>(d['nur_in_wlo']);
    const nurGesamt = Math.max(zahl(zahlen['nur_in_wlo']), nur.length);
    const ab = zaehlung(d);
    const ungewiss = zeilen.filter(istUngewiss).length;
    const mitTreffern = !!ab && zahl(ab['gezaehlt']) > 0;
    const fokusImBaum = !!this.shadowRoot?.activeElement?.closest('[role="tree"]');

    const symbol = el('span', 'bb-icon', svgSymbol(VERGLEICH));
    symbol.setAttribute('aria-hidden', 'true');
    const entwurf = text(d['titel']);
    const teile: Node[] = [
      el('h3', 'a__kopf', symbol, el('span', 'a__marke', t.marke), ' ', entwurf ? fremd(entwurf) : t.ohneEntwurf),
      el('p', 'a__unter', `${t.mit} `, link(u, text(sammlung.titel) || t.ohneTitel, sammlung.url)),
      el('p', 'a__neben a__zahlen', t.zusammenfassung({
        vorhanden: zahl(zahlen['vorhanden']), aehnlich: zahl(zahlen['aehnlich']), neu: Math.max(0, zahl(zahlen['neu']) - ungewiss),
        ungewiss, nurInWlo: nurGesamt,
      })),
    ];

    let baum: AbgleichBaum | null = null;
    if (zeilen.length) {
      const wurzeln = baumAus(zeilen);
      this.stand ??= neuerStand(wurzeln);
      baum = new AbgleichBaum(wurzeln, this.stand, u, mitTreffern);
      if (mitTreffern) teile.push(el('p', 'a__neben', t.legende));
      if (baum.alles) teile.push(baum.alles);
      teile.push(baum.baum);
    } else {
      teile.push(hinweis(t.leer));
    }
    if (d['unvollstaendig'] === true) teile.push(hinweis(t.unvollstaendig));
    else if (d['gekuerzt'] === true) teile.push(hinweis(t.gekuerzt));
    if (ab) teile.push(luecken(u, ab, zeilen, this.abschnitte));
    teile.push(nurDort(u, nur, nurGesamt, this.abschnitte), genauer(u, ab, zeilen, this.abschnitte));
    this.inhalt.replaceChildren(...teile);
    if (fokusImBaum) baum?.fokussiere(true);
  }
}

/** Pflicht aus dem Element-Vertrag: ein zweites Laden des Bündels definiert nicht noch einmal. */
export function definiere(): void {
  if (!customElements.get(ELEMENT)) customElements.define(ELEMENT, UiStrukturabgleichElement);
}

definiere();
