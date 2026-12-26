/**
 * Print-/PDF-Views (Druckfenster via ``window.open`` + ``document.write``)
 * — extrahiert aus ``chat.component.ts`` (Frontend-Split Welle 2,
 * Schritt 7, 2026-07-09).
 *
 * Die Komponente behält gleichnamige dünne Delegates (Template-Bindings
 * und Specs bleiben unverändert). Bodies verbatim übernommen — KEINE
 * Logik-Änderung.
 *
 * Hier stand, die Print-Pfade seien ungetestet, weil jsdom ``window.open`` in
 * ein Zweitfenster nicht ehrlich faken könne. Das stimmt so nicht: eine
 * Attrappe **nur** für `window.open` lässt den Modul-Pfad echt bis in das
 * geschriebene HTML laufen (``print-gates.spec`` tut das seit dem Port, seit
 * C1-b4 auch ``print-utils.spec`` für Canvas- und Lernpfad-Fenster). Was
 * ungetestet bleibt, ist allein der Druck selbst.
 *
 * mdToHtml-Dedup-Befund (Diff der 3 Inline-Kopien, 2026-07-09):
 *  - ``printCanvasMaterial`` und ``printLearningPath`` waren semantisch
 *    IDENTISCH (byte-gleich modulo Kommentare/Heading-Formatierung).
 *  - ``_printMarkdown`` unterschied sich NUR im Blockquote-Handling:
 *    kein ``^&gt;``-Restore nach dem HTML-Escape und kein
 *    ``<blockquote>``-Zeilen-Branch (``> x`` wird dort als ``<p>&gt; x</p>``
 *    ausgegeben). Dieses IST-Verhalten bleibt über den dokumentierten
 *    ``blockquotes``-Parameter je Call-Site exakt erhalten — KEINE
 *    Vereinheitlichung abweichenden Verhaltens.
 */
import { ChatMessage } from '../grouping/message-types';
import { BOERDI_LOGO_DATA_URL } from '../branding/boerdi-logo';
import type { TranslateFn } from '../i18n/i18n';
import { formelnEinsetzen, formelnHerausnehmen, formelNonce } from '../markdown/formel';
import { kastenName } from '../markdown/kaestchen';
import { stripLatex } from '../markdown/latex';
import { druckeNachDemLaden, verdrahteDruckknopf } from './print-fenster';

// Sentinel-Format vom Backend (chat.py _apply_widget_modes_postprocess):
//   <!-- boerdi:printable-canvas|<material_type>|<title> -->
// Wird vor jedes Canvas-Markdown im Inline-Modus (canvas-enabled="false")
// gestellt, sodass das Frontend den Print-Button anbieten kann.
// (Nicht-global → kein lastIndex-State; Instanz gefahrlos teilbar.)
export const PRINTABLE_CANVAS_RE =
  /<!--\s*boerdi:printable-canvas\|([^|]*)\|([^>]*?)\s*-->/;

/** HTML-Escape für Text, der in die Druck-Templates interpoliert wird.
 *  Vorher 3× byte-identisch inline in den Print-Methoden. */
export const esc = (s: string) =>
  (s || '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c] as string));

/** Nur http(s)-URLs als klickbaren Print-Link zulassen. Das Druckfenster
 *  erbt die Host-Origin — ein ``javascript:``/``data:``-URI in einem
 *  ``href`` wäre dort klickbar (Audit 2026-07-09). Alles außer http(s)
 *  (getrimmt) → ``''`` = kein Link. Gleiche Protokoll-Prüfung wie
 *  ``withBsid``/``resolveGuideNavUrl``. */
export function safePrintHref(url: string | null | undefined): string {
  const raw = (url || '').trim();
  return /^https?:\/\//i.test(raw) ? raw : '';
}

/**
 * Datum der Kopf-/Fußzeile in der Sprache des Nutzers (C1-b4).
 *
 * Der BCP-47-Tag kommt aus dem Katalog (`format.dateLocale`), nicht aus einem
 * zweiten Parameter: das Druckfenster ist ein Dokument ohne Angular, das sein
 * HTML als String baut — `t` ist der einzige Kanal, über den die Sprache dort
 * ankommt, und ein zweiter wäre ein Weg mehr für dieselbe Sache. Dass der Tag
 * für `Intl` brauchbar ist, prüft ein Test (der Katalog ist Code, kein
 * Nutzereingabe-Feld).
 */
export function printDate(t: TranslateFn): string {
  return new Date().toLocaleDateString(t('format.dateLocale'), {
    year: 'numeric', month: 'long', day: 'numeric',
  });
}

/**
 * Minimaler Markdown→HTML-Renderer für die Druckfenster (bewusst unabhängig
 * von ``renderMarkdown``/Angular DomSanitizer — die Print-Page läuft im
 * neuen Window ohne Angular). LaTeX-Stripping wird vorab angewendet, damit
 * ``\frac12`` etc. nicht roh in den Print landen.
 *
 * ``blockquotes: true`` (Default, Canvas/Lernpfad-Pfad): ``> x``-Zeilen
 * werden nach dem HTML-Escape zurückrestauriert und als ``<blockquote>``
 * gerendert. ``blockquotes: false`` (Inhaltsrahmen-Druck über ``WidgetModulHost.drucken``, IST-Verhalten
 * von ``_printMarkdown``): kein Restore, ``> x`` erscheint als
 * ``<p>&gt; x</p>``.
 */
export function printMdToHtml(
  text: string,
  opts: { blockquotes?: boolean } = {},
): string {
  const blockquotes = opts.blockquotes !== false;
  // Querschnitts-Review Gruppe E, Befund 5: Formeln wie im Widget (TB-E4) — herausnehmen, am Ende
  // im DOM einsetzen (nie per String-Ersatz); das Druckfenster zeichnet MathML
  const nonce = formelNonce();
  const { text: ohneFormeln, formeln } = formelnHerausnehmen(text, nonce);
  // Erst escapen, dann zeilenweise Blöcke erkennen; Fett/Links erst im Block (`_inline`), damit
  // Code-Blöcke unberührt bleiben. Blockquote-Marker stehen hier noch als `&gt;`.
  const lines = stripLatex(ohneFormeln, { dollar: false })
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .split('\n');
  const out: string[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    const zaun = line.match(/^(`{3,}|~{3,})/);
    if (zaun) {
      const code: string[] = [];
      while (++i < lines.length && !lines[i].trim().startsWith(zaun[1])) code.push(lines[i]);
      out.push(`<pre><code>${code.join('\n')}</code></pre>`);
      continue;
    }
    const trenn = (lines[i + 1] ?? '').trim();
    // `|` auch in der Trennzeile: sonst würde eine Trennlinie `---` unter einer Zeile mit `|` zur Tabelle.
    if (line.includes('|') && trenn.includes('|') && _TRENNZEILE.test(trenn)) {
      const ausrichtung = _zellen(lines[i + 1]).map(z =>
        z.startsWith(':') && z.endsWith(':') ? ' class="ac"' : z.endsWith(':') ? ' class="ar"' : '');
      const kopf = _zellen(line);
      const zeile = (roh: string, tag: string, nummer = 0) => {
        const zellen = _zellen(roh);
        return '<tr>' + ausrichtung.map((a, k) =>
          `<${tag}${a}>${tag === 'td' ? _zelle(zellen, k, kopf, nummer) : _inline(zellen[k] ?? '')}</${tag}>`).join('') + '</tr>';
      };
      const rumpf: string[] = [];
      for (i += 2; i < lines.length && lines[i].trim().includes('|'); i++) rumpf.push(zeile(lines[i], 'td', rumpf.length + 1));
      i--;
      out.push(`<table><thead>${zeile(line, 'th')}</thead><tbody>${rumpf.join('')}</tbody></table>`);
      continue;
    }
    if (/^(?:-\s*){3,}$|^(?:\*\s*){3,}$|^(?:_\s*){3,}$/.test(line)) { out.push('<hr>'); continue; }
    const h = line.match(/^(#{1,6})\s+(.*)$/);
    if (h) {
      const lvl = Math.min(h[1].length + 1, 6);
      out.push(`<h${lvl}>${_inline(h[2])}</h${lvl}>`);
      continue;
    }
    if (blockquotes) {
      const bq = line.match(/^&gt;\s?(.*)$/);
      if (bq) { out.push(`<blockquote>${_inline(bq[1])}</blockquote>`); continue; }
    }
    const ol = line.match(/^(\d+)\.\s+(.*)$/);
    if (ol) { out.push(`<div class="ol"><span class="n">${ol[1]}.</span> ${_kastenZeile(ol[2]) ?? _inline(ol[2])}</div>`); continue; }
    const li = line.match(/^(?:[-•]|\*(?!\*))\s+(.*)/);
    if (li) {
      out.push(`<div class="li">${_kastenZeile(li[1]) ?? `<span class="b">•</span> ${_inline(li[1])}`}</div>`);
      continue;
    }
    if (line) out.push(`<p>${_inline(line)}</p>`);
  }
  return formelnEinsetzen(out.join('\n'), formeln, nonce);
}

const _kasten = (zeichen: string, name = ''): string =>
  `<input type="checkbox"${zeichen === ' ' ? '' : ' checked'}${name ? ` aria-label="${name}"` : ''}>`;

/** `[ ] Text` am Anfang eines Listenpunkts → Kästchen mit Beschriftung (wie im Chat, `kaestchen.ts`);
 *  sonst `null`. */
function _kastenZeile(roh: string): string | null {
  const m = roh.match(/^\[([ xX])\]\s+(.*)$/);
  return m && `<label class="k">${_kasten(m[1])}<span>${_inline(m[2])}</span></label>`;
}

/** Tabellenzelle: nur `[ ]`/`[x]` → Kästchen, benannt wie im Chat (`kastenName`). */
function _zelle(zellen: string[], k: number, kopf: string[], nummer: number): string {
  const m = (zellen[k] ?? '').match(/^\[([ xX])\]$/);
  if (!m) return _inline(zellen[k] ?? '');
  // Klartext statt Markdown: Auszeichnung weg, von Links bleibt der Text
  const klar = (s: string) => s.replace(/\[(.+?)\]\([^)]*\)/g, '$1').replace(/[*`]/g, '');
  return _kasten(m[1], kastenName(zellen.map(klar), kopf.map(klar), k, nummer).replace(/"/g, '&quot;'));
}

/** GFM-Trennzeile unter dem Tabellenkopf: `|:---|---:|` (mindestens ein Strich je Zelle). */
const _TRENNZEILE = /^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?$/;

/** Zellen einer Tabellenzeile; `\|` ist eine Pipe im Text, kein Trenner. */
function _zellen(zeile: string): string[] {
  return zeile.trim().replace(/^\|/, '').replace(/(?<!\\)\|$/, '')
    .split(/(?<!\\)\|/).map(z => z.trim().replace(/\\\|/g, '|'));
}

/** Inline-Auszeichnung eines (schon escapten) Textstücks: Code, Fett, Kursiv, Links. */
function _inline(s: string): string {
  const codes: string[] = [];
  return s
    .replace(/`([^`]+)`/g, (_m, c: string) => `${codes.push(c) - 1}`)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/\[(.+?)\]\((https?:[^)]+)\)/g,
      // A4 (2026-06-10): URL-Sonderzeichen encoden — ein '"' in der
      // Markdown-URL brach sonst aus dem href-Attribut aus (XSS im
      // Druckfenster, das die Host-Origin erbt).
      (_m: string, label: string, url: string) =>
        `<a href="${url.replace(/["'\s]/g, (c: string) => encodeURIComponent(c))}" target="_blank" rel="noopener">${label}</a>`)
    .replace(/(\d+)/g, (_m, n: string) => `<code>${codes[Number(n)]}</code>`);
}

/** Steht als erste Zeile eine H1 mit dem Titel des Fensters, fiele der Titel doppelt —
 *  dann fällt die Zeile weg (Vergleich ohne Groß-/Kleinschreibung und Mehrfach-Leerraum). */
export function ohneTitelZeile(markdown: string, titel: string): string {
  const norm = (s: string) => s.replace(/[*_`]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
  const m = markdown.match(/^\s*#\s+(.+?)\s*#*\s*(?:\n|$)/);
  return m && norm(titel) && norm(m[1]) === norm(titel) ? markdown.slice(m[0].length) : markdown;
}

/** Gemeinsames CSS der Druckfenster für Tabellen, Trennlinien, Code und Formeln.
 *  Brüche: `<math>` mit `mfrac` ist ein unteilbarer Inline-Kasten; ohne Rand in Blockrichtung
 *  stoßen die Brüche zweier Zeilen aneinander (Nutzermeldung 2026-12-07). */
export const PRINT_MD_CSS = 'table{border-collapse:collapse;width:100%;margin:.6em 0;font-size:.95em}'
  + 'th,td{border:1px solid #c5cbd6;padding:4px 8px;text-align:left;vertical-align:top}'
  + 'th{background:#eef2f8;font-weight:600}th.ac,td.ac{text-align:center}th.ar,td.ar{text-align:right}'
  + 'thead{display:table-header-group}tr{break-inside:avoid}'
  + 'hr{border:0;border-top:1px solid #d0d5dd;margin:1em 0}'
  + 'pre{background:#f6f8fb;border:1px solid #e5e7eb;padding:8px 10px;white-space:pre-wrap;font-size:.9em;break-inside:avoid}'
  + 'code{font-family:Consolas,Menlo,monospace;font-size:.92em}'
  + '.k{display:inline-flex;gap:.5em;align-items:baseline;min-width:0}.ol:has(>.k){display:flex;align-items:baseline}.ol:has(>.k) .n{flex:none}'
  + '.k input,td input{flex:none;width:1em;height:1em;margin:0;transform:translateY(.15em)}'
  + 'math:has(mfrac){margin-block:.4em}';

/** Markdown-Druck des Inhaltsrahmens (``WidgetModulHost.drucken``)
 *  (vorher ``ChatComponent._printMarkdown``). Auto-Print nach Load — seit
 *  Paket 8 aus dem Widget heraus statt per Inline-Skript (`print-fenster.ts`).
 *
 *  `t` (C1-b4) trägt hier keinen sichtbaren Text — der Titel kommt vom
 *  Aufrufer —, sondern die `lang`-Auszeichnung. Die fehlte bisher ganz; mit
 *  zwei Sprachen im Spiel wäre ein nicht ausgezeichnetes Dokument die Vorlage
 *  dafür, dass ein Screenreader englischen Text deutsch vorliest (WCAG 3.1.1). */
export function printMarkdownDocument(title: string, markdown: string, t: TranslateFn): void {
  const body = printMdToHtml(ohneTitelZeile(markdown || '', title), { blockquotes: false });
  const html = `<!doctype html><html lang="${esc(t('format.htmlLang'))}"><head><meta charset="utf-8"><title>${esc(title)}</title>
<style>body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:780px;margin:32px auto;padding:0 24px;color:#111;line-height:1.5}
h1,h2,h3,h4{color:#1c4587;margin:1em 0 .4em}h1{font-size:1.6em;border-bottom:2px solid #1c4587;padding-bottom:.2em}
p{margin:.4em 0}.li,.ol{margin:.2em 0 .2em 1em}.n,.b{display:inline-block;width:1.5em;color:#1c4587;font-weight:600}
a{color:#1c4587}@media print{a{color:inherit;text-decoration:none}}${PRINT_MD_CSS}</style></head>
<body><h1>${esc(title)}</h1>${body}</body></html>`;
  const w = window.open('', '_blank');
  if (w) {
    w.document.write(html);
    w.document.close();
    druckeNachDemLaden(w);
  }
}

/* Zur Druckvorlage unten (Kommentare stehen hier, nicht im Vorlagen-String — dort kämen
 * sie ins Widget-Bundle):
 * - @page steuert den Druck-Rand (A4 mit komfortabler Marge). Im Browser-Modus arbeitet der body mit auto-margin + festem max-width, damit der Inhalt zentriert ist und genug Rand-Whitespace zum Fenster bleibt.
 * - Im Druck: keine Schatten, keine max-width — die @page-margins übernehmen das Seiten-Layout, sonst verschwendet die feste body-Breite Platz auf der Druckseite. Body behält ein Mindest-Padding, falls der User in Chrome "Ränder: Minimum" oder "Keine" wählt und damit die @page-margins überschreibt — sonst wäre der Druck randlos.
 * - Kein auto-print mehr: der User sieht erst die Preview im neuen Tab und klickt dann selbst "Drucken / Als PDF speichern". Vorher auto-print direkt nach load, was den User vor dem Druck-Dialog stranden ließ wenn er ihn versehentlich abbrach.
 */
/**
 * Render an inline canvas-material message (Arbeitsblatt, Quiz, Bericht,
 * …) into a clean printable window — same pattern as ``printLearningPath``
 * but generic over the material type. The sentinel-comment is stripped
 * from the markdown before rendering so it doesn't show up in print.
 */
export function printCanvasMaterial(msg: ChatMessage, t: TranslateFn): void {
  const m = (msg.content || '').match(PRINTABLE_CANVAS_RE);
  if (!m) return;
  // Typ und Titel stehen im Backend-Sentinel und bleiben unübersetzt (C1-b3);
  // nur ihr Rückfall geht durch den Katalog — derselbe Schlüssel, den auch
  // `printableCanvasLabel` für die Knopf-Beschriftung nimmt.
  const materialType = ((m[1] || 'material').trim() || 'material');
  const rueckfall = t('chat.print.canvasFallback');
  const docTitle = ((m[2] || rueckfall).trim() || rueckfall);
  // Markdown ohne Sentinel — der ist nur ein Marker, nicht Teil des Inhalts.
  const md = (msg.content || '')
    .replace(PRINTABLE_CANVAS_RE, '')
    .trim();

  // Material-Type-Label für Header — capitalize first letter.
  const typeLabel = materialType
    ? materialType.charAt(0).toUpperCase() + materialType.slice(1)
    : rueckfall;
  const today = printDate(t);

  const html = `<!doctype html>
<html lang="${esc(t('format.htmlLang'))}">
<head>
<meta charset="utf-8">
<title>${esc(t('print.docTitle', { title: docTitle }))}</title>
<style>
  @page { size: A4; margin: 18mm 16mm 18mm 16mm; }
  html { background: #f1f5f9; }
  body {
    font: 11pt/1.55 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
    color: #222; max-width: 760px; margin: 32px auto 64px;
    padding: 36px 44px; background: #fff;
    box-shadow: 0 1px 4px rgba(0,0,0,.08);
    border-radius: 4px;
  }
  header { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #3b82f6; padding-bottom: 6px; margin-bottom: 14px; }
  header h1 { margin: 0; font-size: 16pt; color: #1e40af; }
  header .meta { font-size: 9pt; color: #6b7280; }
  h1, h2, h3, h4 { color: #1e40af; margin: 14px 0 4px; }
  h2 { font-size: 13pt; }
  h3 { font-size: 12pt; }
  blockquote { border-left: 3px solid #c5cbd6; background: #f6f8fb; margin: 6px 0; padding: 6px 12px; color: #3a4252; }
  p { margin: 4px 0; }
  .ol, .li { display: flex; margin: 3px 0; padding-left: 2px; }
  .ol .n, .li .b { flex-shrink: 0; margin-right: 8px; color: #3b82f6; font-weight: 600; }
  a { color: #2563eb; text-decoration: none; }
  a:hover { text-decoration: underline; }
  footer { margin-top: 24px; padding-top: 8px; border-top: 1px solid #e5e7eb; font-size: 8.5pt; color: #6b7280; text-align: center; }
  ${PRINT_MD_CSS}
  .print-bar { position: fixed; top: 0; right: 0; padding: 10px 14px; background: #fff; border-bottom-left-radius: 6px; box-shadow: 0 2px 8px rgba(0,0,0,.1); z-index: 10; }
  .print-bar button { padding: 6px 14px; background: #3b82f6; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 10pt; }
  .print-bar button:hover { background: #2563eb; }
  @media print {
    html { background: #fff; }
    .print-bar { display: none; }
    body {
      padding: 12mm 14mm;
      margin: 0;
      max-width: none;
      box-shadow: none;
      border-radius: 0;
    }
  }
</style>
</head>
<body>
<div class="print-bar"><button type="button">${esc(t('print.button'))}</button></div>
<header>
  <h1><img src="${BOERDI_LOGO_DATA_URL}" alt="" style="width:28px;height:28px;vertical-align:-6px;margin-right:6px;"/> ${esc(docTitle || typeLabel)}</h1>
  <span class="meta">${esc(t('print.meta', { date: today }))}</span>
</header>
<main>
  ${printMdToHtml(ohneTitelZeile(md, docTitle))}
</main>
<footer>${esc(t('print.footer', { date: today }))}</footer>
</body>
</html>`;

  const w = window.open('', '_blank', 'width=900,height=1100');
  if (!w) {
    alert(t('print.popupBlockedMaterial'));
    return;
  }
  w.document.open();
  w.document.write(html);
  w.document.close();
  verdrahteDruckknopf(w);
}
