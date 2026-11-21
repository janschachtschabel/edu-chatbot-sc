/**
 * Shell-Lifecycle (8-4S-e4) — die Lebenszyklus-Orchestrierung der Chat-Shell aus
 * ALT `ngOnInit`/`showGreeting`/`restart`/`resetSession`/`updateContext`/
 * `onSpaContextChange` (+ Resume-/Tour-Tick-/Kontext-Ping-Sequenzierung), hinter
 * einem `LifecycleContext` gebündelt, damit die Komponente nur dünne Angular-Hooks
 * + Public-API-Delegates hält. Nutzt die bereits gepinnten Bausteine
 * session-boot/history-restore + die Controller (tour/context-greeting). Bodies
 * verbatim aus ALT chat.component.ts (258-315, 322-344, 402-415, 717-766,
 * 1262-1270). KEINE Logik-Änderung.
 */
import { setzeAblaufSeiteMerker } from '../controllers/ablauf-seite-merker';
import { WloCard } from '../cards/card-types';
import { ContextGreetingController } from '../controllers/context-greeting.controller';
import { TourController } from '../controllers/tour.controller';
import { ChatMessage, DebugInfo, PaginationInfo, QueryMetaEntry, UiInfo, WebLink } from '../grouping/message-types';
import type { TranslateFn } from '../i18n/i18n';
import {
  OWL_HINT_KEY, deleteSessionCookie, generateSessionId, isValidSessionId, sitzungsWache,
  writeSessionEverywhere,
} from '../session/session-id';
import { fehlerKurz } from '../obs/fehler-kurz';
import { ChatApiClient } from '../stream/chat-api';
import { restoreHistory } from './history-restore';
import { bootSession } from './session-boot';
import { WelcomeMessage } from './welcome-message';

/**
 * Welche Backend-Seitenarten das Ping-Gate unten erreichen soll. Ein
 * Backend-Test liest DIESE Liste und vergleicht sie mit `_GREETABLE_KINDS` —
 * kommt dort eine Art dazu, ohne dass das Gate sie erreicht, meldet er sich.
 * Ohne den Abgleich passierte einfach still gar nichts.
 *
 * ACHTUNG, nicht offensichtlich: `home` und `external` setzt der Erkenner NIE
 * — die entscheidet das Backend am Hostnamen, und beim Erkenner heissen sie
 * `other`. Das Gate darf sie deshalb nicht abfragen, sondern muss den
 * unentschiedenen Fall durchlassen. `editorial` (EK2, Prüftisch) entscheidet
 * ebenfalls das Backend — beim Erkenner kommt die Seite als `content` an,
 * das Gate erreicht sie also über diesen Weg.
 */
export const PING_COVERS_BACKEND_KINDS = [
  'collection', 'content', 'topic', 'search', 'home', 'external', 'editorial',
] as const;

/**
 * Ist diese Seite einen Kontext-Ping wert? „Könnte begrüßbar sein", nicht „ist
 * begrüßbar" — die endgültige Entscheidung trifft das Backend.
 *
 * Ein Ping, den das Backend leer beantwortet, kostet einen Rundlauf; ein Ping,
 * der ausbleibt, kostet die Meldung ganz. Deshalb hier grosszügig, aber nicht
 * blind: ohne Suchbegriff bzw. ohne Hostnamen kann das Backend nichts sagen.
 */
export function shouldSendContextPing(pc: Record<string, any>): boolean {
  if (pc['collection_id'] || pc['node_id']) return true;
  const kind = pc['page_kind'];
  if (kind === 'collection' || kind === 'content' || kind === 'topic') return true;
  if (kind === 'search') return !!pc['search_query'];
  // Unentschieden: hier — und nur hier — entscheidet der Hostname zwischen
  // eigener Startseite und fremder Seite.
  if (!kind || kind === 'other') return !!pc['page_host'];
  return false;  // `subject` (Fachportal) bleibt bewusst stumm.
}

/** Live-Zustand/Aktionen der Shell, die der Lifecycle braucht (deferred Arrows +
 *  die Controller-Instanzen). Muster `ShellHost`/`SendMessageContext`. */
/** Paket RB-3 (Review, Befund 1): so lange warten Aufträge der Gastseite höchstens auf den Verlauf
 *  einer fortgesetzten Sitzung — der Abruf selbst hat keine Frist. */
export const VERLAUF_FRIST_MS = 15_000;

export interface LifecycleContext {
  api: () => ChatApiClient;
  // ── Widget-Inputs (live gelesen) ──
  apiUrl: () => string;
  pageContextInput: () => string | Record<string, any>;
  persistSession: () => boolean | string;
  sessionKey: () => string;
  sessionCookieDomain: () => string;
  sessionCookieMaxAge: () => number | string;
  greeting: () => string;
  startReplies: () => string[];
  /** `show-welcome` — soll es die statische Startnachricht überhaupt geben?
   *  `false` heißt: leerer Chat. Betrifft NUR sie; die Kontext-Begrüßung des
   *  Backends hat ihren eigenen Weg (Seitenkontext) und bleibt unberührt. */
  showWelcome: () => boolean;
  // ── Session-Zustand ──
  sessionId: () => string;
  setSessionId: (id: string) => void;
  resumedViaBsid: () => boolean;
  setResumedViaBsid: (v: boolean) => void;
  // ── Seitenkontext ──
  parsedPageContext: () => Record<string, any>;
  setParsedPageContext: (ctx: Record<string, any>) => void;
  /** Hat diese Unterhaltung schon eine NUTZER-Nachricht? Entscheidet, als
   *  welcher Fall ein nachgereichter Kontext-Ping firmiert (EK7): ohne
   *  Nutzer-Nachricht ist es der Erstlade-Fall (`context_open_initial`) —
   *  sonst wertete das Backend den Ping bei leerer History als verirrt und
   *  schwiege, obwohl der Gastgeber den Kontext absichtlich hereingereicht
   *  hat (Live-Befund Prüftisch 2026-08-21). */
  hasUserMessages: () => boolean;
  // ── Sprach-Capability ──
  setSpeechEnabled: (v: boolean) => void;
  // ── Message-API ──
  setMessages: (msgs: ChatMessage[]) => void;
  updateMessages: (updater: (msgs: ChatMessage[]) => ChatMessage[]) => void;
  addUserMessage: (content: string, fromHost?: boolean) => void;
  addBotMessage: (
    content: string, isLoading?: boolean, cards?: WloCard[], quickReplies?: string[],
    ui?: UiInfo, pagination?: PaginationInfo | null,
    queryMetas?: QueryMetaEntry[], webLinks?: WebLink[],
  ) => string;
  setLatestDebug: (d: DebugInfo | null, ui?: UiInfo | null) => void;
  /** Globales `isLoading` der Shell. Ein Neustart gibt es frei, auch wenn
   *  noch ein Zug läuft: der verwirft sein Ergebnis selbst (`send-message.ts`). */
  isLoading: () => boolean;
  /** Immer ein Zug der Person (zweites F0/A-Review, Befund 3): was der Lebenszyklus lädt — der
   *  Verlauf eines Gesprächswechsels —, hat sie noch nicht gesehen; Chips sind so lange gesperrt. */
  setLoading: (v: boolean) => void;
  /** Paket RB-3: `false`, solange der Verlauf einer fortgesetzten Sitzung lädt — Aufträge der
   *  Gastseite warten so lange (ihre Blase gehört hinter das alte Gespräch). Eigenes Signal statt
   *  `isLoading`: das sperrte Eingabe und Knöpfe mit. */
  setVerlaufBereit?: (v: boolean) => void;
  /** Wartet ein Auftrag der Gastseite? Dann entfällt nach dem Verlauf der Kontext-Gruß. */
  gastAuftragWartet?: () => boolean;
  // ── Controller + Scroll ──
  tour: TourController;
  contextGreeting: ContextGreetingController;
  /** AS-7b (Plan 2026-11-09 §5m, F-4): wartet eine Führung auf die Ankunft, ihr Seiten-Ping —
   *  `true`, wenn eine Antwort erschien (dann ist sie der Gruß). Ohne Führung `false`. */
  seitenPing?: (neueSeite?: boolean) => Promise<boolean>;
  /** AS-7b: wartet gerade eine Führung auf die Ankunft? (ohne Netz) */
  seitenPingWartet?: () => boolean;
  /** WF-5 (Review M1): der Verlauf ist da (auch leer) — die Shell prüft, ob noch ein Lauf auf eine
   *  Seite wartet, und nimmt sonst den Merker (`controllers/ablauf-seite-merker`). */
  verlaufGeklaert?: () => void;
  /** AS-7b (F-7): Start-Chips passender Führungen für die Begrüßung. */
  fuehrungsChips?: () => string[];
  scrollToLatest: () => void;
  /** Übersetzer für die Rückfall-Begrüßungen (C1-b4). Sie greifen nur, wenn
   *  Host bzw. Studio-Config nichts liefern — der redaktionelle Regelfall
   *  bleibt deutsch (Zweisprachigkeit der Config ist bewusst vertagt). */
  t: TranslateFn;
}

export class ShellLifecycle {
  private readonly _willkommen: WelcomeMessage;

  constructor(private readonly ctx: LifecycleContext) {
    this._willkommen = new WelcomeMessage(ctx);
  }

  /** `ngOnInit`: Base-URL, Speech-Probe, pageContext-Parse, 3-Stufen-Session-
   *  Kaskade, dann Resume (History + afterResume) oder frische Begrüßung + Tour-
   *  Tick. Verbatim aus ALT 258-315. */
  init(): void {
    const apiUrl = this.ctx.apiUrl();
    if (apiUrl) this.ctx.api().setBaseUrl(apiUrl);

    // Speech-Capability optimistisch: fire-and-forget, UI startet mit Buttons.
    this.ctx.api().getSpeechEnabled()
      .then((ok) => { this.ctx.setSpeechEnabled(ok); })
      .catch(() => { /* optimistisch sichtbar lassen */ });

    const pc = this.ctx.pageContextInput();
    if (typeof pc === 'string' && pc.trim()) {
      try { this.ctx.setParsedPageContext(JSON.parse(pc)); }
      catch { this.ctx.setParsedPageContext({ raw: pc }); }
    } else if (typeof pc === 'object' && pc) {
      this.ctx.setParsedPageContext(pc as Record<string, any>);
    }

    const boot = bootSession({
      persist: this._persist(),
      sessionKey: this.ctx.sessionKey(),
      cookieDomain: this.ctx.sessionCookieDomain(),
      cookieMaxAge: this.ctx.sessionCookieMaxAge(),
    });
    this.ctx.setSessionId(boot.sessionId);
    if (boot.viaBsid) this.ctx.setResumedViaBsid(true);

    if (boot.resumed) {
      // Fortgeführte Session: History laden, dann Tour prüfen/fortsetzen.
      // Paket 19 (M-14): die Wache VOR dem Laden — kam der Verlauf erst nach
      // einem Neustart an, gehören weder er noch Tour-Tick und Kontext-Ping
      // in das frische Gespräch.
      const veraltet = sitzungsWache(() => this.ctx.sessionId());
      // Paket RB-3: Aufträge der Gastseite warten auf den Verlauf — nie für immer: nach der Frist,
      // einem Fehler oder einem Neustart gehen sie ohne ihn (Review RB-3, Befund 1).
      this.ctx.setVerlaufBereit?.(false);
      const frist = setTimeout(() => this.ctx.setVerlaufBereit?.(true), VERLAUF_FRIST_MS);
      void this._restoreHistory().then((fertig) => {
        clearTimeout(frist);
        // Review RB-3, Befund 2 (Entscheid): wartet ein Auftrag der Gastseite, entfällt der
        // Kontext-Gruß — der Auftrag ist der Zweck der Seite, ein Gruß davor wäre Rauschen.
        // Vorher entschied das der Zeitplaner (der Gruß fiel am `isLoading`-Tor still weg).
        const auftragWartet = this.ctx.gastAuftragWartet?.() === true;
        this.ctx.setVerlaufBereit?.(true);
        if (fertig && !veraltet()) {
          this.ctx.verlaufGeklaert?.();   // WF-5: vor dem Seiten-Ping, der den Stand braucht
          return this._afterResume(auftragWartet);
        }
        return undefined;
      }, (err: unknown) => {
        clearTimeout(frist);
        this.ctx.setVerlaufBereit?.(true);
        console.warn('boerdi: Verlauf nicht wiederhergestellt —', fehlerKurz(err));
      });
    } else {
      // WF-5 (Review M1): ein neues Gespräch — kein Lauf wartet, der Merker fällt sofort (sonst
      // öffnete sich das Widget bei persist-session=false auf jeder Seite)
      setzeAblaufSeiteMerker(false);
      void this._greetOnFirstLoad();
      this._maybeStartTourTick();
    }
  }

  /** Feste Startnachricht samt Einstiegs-Chips — `welcome-message.ts`. */
  showGreeting(): void {
    this._willkommen.show();
  }

  /** Sprachwechsel vor der ersten Frage: Startnachricht in der neuen Sprache. */
  relocalizeWelcome(): void {
    this._willkommen.relocalize();
  }

  /** Sprachwechsel (Paket 7, T2): den Seitengruß in der neuen Sprache neu
   *  anfragen. Das Backend merkt sich je Seite die zuletzt begrüßte Sprache —
   *  in der neuen ist die Seite für es neu. Dieselben Tore wie nach einer
   *  SPA-Navigation: Ping-Gate zurück, keine Tour, adressierbare Seite. */
  regreetForLocale(): void {
    // Review C-5: während eines Zuges fiele der Ping am `isLoading`-Tor still
    // weg — er wird zurückgestellt und nach dem Laden nachgeholt.
    this._neugrussOffen = this.ctx.isLoading();
    if (this._neugrussOffen) return;
    this.ctx.contextGreeting.resetForNewPage();
    if (this.ctx.tour.isTourFlagSet()) return;
    this._maybeSendContextPing();
  }

  /** Das Laden ist zu Ende (Shell-Effect auf `isLoading`). */
  loadingEnded(): void {
    if (this._seitenPingOffen) void this._seitenPing(this._seitenPingNeueSeite);   // AS-7b, Befund 4
    if (this._neugrussOffen) this.regreetForLocale();
  }

  private _neugrussOffen = false;
  /** AS-7b (Review Befund 4): der Seiten-Ping traf auf einen laufenden Zug — nach dem Laden nach. */
  private _seitenPingOffen = false;
  /** Review PR #51 (Widget, Befund 3): ob der vorgemerkte Ping eine neue Seite meldet. */
  private _seitenPingNeueSeite = false;

  /** AS-7b: der Seiten-Ping einer wartenden Führung — während eines Zugs vorgemerkt. */
  private async _seitenPing(neueSeite = false): Promise<boolean> {
    if (!this.ctx.seitenPing) return false;
    if (this.ctx.isLoading()) {
      this._seitenPingOffen = true;
      this._seitenPingNeueSeite ||= neueSeite;
      return false;
    }
    this._seitenPingOffen = false;
    this._seitenPingNeueSeite = false;
    try { return (await this.ctx.seitenPing(neueSeite)) === true; } catch { return false; }
  }

  /** Frische Session + Begrüßung (Header-Restart). Verbatim aus ALT 1262-1270,
   *  dazu die Freigabe des Ladens (Befundliste §1.4): ein laufender Zug gehört
   *  der alten Sitzung und verwirft sein Ergebnis (`send-message.ts`). */
  restart(): void {
    this._neugrussOffen = false;  // die neue Sitzung begrüßt sich selbst
    setzeAblaufSeiteMerker(false);  // WF-5: kein Lauf der alten Sitzung wartet mehr
    this.ctx.setVerlaufBereit?.(true);  // ein alter Verlauf zählt nicht mehr (Review RB-3, Befund 1)
    const id = generateSessionId();
    this.ctx.setSessionId(id);
    // Paket 19 (H-4): abgelegt wird nur, wo `persist-session` es erlaubt —
    // sonst las die nächste Person am geteilten Rechner die Kennung aus.
    if (this._persist()) writeSessionEverywhere(id, this._cookieCfg());
    this.ctx.setMessages([]);
    this.ctx.setLatestDebug(null);
    this.ctx.setLoading(false);
    this.showGreeting();
  }

  /** Paket K2a: auf ein anderes Gespräch derselben Person wechseln („Gespräch fortsetzen“) — wie
   *  `restart()`, aber mit dessen Kennung und seinem Verlauf statt einer Begrüßung. Die Kennung
   *  kommt nur aus der geprüften Antwort für die angemeldete Person (`shell/fortsetzen.ts`).
   *  `false`, wenn die Kennung unbrauchbar ist oder der Verlauf nach einem weiteren Wechsel kam. */
  async wechseln(id: string): Promise<boolean> {
    if (!isValidSessionId(id)) return false;
    this._neugrussOffen = false;
    this.ctx.setVerlaufBereit?.(true);  // hier wartet `isLoading` (Review RB-3, Befund 1)
    this.ctx.setSessionId(id);
    if (this._persist()) writeSessionEverywhere(id, this._cookieCfg());
    this.ctx.setMessages([]);
    this.ctx.setLatestDebug(null);
    // Review K2a, Befund 4: bis der Verlauf da ist, nimmt die Eingabe nichts an — und kein Chip
    // (zweites F0/A-Review, Befund 3): der Verlauf, der kommt, ist ungesehen.
    this.ctx.setLoading(true);
    try {
      const fertig = await this._restoreHistory();
      if (fertig && this.ctx.sessionId() === id) this.ctx.verlaufGeklaert?.();   // WF-5
      return fertig;
    } finally {
      this.ctx.setLoading(false);
    }
  }

  /** Public API: Session leeren und frisch starten. Verbatim aus ALT 402-410,
   *  dazu die Freigabe des Ladens wie in `restart()` (Befundliste §1.4). */
  resetSession(): void {
    try { localStorage.removeItem(this.ctx.sessionKey()); } catch { /* ignore */ }
    // Paket 19 (H-4): auch der Eulen-Merker — er stand früher mit voller ID dort.
    try { localStorage.removeItem(OWL_HINT_KEY); } catch { /* ignore */ }
    deleteSessionCookie(this.ctx.sessionKey(), this.ctx.sessionCookieDomain());
    setzeAblaufSeiteMerker(false);  // WF-5
    this._neugrussOffen = false;
    this.ctx.setVerlaufBereit?.(true);  // Review RB-3, Befund 1
    const id = generateSessionId();
    this.ctx.setSessionId(id);
    if (this._persist()) writeSessionEverywhere(id, this._cookieCfg());
    this.ctx.setMessages([]);
    this.ctx.setLatestDebug(null);
    this.ctx.setLoading(false);
    // Eigener Text (`greeting.reset`), deshalb ein eigenes Tor — geleert wird
    // trotzdem, nur die Nachricht bleibt aus.
    if (!this.ctx.showWelcome()) return;
    this.ctx.addBotMessage(this.ctx.greeting() || this.ctx.t('greeting.reset'));
  }

  /** Public API: Seitenkontext zur Laufzeit ergänzen (SPA ohne Reload).
   *  Verbatim aus ALT 413-415. */
  updateContext(c: Record<string, any>): void {
    this.ctx.setParsedPageContext({ ...this.ctx.parsedPageContext(), ...c });
  }

  /** SPA-Navigation: Seitenkontext ERSETZEN (nicht mergen — stale IDs raus),
   *  Ping-Gate zurücksetzen, adressierbare Seite → Kontext-Begrüßung anbieten.
   *  Verbatim aus ALT 746-753. */
  onSpaContextChange(newContext: Record<string, any>): void {
    this.ctx.setParsedPageContext({ ...newContext });
    this.ctx.contextGreeting.resetForNewPage();
    // AS-7b (Review Befund 4): wartet eine Führung, gehört die neue Seite ihr — Ping statt Gruß
    if (this.ctx.seitenPingWartet?.()) {
      void this._seitenPing(true);
      return;
    }
    // Während einer laufenden Tour gehört jede Station der Tour: der Kontext
    // bleibt aktuell (Ankunftserkennung), nur die Begrüßung schweigt (X1).
    if (this.ctx.tour.isTourFlagSet()) return;
    this._maybeSendContextPing();
  }

  /** History-Restore mit einem aus dem Lifecycle-Kontext gebauten Sub-Kontext.
   *  `false` = nach einem Neustart verworfen (`sitzungsWache` im Restore). */
  private _restoreHistory(): Promise<boolean> {
    return restoreHistory({
      loadHistory: (sid, limit) => this.ctx.api().loadHistory(sid, limit),
      sessionId: () => this.ctx.sessionId(),
      showGreeting: () => this.showGreeting(),
      updateMessages: (u) => this.ctx.updateMessages(u),
      addUserMessage: (...args) => this.ctx.addUserMessage(...args),
      addBotMessage: (...args) => this.ctx.addBotMessage(...args),
      scrollToLatest: () => this.ctx.scrollToLatest(),
    });
  }

  /** Resumed-Pfad: erst Tour prüfen/fortsetzen (Flag ODER ?bsid=-Handoff),
   *  DANACH — nur wenn keine Tour aktiv — die Kontext-Begrüßung. Sequenziert
   *  (await), damit die Pings nicht über `isLoading` kollidieren. Verbatim 733-739. */
  private async _afterResume(ohneGruss = false): Promise<void> {
    // AS-7b: zuerst die Führung — ihre Antwort auf die Ankunft ist der Gruß dieser Seite
    const gefuehrt = await this._seitenPing();
    // Besitz VOR dem Tick entscheiden: der Abschluss-Tick löscht das Tour-Flag,
    // und eine Kontext-Begrüßung direkt hinter „Fast geschafft" wäre der
    // falsche Abgang (X1, live auf wp-test 2026-08-20).
    const tourOwnsThisLoad = this.ctx.tour.isTourFlagSet() || this.ctx.resumedViaBsid();
    // Paket 19 (M-14): Tick und Ping prüfen ihre Sitzung selbst
    // (`sitzungsWache` in den Controllern); der Aufrufer ruft hier nur noch für
    // die Sitzung, deren Verlauf gerade eingespielt wurde.
    if (tourOwnsThisLoad) {
      try { await this.ctx.tour.sendTourTick(); } catch { /* Tick-Fehler still */ }
      return;
    }
    // Browser-Abnahme AS-7, L-3: wartet die Führung noch auf ihre Seite, gehört die Seite
    // ihr — ein Kontext-Gruß daneben würde die Person vom Weg wegführen.
    if (!ohneGruss && !gefuehrt && !this.ctx.seitenPingWartet?.()) this._maybeSendContextPing();
  }

  /** Nach (Re)Start: läuft eine Tour (Flag) ODER kam die Session per ?bsid=,
   *  EINEN Tick feuern, sobald der initiale Render durch ist. Verbatim 717-726. */
  private _maybeStartTourTick(): void {
    if (this.ctx.tour.isTourFlagSet() || this.ctx.resumedViaBsid()) {
      setTimeout(() => this.ctx.tour.sendTourTick(), 0);
    }
  }

  /** Session-gated Kontext-Ping, wenn die Seite einen wert ist. Kein Auto-Open.
   *
   *  Das Event richtet sich nach der UNTERHALTUNG, nicht nach dem Ladezeitpunkt:
   *  ohne Nutzer-Nachricht ist jeder Kontext-Ping der Erstlade-Fall — auch wenn
   *  der Gastgeber den Kontext erst nach dem Mount per `replaceContext`
   *  hereinreicht (Prüftisch-Seitenleiste). Als `context_open` gesendet, fiele
   *  er dort in das Streu-Ping-Gate des Backends (leere History → Stille). */
  private _maybeSendContextPing(): void {
    if (!shouldSendContextPing(this.ctx.parsedPageContext() || {})) return;
    const event = this.ctx.hasUserMessages() ? 'context_open' : 'context_open_initial';
    setTimeout(() => this.ctx.contextGreeting.sendContextPing(event), 0);
  }

  /** Erstaufruf: die Begrüßung zurückstellen, bis der Kontext-Ping geantwortet
   *  hat. Hat er Inhalt, IST er die Begrüßung; sonst kommt die normale. So
   *  sieht die Person in JEDEM Fall genau eine Nachricht — auch wenn der Ping
   *  leer bleibt oder scheitert (Ansatz C aus dem Plan; A hätte bei Ping-
   *  Ausfall gar keine Begrüßung ergeben, B ein sichtbares Flackern).
   *
   *  Während der Ping läuft, ist der Verlauf leer — das Eingabefeld steht
   *  derweil auf `chat.input.thinking` und ist gesperrt (`isLoading`), die
   *  Wartezeit ist also sichtbar und nicht als Fehler lesbar. */
  private async _greetOnFirstLoad(): Promise<void> {
    // Läuft eine Tour, gehört ihr die erste Nachricht; der Kontext-Ping würde
    // über `isLoading` mit dem Tour-Tick kollidieren (dieselbe Sequenzierung
    // wie im Resume-Pfad).
    const tourOwnsTheOpener = this.ctx.tour.isTourFlagSet() || this.ctx.resumedViaBsid();
    if (tourOwnsTheOpener || !shouldSendContextPing(this.ctx.parsedPageContext() || {})) {
      this.showGreeting();
      return;
    }
    // Paket 19 (N-32): ein Neustart während des Pings begrüßt die neue Sitzung
    // selbst — eine zweite Begrüßung hinterher wäre doppelt.
    const veraltet = sitzungsWache(() => this.ctx.sessionId());
    let rendered = false;
    try {
      rendered = await this.ctx.contextGreeting.sendContextPing('context_open_initial');
    } catch {
      // Ping-Fehler still schlucken — aber NIE ohne Begrüßung dastehen.
    }
    if (veraltet()) return;
    if (!rendered) this.showGreeting();
  }

  /** `persist-session` als Wahrheitswert (Attribut kommt als Text oder bool). */
  private _persist(): boolean {
    const p = this.ctx.persistSession();
    return p === true || p === 'true';
  }

  private _cookieCfg() {
    return {
      sessionKey: this.ctx.sessionKey(),
      cookieDomain: this.ctx.sessionCookieDomain(),
      cookieMaxAge: this.ctx.sessionCookieMaxAge(),
    };
  }
}
