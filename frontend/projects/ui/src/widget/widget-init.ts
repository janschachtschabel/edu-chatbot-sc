/**
 * Widget-Bootstrap-Logik — die beiden Entscheidungen, die vor dem ersten Render
 * fallen: „startet das Panel offen?" und „welcher Seitenkontext gilt?".
 *
 * Verbatim-Port von ALT `widget/widget-init.ts`. `window`/`document`/
 * `localStorage` bleiben bewusst HIER statt hinter einem Seam: die Funktionen
 * sind jsdom-kompatibel und werden in `widget-init.spec.ts` echt dagegen
 * gefahren — ein Seam wäre nur zusätzliche Indirektion ohne Testgewinn.
 */
import { ablaufSeiteMerkerGesetzt } from '../controllers/ablauf-seite-merker';
import { detectPageContext } from '../page-context/page-context-detector';
import { isValidSessionId } from '../session/session-id';

/** Auto-Open-Policy (Welle E): Das Widget öffnet sich von selbst NUR bei
 *  ``?bsid=`` (Cross-TLD-Handoff) ODER bei einem Ablauf, der auf eine Seite wartet
 *  (``boerdi_ablauf_seite``, WF-5 — überlebt den Full-Page-Reload). Die frühere
 *  generische Same-Tab-Persistenz ist bewusst entfernt — ohne bsid und ohne
 *  wartenden Ablauf bleibt das Widget bei Seiten-Navigation geschlossen.
 *  Tour-Rückbau (Plan 2026-12-11): der Merker der alten Web-Tour
 *  (``boerdi_tour_active``) öffnet nichts mehr; er wird hier bei jedem Start entfernt,
 *  damit kein Rest aus einer alten Tour stehen bleibt.
 *  C9 (Audit 2026-07-09): der Auto-Open prüft die Validität der bsid
 *  (``isValidSessionId``) — ein von einer Drittseite angehängtes
 *  ``?bsid=irgendwas`` reißt das Widget nicht mehr auf. */
export function computeInitialExpanded(initialState: 'collapsed' | 'expanded'): boolean {
  let expanded = initialState === 'expanded';

  // Cross-TLD-Handoff: if the URL contains a VALID ?bsid=… the user was
  // navigated here from another page with an active chat session.
  // Auto-open the widget so the conversation continues seamlessly.
  try {
    const sp = new URL(window.location.href).searchParams;
    if (isValidSessionId(sp.get('bsid'))) {
      expanded = true;
    }
  } catch { /* ignore */ }

  // Tour-Rückbau: Rest der alten Web-Tour — bei jedem Start entfernt
  try { localStorage.removeItem('boerdi_tour_active'); } catch { /* ignore */ }

  // WF-5 (Plan 2026-11-15): ein Ablauf wartet auf eine Seite — offen starten,
  // sonst meldet der Seiten-Ping die Ankunft erst, wenn die Person das Widget selbst öffnet
  if (ablaufSeiteMerkerGesetzt()) expanded = true;

  return expanded;
}

/** Merge automatic + manual page context.
 *
 *  - ``autoContext`` (strikte ``true``/``'true'``-Koerzierung wie bei den
 *    übrigen Embed-Attributen): URL-Basisdaten (path/title)
 *    plus Page-Context-Detector (WLO-Themenseiten/Sammlungen/Inhalte →
 *    ids + sichtbarer Text; leere Felder werden gedroppt, damit das
 *    Backend keine Leer-Strings als „gesetzt" speichert).
 *  - ``widget: true`` markiert die Session als Widget-getrieben (wichtig
 *    für Dev auf localhost:4200, wo env.page='/' sonst als Host-Seiten-
 *    Integration gälte).
 *  - Manueller ``pageContext`` (JSON-String oder Objekt) merged ZULETZT —
 *    der explizite Override gewinnt (unparsebarer String landet als
 *    ``raw``). */
export function resolveMergedPageContext(
  autoContext: boolean | string,
  pageContext: string | Record<string, unknown>,
): Record<string, unknown> {
  let resolved: Record<string, unknown> = {};

  const auto = autoContext === true || autoContext === 'true';
  if (auto) {
    // Paket 19 (Audit 2026-10-31 N-1): kein `query`-Objekt aller URL-Parameter
    // und kein `referrer` mehr — das Backend liest beides nicht (der Klassifikator
    // nimmt eine Erlaubnisliste, `classify_prompt.py`), und beides trug
    // Suchbegriffe, Tokens und die Herkunftsseite mit. Was eine Seite bezeichnet,
    // liefert der Erkenner darunter (`search_query`, IDs, `page_url`).
    try {
      resolved = {
        path: window.location.pathname,
        title: document.title,
      };
    } catch { /* ignore */ }

    // Page-context-detector: recognise WLO topic / collection / content
    // pages and pull the relevant ids + visible text. Backend's
    // page_context_service resolves these via MCP into structured
    // metadata (title, disciplines, keywords, …). Manual `pageContext`
    // input below still wins — it's the explicit override path.
    try {
      const detected = detectPageContext();
      // Only attach non-empty, scalar fields. Drop undefined keys so
      // the backend doesn't store empty strings as "set" values.
      const cleaned: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(detected)) {
        if (v !== undefined && v !== null && v !== '') cleaned[k] = v;
      }
      resolved = { ...resolved, ...cleaned };
    } catch { /* ignore — never fail widget bootstrap on detection */ }
  }

  // Mark this session as widget-driven so the backend treats it as an
  // embedded widget regardless of env.page.
  resolved = { ...resolved, widget: true };

  if (typeof pageContext === 'string' && pageContext.trim()) {
    try {
      const manual = JSON.parse(pageContext);
      resolved = { ...resolved, ...manual };
    } catch {
      resolved = { ...resolved, raw: pageContext };
    }
  } else if (typeof pageContext === 'object' && pageContext) {
    resolved = { ...resolved, ...pageContext };
  }

  // C10 (Audit 2026-07-09): den Widget-Marker NACH dem manuellen Merge
  // erneut setzen — ein Host-geliefertes ``page-context`` (JSON oder Objekt)
  // darf ``widget`` nicht auf false kippen. Der Marker ist load-bearing für
  // die Backend-Session-Klassifizierung.
  resolved = { ...resolved, widget: true };

  return resolved;
}
