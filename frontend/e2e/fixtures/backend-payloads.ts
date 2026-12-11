/**
 * Canned backend payloads for the E2E smokes — the *only* thing these tests
 * stub out. Everything above the network boundary (element definition, shadow
 * DOM, page-context detection, SSE parsing, rendering, focus) is the real
 * built bundle.
 *
 * Shapes are taken from the types the widget actually consumes, so a backend
 * contract change surfaces here rather than as a mystery E2E failure:
 *   - guide-mode:  `parseGuideModeConfig` (ui/widget/guide-mode-config.ts)
 *   - chat result: `ChatResponse` (ui/grouping/message-types.ts)
 *   - SSE frames:  `parseSseBlock` (ui/stream/stream-client.ts)
 */

/** Start-Chip der Führung über die Webseite (Ablauf `fuehrung`), wie ihn das Backend liefert. */
export const FUEHRUNG_CHIP = '__action__|Zeig mir die Seite|ablauf_starten|{"ablauf":"fuehrung","chip":true}';
/** Start-Chip eines anderen Ablaufs — der Eulen-Kopf darf ihn nie für die Führung nehmen. */
export const THEMENBAUM_CHIP = '__action__|Themenbaum bauen|ablauf_starten|{"ablauf":"themenbaum","chip":true}';

/** `GET /api/config/guide-mode` — Studio-maintained welcome + trusted hosts. */
export function guideModeConfig(overrides: Record<string, unknown> = {}) {
  return {
    trusted_domains: ['host.test'],
    header_nav: [{ id: 'nav1', label: 'Fachportale', url: 'https://host.test/fachportale', new_tab: false }],
    welcome: {
      greeting: 'Moin! Ich bin BOERDi.',
      // Seit dem Tour-Rückbau (Plan 2026-12-11) ist die Führung ein Ablauf: ihr Start-Chip ist ein
      // Aktions-Chip; `tour_reply` liefert das Backend nur noch leer (Altlast für alte Bündel).
      quick_replies: ['Was kannst du?', FUEHRUNG_CHIP],
      tour_reply: '',
    },
    ...overrides,
  };
}

/** A single WLO card (only the fields the tile renders are filled in). */
export function card(overrides: Partial<Record<string, unknown>> = {}) {
  return {
    node_id: 'n-1',
    title: 'Bruchrechnen üben',
    description: 'Interaktive Übungen zum Bruchrechnen.',
    disciplines: ['Mathematik'],
    educational_contexts: ['Sekundarstufe I'],
    keywords: [],
    learning_resource_types: [],
    url: 'https://host.test/material/n-1',
    wlo_url: 'https://host.test/material/n-1',
    preview_url: '',
    license: 'CC_BY',
    publisher: 'WLO',
    node_type: 'ccm:io',
    topic_pages: [],
    link: 'https://host.test/material/n-1',
    ...overrides,
  };
}

/**
 * Ein vollständig gefülltes `debug`-Feld — alle Zweige des Debug-Panels an.
 *
 * Nötig für den Kontrast-Durchgang (U4d): die beiden Bedeutungsfarben des
 * Panels (`.debug-warn`, `.debug-ok`) hängen an `state_transition.plausible`
 * und `llm_engine_match`, die Balkenfarben an einer Parallel-Gruppe im Trace.
 * Ohne diese Felder rendert das Panel sie nie — und ein Kontrast-Gate misst
 * genau das nicht, was nicht im Bild steht.
 */
export function debugInfo(overrides: Record<string, unknown> = {}) {
  return {
    persona: 'schueler',
    intent: 'suche',
    state: 'exploring',
    turn_type: 'normal',
    signals: ['lp_intent'],
    pattern: 'M06',
    entities: { thema: 'Bruchrechnen' },
    tools_called: ['search_wlo_all'],
    phase1_eliminated: [],
    phase2_scores: {},
    phase3_modulations: {},
    // Die beiden Flaggen absichtlich GEGENLÄUFIG: `plausible: true` rendert
    // `.debug-ok`, `llm_engine_match: false` rendert `.debug-warn`. So stehen
    // beide Bedeutungsfarben gleichzeitig im Bild.
    state_transition: { prev: 'greeting', next: 'exploring', plausible: true, expected_next_likely: ['deepening'] },
    pattern_id_hint: 'M07',
    llm_engine_match: false,
    context: { page: 'start', device: 'desktop', turn_count: 2 },
    trace: [
      { step: 'classify', label: 'Klassifikation', duration_ms: 900 },
      {
        step: 'retrieve',
        label: 'Suche',
        duration_ms: 1200,
        data: {
          parallel: true,
          tasks: [
            { name: 'wlo', label: 'WLO-Suche', started_at_ms: 0, duration_ms: 900 },
            { name: 'rag', label: 'RAG', started_at_ms: 100, duration_ms: 400 },
          ],
        },
      },
    ],
    ...overrides,
  };
}

/** A `result`-event payload. Defaults are a plain text answer. */
export function chatResponse(overrides: Record<string, unknown> = {}) {
  return {
    session_id: 'bb-11111111-2222-3333-4444-555555555555',
    content: 'Alles klar.',
    cards: [],
    follow_up: '',
    quick_replies: [],
    // Paket 18C/D: wie eine anonyme Antwort — `ui` öffentlich, kein Debug-Block (den bekommt
    // nur die Anlage selbst; die Kontrast-Probe setzt ihn für das volle Debug-Panel).
    debug: null,
    ui: { pattern: 'M01', intent: 'greeting' },
    page_action: null,
    pagination: null,
    ...overrides,
  };
}

function frame(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
}

/**
 * Full SSE body for one turn: the same frame sequence the backend emits
 * (connected → phase → text_delta* → result). Sent in one chunk — the parser
 * splits on blank lines, so chunk boundaries are irrelevant to it.
 *
 * `text_delta` carries `{text, pos}` like `services/token_stream`: only
 * non-empty pieces, `pos` counted in Unicode code points (Python `len`).
 */
export function sseBody(response: Record<string, unknown>): string {
  const zeichen = Array.from(String(response['content'] ?? ''));
  const half = Math.ceil(zeichen.length / 2);
  const deltas: string[] = [];
  for (const [von, bis] of [[0, half], [half, zeichen.length]]) {
    if (bis > von) deltas.push(frame('text_delta', { text: zeichen.slice(von, bis).join(''), pos: von }));
  }
  return [
    frame('connected', { session_id: response['session_id'] }),
    frame('phase', { step: 'wlo_search' }),
    ...deltas,
    frame('result', response),
  ].join('');
}
