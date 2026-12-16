/**
 * ChatApiClient (8-4S-d0) — der Request-/Transport-Layer der Chat-Shell, Port
 * des ALT-`ApiService` (services/api.service.ts:296-470,650-686). Der
 * Stream-Client (8-3) liefert nur die SSE-/POST-Primitive und überließ die
 * REQUEST-Formung (baseUrl, environment, body) bewusst dieser Ebene — hier
 * wird sie mit dem vollen `ChatResponse`-Typ zusammengeführt.
 *
 * RE-ARCHITEKTUR ggü. ALT: (1) `buildEnvironment` entfernt ALTs wortgleiches
 * Duplikat zwischen `sendMessage` und `sendMessageStream` (behavior-preserving
 * DRY). (2) Die reine URL-Logik von `extractPageContext` ist als
 * `_extractPageContextFromUrl(url)` herausgezogen (testbar ohne `window`, Muster
 * `page-context-detector._detectFromUrl`). Alle Bodies + Schwellen + Regexes
 * sind verbatim aus ALT. Kein Modul-Global-State — `baseUrl`/`guideMode`/
 * `guideHost`/`startTime` sind Instanzfelder; `fetchImpl` ist injizierbar.
 */
import type { AblageRolle, AblageSchritt } from '@boerdi/ui-module';

import { ChatResponse, QueryMetaEntry, UiInfo } from '../grouping/message-types';
import { jsonBytes, strukturFristMs } from '../host-events/json-groesse';
import { fehlerKurz } from '../obs/fehler-kurz';
import { bapiKeyHeaders } from '../session/bapi-key';
import { accessBlockHeaders, MCP_ACCESS_HEADER, readAccessBlock } from '../session/mcp-access';
import { ablageSenden } from './ablage-transport';
import { type DokumentBefund, dokumentHochladen } from './dokument-transport';
import { verlaufAbrufen } from './history-transport';
import {
  type EigenerVorgang, eigeneVorgaengeLesen, type OffenerVorgang, offeneVorgaengeLesen, type WiederkehrKennung,
  type WiederkehrVorgang, wiederkehrLesen,
} from './offene-vorgaenge';
import { ChatStreamEvent, postChat, streamChat } from './stream-client';

/** Antwort auf einen abfragenden UI-Block (Paket U1-d1, `ChatRequest.ui_antwort`). `message`
 *  trägt dazu die lesbare Fassung; das Backend prüft die Antwort gegen die offene Frage. */
export interface UiAntwortAnfrage {
  readonly block_id: string;
  readonly daten: Record<string, unknown>;
}

/** Request-`environment` (Kontext des Turns). Verbatim aus ALT api.service.ts. */
export interface Environment {
  page: string;
  page_context: Record<string, any>;
  device: string;
  locale: string;
  session_duration: number;
  referrer: string;
  /** Lotsen-Modus (immer aktiv; Backend-Echo für `guide_url`-Annotation). */
  guide_mode?: boolean;
  /** Host-Seite des Embeds (Allow-List-Check fürs Annotieren). */
  host?: string;
  /** Seitenkontext-Ping "context_open" (proaktive Kontext-Begrüßung). */
  page_event?: string;
  /** S1-Review (Plan 2026-11-20, Befund 5): ein Klick auf eine Schnellantwort hat den Zug gesendet.
   *  Solchen Text nimmt der Server nie als Zustimmung zu einer offenen Schreib-Vorschau. */
  eingabe?: 'chip';
  /** G1 — der unsichtbare Rahmen der Gastanwendung für DIESEN Zug; siehe
   *  {@link ChatApiClient.setHostInstruction}. */
  host_instruction?: string;
  /** N4: darf die Gesamtanleitung fuer diese Einbettung gelten? */
  master_skill?: boolean;
  /** O-C: gruppiert diese Anwendung die Treffer? Sonst verweist das Modell auf
   *  Boxen, die es hier nicht gibt. */
  inline_result_grouping?: boolean;
  /** O-A: `read-only` | `curate` | `full` — was der Gastgeber erlaubt. */
  tool_mode?: string;
  /** O-B: vom Gastgeber HART gesetzte Schnellantworten fuer DIESEN Zug. */
  forced_quick_replies?: string[];
  quick_replies_max?: number;
  /** JSON-Schema, in dem der Gastgeber sein Ergebnis erwartet (2026-08-14).
   *  Wirkt nur mit der Agent-Maschine; siehe {@link ChatApiClient.setResultSchema}. */
  result_schema?: Record<string, any>;
  /** Review U1-d1 (Plan §3.4): die UI-Module, die dieses Widget zeigen kann — siehe
   *  {@link ChatApiClient.setUiModule}. */
  ui_module?: string[];
}

/** Name eines UI-Moduls (`UI_MODUL_NAME` im Backend) und die Obergrenze der Meldung. */
const UI_MODUL_NAME = /^ui_[a-z0-9_]{2,40}$/;
const UI_MODULE_MAX = 50;

/** UA-freie Geräteklasse aus der Viewport-Breite. Verbatim ALT api.service.ts:650. */
export function detectDevice(): string {
  const w = window.innerWidth;
  if (w < 768) return 'mobile';
  if (w < 1024) return 'tablet';
  return 'desktop';
}

/** URL-abgeleiteter Teil des per-Request `page_context` (pure, testbar).
 *  Verbatim aus ALT `extractPageContext` (nur der `new URL`-Teil). */
export function _extractPageContextFromUrl(url: URL): Record<string, any> {
  // Widget-Flag: das Backend routet Karten-Antworten in die Canvas
  // (canvas_show_cards) statt in den Host-Pfad ``show_results``.
  const ctx: Record<string, any> = { widget: true };
  const params = url.searchParams;

  // Query-Params (höchste Priorität — explizit vom Host gesetzt).
  if (params.get('q')) ctx['search_query'] = params.get('q');
  if (params.get('node')) ctx['node_id'] = params.get('node');
  if (params.get('collection')) ctx['collection_id'] = params.get('collection');

  const path = url.pathname;

  // edu-sharing Render-Pattern: /edu-sharing/components/render/<uuid>.
  const renderMatch = path.match(/\/components\/render\/([a-f0-9-]{8,})/i);
  if (renderMatch && !ctx['node_id']) ctx['node_id'] = renderMatch[1];

  // WLO /sammlung/<id> und /material/<id>.
  const collMatch = path.match(/\/sammlung\/([^/?#]+)/);
  if (collMatch && !ctx['collection_id']) ctx['collection_id'] = collMatch[1];
  const matMatch = path.match(/\/material\/([^/?#]+)/);
  if (matMatch && !ctx['node_id']) ctx['node_id'] = matMatch[1];

  // WLO Themenseiten: /themenseite/<slug> bzw. /fachportal/<fach>[/<slug>].
  const themenMatch = path.match(/\/themenseite\/([^/?#]+)/);
  if (themenMatch) {
    ctx['topic_page_slug'] = themenMatch[1];
    ctx['page_type'] = 'themenseite';
  }
  const fachMatch = path.match(/\/fachportal\/([^/?#]+)(?:\/([^/?#]+))?/);
  if (fachMatch) {
    ctx['subject_slug'] = fachMatch[1];
    if (fachMatch[2]) ctx['topic_page_slug'] = fachMatch[2];
    ctx['page_type'] = ctx['page_type'] || 'fachportal';
  }

  return ctx;
}

/** Per-Request `page_context`: URL-Teil + Dokumenttitel. Verbatim ALT
 *  `extractPageContext`. */
export function extractPageContext(): Record<string, any> {
  const ctx = _extractPageContextFromUrl(new URL(window.location.href));
  if (typeof document !== 'undefined' && document.title) {
    ctx['document_title'] = document.title.slice(0, 200);
  }
  return ctx;
}

export interface ChatApiClientOptions {
  /** Injizierbar für Tests; sonst `globalThis.fetch` (via 8-3). */
  fetchImpl?: typeof fetch;
}

/** Persistierte History-Message (GET /sessions/:id/messages). Das Backend gibt
 *  `web_links`/`query_metas` in `ui` mit; {@link ChatApiClient.loadHistory}
 *  hebt sie auf die Top-Level, damit die Shell sie ohne zweites Mapping direkt an
 *  `addBotMessage` reichen kann. Shape nach ALT api.service.ts:556-573. */
export interface HistoryMessage {
  role: string;
  content: string;
  cards?: any[];
  /** Der öffentliche Teil des Zugs (Paket 18C/D); nur gesetzte Felder. */
  ui?: UiInfo;
  webLinks?: Array<{ title: string; url: string }>;
  queryMetas?: QueryMetaEntry[];
  [key: string]: any;
}

/** Frist für einen Zweig des Themenbaums: über `MCP_CALL_TIMEOUT_S` (60 s) des Backends. */
const ZWEIG_FRIST_MS = 75_000;
/** K1b: eine Standabfrage ist eine kurze b-api-Abfrage — länger wartet das Modul nicht. */
const AUFTRAG_FRIST_MS = 25_000;
const AUFTRAG_STAENDE: ReadonlySet<unknown> = new Set(['laeuft', 'fertig', 'fehler']);
/** Abmelden (RB-2): der Widerruf am MCP-Server ist eine kurze Anfrage — länger wartet niemand. */
const ABMELDEN_FRIST_MS = 15_000;

/**
 * Zustandsbehafteter Chat-Client: hält `baseUrl` (+ Runtime-Override) und den
 * Lotsen-Env-State, formt `environment`/`body` und ruft die 8-3-Transporte.
 */
export class ChatApiClient {
  private baseUrl = '/api';
  private readonly startTime = Date.now();
  private guideMode = false;
  private guideHost = '';
  private uiLocale = '';
  private engine = '';
  private resultSchema: Record<string, any> | null = null;
  /** G1 — einmaliger Rahmen der Gastanwendung; `takeHostInstruction` verbraucht ihn. */
  private hostInstruction: string | null = null;
  private masterSkill: boolean | null = null;
  private inlineResultGrouping: boolean | null = null;
  private toolMode = '';
  /** Paket AS-8b: Probe der Studio-Vorschau (Attribut `probe`) — das Backend nimmt sie nur mit
   *  Studio-Cookie an, sonst weist es den Zug ab (403). */
  private probe = false;
  /** Plan 2026-11-10, TB-E2: ein Gespräch der Studio-Vorschau — zählt nicht als Betrieb. */
  private vorschau = false;
  private forcedQuickReplies: string[] = [];
  private forcedQuickRepliesMax: number | null = null;
  private uiModule: string[] = [];
  private readonly fetchImpl?: typeof fetch;

  constructor(opts: ChatApiClientOptions = {}) {
    this.fetchImpl = opts.fetchImpl;
    // Host darf die Backend-URL zur Laufzeit via ``window.BOERDI_API_URL``
    // überschreiben (ein Bundle → Remote-Backend ohne Dev-Proxy). Verbatim ALT.
    try {
      const w: any = typeof window !== 'undefined' ? window : null;
      if (w && typeof w.BOERDI_API_URL === 'string' && w.BOERDI_API_URL.trim()) {
        this.setBaseUrl(w.BOERDI_API_URL.trim());
      }
    } catch { /* ignore */ }
  }

  /** Die aktuelle Backend-Basis (`…/api`); U3-0: daraus leitet der Lader die Adresse der
   *  nachgeladenen Modul-Bündel ab (`…/widget/module/`). */
  apiBasis(): string {
    return this.baseUrl;
  }

  /** Backend-Basis überschreiben (trailing slash weg, `/api` anhängen). */
  setBaseUrl(url: string): void {
    if (!url) return;
    let u = url.replace(/\/$/, '');
    if (!u.endsWith('/api')) u = u + '/api';
    this.baseUrl = u;
  }

  /** Lotsen-Env setzen (Widget beim Boot). Host lowercased/getrimmt. */
  /** Sprache der Oberfläche setzen (C1-f1). Die Shell ruft das beim Boot und
   *  bei jeder Umschaltung — deshalb ein Setter und kein Konstruktor-Argument.
   *
   *  Ohne das schickte das Widget `navigator.language`: den Browser, nicht die
   *  Sprache, die es anzeigt. Wer es per Host-Attribut auf Englisch stellt,
   *  bekam eine deutsche Antwort. */
  setUiLocale(locale: string): void {
    this.uiLocale = (locale || '').trim();
  }

  setGuideEnv(guideMode: boolean, host: string): void {
    this.guideMode = !!guideMode;
    this.guideHost = (host || '').trim().toLowerCase();
  }

  /**
   * Welche Maschine diesen Einbau beantwortet — `''` überlässt es dem Backend.
   *
   * Eine Kopfzeile und kein Body-Feld: das Backend liest sie undeklariert aus
   * dem `Request` (`services/engine_choice.ENGINE_HEADER`), damit der
   * eingefrorene OpenAPI-Vertrag unberührt bleibt. Denselben Weg gehen schon
   * `Accept-Language` und `WLO-Access-Block`.
   *
   * Leer heisst hier wirklich leer: das Backend nimmt dann die Vorgabe aus
   * `01-base/engine`. Eine leere Kopfzeile mitzuschicken wäre etwas anderes —
   * sie protokolliert dort einen unbekannten Wert.
   */
  setEngine(mode: string): void {
    this.engine = (mode || '').trim().toLowerCase();
  }

  /**
   * In welcher Form der Gastgeber sein Ergebnis erwartet (Nutzer-Entscheid
   * 2026-08-14). `null` = er erwartet keins.
   *
   * Ein Setter wie `setEngine` und kein Argument je Zug: das Schema gehört zum
   * EINBAU, nicht zur einzelnen Nachricht. Und ein Body-Feld statt einer
   * Kopfzeile — anders als bei `setEngine`, weil `environment.result_schema`
   * im eingefrorenen Vertrag steht und ein JSON-Objekt in einer HTTP-Kopfzeile
   * eine Zumutung wäre.
   *
   * ZWEI DINGE, die ein Gastgeber wissen muss: es wirkt nur mit der
   * Agent-Maschine (`setEngine('agent')`), und es kostet dort einen
   * zusätzlichen Modellzug je Nachricht (2–9 s gemessen).
   */
  setResultSchema(schema: Record<string, any> | null): void {
    this.resultSchema = schema && typeof schema === 'object' && !Array.isArray(schema)
      ? schema
      : null;
  }

  /**
   * N4 — die redaktionelle Gesamtanleitung fuer DIESE Einbettung an- oder
   * abschalten. `null` heisst „nichts sagen": dann gilt `MASTER_SKILL_ENABLED`
   * beim Betreiber. Ein Wert uebersteuert die Vorgabe in beide Richtungen.
   */
  setMasterSkill(an: boolean | null): void {
    this.masterSkill = typeof an === 'boolean' ? an : null;
  }

  /**
   * O-C — gruppiert diese Anwendung die Treffer in Boxen? Das Modell erfuhr es
   * bis 2026-08-18 nie: das Attribut war rein visuell. Ohne Gruppierung bleiben
   * Link-Aufzaehlungen im Antworttext stehen, statt in die Boxen zu wandern —
   * dann darf das Modell die Treffer nicht zusaetzlich aufzaehlen.
   */
  setInlineResultGrouping(an: boolean | null): void {
    this.inlineResultGrouping = typeof an === 'boolean' ? an : null;
  }

  /**
   * O-A — was der Gastgeber in SEINER Anwendung erlaubt: `read-only`,
   * `curate` oder `full` (Vorgabe). Der Wert wirkt zweifach: er nimmt die
   * Werkzeuge aus der Liste UND sagt dem Modell, was fehlt — sonst verspraeche
   * es eine Aenderung, die es nicht ausfuehren kann.
   */
  setToolMode(modus: string): void {
    this.toolMode = (modus || '').trim();
  }

  /** Paket AS-8b: jeder Zug dieser Einbettung als Probe (Trockenlauf). */
  setProbe(an: boolean): void {
    this.probe = an;
  }

  /** Plan 2026-11-10, TB-E2: jeder Zug dieser Einbettung als Gespräch der Studio-Vorschau. Gilt
   *  nur mit Studio-Anmeldung; ohne sie bleibt das Feld wirkungslos (kein Fehler). */
  setVorschau(an: boolean): void {
    this.vorschau = an;
  }

  /**
   * Review U1-d1 (Plan §3.4): welche UI-Module dieses Widget zeigen kann — die Namen seines
   * Registers. Das Backend bietet ein Modul-Werkzeug nur an, wenn es hier steht; ohne Meldung
   * (älteres Widget) keins. Nur gültige Namen, höchstens 50: ein ungültiger lehnte im Backend den
   * ganzen Zug ab (422).
   */
  setUiModule(namen: readonly string[]): void {
    this.uiModule = [...new Set(namen)].filter((n) => UI_MODUL_NAME.test(n)).sort().slice(0, UI_MODULE_MAX);
  }

  /**
   * O-B — Schnellantworten fuer den NAECHSTEN Zug hart setzen. Anders als
   * `start-replies` (nur Begruessung) gilt das je Zug, und es schlaegt alles
   * andere: Generator, Canvas-Vorgaben, Policy.
   *
   * Der Chip-TEXT ist die Nachricht, die der Klick sendet — deshalb wird nichts
   * gekuerzt. Zu viele werden hinten abgeschnitten (Backend, sechs).
   *
   * Die Liste BLEIBT gesetzt, bis sie jemand ersetzt oder mit `[]` loescht:
   * ein Kuratierungswerkzeug will „Passt / Passt nicht" bei jedem Schritt, nicht
   * einmal. Wer sie einmalig will, setzt sie nach dem Zug auf `[]`.
   */
  setQuickReplies(chips: string[] | null): void {
    this.forcedQuickReplies = Array.isArray(chips)
      ? chips.filter((c) => typeof c === 'string' && c.trim()).map((c) => c.trim())
      : [];
  }

  /**
   * O-B2 — die Chip-GESAMTZAHL des Mix-Modus: die Chips aus `setQuickReplies`
   * zuerst, das Modell fuellt bis zu dieser Zahl auf (Klammer 1-6 zieht das
   * Backend). Nur zusammen mit gesetzten Chips wirksam; ohne Zahl bleibt es
   * beim harten Ueberschreiben. `null` schaltet den Mix wieder ab. Gleiche
   * Lebensdauer wie die Chips: bleibt, bis jemand sie ersetzt.
   */
  setQuickRepliesMax(max: number | null): void {
    this.forcedQuickRepliesMax =
      typeof max === 'number' && Number.isInteger(max) && max > 0 ? max : null;
  }

  /** Die Kopfzeilen, die dieser Einbau jedem Zug mitgibt. */
  private turnHeaders(): Record<string, string> {
    return this.engine ? { 'X-Boerdi-Engine': this.engine } : {};
  }

  /**
   * G1 — der unsichtbare Rahmen für den nächsten echten Zug: „so bist du hier
   * zu verstehen".
   *
   * Anders als {@link setResultSchema} ist er **einmalig**: er reist mit dem
   * nächsten Zug und ist danach verbraucht. Dauerhaft wäre daraus zu bauen (der
   * Gastgeber setzt ihn erneut), umgekehrt nicht — und ein Rahmen, der still
   * über Stunden weiterwirkt, ist genau das, was hinterher niemand mehr erklären
   * kann.
   *
   * `null` oder Leerraum löscht ihn wieder.
   */
  setHostInstruction(text: string | null): void {
    const satz = (text ?? '').trim();
    this.hostInstruction = satz || null;
  }

  /** Die Anweisung — **verbrauchend**, deshalb `take`.
   *
   *  Kontext-Pings bekommen sie NICHT: sie sind Züge, die die
   *  Gastanwendung nicht gemeint hat. Ohne diese Bedingung fräße ein Ping, der
   *  zufällig dazwischenkommt, die Anweisung auf, und der Zug der Person liefe
   *  ohne — ein Fehler, der sich nur sporadisch zeigte. */
  private takeHostInstruction(env?: Partial<Environment>): string | null {
    if (!this.hostInstruction || env?.page_event) return null;
    const satz = this.hostInstruction;
    this.hostInstruction = null;
    return satz;
  }

  /** `environment` aus Overrides + Ambient. Verbatim ALT-Literal (dedupliziert
   *  über beide Transport-Varianten). */
  private buildEnvironment(env?: Partial<Environment>): Environment {
    // Das Ergebnis-Schema wird nur GESETZT, wenn es eins gibt: ein `undefined`
    // im Body wäre eine Aussage über eine Erwartung, die niemand hat.
    const schema = env?.result_schema ?? this.resultSchema;
    const anweisung = env?.host_instruction ?? this.takeHostInstruction(env);
    // Tri-State: nur senden, wenn sich jemand geaeussert hat. Ein `false` ist
    // eine Aussage und muss mit — deshalb die Pruefung auf null/undefined und
    // nicht auf Wahrheitswert.
    const meister = env?.master_skill ?? this.masterSkill;
    return {
      ...(schema ? { result_schema: schema } : {}),
      ...(anweisung ? { host_instruction: anweisung } : {}),
      ...(meister === null || meister === undefined ? {} : { master_skill: meister }),
      // O: dieselbe Tri-State-Regel — nur senden, wenn sich jemand geaeussert
      // hat. Ein leeres Feld ist keine Aussage, `false` sehr wohl.
      ...(this.inlineResultGrouping === null
        ? {} : { inline_result_grouping: this.inlineResultGrouping }),
      ...(this.toolMode ? { tool_mode: this.toolMode } : {}),
      ...(this.uiModule.length ? { ui_module: [...this.uiModule] } : {}),
      ...(this.forcedQuickReplies.length
        ? { forced_quick_replies: [...this.forcedQuickReplies] } : {}),
      ...(this.forcedQuickReplies.length && this.forcedQuickRepliesMax != null
        ? { quick_replies_max: this.forcedQuickRepliesMax } : {}),
      page: env?.page || window.location.pathname,
      page_context: env?.page_context || extractPageContext(),
      device: env?.device || detectDevice(),
      locale: env?.locale || this.uiLocale || navigator.language || 'de-DE',
      session_duration: Math.floor((Date.now() - this.startTime) / 1000),
      // Paket 19 (N-1): nie `document.referrer` — die Herkunftsseite trägt oft
      // Suchbegriffe, und das Backend liest das Feld nicht.
      referrer: env?.referrer || 'direkt',
      guide_mode: env?.guide_mode ?? this.guideMode,
      host: env?.host ?? this.guideHost,
      page_event: env?.page_event,
      eingabe: env?.eingabe,
    };
  }

  /** Request-Body (session_id/message/environment + optionale Aktion bzw. Modul-Antwort). */
  private buildBody(
    sessionId: string, message: string, env?: Partial<Environment>,
    action?: string, actionParams?: Record<string, any>, uiAntwort?: UiAntwortAnfrage,
    fromHost?: boolean,
  ): Record<string, any> {
    const body: Record<string, any> = { session_id: sessionId, message, environment: this.buildEnvironment(env) };
    if (action) body['action'] = action;
    if (actionParams) body['action_params'] = actionParams;
    if (uiAntwort) body['ui_antwort'] = uiAntwort;
    // Paket RB-3: nur Anzeige (Auftrags-Blase nach dem Neuladen), kein Recht
    if (fromHost) body['from_host'] = true;
    if (this.probe) body['probe'] = true;
    if (this.vorschau) body['vorschau'] = true;
    return body;
  }

  /** Ein laufender Ticket-Tausch (Paket 10, Kurzaudit S-4): bis er endet, warten
   *  `stream` und `post` — sonst gingen Kontext-Ping und frühe Aufträge anonym
   *  hinaus. Jedes Ende zählt als fertig; die Frist setzt die Shell. */
  warteAufAnmeldung(laufend: Promise<unknown> | null): void {
    this.anmeldung = laufend ? laufend.then(() => undefined, () => undefined) : null;
  }

  private anmeldung: Promise<void> | null = null;

  /** Plan 2026-11-15 (SA-13): läuft vor jedem Abruf, der den Zugangsblock trägt — Züge wie
   *  Verlauf, Vorgänge, Ablage und Dokumente —, nach dem Warten auf die Anmeldung. Die Shell prüft
   *  damit, ob ein Block aus der Sitzung der Seite noch zur dort angemeldeten Person gehört.
   *  `null`: nichts zu prüfen. */
  zugWache: (() => Promise<void>) | null = null;

  /** Der Zugangsblock, mit dem der letzte Zug hinausging (`null`: ohne Anmeldung). Die Shell
   *  vergleicht ihn, wenn der Server den Block eines Zugs abweist: ist inzwischen ein anderer da,
   *  trifft die Abweisung nicht ihn. */
  letzterZugBlock: string | null = null;

  /** Vor jedem Abruf mit Block: die Anmeldung abwarten, dann die Wache. Ein Wurf der Wache hält
   *  den Abruf nicht auf — er ginge dann wie ohne sie hinaus. */
  private async bereit(): Promise<void> {
    await this.anmeldung;
    try {
      await this.zugWache?.();
    } catch {
      /* die Wache meldet sich selbst; der Abruf geht weiter */
    }
  }

  /** SSE-Streaming-Turn (POST /api/chat/stream). `onEvent` bekommt jedes
   *  connected/phase/text_delta-Event; löst mit der `ChatResponse`. */
  async stream(
    sessionId: string, message: string, onEvent: (evt: ChatStreamEvent) => void,
    env?: Partial<Environment>, action?: string, actionParams?: Record<string, any>,
    uiAntwort?: UiAntwortAnfrage, fromHost?: boolean,
  ): Promise<ChatResponse> {
    await this.bereit();
    this.letzterZugBlock = readAccessBlock();
    return streamChat<ChatResponse>({
      url: `${this.baseUrl}/chat/stream`,
      body: this.buildBody(sessionId, message, env, action, actionParams, uiAntwort, fromHost),
      onEvent,
      fetchImpl: this.fetchImpl,
      extraHeaders: this.turnHeaders(),
    });
  }

  /** Non-streaming Fallback-Turn (POST /api/chat). `fristMs` — eigene Frist
   *  (Paket 19, M-15); ohne Angabe die Vorgabe von `postChat` (`STALE_MS`). */
  async post(
    sessionId: string, message: string, env?: Partial<Environment>,
    action?: string, actionParams?: Record<string, any>, fristMs?: number,
    uiAntwort?: UiAntwortAnfrage, fromHost?: boolean,
  ): Promise<ChatResponse> {
    await this.bereit();
    this.letzterZugBlock = readAccessBlock();
    return postChat<ChatResponse>({
      url: `${this.baseUrl}/chat`,
      body: this.buildBody(sessionId, message, env, action, actionParams, uiAntwort, fromHost),
      fetchImpl: this.fetchImpl,
      extraHeaders: this.turnHeaders(),
      ...(fristMs === undefined ? {} : { fristMs }),
    });
  }

  /** Abmelden (Plan 2026-11-07, R2, `POST /api/auth/abmelden`): das Backend widerruft `block`
   *  am MCP-Server (dort per Bearer, `/auth*` hat kein CORS). Der Block reist ausdrücklich mit —
   *  die Shell löscht ihn gleich danach aus dem Speicher. Wirft nie: ob widerrufen wurde, ändert
   *  am Abmelden im Tab nichts. */
  async abmelden(block: string): Promise<boolean> {
    try {
      const antwort = await postChat<{ widerrufen?: unknown }>({
        url: `${this.baseUrl}/auth/abmelden`,
        body: {},
        fetchImpl: this.fetchImpl,
        fristMs: ABMELDEN_FRIST_MS,
        extraHeaders: { [MCP_ACCESS_HEADER]: block },
      });
      return antwort?.widerrufen === true;
    } catch (err) {
      console.warn('boerdi: Widerruf der Anmeldung nicht gelungen —', fehlerKurz(err));
      return false;
    }
  }

  /** Unterthemen eines Knotens im Themenbaum (U1-h, `POST /api/ui/themenbaum/zweig`): kein Zug,
   *  nur Sitzung, Knoten und der Modus der Einbettung (er entscheidet im Backend, ob das Werkzeug
   *  angeboten ist); der Zugangsblock reist wie bei jedem Zug mit. Löst mit `daten` auf; ein
   *  nicht-ok-Abruf wirft mit `status` (`httpFehler`), eine Antwort ohne Daten-Objekt ebenso.
   *  `signal` bricht den Abruf ab (das Widget wird entfernt). */
  async themenbaumZweig(sessionId: string, nodeId: string, signal?: AbortSignal): Promise<Record<string, unknown>> {
    await this.bereit();
    const antwort = await postChat<{ daten?: unknown }>({
      url: `${this.baseUrl}/ui/themenbaum/zweig`,
      body: { session_id: sessionId, node_id: nodeId, ...(this.toolMode ? { tool_mode: this.toolMode } : {}) },
      fetchImpl: this.fetchImpl,
      fristMs: ZWEIG_FRIST_MS,
      signal,
    });
    const daten = antwort?.daten;
    if (!daten || typeof daten !== 'object' || Array.isArray(daten)) throw new Error('Themenbaum: Antwort ohne Daten');
    return daten as Record<string, unknown>;
  }

  /** TE-2 (Plan 2026-12-15): ein Strukturentwurf als Themenbaum v2 (`POST /api/ui/strukturentwurf/vorschlag`)
   *  für `collectionTreeProposed` — kein Zug, keine KI. Wirft mit `status` wie `themenbaumZweig`. */
  async strukturVorschlag(sessionId: string, daten: Record<string, unknown>, signal?: AbortSignal): Promise<Record<string, unknown>> {
    await this.bereit();
    const antwort = await postChat<{ tree?: unknown }>({
      url: `${this.baseUrl}/ui/strukturentwurf/vorschlag`,
      body: { session_id: sessionId, daten },
      // TE-2/TE-3: ohne KI, aber bis 1 MB je Teil — die Frist wächst mit der Größe (TV-8, Review 2, MINOR 5)
      fetchImpl: this.fetchImpl, fristMs: strukturFristMs(jsonBytes(daten)), signal,
    });
    const baum = antwort?.tree;
    if (!baum || typeof baum !== 'object' || Array.isArray(baum)) throw new Error('Strukturentwurf: Antwort ohne Baum');
    return baum as Record<string, unknown>;
  }

  /** TE-3: der Baum aus `collectionTreeConfirmed` als geprüfte Block-Daten auf `basis`
   *  (`POST /api/ui/strukturentwurf/redaktion`). Wirft mit `status`; bei 422 trägt der Fehler die
   *  Gründe der Prüfung nicht — die bleiben im Backend-Log und in der Antwort an die Gastseite. */
  async strukturAusRedaktion(
    sessionId: string, basis: Record<string, unknown>, tree: Record<string, unknown>, signal?: AbortSignal,
  ): Promise<{ daten: Record<string, unknown>; hinweise: string[] }> {
    await this.bereit();
    const antwort = await postChat<{ daten?: unknown; hinweise?: unknown }>({
      url: `${this.baseUrl}/ui/strukturentwurf/redaktion`,
      // TV-8 (Review 2, MINOR 7): die Hinweise der Übernahme kommen in der Sprache der Oberfläche
      body: { session_id: sessionId, basis, tree, ...(this.uiLocale ? { locale: this.uiLocale } : {}) },
      fetchImpl: this.fetchImpl, fristMs: strukturFristMs(jsonBytes(basis) + jsonBytes(tree)), signal,
    });
    const daten = antwort?.daten;
    if (!daten || typeof daten !== 'object' || Array.isArray(daten)) throw new Error('Strukturentwurf: Antwort ohne Daten');
    const hinweise = Array.isArray(antwort?.hinweise)
      ? (antwort.hinweise as unknown[]).filter((h): h is string => typeof h === 'string') : [];
    return { daten: daten as Record<string, unknown>, hinweise };
  }

  /** Ein Dokument aus `ui_upload` lesen lassen (U3-2c, `POST /api/ui/dokumente`): kein Zug; der
   *  Transport (`dokument-transport.ts`) meldet den Fortschritt und wirft mit `status` und `code`. */
  async dokumentHochladen(
    sessionId: string, blockId: string, datei: File,
    opts: { onFortschritt?: (anteil: number) => void; signal?: AbortSignal; rolle?: AblageRolle } = {},
  ): Promise<DokumentBefund> {
    await this.bereit();
    return dokumentHochladen({ url: `${this.baseUrl}/ui/dokumente`, sessionId, blockId, datei, ...opts });
  }

  /** Ein Schritt der Ablage im persönlichen Bereich (U3-3b, `POST /api/ui/ablage/*`): kein Zug; der
   *  Transport (`ablage-transport.ts`) wirft mit `status` und `code`. */
  async ablageSchritt(
    sessionId: string, blockId: string, schritt: AblageSchritt, signal?: AbortSignal,
  ): Promise<Record<string, unknown>> {
    await this.bereit();
    return ablageSenden({ basis: this.baseUrl, sessionId, blockId, schritt, signal });
  }

  /** Der Stand eines Ablauf-Auftrags (K1b, `POST /api/ui/auftrag/stand`): kein Zug, nur Sitzung,
   *  Ablauf und Kürzel; der Zugangsblock reist mit. Ein unbekannter Stand wirft (nie „fertig“ raten).
   *  Paket K6: „k von n fertig“ reist als `fertig`/`gesamt` mit, wenn beide ganze Zahlen sind (den Rest
   *  prüft `ui_fortschritt`); sonst nichts aus der Antwort. Durchtest Paket K (19.11.): dazu
   *  `fehlgeschlagen` (gescheiterte Iterationen), wenn es eine ganze Zahl ist. */
  async auftragStand(
    sessionId: string, ablauf: string, kuerzel: string, signal?: AbortSignal,
  ): Promise<{ stand: string; fertig?: number; gesamt?: number; fehlgeschlagen?: number }> {
    await this.bereit();
    const antwort = await postChat<{ stand?: unknown; fertig?: unknown; gesamt?: unknown; fehlgeschlagen?: unknown }>({
      url: `${this.baseUrl}/ui/auftrag/stand`,
      body: { session_id: sessionId, ablauf, kuerzel },
      fetchImpl: this.fetchImpl,
      fristMs: AUFTRAG_FRIST_MS,
      signal,
    });
    if (!AUFTRAG_STAENDE.has(antwort?.stand)) throw new Error('Auftrag: unbekannter Stand');
    const { fertig, gesamt, fehlgeschlagen } = antwort;
    if (!Number.isInteger(fertig) || !Number.isInteger(gesamt)) return { stand: antwort.stand as string };
    const zahlen = { stand: antwort.stand as string, fertig: fertig as number, gesamt: gesamt as number };
    return Number.isInteger(fehlgeschlagen) ? { ...zahlen, fehlgeschlagen: fehlgeschlagen as number } : zahlen;
  }

  /** Wartende Vorgänge der angemeldeten Person in anderen Gesprächen (K2a,
   *  `POST /api/ui/vorgaenge/offen`): kein Zug; der Zugangsblock reist mit. Wirft bei jedem Fehler
   *  und bei einer Antwort ohne Liste; unbrauchbare Einträge fallen still weg. */
  async offeneVorgaenge(sessionId: string, signal?: AbortSignal): Promise<OffenerVorgang[]> {
    await this.bereit();
    const antwort = await postChat<unknown>({
      url: `${this.baseUrl}/ui/vorgaenge/offen`,
      // Zweites Review, Z-2: der Titel eines Ablaufs im Hinweis wie in der Liste
      body: { session_id: sessionId, sprache: this.sprache() },
      fetchImpl: this.fetchImpl,
      fristMs: AUFTRAG_FRIST_MS,
      signal,
    });
    return offeneVorgaengeLesen(antwort);
  }

  /** AS-4c (RB-3): der Vorgang zu einer Kennung der Gastseite (`POST /api/ui/vorgaenge/wiederkehr`)
   *  — nur für die angemeldete Besitzerin. Wirft bei jedem Fehler (404 heißt: nichts für diese
   *  Anmeldung), eine unbrauchbare Antwort ist `null`. */
  async wiederkehr(sessionId: string, kennung: WiederkehrKennung, signal?: AbortSignal,
  ): Promise<WiederkehrVorgang | null> {
    await this.bereit();
    const antwort = await postChat<unknown>({
      url: `${this.baseUrl}/ui/vorgaenge/wiederkehr`,
      // Review PR #51 (R3): der Titel eines Ablaufs wie im Hinweis und in der Liste
      body: { session_id: sessionId, ...kennung, sprache: this.sprache() },
      fetchImpl: this.fetchImpl,
      fristMs: AUFTRAG_FRIST_MS,
      signal,
    });
    return wiederkehrLesen(antwort);
  }

  /** AS-Ud: die eigenen, nicht abgeschlossenen Vorgänge anderer Gespräche
   *  (`POST /api/ui/vorgaenge/liste`) — nur für die angemeldete Besitzerin. Wirft bei jedem Fehler;
   *  unbrauchbare Einträge fallen still weg. */
  async eigeneVorgaenge(sessionId: string, signal?: AbortSignal): Promise<EigenerVorgang[]> {
    await this.bereit();
    const antwort = await postChat<unknown>({
      url: `${this.baseUrl}/ui/vorgaenge/liste`,
      body: { session_id: sessionId, sprache: this.sprache() },
      fetchImpl: this.fetchImpl,
      fristMs: AUFTRAG_FRIST_MS,
      signal,
    });
    return eigeneVorgaengeLesen(antwort);
  }

  /** AS-Ud: einen eigenen Vorgang eines anderen Gesprächs löschen
   *  (`POST /api/ui/vorgaenge/loeschen`). Wirft bei jedem Fehler (404: schon weg oder nicht eigen).
   *  `laeuftWeiter` (Q-6): ein Auftrag läuft bei der b-api weiter (ohne Schlüssel der Person). */
  async vorgangLoeschen(sessionId: string, vorgangId: string, signal?: AbortSignal,
  ): Promise<{ laeuftWeiter: boolean }> {
    await this.bereit();
    const antwort = await postChat<{ geloescht?: unknown; auftrag_laeuft_weiter?: unknown } | null>({
      url: `${this.baseUrl}/ui/vorgaenge/loeschen`,
      body: { session_id: sessionId, vorgang: vorgangId },
      fetchImpl: this.fetchImpl,
      fristMs: AUFTRAG_FRIST_MS,
      signal,
    });
    if (antwort?.geloescht !== true) throw new Error('Vorgang: nicht gelöscht');
    return { laeuftWeiter: antwort.auftrag_laeuft_weiter === true };
  }

  /** Q-8: die Sprache des Widgets für Titel von Abläufen (`en`, sonst `de`). */
  private sprache(): 'de' | 'en' {
    return this.uiLocale.toLowerCase().startsWith('en') ? 'en' : 'de';
  }

  // ── Sprach-Transport (STT/TTS) ──────────────────────────────────
  // Verbatim aus ALT api.service.ts:609-648. Provider-Split (#122): bei
  // b-api-academiccloud liefert das Backend `enabled:false` und die Speech-
  // Endpoints sind aus — die Shell gated die Mic/Speaker-Buttons entsprechend.

  /** Sprach-Capability des Backends abfragen. Optimistisch `true` bei
   *  Fehler/nicht-ok; nur explizites `enabled:false` blendet die Buttons aus. */
  async getSpeechEnabled(): Promise<boolean> {
    const doFetch = this.fetchImpl ?? fetch;
    try {
      const resp = await doFetch(`${this.baseUrl}/speech/status`, { headers: bapiKeyHeaders(`${this.baseUrl}/speech/status`) });
      if (!resp.ok) return true;
      const data = await resp.json();
      return data?.enabled !== false;
    } catch {
      return true;
    }
  }

  /** STT: Audio-Blob → Transkript (Whisper, Sprache "de"). */
  async transcribe(audioBlob: Blob): Promise<string> {
    const doFetch = this.fetchImpl ?? fetch;
    const form = new FormData();
    form.append('audio', audioBlob, 'recording.webm');
    form.append('language', 'de');
    const resp = await doFetch(`${this.baseUrl}/speech/transcribe`, { method: 'POST', body: form, headers: bapiKeyHeaders(`${this.baseUrl}/speech/transcribe`) });
    if (!resp.ok) throw new Error('Transcription failed');
    const data = await resp.json();
    return data.text;
  }

  /** TTS: Text → Audio-Blob (OpenAI TTS, Stimme "nova"). `signal` bricht eine
   *  laufende Synthese ab (Speech-Cluster überlappt Sätze). */
  async synthesize(text: string, signal?: AbortSignal): Promise<Blob> {
    const doFetch = this.fetchImpl ?? fetch;
    const form = new FormData();
    form.append('text', text);
    form.append('voice', 'nova');
    const resp = await doFetch(`${this.baseUrl}/speech/synthesize`, { method: 'POST', body: form, signal, headers: bapiKeyHeaders(`${this.baseUrl}/speech/synthesize`) });
    if (!resp.ok) throw new Error('Synthesis failed');
    return resp.blob();
  }

  // ── History (Resume-Pfad) ───────────────────────────────────────
  /** History der Session laden und render-fertig aufbereiten (`verlaufseintrag`).
   *  Fehler/nicht-ok/Nicht-Array → `[]` (Resume darf nie den Boot brechen).
   *  Verbatim aus ALT api.service.ts:556-602. */
  async loadHistory(sessionId: string, limit = 20): Promise<HistoryMessage[]> {
    try {
      return await this.fetchHistory(sessionId, limit);
    } catch (err) {
      // Paket 18E: sonst fehlte der Verlauf nach der Wiederaufnahme ohne jede Spur.
      console.warn('boerdi: Verlauf nicht geladen —', fehlerKurz(err));
      return [];
    }
  }

  /** Wie {@link loadHistory}, aber ein Fehler wird geworfen statt zu `[]` — mit
   *  `status` und gegebenenfalls `retryAfterMs`. Für die Nachfrage nach einem
   *  Stream-Abbruch (Paket 7, Review C-3). */
  async fetchHistory(sessionId: string, limit: number, signal?: AbortSignal): Promise<HistoryMessage[]> {
    // Zweites Review, Z-1: wie jeder Abruf mit Zugangsblock erst nach einem laufenden Ticket-Tausch —
    // sonst ginge der Verlauf anonym hinaus und kennte den Lauf der Person nicht.
    await this.bereit();
    return verlaufAbrufen(this.fetchImpl ?? fetch, this.baseUrl, sessionId, limit, signal,
                          this.uiLocale || undefined,
                          accessBlockHeaders());
  }
}
