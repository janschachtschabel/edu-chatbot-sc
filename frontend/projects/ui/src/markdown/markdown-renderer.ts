/**
 * Markdown render pipeline for chat bubbles (§7 `ui/markdown`). Verbatim port of
 * ALT `chat/markdown-render.service.ts`.
 *
 * Pipeline: canvas-sentinel-strip → LaTeX-strip → `@@ICON:…@@` sentinel → marked
 * → DOMPurify → link post-process (target/_blank classification, bsid rewrite,
 * inline-card-title wrap) → SafeHtml + FIFO cache.
 *
 * Deliberately NOT an `@Injectable` singleton: the render cache is
 * component-lifetime state, and the pipeline reads LIVE widget state (sessionId,
 * trusted-host classification). Both arrive as a {@link MarkdownRenderContext}
 * of deferred arrows — the widget shell (task 8-4) provides the real context
 * (Angular `DomSanitizer.bypassSecurityTrustHtml`, the ui `isTrustedHost` /
 * `withBsid`). Behaviour pinned by markdown-renderer.spec.ts (NEU: dedicated
 * spec; ALT pinned it via chat.component.spec.ts). No logic change.
 */
import type { SafeHtml } from '@angular/platform-browser';
import DOMPurify from 'dompurify';
import { marked } from 'marked';

import { ICONS } from '../icons/icons';
import type { TranslateFn } from '../i18n/i18n';
import { ausserhalbVonCode } from './code-bereiche';
import { formelnEinsetzen, formelnHerausnehmen, formelNonce } from './formel';
import { alsCodeWennLeer, markiereExtern, ohneFremdeMarker } from './markdown-nachbearbeitung';
import { kaestchenEinsetzen, kaestchenRenderer } from './kaestchen';
import { stripLatex } from './latex';

/** Mapping vom ``@@ICON:NAME@@``-Sentinel auf den Katalog-Schlüssel des
 *  Material-Labels. Wird als Hover-Tooltip auf Inline-Card-Link-Icons gesetzt,
 *  damit User sehen ob ein Inline-Treffer eine Themenseite, eine Sammlung oder
 *  ein konkreter Material-Typ (Video / Arbeitsblatt / Quiz / …) ist.
 *  Quelle der Namen: ``backend`` ``_icon_name_for_card``.
 *
 *  Seit C1-b3 Schlüssel statt Text — dieselben ``contentType.*``, die auch
 *  ``card-utils.getContentTypeLabel`` benutzt: es ist derselbe Begriff, einmal
 *  in der Kachel-Typzeile und einmal am Inline-Link. */
/** Was ohne Klick eine Adresse lädt (Paket 10, Audit 2026-10-10 M-7): ein Bild im
 *  Modelltext kann Gesprächsinhalt in seiner URL nach außen tragen — eingeschleust
 *  über Seiten- oder Werkzeugtext. Weder Seeds noch Backend erzeugen so etwas; die
 *  Karten zeigen ihre Vorschaubilder selbst. Neben `img` auch SVG-`image`, Medien und
 *  Stile (`url(…)`). */
const NACHLADENDE_TAGS = [
  'img', 'image', 'feimage', 'picture', 'source', 'audio', 'video', 'track', 'style',
];
const NACHLADENDE_ATTRIBUTE = ['style', 'background', 'poster', 'srcset'];

/** Formulare (Paket 19, Audit 2026-10-31 M-12): über Prompt-Injection in
 *  Werkzeug- oder Inhaltstexten (M17 → Inhaltsrahmen) stünde sonst ein
 *  funktionierendes Phishing-Formular im Chatfenster, und Absenden navigierte die
 *  Gastseite weg. Weder Seeds noch Backend erzeugen Formularelemente (geprüft:
 *  Formulare gibt es nur auf den Demo-Seiten des Backends, die nicht durch diesen
 *  Renderer laufen). Die Kästchen einer GFM-Aufgabenliste (`- [ ]`) setzt `kaestchen.ts`
 *  NACH der Bereinigung selbst ein. */
const FORMULAR_TAGS = ['form', 'input', 'button', 'select', 'option', 'textarea', 'fieldset', 'label'];
const FORMULAR_ATTRIBUTE = ['action', 'formaction'];
/** SVG-Links (Review zu N-35): `xlink:href` liest die Link-Nachbearbeitung nicht
 *  zuverlässig mit; ein `<svg><a xlink:href=… target="_top">` aus dem Modelltext
 *  navigierte sonst die Gastseite weg. Die eigenen Inline-Icons brauchen es nicht. */
const SVG_LINK_ATTRIBUTE = ['xlink:href'];

const INLINE_ICON_LABEL_KEY: Record<string, string> = {
  topic: 'contentType.topicPage',
  auto_stories: 'contentType.collection',
  play_circle: 'contentType.video',
  article: 'contentType.worksheet',
  videogame_asset: 'contentType.interactive',
  headphones: 'contentType.audio',
  quiz: 'contentType.quiz',
  image: 'contentType.presentation',
  edit_note: 'contentType.exercise',
  school: 'contentType.course',
  language: 'contentType.website',
  menu_book: 'contentType.material',
};

/** Live-Zustand des Widgets, den die Render-Pipeline liest — als deferred
 *  Arrows statt ``this.``-Zugriff. Die Widget-Shell (8-4) liefert die reale
 *  Implementierung. */
export interface MarkdownRenderContext {
  /** ``DomSanitizer.bypassSecurityTrustHtml`` — nach DOMPurify sicher. */
  bypassSecurityTrustHtml: (html: string) => SafeHtml;
  /** Aktuelle Session-ID — Teil des Cache-Keys (bsid in Link-hrefs). */
  sessionId: () => string;
  /** Trusted-Host-Klassifikation (ui ``isTrustedHost`` gegen die V5-Liste). */
  isHostTrusted: (host: string) => boolean;
  /** Hängt ``?bsid=<sessionId>`` an URLs zu Trusted-Hosts an (ui ``withBsid``). */
  withBsid: (url: string | null | undefined) => string;
  /** Übersetzer (C1-b3) — für die Typ-Labels der Inline-Icons und den
   *  Extern-Warntooltip. Über den Kontext statt als Konstruktor-Argument,
   *  weil er wie die übrigen Zugriffe bei jedem Render frisch gelesen wird:
   *  die Instanz überlebt einen Sprachwechsel. */
  t: TranslateFn;
}

export class MarkdownRenderer {
  /** Cache pro (sender|session|text) → SafeHtml. Identische Inputs liefern
   *  bei jeder Change-Detection-Auswertung dieselbe Instanz zurück, damit
   *  Angular keinen "Wert geändert"-Diff sieht und das ``innerHTML`` NICHT
   *  neu setzt. Ohne diesen Cache liefert ``bypassSecurityTrustHtml()``
   *  bei jedem CD-Tick ein neues Wrapper-Objekt — Angular ersetzt dann
   *  das DOM zwischen Mousedown und Mouseup, das Click-Event entsteht nicht,
   *  Links brauchen 2 Klicks. Map mit primitivem Key altert mit der
   *  Component-Lebenszeit (=> kein Memory-Leak über Page-Wechsel).
   */
  private readonly _renderCache = new Map<string, SafeHtml>();

  constructor(private readonly ctx: MarkdownRenderContext) {}

  /** Explizite Cache-Invalidierung — Aufrufer: Widget-Shell wenn die
   *  Trusted-Hosts-Liste (async vom Backend) ankommt/sich ändert. Ohne Reset
   *  würden gecachte Bubbles Links zu Trusted-Hosts weiter mit
   *  ``target="_blank"`` zeigen, weil der Cache-Hit das Re-Rendering
   *  überspringt.
   *
   *  ZWEITER Anlass seit C1-b3: der **Sprachwechsel**. Die Typ-Labels der
   *  Inline-Icons und der Extern-Warntooltip stecken im gerenderten HTML, der
   *  Cache-Key (``sender|session|text``) kennt die Sprache aber nicht — schon
   *  gerenderte Bubbles blieben sonst in der alten Sprache stehen. Heute kann
   *  das nicht auftreten, weil es noch keinen Umschalter gibt; **C1-c muss
   *  diesen Aufruf mitbauen**, sonst ist der Umschalter für den Bubble-Text
   *  still wirkungslos. */
  clearCache(): void {
    this._renderCache.clear();
  }

  /** `cache = false` für Text, der sich gleich wieder ändert — den
   *  vorläufigen Antworttext beim Token-Streaming (Plan 2026-10-01): jeder
   *  Rahmen ein neuer Schlüssel, er schöbe fertige Bubbles aus dem Cache.
   *  Bereinigt wird genauso (DOMPurify), nur nichts abgelegt. */
  render(text: string, sender: 'bot' | 'user' = 'bot', cache = true): SafeHtml {
    if (!text) return this.ctx.bypassSecurityTrustHtml('');
    // sessionId Teil des Cache-Keys: nach resetSession() ändert sich die
    // bsid, die ``withBsid`` in die Link-hrefs einbaut — ohne sessionId im
    // Key würde eine gecachte Bubble mit ALTER bsid wiederverwendet.
    const cacheKey = sender + '|' + (this.ctx.sessionId() || '') + '|' + text;
    const cached = cache ? this._renderCache.get(cacheKey) : undefined;
    if (cached) return cached;
    // Backend-Sentinel ``<!-- boerdi:printable-canvas|... -->`` strippen,
    // bevor marked parsed wird. Diese Marker signalisieren dem Frontend, dass
    // das angehängte Markdown via Print-Button als PDF abgreifbar ist. Im
    // Render-Output sind sie nicht erwünscht — DOMPurify würde HTML-Kommentare
    // zwar abräumen, aber sicherer ist sie hier schon vor marked zu entfernen.
    // Plan 2026-12-17, Teil B (3. Review): alle Vorverarbeitung nur außerhalb von Code — in einem
    // Zaun steht wörtlicher Text (etwa die Angaben in der Bestätigungs-Box).
    const withoutCanvasSentinel = ausserhalbVonCode(text, (teil) => teil.replace(
      /<!--\s*boerdi:printable-canvas\|[^|]*\|[^>]*?\s*-->\s*/g,
      '',
    ));
    // LaTeX-Stripping via gemeinsamen Helper — wandelt ``\frac12``,
    // ``\frac{1}{2}``, ``\sqrt{2}`` und ``$x$`` in lesbaren Text.
    // TB-E4: Formeln in \(…\), \[…\], $$…$$, $…$ zuerst herausnehmen — sie werden MathML; nur
    // LaTeX außerhalb davon wandelt `stripLatex` (vorher zerlegte es die Formeln, „(⅔\cdot…)“).
    const nonce = formelNonce();
    const { text: ohneFormeln, formeln } = formelnHerausnehmen(withoutCanvasSentinel, nonce);
    const withoutLatex = ausserhalbVonCode(ohneFormeln,
      (teil) => stripLatex(teil, { dollar: false }));
    // Backend-Sentinel ``@@ICON:NAME@@`` durch Inline-SVG-Span ersetzen,
    // bevor marked parsed. Ersatz passiert VOR marked, damit das Span IN den
    // ``<a>``-Tag wandert (Sentinel steht innerhalb der Link-Klammern beim
    // Backend). ``data-bb-type`` trägt das deutsche Label, aus dem der
    // ``<a>``-Post-Process einen ``title``-Tooltip baut.
    const icon = (_match: string, name: string): string => {
      const key = name as keyof typeof ICONS;
      const svg = ICONS[key];
      if (!svg) return '';
      const labelKey = INLINE_ICON_LABEL_KEY[name];
      const label = labelKey ? this.ctx.t(labelKey) : '';
      const attr = label ? ` data-bb-type="${label}"` : '';
      return `<span class="bb-inline-icon"${attr}>${svg}</span>`;
    };
    const withIcons = ausserhalbVonCode(withoutLatex,
      (teil) => teil.replace(/@@ICON:([a-z_]+)@@/g, icon));
    // Use marked to parse Markdown to HTML, then DOMPurify to defang any
    // injected HTML/JS coming from bot output, persisted history, or tool
    // results. NEVER bypass sanitization on raw text — replace-based regex
    // builders are not safe against `<script>` / `onerror=` injection.
    //
    // For USER messages we use ``parseInline`` instead of ``parse``: users
    // type plain text (no headings/lists/codeblocks), and ``parse`` would
    // wrap the message in a block-level ``<p>`` which adds unwanted vertical
    // padding to user bubbles. ``parseInline`` returns inline markup only.
    let html: string;
    if (sender === 'user') {
      html = marked.parseInline(withIcons, { async: false, gfm: true, breaks: true }) as string;
    } else {
      html = marked.parse(withIcons, {
        async: false, gfm: true, breaks: true, renderer: kaestchenRenderer(nonce),
      }) as string;
    }
    // Inline-SVG-Icons aus Backend-Sentinels müssen die DOMPurify-Sanitization
    // überleben — das ``svg``-Profile erlaubt die nötigen Tags + Attribute.
    // Sicherheit: Skript-Tags, on*-Attribute usw. werden trotzdem gestripped,
    // weil HTML+SVG-Profile additiv sind.
    const gereinigt = DOMPurify.sanitize(html, {
      ADD_ATTR: ['target', 'rel', 'data-bb-type'],
      USE_PROFILES: { html: true, svg: true, svgFilters: true },
      FORBID_TAGS: [...NACHLADENDE_TAGS, ...FORMULAR_TAGS],
      FORBID_ATTR: [...NACHLADENDE_ATTRIBUTE, ...FORMULAR_ATTRIBUTE, ...SVG_LINK_ATTRIBUTE],
    });
    // TB-E4: das MathML erst NACH DOMPurify und im DOM (`formelnEinsetzen`, Review TB-E4: nie
    // per String-Ersatz, nie in Attribute). DOMPurify bekommt kein MathML-Profil: rohes
    // `<math href=…>` aus dem Modelltext bleibt so verboten.
    const clean = formelnEinsetzen(gereinigt, formeln, nonce);
    // Audit 2026-11-25: nichts Sichtbares übrig (nur verworfene Tags) → der Text als Code
    // (ohne den Canvas-Marker; gecacht wie jede Ausgabe, mit Deckel).
    const alsCode = alsCodeWennLeer(clean, withoutCanvasSentinel);
    // Post-Process: (1) Externe Links (NICHT auf der Trusted-Hosts-Liste)
    // in neuem Tab öffnen — Tabnabbing-sicher via ``rel="noopener noreferrer"``.
    // Trusted-Hosts bleiben same-tab, damit das Outgoing-Link-Rewrite des
    // Widgets ``?bsid=<sid>`` anhängen kann und die Session über die TLD-Grenze
    // erhalten bleibt. (2) Inline-Card-Title-Wrap für korrektes Icon-Title-CSS.
    let final = alsCode ?? clean;
    if (alsCode === null && (clean.includes('<a ') || clean.includes('<a>'))) {
      try {
        const tmp = document.createElement('div');
        tmp.innerHTML = clean;
        // Review A6 (m6): ein Marker aus dem Modelltext unterdrückte sonst den echten.
        ohneFremdeMarker(tmp);
        tmp.querySelectorAll('a').forEach(a => {
          // (1) Target-Klassifikation + bsid-Rewrite. Anker (#frag), Mailto,
          // Tel, javascript: und same-origin-Pfad-Links unangetastet lassen.
          // Review zu N-35: auch SVG-Links (`<svg><a>`); `xlink:href` ist oben
          // verboten, hier zur Sicherheit trotzdem mitgelesen. Ein Ziel ohne
          // Adresse hat nichts zu öffnen — es fällt weg.
          const href = a.getAttribute('href') || a.getAttribute('xlink:href') || '';
          if (!href) a.removeAttribute('target');
          if (href && !href.startsWith('#') && !href.startsWith('javascript:')
              && !href.startsWith('mailto:') && !href.startsWith('tel:')) {
            let hostname = '';
            try {
              hostname = new URL(href, window.location.href).hostname.toLowerCase();
            } catch { hostname = ''; }
            const sameOrigin = hostname && hostname === window.location.hostname.toLowerCase();
            const trusted = !!hostname && this.ctx.isHostTrusted(hostname);
            // Externe + nicht-vertrauenswürdige Hosts → neuer Tab + Warntooltip.
            // Same-origin und trusted hosts → same tab (für ?bsid=-Handoff).
            if (hostname && !sameOrigin && !trusted) {
              // Paket 19 (N-35): immer `_blank` — ein `target` aus dem Modelltext
              // (`_top`/`_self`/`_parent`) navigierte sonst die Gastseite weg.
              a.setAttribute('target', '_blank');
              // Warntooltip nur setzen wenn kein anderer (z.B. Material-Typ-
              // Label vom Inline-Card-Link) bereits einen ``title`` gesetzt hat.
              const existingTitle = a.getAttribute('title') || '';
              const warn = this.ctx.t('link.external');
              if (!existingTitle) {
                a.setAttribute('title', warn);
              } else if (!existingTitle.includes(warn)) {
                a.setAttribute('title', `${existingTitle} — ${warn}`);
              }
              // Audit 2026-11-25: sichtbar und für Vorleser, nicht nur als Tooltip.
              markiereExtern(a, this.ctx.t('link.externalSr'));
            }
            // Bei trusted-Hosts ``?bsid=`` schon im href verankern — dann
            // funktionieren auch Right-Click→Copy-Link, Middle-Click und
            // Screen-Reader, nicht nur Plain-Left-Click via document-handler.
            if (trusted) {
              const rewritten = this.ctx.withBsid(href);
              if (rewritten !== href) a.setAttribute('href', rewritten);
            }
          }

          // Ein Ziel bekommt immer noopener (Paket 10, Audit M-6): `target`/`rel`
          // kommen auch aus dem Modelltext, und ein mitgeliefertes `rel="opener"`
          // gäbe der neuen Seite Zugriff auf dieses Fenster.
          if (a.hasAttribute('target')) a.setAttribute('rel', 'noopener noreferrer');

          // (2) Inline-Card-Title-Wrap (nur wenn Backend-Inline-Icon-Span
          // als erstes Child vorhanden ist).
          const iconSpan = a.querySelector(':scope > .bb-inline-icon');
          if (!iconSpan) return;
          // (2a) Material-Typ-Label vom Icon-Span auf Parent-<a> als
          // ``title``-Tooltip durchreichen.
          const typeLabel = iconSpan.getAttribute('data-bb-type') || '';
          if (typeLabel && !a.hasAttribute('title')) {
            a.setAttribute('title', typeLabel);
            iconSpan.setAttribute('title', typeLabel);
          }
          const titleSpan = document.createElement('span');
          titleSpan.className = 'bb-link-title';
          let node = iconSpan.nextSibling;
          while (node) {
            const next = node.nextSibling;
            titleSpan.appendChild(node);
            node = next;
          }
          if (titleSpan.firstChild?.nodeType === 3) {
            const t = titleSpan.firstChild as Text;
            t.textContent = (t.textContent ?? '').replace(/^\s+/, '');
          }
          a.appendChild(titleSpan);
        });
        final = tmp.innerHTML;
      } catch { /* fall back to unprocessed clean */ }
    }
    if (alsCode === null) final = kaestchenEinsetzen(final, nonce);
    const safe = this.ctx.bypassSecurityTrustHtml(final);
    if (!cache) return safe;
    // FIFO-Cap — die Map wuchs sonst unbegrenzt (ein Eintrag pro einzigartiger
    // Nachricht, Widget lebt die ganze Seiten-Session). 300 deckt sehr lange
    // Chats; Älteste fliegen raus.
    if (this._renderCache.size >= 300) {
      const oldest = this._renderCache.keys().next().value;
      if (oldest !== undefined) this._renderCache.delete(oldest);
    }
    this._renderCache.set(cacheKey, safe);
    return safe;
  }
}
