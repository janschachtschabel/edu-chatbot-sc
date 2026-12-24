/**
 * `<boerdi-ui-upload>` — Ordner und Dateien bereitstellen (Paket U3-1a), nachgeladen als rahmenloses
 * Custom Element (`laden: "bei_bedarf"`, Vertrag `_nachladen/element-vertrag.ts`).
 *
 * Auswahl per Knopf oder Ablegen (`upload-eingabe.ts`, `upload-erfassen.ts`), Rollen je Datei oder
 * Ordner (`upload-rollen.ts`); der Befund geht als Vormerkung mit einer getippten Nachricht mit — nie
 * Inhalte. Plan 2026-11-17, Paket U4 — ein Weg: die Frage „Wo sollen sie verarbeitet werden?“
 * (`upload-orte*.ts`), dann **ein** Knopf „Hochladen“: „Hier im Chat“ (`upload-chat*.ts`,
 * `host.hochladen` mit Rolle) oder „In WLO ablegen und erschließen“ (`upload-uebertragen*.ts`,
 * `host.ablegen`, Vorschau mit „In WLO ablegen (und erschließen)“); daneben „Nur die Dateinamen senden“.
 * Plan 2026-11-20, P2: der Hauptknopf heißt je Ort („Hier lesen“, „Weiter zur Vorschau“); unter WLO das
 * Häkchen „Metadaten von WLO erzeugen lassen“ — sein Stand geht mit `vorbereiten` als `erschliessen`.
 * Jede Antwort ist `aktion: "bereitgestellt"` mit `ort`. Darstellung in `upload-ansicht.ts`; hier
 * bleiben Zustand, Ereignisse und Fokus.
 */
import type { ElementHost, NachladeElement } from '../_nachladen/element-vertrag';
import type { ModulKontext } from '../_vertrag/ui-block';
import { STIL } from './ui-upload.stil.generated';
import { antwortDaten } from './upload-antwort';
import {
  abgelegtInWlo, ansichtTeile, erschliessenFuer, grenzenAus, nurLesenOhneStapel, umfang, type UploadSicht, wahlFuer, wegAktiv, type Zustand, zusammenfassung,
} from './upload-ansicht';
import { offenAmAnfang } from './upload-baum';
import { namenAntwort } from './upload-chat';
import { ChatAblauf } from './upload-chat-ablauf';
import { dateiEingaben, quellenAusAblage } from './upload-eingabe';
import { ausDateiliste, erfasse, type Erfassung, type Quelle, type Rolle } from './upload-erfassen';
import { lokaleAuswahl, lokaleGrenzen, type Ort, orteAus, orteFuer } from './upload-orte';
import { alleIgnorieren, rollenVorgabe, rollenZahlen, setzeRolle, vorschlagen } from './upload-rollen';
import { type Sprache, texte, type UploadTexte } from './upload-texte';
import { UebertragenAblauf } from './upload-uebertragen-ablauf';
import { uebertragenTexte } from './upload-uebertragen-texte';

export const ELEMENT = 'boerdi-ui-upload';

export class UiUploadElement extends HTMLElement implements NachladeElement {
  private _daten: Record<string, unknown> = {};
  private _kontext: ModulKontext | null = null;
  private _beschaeftigt = false;
  host!: ElementHost;

  private zustand: Zustand = 'leer';
  private erfassung: Erfassung<File> | null = null;
  private offen = new Set<string>();
  /** Nummer der Datei → die Rolle, die sie am Anfang bekam oder die Person zuletzt wählte (nie „Nicht verwenden“);
   *  das Ordner-Kästchen gibt sie zurück. */
  private gemerkt: ReadonlyMap<number, Rolle> = new Map();
  /** Wo die rollenden Bereiche (`data-rollt`) stehen — neu gebaut stünden sie wieder oben (Review 2026-11-07). */
  private readonly rollstand = new Map<string, number>();
  /** Die Phase der letzten Zeichnung (`phase()`). */
  private gezeichnet = '';
  /** „Erklären“ und „Genauer“: einmal offen, bleibt es offen (UK-E8). */
  private readonly mehr = new Set<string>();
  /** „Ausgewählte Dateien und Rollen“ — jeder Lauf beginnt zugeklappt (UK-E11). */
  private auswahlOffen = false;
  /** Der Ort, den die Person angeklickt hat; `null` = die Vorauswahl des Systems gilt. */
  private ort: Ort | null = null;
  /** P2: das Häkchen „Metadaten von WLO erzeugen lassen“, wie die Person es gestellt hat; `null` = die Vorgabe. */
  private erschliessen: boolean | null = null;
  private readonly chat = new ChatAblauf({
    host: () => this.host, erfassung: () => this.erfassung, beschaeftigt: () => this._beschaeftigt,
    dateien: () => (this.erfassung ? lokaleAuswahl(this.erfassung, lokaleGrenzen(this._daten)).lesbar : []),
    t: () => this.t, wurzel: () => this.wurzel, ansagen: (text) => this.ansagen(text), zeichne: () => this.zeichne(),
    nurLesen: () => !!this._kontext?.nurLesen, texterkennung: () => orteAus(this._daten).chat.texterkennung === true,
  });
  private readonly uebertragen = new UebertragenAblauf({
    host: () => this.host, erfassung: () => this.erfassung, daten: () => this._daten,
    beschaeftigt: () => this._beschaeftigt, t: () => uebertragenTexte(this.sprache), wurzel: () => this.wurzel,
    ansagen: (text) => this.ansagen(text), zeichne: () => this.zeichne(), nurLesen: () => !!this._kontext?.nurLesen,
    erschliessen: () => (this.erfassung ? erschliessenFuer(this.sicht(), orteFuer(this._daten, this.erfassung)) : false),
  });
  private readonly wurzel: ShadowRoot;
  private readonly inhalt: HTMLDivElement;
  private readonly status: HTMLParagraphElement;

  constructor() {
    super();
    this.wurzel = this.attachShadow({ mode: 'open' });
    const stil = document.createElement('style');
    stil.textContent = STIL;
    this.inhalt = document.createElement('div');
    this.inhalt.className = 'u';
    // Bleibt über alle Neuzeichnungen stehen, sonst sagt ein Screenreader die Änderung nicht an.
    this.status = document.createElement('p');
    this.status.className = 'u__unsichtbar';
    this.status.setAttribute('aria-live', 'polite');
    // Die Datei-Eingaben einmal und außerhalb des neu gezeichneten Inhalts (Querschnitts-Review FE-4).
    this.wurzel.append(stil, this.inhalt, this.status, ...dateiEingaben());
    this.wurzel.addEventListener('click', (e) => this.beiKlick(e));
    this.wurzel.addEventListener('change', (e) => this.beiAenderung(e));
    this.wurzel.addEventListener('dragover', (e) => this.beiZiehen(e, true));
    this.wurzel.addEventListener('dragleave', (e) => this.beiZiehen(e, false));
    this.wurzel.addEventListener('drop', (e) => void this.beiAblage(e as DragEvent));
  }

  /** U3-3b: ein entferntes Element (Widget geschlossen) überträgt nicht im Verborgenen weiter — und lädt
   *  „Hier im Chat“ nach der laufenden Datei nichts mehr hoch (Review der Oberfläche, 2). */
  connectedCallback(): void {
    this.uebertragen.verbinden();
    this.chat.verbinden();
  }

  disconnectedCallback(): void {
    this.uebertragen.trennen();
    this.chat.trennen();
  }

  // Nur bei echter Änderung neu zeichnen: der Platzhalter setzt alle drei bei jedem Zugbeginn und -ende,
  // und `kontext` kommt dabei jedes Mal als neues Objekt (Review 2026-11-07, Befund 2).
  set daten(d: Record<string, unknown>) {
    if (d === this._daten) return;
    this._daten = d ?? {};
    this.zeichne();
  }
  get daten(): Record<string, unknown> { return this._daten; }
  set kontext(k: ModulKontext) {
    if (this._kontext && gleicherKontext(this._kontext, k)) return;
    this._kontext = k;
    this.zeichne();
  }
  get kontext(): ModulKontext { return this._kontext as ModulKontext; }
  set beschaeftigt(b: boolean) {
    if (b === this._beschaeftigt) return;
    this._beschaeftigt = b;
    this.zeichne();
  }
  get beschaeftigt(): boolean { return this._beschaeftigt; }

  private get sprache(): Sprache { return this._kontext?.sprache === 'en' ? 'en' : 'de'; }
  private get t(): UploadTexte { return texte(this.sprache); }

  // ── Ereignisse ───────────────────────────────────────────────────────────────

  private beiKlick(e: Event): void {
    const ziel = (e.target as HTMLElement).closest('button');
    if (!ziel || ziel.disabled) return;
    const d = ziel.dataset;
    if (d['waehle']) (this.wurzel.querySelector(`input[data-quelle="${d['waehle']}"]`) as HTMLInputElement | null)?.click();
    else if (d['ordner'] !== undefined) this.umschalten(d['ordner']);
    else if (d['mehr']) this.mehrUmschalten(d['mehr']);
    else if (d['hochladen']) this.hochladen(d['hochladen']);
    else if (d['namen']) this.namenSenden();
    else if (d['chat']) this.beiChat(d['chat']);
    else if (d['uebertragen']) this.beiUebertragen(d['uebertragen']);
    else if (d['zurueck']) this.zuruecksetzen();
  }

  private beiAenderung(e: Event): void {
    const ziel = e.target as HTMLElement;
    if (ziel instanceof HTMLInputElement && ziel.type === 'file') {
      const quellen = ausDateiliste(ziel.files ?? []);
      ziel.value = '';
      this.uebernimm(quellen);
    } else if (ziel instanceof HTMLInputElement && ziel.type === 'radio' && ziel.dataset['ort']) {
      this.ort = ziel.dataset['ort'] as Ort;
      this.zeichne();
    } else if (ziel instanceof HTMLInputElement && ziel.type === 'checkbox' && ziel.dataset['erschliessen'] !== undefined) {
      this.erschliessen = ziel.checked;
      this.zeichne();
    } else if (ziel instanceof HTMLInputElement && ziel.dataset['verwenden'] !== undefined && this.erfassung && !this.auswahlFest()) {
      // „teils“ steht als nicht angehakt da: der Browser hakt es beim Klick an — dann sind alle dabei
      this.neu(alleIgnorieren(this.erfassung, ziel.dataset['verwenden'], !ziel.checked, this.gemerkt));
    } else if (ziel instanceof HTMLSelectElement && ziel.dataset['datei'] && this.erfassung && !this.auswahlFest()) {
      const rolle = ziel.value as Rolle;
      const nummer = Number(ziel.dataset['datei']);
      if (rolle !== 'ignorieren') this.gemerkt = new Map(this.gemerkt).set(nummer, rolle);
      this.neu(setzeRolle(this.erfassung, nummer, rolle));
    }
  }

  /* Im ganzen Modul abgefangen (Review U3-1, Befund 9): sonst öffnete der Browser eine Datei, die
   * neben der Fläche landet — und das Chat-Fenster wäre weg. Ausgewertet wird nur auf der Fläche. */
  private beiZiehen(e: Event, ueber: boolean): void {
    e.preventDefault();
    const zone = (e.target as HTMLElement).closest?.('[data-ablage]');
    // Über den Knöpfen der Fläche bleibt sie hervorgehoben: verlassen ist sie erst, wenn der Zeiger draußen ist.
    const drin = ueber || zone?.contains((e as DragEvent).relatedTarget as Node | null);
    if (zone && !this._kontext?.nurLesen) zone.classList.toggle('u__ablage--ueber', !!drin);
  }

  private async beiAblage(e: DragEvent): Promise<void> {
    e.preventDefault();
    const zone = (e.target as HTMLElement).closest?.('[data-ablage]');
    if (!zone || this._kontext?.nurLesen || this.zustand === 'liest') return;
    const transfer = e.dataTransfer;
    if (!transfer) return;
    // Die Einträge liest `quellenAusAblage` noch in diesem Takt — nach dem Ereignis sind sie leer.
    const quellen = quellenAusAblage(transfer, grenzenAus(this._daten).maxDateien);
    this.zustand = 'liest';
    this.ansagen(this.t.liest);
    this.zeichne();
    try {
      this.uebernimm(await quellen);
    } catch {
      this.erfassung = null;
      this.zustand = 'fehler';
      this.ansagen(this.t.leseFehler);
      this.zeichne('s:fehler');
    }
  }

  // ── Zustand ──────────────────────────────────────────────────────────────────

  /** „Hochladen“: nur mit dem Ort, der gerade gilt, und wenn nichts anderes läuft. */
  private hochladen(ort: string): void {
    if (this._beschaeftigt || wegAktiv(this.sicht()) || ort !== wahlFuer(this.sicht())) return;
    if (ort === 'chat') {
      // Ein Fehler der Übertragung stünde sonst neben dem Fortschritt und zöge den Fokus (Review der Oberfläche, 4)
      if (this.uebertragen.lauf?.phase === 'fehler') this.uebertragen.zuruecksetzen();
      void this.chat.hochladen();
    } else {
      void this.uebertragen.vorbereiten();
    }
  }

  private beiChat(was: string): void {
    if (was === 'nochmal') void this.chat.nochmal();
    else if (was === 'ohne') void this.chat.ueberspringen();
    else if (was === 'weiter') this.chat.senden();
    else if (was === 'anhalten') this.chat.anhaltenNachDieser();
    else if (was === 'gelesene') this.chat.mitGelesenen();
  }

  /** U3-3b: die Knöpfe des Übertragens (`data-uebertragen`). */
  private beiUebertragen(was: string): void {
    if (was === 'los' || was === 'nochmal') void this.uebertragen.senden();
    else if (was === 'abbrechen') this.uebertragen.abbrechen();
    else if (was === 'anhalten') this.uebertragen.anhaltenNachDieser();
    else if (was === 'weiter') void this.uebertragen.weiter();
  }

  /** Rollen und Ordner-Kästchen ruhen, solange hochgeladen wird oder eine Freigabe besteht. */
  private auswahlFest(): boolean {
    return this.chat.laeuft() || this.uebertragen.haeltAuswahl();
  }

  private uebernimm(quellen: readonly Quelle<File>[]): void {
    // Während des Hochladens bleibt die Auswahl, wie sie ist (Review U3-3b, Befund 3).
    if (this.uebertragen.laeuft() || this.chat.laeuft()) return;
    this.uebertragen.zuruecksetzen();
    this.chat.zuruecksetzen();
    // P2: die Rollen beginnen nach der Vorgabe des Blocks (`rolle_vorgabe`; alt `einzeldatei_als_struktur`)
    const e = vorschlagen(erfasse(quellen, grenzenAus(this._daten)), rollenVorgabe(this._daten));
    this.gemerkt = new Map(e.dateien.map((d, i) => [i, d.rolle]));
    this.offen = offenAmAnfang(e);
    for (const b of this.rollende()) b.scrollTop = 0;      // eine neue Auswahl beginnt oben
    this.rollstand.clear();
    this.zustand = e.dateien.length ? 'erfasst' : 'fehler';
    this.neu(e);
  }

  private neu(e: Erfassung<File>): void {
    this.erfassung = e;
    // Eine andere Rolle macht einen Fehler oder eine wartende Antwort gegenstandslos.
    this.chat.auswahlGeaendert();
    if (this.zustand === 'erfasst') {
      const a = antwortDaten(e, 'erfasst', this.t.dateiOhneName);
      this.host?.vormerken(a as unknown as Record<string, unknown>);
      this.ansagen(`${zusammenfassung(this.t, a)}. ${this.t.rollen(rollenZahlen(e))}`);
    } else {
      this.ansagen(this.t.nichtsGefunden);
    }
    this.zeichne(this.zustand === 'fehler' ? 's:fehler' : undefined);
  }

  private umschalten(pfad: string): void {
    if (this.offen.has(pfad)) this.offen.delete(pfad);
    else this.offen.add(pfad);
    this.zeichne();
  }

  private mehrUmschalten(was: string): void {
    if (!this.mehr.delete(was)) this.mehr.add(was);
    this.zeichne();
  }

  /** „Nur Namen senden (nichts hochladen)“: die Auswahl mit Ort namen — auch nach dem Ende von „Hier im Chat“. */
  private namenSenden(): void {
    if (!this.erfassung || this._beschaeftigt || (wegAktiv(this.sicht()) && this.chat.lauf?.phase !== 'halt')) return;
    const a = namenAntwort(this.erfassung, this.t.dateiOhneName);
    const text = this.t.blaseNamen(a.struktur.name || this.t.auswahl, umfang(this.t, a.zahlen));
    this.host?.antworten(a as unknown as Record<string, unknown>, text);
  }

  private zuruecksetzen(): void {
    if (this.chat.laeuft() || this.uebertragen.laeuft() || abgelegtInWlo(this.uebertragen)) return;
    this.chat.zuruecksetzen();
    this.uebertragen.zuruecksetzen();
    this.erfassung = null;
    this.gemerkt = new Map();
    this.zustand = 'leer';
    this.host?.vormerken(null);
    this.zeichne();
  }

  private ansagen(text: string): void {
    this.status.textContent = text;
  }

  // ── Darstellung ──────────────────────────────────────────────────────────────

  /** Neu zeichnen; lag der Fokus im Modul, geht er zurück — oder auf `ziel` (ein neuer Fehler). */
  private zeichne(ziel?: string): void {
    if (!this._kontext) return;
    const bisher = (this.wurzel.activeElement as HTMLElement | null)?.dataset?.['fokus'];
    const fokus = bisher && (ziel ?? bisher);
    for (const b of this.rollende()) this.rollstand.set(b.dataset['rollt']!, b.scrollTop);
    if (!wegAktiv({ chat: this.chat, uebertragen: this.uebertragen })) this.auswahlOffen = false;
    const sicht = this.sicht();
    this.inhalt.replaceChildren(...ansichtTeile(sicht));
    // Erst der Rollstand, dann der Fokus: im noch oben stehenden Baum rollte `focus()` sonst den ganzen Chat zur Zeile
    for (const b of this.rollende()) b.scrollTop = this.rollstand.get(b.dataset['rollt']!) ?? 0;
    const phase = this.phase();
    this.fokusZurueck(fokus, sicht, fokus === bisher, phase === this.gezeichnet);
    this.gezeichnet = phase;
  }

  /** Was gerade läuft oder dasteht; je Datei wechselt es nicht (Senden und Lesen im Chat sind eins, Prüfen und
   *  Vorbereiten auch). */
  private phase(): string {
    const [wlo, chat] = [this.uebertragen.lauf?.phase, this.chat.lauf?.phase];
    return [this.zustand, wlo === 'vorbereiten' ? 'pruefen' : wlo, chat === 'liest' ? 'sendet' : chat].join();
  }

  /** Die rollenden Bereiche, die gerade zu sehen sind (in einem zugeklappten `details` meldeten sie null). */
  private rollende(): HTMLElement[] {
    return [...this.inhalt.querySelectorAll<HTMLElement>('[data-rollt]')].filter((b) => !b.closest('details:not([open])'));
  }

  /** `bleibt`: der Fokus lag schon auf diesem Schlüssel — ein Bedienelement rollt dann nichts. Eine Zustandszeile
   *  (`tabindex=-1`) teilt ihren Schlüssel mit anderen Phasen: wechselt die Phase, holt der Browser sie ins Bild (Fehler,
   *  Halt und Fertig warten auf die Person), sonst bleibt der Chat, wohin die Person ihn gerollt hat. */
  private fokusZurueck(fokus: string | undefined, sicht: UploadSicht, bleibt: boolean, gleichePhase: boolean): void {
    if (!fokus) return;
    // Vergleich statt Selektor: der Schlüssel enthält Ordnernamen (beliebige Zeichen).
    const alle = [...this.inhalt.querySelectorAll<HTMLElement>('[data-fokus]')];
    // Verschwand das fokussierte Element (Auswahl, Hochladen, Zurücksetzen), geht der Fokus auf den
    // neuen Stand bzw. den Anfang — nie auf `body` (Review U3-1, Befund 2). Lag er nicht im Modul, bleibt er.
    const ersatz = nurLesenOhneStapel(sicht) ? 's:nurlesen' : this.uebertragen.lauf ? 's:ablage' : this.chat.lauf ? 's:chat'
      : this.zustand === 'erfasst' ? 's:befund' : this.zustand === 'fehler' ? 's:fehler' : this.zustand === 'liest' ? 's:liest' : 'k:waehle=ordner';
    // Ein gesperrtes Bedienelement nimmt keinen Fokus — dann das Ersatzziel (Review U3-3b, Befund 5); ebenso eins
    // im zugeklappten „Ausgewählte Dateien und Rollen“ (UK-5).
    const frei = (x: HTMLElement) => !(x as HTMLButtonElement).disabled
      && (x.tagName === 'SUMMARY' || !x.closest('details:not([open])'));
    const selbes = alle.find((x) => x.dataset['fokus'] === fokus && frei(x));
    if (selbes) selbes.focus({ preventScroll: bleibt && (gleichePhase || selbes.tabIndex >= 0) });
    else alle.find((x) => x.dataset['fokus'] === ersatz)?.focus();
  }

  /** Das Abbild des Zustands für die Darstellung (`upload-ansicht.ts`). */
  private sicht(): UploadSicht {
    return {
      t: this.t, sprache: this.sprache, daten: this._daten, kontext: this._kontext, zustand: this.zustand,
      erfassung: this.erfassung, offen: this.offen, mehr: this.mehr,
      auswahlOffen: this.auswahlOffen, auswahlUmschalten: (offen) => { this.auswahlOffen = offen; }, beschaeftigt: this._beschaeftigt, auswahlFest: this.auswahlFest(),
      ort: this.ort, erschliessen: this.erschliessen, chat: this.chat, uebertragen: this.uebertragen,
      link: (url) => this.host?.link(url) ?? { href: '', hinweis: '' },
    };
  }
}

/** Flach verglichen: dieselben Werte heißen derselbe Kontext, auch als neues Objekt. */
function gleicherKontext(a: ModulKontext, b: ModulKontext): boolean {
  const ka = Object.keys(a) as (keyof ModulKontext)[];
  return ka.length === Object.keys(b).length && ka.every((k) => a[k] === b[k]);
}

/** Pflicht aus dem Element-Vertrag: ein zweites Laden des Bündels definiert nicht noch einmal. */
export function definiere(): void {
  if (!customElements.get(ELEMENT)) customElements.define(ELEMENT, UiUploadElement);
}

definiere();
