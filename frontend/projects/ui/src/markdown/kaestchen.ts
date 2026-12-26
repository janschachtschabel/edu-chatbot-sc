/**
 * Kästchen zum Ankreuzen (`- [ ] Antwort`, `| [ ] |`) — Nutzermeldung 2026-12-26.
 *
 * DOMPurify verwirft jedes Formularelement aus dem Modelltext, auch die Kästchen einer
 * GFM-Aufgabenliste. Der Filter bleibt so streng: marked schreibt statt des `<input>` einen
 * Platzhalter mit Nonce, und erst nach der Bereinigung setzt dieser Code eigene Kästchen ein —
 * ohne Namen, Wert und Formular, also nichts, was abgeschickt werden könnte.
 */
import { Renderer } from 'marked';

const _platzhalter = (nonce: string, an: boolean): string => `@@KASTEN-${nonce}-${an ? 1 : 0}@@`;

/** marked-Renderer, der Kästchen als Platzhalter schreibt. */
export function kaestchenRenderer(nonce: string): Renderer {
  const r = new Renderer();
  r.checkbox = (an: boolean) => _platzhalter(nonce, an);
  // marked verliert das Kästchen, wenn ein Punkt mit Leerzeilen-Abstand mit Auszeichnung beginnt
  // (`- [ ] **A**`) — dann hier ergänzen.
  r.listitem = (text: string, aufgabe: boolean, an: boolean) => {
    const fehlt = aufgabe && !/^(?:<p>)?@@KASTEN-/.test(text);
    return `<li>${fehlt ? text.replace(/^(<p>)?/, `$1${_platzhalter(nonce, an)} `) : text}</li>\n`;
  };
  return r;
}

const BLOCK = 'ul, ol, p, pre, table, blockquote, div, h1, h2, h3, h4, h5, h6, hr';

function _kasten(an: boolean): HTMLInputElement {
  const k = document.createElement('input');
  k.type = 'checkbox';
  // Attribut statt Eigenschaft: das Ergebnis wird wieder zu HTML-Text
  if (an) k.setAttribute('checked', '');
  return k;
}

/** Setzt die Kästchen in das bereinigte HTML ein: in Listen mit dem Text als Beschriftung (ein
 *  Klick auf den Text kreuzt an), in Tabellenzellen, die nur aus `[ ]`/`[x]` bestehen. */
export function kaestchenEinsetzen(html: string, nonce: string): string {
  const kennung = `@@KASTEN-${nonce}-`;
  if (!html.includes(kennung) && !/<td[^>]*>\s*\[[ xX]\]\s*<\/td>/.test(html)) return html;
  const tmp = document.createElement('div');
  tmp.innerHTML = html;

  const texte: Text[] = [];
  const gang = document.createTreeWalker(tmp, NodeFilter.SHOW_TEXT);
  while (gang.nextNode()) {
    if ((gang.currentNode as Text).data.includes(kennung)) texte.push(gang.currentNode as Text);
  }
  for (const text of texte) {
    const an = text.data.includes(_platzhalter(nonce, true));
    text.data = text.data.replace(_platzhalter(nonce, an), '').replace(/^\s+/, '');
    const label = document.createElement('label');
    label.className = 'bb-kasten';
    text.before(label);
    label.append(_kasten(an));
    const inhalt = document.createElement('span');
    label.append(inhalt);
    let knoten: ChildNode | null = label.nextSibling;
    while (knoten && !(knoten instanceof Element && knoten.matches(BLOCK))) {
      const naechster: ChildNode | null = knoten.nextSibling;
      inhalt.append(knoten);
      knoten = naechster;
    }
    label.closest('li')?.classList.add('bb-kasten-punkt');
  }

  tmp.querySelectorAll('td').forEach((td) => {
    const m = /^\s*\[([ xX])\]\s*$/.exec(td.textContent ?? '');
    if (!m || td.children.length) return;
    const kasten = _kasten(m[1] !== ' ');
    kasten.className = 'bb-kasten-zelle';
    kasten.setAttribute('aria-label', _zellenName(td));
    td.replaceChildren(kasten);
  });
  return tmp.innerHTML;
}

/** „Zeilentext – Spaltenkopf“: der Name eines Kästchens in einer Tabelle. */
function _zellenName(td: HTMLTableCellElement): string {
  const zeile = td.parentElement as HTMLTableRowElement;
  const texte = (z?: HTMLTableRowElement | null) =>
    [...(z?.cells ?? [])].map((c) => (c.textContent ?? '').replaceAll('↗', ''));
  return kastenName(texte(zeile), texte(td.closest('table')?.querySelector('tr')), td.cellIndex, zeile.sectionRowIndex + 1);
}

/** Name aus der ersten Zelle mit Text und dem Spaltenkopf. Gibt die Zeile keinen Text her, zählt
 *  ihre Nummer mit — so heißen keine zwei Kästchen gleich und keines ist namenlos. */
export function kastenName(zellen: string[], kopf: string[], spalte: number, nummer: number): string {
  const text = zellen.map((z) => z.trim()).find((z) => z && !/^\[[ xX]\]$/.test(z));
  const spaltenkopf = (kopf[spalte] ?? '').trim();
  return (text ? [text, spaltenkopf] : [spaltenkopf, String(nummer)]).filter(Boolean).join(' – ');
}
