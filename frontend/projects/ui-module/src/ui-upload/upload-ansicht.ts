/**
 * Darstellung von `<boerdi-ui-upload>` (aus dem Element gelöst, Querschnitts-Review 2026-11-06, Q4):
 * aus einer Sicht auf den Zustand (`UploadSicht`; Werte, dazu die beiden Abläufe als lebende Objekte)
 * die Knoten des Moduls — Wahl, Befund, „Was soll mit den Dateien passieren?“, „Hier im Chat“,
 * Übertragen nach WLO, „nur lesen“. Das Element behält Zustand, Ereignisse und Fokus. Fremdtext
 * (Ordner- und Dateinamen) nur als `textContent`.
 *
 * Plan 2026-11-17, Paket U4: ein Weg — nach der Auswahl die Frage nach dem Ort (Karten), ein
 * Hauptknopf, daneben „Nur Namen lesen“. Läuft „Hier im Chat“ oder die
 * Übertragung, steht statt der Frage deren Fortschritt. Plan 2026-11-20, P2: der Hauptknopf heißt je Ort
 * „Dateien lesen“ bzw. „Zur Vorschau“ (er legt noch nichts ab — ablegen tut erst der Knopf der
 * Vorschau, „In edu-sharing ablegen und erschließen“ / „In edu-sharing ablegen“).
 */
import type { ModulKontext } from '../_vertrag/ui-block';
import { antwortDaten, type UploadAntwort } from './upload-antwort';
import { baueBaum, LEGENDE } from './upload-baum';
import type { ChatAblauf } from './upload-chat-ablauf';
import { chatTeile } from './upload-chat-ansicht';
import { type Erfassung, GRENZEN, type Grenzen } from './upload-erfassen';
import { mehrKnopf } from './upload-mehr';
import { merkmale } from './upload-merkmale';
import {
  chatOhneAnmeldung, erschliessenVorgabe, flowDa, gewaehlt, hakenVorgesehen, lokaleAuswahl, lokaleGrenzen, type Ort, type Orte,
  orteFuer,
} from './upload-orte';
import { datenschutzSatz, type OrteAnsicht, orteTeile, satzTeile } from './upload-orte-ansicht';
import { istGliederung, rollenZahlen } from './upload-rollen';
import type { Sprache, UploadTexte } from './upload-texte';
import { auswahl, maxBytesAblage, nachsendbar, zaehlung } from './upload-uebertragen';
import type { UebertragenAblauf } from './upload-uebertragen-ablauf';
import { uebertragenTeile } from './upload-uebertragen-ansicht';
import { uebertragenTexte } from './upload-uebertragen-texte';

export interface UploadSicht {
  readonly t: UploadTexte;
  readonly sprache: Sprache;
  readonly daten: Record<string, unknown>;
  readonly kontext: ModulKontext | null;
  readonly zustand: Zustand;
  readonly erfassung: Erfassung<File> | null;
  readonly offen: Set<string>;
  /** Was die Person aufgeklappt hat: „Erklären“ (`rollen`), „Genauer“ (`genauer`). */
  readonly mehr: ReadonlySet<string>;
  /** UK-E11: „Ausgewählte Dateien und Rollen“ ist während eines Laufs aufgeklappt. */
  readonly auswahlOffen: boolean;
  auswahlUmschalten(offen: boolean): void;
  readonly beschaeftigt: boolean;
  /** Rollen und Ordner-Kästchen ruhen (es wird hochgeladen, oder eine Freigabe besteht). */
  readonly auswahlFest: boolean;
  /** Der Ort, den die Person angeklickt hat (`null`: die Vorauswahl gilt). */
  readonly ort: Ort | null;
  /** P2: das Häkchen „Metadaten erzeugen“, wie die Person es gestellt hat (`null`: die Vorgabe). */
  readonly erschliessen: boolean | null;
  readonly chat: ChatAblauf;
  readonly uebertragen: UebertragenAblauf;
  link(url: string): { href: string; hinweis: string };
}

export type Zustand = 'leer' | 'liest' | 'erfasst' | 'fehler';

export function grenzenAus(daten: Record<string, unknown>): Grenzen {
  const g = (daten['grenzen'] ?? {}) as Record<string, unknown>;
  const n = (v: unknown, vorgabe: number) => (typeof v === 'number' && v > 0 ? v : vorgabe);
  return {
    maxDateien: n(g['max_dateien'], GRENZEN.maxDateien),
    maxTiefe: n(g['max_tiefe'], GRENZEN.maxTiefe),
    maxBytesDatei: n(g['max_mb_datei'], GRENZEN.maxBytesDatei / 1024 / 1024) * 1024 * 1024,
  };
}

/** Ordner und verwendete Dateien; lose Dateien ohne „0 Ordner“ (UK-E13). */
export function umfang(t: UploadTexte, z: UploadAntwort['zahlen']): string {
  return `${z.ordner ? `${t.ordner(z.ordner)}, ` : ''}${t.dateien(z.inhalte + z.strukturdokumente)}`;
}

/** Die Zahlen der Auswahl. */
export function zusammenfassung(t: UploadTexte, { zahlen: z }: UploadAntwort): string {
  return umfang(t, z) + (z.ignoriert ? `, ${t.ignoriert(z.ignoriert)}` : '');
}

/** Der Ort, den „Hochladen“ für diese Sicht nimmt — `null`, wenn nur die Namen gehen. */
export function wahlFuer(s: Pick<UploadSicht, 'daten' | 'erfassung' | 'ort'>): 'chat' | 'wlo' | null {
  return s.erfassung ? gewaehlt(orteFuer(s.daten, s.erfassung), s.ort) : null;
}

/** P2: ist das Häkchen gesetzt — die Wahl der Person, sonst die Vorgabe des Blocks (`erschliessen`)? */
export function hakenGesetzt(s: Pick<UploadSicht, 'daten' | 'erschliessen'>): boolean {
  return s.erschliessen ?? erschliessenVorgabe(s.daten);
}

/** P2: was `vorbereiten` als `erschliessen` schickt — nur mit Metadaten-Flow und gesetztem Häkchen; Review P2,
 *  Befund 1: nur, wenn der Schritt das Häkchen vorsieht (sonst `false`: nur ablegen). */
export function erschliessenFuer(s: Pick<UploadSicht, 'daten' | 'erschliessen'>, orte: Orte): boolean {
  return hakenVorgesehen(s.daten) && flowDa(orte.wlo) && hakenGesetzt(s);
}

/** Läuft gerade ein Weg (oder steht sein Ergebnis da)? Dann zeigt das Modul ihn statt der Frage.
 *  Ein Fehler der Übertragung (vor dem Senden) bringt die Frage zurück — „Hochladen“ versucht neu. */
export function wegAktiv(s: Pick<UploadSicht, 'chat' | 'uebertragen'>): boolean {
  return !!s.chat.lauf || (!!s.uebertragen.lauf && s.uebertragen.lauf.phase !== 'fehler');
}

export function ansichtTeile(s: UploadSicht): Node[] {
  const t = s.t;
  const titel = knoten('h3', 'u__titel', t.titel);
  if (s.kontext?.nurLesen) {
    // Querschnitts-Review M1/M2: ein Zug mitten im Übertragen schließt den Block, der Stapel läuft weiter
    // und bleibt sichtbar (Anhalten, Ergebnis) — nur ohne Antwortknopf.
    if (!nurLesenOhneStapel(s) && s.erfassung) return [titel, ablageTeil(s, [], true)];
    return [titel, nurLesenZeile(s, t)];
  }
  if (s.zustand !== 'erfasst' || !s.erfassung) {
    const teile: Node[] = [titel];
    const hinweis = s.daten['hinweis'];
    if (typeof hinweis === 'string' && hinweis.trim()) teile.push(knoten('p', 'u__hinweis', hinweis));
    // R3-b und Rückmeldung 16.11.: der Hinweis der KI kann Lesen oder Ablegen versprechen, das erst nach
    // der Anmeldung geht — vor der Auswahl als Satz, danach sagt es der Chip („braucht eine WLO-Anmeldung“)
    const schalter = s.daten['schalter'] as Record<string, unknown> | undefined;
    if (schalter?.['lesen_nach_anmeldung'] === true) teile.push(knoten('p', 'u__hinweis', t.lesenNachAnmeldung));
    if (schalter?.['ablage_nach_anmeldung'] === true) {
      teile.push(knoten('p', 'u__hinweis', t.ablageNachAnmeldung(hakenVorgesehen(s.daten))));
    }
    if (s.zustand === 'fehler') teile.push(ziel(knoten('p', 'u__fehler', s.erfassung ? t.nichtsGefunden : t.leseFehler), 's:fehler'));
    teile.push(ablageflaeche(s), knoten('p', 'u__hinweis', t.datenschutzLeer));
    return teile;
  }
  // UK-E10: nach der Auswahl sagen die Zahlen, was hier steht — der Titel bleibt für Vorleser
  titel.className = 'u__unsichtbar';
  return befund(s, s.erfassung, titel);
}

/** Nur lesen ohne Übertragung in diesem Modul (dann gibt es nur die Zusammenfassung). */
export function nurLesenOhneStapel(s: Pick<UploadSicht, 'kontext' | 'uebertragen'>): boolean {
  const phase = s.uebertragen.lauf?.phase;
  return !!s.kontext?.nurLesen && phase !== 'sendet' && phase !== 'fertig';
}

function nurLesenZeile(s: UploadSicht, t: UploadTexte): HTMLElement {
  const a = s.kontext?.antwort as UploadAntwort | null;
  const z = a?.zahlen;
  const namen = z ? umfang(t, z) : null;
  // Ältere Antworten (`dokument`, TG-3e) zeigt das Modul weiter, wie sie damals hießen.
  const dokumente = a?.dokumente ?? (a?.dokument ? [a.dokument] : []);
  const abschnitte = t.abschnitte(dokumente.reduce((n, d) => n + d.befund.abschnitte, 0));
  const text = a?.ablage ? uebertragenTexte(s.sprache).nurLesen(a.ablage.abgelegt, a.ablage.gesamt)
    : a?.ort === 'chat' ? t.nurLesenChat(t.dateien(a.dateien?.length ?? 0))
      : a?.ort === 'namen' && namen ? t.nurLesenNamen(namen)
        : dokumente.length > 1 ? t.nurLesenDokumente(dokumente.length, abschnitte)
          : a?.dokument ? t.nurLesenDokument(a.dokument.name, abschnitte)
            : namen ? t.nurLesen(namen) : t.nichtVerwendet;
  // Ziel des Fokus, wenn ein fokussierter Knopf mit dem Wechsel auf „nur lesen“ verschwindet.
  const satz = ziel(knoten('p', 'u__hinweis', text), 's:nurlesen');
  satz.dataset['stand'] = '';
  return satz;
}

/** Ein Text, auf den das Element den Fokus setzen kann (`fokusZurueck`). */
function ziel<T extends HTMLElement>(e: T, schluessel: string): T {
  e.tabIndex = -1;
  e.dataset['fokus'] = schluessel;
  return e;
}

/** Die Ablagefläche mit beiden Auswahlknöpfen darin (B9) — Ablegen wirkt überall auf ihr. */
function ablageflaeche(s: UploadSicht): Node {
  const zone = knoten('div', 'u__ablage');
  zone.dataset['ablage'] = '';
  zone.append(s.zustand === 'liest' ? ziel(knoten('p', undefined, s.t.liest), 's:liest') : knoten('p', undefined, s.t.ablage));
  const leiste = knoten('div', 'u__knoepfe');
  for (const [quelle, text] of [['ordner', s.t.ordnerWaehlen], ['dateien', s.t.dateienWaehlen]] as const) {
    leiste.append(knopf(text, { waehle: quelle }, quelle === 'ordner', s.zustand === 'liest'));
  }
  zone.append(leiste);
  return zone;
}

/** UK-E10: die Zahlen, daneben „Andere Auswahl“ — gesperrt, solange etwas läuft oder Dateien in WLO liegen. */
function kopfTeile(s: UploadSicht, a: UploadAntwort, titel: HTMLElement): Node[] {
  // Zweites Review P4–P6, MINOR 1: liegen Dateien dieses Blocks in WLO, gilt die Ablage — eine
  // andere Auswahl mit „Nur lesen“ ließe sonst den Ablauf den WLO-Weg nehmen
  const schonInWlo = abgelegtInWlo(s.uebertragen);
  const kopf = knoten('div', 'u__kopf');
  const zurueck = knopf(s.t.andereAuswahl, { zurueck: '1' }, false, s.chat.laeuft() || s.uebertragen.laeuft() || schonInWlo);
  zurueck.className = 'u__leise';
  kopf.append(titel, ziel(knoten('p', 'u__befund', zusammenfassung(s.t, a)), 's:befund'), zurueck);
  if (!schonInWlo) return [kopf];
  const grund = knoten('p', 'u__hinweis', s.t.schonInWlo);
  grund.id = SCHON_IN_WLO;
  zurueck.setAttribute('aria-describedby', SCHON_IN_WLO);
  return [kopf, grund];
}

function befund(s: UploadSicht, e: Erfassung<File>, titel: HTMLElement): Node[] {
  const t = s.t;
  const a = antwortDaten(e, 'erfasst', t.dateiOhneName);
  const teile = kopfTeile(s, a, titel);
  if (a.warnungen.length) {
    const g = grenzenAus(s.daten);
    const liste = knoten('ul', 'u__warnungen');
    for (const w of a.warnungen) {
      const wert = w === 'zu_viele' ? g.maxDateien : w === 'zu_tief' ? g.maxTiefe : Math.round(g.maxBytesDatei / 1024 / 1024);
      liste.append(knoten('li', undefined, t.warnung[w](wert)));
    }
    teile.push(liste);
  }
  const wahl = wahlFuer(s);
  const auswahlTeile = [baueBaum(document, {
    erfassung: e, offen: s.offen, t, sprache: s.sprache, gesperrt: s.auswahlFest,
    merkmale: merkmale(e, wahl, { maxBytesDatei: lokaleGrenzen(s.daten).maxBytesDatei, maxBytesAblage: maxBytesAblage(s.daten) }),
  }), ...rollenTeile(s, e)];
  const aktiv = wegAktiv(s);
  teile.push(...(aktiv ? [zugeklappt(s, auswahlTeile)] : auswahlTeile));
  // UK-E12: der Satz steht vor den Knöpfen — in der Vorschau voll, denn ihr Knopf ist die Zustimmung (UO-3)
  if (s.uebertragen.lauf) teile.push(ablageTeil(s, aktiv ? ablageSaetze(s, e) : []));
  if (s.chat.lauf) {
    const bereich = knoten('div', 'u__wlo');
    bereich.append(...chatTeile({ t, lauf: s.chat.lauf, anhalten: s.chat.anhalten, aufbewahrungH: lokaleGrenzen(s.daten).aufbewahrungH,
      beschaeftigt: s.beschaeftigt, satz: satzTeile(orteSicht(s, e, 'chat')), knoten, knopf }));
    teile.push(bereich);
  }
  if (!aktiv) {
    teile.push(...orteTeile(orteSicht(s, e, wahl)));
    const leiste = knoten('div', 'u__knoepfe');
    // Ein Hauptknopf je Ort (P2) — gehen nur die Namen, ist „Nur Namen lesen“ der Hauptknopf.
    if (wahl) leiste.append(knopf(wahl === 'chat' ? t.hierLesen : t.zurVorschau, { hochladen: wahl }, true, s.beschaeftigt));
    leiste.append(knopf(t.nurNamen, { namen: '1' }, !wahl, s.beschaeftigt));
    teile.push(leiste);
    if (s.beschaeftigt) teile.push(knoten('p', 'u__hinweis', t.beschaeftigt));
  }
  return teile;
}

/** UK-E11: läuft ein Weg oder steht die Vorschau, liegen Baum und Rollen zugeklappt hinter einer Zeile. */
function zugeklappt(s: UploadSicht, teile: readonly Node[]): HTMLElement {
  const kasten = knoten('details', 'u__auswahl');
  kasten.open = s.auswahlOffen;
  // Nur merken, nicht neu zeichnen: das Ereignis kommt auch für das `open` oben — und verspätet, wenn der Kasten
  // schon weg ist („Abbrechen“): dann zählt es nicht mehr.
  kasten.addEventListener('toggle', () => { if (kasten.isConnected) s.auswahlUmschalten(kasten.open); });
  const kopf = knoten('summary', undefined, s.t.auswahlUndRollen);
  kopf.dataset['fokus'] = 's:auswahl';
  kasten.append(kopf, ...teile);
  return kasten;
}

/** Was nicht mitgeht, und der Datenschutz-Satz — in der Vorschau beides über dem Knopf, der ablegt. */
function ablageSaetze(s: UploadSicht, e: Erfassung<File>): Node[] {
  return [ausgelassen(s, e), ablageSatz(s, e)].filter(Boolean).map((satz) => knoten('p', 'u__hinweis', satz));
}

/** Was beim Übertragen nach WLO wegfällt (Art, Größe) — ein Satz oder leer. */
function ausgelassen(s: UploadSicht, e: Erfassung<File>): string {
  const max = maxBytesAblage(s.daten);
  const aus = auswahl(e, max);
  return uebertragenTexte(s.sprache).ausgelassen(aus.ohneArt, aus.zuGross, Math.round(max / 1024 / 1024));
}

/** Liest der Chat danach den Text einer Gliederung? Nur von einer, die nach edu-sharing geht — am Ende: die dort liegt
 *  oder mit „Nicht übertragene noch einmal senden“ noch hinkommen kann. */
function mitGliederung(s: UploadSicht, e: Erfassung<File>): boolean {
  const { lauf, ergebnisse } = s.uebertragen;
  const nochmal = lauf?.phase === 'fertig' ? nachsendbar(ergebnisse, lauf.halt) : null;
  return auswahl(e, maxBytesAblage(s.daten)).kandidaten.some((k, i) => istGliederung(k.rolle)
    && (!nochmal || ergebnisse[i]?.stand === 'stored' || nochmal.includes(i)));
}

/** Review P2, Befund 2: steht eine Vorschau, gilt der Wert des Servers — wie am Knopf, der ablegt. */
function ablageSatz(s: UploadSicht, e: Erfassung<File>): string {
  const lauf = s.uebertragen.lauf;
  const erschliessen = lauf && 'plan' in lauf ? lauf.plan.erschliessen : erschliessenFuer(s, orteFuer(s.daten, e));
  // Liegt am Ende sicher nichts in WLO, gibt es nichts zu löschen; ist es unklar, bleibt nur der Verbleib
  if (lauf?.phase === 'fertig' && !abgelegtInWlo(s.uebertragen)) {
    return (s.uebertragen.offenGeblieben.size ? s.t.bleibtWlo(null) : s.t.namenAnChat) + s.t.entwurf(false, mitGliederung(s, e));
  }
  // bis zur Zustimmung der volle Satz, danach der Verbleib
  return (lauf?.phase === 'sendet' || lauf?.phase === 'fertig' ? s.t.bleibtWlo(erschliessen)
    : datenschutzSatz(s.t, 'wlo', lokaleGrenzen(s.daten), erschliessen)) + s.t.entwurf(erschliessen, mitGliederung(s, e));
}

/** UK-E6: wie viele Dateien welche Rolle haben, dahinter die Legende (P1: was jede Rolle bewirkt). */
function rollenTeile(s: UploadSicht, e: Erfassung<File>): Node[] {
  const legende = knoten('p', 'u__hinweis', s.t.rollenLegende);
  legende.id = LEGENDE;
  const zeile = knoten('p', 'u__hinweis u__rollen', s.t.rollen(rollenZahlen(e)));
  zeile.append(' ', mehrKnopf('rollen', s.t.erklaeren, s.mehr.has('rollen'), legende));
  return [zeile, legende];
}

/** Die Kennung des Grunds am gesperrten „Andere Auswahl“ (`aria-describedby`). */
const SCHON_IN_WLO = 'u-schon-in-wlo';

/** Liegt mindestens eine Datei dieses Blocks in WLO? Dann bleibt nur „Im Chat weitermachen“. */
export function abgelegtInWlo(u: Pick<UebertragenAblauf, 'ergebnisse'>): boolean {
  return zaehlung(u.ergebnisse).abgelegt > 0;
}

/** Die Angaben für die Frage „Was soll mit den Dateien passieren?“ und den Satz zum Ort. */
function orteSicht(s: UploadSicht, e: Erfassung<File>, wahl: 'chat' | 'wlo' | null): OrteAnsicht {
  const grenzen = lokaleGrenzen(s.daten);
  const lokal = lokaleAuswahl(e, grenzen);
  return {
    t: s.t, orte: orteFuer(s.daten, e), wahl, grenzen, nichtLesbar: lokal.nichtLesbar, zuGross: lokal.zuGross,
    ohneAnmeldung: chatOhneAnmeldung(s.daten),
    ausgelassenWlo: ausgelassen(s, e), gliederung: mitGliederung(s, e),
    gesperrt: s.beschaeftigt, erschliessen: hakenGesetzt(s), hakenVorgesehen: hakenVorgesehen(s.daten),
    genauer: s.mehr.has('genauer'), knoten,
  };
}

/** U3-3b: der Abschnitt „In deinen persönlichen Bereich in WLO übertragen“ (seit Paket U4 erst, wenn
 *  „Hochladen“ mit Ort wlo begonnen hat). */
function ablageTeil(s: UploadSicht, satz: readonly Node[], nurLesen = false): HTMLElement {
  const u = s.uebertragen;
  const teil = knoten('div', 'u__wlo');
  if (!u.lauf) return teil;
  teil.append(...uebertragenTeile({
    t: uebertragenTexte(s.sprache), lauf: u.lauf, ergebnisse: u.ergebnisse, letzte: u.letzte, letzteOffen: u.letzteOffen,
    letzteUmschalten: (offen) => { u.letzteOffen = offen; }, anhalten: u.anhalten, ordnerVerweigert: u.ordnerVerweigert,
    vorgangFehlt: u.vorgang === 'fehlt', weiterLaeuft: u.weiterLaeuft, gesperrt: s.beschaeftigt || s.chat.laeuft(),
    beschaeftigt: s.beschaeftigt, nurLesen, satz, link: (url) => s.link(url),
    knoten: (tag, klasse, text) => knoten(tag, klasse, text),
    knopf: (text, daten, haupt, aus) => knopf(text, daten, haupt, aus),
  }, (n) => s.t.dateien(n)));
  return teil;
}

function knopf(text: string, daten: Record<string, string>, haupt = false, gesperrt = false): HTMLButtonElement {
  const b = knoten('button', haupt ? 'u__haupt' : undefined, text);
  // UK-E9: „Nur Namen lesen“ als Nebenknopf ohne Rahmen, der Klammersatz als zweite Zeile (Text gleich)
  const klammer = text.indexOf(' (');
  if (daten['namen'] && !haupt && klammer > 0) {
    b.className = 'u__leise u__namen';
    b.replaceChildren(knoten('span', undefined, text.slice(0, klammer)), ' ', knoten('span', 'u__klein', text.slice(klammer + 1)));
  }
  b.type = 'button';
  b.disabled = gesperrt;
  for (const [k, v] of Object.entries(daten)) b.dataset[k] = v;
  b.dataset['fokus'] = `k:${Object.entries(daten).map(([k, v]) => `${k}=${v}`).join(',')}`;
  return b;
}

function knoten<K extends keyof HTMLElementTagNameMap>(tag: K, klasse?: string, text?: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  if (text !== undefined) e.textContent = text;
  return e;
}
