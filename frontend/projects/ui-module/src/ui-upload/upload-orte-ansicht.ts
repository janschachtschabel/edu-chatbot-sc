/**
 * Darstellung der Frage „Was soll mit den Dateien passieren?“ in `<boerdi-ui-upload>` (Plan 2026-11-17,
 * Paket U4, E7/E13; Plan 2026-12-24, UK-E7): zwei Karten, je Karte eine kurze Zeile; ein
 * gesperrter Ort bleibt sichtbar und nennt seinen Grund als Text. Darunter Hinweise zum gewählten
 * Ort und der kurze Datenschutz-Satz dazu (was geht wohin, wie lange); die vollen Sätze stehen hinter
 * „Genauer“ (UK-E8).
 *
 * Die Karten sind echte Radioknöpfe in einem `fieldset` mit `legend`: Pfeiltasten wählen, Tab springt
 * in die Gruppe auf den gewählten Ort, gesperrte überspringt der Browser — ohne eigenes Tastaturmuster.
 * Die gewählte Karte zeigt der Radiokreis und eine Umrandung, nicht nur eine Farbe. Fremdtext steht
 * hier nicht; die Knoten baut das Element (`knoten`), damit Gestalt und Fokus-Schlüssel gleich sind.
 *
 * Plan 2026-11-20, P2 (UO-2): unter dem gewählten Ort WLO das Häkchen „Metadaten erzeugen“
 * (ein echtes Kontrollkästchen mit Label, die Hinweiszeile per `aria-describedby`) — nur, wenn der
 * Metadaten-Flow da ist; sonst heißt der Ort „In edu-sharing ablegen“ und nennt den Grund. Review P2, Befund 1: nur, wenn der
 * Ablauf-Schritt das Häkchen vorsieht (`hakenVorgesehen`) — ohne das heißt der Ort „In edu-sharing ablegen“, nur ablegen.
 */
import { flowDa, type LokaleGrenzen, type Orte, type OrtStand } from './upload-orte';
import { mehrKnopf } from './upload-mehr';
import type { UploadTexte } from './upload-texte';
import { MAX_STAPEL } from './upload-uebertragen';

export interface OrteAnsicht {
  readonly t: UploadTexte;
  readonly orte: Orte;
  /** Der Ort, den „Hochladen“ nimmt (`gewaehlt`); `null`: nur die Namen gehen. */
  readonly wahl: 'chat' | 'wlo' | null;
  readonly grenzen: LokaleGrenzen;
  /** Nicht ignoriert, aber nicht lesbar — gilt für „Hier im Chat“. */
  readonly nichtLesbar: number;
  /** Lesbar, aber über der Grenze je Datei — gilt für „Hier im Chat“. */
  readonly zuGross: number;
  /** Darf „Hier im Chat“ „ohne Anmeldung“ versprechen (`chatOhneAnmeldung`)? */
  readonly ohneAnmeldung: boolean;
  /** Was beim Übertragen nach WLO wegfällt (Art, Größe) — ein Satz oder leer. */
  readonly ausgelassenWlo: string;
  /** Geht eine Gliederung nach edu-sharing? Ihren Text liest danach der Chat — auch ohne Häkchen. */
  readonly gliederung: boolean;
  /** Die Wahl ruht (ein Zug läuft). */
  readonly gesperrt: boolean;
  /** P2: ist das Häkchen „Metadaten erzeugen“ gesetzt (Wahl der Person, sonst die Vorgabe)? */
  readonly erschliessen: boolean;
  /** Review P2, Befund 1: sieht der Ablauf-Schritt das Häkchen vor (`erschliessen` in den Daten)? */
  readonly hakenVorgesehen: boolean;
  /** „Genauer“ ist aufgeklappt. */
  readonly genauer: boolean;
  knoten<K extends keyof HTMLElementTagNameMap>(tag: K, klasse?: string, text?: string): HTMLElementTagNameMap[K];
}

const MB = 1024 * 1024;
const GESPERRT = new Set(['nur_angemeldet', 'ablauf', 'keine']);

/** MB mit höchstens einer Nachkommastelle, abgerundet — ein Rest verspricht nie mehr, als geht. */
function mb(bytes: number): number {
  return Math.floor((bytes / MB) * 10) / 10;
}

/** Welche Grenze „Hier im Chat“ sperrt, als Satzteil; ein Rest von null heißt: kein Platz mehr. */
function grenzSatz(t: UploadTexte, g: LokaleGrenzen, grenze: OrtStand['grenze']): string {
  if (grenze === 'gesamt') return t.zuGrossHier(Math.round(g.maxBytes / MB));
  // Ob WLO hilft, sagt hier der Grund (`ueber_grenze_anmelden`) bzw. der wählbare Chip daneben
  if (grenze === 'frei_anzahl') return g.freiDateien ? t.freiHier(g.freiDateien) : t.sitzungVoll(g.aufbewahrungH, false);
  if (grenze === 'frei_gesamt') {
    return g.freiBytes && mb(g.freiBytes) > 0 ? t.freiMbHier(mb(g.freiBytes)) : t.sitzungVoll(g.aufbewahrungH, false);
  }
  return t.zuVieleHier(g.maxDateien);
}

/** Der Name eines Orts — „erschließen“ nur, wenn der Ablauf-Schritt das Häkchen vorsieht (Review P2, Befund 1)
 *  und danach ein Flow die Angaben erzeugen kann (P2: der alte Schlüssel `einzeldatei_als_struktur` schaltet das
 *  nicht mehr ab). Gesperrt (ohne Anmeldung) zählt nur der Schritt. */
export function ortName(t: UploadTexte, orte: Orte, ort: 'chat' | 'wlo', vorgesehen: boolean): string {
  if (ort === 'chat') return t.ort.chat;
  return vorgesehen && orte.wlo.hinweis !== 'ohne_erschliessung' ? t.ort.wlo : t.ortWloAblegen;
}

/** Review P2, Befund 1: gibt es das Häkchen hier — vom Schritt vorgesehen und der Metadaten-Flow da? */
function mitHaken(a: Pick<OrteAnsicht, 'orte' | 'hakenVorgesehen'>): boolean {
  return a.hakenVorgesehen && flowDa(a.orte.wlo);
}

/** So viele Dateien gehen „Hier im Chat“ noch. */
const anzahlHier = (g: LokaleGrenzen) => Math.min(g.maxDateien, g.freiDateien ?? Infinity);

/** Warum WLO gerade keine Metadaten erzeugt — `undefined`, wenn es das kann oder der Schritt sie nicht vorsieht
 *  (dann ist der fehlende Flow kein Thema; Review P2, Befund 1). */
function ohneFlow(a: Pick<OrteAnsicht, 't' | 'hakenVorgesehen'>, s: OrtStand): string | null | undefined {
  if (!a.hakenVorgesehen || s.hinweis !== 'ohne_erschliessung') return undefined;
  return s.grund_erschliessung ? a.t.ohneFlow[s.grund_erschliessung] : null;
}

/** Der volle Satz, was ein wählbarer Ort tut (unter „Genauer“). */
function erklaerung(a: OrteAnsicht, ort: 'chat' | 'wlo'): string {
  const { t, grenzen: g } = a;
  const s = a.orte[ort];
  if (ort === 'chat') return t.erklaerChat(anzahlHier(g), g.aufbewahrungH, a.ohneAnmeldung, s.texterkennung === true);
  const grund = ohneFlow(a, s);
  return grund === undefined ? t.erklaerWlo(a.hakenVorgesehen && a.erschliessen) : t.erklaerWloOhne(grund);
}

/** Die Zeile auf der Karte: kurz, was der Ort tut — oder, gesperrt, warum nicht. */
export function zeile(a: Pick<OrteAnsicht, 't' | 'grenzen' | 'hakenVorgesehen'>, ort: 'chat' | 'wlo', s: OrtStand): string {
  const { t, grenzen: g } = a;
  if (s.geht) {
    if (ort === 'chat') return t.zeileChat(anzahlHier(g));
    const ohne = ohneFlow(a, s);
    return ohne === undefined ? t.zeileWlo : t.zeileWloOhne(ohne);
  }
  let grund: string;
  if (s.grund === 'ueber_grenze' || s.grund === 'ueber_grenze_anmelden') {
    grund = grenzSatz(t, g, s.grenze);
    if (s.grund === 'ueber_grenze_anmelden') grund = t.mitAnmeldung(grund);
  } else if (s.grund === 'grenze_sitzung') {
    grund = t.sitzungVoll(g.aufbewahrungH, true);
  } else if (s.grund === 'stapel') {
    grund = t.zuVieleStapel(MAX_STAPEL);
  } else if (s.grund === 'keine' && ort === 'chat') {
    grund = s.grenze === 'datei' ? t.zuGrossDateiHier(Math.round(g.maxBytesDatei / MB)) : t.keineHier;
  } else {
    grund = t.gesperrt[s.grund && GESPERRT.has(s.grund) ? s.grund as keyof UploadTexte['gesperrt'] : 'aus'];
  }
  return t.nichtWaehlbar(grund);
}

/** Der volle Datenschutz-Satz zum gewählten Ort; bei WLO nennt er den Knopf, der wirklich ablegt (P2). `erschliessen`:
 *  wird wirklich erschlossen — vor der Vorschau Häkchen und Flow, in der Vorschau der Wert des Servers (Review P2,
 *  Befund 2). */
export function datenschutzSatz(t: UploadTexte, wahl: 'chat' | 'wlo' | null, g: LokaleGrenzen, erschliessen: boolean): string {
  if (wahl === 'chat') return t.datenschutzChat(g.aufbewahrungH);
  if (wahl === 'wlo') return erschliessen ? t.datenschutzWlo : t.datenschutzWloOhne;
  return t.datenschutz;
}

/** §4: der kurze Satz zum gewählten Ort — er steht immer ohne Klick da. */
function kurzSatz(a: OrteAnsicht): string {
  const { t } = a;
  if (a.wahl === 'chat') {
    // Paket C: die Seitenbilder verlassen den Server — das sagt das Feld vor dem Hochladen
    return t.kurzChat(a.grenzen.aufbewahrungH) + (a.orte.chat.texterkennung ? ` ${t.datenschutzOcr}` : '');
  }
  if (a.wahl === 'wlo') {
    return t.kurzWlo + (a.hakenVorgesehen ? '' : ` ${t.ohneMetadaten}`) + t.entwurf(mitHaken(a) && a.erschliessen, a.gliederung);
  }
  return t.datenschutz;
}

/** Der kurze Satz mit „Genauer“ und dahinter die vollen Sätze; gehen nur die Namen, ist er schon alles. */
export function satzTeile(a: OrteAnsicht): Node[] {
  const satz = a.knoten('p', 'u__hinweis', kurzSatz(a));
  if (!a.wahl) return [satz];
  const voll = a.knoten('div', 'u__voll');
  voll.id = 'u-genauer';
  voll.append(a.knoten('p', 'u__hinweis', erklaerung(a, a.wahl)),
    // ohne den Satz zu den Namen: er steht im kurzen Satz direkt darüber
    a.knoten('p', 'u__hinweis', datenschutzSatz(a.t, a.wahl, a.grenzen, mitHaken(a) && a.erschliessen).replace(`${a.t.namenAnChat} `, '')));
  satz.append(' ', mehrKnopf('genauer', a.t.genauer, a.genauer, voll, a.t.genauerName));
  return [satz, voll];
}

/** P2: das Häkchen unter dem Ort WLO, mit seiner Hinweiszeile (sie wechselt mit dem Häkchen). */
function haken(a: OrteAnsicht): Node[] {
  const label = a.knoten('label', 'u__haken');
  const feld = a.knoten('input');
  feld.type = 'checkbox';
  feld.checked = a.erschliessen;
  feld.disabled = a.gesperrt;
  feld.dataset['erschliessen'] = '';
  feld.dataset['fokus'] = 'c:erschliessen';
  feld.setAttribute('aria-describedby', 'u-erschliessen');
  label.append(feld, a.knoten('span', undefined, a.t.haken));
  const hinweis = a.knoten('p', 'u__erklaer', a.erschliessen ? a.t.hakenHinweis : a.t.hakenAus);
  hinweis.id = 'u-erschliessen';
  return [label, hinweis];
}

/** Eine Karte: Radioknopf mit Namen, die Zeile dazu, unter WLO das Häkchen. Das Label deckt die ganze Karte ab (Stilblatt). */
function karte(a: OrteAnsicht, ort: 'chat' | 'wlo'): HTMLElement {
  const s = a.orte[ort];
  const an = a.wahl === ort;
  const huelle = a.knoten('div', `u__ort${an ? ' u__ort--an' : ''}${s.geht ? '' : ' u__ort--aus'}`);
  const label = a.knoten('label', 'u__wahl');
  const radio = a.knoten('input');
  radio.type = 'radio';
  radio.name = 'u-ort';
  radio.value = ort;
  radio.checked = an;
  radio.disabled = !s.geht || a.gesperrt;
  radio.dataset['ort'] = ort;
  radio.dataset['fokus'] = `r:${ort}`;
  const id = `u-ort-${ort}`;
  radio.setAttribute('aria-describedby', id);
  label.append(radio, a.knoten('span', undefined, ortName(a.t, a.orte, ort, a.hakenVorgesehen)));
  const text = a.knoten('p', 'u__erklaer', zeile(a, ort, s));
  text.id = id;
  huelle.append(label, text);
  if (ort === 'wlo' && an && mitHaken(a)) huelle.append(...haken(a));
  return huelle;
}

/** Frage, Karten, Hinweise zum gewählten Ort und der Datenschutz-Satz. */
export function orteTeile(a: OrteAnsicht): Node[] {
  const gruppe = a.knoten('fieldset', 'u__orte');
  gruppe.append(a.knoten('legend', 'u__frage', a.t.frage));
  const karten = a.knoten('div', 'u__karten');
  karten.append(karte(a, 'chat'), karte(a, 'wlo'));
  gruppe.append(karten);
  const teile: Node[] = [gruppe];
  if (a.wahl === 'chat' && a.nichtLesbar) teile.push(a.knoten('p', 'u__hinweis', a.t.nichtLesbar(a.nichtLesbar)));
  if (a.wahl === 'chat' && a.zuGross) {
    teile.push(a.knoten('p', 'u__hinweis', a.t.zuGrossHinweis(a.zuGross, Math.round(a.grenzen.maxBytesDatei / MB))));
  }
  if (a.wahl === 'wlo' && a.ausgelassenWlo) teile.push(a.knoten('p', 'u__hinweis', a.ausgelassenWlo));
  return [...teile, ...satzTeile(a)];
}
