/**
 * Was unter dem Baum steht (Plan 2026-12-24, UE-C): „Lücken“, „Nur in edu-sharing“ und „Genauer“ — zugeklappt,
 * mit Zahl. Ein Zustand der Zählung (gesperrt, nicht zustande, Filter unbekannt, keine Lücken) steht offen da.
 */
import { PFEIL, svgSymbol } from '../_baum/pfeil';
import { ebeneVon, elternTitel, liste, text, type Treffer, type Wlo, zahl, type Zeile } from './abgleich-daten';
import { el, fremd, link, type Umfeld } from './abgleich-dom';

/** Ein Abschnitt zum Aufklappen; `offen` merkt sich, wie die Person ihn ließ (Review U5, NIT 8). */
function abschnitt(was: string, titel: string, offen: Map<string, boolean>, ...inhalt: Node[]): HTMLDetailsElement {
  const d = el('details', `a__${was}`, el('summary', '', titel), ...inhalt);
  d.open = offen.get(was) ?? false;
  d.addEventListener('toggle', () => offen.set(was, d.open));
  return d;
}

export function hinweis(satz: string): HTMLParagraphElement {
  return el('p', 'a__hinweis', satz);
}

/** Eine Liste ohne Aufzählungszeichen (Safari mit VoiceOver nimmt ihr sonst die Rolle), rollt in sich. Ohne
 *  Link darin bekommt sie selbst den Fokus — sonst käme die Tastatur nicht an ihr Ende. */
function punkte(name: string, eintraege: HTMLLIElement[]): HTMLUListElement {
  const ul = el('ul', 'a__liste a__rollt', ...eintraege);
  ul.setAttribute('role', 'list');
  ul.setAttribute('aria-label', name);
  if (!ul.querySelector('a')) ul.tabIndex = 0;
  return ul;
}

/** Die Zählung (`daten.abdeckung`), oder `null`. */
export function zaehlung(daten: Record<string, unknown>): Record<string, unknown> | null {
  const ab = daten['abdeckung'];
  return typeof ab === 'object' && ab !== null ? (ab as Record<string, unknown>) : null;
}

const lueckeBis = (ab: Record<string, unknown>) => zahl(ab['luecke_bis']) || 2;

export function luecken(u: Umfeld, ab: Record<string, unknown>, zeilen: Zeile[], offen: Map<string, boolean>): HTMLElement {
  const { t } = u;
  const gezaehlt = zahl(ab['gezaehlt']);
  if (ab['filter_unaufgeloest'] === true) return hinweis(t.filterUnbekannt);
  if (ab['gesperrt'] === true) return hinweis(t.gesperrt);
  // Review U5, Befund 1: nichts gezählt heißt nicht „keine Lücken“
  if (!gezaehlt) return hinweis(t.nichtZustande);
  const ungezaehlt = zahl(ab['ungezaehlt']);
  const von = ungezaehlt ? t.gezaehltVon(gezaehlt, gezaehlt + ungezaehlt) : '';
  const alle = zeilen.filter((z) => z.abdeckung?.luecke === true);
  if (!alle.length) return hinweis(t.keineLuecken(lueckeBis(ab)) + (von && ` ${von}.`));
  const eltern = elternTitel(zeilen);
  const titel = t.luecken(alle.length);
  return abschnitt('luecken', titel + (von && ` · ${von}`), offen, punkte(titel, alle.map((z) => {
    // R3-c: ohne seinen Punkt ist ein Unterpunkt („Grundlagen“) in der Liste nicht zuzuordnen
    const name = eltern.has(z) ? `${eltern.get(z)} › ${text(z.titel)}` : text(z.titel);
    const li = el('li', 'a__punkt', fremd(name, 'a__name'), el('span', 'a__neben', ` · ${t.treffer(zahl(z.abdeckung?.total))}`));
    const top = liste<Treffer>(z.abdeckung?.top).filter((x) => text(x?.titel));
    if (top.length) {
      const p = el('p', 'a__neben', ` ${t.beispiele} `);
      top.forEach((x, i) => p.append(i ? ', ' : '', link(u, text(x.titel), x.url)));
      li.append(p);
    }
    return li;
  })));
}

export function nurDort(u: Umfeld, nur: Wlo[], gesamt: number, offen: Map<string, boolean>): HTMLElement {
  const { t } = u;
  const titel = t.nurInWlo(nur.length, gesamt);
  return abschnitt('nur', titel, offen, nur.length ? punkte(titel, nur.map((w) => {
    const ebene = ebeneVon(w.ebene);
    const mehr = [t.ebene(ebene), ebene > 1 && text(w.eltern_titel) ? t.unter(text(w.eltern_titel)) : '',
      typeof w.anzahl === 'number' ? t.inhalte(zahl(w.anzahl)) : ''].filter(Boolean).join(' · ');
    return el('li', 'a__punkt', link(u, text(w.titel), w.url), el('span', 'a__neben', ` · ${mehr}`));
  })) : hinweis(t.nurInWloLeer));
}

/** Wie gezählt wird — hinter „Genauer“, damit es nicht über jedem Abgleich steht. */
export function genauer(u: Umfeld, ab: Record<string, unknown> | null, zeilen: Zeile[], offen: Map<string, boolean>): HTMLElement {
  const { t } = u;
  const regeln = [t.direkt];
  if (ab && zahl(ab['gezaehlt'])) {
    regeln.push(t.lueckenHinweis(lueckeBis(ab)));
    if (zahl(ab['nur_bis_ebene'])) regeln.push(t.nurBisEbene(zahl(ab['nur_bis_ebene'])));
    if (zeilen.some((z) => z.abdeckung?.geraten?.length)) regeln.push(t.geratenHinweis);
  }
  const d = abschnitt('genauer', t.genauer, offen, ...regeln.map(hinweis));
  d.firstElementChild!.append(svgSymbol(PFEIL));             // Zusatztext wie im Upload: „Genauer ›“, kein Abschnitt
  return d;
}
