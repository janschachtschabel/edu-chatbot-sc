/**
 * Seiten-Ping einer Führung (Paket AS-7b, Plan 2026-11-09 §5m, F-4).
 *
 * Wartet ein Ablauf-Schritt `seite` auf die Ankunft (`ui.ablauf.status === 'wartet_seite'`), schickt
 * die Shell nach einem Seitenaufruf diesen unsichtbaren Zug (`page_event: 'ablauf_seite'`). Das
 * Backend beantwortet ihn im frühen Knoten `ablauf_seite`: passt die Seite, geht der Lauf weiter und
 * die Antwort erscheint; sonst ist sie leer. Wie der Kontext-Ping: keine Nutzer- oder Lade-Blase,
 * höchstens einmal je Seitenaufruf, Fehler still.
 *
 * Anders als der Gruß des Kontext-Pings kann seine Antwort etwas Neues öffnen: die Ankunft führt den
 * Ablauf weiter, bis zu einer Schreib-Vorschau mit offener Freigabe oder einer neuen Frage. Deshalb
 * lädt er wie ein Zug der Person (Regel B der Chip-Warteschlange, Plan 2026-11-20 „Drittes
 * Review“): die Chips sind so lange gesperrt, kein Klick wartet auf sein Ende.
 */
import { fehlerKurz } from '../obs/fehler-kurz';
import { sitzungsWache } from '../session/session-id';
import type { AblaufStand } from '../grouping/message-types';
import { wartendeFuehrung } from './ablauf-seite-merker';
import type { ContextGreetingContext } from './context-greeting.controller';

/** Das `page_event` des Pings (Backend: `domain/hintergrund_zug.ABLAUF_SEITE`). */
export const SEITEN_PING = 'ablauf_seite';

/** Paket R2-c: pingt das Widget nach einem Seitenaufruf? Wenn eine Führung wartet — und wenn der
 *  Verlauf den Stand nicht bestimmen konnte (`ui.ablauf_unbestimmt`: die Anmeldung kam nicht
 *  rechtzeitig); ohne wartenden Lauf antwortet das Backend leer. */
export function seitenPingNoetig(stand: AblaufStand | null, unbestimmt: boolean): boolean {
  return wartendeFuehrung(stand) || (!stand && unbestimmt);
}

/** Review R2, Befund 1: die Marke `ablauf_unbestimmt` gilt für EINEN Ping — sonst pingte das Widget
 *  bei jeder SPA-Navigation und unterdrückte den Kontext-Gruß. Gebunden an die Kennung der Nachricht,
 *  die sie trägt: ein neuer Verlauf (neue Kennung) bringt eine neue Marke. */
export class UnbestimmtMarke {
  private _verbraucht: string | null = null;

  gilt(id: string | null): boolean {
    return id !== null && id !== this._verbraucht;
  }

  verbrauchen(id: string | null): void {
    if (id) this._verbraucht = id;
  }
}

/** Was der Ping von der Shell braucht: wie der Kontext-Ping — aber ohne dessen Angabe „Chip“
 *  am Laden (Regel B): der Typ lässt sie hier nicht zu. */
export type SeitenPingContext = Omit<ContextGreetingContext, 'setLoading'> & {
  setLoading: (v: boolean) => void;
};

export class SeitenPing {
  private _gesendet = false;

  constructor(private readonly ctx: SeitenPingContext) {}

  /** Eine neue Seite (SPA-Navigation, Review AS-7b Befund 4): der Ping darf wieder hinaus. */
  zuruecksetzen(): void {
    this._gesendet = false;
  }

  /** Schickt den Ping — `true`, wenn eine Antwort erschien. */
  async senden(): Promise<boolean> {
    if (this.ctx.isLoading() || this._gesendet) return false;
    this._gesendet = true;
    const veraltet = sitzungsWache(() => this.ctx.sessionId());
    this.ctx.setLoading(true);
    let gezeigt = false;
    try {
      const resp = await this.ctx.sendMessage('[ablauf-seite]', { page_event: SEITEN_PING });
      if (veraltet()) return false;
      if ((resp.content || '').trim()) {
        this.ctx.ungefragt();   // Regel C: niemand bat um diese Antwort — Schonfrist für die Chips
        const id = this.ctx.addBotMessage(
          resp.content, false, resp.cards, resp.quick_replies, resp.ui,
          resp.pagination, resp.query_metas, resp.web_links,
          resp.display_rules, resp.topic_page,
        );
        this.ctx.setScrollTarget(id);
        this.ctx.setLatestDebug(resp.debug, resp.ui);
        gezeigt = true;
      }
    } catch (err) {
      if (veraltet()) return false;
      console.debug('boerdi: Seiten-Ping gescheitert —', fehlerKurz(err));
    }
    this.ctx.setLoading(false);
    return gezeigt;
  }
}
