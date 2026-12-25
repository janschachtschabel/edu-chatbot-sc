/**
 * Themenbaum ↔ Bearbeitungsansicht der Gastseite (Plan 2026-12-15, TE-2/TE-3, RE-6…RE-9).
 *
 * Raus: jeder Stand eines offenen Strukturentwurfs geht als `collectionTreeProposed` an das
 * Element (`bubbles` + `composed` — er erreicht einen Zuhörer an `document.body`), entprellt nach
 * jeder Änderung, sofort auf den Knopf „In großer Ansicht bearbeiten“ (`intent: 'edit'`).
 * Herein: `collectionTreeConfirmed` (oder `confirmCollectionTree(detail)`) bringt einen Baum
 * zurück; das Backend prüft ihn wie eine Eingabe der Person. Ist der Block noch offen, nimmt er den
 * Stand an Ort und Stelle an (beliebig oft, der jüngste gilt); sonst öffnet eine Direktaktion einen
 * neuen Entwurf. Nichts davon schreibt nach WLO.
 *
 * Immer an, außer mit `collection-tree-events="false"` (die Shell fragt `aktiv()`); dann gibt es weder
 * Ereignisse noch einen Rückweg. Der Server merkt sich nichts: `proposal_id` ist die Kennung des
 * Blocks, die Revision zählt dieses Widget.
 *
 * Plan 2026-12-15, TV-5 (NV-1): die Blockdaten SIND der Baum v2 — keine Umrechnung mehr. Die
 * Systemfelder des Chatbots stehen unter `metadata.generation.boerdi` (`uebernahme`, `gelesen`); an
 * die Gastseite geht der Baum ohne `boerdi` (das Backend filtert, `strukturentwurf_redaktion`).
 */
import type { UiBlock } from '@boerdi/ui-module';
import type { EntwurfDaten } from '@boerdi/ui-module/_baum/baum-format';

import type { ChatMessage } from '../grouping/message-types';
import { jsonBytes, STRUKTUR_HOECHSTENS_BYTES } from './json-groesse';

export const COLLECTION_TREE_PROPOSED = 'collectionTreeProposed';
export const COLLECTION_TREE_CONFIRMED = 'collectionTreeConfirmed';
/** TV-8 (Backend-Review 2, B3): höchstens alle 2 s — unter der Drossel des Backends (30 je Minute und Adresse). */
export const ENTPRELLUNG_MS = 2000;
const MODUL = 'ui_strukturentwurf';
/** TV-8 (Review, NIT 10): nur Entwürfe im Baum v2 (Manifest-Version 2) — alte Blöcke (@1) verarbeitet
 *  das Modul nicht mehr, sie gehen auch nicht an die Gastseite. */
const VERSION = 2;
/** Felder einer Antwort — sie gehören nicht zum Stand, den die Gastseite sieht. */
const NICHT_STAND = new Set(['uebernommen', 'bearbeitet']);
/** Systemfelder unter `metadata.generation.boerdi` — ebenso nicht. */
const NICHT_STAND_BOERDI = new Set(['uebernahme', 'gelesen']);

export type Absicht = 'update' | 'edit';

export interface CollectionTreeUmschlag {
  readonly type: 'boerdi.collection-tree';
  readonly version: 1;
  readonly proposal_id: string;
  readonly revision: number;
  readonly intent: Absicht;
  readonly in_ablauf: boolean;
  readonly tree: Record<string, unknown>;
}

export interface CollectionTreeErgebnis {
  readonly ok: boolean;
  /** `aus`, `ungueltig`, `unbekannt`, `veraltet`, `wartet`, `abgelehnt`, `fehler` — nie Text des
   *  Servers. `veraltet`: die Person hat den Entwurf inzwischen geändert (oder `based_on_revision` ist
   *  älter als der jüngste Vorschlag); `wartet`: der neue Entwurf aus dem letzten Baum entsteht noch. */
  readonly grund?: string;
}

export interface CollectionTreeDeps {
  aktiv(): boolean;
  element(): HTMLElement;
  sessionId(): string;
  messages(): readonly ChatMessage[];
  vorschlag(daten: Record<string, unknown>, signal: AbortSignal): Promise<Record<string, unknown>>;
  ausRedaktion(basis: Record<string, unknown>, tree: Record<string, unknown>, signal: AbortSignal):
    Promise<{ daten: Record<string, unknown>; hinweise: string[] }>;
  /** Den offenen Block an Ort und Stelle durch `daten` ersetzen. */
  blockErsetzen(nachrichtId: string, blockId: string, daten: Record<string, unknown>): void;
  /** Ein neuer Entwurf (Direktaktion `apply_collection_tree`), wenn der Block nicht mehr offen ist;
   *  löst mit der `block_id` des neuen Entwurfs auf — `null`, wenn keiner entstand. */
  neuerEntwurf(daten: Record<string, unknown>): Promise<string | null>;
  /** Zeit — in Tests ersetzbar. */
  zeitgeber?: { setTimeout: typeof setTimeout; clearTimeout: typeof clearTimeout };
}

interface Stand {
  nachrichtId: string;
  daten: Record<string, unknown>;
  revision: number;
  zaehler: number;
  /** Der zuletzt hinausgegebene oder übernommene Stand (:func:`schluessel`) — derselbe Stand geht
   *  nicht noch einmal hinaus: weder beim Neuzeichnen ohne Änderung noch als Echo einer Übernahme
   *  (Review TE, MAJOR 2). */
  zuletztGesehen: string | null;
  /** Zählt jede Änderung der Person — eine Übernahme danach wäre veraltet (Review TE, MINOR 7). */
  aenderungen: number;
}

/** Ein Stand ohne Antwort- und Systemfelder (TV-5: die Systemfelder unter `metadata.generation.boerdi`). */
export function standDaten(daten: Record<string, unknown>): Record<string, unknown> {
  const stand = Object.fromEntries(Object.entries(daten).filter(([k]) => !NICHT_STAND.has(k)));
  const meta = stand['metadata'];
  const gen = reinesObjekt(meta) ? meta['generation'] : undefined;
  const boerdi = reinesObjekt(gen) ? gen['boerdi'] : undefined;
  if (!reinesObjekt(meta) || !reinesObjekt(gen) || !reinesObjekt(boerdi)) return stand;
  const ohne = Object.fromEntries(Object.entries(boerdi).filter(([k]) => !NICHT_STAND_BOERDI.has(k)));
  return { ...stand, metadata: { ...meta, generation: { ...gen, boerdi: ohne } } };
}

/** Die Daten mit der Übernahme-Angabe unter `metadata.generation.boerdi.uebernahme` (das Modul liest
 *  sie dort: steigt der Zähler, übernimmt es den Stand). */
export function mitUebernahme(daten: Record<string, unknown>, uebernahme: Record<string, unknown>): Record<string, unknown> {
  const meta = reinesObjekt(daten['metadata']) ? daten['metadata'] : {};
  const gen = reinesObjekt(meta['generation']) ? meta['generation'] : {};
  const boerdi = reinesObjekt(gen['boerdi']) ? gen['boerdi'] : {};
  return { ...daten, metadata: { ...meta, generation: { ...gen, boerdi: { ...boerdi, uebernahme } } } };
}

/** Ein Stand als Text zum Vergleichen: sortierte Schlüssel, ohne leere Listen und leere Werte —
 *  der Server liefert `subcollections: []` an jedem Blatt, das Modul lässt sie weg. */
export function schluessel(wert: unknown): string {
  return JSON.stringify(wert, (_k, v: unknown) => {
    if (!v || typeof v !== 'object' || Array.isArray(v)) return v;
    return Object.fromEntries(Object.entries(v as Record<string, unknown>)
      .filter(([, w]) => w !== undefined && w !== null && !(Array.isArray(w) && w.length === 0))
      .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)));
  });
}

const entwurf = (b: UiBlock) => b.modul === MODUL && b.version === VERSION;
const offenerEntwurf = (b: UiBlock) => entwurf(b) && b.art === 'abfragen' && b.status === 'offen';

/** Der offene Entwurf aus einer Nachricht, die nach `vorher` dazukam — die Antwort der Direktaktion
 *  (die Shell lässt während ihres Zugs keinen anderen laufen). */
export function neuerOffenerEntwurf(msgs: readonly ChatMessage[], vorher: ReadonlySet<string>): string | null {
  for (const m of msgs) {
    if (vorher.has(m.id)) continue;
    const b = (m.ui?.ui_bloecke ?? []).find(offenerEntwurf);
    if (b) return b.block_id;
  }
  return null;
}

function reinesObjekt(wert: unknown): wert is Record<string, unknown> {
  return !!wert && typeof wert === 'object' && !Array.isArray(wert);
}

export class CollectionTreeBruecke {
  private readonly staende = new Map<string, Stand>();
  private readonly gesehen = new Set<string>();
  private readonly uhren = new Map<string, ReturnType<typeof setTimeout>>();
  private zuletzt: string | null = null;
  /** Review TE, MAJOR 4: ein Vorschlag, dessen Block nicht mehr offen war, lebt im neuen Entwurf
   *  weiter — weitere Bäume dazu gehen dorthin, statt je einen neuen Zug auszulösen. */
  private readonly nachfolger = new Map<string, string>();
  private wartetAufNachfolger: string | null = null;
  private kette: Promise<unknown> = Promise.resolve();
  private abbruch = new AbortController();

  constructor(private readonly deps: CollectionTreeDeps) {}

  private get zeit() {
    return this.deps.zeitgeber ?? { setTimeout: globalThis.setTimeout.bind(globalThis), clearTimeout: globalThis.clearTimeout.bind(globalThis) };
  }

  /** Neue offene Entwürfe im Verlauf melden (nach jedem Zug und nach dem Laden des Verlaufs). */
  neueBloecke(msgs: readonly ChatMessage[]): void {
    if (!this.deps.aktiv()) return;
    for (const msg of msgs) {
      for (const b of msg.ui?.ui_bloecke ?? []) {
        if (!offenerEntwurf(b) || this.gesehen.has(b.block_id)) continue;
        this.gesehen.add(b.block_id);
        this.melden(msg.id, b.block_id, b.daten as Record<string, unknown>, 'update');
      }
    }
  }

  /** Einen Stand melden: `update` entprellt, `edit` sofort. */
  melden(nachrichtId: string, blockId: string, daten: Record<string, unknown> | null, absicht: Absicht): void {
    if (!this.deps.aktiv() || !reinesObjekt(daten) || !this.istEntwurf(nachrichtId, blockId)) return;
    const stand = standDaten(daten);
    const neu = schluessel(stand);
    const alt = this.staende.get(blockId);
    if (absicht === 'update' && alt && alt.zuletztGesehen === neu) return;
    const eintrag: Stand = alt ?? { nachrichtId, daten: stand, revision: 0, zaehler: 0, zuletztGesehen: null, aenderungen: 0 };
    if (alt && alt.zuletztGesehen !== neu) eintrag.aenderungen += 1;
    eintrag.daten = stand;
    eintrag.nachrichtId = nachrichtId;
    eintrag.zuletztGesehen = neu;
    this.staende.set(blockId, eintrag);
    this.zuletzt = blockId;
    const uhr = this.uhren.get(blockId);
    if (uhr !== undefined) this.zeit.clearTimeout(uhr);
    if (absicht === 'edit') {
      this.uhren.delete(blockId);
      void this.senden(blockId, absicht);
      return;
    }
    this.uhren.set(blockId, this.zeit.setTimeout(() => {
      this.uhren.delete(blockId);
      void this.senden(blockId, absicht);
    }, ENTPRELLUNG_MS));
  }

  /** Die Person hat den Entwurf geändert, aber der Stand geht nicht mit (über dem Deckel). Er zählt nur, damit eine
   *  laufende Übernahme ihn nicht überschreibt; Neuzeichnen ohne Änderung zählt wie in `melden` nicht. */
  geaendert(blockId: string, daten: Record<string, unknown>): void {
    const stand = this.staende.get(blockId);
    const neu = schluessel(standDaten(daten));
    if (!stand || stand.zuletztGesehen === neu) return;
    stand.aenderungen += 1;
    stand.zuletztGesehen = neu;
  }

  private async senden(blockId: string, absicht: Absicht): Promise<void> {
    const stand = this.staende.get(blockId);
    if (!stand) return;
    // TV-8 (Review 2, MINOR 5): über dem Deckel lehnte das Backend mit 413 ab — gar nicht erst senden;
    // den Grund zeigt das Modul selbst (es misst denselben Stand)
    if (jsonBytes(stand.daten) > STRUKTUR_HOECHSTENS_BYTES) {
      console.warn('boerdi: Themenbaum zu groß für die Gastseite — nicht gesendet');
      return;
    }
    const revision = ++stand.revision;
    // vor dem Warten festhalten: nach `zuruecksetzen` gilt ein neuer Abbruch (Review TE, NIT 10)
    const signal = this.abbruch.signal;
    let tree: Record<string, unknown>;
    try {
      tree = await this.deps.vorschlag(stand.daten, signal);
    } catch (err) {
      if (!signal.aborted) console.warn('boerdi: Themenbaum nicht an die Gastseite gegeben —', kurz(err));
      return;
    }
    // ein jüngerer Stand ist schon unterwegs: dieser ist überholt
    if (stand.revision !== revision || signal.aborted || !this.deps.aktiv()) return;
    const umschlag: CollectionTreeUmschlag = {
      type: 'boerdi.collection-tree', version: 1, proposal_id: blockId, revision, intent: absicht,
      in_ablauf: this.inAblauf(stand.nachrichtId), tree,
    };
    this.deps.element().dispatchEvent(new CustomEvent(COLLECTION_TREE_PROPOSED, {
      detail: umschlag, bubbles: true, composed: true,
    }));
  }

  private inAblauf(nachrichtId: string): boolean {
    return !!this.deps.messages().find((m) => m.id === nachrichtId)?.ui?.ablauf;
  }

  private istEntwurf(nachrichtId: string, blockId: string): boolean {
    return this.deps.messages().some((m) => m.id === nachrichtId
      && (m.ui?.ui_bloecke ?? []).some((b) => b.block_id === blockId && entwurf(b)));
  }

  private blockOffen(nachrichtId: string, blockId: string): boolean {
    return this.deps.messages().some((m) => m.id === nachrichtId
      && (m.ui?.ui_bloecke ?? []).some((b) => b.block_id === blockId && offenerEntwurf(b)));
  }

  /** Der Übernahme-Zähler, den das Modul an diesem Block schon gesehen hat (0: keiner). */
  private blockZaehler(nachrichtId: string, blockId: string): number {
    const block = this.deps.messages().find((m) => m.id === nachrichtId)?.ui?.ui_bloecke?.find((b) => b.block_id === blockId);
    const z = (block?.daten as Partial<EntwurfDaten> | undefined)?.metadata?.generation?.boerdi?.uebernahme?.zaehler;
    return typeof z === 'number' ? z : 0;
  }

  /** Ein Baum von der Gastseite — der Reihe nach, damit der jüngste zuletzt gilt. */
  bestaetigen(detail: unknown): Promise<CollectionTreeErgebnis> {
    const lauf = this.kette.then(() => this.uebernehmen(detail));
    this.kette = lauf.catch(() => undefined);
    return lauf;
  }

  private async uebernehmen(detail: unknown): Promise<CollectionTreeErgebnis> {
    if (!this.deps.aktiv()) return { ok: false, grund: 'aus' };
    if (!reinesObjekt(detail) || !reinesObjekt(detail['tree'])) return { ok: false, grund: 'ungueltig' };
    const kennung = detail['proposal_id'];
    // RE-8a: ob die Redaktion die Kennung zurückgibt, ist offen — ohne sie gilt der jüngste Vorschlag
    let blockId = typeof kennung === 'string' ? kennung : kennung == null ? this.zuletzt : null;
    if (blockId && this.wartetAufNachfolger === blockId) return { ok: false, grund: 'wartet' };
    for (let n = 0; blockId && this.nachfolger.has(blockId) && n < 50; n += 1) blockId = this.nachfolger.get(blockId) ?? null;
    const stand = blockId ? this.staende.get(blockId) : undefined;
    if (!blockId || !stand) {
      console.warn('boerdi: collectionTreeConfirmed verworfen — kein Vorschlag dieser Sitzung');
      return { ok: false, grund: 'unbekannt' };
    }
    const basis = detail['based_on_revision'];
    if (typeof basis === 'number' && kennung === blockId && basis < stand.revision) {
      return { ok: false, grund: 'veraltet' };
    }
    const signal = this.abbruch.signal;
    const aenderungen = stand.aenderungen;
    let ergebnis: { daten: Record<string, unknown>; hinweise: string[] };
    try {
      ergebnis = await this.deps.ausRedaktion(stand.daten, detail['tree'], signal);
    } catch (err) {
      const status = (err as { status?: number })?.status;
      console.warn('boerdi: Themenbaum der Gastseite nicht übernommen —', kurz(err));
      // TV-8 (Review 2, MINOR 6): auch 413 (über 1 000 000 Bytes) ist eine Ablehnung des Baums
      return { ok: false, grund: status === 422 || status === 413 ? 'abgelehnt' : 'fehler' };
    }
    if (signal.aborted) return { ok: false, grund: 'fehler' };
    // die Person hat währenddessen weiter bearbeitet: ihr Stand gilt (Review TE, MINOR 7)
    if (stand.aenderungen !== aenderungen) return { ok: false, grund: 'veraltet' };
    if (this.blockOffen(stand.nachrichtId, blockId)) {
      // der Server zählt mit (`apply_collection_tree` beginnt bei 1): das Modul nimmt nur einen höheren an
      stand.zaehler = Math.max(stand.zaehler, this.blockZaehler(stand.nachrichtId, blockId)) + 1;
      stand.daten = standDaten(ergebnis.daten);
      stand.zuletztGesehen = schluessel(stand.daten);
      const uhr = this.uhren.get(blockId);
      if (uhr !== undefined) {
        this.zeit.clearTimeout(uhr);
        this.uhren.delete(blockId);
      }
      const uebernahme: Record<string, unknown> = { quelle: 'redaktion', zaehler: stand.zaehler };
      if (ergebnis.hinweise.length) uebernahme['hinweise'] = ergebnis.hinweise.slice(0, 10);
      this.deps.blockErsetzen(stand.nachrichtId, blockId, mitUebernahme(ergebnis.daten, uebernahme));
    } else {
      if (this.wartetAufNachfolger) return { ok: false, grund: 'wartet' };
      // Nachfolger nur aus der Antwort der Direktaktion; das Warten endet immer, auch ohne Block
      // (Nach-Review TE, MAJOR 2)
      const alt = blockId;
      this.wartetAufNachfolger = alt;
      void this.deps.neuerEntwurf(ergebnis.daten)
        .then((neu) => { if (neu && !signal.aborted) this.nachfolger.set(alt, neu); }, () => undefined)
        .finally(() => { if (this.wartetAufNachfolger === alt) this.wartetAufNachfolger = null; });
    }
    return { ok: true };
  }

  /** Neue Sitzung: alte Vorschläge gelten nicht mehr. */
  zuruecksetzen(): void {
    this.beenden();
    this.abbruch = new AbortController();
  }

  beenden(): void {
    this.abbruch.abort();
    for (const uhr of this.uhren.values()) this.zeit.clearTimeout(uhr);
    this.uhren.clear();
    this.staende.clear();
    this.gesehen.clear();
    this.nachfolger.clear();
    this.wartetAufNachfolger = null;
    this.zuletzt = null;
  }
}

function kurz(err: unknown): string {
  const status = (err as { status?: number })?.status;
  return typeof status === 'number' ? `HTTP ${status}` : err instanceof Error ? err.name : 'Fehler';
}
