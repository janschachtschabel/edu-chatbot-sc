/**
 * ChatMessage-Familie (Frontend-Modell) — portiert aus ALT
 * `services/api.service.ts`.
 *
 * `QueryMetaEntry` und `WebLink` sind vollständig verbatim portiert
 * (selbst-enthaltene Model-Typen ohne weitere Referenzen). `ChatMessage`
 * war bis 8-2g **absichtlich schmal** (nur die Grouping-Felder). Mit der
 * Chat-Shell (8-4S-a) ist es jetzt auf das **volle ALT-Modell**
 * konsolidiert: `id`/`sender`/`timestamp` required, plus `quickReplies`/
 * `loadingPhase`/`topicPage`. Seit Paket 18C/D trägt eine
 * Nachricht `ui` statt `debug` (siehe Feld-Kommentar).
 */
import { WloCard } from '../cards/card-types';
import type { UiBlock } from '@boerdi/ui-module';

/** Eine MCP-Such-Metadaten-Zeile (aus `query_metas`). Grouping liest
 *  `tool_name`/`search_url`/`search_term`/`repository_url` für die
 *  Search-CTA. */
export interface QueryMetaEntry {
  tool_name: string;
  query_type: string;
  search_term: string;
  criteria: Array<{ property: string; values: string[]; label?: string }>;
  pagination: { maxItems: number; skipCount: number; totalResults: number };
  repository_url: string;
  search_url: string;
}

/** Strukturierter Web-Link aus dem Bot-Antwort-Text (RAG-Quellen), vom
 *  Backend via `_extract_web_links_from_text` extrahiert. */
export interface WebLink {
  title: string;
  url: string;
}

/** Eine Schwimmlinie EINER Themenseite (Pattern M16). Box-Titel im Chat =
 *  `heading` + „(Auszug)"; max. 3 Karten. Verbatim aus ALT api.service.ts. */
export interface SwimlaneBox {
  heading: string;
  type?: string;
  cards: WloCard[];
  has_more?: boolean;
}

/** Inhalte EINER Themenseite, nach Schwimmlinien gruppiert (Pattern M16).
 *  Wird ANSTELLE der normalen Boxen gerendert; `topic_page_url` ist der
 *  Absprung-Button auf die vollständige Themenseite. Verbatim aus ALT. */
export interface TopicPageView {
  variant_title: string;
  topic_page_url: string;
  swimlanes: SwimlaneBox[];
}

/** Ein Tool-Aufruf-Ergebnis (Triple-Schema v2). Verbatim aus ALT api.service.ts. */
export interface ToolOutcome {
  tool: string;
  status: string; // success | empty | error | timeout
  item_count: number;
  error: string;
  latency_ms: number;
}

/** Safety-Entscheidung des Turns (Regex-Gate/Moderation/Legal). Verbatim aus ALT. */
export interface SafetyDecision {
  risk_level: string; // low | medium | high
  blocked_tools: string[];
  enforced_pattern: string;
  reasons: string[];
  stages_run?: string[];
  categories?: Record<string, number>;
  flagged_categories?: string[];
  legal_flags?: string[];
  escalated?: boolean;
}

/** Policy-Entscheidung (erlaubte Tools / Disclaimer / gematchte Regeln).
 *  Verbatim aus ALT api.service.ts. */
export interface PolicyDecision {
  allowed: boolean;
  blocked_tools: string[];
  required_disclaimers: string[];
  matched_rules: string[];
}

/** Kontext-Snapshot des Turns (Seite / Gerät / Session-Historie). Verbatim aus ALT. */
export interface ContextSnapshot {
  page: string;
  device: string;
  locale: string;
  session_duration: number;
  turn_count: number;
  entities: Record<string, any>;
  recent_signals: string[];
  memory_keys: string[];
  last_intent: string;
  last_state: string;
}

/** Ein Trace-Eintrag (Phase/Label/Dauer + optionale Parallel-Gruppen-Daten in
 *  `data`). Verbatim aus ALT api.service.ts. */
export interface TraceEntry {
  step: string;
  label: string;
  duration_ms: number;
  data: Record<string, any>;
}

/** Der öffentliche Teil einer Bot-Antwort (Paket 18C/D) — Gegenstück zu
 *  `api/schemas_ui.UiInfo` des Backends. Kommt an jeder Antwort und an jeder
 *  Nachricht des Verlaufs; im Verlauf nur gesetzte Felder, daher alles optional.
 *  Die Wiederherstellungsfelder stammen aus gespeicherten Zügen jeder
 *  Backend-Version und bleiben `unknown`: jeder Leser prüft ihre Form selbst. */
/** Paket AS-Ua/AS-Ub: der Stand des Laufs in diesem Gespräch — für die Ablauf-Leiste. */
export interface AblaufStand {
  id: string;
  titel: string;
  nr: number;
  von: number;
  /** Status des Laufs (`laeuft`, `wartet_wahl`, `wartet_person`, `wartet_ki`, `wartet_auftrag`,
   *  `wartet_freigabe` …) — die Leiste übersetzt die bekannten, ein neuer zeigt nur den Schritt. */
  status: string;
  /** Marke des Laufs — ein neuer Lauf desselben Ablaufs hat eine andere (zweites Review AS-U). */
  lauf?: string;
  /** AS-7 (Querschnitts-Review, Befund 1): bei `wartet_seite` der Weg zur Seite — die Leiste zeigt
   *  ihn als Knopf, auch nach dem Neuladen (die Chips der alten Blase sind dann weg). */
  weg?: { label: string; url: string };
  /** Plan 2026-11-20, G2d: der Ablauf führt über Seiten — auch an seiner Frage (`wartet_wahl`) pingt
   *  das Widget nach einem Seitenwechsel und öffnet sich (`controllers/ablauf-seite-merker.wartendeFuehrung`). */
  fuehrung?: boolean;
  /** Zweites Review, Z-8: der Lauf einer angemeldeten Person — abgemeldet zeigt das Widget ihn nicht. */
  persoenlich?: boolean;
  /** Kurztexte des Arbeitsstands (ohne Kennungen, ohne die Startdaten). */
  teile: { name: string; text: string }[];
}

export interface UiInfo {
  /** Paket RB-3: nur im Verlauf, an einer Nutzernachricht — sie kam von der Gastseite. */
  from_host?: boolean;
  /** Paket AS-Ua: solange ein Lauf nicht beendet ist, an jeder Antwort (im Verlauf an der letzten). */
  ablauf?: AblaufStand | null;
  /** Paket AS-Ua: ein fester Text des Ablaufs — ohne Etikett „KI-generierte Antwort“. */
  fester_text?: boolean;
  /** Plan 2026-11-10, TB-E3: nur live — dieser Knopf aus `quick_replies` startet einen Ablauf,
   *  den die KI direkt startet; das Widget drückt ihn nach dem Zug. */
  direkt_start?: string | null;
  /** Nur live — der Zug wurde abgewiesen (Drosselung, Prüfung ausgefallen); die Frage dieses Blocks
   *  (`block_id`), die er geschlossen hatte, ist wieder offen. */
  frage_wieder_offen?: string | null;
  /** Paket R2-c: nur im Verlauf — der Stand eines persönlichen Laufs blieb unbestimmt (die
   *  Anmeldung kam nicht rechtzeitig); das Widget pingt dann einmal. */
  ablauf_unbestimmt?: boolean;
  pattern?: string;
  intent?: string;
  state?: string;
  tools_called?: string[];
  /** Die Modulationen, die das Gastgeber-Ereignis liest (Ton, Länge, Quellen …). */
  modulations?: Record<string, unknown>;
  // ── nur im Verlauf (Wiederherstellung nach dem Neuladen) ──
  query_metas?: unknown[];
  web_links?: unknown[];
  /** Typ-Fokus der Antwort (Material-Typ-Anfrage) — live und im Verlauf. */
  type_focus?: string;
  /** Veraltet (U1-b2): das Widget liest es nicht — Boxen stehen als Blöcke in `ui_bloecke`. */
  dokumente?: unknown[];
  topic_page_view?: unknown;
  /** Nur für die Nachfrage nach einem Strom-Abbruch — nie beim Wiederherstellen
   *  ausführen, sonst liefe die Änderung ein zweites Mal. */
  prepared_write?: unknown;
  /** Paket U1: die UI-Module der Antwort — live und im Verlauf (`@boerdi/ui-module`). */
  ui_bloecke?: UiBlock[];
}

/** Debug-/Telemetrie-Block einer Bot-Antwort — **volles ALT-`DebugInfo`**
 *  (verbatim aus ALT api.service.ts, portiert im Debug-Panel-Slice 8-4). Das
 *  ist der Vertrag für `ChatResponse.debug` und die `latestDebug`-Anzeige des
 *  Debug-Panel-Renderers. Seit Paket 18C/D bekommt ihn nur die Anlage selbst
 *  (Studio, Studio-Schlüssel); sonst ist `ChatResponse.debug` `null`. */
export interface DebugInfo {
  persona: string;
  intent: string;
  state: string;
  turn_type: string;
  signals: string[];
  pattern: string;
  entities: Record<string, any>;
  tools_called: string[];
  phase1_eliminated: string[];
  phase2_scores: Record<string, number>;
  phase3_modulations: Record<string, any>;
  // Triple-Schema v2
  outcomes?: ToolOutcome[];
  safety?: SafetyDecision | null;
  confidence?: number;
  policy?: PolicyDecision | null;
  context?: ContextSnapshot | null;
  trace?: TraceEntry[];
  // Phase-1 Pattern-Hint (Shadow-Mode-Telemetrie des LLM-Classifiers)
  pattern_id_hint?: string | null;
  pattern_reasoning?: string | null;
  llm_engine_match?: boolean | null;
  // Phase A2 Token-Cost-Tracking (Per-Turn-Aggregator über alle LLM-Calls);
  // `per_phase`-Keys: classify, tool_loop, response, quick_replies, …
  // `cached_tokens`/`reasoning_tokens` sind „davon"-Zahlen — enthalten in
  // prompt_tokens bzw. completion_tokens, nicht zusätzlich dazu.
  token_usage?: {
    prompt_tokens?: number;
    completion_tokens?: number;
    cached_tokens?: number;
    reasoning_tokens?: number;
    calls?: number;
    models?: Record<string, { prompt: number; completion: number; cached: number; reasoning?: number; calls: number; hit_rate?: number }>;
    per_phase?: Record<string, { prompt: number; completion: number; cached: number; reasoning?: number; calls: number; hit_rate?: number }>;
  };
  // Welle C Sprint 6 — Conversation-State-Plausibilität (Telemetrie-only,
  // `plausible=false` = vom Classifier gewählter Übergang außerhalb der
  // next_likely-Liste; State wird NICHT automatisch korrigiert).
  state_transition?: {
    prev: string;
    next: string;
    plausible: boolean | null;
    reason: string;
    expected_next_likely: string[];
  } | null;
}

/** Paginierungs-Info für Sammlungs-/Browse-Antworten. Verbatim aus ALT. */
export interface PaginationInfo {
  total_count: number;
  skip_count: number;
  page_size: number;
  has_more: boolean;
  collection_id: string;
  collection_title: string;
}

/** Eine Änderung, die der MCP-Server **beschreibt** statt sie auszuführen (E3),
 *  damit die Repository-Seite sie mit der Anmeldung absetzt, die dort schon
 *  besteht — so trägt sie den Namen einer Person und nicht den eines
 *  Sammelkontos. Gegenstück zu `api/schemas.PreparedWriteOut` des Backends.
 *
 *  Hier steht nur die **Form**; ob diese eine Anfrage abgesetzt werden darf,
 *  entscheidet die Erlaubnisliste in `session/prepared-write.ts`. */
export interface PreparedWriteOut {
  method: string;
  /** Pfad ab der Herkunft — nie eine absolute Adresse (E4 setzt ihn relativ ab). */
  path: string;
  /** Serialisierter JSON-Rumpf, oder nichts wo der Endpunkt keinen nimmt. */
  body?: string | null;
  /** Der Satz für hinterher; er gehört zum Werkzeug, das die Änderung kennt. */
  done_message?: string;
}

/** Volle Bot-Antwort aus POST /api/chat[/stream] (das `result`-Event des
 *  Streams bzw. der JSON-Body des Fallback-POST). Verbatim aus ALT
 *  api.service.ts — das Modell, das die Chat-Shell (8-4) zu `ChatMessage`
 *  reduziert. */
export interface ChatResponse {
  session_id: string;
  content: string;
  cards: WloCard[];
  follow_up: string;
  quick_replies: string[];
  /** Diagnose — nur für die Anlage selbst, sonst `null` (Paket 18C/D). */
  debug?: DebugInfo | null;
  /** Der öffentliche Teil; fehlt nur bei einem Backend vor Paket 18C/D. */
  ui?: UiInfo;
  page_action: { action: string; payload: any } | null;
  pagination: PaginationInfo | null;
  query_metas?: QueryMetaEntry[];
  web_links?: WebLink[];
  topic_page?: TopicPageView | null;
  display_rules?: Record<string, any>;
  /** Eingebetteter Betrieb (E3/E4): die eine Änderung, die dieser Zug ausliefern
   *  darf. Höchstens eine je Zug — das Backend gibt bei zweien keine heraus. */
  prepared_write?: PreparedWriteOut | null;
  /** Das maschinenlesbare Ergebnis des Zuges (2026-08-14), wenn der Gastgeber
   *  ein `result_schema` erklärt hat. `null`, wenn dieser Zug keins hergab —
   *  „Hallo" ergibt kein Ergebnis, und das ist kein Fehler. */
  result?: Record<string, any> | null;
  /** Warum der Lauf endete (`submit`, `text`, `deadline`, …). Gehört ZUM
   *  Ergebnis: ein an der Frist abgeschnittener Lauf sähe sonst aus wie einer,
   *  der nichts zu sagen hatte. */
  result_stop_reason?: string;
  /** Der MCP-Server hat den Zugangsblock dieses Zuges abgewiesen — abgelaufen oder
   *  widerrufen (Paket 10, Kurzaudit A-3). Der Zug lief ohne ihn weiter; das Widget
   *  räumt ihn und bietet die Anmeldung neu an. */
  auth_invalid?: boolean;
  /** Bis wann der MCP-Server den Block annimmt (ISO; Plan 2026-11-07, R1) — nur Ticket- und
   *  Widget-Blöcke. Das Widget meldet kurz davor neu an (`session/anmelde-frist`). */
  auth_expires_at?: string | null;
  /** Plan 2026-11-19 (B4): der Name der Person, die der MCP-Server für den Block dieses Zuges
   *  bestätigt hat — für das Kürzel. Nur in der Antwort des Zuges, nie im Verlauf. */
  auth_display_name?: string | null;
  /** K2b: ein Auftragsschritt mit `warten: gesperrt` wartet — das Eingabefeld ruht, bis eine Antwort
   *  ohne diese Marke kommt (das Backend weist Getipptes ohnehin mit einem Hinweis ab). */
  eingabe_gesperrt?: boolean;
  /** Review UE-E: dieser Zug trug eine Freigabe, und sie ist danach noch offen (Fehler oder fehlende Anmeldung vor
   *  dem Einlösen) — ihre Box zeigt die Knöpfe wieder. */
  freigabe_offen?: boolean;
}

export interface ChatMessage {
  id: string;
  sender: 'bot' | 'user';
  content: string;
  cards?: WloCard[];
  quickReplies?: string[];
  /** ALT: `debug?: DebugInfo`. Seit Paket 18C/D `ui` — das Grouping liest
   *  daraus Muster (Altlast-Tour, `isTourMessage`), Typ-Fokus und Web-Links; die Debug-Anzeige läuft
   *  über das separate `latestDebug`-Signal, nicht über die Nachricht. */
  ui?: UiInfo;
  isLoading?: boolean;
  /** Der Satz kam vom GASTGEBER, nicht von der Person am Chat (`startTask()`,
   *  Nutzer-Entscheid 2026-08-14). `sender` bleibt `'user'`: Grouping, Verlauf
   *  und Backend kennen zwei Seiten, eine dritte einzuführen kostete jede
   *  Consumer-Regel. Diese Markierung sagt nur, WER den Satz beigesteuert hat,
   *  und die Blase wird danach anders dargestellt — ein untergeschobener Satz
   *  im Verlauf wäre eine Behauptung über die Person. */
  fromHost?: boolean;
  /** Live-Status aus POST /api/chat/stream während `isLoading`. Von der Shell
   *  pro Tracer-`phase`-Event gesetzt (updateLoadingPhase). */
  loadingPhase?: string;
  /** Vorläufiger Antworttext aus `text_delta`-Rahmen, während `isLoading`
   *  (Token-Streaming, Plan 2026-10-01). Die fertige Antwort ersetzt die
   *  ganze Bubble; für Screenreader bleibt er verborgen (`aria-hidden`). */
  streamText?: string;
  /** Paginierung + client-seitiges Karten-Fenster — von den Cards-Aktionen
   *  (loadMore/showMoreCards) gelesen und fortgeschrieben. */
  pagination?: PaginationInfo | null;
  visibleCardCount?: number;
  queryMetas?: QueryMetaEntry[];
  webLinks?: WebLink[];
  /** M16 — Themenseiten-Inhalte (Schwimmlinien-Boxen) statt normaler Boxen. */
  topicPage?: TopicPageView | null;
  /** Echo der aktiven Display-Regeln (`01-base/display-rules.yaml`), per
   *  Message übertragen, damit die Bubble ihre Render-Settings behält. */
  displayRules?: Record<string, any>;
  timestamp: Date;
}
