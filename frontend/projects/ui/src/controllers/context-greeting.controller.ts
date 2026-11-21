/**
 * Kontext-Begrüßungs-Ping (Seitenkontext-Feature) — Verbatim-Port aus ALT
 * `chat/context-greeting.controller.ts`. Gegenstück zu `TourController` für die
 * proaktive, backend-getriebene Begrüßung, wenn der Nutzer eine Session auf
 * einer erkannten WLO-Seite (Sammlung/Inhalt/Themenseite) fortsetzt. NEU:
 * Imports umgehängt (`WloCard` → `../cards`, Response-Modell →
 * `../grouping/message-types`); Bodies unverändert.
 *
 * Ablauf: beim Fortsetzen feuert die Shell EINEN unsichtbaren Ping
 * (`sendContextPing`) mit `env.page_event='context_open'` — ohne User-Bubble.
 * Das Backend entscheidet session-gated, ob es begrüßt; nur bei Inhalt wird
 * eine Bot-Bubble gerendert. Kein Auto-Open. Ping-Guard `_pinged` ist
 * Per-Page-Load-State; Live-Zustand kommt als `ContextGreetingContext`.
 */
import { WloCard } from '../cards/card-types';
import {
  ChatResponse,
  DebugInfo,
  PaginationInfo,
  QueryMetaEntry,
  TopicPageView,
  UiInfo,
  WebLink,
} from '../grouping/message-types';
import { fehlerKurz } from '../obs/fehler-kurz';
import { sitzungsWache } from '../session/session-id';

/** Live-Zustand/Seiteneffekte der Chat-Shell, die der Kontext-Ping braucht. */
export interface ContextGreetingContext {
  /** `ApiService.sendMessage` mit LIVE-`sessionId` der Shell. */
  sendMessage: (message: string, env: any) => Promise<ChatResponse>;
  /** `parsedPageContext` — Seiten-Kontext für den Ping. */
  pageContext: () => Record<string, any>;
  /** LIVE-Sitzungs-ID: ein Vorgang gehört der Sitzung, in der er begann
   *  (`sitzungsWache`, Paket 3 T6). */
  sessionId: () => string;
  /** Globales `isLoading`-Flag der Shell (Turn-Serialisierung). */
  isLoading: () => boolean;
  /** Das Laden setzen. `chip` (Regel A der Chip-Warteschlange, Plan 2026-11-20 „Drittes Review“):
   *  nur hinter DIESEM Ping darf ein Chip-Klick warten — beim Start gesagt. Am Ende heißt die
   *  Angabe: der Ping ist gelungen, der wartende Chip darf gehen; ohne sie (Fehler, Frist)
   *  verfällt er. Kein anderer Kontext kennt die Angabe. */
  setLoading: (v: boolean, chip?: boolean) => void;
  /** Regel C: gleich erscheint eine Antwort, um die niemand bat — die Shell sperrt die
   *  Standard-Chips eine Schonfrist lang (`CHIP_FRIST_MS`). */
  ungefragt: () => void;
  addBotMessage: (
    content: string, isLoading?: boolean, cards?: WloCard[],
    quickReplies?: string[], ui?: UiInfo,
    pagination?: PaginationInfo | null, queryMetas?: QueryMetaEntry[],
    webLinks?: WebLink[],
    displayRules?: Record<string, any>, topicPage?: TopicPageView | null,
  ) => string;
  removeMessage: (id: string) => void;
  setScrollTarget: (id: string) => void;
  /** Debug-Panel: Debug-Block (nur mit Freigabe, sonst `null`) und `ui` der Antwort. */
  setLatestDebug: (debug: DebugInfo | null | undefined, ui?: UiInfo) => void;
}

export class ContextGreetingController {
  /** Verhindert Doppel-Pings pro Page-Load. */
  private _pinged = false;

  constructor(private readonly ctx: ContextGreetingContext) {}

  /** Erlaubt einen erneuten Ping — z.B. nach SPA-Navigation auf eine neue
   *  Seite. Das Backend dedupliziert pro Seite, sodass eine bereits begrüßte
   *  Seite auch nach dem Reset leer bleibt. */
  resetForNewPage(): void {
    this._pinged = false;
  }

  /** Unsichtbarer Kontext-Ping: fragt eine proaktive Begrüßung an, OHNE eine
   *  User- ODER Loading-Bubble zu erzeugen. Das ist ein Hintergrund-Ping —
   *  ein Spinner wäre falsche UX, und ein Loading-Bubble würde bei bereits
   *  begrüßten Seiten (Backend liefert leer) kurz aufflackern. Die Begrüßung
   *  erscheint still nur dann, wenn die Antwort tatsächlich Inhalt hat.
   *  `isLoading` bleibt gesetzt (Turn-Serialisierung wie beim Tour-Tick).
   *
   *  Der einzige Zug, hinter dem ein Chip-Klick wartet (Regel A): der Server beantwortet ihn ohne
   *  LLM, er öffnet weder Freigabe noch Frage und führt keinen Ablauf weiter. Gesendet wird der
   *  wartende Chip nur, wenn der Ping gelungen ist.
   *
   *  `event` sagt dem Backend, WELCHER Fall vorliegt: beim Fortsetzen ist eine
   *  leere History das Zeichen für einen verirrten Ping, beim ersten Laden ist
   *  sie der Normalzustand. Nur der Fortsetzungs-Fall wird dort noch daran
   *  gemessen.
   *
   *  Rückgabe: ob eine Nachricht gerendert wurde. Der Erstaufruf-Pfad hängt
   *  seine Standard-Begrüßung daran auf — so sieht die Person in jedem Fall
   *  genau eine Nachricht. */
  async sendContextPing(
    event: 'context_open' | 'context_open_initial' = 'context_open',
  ): Promise<boolean> {
    if (this.ctx.isLoading() || this._pinged) return false;
    this._pinged = true;
    const veraltet = sitzungsWache(() => this.ctx.sessionId());
    this.ctx.setLoading(true, true);
    let rendered = false;
    let gelungen = false;
    try {
      const resp = await this.ctx.sendMessage('[context-open]', {
        page_event: event,
        page_context: this.ctx.pageContext(),
      });
      if (veraltet()) return false;
      const hasContent = !!(resp.content || '').trim()
        || !!(resp.quick_replies && resp.quick_replies.length);
      if (hasContent) {
        this.ctx.ungefragt();
        const id = this.ctx.addBotMessage(
          resp.content, false, resp.cards, resp.quick_replies, resp.ui,
          resp.pagination, resp.query_metas, resp.web_links,
          resp.display_rules, resp.topic_page,
        );
        this.ctx.setScrollTarget(id);
        this.ctx.setLatestDebug(resp.debug, resp.ui);
        rendered = true;
      }
      gelungen = true;
    } catch (err) {
      if (veraltet()) return false;
      // Ping-Fehler ohne Fehlerblase: beim Erstaufruf holt der Aufrufer daraufhin
      // die normale Begrüßung nach. Die Spur steht auf DEBUG (Paket 18E).
      console.debug('boerdi: Kontext-Ping gescheitert —', fehlerKurz(err));
    }
    this.ctx.setLoading(false, gelungen);
    return rendered;
  }
}
