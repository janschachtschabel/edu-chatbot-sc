/**
 * Cards-/Pagination-Aktionen (Sammlung durchstöbern, Lernpfad generieren,
 * Karten-Fenster erweitern, Nachladen) — extrahiert aus
 * ``chat.component.ts`` (Frontend-Split, 2026-07-09).
 *
 * Plain functions — die Aktionen halten keinen eigenen State; alles lebt
 * in der Message-Liste der Komponente. Live-Zustand kommt als
 * :class:`CollectionActionsContext` mit deferred Arrows herein (Muster
 * ``ContextGreetingContext``): ``api``/``sessionId``/``isLoading``/``messages``
 * werden pro Aufruf frisch gelesen — die Bestands-Spec ersetzt
 * ``comp.api`` NACH Konstruktion durch einen Instanz-Fake, deshalb darf
 * hier nichts eager gebunden werden. Bodies verbatim übernommen —
 * KEINE Logik-Änderung. NEU: Imports umgehängt (``WloCard`` → ``../cards``,
 * Response-/Message-Modell → ``../grouping/message-types``).
 *
 * C1-b4: übersetzt werden die **Fehler-Bubbles**, nicht die gesendeten Texte
 * (``Inhalte der Sammlung "…"`` usw.). Letztere sind die Anweisung ans Backend
 * bzw. Modell — deutsch nach dem C1-Entscheid „Sprachdirektive im Prompt" — und
 * stehen so auch im gespeicherten Verlauf; eine Übersetzung machte die Historie
 * sprachabhängig.
 */
import type { AblageRolle, AblageSchritt } from '@boerdi/ui-module';
import { TREFFERLISTE } from '@boerdi/ui-module/_vertrag/modul-namen';

import { WloCard } from '../cards/card-types';
import {
  ChatMessage, ChatResponse, DebugInfo, PaginationInfo, UiInfo,
  QueryMetaEntry, WebLink, TopicPageView,
} from '../grouping/message-types';
import type { TranslateFn } from '../i18n/i18n';
import { fehlerKurz } from '../obs/fehler-kurz';
import { freigabeWiederOffen, offeneFragenSchliessen } from '../ui-bloecke/fragen-status';
import { drosselHinweis, fristHinweis, sicherAbgelehnt } from '../stream/http-fehler';
import { sitzungsWache } from '../session/session-id';

/** Live-Zustand/Seiteneffekte der ChatComponent, die die Aktionen
 *  brauchen — als deferred Arrows (Muster: ``ContextGreetingContext``). */
export interface CollectionActionsContext {
  /** ``ApiService.sendMessage`` mit LIVE-``sessionId`` der Komponente.
   *  Arg-Reihenfolge wie ``ApiService.sendMessage`` ab Position 2
   *  (message, env, action, actionParams). */
  sendMessage: (
    message: string, env: any, action?: string,
    actionParams?: Record<string, any>,
    /** `fragenOffen`: ein Zug, den das Widget von sich aus schickt (automatisches Abholen) — offene
     *  Fragen anderer Module bleiben offen (Querschnitts-Review M1). */
    opts?: { readonly fragenOffen?: boolean },
  ) => Promise<ChatResponse>;
  /** LIVE-Sitzungs-ID: ein Vorgang gehört der Sitzung, in der er begann
   *  (`sitzungsWache`, Paket 3 T6). */
  sessionId: () => string;
  /** Globales ``isLoading``-Flag der Komponente (Turn-Serialisierung). */
  isLoading: () => boolean;
  setLoading: (v: boolean) => void;
  /** Regel C der Chip-Warteschlange (Plan 2026-11-20 „Drittes Review“): gleich erscheint eine
   *  Antwort, um die niemand bat (das automatische Abholen) — Schonfrist für die Standard-Chips. */
  ungefragt: () => void;
  /** Message-Signal der Komponente: Snapshot-Read + Update-Reducer. */
  messages: () => ChatMessage[];
  updateMessages: (updater: (msgs: ChatMessage[]) => ChatMessage[]) => void;
  /** Message-State-Reducer der Komponente (Signaturen unverändert). */
  addBotMessage: (
    content: string, isLoading?: boolean, cards?: WloCard[],
    quickReplies?: string[], ui?: UiInfo,
    pagination?: PaginationInfo | null, queryMetas?: QueryMetaEntry[],
    webLinks?: WebLink[],
    displayRules?: Record<string, any>, topicPage?: TopicPageView | null,
  ) => string;
  removeMessage: (id: string) => void;
  /** Setzt ``scrollTargetId`` (konsumiert in ``ngAfterViewChecked``). */
  setScrollTarget: (id: string) => void;
  /** Debug-Panel: Debug-Block (nur mit Freigabe, sonst `null`) und `ui` der Antwort. */
  setLatestDebug: (debug: DebugInfo | null | undefined, ui?: UiInfo) => void;
  /** K2b: die Sperre eines wartenden Auftragsschritts (`eingabe_gesperrt` der Antwort). */
  setEingabeGesperrt?: (gesperrt: boolean) => void;
  /** Was die Antwort über die Anmeldung sagt (abgewiesen, Frist, Name) — wie nach einem getippten Zug. */
  anmeldungAuswerten: (resp: ChatResponse) => void;
  /** Komponenten-``dispatchPageAction`` (host callback + Output + window-Event). */
  dispatchPageAction: (pa: { action: string; payload: any } | null | undefined) => void;
  /** ``messagesContainer?.nativeElement`` — LIVE (ViewChild füllt sich
   *  erst nach dem ersten Render); ``undefined`` toleriert. */
  messagesContainer: () => HTMLElement | undefined;
  /** Übersetzer für die Fehler-Bubbles (C1-b4). Über den Kontext wie alles
   *  andere hier — die Aktionen sind Modul-Funktionen ohne eigenen Zustand. */
  t: TranslateFn;
  /** U1-h: Unterthemen eines Knotens (`ChatApiClient.themenbaumZweig` mit LIVE-Sitzung). */
  ladeZweig: (nodeId: string, signal?: AbortSignal) => Promise<Record<string, unknown>>;
  /** U3-2c: ein Dokument aus `ui_upload` (`ChatApiClient.dokumentHochladen` mit LIVE-Sitzung). */
  ladeDokument: (blockId: string, datei: File, onFortschritt: ((anteil: number) => void) | undefined,
    signal?: AbortSignal, rolle?: AblageRolle) => Promise<Record<string, unknown>>;
  /** U3-3b: ein Schritt der Ablage aus `ui_upload` (`ChatApiClient.ablageSchritt` mit LIVE-Sitzung). */
  ladeAblage: (blockId: string, schritt: AblageSchritt, signal?: AbortSignal) => Promise<Record<string, unknown>>;
  /** K1b: Stand eines Ablauf-Auftrags (`ChatApiClient.auftragStand` mit LIVE-Sitzung). */
  ladeAuftragStand: (ablauf: string, kuerzel: string, signal?: AbortSignal) => Promise<Record<string, unknown>>;
}

/** Was eine Karten-Aktion ausmacht: gesendeter Text (bleibt deutsch — er ist die Anweisung ans
 *  Backend, kein Oberflächentext), Direktaktion samt Parametern, Fehlertext und Protokollzeile. */
interface KartenAktionAuftrag {
  readonly nachricht: string;
  readonly aktion: string;
  readonly parameter: Record<string, string | boolean>;
  /** Kein Zug der Person: offene Fragen anderer Module bleiben offen (M1). */
  readonly fragenOffen?: boolean;
  readonly fehlerSchluessel: string;
  readonly protokoll: string;
  /** Das Senden scheiterte (nie nach einem Sitzungswechsel); ein zurückgegebener Schlüssel ersetzt den Fehlertext. */
  readonly gescheitert?: (err: unknown) => string | undefined;
  /** Eine Antwort kam (nie nach einem Sitzungswechsel); `false`: sie zählt nicht als gesendet. */
  readonly angekommen?: (resp: ChatResponse) => boolean;
}

/** Der gemeinsame Ablauf der Karten-Aktionen: Loading-Bubble → sendMessage → Render →
 *  Scroll/Debug/PageAction, im Fehlerfall die übersetzte Fehler-Bubble. Seit U1-e eine Stelle
 *  statt vier fast wortgleicher Kopien (Upgrade-Pfad des früheren `simplify:`-Vermerks).
 *
 *  Kam eine Antwort an, ist der Zug gesendet: ein Fehler danach betrifft nur ihre Anzeige
 *  (Review UE-E, letzte Gegenprüfung) — nie `gescheitert`, nie „kam nicht an“. */
async function runCardAction(
  auftrag: KartenAktionAuftrag, title: string, ctx: CollectionActionsContext,
): Promise<boolean> {
  if (ctx.isLoading()) return false;
  const veraltet = sitzungsWache(() => ctx.sessionId());
  ctx.setLoading(true);
  const loadingId = ctx.addBotMessage('', true);
  let gesendet = true;
  let angekommen = false;
  let blase = '';

  try {
    const resp = await ctx.sendMessage(auftrag.nachricht, undefined, auftrag.aktion, auftrag.parameter,
      ...(auftrag.fragenOffen ? [{ fragenOffen: true }] : []));
    if (veraltet()) return false;
    angekommen = true;
    gesendet = auftrag.angekommen?.(resp) ?? true;
    // Review Q1, Befund 5: das Backend kennt EINE offene Frage je Sitzung. Bringt die Antwort eine neue,
    // ist die alte dort ersetzt — hier also ebenso veraltet (ihr Stapel läuft trotzdem weiter, M2).
    if (auftrag.fragenOffen && resp.ui?.ui_bloecke?.some((b) => b.art === 'abfragen')) {
      ctx.updateMessages(offeneFragenSchliessen);
    }
    ctx.removeMessage(loadingId);
    if (auftrag.fragenOffen) ctx.ungefragt();   // von selbst geschickt: die Antwort kann eine Vorschau sein
    blase = ctx.addBotMessage(resp.content, false, resp.cards, resp.quick_replies, resp.ui, resp.pagination, undefined, resp.web_links, resp.display_rules);
    ctx.setScrollTarget(blase);
    ctx.setLatestDebug(resp.debug, resp.ui);
    ctx.setEingabeGesperrt?.(resp.eingabe_gesperrt === true);
    ctx.anmeldungAuswerten(resp);
    ctx.dispatchPageAction(resp.page_action);
  } catch (err) {
    if (veraltet()) return false;
    if (angekommen) {
      console.warn('boerdi: Antwort nicht angezeigt —', fehlerKurz(err));
      if (!blase) {
        ctx.removeMessage(loadingId);
        ctx.setScrollTarget(ctx.addBotMessage(ctx.t('error.antwortAnzeige')));
      }
      ctx.setLoading(false);
      return gesendet;
    }
    console.warn(`boerdi: ${auftrag.protokoll} —`, fehlerKurz(err));
    ctx.removeMessage(loadingId);
    const eigener = auftrag.gescheitert?.(err);
    const errId = ctx.addBotMessage(eigener ? ctx.t(eigener) :
      drosselHinweis(ctx.t, err) ?? fristHinweis(ctx.t, err)
        ?? ctx.t(auftrag.fehlerSchluessel, { title }));
    ctx.setScrollTarget(errId);
    ctx.setLoading(false);
    return false;
  }
  ctx.setLoading(false);
  return gesendet;
}

/** Inhalte einer Sammlung als neuen Bot-Turn laden (Card-Button „Inhalte zeigen"). */
export async function browseCollection(
  nodeId: string, title: string, ctx: CollectionActionsContext,
): Promise<void> {
  await runCardAction({
    nachricht: `Inhalte der Sammlung "${title}"`, aktion: 'browse_collection',
    parameter: { collection_id: nodeId, title }, fehlerSchluessel: 'error.browseCollection',
    protokoll: 'Sammlung nicht geladen',
  }, title, ctx);
}

/** Volltext EINES Materials als neuen Bot-Turn holen (Card-Button
 *  „Inhalt anzeigen", M17).
 *
 *  Hinter `show_content_text` läuft bewusst KEIN Antwort-LLM: die Aktion
 *  liefert den Text unverändert als Inhaltsrahmen-Block (`ui.ui_bloecke`; Begründung im
 *  Backend-Modul `services/content_text_action.py`). Für diese Seite heißt
 *  das: nichts Besonderes zu tun — die Box steht an derselben Stelle der
 *  Render-Argumente wie bei M09/M10. */
export async function showContentText(
  nodeId: string, title: string, ctx: CollectionActionsContext,
): Promise<void> {
  await runCardAction({
    nachricht: `Inhalt von "${title}"`, aktion: 'show_content_text',
    parameter: { node_id: nodeId, title }, fehlerSchluessel: 'error.contentText',
    protokoll: 'Inhaltstext nicht geladen',
  }, title, ctx);
}

/** Lernpfad zu einer Sammlung generieren (Card-Button „Lernpfad"). */
export async function generateLearningPath(
  nodeId: string, title: string, ctx: CollectionActionsContext,
): Promise<void> {
  await runCardAction({
    nachricht: `Lernpfad für "${title}"`, aktion: 'generate_learning_path',
    parameter: { collection_id: nodeId, title }, fehlerSchluessel: 'error.learningPath',
    protokoll: 'Lernpfad nicht erzeugt',
  }, title, ctx);
}

/** Eine Sammlung als bearbeitbaren Strukturentwurf öffnen (Paket U2, „Als Entwurf bearbeiten“ im
 *  Themenbaum): neuer Zug ohne KI über die Direktaktion `edit_collection_as_draft`; die Antwort
 *  trägt einen `ui_strukturentwurf`-Block. */
export async function editCollectionAsDraft(
  nodeId: string, title: string, ctx: CollectionActionsContext,
): Promise<void> {
  await runCardAction({
    nachricht: `Gliederung "${title}" als Entwurf bearbeiten`, aktion: 'edit_collection_as_draft',
    parameter: { collection_id: nodeId, title }, fehlerSchluessel: 'error.draftFromCollection',
    protokoll: 'Entwurf nicht geladen',
  }, title, ctx);
}

/** Unterthemen eines Knotens im Themenbaum (Paket U1-h): das Modul hängt sie in denselben Baum.
 *  Kein Zug — keine Blase, kein Laden-Zustand der Shell (geht auch während eines Zugs). Bis U1-h
 *  öffnete die Direktaktion `show_collection_tree` einen neuen Baum als Antwort darunter.
 *  Wechselt die Sitzung während des Ladens, gehört das Ergebnis nicht mehr hierher
 *  (`sitzungsWache`): dann lehnt der Aufruf ab. Fehler gehen samt `status` an das Modul.
 *  `signal` bricht den Abruf ab (die Shell, wenn das Widget entfernt wird). */
export async function themenbaumZweig(
  nodeId: string, ctx: CollectionActionsContext, signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  const veraltet = sitzungsWache(() => ctx.sessionId());
  let daten: Record<string, unknown>;
  try {
    daten = await ctx.ladeZweig(nodeId, signal);
  } catch (err) {
    // U2 (Plan 2026-11-04 T-18): Art und HTTP-Status in die Konsole — ein Proxy vor dem Backend,
    // der `/api/ui/*` nicht durchreicht, zeigt sich als 404/405/502 (nie der Text, Paket 18E).
    console.warn('boerdi: Unterthemen nicht geladen —', fehlerKurz(err));
    throw err;
  }
  if (veraltet()) throw new Error('boerdi: Sitzung gewechselt — Zweig verworfen');
  return daten;
}

/** U3-2c: ein Dokument aus `ui_upload` lesen lassen — wie `themenbaumZweig` ohne Zug; ein Befund aus
 *  einer inzwischen gewechselten Sitzung gilt nicht (das Dokument liegt dann an der alten). */
export async function dokumentLesen(
  blockId: string, datei: File, onFortschritt: ((anteil: number) => void) | undefined,
  ctx: CollectionActionsContext, signal?: AbortSignal, rolle?: AblageRolle,
): Promise<Record<string, unknown>> {
  return ohneZug('Dokument', ctx, () => ctx.ladeDokument(blockId, datei, onFortschritt, signal, rolle));
}

/** U3-3b: ein Schritt der Ablage im persönlichen Bereich — wie das Dokument ohne Zug. */
export async function ablageSchritt(
  blockId: string, schritt: AblageSchritt, ctx: CollectionActionsContext, signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return ohneZug(`Ablage (${schritt.schritt})`, ctx, () => ctx.ladeAblage(blockId, schritt, signal));
}

/** K1b: der Stand eines Ablauf-Auftrags für `ui_fortschritt` — wie die Ablage ohne Zug. */
export async function auftragStand(
  ablauf: string, kuerzel: string, ctx: CollectionActionsContext, signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  return ohneZug('Auftrag (Stand)', ctx, () => ctx.ladeAuftragStand(ablauf, kuerzel, signal));
}

/** K1b: ein fertiger Auftrag wird im Zug der Person abgeholt — die Direktaktion hinter dem Knopf
 *  „Stand prüfen“, ohne Nutzerblase wie eine Karten-Aktion. Läuft schon ein Zug, geht nichts hin
 *  (`gesendet: false`; ebenso bei einem Fehler — die Fehlerblase steht dann im Chat); das Modul
 *  versucht es, sobald die Shell wieder frei ist, bzw. bietet „Ergebnis abholen“ an. */
export async function auftragAbholen(
  ablauf: string, ctx: CollectionActionsContext,
): Promise<{ gesendet: boolean }> {
  const gesendet = await runCardAction({
    // `automatisch`: das Backend schließt dabei keine offene Frage — ein laufender Upload-Stapel bleibt so
    // offen (M1). Eine Schreib-Abnahme verfällt dagegen wie nach jedem sichtbaren Zug (Review Q1, 1).
    nachricht: 'Stand prüfen', aktion: 'ablauf_auftrag_pruefen', parameter: { ablauf, automatisch: true },
    fehlerSchluessel: 'error.auftragAbholen', protokoll: 'Auftrag nicht abgeholt', fragenOffen: true,
  }, '', ctx);
  return { gesendet };
}

/** K2b: „Auftrag abbrechen“ aus `ui_fortschritt` — die Direktaktion ohne Nutzerblase; das Backend
 *  fragt erst nach („Ja, abbrechen“ als Schnellantwort). Läuft schon ein Zug: `gesendet: false`. */
export async function auftragAbbrechen(
  ablauf: string, ctx: CollectionActionsContext,
): Promise<{ gesendet: boolean }> {
  const gesendet = await runCardAction({
    nachricht: 'Auftrag abbrechen', aktion: 'ablauf_auftrag_abbrechen', parameter: { ablauf },
    fehlerSchluessel: 'error.auftragAbbrechen', protokoll: 'Auftrag nicht abgebrochen',
  }, '', ctx);
  return { gesendet };
}

/** Freigaben, bei denen offen ist, ob ein Klick ankam — bis eine Antwort kommt. */
const UNKLARE_FREIGABEN = new Set<string>();

/** Paket N4: „Freigeben“ bzw. „Abbrechen“ der Freigabe-Box eines schreibenden Auftrags — eine
 *  Direktaktion wie „Auftrag abbrechen“, gebunden an Ablauf und Kennung der Vorlage.
 *
 *  Review UE-E, Befund 1: scheitert das Senden, zeigt genau diese Box ihre Knöpfe wieder — auch wenn unklar ist,
 *  ob die Entscheidung ankam (`unklar`, eigener Satz). Ebenso, wenn die Antwort sagt, dass die Freigabe noch offen
 *  ist (`freigabe_offen`).
 *
 *  Garantiert ist nur: eine Kennung wird höchstens einmal eingelöst. Ein weiterer Klick mit ihr startet und stoppt
 *  nichts; die Antwort sagt, was aus der ersten Entscheidung wurde (`services/ablauf/auftrag_vermerk`). Nicht
 *  garantiert ist, dass der Stand immer bekannt ist — dann sagt der Satz „unklar“. */
export async function auftragFreigabe(
  entscheidung: 'freigeben' | 'verwerfen', ablauf: string, freigabe: string, ctx: CollectionActionsContext,
): Promise<{ gesendet: boolean; unklar?: true }> {
  const freigeben = entscheidung === 'freigeben';
  const schluessel = `${ablauf} ${freigabe}`;
  let unklar = false;
  const gesendet = await runCardAction({
    nachricht: freigeben ? 'Freigeben' : 'Abbrechen',
    aktion: freigeben ? 'ablauf_auftrag_freigeben' : 'ablauf_auftrag_verwerfen',
    parameter: { ablauf, id: freigabe },
    fehlerSchluessel: 'error.auftragFreigabe', protokoll: 'Freigabe nicht gesendet',
    gescheitert: (err) => {
      // Ein früherer Klick kann angekommen sein: eine Absage auf diesen widerlegt das nicht.
      unklar = !sicherAbgelehnt(err) || UNKLARE_FREIGABEN.has(schluessel);
      if (unklar) UNKLARE_FREIGABEN.add(schluessel);
      ctx.updateMessages((msgs) => freigabeWiederOffen(msgs, ablauf, freigabe));
      return unklar ? 'error.auftragFreigabeUnklar' : undefined;
    },
    angekommen: (resp) => {
      UNKLARE_FREIGABEN.delete(schluessel);
      if (!resp.freigabe_offen) return true;
      ctx.updateMessages((msgs) => freigabeWiederOffen(msgs, ablauf, freigabe));
      return false;
    },
  }, '', ctx);
  return { gesendet, ...(unklar ? { unklar } : {}) };
}

/** Ein Abruf eines Moduls ohne Zug: Fehler mit Art, Status und Code geloggt — nie der Dateiname
 *  (Datenschutz) und nie ein Text des Servers; eine inzwischen gewechselte Sitzung verwirft. */
async function ohneZug(
  was: string, ctx: CollectionActionsContext, abruf: () => Promise<Record<string, unknown>>,
): Promise<Record<string, unknown>> {
  const veraltet = sitzungsWache(() => ctx.sessionId());
  let ergebnis: Record<string, unknown>;
  try {
    ergebnis = await abruf();
  } catch (err) {
    console.warn(`boerdi: ${was} nicht gelungen —`, fehlerKurz(err));
    throw err;
  }
  if (veraltet()) {
    throw Object.assign(new Error(`boerdi: Sitzung gewechselt — ${was} verworfen`), { status: 0, code: 'sitzung' });
  }
  return ergebnis;
}

/** „Mehr anzeigen": Karten-Fenster einer Message um 5 erweitern.
 *
 *  Old visibleCardCount merken, damit wir nach dem Render zur ERSTEN
 *  neu enthüllten Card scrollen können — ohne den Scroll-Hint wirken
 *  die zusätzlichen Cards für den User "unsichtbar", weil sie unter
 *  der Scroll-Region des Messages-Containers erscheinen und die
 *  Pagination-Bar (mit aktualisierter "X von Y"-Zahl) den einzigen
 *  sofort sichtbaren Effekt zeigt. */
export function showMoreCards(msgId: string, ctx: CollectionActionsContext): void {
  const msg = ctx.messages().find(m => m.id === msgId);
  const previousCount = msg?.visibleCardCount || 5;
  ctx.updateMessages(all => all.map(m => {
    if (m.id !== msgId || !m.cards) return m;
    const newCount = previousCount + 5;
    return { ...m, visibleCardCount: newCount };
  }));
  // Nach Angular-Re-Render zur ersten neu enthüllten Card scrollen.
  // setTimeout(0) gibt der Change-Detection eine Tick Zeit, das DOM zu
  // aktualisieren. ``block: 'center'`` sorgt dafür, dass die Card
  // mittig in den Viewport rückt — der User sieht eindeutig dass neue
  // Inhalte aufgetaucht sind.
  setTimeout(() => {
    try {
      const container = ctx.messagesContainer();
      if (!container) return;
      // Alle wlo-card-wrapper innerhalb der Message finden (per msg.id-Anchor).
      const msgEl = container.querySelector(`#msg-${msgId}`);
      if (!msgEl) return;
      const cards = msgEl.querySelectorAll('.wlo-card-wrapper');
      // Erste neu enthüllte Card = Index previousCount (0-based).
      const target = cards[previousCount] as HTMLElement | undefined;
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    } catch { /* never break a click handler */ }
  }, 0);
}

/** Die Trefferliste eines `ui` mit den nachgeladenen Karten und der neuen Seitenangabe. */
function mitNeuenKarten(ui: UiInfo, karten: WloCard[], seiten: PaginationInfo | null): UiInfo {
  if (!ui.ui_bloecke?.some((b) => b.modul === TREFFERLISTE)) return ui;
  return {
    ...ui,
    ui_bloecke: ui.ui_bloecke.map((b) =>
      b.modul === TREFFERLISTE ? { ...b, daten: { ...b.daten, karten, seiten } } : b),
  };
}

/** Pagination: weitere Inhalte einer Sammlung nachladen (Load more).
 *  Merged die neuen Cards in die BESTEHENDE Message (kein neuer Turn). */
export async function loadMore(msgId: string, ctx: CollectionActionsContext): Promise<void> {
  const msgs = ctx.messages();
  const msg = msgs.find(m => m.id === msgId);
  if (!msg?.pagination || !msg.pagination.has_more || ctx.isLoading()) return;

  const p = msg.pagination;
  const newSkip = p.skip_count + p.page_size;

  const veraltet = sitzungsWache(() => ctx.sessionId());
  ctx.setLoading(true);

  try {
    const resp = await ctx.sendMessage(
      `Weitere Inhalte von "${p.collection_title}"`,
      undefined,
      'browse_collection',
      { collection_id: p.collection_id, title: p.collection_title, skip_count: newSkip },
    );
    if (veraltet()) return;

    // Append new cards to existing message and reveal them immediately
    ctx.updateMessages(all => all.map(m => {
      if (m.id !== msgId) return m;
      const merged: WloCard[] = [...(m.cards || []), ...(resp.cards || [])];
      return {
        ...m,
        cards: merged,
        visibleCardCount: merged.length,
        pagination: resp.pagination || undefined,
        content: resp.content,
        // U1-c2b: die Trefferliste zeigt ihren Block — er bekommt dieselben Karten und Seiten.
        ui: m.ui && mitNeuenKarten(m.ui, merged, resp.pagination ?? null),
      };
    }));
    ctx.anmeldungAuswerten(resp);
  } catch (err) {
    if (veraltet()) return;
    // Review 2026-10-30: nur die Art des Fehlers — sein Text kann Antwortinhalt tragen.
    console.error('Load more failed:', fehlerKurz(err));
    // Paket 19 (Audit 2026-10-31 N-34): sonst scheiterte „Weitere laden“ still —
    // der Knopf stand wieder da, ohne dass jemand wusste, warum nichts kam.
    const errId = ctx.addBotMessage(
      drosselHinweis(ctx.t, err) ?? fristHinweis(ctx.t, err)
        ?? ctx.t('error.browseCollection', { title: p.collection_title }));
    ctx.setScrollTarget(errId);
  }

  ctx.setLoading(false);
}
