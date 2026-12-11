/**
 * Chat-Transport-Primitive für das Widget — Verbatim-Port des ALT
 * `ApiService.sendMessageStream` / `sendMessage` SSE-Kerns
 * (services/api.service.ts). Die REQUEST-Formung (environment: page_context/
 * device/locale/guide_mode …) + der konkrete `ChatResponse`-Typ bleiben bei
 * der Chat-Shell (8-4), wo das volle Message-Modell landet — `streamChat`
 * liefert das `result`-Payload generisch (`T`), der Aufrufer castet.
 *
 * Testbar: `fetchImpl` ist injizierbar (Default `globalThis.fetch`), so
 * fährt die SSE-/Watchdog-Logik ohne Live-Backend unter Vitest.
 */

import { fehlerKurz, fehlernummer } from '../obs/fehler-kurz';
import { httpFehlerMitCode, wartezeitMs } from './http-fehler';
import { bapiKeyHeaders } from '../session/bapi-key';
import { accessBlockHeaders } from '../session/mcp-access';

/** Server-Sent-Event-Payload aus POST /api/chat/stream. `event` = SSE-Name
 *  (`connected`/`phase`/`text_delta`/`result`/`error`), `data` = geparstes
 *  JSON (oder `{ raw }` bei Nicht-JSON). Verbatim aus ALT. */
export interface ChatStreamEvent {
  event: string;
  data: any;
}

/**
 * Frist, nach der ein Zug als „veraltet“ gilt — Strom (ohne benannten Rahmen) wie
 * POST (ohne Antwort). Paket 19 (Audit 2026-10-31 N-18): seit Paket 18F wartet das
 * Backend erst bis zu `LLM_SLOT_WAIT_S` (30 s) auf einen Platz und dann bis zu
 * `LLM_READ_TIMEOUT` (75 s) auf das Modell; ohne Token-Streaming kommt dazwischen
 * kein Rahmen. 30 + 75 + 15 s Puffer (Werkzeugaufrufe, Netz) = 120 s — die alten
 * 100 s meldeten „veraltet“, obwohl der Server Sekunden später speicherte.
 */
export const STALE_MS = 120_000;

/**
 * Frist für den POST-Rückfall eines Chat-Zugs (Paket 19, Review zu M-15). Ohne
 * Strom gibt es keine Fortschrittsrahmen, und ein Zug kann ein ganzer Agent-Lauf
 * sein: Werksvorgabe `deadline_s` 900 s (`seeds/01-base/engine.yaml`,
 * `services/agent_frist.py`) + 30 s Platzwartezeit + 30 s Puffer. Wer die
 * Agent-Frist im Studio über 900 s hebt (bis 1800 s), dem endet der POST-Rückfall
 * hier früher — die Antwort steht dann im Verlauf (`error.stale` sagt das).
 * Kontext-Ping, Seiten-Ping und Karten-Aktionen bleiben bei {@link STALE_MS}.
 */
export const ZUG_POST_FRIST_MS = 960_000;

/** Stale-Abbruch: {@link STALE_MS} lang kein BENANNTES Server-Event (connected/
 *  phase/text_delta/result/error) bzw. keine Antwort auf den POST. Der Aufrufer
 *  zeigt eine ehrliche Meldung statt still auf POST /chat zu fallen (was die
 *  Wartezeit verdoppeln würde). Klasse statt ALTs `Error`+`err.name=` —
 *  `.name`-Kontrakt identisch, zusätzlich `instanceof`-fähig. */
export class StreamStaleError extends Error {
  constructor(message = 'Stream stale: keine Server-Events innerhalb der Frist') {
    super(message);
    this.name = 'StreamStaleError';
  }
}

/** Der Server hat geantwortet, aber nicht mit 2xx — mit dem Status.
 *
 *  Der Status ist der Unterschied zwischen „Transport kaputt" und „Anfrage
 *  abgelehnt": ein 4xx faellt auf dem zweiten Weg genauso aus, ein 5xx oder
 *  ein Netzfehler vielleicht nicht. Ohne ihn konnte der Aufrufer das nicht
 *  unterscheiden und schickte jede abgelehnte Anfrage ein zweites Mal
 *  (Nutzer-Meldung 2026-08-19: zwei identische 422 in der Konsole). */
export class StreamHttpError extends Error {
  /** `retryAfterMs` aus `Retry-After` (Paket 18F) — bei 429 nennt das Widget die Wartezeit. */
  constructor(readonly status: number, readonly retryAfterMs?: number) {
    super(`Chat stream error: ${status}`);
    this.name = 'StreamHttpError';
  }
}

/** Ein `error`-Rahmen (Paket 7, P1): der Server hat die Frage verstanden und
 *  sagt, warum er sie nicht beantwortet — etwa `session_busy`, wenn noch ein Zug
 *  derselben Sitzung läuft. Ein zweiter Versuch auf dem anderen Weg brächte
 *  nichts; der Aufrufer zeigt dazu seinen eigenen Text.
 *
 *  Ein Rahmen ohne Kennung ist `internal`: der Zug ist am Server gescheitert.
 *  Als nackter `Error` sah er aus wie ein Transportabbruch, und das Widget fragte
 *  90 s den Verlauf nach einer Antwort, die nie gespeichert wurde (Review C-1).
 *  Dann trägt er die Fehlernummer (Paket 18C/D), die im Studio zum Zug führt —
 *  leer, wenn keine kam. */
export class StreamServerError extends Error {
  constructor(readonly code: string, message = 'stream error', readonly nummer = '') {
    super(message);
    this.name = 'StreamServerError';
  }
}

/**
 * Parst EINEN SSE-Block (Zeilen zwischen zwei Leerzeilen) in `{event, data}`.
 * Kommentar-/Keepalive-Zeilen (`: …`) und Leerzeilen werden ignoriert;
 * mehrere `data:`-Zeilen mit `\n` gejoint; Nicht-JSON → `{ raw: <text> }`;
 * ohne `event:` → `'message'`. Verbatim aus ALT `dispatchBlock`.
 */
export function parseSseBlock(rawBlock: string): ChatStreamEvent {
  let evtName = 'message';
  const dataLines: string[] = [];
  for (const ln of rawBlock.split('\n')) {
    if (!ln || ln.startsWith(':')) continue; // Keepalive-/Kommentar-Zeilen
    if (ln.startsWith('event:')) {
      evtName = ln.slice(6).trim();
    } else if (ln.startsWith('data:')) {
      dataLines.push(ln.slice(5).trim());
    }
  }
  const dataStr = dataLines.join('\n');
  let parsed: any = {};
  if (dataStr) {
    try {
      parsed = JSON.parse(dataStr);
    } catch {
      parsed = { raw: dataStr };
    }
  }
  return { event: evtName, data: parsed };
}

// C5-b: beide Wege — Strom und Rückfall-POST — tragen den Zugangsblock der
// angemeldeten Person mit. Ohne Anmeldung ist es ein leeres Objekt, es geht
// also gar keine solche Kopfzeile raus.
export interface StreamChatOptions {
  /** Voll-URL des Stream-Endpoints (Shell baut sie aus baseUrl + `/chat/stream`). */
  url: string;
  /** JSON-Body (session_id/message/environment …) — von der Shell geformt. */
  body: unknown;
  /** Bekommt JEDES Nicht-result/-error-Event (connected/phase/text_delta). */
  onEvent: (evt: ChatStreamEvent) => void;
  /** Injizierbar für Tests; Default `globalThis.fetch`. */
  fetchImpl?: typeof fetch;
  /** Idle-Byte-Watchdog (B9), Default 90 s. Bleibt unter {@link STALE_MS}: das
   *  Backend schickt alle 10 s ein Keepalive (`api/sse.py`), 90 s ohne jedes Byte
   *  heißen also wirklich „Verbindung tot“. */
  idleMs?: number;
  /** Stale-Named-Event-Watchdog (B10), Default {@link STALE_MS}. */
  staleMs?: number;
  /** Zusätzliche Kopfzeilen dieses Zuges (heute: `X-Boerdi-Engine`).
   *
   *  Getrennt von `accessBlockHeaders()` und nicht daneben gelegt: der
   *  Zugangsblock liegt im `sessionStorage` und holt sich der Transport selbst,
   *  DIES hier kommt von einem Host-Attribut und muss durchgereicht werden. Wer
   *  beides in einer Funktion bündelte, machte den Transport von einem
   *  Widget-Eingang abhängig — genau die Richtung, in die Abhängigkeiten hier
   *  nicht zeigen sollen. */
  extraHeaders?: Record<string, string>;
}

/**
 * SSE-Streaming-Variante von POST /api/chat/stream. Ruft `onEvent` für jedes
 * `connected`/`phase`/`text_delta`-Event; löst mit dem `result`-Payload (`T`)
 * auf; wirft bei `error`-Event, Stream-Abbruch oder fehlendem `result`.
 *
 * Watchdogs (Verbatim-Kontrakt aus ALT):
 *   - B9 Idle 90 s: jede Byte-Lieferung resettet; ohne Bytes → AbortError →
 *     der Aufrufer fällt auf seinen Fehlerpfad (bzw. POST /chat).
 *   - B10 Stale {@link STALE_MS} (120 s): nur BENANNTE Events resetten; sonst →
 *     StreamStaleError (der Aufrufer fällt NICHT auf POST /chat, um die
 *     Wartezeit nicht zu verdoppeln). 120 s = Backend-LLM_SLOT_WAIT_S 30 s +
 *     LLM_READ_TIMEOUT 75 s + Puffer (Paket 19, N-18; vorher 100 s ohne die
 *     Platzwartezeit).
 */
export async function streamChat<T = unknown>(opts: StreamChatOptions): Promise<T> {
  const fetchImpl = opts.fetchImpl ?? globalThis.fetch;
  const idleMs = opts.idleMs ?? 90_000;
  const staleMs = opts.staleMs ?? STALE_MS;

  const abort = new AbortController();
  let watchdog: ReturnType<typeof setTimeout> | null = null;
  let staleTimer: ReturnType<typeof setTimeout> | null = null;
  let staleFired = false;
  const armWatchdog = () => {
    if (watchdog) clearTimeout(watchdog);
    watchdog = setTimeout(() => abort.abort(), idleMs);
  };
  const armStale = () => {
    if (staleTimer) clearTimeout(staleTimer);
    staleTimer = setTimeout(() => {
      staleFired = true;
      abort.abort();
    }, staleMs);
  };
  const clearTimers = () => {
    if (watchdog) clearTimeout(watchdog);
    if (staleTimer) clearTimeout(staleTimer);
  };
  armWatchdog();
  armStale();

  let resp: Response;
  try {
    resp = await fetchImpl(opts.url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
        ...bapiKeyHeaders(opts.url),
        ...accessBlockHeaders(),
        ...(opts.extraHeaders ?? {}),
      },
      body: JSON.stringify(opts.body),
      signal: abort.signal,
    });
  } catch (e) {
    clearTimers();
    throw staleFired ? new StreamStaleError() : e;
  }
  if (!resp.ok || !resp.body) {
    clearTimers();
    throw new StreamHttpError(resp.status, wartezeitMs(resp));
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalResult: T | null = null;
  let streamError: Error | null = null;
  let listenerFehlerGemeldet = false;

  const dispatch = (rawBlock: string) => {
    const evt = parseSseBlock(rawBlock);
    if (evt.event === 'result') {
      finalResult = evt.data as T;
    } else if (evt.event === 'error') {
      const code = evt.data?.code;
      streamError = new StreamServerError(
        typeof code === 'string' && code ? code : 'internal',
        evt.data?.message || 'stream error',
        fehlernummer(evt.data?.nummer),
      );
    } else {
      try {
        opts.onEvent(evt);
      } catch (err) {
        // Den Strom bricht ein Fehler im eigenen Listener nie — er ist aber ein Bug
        // der Oberfläche und steht deshalb als Fehler da (Paket 18E). Einmal je Strom:
        // wirft er bei jedem `text_delta`, flutete er sonst die Konsole der Gastseite.
        if (!listenerFehlerGemeldet) {
          listenerFehlerGemeldet = true;
          console.error('boerdi: Strom-Ereignis nicht verarbeitet —', fehlerKurz(err));
        }
      }
    }
    // B10: nur benannte Events zählen als Server-Fortschritt.
    if (evt.event !== 'message') armStale();
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      armWatchdog(); // B9: jede Daten-Lieferung resettet den Idle-Timer
      // SSE erlaubt `\r\n`, `\r` und `\n` als Zeilenende (Paket 10, L-7) — ein
      // Proxy, der umschreibt, ließ sonst keinen Block mehr durch. Ein `\r` ganz
      // am Ende bleibt stehen: sein `\n` kann erst im nächsten Stück kommen.
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n|\r(?!$)/g, '\n');
      let idx: number;
      while ((idx = buffer.indexOf('\n\n')) >= 0) {
        const block = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        if (block.trim()) dispatch(block);
      }
    }
  } catch (e) {
    // Ein schon erhaltener Bescheid des Servers geht einem Abbruch danach vor
    // (Paket 9) — sonst fragte das Widget im Verlauf nach einer Antwort, die der
    // gescheiterte Zug nie hatte. Ebenso ein schon erhaltenes Ergebnis (Review
    // Paket 9): ein Proxy-Reset nach dem letzten Rahmen verwarf es sonst.
    if (streamError) throw streamError;
    if (finalResult) return finalResult;
    throw staleFired ? new StreamStaleError() : e;
  } finally {
    clearTimers();
  }
  // Trailing-Block (Server schloss ohne finales \n\n); der Decoder gibt dabei
  // ein angefangenes Mehrbyte-Zeichen heraus.
  buffer = (buffer + decoder.decode()).replace(/\r\n?/g, '\n');
  if (buffer.trim()) dispatch(buffer);

  if (streamError) throw streamError;
  // Verbatim wie ALT: `!finalResult` (nicht `=== null`) — ein result-Event mit
  // falsy Payload gilt ebenfalls als „kein Ergebnis". Real immer ein Objekt.
  if (!finalResult) throw new Error('Stream ended without a result event');
  return finalResult;
}

export interface PostChatOptions {
  /** Voll-URL des non-stream Endpoints (Shell baut sie aus baseUrl + `/chat`). */
  url: string;
  body: unknown;
  fetchImpl?: typeof fetch;
  /** Wie bei `StreamChatOptions` — der Fallback-Weg muss dieselbe Maschine
   *  treffen wie der Stream, sonst wechselte ein Zug bei einem Stream-Abbruch
   *  stillschweigend die Engine. */
  extraHeaders?: Record<string, string>;
  /** Frist bis zur vollständigen Antwort, Default {@link STALE_MS} (Paket 19, M-15). */
  fristMs?: number;
  /** Abbruch durch den Aufrufer (Review U1 gesamt: ein Zweig des Themenbaums endet mit dem
   *  Widget). Wirft den `AbortError` des Abrufs, keinen {@link StreamStaleError}. */
  signal?: AbortSignal;
}

/**
 * Non-streaming Fallback POST /api/chat — die Shell nutzt ihn, wenn der Stream
 * mit einem NICHT-stale Fehler abbricht; Kontext-Ping, Seiten-Ping und Karten-Aktionen
 * gehen nur diesen Weg. Verbatim-Port des ALT `ApiService.sendMessage`-Transports
 * (ohne die environment-Formung).
 *
 * Paket 19 (Audit 2026-10-31 M-15): mit Frist. Ohne sie standen Ladeblase und
 * gesperrtes Feld bis zum Browser-Timeout (~5 min), einziger Ausweg „Neustart“.
 * Nach der Frist → {@link StreamStaleError}; der Aufrufer zeigt `error.stale` und
 * gibt Laden und Eingabe frei.
 */
export async function postChat<T = unknown>(opts: PostChatOptions): Promise<T> {
  const fetchImpl = opts.fetchImpl ?? globalThis.fetch;
  const abort = new AbortController();
  let abgelaufen = false;
  const uhr = setTimeout(() => {
    abgelaufen = true;
    abort.abort();
  }, opts.fristMs ?? STALE_MS);
  const vonAussen = () => abort.abort();
  if (opts.signal?.aborted) abort.abort();
  else opts.signal?.addEventListener('abort', vonAussen, { once: true });
  try {
    const resp = await fetchImpl(opts.url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...bapiKeyHeaders(opts.url),
        ...accessBlockHeaders(),
        ...(opts.extraHeaders ?? {}),
      },
      body: JSON.stringify(opts.body),
      signal: abort.signal,
    });
    // Der Status reist mit (Paket 7, P1): ein 409 heißt „Sitzung beschäftigt“.
    // R1-e: mit dem Grund aus `detail` (etwa 403 `abgewiesen` gegen `nur_angemeldet`)
    if (!resp.ok) throw await httpFehlerMitCode(resp, 'Chat error');
    // Auch der Rumpf liegt in der Frist — er kann nach den Kopfzeilen hängen.
    return (await resp.json()) as T;
  } catch (e) {
    // Review R1, Befund 7: ein Fehler mit Status bleibt dieser Fehler, auch wenn die Frist während
    // seines Rumpfs ablief (409 „beschäftigt“, 403 `probe_ohne_recht` …)
    if (abgelaufen && typeof (e as { status?: unknown } | null)?.status !== 'number') {
      throw new StreamStaleError();
    }
    throw e;
  } finally {
    clearTimeout(uhr);
    opts.signal?.removeEventListener('abort', vonAussen);
  }
}
