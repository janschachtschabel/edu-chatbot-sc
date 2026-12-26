/**
 * Die Teile des Strukturentwurfs als DOM (Paket BU-2; bis dahin das Template der Komponente,
 * Klassen und ARIA unverändert). Fremdtext steht immer als `textContent`; kein `innerHTML`, auch nicht
 * für die eigenen Symbole (Trusted Types, Querschnitts-Review Q-3).
 *
 * Bedienung: Knöpfe tragen `data-tat` (die Bearbeitung) und `data-fokus` (damit der Fokus nach dem
 * Neuzeichnen zurückfindet), Felder `data-feld`, Baumeinträge `data-id`. Das Element hört an einer
 * Stelle zu (`ui-strukturentwurf.element.ts`).
 *
 * Der Baum wird abgeglichen statt neu gebaut ({@link BaumZeichner}): ein Eintrag bleibt dasselbe
 * Element, solange es seinen Punkt gibt — sonst ersetzte der Fokus beim Mausdruck den Eintrag,
 * und der folgende Klick fiele ins Leere; Vorleser sagten den Eintrag nach jedem Aufklappen neu an.
 *
 * Plan 2026-12-15, TE-4: Auswahlfelder tragen `data-vorgabe` (Kopf, RE-13) bzw. `data-vokabular`
 * (Punkt) und nur Werte aus der Vokabular-Kopie (RE-12). Seit MS-1 (Plan 2026-12-16) ist jedes eine
 * Mehrfachauswahl: `<details>` mit der Zusammenfassung als `<summary>`, darin ein `<fieldset>` mit
 * Kästchen (bei langer Liste ein Filterfeld). Feldfehler stehen am Feld
 * (`aria-invalid` + `aria-describedby`), eine gesperrte Aktion sagt ihren Grund sichtbar (RE-13a).
 */
import type { EntwurfEintrag } from './entwurf-ansicht';
import { angaben as angabenVon, freitext } from './entwurf-export';
import { inhalteDesPunkts, nichtZugeordnet } from './entwurf-inhalte';
import { strukturHinweise } from './entwurf-pruefung';
import {
  beschreibung as beschreibungVon, BESCHREIBUNG_ZEICHEN, eigeneWerte, eigenerKurztitel, type EntwurfKnoten,
  KURZTITEL_ZEICHEN, kurztitelAus, rahmenWerte, schlagwortListe, TITEL_ZEICHEN, wirksameWerte,
} from './entwurf-regeln';
import { optionen, VOKABULAR_FELDER, type VokabularFeld } from './entwurf-vokabular';
import { PFEIL, SYMBOL, svgSymbol, UMBAU, type Zeichen } from './entwurf-symbole';
import type { EntwurfZustand } from './entwurf-zustand';

const P = 'ui-strukturentwurf';

/** Kennung im Shadow Root: `se-<block>-<teil>` wie zuvor. */
export type Kennung = (teil: string) => string;

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, klasse = '', text = ''): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  if (text) e.textContent = text;
  return e;
}

/** TV-8 (Review, NIT 12): Fremdtext (Titel, Beschreibung, Schlagworte) mit eigener Schreibrichtung. */
function fremd<K extends keyof HTMLElementTagNameMap>(tag: K, klasse: string, text: string): HTMLElementTagNameMap[K] {
  const e = el(tag, klasse, text);
  e.dir = 'auto';
  return e;
}

function knopf(text: string, tat: string, klasse = `${P}__knopf`): HTMLButtonElement {
  const b = el('button', klasse, text);
  b.type = 'button';
  b.dataset['tat'] = tat;
  b.dataset['fokus'] = tat;
  return b;
}

function symbol(zeichen: Zeichen): HTMLSpanElement {
  const s = el('span', 'bb-icon');
  s.append(svgSymbol(zeichen));                         // kein innerHTML (Trusted Types, Q-3)
  return s;
}

/** Gestaltung 2026-12-17: ein Knopf der Umbau-Leiste — Symbol, Name als `aria-label` und sichtbarer Hinweis
 *  (`data-hinweis`, gezeigt per Stilblatt bei Hover und Tastaturfokus). `mitWort`: das Wort steht im Knopf,
 *  auch schmal (Nutzer 25.12.: „+“ allein wurde für „Unterknoten“ gehalten). */
function umbauKnopf(text: string, tat: keyof typeof UMBAU, mitWort = false): HTMLButtonElement {
  const b = knopf('', tat, `${P}__knopf ${P}__umbau-knopf${mitWort ? ` ${P}__hinzu` : ''}`);
  const s = symbol(UMBAU[tat]);
  s.setAttribute('aria-hidden', 'true');
  b.append(s);
  b.dataset['hinweis'] = text;
  // der Name immer als `aria-label`: sonst zählte der sichtbare Hinweis (`::after`) beim Fokus zum Namen mit
  b.setAttribute('aria-label', text);
  if (mitWort) b.append(el('span', `${P}__wort`, text));
  return b;
}

/** Nur lesend: die Vorgaben der Wurzel als Text (ohne bekannte URI die Freitexte, Listen verbunden). */
function vorgabenText(z: EntwurfZustand): HTMLSpanElement[] {
  const t = z.texte;
  return VOKABULAR_FELDER.flatMap((feld) => {
    const werte = rahmenWerte(z.wurzel, feld);
    const text = werte.length ? z.labels(feld, werte).join(', ') : freitext(angabenVon(z.daten), feld);
    return text ? [el('span', '', `${t.vokabular[feld]}: ${text}`)] : [];
  });
}

/** Ab so vielen Einträgen bekommt eine Mehrfachauswahl ein Filterfeld (Fach: rund 70). */
const FILTER_AB = 20;

/** MS-1: eine Mehrfachauswahl für ein Vokabular — aufklappbar (`<details>`, die Zusammenfassung `kurz`
 *  sichtbar), darin Kästchen. Nur Werte aus der Vokabular-Kopie (Nutzer 15.12., TV-5); ein bekannter
 *  gewählter Wert außerhalb der Liste (ein Hochschulfach) steht als eigener Eintrag vorn (TV-8, Review
 *  MINOR 4) und bleibt es auch abgewählt (der Zustand merkt ihn). Ob sie offen ist und was im Filter
 *  steht, merkt sich der Zustand (das Element zeichnet neu); Esc klappt sie zu und schließt nicht das
 *  Chat-Fenster. `hinweis`: am Punkt ohne eigene Wahl die Kennung des Hinweises „wie Vorgabe“ — die
 *  gewählten Kästchen sind die Vorgabe und sagen es. */
function mehrfach(z: EntwurfZustand, art: 'vorgabe' | 'vokabular', feld: VokabularFeld, werte: readonly string[],
                  kurz: string, hinweis = '', ...zusatz: Node[]): HTMLDetailsElement {
  const t = z.texte;
  const name = t.vokabular[feld];
  // MS-Fix (Review NIT 8): am Punkt je Punkt — Aufklappen und Filter wandern nicht zum nächsten
  const schluessel = `${art}-${feld}${art === 'vokabular' ? z.aktiv?.knoten.key : ''}`;
  const auf = el('details', `${P}__mehrfach`);
  auf.open = z.auswahlOffen.has(schluessel);
  auf.addEventListener('toggle', () => {
    const neu = new Set(z.auswahlOffen);
    if (auf.open) neu.add(schluessel);
    else neu.delete(schluessel);
    z.auswahlOffen = neu;
  });
  const kopf = el('summary', '', `${name}: ${kurz}`);
  kopf.dataset['fokus'] = schluessel;
  const gruppe = el('fieldset');
  gruppe.dataset[art] = feld;
  // MS-Fix (Review MAJOR 1): das Element rollt die neu gebaute Liste dorthin zurück, wo sie stand
  gruppe.dataset['rollen'] = schluessel;
  if (hinweis) gruppe.setAttribute('aria-describedby', hinweis);    // MS-Fix (Review MINOR 4)
  gruppe.append(el('legend', `${P}__ansage`, name), ...zusatz);
  const liste = optionen(feld);
  // MS-Fix (Review MINOR 5): fremde Fächer aus den Daten bleiben auch abgewählt stehen (MS-Fix2: ohne den
  // Zustand zu verändern — `eingaben()` bildet sie)
  const neben = new Set<string>(feld === 'fach' ? z.fremdeFaecher : []);
  for (const u of werte) if (!liste.some((o) => o.uri === u)) neben.add(u);
  const fremde = [...neben];
  const namen = z.labels(feld, fremde);
  const eintraege = [...fremde.map((uri, i) => ({ uri, label: namen[i] })), ...liste];
  const wahl = eintraege.map(({ uri, label }) => {
    const zeile = el('label', `${P}__wahl`);
    const kaestchen = el('input');
    kaestchen.type = 'checkbox';
    kaestchen.value = uri;
    kaestchen.checked = werte.includes(uri);
    kaestchen.dataset['fokus'] = `${schluessel}-${uri}`;
    // MS-Fix (Review MINOR 3): ohne eigene Wahl sind die gewählten die Vorgabe
    zeile.append(kaestchen, hinweis && kaestchen.checked ? `${label} (${t.wieOben})` : label);
    return zeile;
  });
  if (liste.length > FILTER_AB) {
    const filter = el('input', `${P}__filter`);
    filter.type = 'search';
    filter.dir = 'auto';
    filter.setAttribute('aria-label', t.filter(name));
    // MS-Fix2 (Review MINOR 6): sichtbarer Hinweis; Treffer sagt die Statuszeile an — nur beim Tippen,
    // nicht beim Neuzeichnen (sonst doppelt)
    filter.placeholder = t.filter(name);
    filter.dataset['fokus'] = `${schluessel}-filter`;
    filter.value = z.auswahlFilter.get(schluessel) ?? '';
    const keine = el('p', '', t.keineTreffer);
    let zuletzt = -1;
    const filtern = (): number => {
      z.auswahlFilter.set(schluessel, filter.value);
      const suche = filter.value.trim().toLocaleLowerCase();
      for (const w of wahl) w.hidden = !!suche && !(w.textContent ?? '').toLocaleLowerCase().includes(suche);
      const treffer = wahl.filter((w) => !w.hidden).length;
      keine.hidden = treffer > 0;
      return treffer;
    };
    filter.addEventListener('input', () => {
      const treffer = filtern();
      if (treffer === zuletzt) return;
      zuletzt = treffer;
      z.sagen(treffer ? t.treffer(treffer) : t.keineTreffer);
    });
    zuletzt = filtern();
    gruppe.append(filter, keine);
  }
  gruppe.append(...wahl);
  auf.append(kopf, gruppe);
  auf.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !auf.open) return;
    if (e.isComposing || e.keyCode === 229) return e.stopPropagation(); // gehört der Eingabemethode
    e.preventDefault();
    e.stopPropagation();
    auf.open = false;
    kopf.focus();
  });
  return auf;
}

/** Gestaltung 2026-12-17: so viele Werte nennt die Zusammenfassung der Vorgaben, der Rest als „+n“. */
const VORGABEN_ZEIGEN = 2;

/** Die Zusammenfassung der Vorgaben: je Feld seine Werte, die Felder mit „ · “ getrennt („Physik ·
 *  Sekundarstufe I“); hat ein Feld mehrere und sind es zusammen mehr als {@link VORGABEN_ZEIGEN}, gekürzt —
 *  die Trennung je Feld bleibt („Physik · Sekundarstufe I +1“, „Physik, Chemie +2“). */
function vorgabenKurz(z: EntwurfZustand): string {
  const felder = VOKABULAR_FELDER.map((f) => z.labels(f, rahmenWerte(z.wurzel, f))).filter((l) => l.length);
  const alle = felder.flat().length;
  if (!alle) return z.texte.vorgabenKeine;
  if (felder.every((l) => l.length === 1) || alle <= VORGABEN_ZEIGEN) return felder.map((l) => l.join(', ')).join(' · ');
  let rest = VORGABEN_ZEIGEN;
  const gezeigt = felder.flatMap((l) => {
    const teil = l.slice(0, rest);
    rest -= teil.length;
    return teil.length ? [teil.join(', ')] : [];
  });
  return `${gezeigt.join(' · ')} +${alle - VORGABEN_ZEIGEN}`;
}

/** Ein zugeklappter Bereich, dessen Offen-Zustand der Zustand hält (das Element zeichnet neu). */
function bereich(klasse: string, offen: boolean, merken: (auf: boolean) => void, fokus: string,
                 ...kopf: (Node | string)[]): HTMLDetailsElement {
  const auf = el('details', klasse);
  auf.open = offen;
  auf.addEventListener('toggle', () => merken(auf.open));
  const summary = el('summary');
  summary.dataset['fokus'] = fokus;
  summary.append(...kopf);
  auf.append(summary);
  return auf;
}

/** RE-13: der Vorgaben-Kopf — Fach, Bildungsstufe, Zielgruppe für alle Punkte ohne eigenen Wert. Seit der
 *  Gestaltung 2026-12-17 ein zugeklappter Bereich unter dem Baum, die Zusammenfassung im `summary`. */
export function vorgaben(z: EntwurfZustand): Node[] {
  if (z.nurLesen) return [];
  const t = z.texte;
  const auf = bereich(`${P}__vorgaben-box`, z.vorgabenOffen, (o) => { z.vorgabenOffen = o; }, 'vorgaben',
    // Review-Befund 4: die Werte (auch Freitext) isoliert, in eigener Schreibrichtung
    `${t.vorgaben}: `, el('bdi', '', vorgabenKurz(z)));
  const box = el('div', `${P}__vorgaben`);
  box.setAttribute('role', 'group');
  box.setAttribute('aria-label', t.vorgaben);
  box.append(...VOKABULAR_FELDER.map((feld) => {
    const werte = rahmenWerte(z.wurzel, feld);
    return mehrfach(z, 'vorgabe', feld, werte, werte.length ? z.labels(feld, werte).join(', ') : t.keineVorgabe);
  }));
  auf.append(box);
  return [auf];
}

/** TE-4: die Hinweise der Übernahme aus der Redaktion (gekürzte Texte, entfernte Werte …). */
function uebernahmeHinweise(z: EntwurfZustand): HTMLElement {
  const box = el('div', `${P}__hinweis`);
  const ul = el('ul');
  for (const h of z.uebernahmeHinweise) ul.append(el('li', '', h));
  box.append(el('p', '', z.texte.uebernahmeHinweise), ul);
  return box;
}

/** Leseansicht: Kurztitel und die wirksamen Vokabularwerte eines Punkts. */
function punktAngaben(z: EntwurfZustand, knoten: EntwurfKnoten): HTMLParagraphElement[] {
  const t = z.texte;
  const aus: HTMLParagraphElement[] = [];
  const kurz = eigenerKurztitel(knoten);
  if (kurz) {
    // TV-8 (Review 2, NIT 10): Fremdtext isoliert — ein Kurztitel von rechts nach links verdreht die Zeile nicht
    const zeile = el('p', `${P}__neben`, `${t.kurztitel}: `);
    const bdi = el('bdi', '', kurz);
    zeile.append(bdi);
    aus.push(zeile);
  }
  for (const feld of VOKABULAR_FELDER) {
    const werte = wirksameWerte(knoten, z.wurzel, feld);
    if (werte.length) aus.push(el('p', `${P}__neben`, `${t.vokabular[feld]}: ${z.labels(feld, werte).join(', ')}`));
  }
  return aus;
}

/** Kopf, Angaben, Kürzungshinweis und „Alles auf-/zuklappen“ — alles vor dem Baum. */
export function vorDemBaum(z: EntwurfZustand, k: Kennung): Node[] {
  const t = z.texte;
  const d = angabenVon(z.daten);
  const kopf = el('h3', `${P}__kopf`);
  kopf.id = k('kopf');
  const icon = symbol(SYMBOL);
  icon.setAttribute('aria-hidden', 'true');
  kopf.append(icon, el('span', `${P}__marke`, t.marke[d.quelle ?? 'ki'] ?? ''), ' ', fremd('span', '', z.wurzel.title));
  const angaben = el('p', `${P}__neben ${P}__angaben`);
  // TE-4: nur lesend die Vorgaben als Text — bearbeitbar stehen sie im Vorgaben-Kopf darunter
  if (z.nurLesen) angaben.append(...vorgabenText(z));
  angaben.append(el('span', '', t.punkte(z.zahl)));
  const teile: Node[] = [kopf, angaben];
  if (z.uebernahmeHinweise.length) teile.push(uebernahmeHinweise(z));
  // Review N3, NIT 10: aus Materialien (`ki`) kürzt nur die Zahl der Inhalte
  const gekuerzt = d.quelle === 'ordner' ? t.gekuerztOrdner : d.quelle === 'ki' ? t.gekuerztInhalte : t.gekuerzt;
  if (d.gekuerzt) teile.push(el('p', `${P}__hinweis`, gekuerzt));
  if (z.struktur.length && z.hatKinder) {
    teile.push(knopf(z.allesOffen ? t.allesZu : t.allesAuf, 'alles', `${P}__knopf ${P}__alles`));
  }
  return teile;
}

/** R4: Hinweise nach dem Leitfaden — zugeklappt, nach jeder Bearbeitung neu gerechnet; ob der
 *  Abschnitt offen ist, merkt sich der Zustand (das Element zeichnet neu). */
function hinweise(z: EntwurfZustand): Node[] {
  const liste = strukturHinweise(z.struktur);
  if (!liste.length) return [];
  const t = z.texte;
  const abschnitt = el('details', `${P}__hinweise`);
  abschnitt.open = z.hinweiseOffen;
  abschnitt.addEventListener('toggle', () => { z.hinweiseOffen = abschnitt.open; });
  const ul = el('ul');
  for (const h of liste) ul.append(el('li', '', t.strukturHinweis(h)));
  // Querschnitts-Review, Befund 5: die Überschrift zählt ALLE Hinweise, auch die nicht gezeigten
  const letzter = liste.at(-1);
  const gesamt = letzter?.code === 'weitere' ? liste.length - 1 + letzter.anzahl : liste.length;
  const kopf = el('summary', '', t.hinweiseTitel(gesamt));
  kopf.dataset['fokus'] = 'hinweise';                   // der Fokus findet nach dem Neuzeichnen zurück
  abschnitt.append(kopf, ul);
  return [abschnitt];
}

/** Gestaltung 2026-12-17: unter Leiste, „Knoten bearbeiten“ und Vorgaben — die nicht zugeordneten Inhalte
 *  und die Hinweise zur Struktur (beide zugeklappt). */
export function unterDemBaum(z: EntwurfZustand): Node[] {
  return [...nichtZugeordnet(z), ...hinweise(z)];
}

/** Leer-Hinweis, Statuszeile und Umbau-Leiste bzw. Leseansicht des aktiven Punkts. */
export function nachDemBaum(z: EntwurfZustand, k: Kennung): Node[] {
  const t = z.texte;
  const teile: Node[] = [];
  if (!z.struktur.length) teile.push(el('p', `${P}__leer`, t.leer));
  if (z.status) {
    const s = el('p', `${P}__status`, z.status);
    s.tabIndex = -1;
    s.dataset['fokus'] = 'status';
    s.dataset['stand'] = '';
    teile.push(s);
  }
  const a = z.aktiv;
  if (!z.nurLesen && a) {
    // Gestaltung 2026-12-17: direkt unter dem Baum, bezogen auf den markierten Knoten (sein Name steht im
    // Gruppennamen und in „Knoten bearbeiten“ darunter); die Breite misst der Rahmen (Container). Zuerst
    // Hinzufügen mit Wort, dann die Symbole — breit in einer Zeile, sonst untereinander
    const rahmen = el('div', `${P}__umbau`);
    const leiste = el('div', `${P}__aktionen`);
    leiste.setAttribute('role', 'group');
    leiste.setAttribute('aria-label', t.bearbeiten(a.knoten.title));
    // Review U2, Befund 10/14: der Fokus bleibt am Knopf; die Tasten gelten im Baum (Hinweis unten).
    const hinzu = el('div', `${P}__umbau-zeile`);
    hinzu.append(umbauKnopf(t.unterpunkt, 'kind', true), umbauKnopf(t.danach, 'danach', true));
    const umbau = el('div', `${P}__umbau-zeile`);
    umbau.append(umbauKnopf(t.hoch, 'hoch'), umbauKnopf(t.runter, 'runter'), umbauKnopf(t.ein, 'ein'), umbauKnopf(t.aus, 'aus'),
      umbauKnopf(t.loeschen, 'loeschen'), umbauKnopf(t.rueckgaengig, 'rueckgaengig'));
    leiste.append(hinzu, umbau);
    rahmen.append(leiste);
    // angesagt hat ihn schon die Statuszeile
    if (z.ablehnung) {
      rahmen.classList.add(`${P}__umbau--grund`);
      rahmen.append(el('p', `${P}__fehler`, z.ablehnung));
    }
    teile.push(rahmen);
  } else if (!z.nurLesen) {
    const leiste = el('div', `${P}__aktionen`);
    const erster = knopf(t.ersterPunkt, 'erster');
    erster.id = k('erster');
    leiste.append(erster);
    if (z.kannZurueck) leiste.append(knopf(t.rueckgaengig, 'rueckgaengig'));
    teile.push(leiste);
  } else if (a) {
    const lesen = el('div', `${P}__details ${P}__details--lesen`);
    const text = beschreibungVon(a.knoten);
    lesen.append(fremd('p', `${P}__ziel`, a.knoten.title), text ? fremd('p', '', text) : el('p', '', t.keineBeschreibung));
    const kw = schlagwortListe(a.knoten);
    if (kw.length) {
      const zeile = el('p', `${P}__neben`, `${t.schlagworte}: `);
      zeile.append(fremd('span', '', kw.join(', ')));
      lesen.append(zeile);
    }
    lesen.append(...punktAngaben(z, a.knoten), ...inhalteDesPunkts(z, a.knoten));
    teile.push(lesen);
  }
  return teile;
}

function feld_(beschriftung: string, eingabe: HTMLInputElement | HTMLTextAreaElement,
                ...mehr: Node[]): HTMLLabelElement {
  const l = el('label', `${P}__feld`);
  l.append(el('span', '', beschriftung), eingabe, ...mehr);
  return l;
}

/** Das Detailfeld des aktiven Punkts — nur bearbeitbar. Seit der Gestaltung 2026-12-17 im zugeklappten
 *  Bereich „Knoten bearbeiten: <Titel>“ unter der Leiste: Titel, Kurztitel, Beschreibung, Schlagworte, dann
 *  Fach/Bildungsstufe/Zielgruppe (selbst zugeklappt) und die Inhalte des Knotens. */
export function details(z: EntwurfZustand, k: Kennung): Node[] {
  const a = z.aktiv;
  if (z.nurLesen || !a) return [];
  const t = z.texte;
  const auf = bereich(`${P}__bearbeiten`, z.bearbeitenOffen, (o) => { z.bearbeitenOffen = o; }, 'bearbeiten',
    t.knotenBearbeiten, fremd('span', `${P}__ziel`, a.knoten.title));
  const box = el('div', `${P}__details`);
  box.setAttribute('role', 'group');
  box.setAttribute('aria-label', t.details(a.knoten.title));
  // TV-8 (Review 2, NIT 10): Eingaben in eigener Schreibrichtung wie ihr Text in der Leseansicht
  const titel = el('input');
  titel.dir = 'auto';
  titel.type = 'text';
  titel.id = k('titel');
  titel.value = a.knoten.title;
  titel.maxLength = TITEL_ZEICHEN;
  titel.dataset['feld'] = 'titel';
  const beschreibung = el('textarea');
  beschreibung.dir = 'auto';
  beschreibung.rows = 2;
  beschreibung.value = beschreibungVon(a.knoten);
  beschreibung.maxLength = BESCHREIBUNG_ZEICHEN;
  beschreibung.dataset['feld'] = 'beschreibung';
  beschreibung.dataset['fokus'] = 'beschreibung';
  const kw = el('input');
  kw.dir = 'auto';
  kw.type = 'text';
  kw.value = z.kwText ?? schlagwortListe(a.knoten).join(', ');
  kw.setAttribute('aria-describedby', k('kw-hinweis'));
  kw.dataset['feld'] = 'keywords';
  kw.dataset['fokus'] = 'keywords';
  const hinweis = el('span', `${P}__neben`, t.kwHinweis);
  hinweis.id = k('kw-hinweis');
  // TE-4 (RE-13a): Titelfehler am Feld; Kurztitel nach den Schlagworten (der Platzhalter zeigt den
  // abgeleiteten), dann je Vokabular „wie Vorgabe“ oder ein eigener Wert
  const fehler = el('span', `${P}__fehler`, t.titelFehlt);
  fehler.id = k('titel-fehler');
  const kurz = el('input');
  kurz.dir = 'auto';
  kurz.type = 'text';
  kurz.value = eigenerKurztitel(a.knoten);
  kurz.maxLength = KURZTITEL_ZEICHEN;
  kurz.setAttribute('aria-describedby', k('kurztitel-hinweis'));
  kurz.dataset['feld'] = 'kurztitel';
  kurz.dataset['fokus'] = 'kurztitel';
  const kurzHinweis = el('span', `${P}__neben`, t.kurztitelHinweis);
  kurzHinweis.id = k('kurztitel-hinweis');
  // MS-1: „wie Vorgabe“ (keine eigene Wahl) zeigt die Vorgaben gewählt und sagt es; eigene Werte setzt
  // „Wie die Vorgaben“ zurück
  const vokabular = VOKABULAR_FELDER.map((f) => {
    const oben = rahmenWerte(z.wurzel, f);
    const eigene = eigeneWerte(a.knoten, z.wurzel, f);
    const kurz = eigene.length ? z.labels(f, eigene).join(', ')
      : t.wieObenMit(oben.length ? z.labels(f, oben).join(', ') : t.vorgabenKeine);
    const hinweis = eigene.length ? '' : k(`wie-oben-${f}`);
    let zusatz: HTMLElement = el('p', `${P}__neben`, t.wieObenHinweis);
    zusatz.id = hinweis;
    if (eigene.length) {
      zusatz = knopf(t.wieDieVorgaben, 'wie-oben');
      zusatz.dataset['wieoben'] = f;
      zusatz.dataset['fokus'] = `wie-oben-${f}`;
    }
    return mehrfach(z, 'vokabular', f, wirksameWerte(a.knoten, z.wurzel, f), kurz, hinweis, zusatz);
  });
  const eigen = VOKABULAR_FELDER.filter((f) => eigeneWerte(a.knoten, z.wurzel, f).length).map((f) => t.vokabular[f]);
  const werte = bereich(`${P}__vokabular`, z.vokabularOffen, (o) => { z.vokabularOffen = o; }, 'vokabular',
    `${t.vokabularGruppe}: ${eigen.length ? t.eigeneWahl(eigen.join(', ')) : t.wieOben}`);
  werte.append(...vokabular);
  box.append(feld_(t.titel, titel, fehler), feld_(t.kurztitel, kurz, kurzHinweis), feld_(t.beschreibung, beschreibung),
    feld_(t.keywords, kw, hinweis), werte, ...inhalteDesPunkts(z, a.knoten));
  // Nutzer 25.12.: ein eigener Abschluss für den Knoten — sonst wurde „Übernehmen“ (der ganze Entwurf) dafür
  // gehalten, und der Entwurf war zu. Gespeichert wird nichts: jede Eingabe gilt sofort
  const fertig = el('div', `${P}__fertig`);
  fertig.append(knopf(t.fertig, 'fertig'), el('span', `${P}__neben`, t.giltSofort));
  box.append(fertig);
  auf.append(box);
  aktualisiereDetails(auf, z, k);
  return [auf];
}

/** Was sich im Detailfeld beim Tippen ändert, ohne dass es neu gebaut wird: Titel in der Zusammenfassung
 *  und im Gruppennamen, Titelfehler und der Platzhalter des Kurztitels (folgt dem Titel). */
export function aktualisiereDetails(box: Element, z: EntwurfZustand, k: Kennung): void {
  const a = z.aktiv;
  if (!a) return;
  const ziel = box.querySelector('summary')?.querySelector(`.${P}__ziel`);
  if (ziel && ziel.textContent !== a.knoten.title) ziel.textContent = a.knoten.title;
  box.querySelector('[role="group"]')?.setAttribute('aria-label', z.texte.details(a.knoten.title));
  const titel = box.querySelector<HTMLInputElement>('[data-feld="titel"]');
  const fehler = box.querySelector<HTMLElement>(`#${k('titel-fehler')}`);
  const leer = !a.knoten.title.trim();
  if (titel) {
    if (leer) {
      titel.setAttribute('aria-invalid', 'true');
      titel.setAttribute('aria-describedby', k('titel-fehler'));
    } else {
      titel.removeAttribute('aria-invalid');
      titel.removeAttribute('aria-describedby');
    }
  }
  if (fehler) fehler.hidden = !leer;
  const kurz = box.querySelector<HTMLInputElement>('[data-feld="kurztitel"]');
  if (kurz) kurz.placeholder = kurztitelAus(a.knoten.title.replace(/\s+/g, ' ').trim());
}

/** Bedienhinweis und Abschluss (Übernehmen, große Ansicht, Herunterladen). `gross`: gibt es die
 *  große Bearbeitungsansicht (`host.grosseAnsichtMoeglich()`)? */
export function abschluss(z: EntwurfZustand, beschaeftigt: boolean, k: Kennung, gross = false): Node[] {
  const t = z.texte;
  const teile: Node[] = [];
  if (!z.nurLesen) teile.push(el('p', `${P}__hinweis`, t.hinweis));
  const ende = el('div', `${P}__abschluss`);
  if (!z.nurLesen) {
    const haupt = knopf(t.uebernehmen, 'uebernehmen', `${P}__knopf ${P}__knopf--haupt`);
    // RE-13a: gesperrt mit sichtbarem Grund (Punkte ohne Titel, zu groß)
    const leer = z.leereTitel.length;
    if (beschaeftigt || z.gesperrt) haupt.setAttribute('aria-disabled', 'true');
    if (leer) {
      const grund = el('p', `${P}__fehler`, t.gesperrt(leer));
      grund.id = k('gesperrt');
      haupt.setAttribute('aria-describedby', grund.id);
      teile.push(grund);
    }
    if (z.zuGross) {
      // TV-8 (Review 2, MINOR 5): über dem Deckel lehnte der Server ab — der Grund steht hier
      const grund = el('p', `${P}__fehler`, t.zuGross);
      grund.id = k('zu-gross');
      haupt.setAttribute('aria-describedby', [haupt.getAttribute('aria-describedby'), grund.id].filter(Boolean).join(' '));
      teile.push(grund);
    }
    ende.append(haupt);
    if (gross && !z.zuGross) ende.append(knopf(t.grosseAnsicht, 'gross'));
  }
  ende.append(knopf(t.json, 'json'), knopf(t.markdown, 'md'));
  teile.push(ende);
  return teile;
}

/** Zahlen neben dem Titel: Vorsatz der Element-Kennung und Text (leer: steht nicht da). */
type Zahlen = readonly (readonly [art: string, text: string])[];

/** Gleicht den Baum mit der Ansicht ab: Einträge bleiben dieselben Elemente je Punkt. */
export class BaumZeichner {
  private readonly eintraege = new Map<string, HTMLLIElement>();
  /** TV-8 (Review 2, MINOR 4): was ein Eintrag zuletzt zeigte — gleich: nichts anfassen (beim Tippen
   *  ändert sich nur eine Zeile von bis zu 250). */
  private readonly gezeigt = new WeakMap<HTMLLIElement, string>();

  constructor(readonly wurzel: HTMLUListElement) {}

  zeichne(z: EntwurfZustand, k: Kennung): void {
    const aktiv = z.aktiv?.knoten.key ?? null;
    const gesehen = new Set<string>();
    this.liste(this.wurzel, z.baum, z, k, aktiv, gesehen);
    for (const id of [...this.eintraege.keys()]) if (!gesehen.has(id)) this.eintraege.delete(id);
  }

  /** Nur den aktiven Eintrag umsetzen (beim Fokus): nichts wird ersetzt. */
  markiere(aktiv: string | null): void {
    for (const [id, li] of this.eintraege) {
      li.tabIndex = id === aktiv ? 0 : -1;
      li.setAttribute('aria-selected', String(id === aktiv));
    }
  }

  private liste(ul: HTMLUListElement, liste: readonly EntwurfEintrag[], z: EntwurfZustand, k: Kennung,
                aktiv: string | null, gesehen: Set<string>): void {
    liste.forEach((e, i) => {
      gesehen.add(e.knoten.key);
      const li = this.eintrag(e, z, k, aktiv, gesehen);
      const jetzt = ul.children[i] ?? null;
      if (jetzt !== li) ul.insertBefore(li, jetzt);
    });
    while (ul.children.length > liste.length) ul.lastElementChild?.remove();
  }

  private eintrag(e: EntwurfEintrag, z: EntwurfZustand, k: Kennung, aktiv: string | null,
                  gesehen: Set<string>): HTMLLIElement {
    const id = e.knoten.key;
    let li = this.eintraege.get(id);
    if (!li) {
      li = el('li', `${P}__eintrag`);
      li.setAttribute('role', 'treeitem');
      li.dataset['id'] = id;
      this.eintraege.set(id, li);
    }
    const { quelle } = angabenVon(z.daten);
    // Zahlen, die den Punkt beschreiben: Inhalte in edu-sharing (EF-C, auch 0), eigene Dateien (TG-3f)
    const anzahl = z.knoten[id]?.inhalte_anzahl;
    const dateien = e.knoten.contents?.length;
    const offen = e.aufklappbar && z.istOffen(e);
    const zahlen: Zahlen = [
      ['a', anzahl === undefined ? '' : z.texte.materialien(anzahl)],
      ['d', dateien ? z.texte[quelle === 'ordner' ? 'dateien' : anzahl === undefined ? 'materialien' : 'zugeordnet'](dateien) : ''],
    ];
    const inhalt = JSON.stringify([k(`k-${id}`), e.knoten.title, e.ebene, e.setsize, e.posinset, e.aufklappbar, offen,
      zahlen]);
    if (this.gezeigt.get(li) !== inhalt) {
      this.gezeigt.set(li, inhalt);
      this.zeile(li, e, k, offen, zahlen);
    }
    // die Markierung setzt auch `markiere` — sie gehört nicht zum gemerkten Inhalt
    const tab = id === aktiv ? 0 : -1;
    if (li.getAttribute('tabindex') !== String(tab)) li.tabIndex = tab;   // ohne Attribut nicht fokussierbar
    if (li.getAttribute('aria-selected') !== String(id === aktiv)) li.setAttribute('aria-selected', String(id === aktiv));
    // Direkt unter dem Eintrag (nicht per `:scope`-Selektor — den werten nicht alle Umgebungen aus).
    let gruppe = [...li.children].find((c): c is HTMLUListElement => c.tagName === 'UL');
    if (e.kinder.length) {
      if (!gruppe) {
        gruppe = el('ul', `${P}__gruppe`);
        gruppe.setAttribute('role', 'group');
        li.append(gruppe);
      }
      this.liste(gruppe, e.kinder, z, k, aktiv, gesehen);
    } else {
      gruppe?.remove();
    }
    return li;
  }

  private zeile(li: HTMLLIElement, e: EntwurfEintrag, k: Kennung, offen: boolean, zahlen: Zahlen): void {
    const id = e.knoten.key;
    li.id = k(`k-${id}`);
    li.setAttribute('aria-labelledby', k(`n-${id}`));
    li.setAttribute('aria-level', String(e.ebene));
    li.setAttribute('aria-setsize', String(e.setsize));
    li.setAttribute('aria-posinset', String(e.posinset));
    if (e.aufklappbar) li.setAttribute('aria-expanded', String(offen));
    else li.removeAttribute('aria-expanded');
    const zeile = el('span', `${P}__zeile`);
    const pfeil = el('span', `${P}__pfeil${offen ? ` ${P}__pfeil--offen` : ''}`);
    pfeil.setAttribute('aria-hidden', 'true');
    if (e.aufklappbar) pfeil.append(symbol(PFEIL));
    const titel = fremd('span', `${P}__titel`, e.knoten.title);
    titel.id = k(`n-${id}`);
    const text = el('span', `${P}__text`);
    text.append(titel);
    zeile.append(pfeil, text);
    // Plan 2026-11-16, TG-3f: nur die Zahl; die Namen zeigt der gewählte Punkt aufklappbar (N3)
    const neben = zahlen.filter(([, text]) => text).map(([art, text]) => {
      const zahl = el('span', `${P}__neben`, text);
      zahl.id = k(`${art}-${id}`);
      return zahl;
    });
    text.append(...neben);
    if (neben.length) li.setAttribute('aria-describedby', neben.map((n) => n.id).join(' '));
    else li.removeAttribute('aria-describedby');
    const alt = li.firstElementChild;
    if (alt && alt.tagName !== 'UL') li.replaceChild(zeile, alt);
    else li.prepend(zeile);
  }
}
