import {
  AfterViewChecked, ChangeDetectionStrategy, ChangeDetectorRef, Component, computed, effect,
  ElementRef, inject, input, OnChanges, OnDestroy, OnInit, output, signal, untracked, viewChild,
} from '@angular/core';
import { DomSanitizer } from '@angular/platform-browser';

import { type ModulRegister, UI_MODUL_REGISTER } from '@boerdi/ui-module';
import { TREFFERLISTE } from '@boerdi/ui-module/_vertrag/modul-namen';

import { CardListComponent } from '../cards/card-list.component';
import { resolveCardsVisible, SHOW_CARDS_MODES } from '../cards/cards-visible';
import { DebugPanelHuelleComponent } from '../debug/debug-panel-huelle.component';
import { _attrEnum, _attrIsTrue, _attrNichtAus, PanelSizeStep } from '../element/attr';
import { type AblaufStand, ChatMessage, ChatResponse, DebugInfo, PreparedWriteOut, QueryMetaEntry, UiInfo } from '../grouping/message-types';
import { ResultGroupsComponent } from '../grouping/result-groups.component';
import { WebLinksComponent } from '../grouping/web-links.component';
import { SwimlanesComponent } from '../grouping/swimlanes.component';
import { ICONS } from '../icons/icons';
import { SafeSvgPipe } from '../icons/safe-svg.pipe';
import type { TranslationParams } from '../i18n/dictionary';
import type { TranslateFn } from '../i18n/i18n';
import { DEFAULT_LOCALE, Locale } from '../i18n/locale';

/** Form einer Ablauf-Kennung (wie `ablauf.ID_FORM` im Backend). */
const ABLAUF_KENNUNG = /^[a-z][a-z0-9_]{0,39}$/;
/** Frühe Grenzen der Startdaten (das Backend nimmt höchstens 20 Schlüssel, Review AS-4b, 13). */
export const START_SCHLUESSEL_MAX = 20;
export const START_JSON_MAX = 16_000;
/** B4: so lang höchstens ein Name aus der Antwort eines Zuges (wie das Backend, `anmeldung.py`). */
const NAME_AUS_DEM_ZUG_MAX = 120;
/** Ein Auftrag, der auf das Ende des Ladens wartet — für das Gespräch `sid`, in dem er kam. */
interface WartenderAuftrag { starte: () => Promise<void>; fertig: () => void; sid: string }
/** Die Frist der Chips (Plan 2026-11-20, „Drittes Review“): so lange bleiben die Standard-Chips
 *  nach einer ungefragten Antwort gesperrt (Regel C, `_ungefragt`) — und so lange zählt ein zweiter
 *  Klick auf den vorgemerkten Chip als Doppelklick, danach hebt er die Vormerkung auf. */
export const CHIP_FRIST_MS = 600;

/** AS-4b: Kennung und Startdaten der Gastseite — als reines JSON kopiert, oder `null`. Leere Daten
 *  zählen als keine (Review AS-4b, Befund 9: sonst wiese das Backend einen Knopf-Ablauf ab). */
export function ablaufStartPruefen(
  id: unknown, daten?: unknown,
): { ablauf: string; start?: Record<string, unknown> } | null {
  const ablauf = typeof id === 'string' ? id.trim() : '';
  if (!ABLAUF_KENNUNG.test(ablauf)) return null;
  if (daten === undefined || daten === null) return { ablauf };
  if (typeof daten !== 'object' || Array.isArray(daten)) return null;
  let json: string;
  try {
    json = JSON.stringify(daten);
  } catch {
    return null;   // zyklisch oder nicht serialisierbar
  }
  if (json.length > START_JSON_MAX) return null;
  const start = JSON.parse(json) as Record<string, unknown>;
  const zahl = Object.keys(start).length;
  if (zahl > START_SCHLUESSEL_MAX) return null;
  return zahl ? { ablauf, start } : { ablauf };
}
import { UiBloeckeComponent } from '../ui-bloecke/ui-bloecke.component';
import { alsBeantwortet, FragenSchluss, frageWiederOffen, wiederOffen } from '../ui-bloecke/fragen-status';
import { Vormerkungen } from '../ui-bloecke/vormerkungen';
import type { ShellGrosseAnsicht } from '../ui-bloecke/widget-modul-host';
import { CollectionTreeBruecke, type CollectionTreeErgebnis, neuerOffenerEntwurf } from '../host-events/collection-tree';
import { NACHLADE_INDEX } from '../ui-bloecke/nachlade-index';
import { erzeugeLader, modulApiBasis } from '../ui-bloecke/nachladen';
import { assetBasis } from './asset-basis';
import { modulDarstellbar } from '../ui-bloecke/modul-darstellbar';
import type { ShellAntworten, ShellTreffer, ShellVormerken } from '../ui-bloecke/widget-modul-host';
import { QuickRepliesComponent } from '../chips/quick-replies.component';
import { BOERDI_LOGO_DATA_URL } from '../branding/boerdi-logo';
import { SHELL_PRINT } from '../print/print-gates';
import { ChatApiClient, type UiAntwortAnfrage } from '../stream/chat-api';
import { ZUG_POST_FRIST_MS } from '../stream/stream-client';
import { formatPhaseLabel } from '../stream/phase-label';
import {
  browseCollection, editCollectionAsDraft, generateLearningPath, loadMore, showContentText, showMoreCards,
  ablageSchritt,
  auftragAbbrechen,
  auftragAbholen,
  auftragFreigabe,
  auftragStand,
  dokumentLesen,
  themenbaumZweig,
} from '../controllers/collection-actions';
import { ContextGreetingController } from '../controllers/context-greeting.controller';
import { merkerFaelltNachVerlauf, merkerNachStand, setzeAblaufSeiteMerker } from '../controllers/ablauf-seite-merker';
import { SeitenPing, seitenPingNoetig, UnbestimmtMarke } from '../controllers/seiten-ping';
import { type AblaufSeite, fuehrungsChips } from '../widget/fuehrung-angebote';

/** AS-7b: der Pfad der Gastseite (ohne Fenster: die Wurzel). */
function _aktuellerPfad(): string {
  try { return window.location.pathname; } catch { return '/'; }
}
import { FUEHRUNG_QR_PREFIX } from '../chips/guide-qr';
import { actionQuickReplyLabel, parseActionQuickReply } from '../chips/action-qr';
import { SpeechService } from '../speech/speech.service';
import { CORE_TRUSTED_DOMAINS } from '../session/trusted-host';
import { runSignIn } from '../session/sign-in-flow';
import { authButtonState } from '../session/auth-button';
import { FortsetzenController, type OffenerVorgang, fortsetzenDatum } from './fortsetzen';
import { type WiederkehrKennung, wiederkehrKennung } from '../stream/offene-vorgaenge';
import { sitzungsWache } from '../session/session-id';

/**
 * Der Zugangsblock, mit dem eine neue Shell startet. Ein Block aus der Sitzung der Seite, den eine
 * frühere Instanz im Arbeitsspeicher hinterließ, wird NICHT geerbt (Review 2026-11-15): bis das
 * Config-Bündel den Weg nennt, kann ihn niemand prüfen — die Wache hängt erst dann am Abruf —,
 * und die Seite kann inzwischen jemand anderen zeigen. Die neue Instanz tauscht ohnehin neu.
 * Ein abgelegter Block (Anmeldung von Hand, Ticket) bleibt.
 */
function blockBeimStart(): string | null {
  if (sessionBlockOwner() !== null) clearAccessBlock();
  return readAccessBlock();
}

/** Wie eine Wiederkehr ausging — die Gastseite (Widget) merkt sich danach, ob sie fertig ist. */
export type WiederkehrAusgang = 'gefunden' | 'nichts' | 'anmeldung' | 'fehler' | 'verworfen' | 'ungueltig';
import {
  clearAccessBlock, clearSignedOut, isSignedOut, markSignedOut, readAccessBlock, sessionBlockOwner,
} from '../session/mcp-access';
import { AnmeldeFrist } from '../session/anmelde-frist';
import { AUTH_QR_MARKER, isAuthQuickReply } from '../chips/auth-qr';
import { anmeldeSperre, runTicketLogin } from '../session/ticket-login';
import { readSessionPerson, runSessionLogin, sessionLoginTarget } from '../session/session-login';
import { SitzungsWache, WACHE_FRAGE_MS, WACHE_TAUSCH_MS } from '../session/sitzungs-wache';
import { runPreparedWrite } from '../session/prepared-write';
import {
  InputRoutingContext, guideQuickReplyTarget, resolveGuideNavTarget, routeQuickReply,
} from './input-routing';
import {
  GuideSuggestionPayload, RoutingDebugPayload, maybeDispatchGuideNavigate,
  maybeDispatchGuideSuggestion, maybeDispatchRoutingDebug,
} from '../host-events/host-events';
import { dispatchHostEvent, HOST_EVENTS } from '../host-events/event-names';
import { antwortAusVerlaufHolen } from './antwort-aus-verlauf';
import { fokusZurueckholen } from './fokus-nach-dem-zug';
import { SendMessageContext, ZugErgebnis, direktStartKnopf, runSendMessage } from './send-message';
import { ControllerContexts, ShellHost, buildControllerContexts } from './shell-contexts';
import { LifecycleContext, ShellLifecycle } from './lifecycle';
import { fehlerKurz } from '../obs/fehler-kurz';
import { AblaufLeisteComponent } from './ablauf-leiste.component';
import { type EigenerVorgang, MeineVorgaengeController } from './meine-vorgaenge';
import { MeineVorgaengeComponent } from './meine-vorgaenge.component';
import { KontoKnopfComponent } from './konto-knopf.component';
import { MessageStore } from './message-store';
import { ScrollFollowController } from './scroll-follow';
import { verlaufHoeheMelden } from './verlauf-hoehe';
import { ShellRender } from './shell-render';
// Tour-Rückbau: Kennung und Start-Chip der Führung, mit der Startnachricht geteilt
import { FUEHRUNG_ABLAUF, fuehrungsStartChip } from './fuehrung-start';

/**
 * Chat-Shell-Komponente — der Integrator des Widget-Chats. RE-ARCHITEKTUR (kein
 * Verbatim): ALT `ChatComponent` ist ein 1480-Z.-Monolith; dessen Logik liegt
 * längst in Modulen (context-greeting/collection-actions/speech/stream/
 * host-events/input-routing/lifecycle/scroll-follow/message-store/shell-render).
 * Hier bleiben nur: die Turn-Maschinerie (8-4S-d2a: `_host`-Seam [8-4S-d1] → 3
 * Controller, `SendMessageContext` [8-4S-c], `_onResult`), dünne Input-Routing-
 * Delegates (8-4S-d2b → `input-routing.ts`), die Lebenszyklus-/Scroll-Delegates
 * (8-4S-e) und die Template-Verdrahtung (8-4S-f: `render`/`print`-Sichten + die
 * Host-Flag-Getter, die das Row-Template liest).
 *
 * Zwei bewusste zoneless-Anpassungen ggü. ALT (kein Verhaltensunterschied):
 * `isLoading`/`latestDebug`/`showDebug`/`userInput` sind Signals statt plain
 * fields; der Verlauf lebt im `MessageStore` (8-4S-f0) statt in privaten
 * Component-Methoden — Bodies + Gates dort verbatim aus ALT :1273-1321.
 *
 * GRÖSSE: rund 2200 Z. — Ausnahme der ≤300-Invariante. Außer den vier Seam-Literalen
 * (`_host`/`_sendCtx`/`_routingCtx`/`_lifecycleCtx`), der Template-Sicht und den Delegates
 * liegen hier inzwischen auch Anmeldung, wartende Aufträge der Gastseite und Chips.
 * Neue Logik gehört in ein eigenes Modul, nicht hierher.
 */
@Component({
  selector: 'boerdi-chat-shell',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './chat-shell.component.html',
  styleUrl: './chat-shell.component.scss',
  imports: [
    AblaufLeisteComponent, SafeSvgPipe, CardListComponent, DebugPanelHuelleComponent,
    QuickRepliesComponent, ResultGroupsComponent, SwimlanesComponent, UiBloeckeComponent,
    WebLinksComponent, MeineVorgaengeComponent, KontoKnopfComponent,
  ],
})
export class ChatShellComponent implements OnInit, OnChanges, AfterViewChecked, OnDestroy {
  /** State-Core: Verlauf + Reducer (8-4S-b, Modul seit 8-4S-f0). */
  private readonly _store = new MessageStore();
  /** Nachrichten-Verlauf (bot/user Bubbles) — Single Source of Truth (Template). */
  readonly messages = this._store.messages;
  /** Turn-Serialisierung: true während ein Chat-Turn läuft. ALT: plain field. */
  readonly isLoading = signal(false);
  /** Paket AS-8b (Plan 2026-11-09 §5n, P-10): Probe der Studio-Vorschau — Etikett, kein
   *  „Meine Vorgänge“, kein „Gespräch fortsetzen“ (das Backend antwortete dort 409). */
  readonly probe = signal(false);
  /** Letzter Debug-/Telemetrie-Block fürs Debug-Panel. ALT: plain field. Seit
   *  Paket 18C/D nur mit Freigabe (Studio) — sonst bleibt er `null`. */
  readonly latestDebug = signal<DebugInfo | null>(null);
  /** `ui` der jüngsten Antwort: was das Debug-Panel ohne Debug-Block zeigt. */
  readonly latestUi = signal<UiInfo | null>(null);
  /** Paket AS-Ub: der Stand des Laufs aus der jüngsten **Serverantwort** (live und nach dem
   *  Neuladen — der Verlauf trägt ihn an der letzten). Lokale Blasen (Hinweise, Fehler, Anmeldung)
   *  tragen kein `ui` und zählen nicht — sonst verschwände die Leiste mitten im Lauf (Review AS-Ub,
   *  Befund 1). Ohne Stand an der jüngsten Serverantwort: keine Leiste (Lauf beendet). */
  readonly ablaufStand = computed(() => {
    const msgs = this.messages();
    let antworten = 0;
    let stand: AblaufStand | null = null;
    for (const m of msgs) {
      if (m.sender !== 'bot' || m.isLoading || !m.ui) continue;
      antworten++;
      stand = m.ui.ablauf ?? null;
    }
    // Zweites Review, Z-1: nach der Anmeldung nachgeladen — gilt, bis eine neue Serverantwort kommt
    const nach = this._standNachAnmeldung();
    if (nach && antworten <= nach.antworten) stand = nach.stand;
    // Z-8: abgemeldet ist die Leiste eines persönlichen Laufs weg (ihr Abbruch liefe anonym ins Leere)
    return stand?.persoenlich && !this._hasAccessBlock() ? null : stand;
  });
  /** Paket R2-c: die Kennung der jüngsten Serverantwort, wenn sie sagt, der Stand blieb unbestimmt
   *  (nur im Verlauf) — sonst `null`. Verbraucht wird die Marke beim ersten Ping (Review R2, 1). */
  private readonly _ablaufUnbestimmt = computed(() => {
    let id: string | null = null;
    for (const m of this.messages()) {
      if (m.sender !== 'bot' || m.isLoading || !m.ui) continue;
      id = m.ui.ablauf_unbestimmt === true ? m.id : null;
    }
    return id;
  });
  private readonly _unbestimmtMarke = new UnbestimmtMarke();
  /** Z-1: der Stand aus dem Nachladen nach einer Anmeldung, mit der Zahl der Serverantworten zu
   *  diesem Zeitpunkt — eine spätere Antwort gilt vor ihm. */
  private readonly _standNachAnmeldung = signal<{ stand: AblaufStand | null; antworten: number } | null>(null);
  /** K2b: ein Auftragsschritt mit `warten: gesperrt` wartet — das Eingabefeld zeigt den Hinweis als
   *  Platzhalter, bis eine Antwort ohne die Marke kommt. Bewusst eine WEICHE Sperre (zweites Review
   *  K2b): das Feld bleibt bedienbar, damit eine Krisennachricht immer getippt werden kann; anderes
   *  Getippte beantwortet das Backend mit dem Hinweis samt Knöpfen. Nach dem Neuladen zunächst ohne
   *  Hinweis — die nächste Antwort setzt ihn wieder. */
  readonly eingabeGesperrt = signal(false);

  // ── Turn-/Integrations-Zustand (8-4S-d2a) ───────────────────────
  /** Session-ID des Chats (aufgelöst in `ngOnInit`, 8-4S-e; Tests setzen direkt). */
  sessionId = '';
  /** Rohtext des Eingabefelds. ALT: plain field; hier Signal (zoneless). */
  readonly userInput = signal('');
  /** Seiten-Kontext (JSON-Attribut/SPA-Watcher) — Envs für Ping/Turn. */
  private parsedPageContext: Record<string, any> = {};
  /** Backend-Sprach-Capability (STT/TTS). Optimistisch true; `ngOnInit` (8-4S-e)
   *  fragt `/speech/status` ab und korrigiert. Signal → zoneless-CD ohne markForCheck. */
  readonly speechBackendEnabled = signal(true);
  /** Session per Cross-Origin-`?bsid=`-Handoff übernommen (dann kein Kontext-Gruß, `lifecycle.ts`). */
  private _resumedViaBsid = false;
  /** Sichtbarkeit des Debug-Panels. ALT: plain field. */
  readonly showDebug = signal(false);
  /** Host-Callback für page_action (neben Output + window-Event). */
  onPageAction: ((pa: { action: string; payload: any }) => void) | null = null;

  /** `[emit-guide-suggestion]` — passive Top-1-Emission (host-events). */
  readonly emitGuideSuggestion = input<boolean | string>(false);
  /** `[emit-routing-debug]` — Routing-Telemetrie-Emission (host-events). */
  readonly emitRoutingDebug = input<boolean | string>(false);
  /** `[emit-query-meta]` — `boerdi:query-meta` an `window` und der Ausgang
   *  `queryMeta` (Paket 19, Audit 2026-10-31 N-6). Suchbegriff und Such-URL
   *  gingen bis dahin ungefragt an jedes Skript der Gastseite; jetzt wie
   *  `emit-guide-suggestion`/`emit-routing-debug` nur auf Ansage. */
  readonly emitQueryMeta = input<boolean | string>(false);
  /** `[collection-tree-events]` (Plan 2026-12-15, TE-2/TE-3) — Themenbaum-Entwürfe als
   *  `collectionTreeProposed` an die Gastseite und `collectionTreeConfirmed` zurück. Seit dem
   *  Nutzer-Entscheid vom 15.12. immer an; nur `"false"` schaltet aus (eine Verwaltung der
   *  Ereignisse folgt später). Den Knopf „In großer Ansicht bearbeiten“ gibt es nur mit
   *  ausdrücklichem `"true"` — ohne eine Seite, die zuhört, wäre er ein toter Knopf. */
  readonly collectionTreeEvents = input<boolean | string | undefined>(undefined);
  /** Jede backend-`page_action` (Host- + Widget-Integration). */
  readonly pageAction = output<{ action: string; payload: any }>();
  /** Top-1-Lotsen-Treffer pro Turn (gated durch `emitGuideSuggestion`). */
  readonly guideSuggestion = output<GuideSuggestionPayload>();
  /** Routing-Telemetrie pro Turn (gated durch `emitRoutingDebug`). */
  readonly routingDebug = output<RoutingDebugPayload>();
  /** MCP-Suchmetadaten jedes Zugs mit Suche — der Weg zur Widget-Hülle statt
   *  über `window` (Paket 19, N-6); gated durch `emitQueryMeta`. */
  readonly queryMeta = output<{ queries: QueryMetaEntry[] }>();
  /** Das maschinenlesbare Ergebnis eines Zuges (2026-08-14). Feuert NUR, wenn
   *  der Gastgeber ein `result_schema` erklärt hat — ungated, anders als
   *  `guideSuggestion`/`routingDebug`: das Schema IST hier schon die Ansage. */
  readonly agentResult = output<{ result: Record<string, any> | null; stop_reason: string }>();

  /** C5-c2: Herkunft des MCP-Servers für die WLO-Anmeldung, aus dem
   *  öffentlichen Config-Bündel durchgereicht. Leer = keine Anmeldung möglich;
   *  der Chip sagt das dann, statt ein leeres Fenster zu öffnen. */
  readonly mcpAuthBase = input('');
  /** Ticket der Gastgeberseite (Attribut `ticket`, von der Hülle einmal
   *  eingesammelt und aus dem DOM getilgt). Nicht leer → stiller Tausch gegen
   *  einen Zugangsblock, sobald `mcpAuthBase` aus dem Config-Bündel da ist
   *  (`session/ticket-login.ts`). */
  readonly ticket = input('');
  /** Adresse des Sitzungs-Tauschs (Config-Bündel, `mcp_session_url`; Plan 2026-11-15). Gilt nur,
   *  wenn sie auf der Herkunft dieser Seite liegt (`session/session-login.ts`). Leer = nicht
   *  angeboten. */
  readonly mcpSessionUrl = input('');
  /** Vom Widget durchgereichte Trusted-Hosts-Whitelist (Same-Tab-Nav-Gate). */
  readonly trustedHosts = input<string[]>([]);
  /** ALT-Compat-Konstante (seit Welle E immer true): Lotsen-Modus aktiv. */
  readonly guideModeActive = true;

  // ── Lebenszyklus-/Session-Inputs (8-4S-e) ───────────────────────
  /** API-Basis-URL (z.B. "https://api.wlo.de") — wird zu …/api normalisiert. */
  readonly apiUrl = input('');
  /** BA-4: direkter Host für Nicht-API-Ressourcen (Bündel, OAuth-Rückkehrseite); leer = `apiUrl`. */
  readonly assetUrl = input('');
  /** Optionaler Seitenkontext (JSON-String oder Objekt). */
  readonly pageContext = input<string | Record<string, any>>('');
  /** Session in localStorage/Cookie persistieren (Chat überlebt Page-Loads). */
  readonly persistSession = input<boolean | string>(true);
  /** Storage-/Cookie-Schlüssel der persistierten Session-ID. */
  readonly sessionKey = input('boerdi_session_id');
  /** Cookie-Domain fürs Cross-Subdomain-Sharing (leer = nur localStorage). */
  readonly sessionCookieDomain = input('');
  /** Cookie-Lebensdauer in Sekunden (Default 30 Tage). */
  readonly sessionCookieMaxAge = input<number | string>(30 * 24 * 60 * 60);
  /** Begrüßungstext-Override (leer → Studio-Config/Default). */
  readonly greeting = input('');
  /** Einstiegs-Quick-Replies (Studio-pflegbar; leer → hardkodierte Default-4). */
  readonly startReplies = input<string[]>([]);
  /** AS-7b (F-7): Abläufe mit Auslöser `seite` aus dem Boot-Bündel. Die Begrüßung stellt die
   *  passenden als Start-Chips vorn hin — gerechnet beim Zeigen aus dem aktuellen Pfad (Review AS-7b,
   *  Befund 4: nach einer SPA-Navigation stand sonst der Chip der alten Seite da). */
  readonly fuehrungsAngebote = input<AblaufSeite[]>([]);
  /** `show-welcome` — `false` startet mit LEEREM Verlauf: keine Startnachricht,
   *  keine Einstiegs-Chips. Für Einbettungen, die den Chat selbst anmoderieren
   *  (Browser-Plugin, edu-sharing-Seite) und keine zweite Begrüßung wollen.
   *  Die Kontext-Begrüßung des Backends hängt am Seitenkontext und bleibt. */
  readonly showWelcome = input<boolean | string>(true);
  /** `show-language-buttons` — Host-Wunsch nach Mikro-/Vorlese-Buttons. Wirkt nur
   *  zusammen mit der Backend-Capability (siehe `languageButtonsVisible`). */
  readonly showLanguageButtons = input<boolean | string>(false);
  /** `show-debug-button` — Debug-Umschalter in der Panel-Kopfzeile (8-5c).
   *  Die Widget-Hülle liest `debugButtonVisible`, ALT `chatRef?.debugButtonVisible`. */
  readonly showDebugButton = input<boolean | string>(false);

  /** U2a — Größen-Umschalter in der Eingabezeile. Zwei getrennte Eingänge statt
   *  eines: `sizeToggleVisible` beantwortet „gibt es hier überhaupt etwas zu
   *  verändern" (rahmenlos und in der Studio-Vorschau: nein), `sizeStep` nur
   *  „wie heißt der Knopf gerade". Ein Eingang für beides wäre eine Zeichenkette
   *  mit zweitem, unsichtbarem Auftrag. */
  readonly sizeToggleVisible = input<boolean | string>(false);
  readonly sizeStep = input<PanelSizeStep>('small');
  /** Der Umschaltwunsch geht nach OBEN: die Maße kennt das Panel, nicht die
   *  Shell. Sie hält deshalb bewusst keinen eigenen Größen-Zustand. */
  readonly sizeToggle = output<void>();

  /** U2b — `show-cards`: `auto` (Vorgabe) | `always` | `never`. Entscheidet
   *  zusammen mit `sizeStep` und `inline-result-grouping`, welche der beiden
   *  vorhandenen Trefferdarstellungen greift. Siehe `resolveCardsVisible`. */
  readonly showCards = input('');

  /** Übersetzer der Hülle (C1-b2). Bewusst PFLICHT und nicht mit deutschem
   *  Default: eine vergessene Bindung wäre sonst eine still einsprachige
   *  Oberfläche statt eines Übersetzungsfehlers. Nur die Funktion, nicht die
   *  `I18n`-Instanz — die Shell übersetzt, sie schaltet nicht um. */
  readonly translate = input.required<TranslateFn>();
  /** Kurzform fürs Template. Als Arrow gebunden, damit `{{ t('…') }}` ohne
   *  `this` funktioniert; der Signal-Read liegt in `I18n.t` und macht jede
   *  Auswertung von selbst reaktiv. */
  protected readonly t = (key: string, params?: TranslationParams): string =>
    this.translate()(key, params);
  /** Aktive Sprache (C1-c). Die Shell übersetzt über `[translate]` — dieser
   *  Input trägt keinen Text, sondern das **Ereignis** Sprachwechsel: der
   *  Markdown-Cache muss dann fallen (siehe `ngOnChanges`). */
  readonly locale = input<Locale>(DEFAULT_LOCALE);

  private readonly _cdr = inject(ChangeDetectorRef);
  private readonly _sanitizer = inject(DomSanitizer);
  private readonly _element: ElementRef<HTMLElement> = inject(ElementRef);
  /** Template-Anker: Auto-Follow-Container + Eingabefeld fürs Refokussieren. */
  private readonly _inputField = viewChild<ElementRef<HTMLInputElement>>('inputField');
  private readonly _messagesContainer = viewChild<ElementRef<HTMLElement>>('messagesContainer');

  /** Chat-API-Client. Tests ersetzen ihn nach Konstruktion (Muster ALT
   *  `comp.api`-Swap) — deshalb liest der Host ihn deferred. baseUrl setzt
   *  `ngOnInit` (8-4S-e) aus `[apiUrl]`. */
  private _api = new ChatApiClient();
  /** Die UI-Module dieses Bündels — ihre Namen meldet der Client dem Backend (Review U1-d1). */
  private readonly _modulRegister = inject(UI_MODUL_REGISTER);

  /** Scroll-/Auto-Follow-Controller (8-4S-e2). Container-Seam = der Messages-
   *  ViewChild aus dem Row-Template. */
  private readonly _scroll = new ScrollFollowController({
    container: () => this._messagesContainer()?.nativeElement,
  });
  /** Die Module begrenzen ihre rollenden Bäume nach der Höhe des Verlaufs. */
  private readonly _verlaufHoehe = effect((beiEnde) => beiEnde(verlaufHoeheMelden(this._messagesContainer()?.nativeElement)));

  // ── Template-Sicht (8-4S-f3) ────────────────────────────────────
  // Das Row-Template liest ausschließlich über diese Felder/Getter — die Logik
  // liegt in `shell-render.ts` bzw. `print/print-gates.ts`.

  /** Render-/Link-Sicht: Markdown-Renderer + bsid/Trust + Renderer-Kontexte. */
  readonly render = new ShellRender({
    bypassSecurityTrustHtml: (html) => this._sanitizer.bypassSecurityTrustHtml(html),
    sessionId: () => this.sessionId,
    bsidKennung: () => this.uebergabeKennung(),
    trustedDomains: () => this._effectiveTrustedDomains(),
    inlineResultGrouping: () => this.inlineResultGroupingBool,
    t: (key, params) => this.t(key, params),
    modulRegister: () => this._modulRegister,
  });
  /** Druck-Gates + -Trigger (Lernpfad-/Canvas-Leisten). */
  readonly print = SHELL_PRINT;
  /** Stabile Referenz für `[renderMarkdown]` von `<boerdi-ui-bloecke>` — als Feld,
   *  damit OnPush nicht bei jedem CD-Tick einen neuen Input-Wert sieht. */
  readonly renderBotMarkdown = (content: string) => this.render.markdown(content, 'bot');
  /** Inline-SVG-Icons (kein Icon-Font → kein externer Request, DSGVO). */
  readonly ICONS = ICONS;
  /** Bot-Avatar als Inline-Data-URL (kein externes Asset). */
  readonly boerdiLogo = BOERDI_LOGO_DATA_URL;

  /** `inline-result-grouping` — Layout der Treffer: `true` (Default) rendert die
   *  Themenseiten-/Sammlungs-/Materialien-Boxen + Such-CTA, `false` den
   *  klassischen flachen Tile-Grid mit Pagination.
   *
   *  ABWEICHUNG von ALT (bewusst, Nutzer-Entscheid 2026-07-25): dort ist das seit
   *  Welle E eine auf `true` eingefrorene Compat-Hülle (chat.component.ts:201) —
   *  wodurch ALTs eigener Flat-Card-Block hinter `!inlineResultGroupingBool`
   *  unerreichbar wurde („Die View-Conditionals werden separat aufgeräumt").
   *  Hier wieder ein echtes Attribut, damit der 8-2i-Grid nutzbar ist; der
   *  Default `true` hält das Verhalten für alle bestehenden Embeds identisch. */
  readonly inlineResultGrouping = input<boolean | string>(true);

  // Welle-E-Compat-Hüllen: in ALT waren das Host-Attribute, seit Welle E sind
  // die Schalter entfernt und die Getter konstant (ALT 199-203). Bleiben als
  // benannte Gates im Template, damit die ALT-Bedingungen lesbar bleiben.
  readonly quickRepliesEnabledBool = true;
  readonly cardsEnabledBool = true;
  readonly hideCards = false;

  /** Aufgelöstes `inline-result-grouping` (Custom-Element-Attribute kommen als
   *  String herein — gleiche Koerzierung wie alle Bool-Attribute des Widgets). */
  get inlineResultGroupingBool(): boolean {
    return _attrIsTrue(this.inlineResultGrouping());
  }

  /** U2a — Größen-Umschalter zeigen? Gleiche Koerzierung wie oben. */
  get sizeToggleVisibleBool(): boolean {
    return _attrIsTrue(this.sizeToggleVisible());
  }

  /** Beschriftung des Größen-Knopfs — benennt das ZIEL, nicht den Ist-Zustand. */
  get sizeToggleLabel(): string {
    return this.t(this.sizeStep() === 'large' ? 'widget.size.smaller' : 'widget.size.larger');
  }

  /** Paket U1-c2: was die Trefferliste (UI-Modul) von der Shell braucht — stabil als Feld, damit
   *  OnPush nicht bei jedem Durchlauf einen neuen Eingabewert sieht. */
  protected readonly modulTreffer: ShellTreffer = {
    kontext: this.render.resultGroupsCtx,
    kacheln: () => this.cardsVisible,
    // S1-Review 7: auch in der Schonfrist (Regel C) — „Freigeben“ in der Box eines Auftrags
    beschaeftigt: () => this.isLoading() || !!this._schonfrist(),
    volltext: (nodeId, title) => void this.showContentText(nodeId, title),
    sammlung: (nodeId, title) => void this.browseCollection(nodeId, title),
    lernpfad: (nodeId, title) => void this.generateLearningPath(nodeId, title),
    alsEntwurf: (nodeId, title) => void editCollectionAsDraft(nodeId, title, this._contexts.collectionActions),
    zweig: (nodeId) => this._mitAbbruch((signal) => themenbaumZweig(nodeId, this._contexts.collectionActions, signal)),
    hochladen: (blockId, datei, onFortschritt, rolle) => this._mitAbbruch(
      (signal) => dokumentLesen(blockId, datei, onFortschritt, this._contexts.collectionActions, signal, rolle)),
    ablegen: (blockId, schritt) => this._mitAbbruch(
      (signal) => ablageSchritt(blockId, schritt, this._contexts.collectionActions, signal)),
    auftrag: (schritt) => 'freigabe' in schritt
      ? auftragFreigabe(schritt.schritt, schritt.ablauf, schritt.freigabe, this._contexts.collectionActions)
      : schritt.schritt === 'abholen'
      ? auftragAbholen(schritt.ablauf, this._contexts.collectionActions)
      : schritt.schritt === 'abbrechen'
        ? auftragAbbrechen(schritt.ablauf, this._contexts.collectionActions)
        : this._mitAbbruch((signal) => auftragStand(schritt.ablauf, schritt.kuerzel, this._contexts.collectionActions, signal)),
    mehrLaden: (nachrichtId) => void this.loadMoreCards(nachrichtId),
  };

  /** Paket U1-d1: die Antwort eines abfragenden Moduls als nächster Zug — `text` wird die
   *  Nutzerblase, `ui_antwort` geht mit. Der Block ist danach beantwortet; jede andere offene
   *  Frage wird mit dem Zug veraltet (`addUserMessage`). Während eines Zugs nimmt die Shell keine
   *  Antwort an (das Modul sperrt seinen Knopf dann ohnehin). Kam der Zug nie beim Server an
   *  (kein `connected`, keine Antwort) oder wies er ihn als beschäftigt ab, ist die Frage wieder offen
   *  (Review U1-d1, Befund 7). */
  protected readonly modulAntworten: ShellAntworten = ({ nachrichtId, blockId, daten, text }) => {
    const blase = text.trim();
    if (this.isLoading() || !blase) {
      console.warn('boerdi: Modul-Antwort verworfen —', this.isLoading() ? 'ein Zug läuft' : 'ohne Text');
      return;
    }
    // Querschnitts-Review FE-2: ein inzwischen veralteter Block (ein Zug kam dazwischen) antwortet nicht
    // mehr — sonst stünde eine Blase im Chat, deren `ui_antwort` das Backend verwirft.
    if (!this.blockOffen(nachrichtId, blockId)) {
      console.warn('boerdi: Modul-Antwort verworfen — der Block ist nicht mehr offen');
      return;
    }
    this._store.update((msgs) => alsBeantwortet(msgs, nachrichtId, blockId, daten));
    // `_zugSenden` direkt statt `sendMessage`: nur es sagt, was der Server mit dem Zug tat. Die eigene Antwort öffnet
    // auch, wenn das ungewiss ist — die Person soll ihre Eingaben noch einmal schicken können.
    void this._zugSenden(blase, undefined, undefined, { block_id: blockId, daten }).then((ergebnis) => {
      if (ergebnis !== 'angenommen') this._store.update((msgs) => wiederOffen(msgs, nachrichtId, blockId));
    });
  };

  private blockOffen(nachrichtId: string, blockId: string): boolean {
    const msg = this.messages().find((m) => m.id === nachrichtId);
    return !!msg?.ui?.ui_bloecke?.some((b) => b.block_id === blockId && b.status === 'offen');
  }

  /** Paket U2 (Plan 2026-11-04, T-10): vorgemerkte Antworten offener Blöcke (Strukturentwurf) —
   *  sie gehen mit der nächsten getippten Nachricht mit (`sendMessage`). */
  private readonly _vormerkungen = new Vormerkungen();
  protected readonly modulVormerken: ShellVormerken = (auftrag) => {
    this._vormerkungen.setzen(auftrag);
    this._themenbaum.melden(auftrag.nachrichtId, auftrag.blockId, auftrag.daten, 'update');
    if (auftrag.zuGross) this._themenbaum.geaendert(auftrag.blockId, auftrag.zuGross);
  };
  /** Plan 2026-12-15 (TE-2/TE-3): Themenbaum ↔ Bearbeitungsansicht der Gastseite. */
  private readonly _themenbaum = new CollectionTreeBruecke({
    aktiv: () => _attrNichtAus(this.collectionTreeEvents()),
    element: () => this._element.nativeElement,
    sessionId: () => this.sessionId,
    messages: () => this.messages(),
    vorschlag: (daten, signal) => this._api.strukturVorschlag(this.sessionId, daten, signal),
    ausRedaktion: (basis, tree, signal) => this._api.strukturAusRedaktion(this.sessionId, basis, tree, signal),
    blockErsetzen: (nachrichtId, blockId, daten) => this._store.update((msgs) => msgs.map((m) => (
      m.id !== nachrichtId || !m.ui?.ui_bloecke ? m : {
        ...m, ui: { ...m.ui, ui_bloecke: m.ui.ui_bloecke.map((b) => (b.block_id === blockId ? { ...b, daten } : b)) },
      }))),
    // wie `startAblauf`: als Auftrag der Gastseite, wartet auf einen laufenden Zug
    neuerEntwurf: async (daten) => {
      const ergebnis = { block: null as string | null };
      await this._redaktionsEntwurf(daten, ergebnis);
      return ergebnis.block;
    },
  });
  /** Neue offene Entwürfe gehen an die Gastseite, sobald sie im Verlauf stehen. */
  private readonly _themenbaumMelden = effect(() => {
    const msgs = this.messages();
    if (!_attrNichtAus(this.collectionTreeEvents())) return;
    untracked(() => this._themenbaum.neueBloecke(msgs));
  });
  /** TE-2: der Knopf „In großer Ansicht bearbeiten“ — nur mit ausdrücklichem Attribut. */
  protected readonly modulGrosseAnsicht = (): ShellGrosseAnsicht | null => (
    this.collectionTreeEvents() !== undefined && _attrIsTrue(this.collectionTreeEvents())
      ? ({ nachrichtId, blockId, daten }) => this._themenbaum.melden(nachrichtId, blockId, daten, 'edit')
      : null);

  /** **Public API** (TE-3): ein Baum aus der Bearbeitungsansicht zurück — wie das Ereignis
   *  `collectionTreeConfirmed`. Das Backend prüft ihn wie eine Eingabe der Person; geschrieben wird
   *  nichts. Löst mit `{ ok, grund? }` auf. */
  confirmCollectionTree(detail: unknown): Promise<CollectionTreeErgebnis> {
    return this._themenbaum.bestaetigen(detail);
  }

  private _redaktionsEntwurf(daten: Record<string, unknown>, ergebnis: { block: string | null }): Promise<void> {
    if (this._mussWarten()) {
      return new Promise((fertig) => this._wartendeAuftraege.push({
        starte: () => this._redaktionsEntwurf(daten, ergebnis), fertig, sid: this.sessionId }));
    }
    return this._alsGastgeber(() => {
      const vorher = new Set(this.messages().map((m) => m.id));
      return this.sendMessage(this.t('chat.hostRedaktion'), 'apply_collection_tree', { daten })
        .then(() => { ergebnis.block = neuerOffenerEntwurf(this.messages(), vorher); });
    });
  }
  /** U3-0: lädt die Bündel nachgeladener Module von der Widget-Adresse des Backends (gelesen beim
   *  Laden, denn `api-url` kommt erst nach dem Start). Einer je Shell: jedes Bündel lädt einmal. */
  protected readonly modulNachladen = erzeugeLader(() => modulApiBasis(this.assetUrl(), this._api.apiBasis()), NACHLADE_INDEX);

  /** Trägt die Nachricht eine Trefferliste, die ihr Modul zeigt? Dann zeigt es die Boxen — die
   *  bisherigen schweigen; bei einer fremden Hauptversion (nur Textfassung) bleiben sie. */
  protected hatTrefferliste(msg: ChatMessage): boolean {
    return modulDarstellbar(msg, TREFFERLISTE, this._modulRegister);
  }

  /** Für die Druck-Tore im Template (`print.hatDokumentBox(msg, modulRegister)`). */
  protected get modulRegister(): ModulRegister {
    return this._modulRegister;
  }

  /** U2b — Kacheln mit Vorschaubild (`true`) oder Textlinks in Boxen (`false`).
   *  Die Rangfolge steht in `resolveCardsVisible`; hier wird nur das
   *  Host-Attribut normalisiert. */
  get cardsVisible(): boolean {
    return resolveCardsVisible(
      this.sizeStep(),
      _attrEnum(this.showCards(), SHOW_CARDS_MODES, 'auto'),
      this.inlineResultGroupingBool,
    );
  }

  /** Mikro-/Vorlese-Buttons: Host-Wunsch UND Backend-Capability. Ohne die
   *  zweite Bedingung zeigte das Widget bei B-API-Anbindung ohne Speech
   *  Buttons, die nichts tun (ALT 1256-1259). */
  get languageButtonsVisible(): boolean {
    const hostWants = this.showLanguageButtons() === true || this.showLanguageButtons() === 'true';
    return hostWants && this.speechBackendEnabled();
  }

  /** Debug-Umschalter in der Panel-Kopfzeile sichtbar? Verbatim ALT
   *  chat.component.ts:1249-1252 — reiner Host-Wunsch, keine Capability
   *  dahinter (das Debug-Panel rendert clientseitig). */
  get debugButtonVisible(): boolean {
    return this.showDebugButton() === true || this.showDebugButton() === 'true';
  }

  // Speech-Zustand fürs Template + die Widget-Hülle (ALT 104-107 liest
  // `chatRef?.isSpeaking`): dünne Getter auf den SpeechService.
  get isRecording(): boolean { return this._speech.isRecording; }
  get isSpeaking(): boolean { return this._speech.isSpeaking; }
  get recordingSeconds(): number { return this._speech.recordingSeconds; }
  /** Vorlese-Automatik an? Liest die Widget-Kopfzeile für den Icon-Wechsel. */
  get autoSpeak(): boolean { return this._speech.autoSpeak; }

  /** Offene Fragen schließen und nach einem Zug, der nie ankam, wieder öffnen. */
  private readonly _fragen = new FragenSchluss((u) => this._store.update(u), () => this.sessionId);

  /** Live-Accessor-Seam für die Controller-Contexts (8-4S-d1). Objekt-Literal
   *  deferred Arrows (Muster ALT `_collectionActionsCtx`): jeder Zugriff geht
   *  LIVE gegen den aktuellen Shell-Zustand. */
  private readonly _host: ShellHost = {
    api: () => this._api,
    sessionId: () => this.sessionId,
    pageContext: () => this.parsedPageContext,
    isLoading: () => this.isLoading(),
    setLoading: (v, chip) => this._laden(v, chip),
    ungefragt: () => this._ungefragt(),
    messages: () => this.messages(),
    updateMessages: (u) => this._store.update(u),
    fragenSchliessen: () => this._fragen.schliessen(),
    anmeldungAuswerten: (resp) => this._antwortAuswerten(resp),
    addBotMessage: (...args) => this._store.addBotMessage(...args),
    removeMessage: (id) => this._store.removeMessage(id),
    setScrollTarget: (id) => { this._scroll.setScrollTarget(id); },
    setLatestDebug: (debug, ui) => this._setzeLetzte(debug, ui),
    setEingabeGesperrt: (gesperrt) => this.eingabeGesperrt.set(gesperrt),
    dispatchPageAction: (pa) => this.dispatchPageAction(pa),
    messagesContainer: () => this._messagesContainer()?.nativeElement,
    emitGuideSuggestion: () => this.emitGuideSuggestion(),
    emitRoutingDebug: () => this.emitRoutingDebug(),
    emitGuideSuggestionOutput: (p) => this.guideSuggestion.emit(p),
    emitRoutingDebugOutput: (p) => this.routingDebug.emit(p),
    // Zoneless-Äquivalent zu ALT `NgZone.run`: fn ausführen, dann re-rendern.
    runInZone: (fn) => { try { return fn(); } finally { this._cdr.markForCheck(); } },
    onTranscript: (text) => { this.userInput.set(text); this.sendMessage(); },
    t: (key, params) => this.t(key, params),
  };

  private readonly _contexts: ControllerContexts = buildControllerContexts(this._host);
  private readonly _contextGreeting = new ContextGreetingController(this._contexts.contextGreeting);
  /** AS-7b: der Seiten-Ping einer wartenden Führung — der Kontext des Kontext-Pings, aber mit
   *  eigenem `setLoading` (S1-Review 8): die Angabe „Chip“ kommt hier auch zur Laufzeit nicht durch,
   *  nicht nur dem Typ nach (`SeitenPingContext`). */
  private readonly _seitenPing = new SeitenPing(
    { ...this._contexts.contextGreeting, setLoading: (v) => this._laden(v) });
  private readonly _speech = new SpeechService(this._contexts.speech);

  /** Lebenszyklus-Seam (8-4S-e4). Objekt-Literal deferred Arrows (Muster `_host`);
   *  jeder Zugriff geht LIVE gegen den aktuellen Shell-Zustand/Input. */
  private readonly _lifecycleCtx: LifecycleContext = {
    api: () => this._api,
    apiUrl: () => this.apiUrl(),
    pageContextInput: () => this.pageContext(),
    persistSession: () => this.persistSession(),
    sessionKey: () => this.sessionKey(),
    sessionCookieDomain: () => this.sessionCookieDomain(),
    sessionCookieMaxAge: () => this.sessionCookieMaxAge(),
    greeting: () => this.greeting(),
    startReplies: () => this.startReplies(),
    fuehrungsChips: () => fuehrungsChips(this.fuehrungsAngebote(), _aktuellerPfad(), this.locale()),
    seitenPingWartet: () => seitenPingNoetig(this.ablaufStand(), this._unbestimmtMarke.gilt(this._ablaufUnbestimmt())),
    // WF-5 (Review M1): nach dem Verlauf — wartet nichts mehr, fällt der Merker (auch bei leerem Verlauf)
    verlaufGeklaert: () => {
      if (merkerFaelltNachVerlauf(this.ablaufStand(), !!this._ablaufUnbestimmt())) setzeAblaufSeiteMerker(false);
    },
    showWelcome: () => _attrIsTrue(this.showWelcome()),
    sessionId: () => this.sessionId,
    // F0-Review (Befund 3): ein vorgemerkter Chip gehört zum alten Gespräch — er verfällt sofort
    // (der Gruß des alten Gesprächs meldet sich nicht mehr, `sitzungsWache`).
    setSessionId: (id) => {
      this._chipFaellt();
      if (id !== this.sessionId) this._themenbaum.zuruecksetzen();
      this.sessionId = id;
    },
    resumedViaBsid: () => this._resumedViaBsid,
    setResumedViaBsid: (v) => { this._resumedViaBsid = v; },
    parsedPageContext: () => this.parsedPageContext,
    setParsedPageContext: (ctx) => { this.parsedPageContext = ctx; },
    hasUserMessages: () => this._store.messages().some((m) => m.sender === 'user'),
    setSpeechEnabled: (v) => this.speechBackendEnabled.set(v),
    setMessages: (msgs) => this._store.set(msgs),
    updateMessages: (u) => this._store.update(u),
    addUserMessage: (content, fromHost) => this._store.addUserMessage(content, fromHost),
    addBotMessage: (...args) => this._store.addBotMessage(...args),
    setLatestDebug: (d, ui) => this._setzeLetzte(d, ui),
    isLoading: () => this.isLoading(),
    setLoading: (v) => this._laden(v),
    setVerlaufBereit: (v) => this._verlaufBereit.set(v),
    gastAuftragWartet: () => this._wartendeAuftraege.length > 0,
    contextGreeting: this._contextGreeting,
    seitenPing: (neueSeite) => {
      if (neueSeite) this._seitenPing.zuruecksetzen();
      const stand = this.ablaufStand();
      const unbestimmt = this._ablaufUnbestimmt();
      if (!seitenPingNoetig(stand, this._unbestimmtMarke.gilt(unbestimmt))) return Promise.resolve(false);
      if (!stand) this._unbestimmtMarke.verbrauchen(unbestimmt);   // einmal, auch wenn leer
      return this._seitenPing.senden();
    },
    scrollToLatest: () => this._scroll.scrollToLatest(),
    t: (key, params) => this.t(key, params),
  };
  private readonly _lifecycle = new ShellLifecycle(this._lifecycleCtx);
  /** Paket RB-3 (Review AS-4b, Befund 4): `false`, solange der Verlauf einer fortgesetzten Sitzung
   *  lädt — Aufträge der Gastseite warten (`_mussWarten`), sonst stünde ihre Blase vor dem alten
   *  Gespräch. */
  private readonly _verlaufBereit = signal(true);
  /** Nach dem Laden: zuerst ein wartender Auftrag der Gastseite (Paket 10, H-2),
   *  dann ein zurückgestellter Seitengruß (Review Paket 7, C-5) — der wartet so
   *  hinter dem Auftrag, statt ihm den Zug wegzunehmen. Zuletzt ein Fokus, der
   *  aufs gesperrte Feld traf (`focusInput`). */
  private readonly _nachDemLaden = effect(() => {
    if (this.isLoading()) return;
    // Auch der Wechsel auf „Verlauf lädt“ löst einen Lauf aus — harmlos: Gruß und Fokus warten nur,
    // solange ein Zug lief (Review RB-3, Kleinigkeit 7).
    const verlaufDa = this._verlaufBereit();
    untracked(() => {
      if (verlaufDa) this._auftragNachholen();
      this._lifecycle.loadingEnded();
      this._fokusNachholen();
    });
  });

  /** WF-5 (Plan 2026-11-15): wartet ein Lauf auf eine Seite, steht der Merker, und das Widget
   *  öffnet sich nach dem Seitenwechsel von selbst (`controllers/ablauf-seite-merker`). Gelöscht
   *  erst nach einer Serverantwort ohne Warten — nicht, solange nach dem Neuladen der Verlauf
   *  noch fehlt. */
  private readonly _ablaufSeiteMerker = effect(() => {
    // Review m1: ist der Stand unbestimmt (Anmeldung kam nach dem Neuladen zu spät), nichts ändern —
    // der Seiten-Ping geht trotzdem hinaus, und auf der nächsten Seite muss das Widget aufgehen
    if (this._ablaufUnbestimmt()) return;
    const antwortDa = this.messages().some((m) => m.sender === 'bot' && !m.isLoading && !!m.ui);
    const an = merkerNachStand(this.ablaufStand(), antwortDa);
    if (an !== null) untracked(() => setzeAblaufSeiteMerker(an));
  });

  /** Turn-Lebenszyklus-Seam (8-4S-c). */
  private readonly _sendCtx: SendMessageContext = {
    currentInput: () => this.userInput(),
    vomGastgeber: () => this._hostTurn,
    clearInput: () => {
      this.userInput.set('');
      // Durchtest 13.11.: kam Enter im selben Frame wie die letzte Eingabe, hatte `[value]` noch ''
      // gerendert — das Signal änderte für Angular nichts, der Text blieb im Feld stehen
      const feld = this._inputField()?.nativeElement;
      if (feld) feld.value = '';
    },
    setInput: (text) => this.userInput.set(text),
    sessionId: () => this.sessionId,
    isLoading: () => this.isLoading(),
    setLoading: (v) => {
      // S1-Review 7: endet ein Zug, um den die Person nicht bat (`_ungebeten`), steht seine Antwort
      // ungefragt da — Schonfrist für Chips und Block-Knöpfe (Regel C), bevor das Laden endet
      if (!v && this._ungebeten) {
        this._ungebeten = false;
        this._ungefragt();
      }
      this._laden(v);
    },
    // Jeder Zug der Person schließt offene Fragen (U1-d1) — wie im Backend (`services/ui_antwort`).
    addUserMessage: (content) => {
      this._fragenOeffnen = this._fragen.schliessen();
      this._store.addUserMessage(content, this._hostTurn);
    },
    addBotMessage: (...args) => this._store.addBotMessage(...args),
    removeMessage: (id) => this._store.removeMessage(id),
    updateLoadingPhase: (id, label) => this._store.updateLoadingPhase(id, label),
    appendStreamText: (id, text, pos) => this._store.appendStreamText(id, text, pos),
    clearStreamText: (id) => this._store.clearStreamText(id),
    setScrollTarget: (id) => { this._scroll.setScrollTarget(id); },
    // Nach einem Zug nicht von der Gastseite weg (Paket 10, L-9).
    focusInput: () => { if (fokusZurueckholen(this._element.nativeElement)) this.focusInput(); },
    pageContextEnv: () => {
      const env = Object.keys(this.parsedPageContext).length
        ? { page_context: this.parsedPageContext } : undefined;
      // S1-Review 5: per Klick gesendet — solchen Text nimmt der Server nie als Zustimmung
      return this._chip ? { ...env, eingabe: 'chip' } : env;
    },
    stream: (msg, onEvent, env, action, actionParams, uiAntwort, ...mehr) =>
      this._api.stream(this.sessionId, msg, onEvent, env as any, action, actionParams, uiAntwort, ...mehr),
    // Review zu M-15: der POST-Rückfall eines Zugs hat keine Fortschrittsrahmen
    // und kann ein ganzer Agent-Lauf sein — eigene, längere Frist.
    post: (msg, env, action, actionParams, uiAntwort, ...mehr) =>
      this._api.post(this.sessionId, msg, env as any, action, actionParams, ZUG_POST_FRIST_MS, uiAntwort,
        ...mehr),
    formatPhaseLabel: (evt) => formatPhaseLabel(evt, (k, p) => this.t(k, p)),
    onResult: (resp, msg) => this._onResult(resp, msg),
    t: (key, params) => this.t(key, params),
    probe: () => this.probe(),
    answerFromHistory: async (msg, nachfrage) => {
      // Die Sitzung des Zuges, nicht die beim jeweiligen Abruf (Review C-3).
      const sitzung = this.sessionId;
      // Je Nachfrage ein Abbruch (Paket 9): wird das Widget entfernt, endet auch
      // der laufende Abruf, und eine späte Antwort erreicht `_onResult` nicht mehr.
      const steuerung = new AbortController();
      this._nachfragen.add(steuerung);
      try {
        return await antwortAusVerlaufHolen(
          (signal) => this._api.fetchHistory(sitzung, 6, signal), msg, sitzung, {
            nachId: nachfrage.nachId,
            abgebrochen: () => this._zerstoert || nachfrage.abgebrochen(),
            signal: steuerung.signal,
          });
      } finally {
        this._nachfragen.delete(steuerung);
      }
    },
  };
  /** Das Widget ist entfernt — eine laufende Nachfrage im Verlauf hört auf. */
  private _zerstoert = false;
  /** Laufende Nachfragen im Verlauf und Zweige des Themenbaums — beim Entfernen abgebrochen
   *  (Paket 9; Zweige seit Review U1 gesamt). */
  private readonly _nachfragen = new Set<AbortController>();

  /** Einen Abruf mit eigenem Abbruch starten, der mit dem Widget endet. */
  private async _mitAbbruch<T>(abruf: (signal: AbortSignal) => Promise<T>): Promise<T> {
    // Ein entferntes Widget startet nichts mehr (Review U3-3b, Befund 2: sonst lief ein Stapel weiter).
    if (this._zerstoert) throw new DOMException('Widget entfernt', 'AbortError');
    const steuerung = new AbortController();
    this._nachfragen.add(steuerung);
    try {
      return await abruf(steuerung.signal);
    } finally {
      this._nachfragen.delete(steuerung);
    }
  }

  /** Input-Routing-Seam (8-4S-d2b). */
  private readonly _routingCtx: InputRoutingContext = {
    guideModeActive: this.guideModeActive,
    trustedDomains: () => this._effectiveTrustedDomains(),
    // Nur für die `?bsid=`-Übergabe der Lotsen-Navigation — ohne persist leer (H-4).
    sessionId: () => this.uebergabeKennung(),
    // Der Klick IST die Nutzergeste, ohne die der Browser das Anmeldefenster
    // blockt — deshalb wird hier synchron gestartet und nicht erst nach einem
    // Rundlauf zum Backend. `void`, weil der Vorgang sein Ergebnis selbst in
    // den Verlauf schreibt; die Weiche wartet nicht darauf.
    signIn: () => { this._signInAndRefresh(); },
    // Spread erhält die Aufruf-Arität (1 Arg für Text/Label, 3 für Action-Pill),
    // sonst würden trailing `undefined` weitergereicht — verhaltensgleich, aber
    // die Aufrufer-Signatur bliebe unsauber.
    // S1-Review 5: über diese Weiche geht nur, was ein Chip sendet — der Merker gilt, solange der
    // Zug entsteht (synchron, wie `_hostTurn`), und färbt keine getippte Nachricht mit.
    sendMessage: (...args) => {
      this._chip = true;
      try {
        this.sendMessage(...args);
      } finally {
        this._chip = false;
      }
    },
  };
  /** S1-Review 5: der Zug, der gerade entsteht, kommt von einem Chip (`_routingCtx.sendMessage`). */
  private _chip = false;

  // ── Turn-Ausführung (8-4S-d2a) ──────────────────────────────────
  /** Öffnet, was der gerade entstehende Zug schloss — gesetzt in `_sendCtx.addUserMessage`. */
  private _fragenOeffnen: (() => void) | null = null;

  /** Einen Zug senden; lehnte der Server ihn sicher ab, sind die Fragen, die er schloss, wieder offen — bleibt es
   *  ungewiss, nicht: er kann sie geschlossen haben. Der Merker
   *  steht gleich nach dem Aufruf: die Blase entsteht vor dem ersten `await` (wie bei `_hostTurn`). */
  private async _zugSenden(
    text?: string, action?: string, actionParams?: Record<string, any>, uiAntwort?: UiAntwortAnfrage,
  ): Promise<ZugErgebnis> {
    const zug = runSendMessage(text, action, actionParams, this._sendCtx, uiAntwort);
    const oeffnen = this._fragenOeffnen;
    this._fragenOeffnen = null;
    const ergebnis = await zug;
    if (ergebnis === 'abgelehnt') oeffnen?.();
    return ergebnis;
  }

  /** Einen Chat-Turn senden. `text` leer → Eingabefeld; optionale Direct-
   *  Action (Card-Buttons/Action-Pills). Delegiert an den Orchestrator (8-4S-c),
   *  der Stream/Fallback/Fehler abwickelt und `_onResult` als Erfolgs-Hook ruft.
   *  `uiAntwort` (U1-d1): Antwort auf einen abfragenden UI-Block (`modulAntworten`). */
  sendMessage(
    text?: string, action?: string, actionParams?: Record<string, any>, uiAntwort?: UiAntwortAnfrage,
  ): Promise<void> {
    // U2 (T-10): eine getippte Nachricht (Eingabefeld, Schnellantwort) nimmt den vorgemerkten
    // Stand eines offenen Blocks mit — der Block wird beantwortet statt veraltet. Ist nicht sicher, dass der Zug ankam,
    // ist er wieder offen (wie `modulAntworten`). Ein Auftrag des Gastgebers (`startTask`) ist keine
    // Nachricht der Person und nimmt nichts mit (Review U2, Befund 5).
    const getippt = !action && !uiAntwort && !this._hostTurn && !this.isLoading()
      && !!(text ?? this.userInput()).trim();
    const mit = getippt ? this._vormerkungen.fuerZug(this.messages()) : null;
    if (!mit) return this._zugSenden(text, action, actionParams, uiAntwort).then(() => undefined);
    this._store.update((msgs) => alsBeantwortet(msgs, mit.nachrichtId, mit.blockId, mit.daten));
    return this._zugSenden(text, undefined, undefined, { block_id: mit.blockId, daten: mit.daten })
      .then((ergebnis) => {
        if (ergebnis !== 'angenommen') this._store.update((msgs) => wiederOffen(msgs, mit.nachrichtId, mit.blockId));
      });
  }

  /** Gilt die Blase des laufenden Zuges als Auftrag des Gastgebers?
   *
   *  Ein Merker und kein Parameter, weil `runSendMessage` die Blase selbst
   *  anlegt (`ctx.addUserMessage`). Das ist gefahrlos: der Aufruf steht dort
   *  VOR dem ersten `await`, läuft also synchron innerhalb von `startTask` —
   *  zwischen Setzen und Lesen kann kein zweiter Zug dazwischenkommen. */
  private _hostTurn = false;

  /** **Public API** — einen Auftrag des Gastgebers als Zug starten.
   *
   *  Für Einbettungen, die den Chat auf ein Thema setzen wollen: „hier ist die
   *  Sammlung, hier der Seitentext, leg los" (Nutzer-Entscheid 2026-08-14).
   *  Danach ist es eine gewöhnliche Unterhaltung — der Auftrag ist der erste
   *  Zug, nicht ein Modus.
   *
   *  Der Satz erscheint im Verlauf, aber als eigene Auftrags-Blase: die Person
   *  hat ihn nicht gesagt. Unsichtbar wäre bequemer und unehrlich — sie sähe
   *  eine Antwort auf eine Frage, die sie nie gestellt hat. */
  startTask(text: string): Promise<void> {
    const auftrag = (text ?? '').trim();
    if (!auftrag) return Promise.resolve();
    // Paket 10 (Audit H-2): läuft noch ein Zug — beim Erstaufruf meist der
    // Kontext-Ping —, fiele der Auftrag am `isLoading`-Tor still weg. Er wartet,
    // bis das Laden endet; das Promise erfüllt sich erst mit seinem Zug.
    if (this._mussWarten()) {
      return new Promise((fertig) => this._wartendeAuftraege.push({
        starte: () => this.startTask(auftrag), fertig, sid: this.sessionId }));
    }
    return this._alsGastgeber(() => this.sendMessage(auftrag));
  }

  /** **Public API** (AS-4b, Plan 2026-11-09 E2 A) — einen Ablauf mit Startdaten starten.
   *
   *  Die Gastseite gibt die Kennung des Ablaufs und ihre Daten (`{sammlung: <nodeId>}`); der Zug
   *  geht als Direktaktion `ablauf_starten` mit `{ablauf, start}` hinaus. Das Backend nimmt Daten
   *  bei einem Ablauf mit dem Auslöser „Gastseite“ (seit AS-5a auch „KI schlägt vor“, dann ohne
   *  die Rechte der Gastseite) und prüft sie gegen dessen Startschema —
   *  sie sind Eingaben, nie Rechte. Hier nur: eine gültige Kennung, ein reines Objekt (als JSON
   *  kopiert: keine Funktionen, keine Prototypen). Sonst startet nichts.
   *
   *  Sichtbar als Auftrags-Blase des Gastgebers, wie `startTask`; wartet wie dieser auf einen
   *  laufenden Zug. */
  startAblauf(id: string, daten?: Record<string, unknown>): Promise<void> {
    const geprueft = ablaufStartPruefen(id, daten);
    if (!geprueft) {
      // Review AS-4b, Befund 7: nicht still — aber ohne Werte (Daten der Gastseite)
      console.warn('boerdi-chat: startAblauf — ungültige Kennung oder Startdaten; der Ablauf startet nicht.');
      return Promise.resolve();
    }
    const { ablauf, start } = geprueft;
    // `quelle`: die Bremse „läuft schon“ (Review AS-4b, Befund 1) — und, nur beim Auslöser
    // „Gastseite“, die Herkunft, mit der Kennungen an lesende Werkzeuge dürfen (Entscheid AS-4a, RB)
    const params: Record<string, unknown> = start
      ? { ablauf, start, quelle: 'gastseite' } : { ablauf, quelle: 'gastseite' };
    if (this._mussWarten()) {
      return new Promise((fertig) => this._wartendeAuftraege.push({
        starte: () => this.startAblauf(ablauf, start), fertig, sid: this.sessionId }));
    }
    return this._alsGastgeber(
      () => this.sendMessage(this.t('chat.hostAblauf'), 'ablauf_starten', params));
  }

  /** Paket AS-Ub: „Abbrechen“ in der Ablauf-Leiste — eine Direktaktion. Seit 13.11. bricht das
   *  Backend sofort ab; es fragt nur noch nach, wenn ein Auftrag oder eine Freigabe daran hängt.
   *  Die Marke des angezeigten Laufs geht mit (Review 13.11.): eine veraltete Leiste (zweiter Tab)
   *  bricht so keinen anderen Lauf still ab — dann fragt das Backend erst. */
  onAblaufAbbrechen(): void {
    const lauf = this.ablaufStand()?.lauf;
    void this.sendMessage(this.t('ablauf.leiste.abbrechen'), 'ablauf_abbrechen', lauf ? { lauf } : {});
  }

  /** Ein Auftrag der Gastseite wartet während eines Zugs und, in einer fortgesetzten Sitzung, bis
   *  der Verlauf da ist (Paket RB-3). */
  private _mussWarten(): boolean {
    return this.isLoading() || !this._verlaufBereit();
  }

  /** Einen Zug als Auftrag des Gastgebers senden — der Merker gilt nur, solange die Blase
   *  entsteht. Im `finally`, nicht nach dem `await`: die Blase entsteht synchron, und ein
   *  Merker, der bis zum Ende des Zuges stünde, färbte die nächste getippte Nachricht mit. */
  private _alsGastgeber(senden: () => Promise<void>): Promise<void> {
    this._hostTurn = this._ungebeten = true;
    try {
      return senden();
    } finally {
      this._hostTurn = false;
    }
  }

  /** S1-Review 7: der Zug, der gleich beginnt oder läuft, ist einer, um den die Person nicht bat —
   *  Auftrag oder Ablauf-Start der Gastseite, „Stand prüfen“, der Direktstart. Anders als
   *  `_hostTurn` gilt er bis zum Ende des Zugs (`_sendCtx.setLoading`): dann beginnt die Schonfrist. */
  private _ungebeten = false;

  /** Aufträge und Abläufe des Gastgebers, die während eines Zugs kamen — in ihrer Reihenfolge
   *  (H-2). */
  private readonly _wartendeAuftraege: WartenderAuftrag[] = [];

  /** Den nächsten wartenden Auftrag starten; die übrigen folgen je nach Zugende. */
  private _auftragNachholen(): void {
    let naechster = this._wartendeAuftraege.shift();
    // Querschnitts-Review AS-4, Befund 2: ein Auftrag gehört zu dem Gespräch, in dem er kam —
    // wechselte es inzwischen (Wiederkehr, Neustart), verfällt er, statt im falschen zu laufen.
    // (Leer: eingereiht, bevor die Shell ihr Gespräch hatte — gehört zu keinem anderen.)
    while (naechster && naechster.sid && naechster.sid !== this.sessionId) {
      console.warn('boerdi-chat: ein wartender Auftrag verfällt — das Gespräch wechselte.');
      naechster.fertig();
      naechster = this._wartendeAuftraege.shift();
    }
    if (naechster) void naechster.starte().then(naechster.fertig);
  }

  /** Debug-Panel füttern — Debug-Block und `ui` der jüngsten Antwort zusammen. */
  private _setzeLetzte(debug: DebugInfo | null | undefined, ui?: UiInfo | null): void {
    this.latestDebug.set(debug ?? null);
    this.latestUi.set(ui ?? null);
  }

  /** Was eine Antwort über die Anmeldung und eine wieder offene Frage sagt — nach getippten Zügen wie nach
   *  Karten-Aktionen. */
  private _antwortAuswerten(resp: ChatResponse): void {
    const offen = resp.ui?.frage_wieder_offen;
    if (offen) this._store.update((msgs) => frageWiederOffen(msgs, offen));
    if (resp.auth_invalid) this._zugAbgewiesen();
    else {
      this._frist.planen(resp.auth_expires_at);
      this._nameUebernehmen(resp.auth_display_name);
    }
  }

  /** Erfolgs-Seiteneffekte eines Turns — ALT `sendMessage`-Tail (522-560):
   *  Debug-Panel füttern, query-meta broadcasten, page_action
   *  weiterreichen, Host-Events (Lotsen-Navigate/Suggestion/Routing) feuern und
   *  bei aktivem autoSpeak die Antwort vorlesen. */
  private _onResult(resp: ChatResponse, userMessage: string): void {
    this._setzeLetzte(resp.debug, resp.ui);
    // Paket 19 (Audit 2026-10-31 N-33): erst, was der Zug selbst verlangt —
    // Schreibvorgang, abgewiesene Anmeldung, Vorlesen —, dann die Rückrufe und
    // Ereignisse der Gastseite. Ein werfender Rückruf nahm sonst alles danach mit.
    this.eingabeGesperrt.set(resp.eingabe_gesperrt === true);
    if (resp.prepared_write) this._executePreparedWrite(resp.prepared_write);
    this._antwortAuswerten(resp);
    if (this._speech.autoSpeak && resp.content) {
      this._speech.autoSpeakText(resp.content);
    }
    this._direktStarten(resp);
    try {
      this._meldeAnDieGastseite(resp, userMessage);
    } catch (err) {
      console.error('boerdi: Rückruf der Gastseite gescheitert —', fehlerKurz(err));
    }
  }

  /** Plan 2026-11-10, TB-E3: die KI startet einen Ablauf direkt — das Widget drückt den Knopf aus
   *  `ui.direkt_start` nach dem Zug selbst, derselbe Weg wie ein Klick. Nur einen Knopf, der unter
   *  den Schnellantworten steht und `ablauf_starten` auslöst; nur live (`_onResult`). Er wartet in
   *  der Reihe, bis dieser Zug geladen ist. */
  private _direktStarten(resp: ChatResponse): void {
    const knopf = direktStartKnopf(resp);
    if (!knopf) return;
    // Review TB-E3, Befund 5: vorn in der Reihe — „gleich nach der Antwort“, vor Aufträgen der
    // Gastseite, die schon warten (wie „Stand prüfen“)
    this._wartendeAuftraege.unshift({
      // nicht `onQuickReply`: dessen Tore (gesperrt, Schonfrist) gelten Klicks der Person
      starte: async () => {
        this._ungebeten = true;            // S1-Review 7: das Widget drückt selbst
        routeQuickReply(knopf, this._routingCtx);
      },
      fertig: () => undefined, sid: this.sessionId,
    });
  }

  /** Was die Gastseite von einem Zug erfährt — Rückrufe, Ausgänge, Ereignisse. */
  private _meldeAnDieGastseite(resp: ChatResponse, userMessage: string): void {
    // Review zu N-6: Output UND window-Ereignis nur mit `emit-query-meta` — die
    // Hülle macht den Output über Angular Elements zum DOM-Ereignis am Element.
    if (resp.query_metas?.length && _attrIsTrue(this.emitQueryMeta())) {
      const nutzlast = { queries: resp.query_metas };
      this.queryMeta.emit(nutzlast);
      dispatchHostEvent(HOST_EVENTS.queryMeta, nutzlast);
    }
    this.dispatchPageAction(resp.page_action);
    maybeDispatchGuideNavigate(userMessage, resp.cards, this._contexts.hostEvents);
    maybeDispatchGuideSuggestion(userMessage, resp.cards, this._contexts.hostEvents);
    maybeDispatchRoutingDebug(userMessage, resp, this._contexts.hostEvents);
    this._reportAgentResult(resp);
  }

  /** Das maschinenlesbare Ergebnis an den Gastgeber melden (2026-08-14).
   *
   *  Dieselbe Bedingung wie im Backend (`nodes/persist.py`): gemeldet wird,
   *  sobald es ein Ergebnis ODER einen Ende-Grund gibt. Der Grund allein ist
   *  keine leere Meldung, sondern die Auskunft „dieser Zug gab keins her — und
   *  hier ist, warum". Ohne Schema setzt das Backend beide nicht, und dann
   *  bleibt es hier still: ein Ereignis bei jeder Antwort wäre ein Signal, das
   *  nichts bedeutet. */
  private _reportAgentResult(resp: ChatResponse): void {
    const grund = resp.result_stop_reason || '';
    if (resp.result == null && !grund) return;
    const nutzlast = { result: resp.result ?? null, stop_reason: grund };
    dispatchHostEvent(HOST_EVENTS.agentResult, nutzlast);
    this.agentResult.emit(nutzlast);
  }

  /** Die eine bestätigte Änderung absetzen, die dieser Zug mitgebracht hat (E4).
   *
   *  Absichtlich NICHT abgewartet: der Zug ist zu Ende, seine Antwort steht schon
   *  im Verlauf, und das Eingabefeld darf nicht auf ein fremdes Repositorium
   *  warten. Der Vorgang schreibt sein Ergebnis selbst als Blase — in jedem der
   *  fünf Fälle, auch im gescheiterten (`session/prepared-write.ts`). */
  private _executePreparedWrite(write: PreparedWriteOut): void {
    runPreparedWrite(write, {
      origin: () => (typeof window !== 'undefined' ? window.location?.origin || '' : ''),
      say: (text) => { this._store.addBotMessage(text); this._cdr.markForCheck(); },
      translate: (key, params) => this.t(key, params),
      // Der Vorgang fängt alles Eigene ab und endet immer in einem Satz. Bleibt
      // nur, was hier hereingereicht wird — dann gäbe es ohne diesen Zweig eine
      // unbeachtete Zusage statt eines Eintrags, dem jemand nachgehen kann.
    }).catch(err => console.error('vorbereitete Änderung: Vorgang gescheitert', fehlerKurz(err)));
  }

  /** page_action an alle Hörer: Host-Callback + Angular-Output + window-Event.
   *  MUSS aus jedem API-Pfad laufen, sonst aktualisiert die Canvas nicht.
   *  Verbatim aus ALT chat.component.ts:1075-1080. */
  private dispatchPageAction(pa: { action: string; payload: any } | null | undefined): void {
    if (!pa) return;
    // Review zu N-33: ein werfender Rückruf der Gastseite nimmt Output und
    // Ereignis nicht mit.
    try {
      if (this.onPageAction) this.onPageAction(pa);
    } catch (err) {
      console.error('boerdi: onPageAction der Gastseite gescheitert —', fehlerKurz(err));
    }
    this.pageAction.emit(pa);
    dispatchHostEvent(HOST_EVENTS.pageAction, pa);
  }

  /** Eingabefeld refokussieren — nach jedem Turn (intern) und wenn die
   *  Widget-Hülle das Panel öffnet (ALT `chatRef?.inputField?.…focus()`;
   *  hier eine Methode statt eines öffentlichen ViewChild).
   *
   *  Ein gesperrtes Feld nimmt keinen Fokus an. Beim ersten Öffnen läuft aber
   *  meist der Kontext-Ping (`isLoading`) — der Auftrag wartet dann, bis das
   *  Laden endet (`_nachDemLaden`), statt still zu verfallen. */
  focusInput(): void {
    const vorher = this._fokusZiel();
    setTimeout(() => {
      const feld = this._inputField()?.nativeElement;
      // CI-Befund PR #46: hat die Person den Fokus in den 100 ms selbst gesetzt (in einen Block
      // der Antwort, auf die Gastseite), bleibt er dort.
      const jetzt = this._fokusZiel();
      if (jetzt && jetzt !== vorher && jetzt !== document.body && jetzt !== feld) return;
      if (feld?.disabled && this.isLoading()) this._fokusWartet = true;
      else feld?.focus();
    }, 100);
  }

  /** Wo der Fokus gerade steht — im Shadow DOM des Widgets über dessen Wurzel gefragt (dort ist
   *  `document.activeElement` der Wirt), sonst auf der Seite. */
  private _fokusZiel(): Element | null {
    const wurzel = this._element.nativeElement.getRootNode() as Document | ShadowRoot;
    return wurzel.activeElement ?? document.activeElement;
  }

  private _fokusWartet = false;

  /** Den wartenden Fokus-Auftrag einlösen — mit derselben Vorsicht wie nach
   *  einem Zug: nicht von der Gastseite weg (Paket 10, L-9). */
  private _fokusNachholen(): void {
    if (!this._fokusWartet) return;
    this._fokusWartet = false;
    if (fokusZurueckholen(this._element.nativeElement)) this.focusInput();
  }

  // ── Input-Routing (8-4S-d2b) ────────────────────────────────────
  // Weiche + T-3-Resolver in `input-routing.ts`; hier dünne Delegates über den
  // `_routingCtx`. Der window-Sprung bleibt hier (Seiteneffekt der Komponente).

  /** WLO-Anmeldung starten (Klick auf den `__auth__`-Chip, C5-c2). Der Ausgang
   *  landet als Bot-Blase im Verlauf — die Live-Region der Nachrichtenliste
   *  sagt ihn damit auch ohne Blick auf den Bildschirm an. */
  private startSignIn(): Promise<void> {
    return runSignIn({
      mcpAuthBase: () => this.mcpAuthBase(),
      apiUrl: () => assetBasis(this.assetUrl(), this.apiUrl()),
      origin: () => (typeof window !== 'undefined' ? window.location?.origin || '' : ''),
      say: (text) => { this._store.addBotMessage(text); },
      translate: (key, params) => this.t(key, params),
    });
  }

  /** Ob ein Zugangsblock hinterlegt ist. Ein Signal, weil `sessionStorage`
   *  keine kennt: ohne es bliebe der Knopf im zoneless Betrieb nach dem
   *  Abmelden auf „Abmelden" stehen. Gesetzt beim Bau (der Block überlebt das
   *  Neuladen des Tabs) und nach jedem An-/Abmelden. */
  private readonly _hasAccessBlock = signal(blockBeimStart() !== null);

  /** Paket K2a: „Gespräch fortsetzen“ — ein Ablauf der angemeldeten Person wartet in einem anderen
   *  Gespräch. Gefragt wird, sobald ein Block da ist und kein Zug läuft (einmal je Gespräch). */
  readonly fortsetzen = new FortsetzenController({
    abrufen: (sid) => this._api.offeneVorgaenge(sid),
    sessionId: () => this.sessionId,
    block: () => readAccessBlock(),
  });
  /** Paket AS-Ud (Plan 2026-11-09 §5j): „Meine Vorgänge“ — die eigenen, nicht abgeschlossenen
   *  Vorgänge anderer Gespräche; der Knopf steht nur mit Anmeldung neben dem Anmelde-Knopf. Gilt
   *  wie das Angebot oben nur für das Gespräch und den Block, mit denen gefragt wurde. */
  readonly meineVorgaenge = new MeineVorgaengeController({
    abrufen: (sid) => this._api.eigeneVorgaenge(sid),
    loeschen: async (sid, id) => {
      const gespraech = this.meineVorgaenge.liste().find((v) => v.id === id)?.session_id;
      const ergebnis = await this._api.vorgangLoeschen(sid, id);
      // ein Hinweis „Gespräch fortsetzen“ auf genau diesen Vorgang führte jetzt ins Leere
      if (gespraech && this.fortsetzen.angebot()?.session_id === gespraech) this.fortsetzen.verwerfen();
      return ergebnis;
    },
    sessionId: () => this.sessionId,
    block: () => readAccessBlock(),
  });
  private readonly _vorgaengeKnopf = viewChild<ElementRef<HTMLButtonElement>>('vorgaengeKnopf');
  /** Paket D2 (Plan 2026-11-20, E-D2): in DIESEM Gespräch läuft ein Auftrag — die Eingabe wartet
   *  (K2b) oder der Lauf wartet auf ihn. Markiert den Knopf „Meine Vorgänge“. */
  readonly vorgaengeHier = computed(() =>
    this.eingabeGesperrt() || this.ablaufStand()?.status === 'wartet_auftrag');
  /** D2: die Zahl am Knopf — ab zehn „9+“; die genaue Zahl steht im Namen. */
  readonly vorgaengeZahl = computed(() => {
    const n = this.meineVorgaenge.anzahl();
    return n > 9 ? '9+' : n > 0 ? String(n) : '';
  });
  /** D2: Name des Knopfs — sagt, was Abzeichen und Markierung zeigen. */
  readonly vorgaengeName = computed(() => {
    const n = this.meineVorgaenge.anzahl();
    return [
      this.t('vorgaenge.knopf'),
      n > 0 ? this.t('vorgaenge.knopfOffen', { anzahl: n }) : '',
      this.vorgaengeHier() ? this.t('vorgaenge.knopfHier') : '',
    ].filter(Boolean).join(' – ');
  });

  /** Zählt Anlässe, neu zu fragen, die kein anderes Signal trägt: ein neuer Block (Ticket-Tausch,
   *  Anmeldung — Review K2a, Befund 2/3), ein Neustart (Befund 8). */
  private readonly _fortsetzenAnlass = signal(0);
  private readonly _fortsetzenFragen = effect(() => {
    this._fortsetzenAnlass();
    if (!this._hasAccessBlock() || this.isLoading() || this.probe()) return;
    untracked(() => {
      // D2: danach die Zahl am Knopf „Meine Vorgänge“ — derselbe Abruf wie das Panel, je Gespräch und
      // Block einmal. Nacheinander (Review D, 4): der zweite trifft den gewärmten `/auth/status`.
      void this.fortsetzen.pruefen()
        .then(() => { this._cdr.markForCheck(); return this.meineVorgaenge.vorladen(); })
        .then(() => this._cdr.markForCheck());
    });
  });

  /** Ein neuer Block oder ein neues Gespräch: altes Angebot weg, neu fragen. */
  private _fortsetzenNeu(): void {
    this._standNachAnmeldung.set(null);   // Z-1: galt dem alten Gespräch oder Block
    this.fortsetzen.vergessen();
    this.meineVorgaenge.vergessen();
    this._fortsetzenAnlass.update((n) => n + 1);
  }

  /** Datum des Angebots in der Sprache des Widgets. */
  fortsetzenDatum(v: OffenerVorgang): string {
    return fortsetzenDatum(v.geaendert, this.locale());
  }

  /** Klick auf „Fortsetzen“: auf das Gespräch des Vorgangs wechseln und seinen Verlauf laden. Wartet
   *  dort ein Auftrag, fragt „Stand prüfen“ gleich nach ihm — fertig heißt dann: das Ergebnis wird
   *  abgeholt und der Ablauf geht weiter; sonst kommen „läuft noch“ und die Knöpfe. */
  async onFortsetzen(): Promise<void> {
    const v = this.fortsetzen.gueltiges();
    if (!v || this.isLoading()) return;
    this.fortsetzen.verwerfen();
    // Review K2a, Befund 4: `wechseln` hält das Laden, bis der Verlauf da ist — sonst landete eine
    // getippte Nachricht vor ihm, und „Stand prüfen“ fiele danach still aus.
    await this._zumVorgang(v);
    this.focusInput();   // Befund 5: der geklickte Knopf ist weg — der Fokus nicht ins Leere
  }

  /** Auf das Gespräch eines Vorgangs wechseln (wenn es nicht schon dieses ist) und bei einem
   *  wartenden Auftrag „Stand prüfen“ fragen — für „Fortsetzen“ (K2a) und die Wiederkehr (AS-4c). */
  private async _zumVorgang(v: { session_id: string; status: string; ablauf: string | null },
  ): Promise<boolean> {
    const gewechselt = v.session_id === this.sessionId || await this._lifecycle.wechseln(v.session_id);
    // Review AS-Ud, Befund 1: die Liste „Meine Vorgänge“ galt dem alten Gespräch
    if (gewechselt) this.meineVorgaenge.vergessen();
    // Querschnitts-Review AS-4, Befund 5: der Hinweis „gesperrt“ gehört zum alten Gespräch
    if (gewechselt) this.eingabeGesperrt.set(false);
    if (gewechselt && v.status === 'wartet_auftrag' && v.ablauf) {
      const ablauf = v.ablauf;
      const pruefen = () => {
        this._ungebeten = true;            // S1-Review 7: die Antwort auf „Stand prüfen“
        return this.sendMessage(this.t('fortsetzen.pruefen'), 'ablauf_auftrag_pruefen', { ablauf });
      };
      // Kam nach dem Wechsel schon ein anderer Zug in Gang, wartet „Stand prüfen“ vorn in der
      // Reihe statt still auszufallen (Review AS-4c, Befund 2) — ebenso hinter dem Verlauf.
      if (this._mussWarten()) {
        await new Promise<void>((fertig) => this._wartendeAuftraege.unshift({
          starte: pruefen, fertig, sid: this.sessionId }));
      } else {
        await pruefen();
      }
    }
    this._cdr.markForCheck();
    return gewechselt;
  }

  /** AS-4c (Review, Befund 5): eine Wiederkehr, die an der fehlenden Anmeldung scheiterte —
   *  nach der Anmeldung einmal neu versucht. Nur im Speicher. */
  private _wiederkehrWartet: { kennung: WiederkehrKennung;
    beimErgebnis?: (a: WiederkehrAusgang) => void } | null = null;

  /** Ob ein Zugangsblock da ist — eigene Naht für die Specs. */
  private _hatBlock(): boolean {
    return readAccessBlock() !== null;
  }

  /** Nach der Anmeldung: eine gescheiterte Wiederkehr einmal neu versuchen. */
  private _wiederkehrNachDerAnmeldung(): Promise<unknown> {
    const wartet = this._wiederkehrWartet;
    this._wiederkehrWartet = null;
    return wartet ? this.vorgangFortsetzen(wartet.kennung, wartet.beimErgebnis) : Promise.resolve();
  }

  /** **Public API** (AS-4c, Plan 2026-11-09 R3) — mit einer Vorgang- oder Auftragskennung der
   *  Gastseite (Benachrichtigung, Link) zur Arbeit zurückkehren.
   *
   *  Das Backend gibt das Gespräch nur der angemeldeten Besitzerin; fremd, unbekannt, abgelaufen
   *  und ohne Anmeldung sehen gleich aus. Gefunden: wechseln wie „Fortsetzen“ und bei einem
   *  Auftrag „Stand prüfen“. Nicht gefunden: eine Warnung in der Konsole, ohne die Kennung. */
  async vorgangFortsetzen(roh: { vorgang?: string; auftrag?: string },
    beimErgebnis?: (a: WiederkehrAusgang) => void): Promise<WiederkehrAusgang> {
    const kennung = wiederkehrKennung(roh);
    if (!kennung) {
      console.warn('boerdi-chat: vorgangFortsetzen — genau eine gültige Kennung (vorgang oder auftrag) nötig.');
      beimErgebnis?.('ungueltig');
      return 'ungueltig';
    }
    // Review PR #51 (Widget, Befund 2): wie `startTask` auch auf den Verlauf warten — sonst hinge
    // `restoreHistory` Begrüßung und alten Verlauf unter die neue Blase (derselbe Fehler wie RB-3)
    if (this._mussWarten()) {
      let ausgang: WiederkehrAusgang = 'verworfen';
      return new Promise((fertig) => this._wartendeAuftraege.push({
        starte: () => this.vorgangFortsetzen(kennung, beimErgebnis).then((a) => { ausgang = a; }),
        fertig: () => fertig(ausgang), sid: this.sessionId }));
    }
    const ausgang = await this._wiederkehr(kennung, beimErgebnis);
    // „anmeldung“ meldet erst der neue Versuch nach der Anmeldung (Nachprüfung Querschnitt AS-4,
    // Befund 6: sonst fehlte dem Widget der Merker nach einem gelungenen zweiten Versuch)
    if (ausgang !== 'anmeldung') beimErgebnis?.(ausgang);
    return ausgang;
  }

  private async _wiederkehr(kennung: WiederkehrKennung,
    beimErgebnis?: (a: WiederkehrAusgang) => void): Promise<WiederkehrAusgang> {
    // Review AS-4c, Befund 2: die Abfrage hält das Laden — sonst liefe ein getippter Zug im alten
    // Gespräch, und ohne Treffer bliebe die Warteschlange liegen. Das Ende des Ladens zieht den
    // nächsten wartenden Auftrag nach; `wechseln` und `sendMessage` setzen es gleich danach
    // (synchron) wieder. Querschnitts-Review AS-4, Befund 4: abbrechbar und nur für das Gespräch,
    // in dem gefragt wurde.
    const veraltet = sitzungsWache(() => this.sessionId);
    this._laden(true);
    let v = null;
    let status: number | null = null;
    try {
      v = await this._mitAbbruch((signal) => this._api.wiederkehr(this.sessionId, kennung, signal));
    } catch (e) {
      v = null;
      status = typeof (e as { status?: unknown })?.status === 'number' ? (e as { status: number }).status : 0;
    } finally {
      // ein Neustart hat das Laden selbst freigegeben — und vielleicht schon einen neuen Zug
      if (!veraltet()) this._laden(false);
    }
    if (veraltet() || this._zerstoert) return 'verworfen';
    if (!v) {
      console.warn('boerdi-chat: vorgangFortsetzen — nichts zum Fortsetzen (Anmeldung, Kennung oder Netz).');
      // Im Chat erklärt (Review AS-4c, Befund 5). Ohne Anmeldung (oder abgewiesen) weiß der Client
      // das ohnehin — kein Orakel; „nichts“ lautet für fremd, unbekannt und abgelaufen gleich; ein
      // Server- oder Netzfehler heißt „später“ (Querschnitts-Review AS-4, Befund 6).
      const ausgang: WiederkehrAusgang = !this._hatBlock() || status === 403 ? 'anmeldung'
        : status === 404 || status === null ? 'nichts' : 'fehler';
      if (ausgang === 'anmeldung') this._wiederkehrWartet = { kennung, beimErgebnis };
      const schluessel = { anmeldung: 'wiederkehr.anmelden', nichts: 'wiederkehr.nichts',
        fehler: 'wiederkehr.spaeter' }[ausgang];
      this._store.addBotMessage(this.t(schluessel), false, [],
        ausgang === 'anmeldung' ? [AUTH_QR_MARKER] : []);
      this._cdr.markForCheck();
      return ausgang;
    }
    // Review AS-4c, Befund 6: nur ein Angebot zu genau diesem Gespräch ist erledigt
    if (this.fortsetzen.angebot()?.session_id === v.session_id) this.fortsetzen.verwerfen();
    // ein gescheiterter Wechsel ist kein Ergebnis (Nachprüfung, Befund 8)
    return (await this._zumVorgang(v)) ? 'gefunden' : 'verworfen';
  }

  /** Zweites Review, Z-1: nach einer gelungenen Anmeldung den Stand des Laufs einmal nachholen —
   *  der Verlauf beim Start ging ohne Anmeldung hinaus (neuer Tab, Ticket-Tausch) und kannte ihn
   *  nicht. Die letzten Einträge genügen: der Stand hängt an den Antworten nach der letzten Frage.
   *  Fehler bleiben still (eine Anzeige); ohne Antwort im Ausschnitt bleibt alles, wie es ist. */
  private async _standNachladen(): Promise<void> {
    const sid = this.sessionId;
    const antworten = this.messages().filter((m) => m.sender === 'bot' && !m.isLoading && m.ui).length;
    try {
      const verlauf = await this._api.fetchHistory(sid, 5);
      if (sid !== this.sessionId) return;
      const letzte = [...verlauf].reverse().find((m) => m.role === 'assistant');
      if (!letzte) return;
      this._standNachAnmeldung.set({ stand: letzte.ui?.ablauf ?? null, antworten });
    } catch {
      /* still — die Leiste kommt mit der nächsten Antwort */
    }
  }

  /** AS-Ud: „Meine Vorgänge“ auf- oder zuklappen. */
  onVorgaengeUmschalten(): void {
    void this.meineVorgaenge.umschalten();
  }

  /** AS-Ud: Schließen im Panel (× oder Esc) — der Fokus zurück an den Knopf, der es öffnete. */
  onVorgaengeSchliessen(): void {
    this.meineVorgaenge.schliessen();
    this._vorgaengeKnopf()?.nativeElement.focus();
  }

  /** AS-Ud: „Fortsetzen“ in der Liste — wie der Hinweis „Gespräch fortsetzen“ (K2a). */
  async onVorgangFortsetzen(v: EigenerVorgang): Promise<void> {
    if (this.isLoading()) return;
    this.meineVorgaenge.schliessen();
    if (this.fortsetzen.angebot()?.session_id === v.session_id) this.fortsetzen.verwerfen();
    await this._zumVorgang(v);
    this.focusInput();   // das Panel ist zu — der Fokus nicht ins Leere
  }

  /** × am Hinweis: schließen, Fokus zurück in die Eingabe (Review K2a, Befund 5). */
  onFortsetzenSchliessen(): void {
    this.fortsetzen.verwerfen();
    this.focusInput();
  }

  /** Welches Ticket schon getauscht wurde — der Effect unten feuert bei jedem
   *  Signal-Lauf, der Tausch soll je Wert genau einmal laufen. */
  private _ticketTried = '';

  /** Anmeldung über das Ticket der Gastgeberseite (Attribut `ticket`).
   *
   *  Ein Effect und kein `ngOnInit`-Schritt, weil die zweite Zutat später
   *  kommt: `mcpAuthBase` beginnt leer und wird erst vom Config-Abruf der
   *  Hülle gesetzt. Still, mit Absicht — der Knopf zeigt das Ergebnis, und
   *  ein Fehlschlag lässt ihn auf „Anmelden" stehen (Rückfall auf die
   *  Handanmeldung); die `console.warn`-Zeile ist für die Betreiberseite,
   *  deren Ticket-Template sonst unbemerkt abgelaufen bliebe. */
  private readonly _ticketLogin = effect(() => {
    const ticket = this.ticket().trim();
    const basis = this.mcpAuthBase().trim();
    // Plan 2026-11-07 (R2/CB-9): nach einem ausdrücklichen „Abmelden“ nicht von selbst neu.
    if (!ticket || this._ticketTried === ticket || isSignedOut()) return;
    // Paket 10 (Kurzaudit S-4): bis der Tausch endet, warten Züge — schon bevor die
    // Anmelde-Adresse da ist. Sonst gingen Kontext-Ping und frühe Aufträge anonym.
    if (!this._ticketSperre) {
      const { sperre, freigeben } = anmeldeSperre();
      this._ticketSperre = freigeben;
      this._api.warteAufAnmeldung(sperre);
    }
    if (!basis) return;
    this._ticketTried = ticket;
    void this._tauscheTicket(ticket, basis);
  });

  /** Still anmelden — über das Ticket oder die Sitzung der Seite; bis zum Ende warten die Züge
   *  (S-4). Gibt zurück, ob ein Block da ist. Auch nach Ablauf oder Abweisung des Blocks (Plan
   *  2026-11-07, R1). */
  private _stillAnmelden(
    weg: 'ticket' | 'sitzung', lauf: () => Promise<{ outcome: string; displayName?: string }>,
  ): Promise<boolean> {
    if (!this._ticketSperre) {
      const { sperre, freigeben } = anmeldeSperre();
      this._ticketSperre = freigeben;
      this._api.warteAufAnmeldung(sperre);
    }
    return lauf().then(({ outcome, displayName }) => {
      if (outcome === 'done' && isSignedOut()) {
        // Review 2026-11-07 (Befund 6): während des Tauschs abgemeldet — der neue Block darf
        // nicht bleiben, sonst wäre die Person nach dem Abmelden wieder angemeldet. Auch am
        // Server nicht (Review 2026-11-15): der Widerruf beim Abmelden traf nur den alten Block.
        const frisch = readAccessBlock();
        clearAccessBlock();
        this._hasAccessBlock.set(false);
        if (frisch) void this._api.abmelden(frisch);
        return false;
      }
      // Jeder Tausch der Sitzung meldet seinen Ausgang der Wache: gelungen oder Gast gilt als
      // frische Antwort der Seite, ein Fehlschlag setzt ihre Pause.
      if (weg === 'sitzung') this._wache.getauscht(outcome);
      if (outcome === 'done') {
        this._angemeldetAls.set(displayName ?? '');
        this._nameAusDemZug.set('');   // B4: ein neuer Block — ein Name aus einem Zug galt dem alten
        this._hasAccessBlock.set(readAccessBlock() !== null);
        this._fortsetzenNeu();   // K2a: ein neuer Block kann einer anderen Person gehören
        void this._standNachladen();   // Z-1: der Lauf der Person, nun angemeldet
        void this._wiederkehrNachDerAnmeldung();   // Querschnitts-Review AS-4, Befund 6
        this._cdr.markForCheck();
        return true;
      }
      // „Niemand angemeldet“ ist auf einer Seite des Repositorys der Normalfall für Gäste und
      // keine Zeile für die Betreiberseite wert.
      const stumm = weg === 'sitzung' && (outcome === 'no-session' || outcome === 'off');
      if (!stumm) {
        console.warn(`WLO-Anmeldung über ${weg === 'ticket' ? 'das Seiten-Ticket'
          : 'die Sitzung der Seite'} nicht gelungen:`, outcome);
      }
      // Der Tausch kann einen Block verworfen haben, der nicht mehr zur Person der Seite gehört
      // (`runSessionLogin`) — erreichbar über die Frist: nach 12 Stunden zeigt die Seite einen
      // Gast. Dann sagt es ein Satz, wie bei jeder Anmeldung, die nicht mehr gilt.
      if (this._hasAccessBlock() && readAccessBlock() === null) {
        this._blockVerworfen();
        this._store.addBotMessage(this.t('auth.expired'));
      }
      return false;
    }).finally(() => {
      this._ticketSperre?.();
      this._ticketSperre = null;
    });
  }

  /** Ticket gegen Block tauschen (Weg A). */
  private _tauscheTicket(ticket: string, basis: string): Promise<boolean> {
    return this._stillAnmelden('ticket', () =>
      runTicketLogin({ ticket: () => ticket, mcpAuthBase: () => basis }).then((outcome) => ({ outcome })));
  }

  // ── Anmeldung aus der Sitzung der Seite (Plan 2026-11-15, Weg B) ─────────

  /** Herkunft der Seite, in der das Widget sitzt. */
  private _herkunft(): string {
    return typeof window !== 'undefined' ? window.location?.origin || '' : '';
  }

  /** Gilt der Sitzungs-Weg auf dieser Seite (SA-1)? Ein Ticket der Seite geht vor (SA-6). */
  private _sitzungsWeg(): boolean {
    return !this.ticket().trim()
      && sessionLoginTarget(this.mcpSessionUrl(), this._herkunft()) !== null;
  }

  private _sitzungVersucht = false;

  /** Einmal je Laden, sobald das Config-Bündel die Adresse nennt und sie auf dieser Seite gilt.
   *  Still wie der Ticket-Tausch; nach einem ausdrücklichen „Abmelden“ nicht von selbst (SA-8). */
  private readonly _sessionLogin = effect(() => {
    if (!this._sitzungsWeg()) return;
    // Die Wache gilt, sobald der Weg gilt — auch in einem Tab, in dem sich jemand im Chat
    // abgemeldet hat (dort tut sie nichts, bis „Anmelden“ das Abmelden aufhebt).
    this._api.zugWache = this._wachePruefen;
    if (this._sitzungVersucht || isSignedOut()) return;
    this._sitzungVersucht = true;
    void this._tauscheSitzung();
  });

  /** Was der Sitzungs-Tausch braucht (auch die Frage „wer ist da“ vor einem Zug). */
  private readonly _sitzungsKontext = {
    sessionUrl: () => this.mcpSessionUrl(),
    origin: () => this._herkunft(),
  };

  /** Ein laufender Sitzungs-Tausch — ein zweiter Anlass (Klick, Frist) hängt sich daran — und
   *  das Wort, mit dem der letzte endete (für den Klick, der zum Fehlschlag einen Satz sagt). */
  private _sitzungsLauf: Promise<boolean> | null = null;
  private _sitzungsAusgang = '';

  /** Die Sitzung der Seite gegen einen Block tauschen; er bleibt im Arbeitsspeicher (SA-5). */
  private _tauscheSitzung(): Promise<boolean> {
    if (this._sitzungsLauf) return this._sitzungsLauf;
    const lauf = this._stillAnmelden('sitzung', () => runSessionLogin(this._sitzungsKontext)
      .then((ergebnis) => {
        this._sitzungsAusgang = ergebnis.outcome;
        return ergebnis;
      })).finally(() => { if (this._sitzungsLauf === lauf) this._sitzungsLauf = null; });
    this._sitzungsLauf = lauf;
    return lauf;
  }

  /** Der Block ist weg (abgewiesen, abgemeldet, oder er gehört nicht mehr zur Person der Seite):
   *  Knopf, Frist und die Listen der Person nachziehen. Den Block selbst löscht der Aufrufer. */
  private _blockVerworfen(): void {
    this._hasAccessBlock.set(false);
    this._nameAusDemZug.set('');
    this._frist.vergessen();
    this.fortsetzen.vergessen();
    this.meineVorgaenge.vergessen();
    this._cdr.markForCheck();
  }

  /** Die Wache vor jedem Abruf mit Block (SA-13, `session/sitzungs-wache.ts`): zeigt die Seite
   *  noch die Person, für die der Block gilt — oder inzwischen überhaupt jemanden? */
  private readonly _wache = new SitzungsWache({
    aktiv: () => !this._zerstoert && this._sitzungsWeg() && !isSignedOut(),
    fragen: () => readSessionPerson({ ...this._sitzungsKontext, fristMs: WACHE_FRAGE_MS }),
    verworfen: () => this._blockVerworfen(),
    tauschen: () => this._tauscheSitzung().then((gelungen) => {
      // Ein gelungener Tausch für die neue Person gibt die Erneuerung nach einer Abweisung frei.
      if (gelungen) this._nachAbweisung = '';
      return gelungen;
    }),
    sagen: () => {
      this._store.addBotMessage(this.t('auth.expired'));
      this._cdr.markForCheck();
    },
  });
  /** Was `ChatApiClient` vor jedem Abruf mit Block ruft. Läuft gerade ein Tausch, wartet der
   *  Abruf auf ihn (höchstens `WACHE_TAUSCH_MS`) statt die Seite ein zweites Mal zu fragen. */
  private readonly _wachePruefen = (): Promise<void> => {
    const tausch = this._sitzungsLauf;
    if (!tausch) return this._wache.pruefen();
    return Promise.race([
      tausch.then(() => undefined, () => undefined),
      new Promise<void>((fertig) => setTimeout(fertig, WACHE_TAUSCH_MS)),
    ]);
  };

  /** Kennung des stillen Wegs dieser Seite: das Ticket (Weg A) vor der Sitzung (Weg B). Leer:
   *  die Seite hat keinen. */
  private _stillerWeg(): string {
    const ticket = this.ticket().trim();
    if (ticket) return `ticket:${ticket}`;
    return this._sitzungsWeg() ? 'sitzung' : '';
  }

  /** Den stillen Weg noch einmal gehen — wenn es einen gibt und niemand sich abgemeldet hat.
   *  `false`: kein Tausch möglich. Ein Tausch VOR dem Ablauf verlängert nichts (MCP R1). */
  private _stillErneut(): Promise<boolean> {
    if (isSignedOut() || this._zerstoert) return Promise.resolve(false);
    const ticket = this.ticket().trim();
    const basis = this.mcpAuthBase().trim();
    if (ticket) return basis ? this._tauscheTicket(ticket, basis) : Promise.resolve(false);
    return this._sitzungsWeg() ? this._tauscheSitzung() : Promise.resolve(false);
  }

  /** Die Frist des Blocks (Plan 2026-11-07, R1): auf dem stillen Weg nach dem Ablauf neu
   *  tauschen, sonst kurz davor die Anmeldung anbieten. */
  private readonly _frist = new AnmeldeFrist({
    // Auf einer Seite mit Sitzungs-Weg nur für einen Block AUS der Sitzung: wer sich dort von
    // Hand angemeldet hat, bekommt den Hinweis vor dem Ablauf wie überall (Review 2026-11-15).
    ticketWeg: () => !isSignedOut()
      && (Boolean(this.ticket().trim()) || (sessionBlockOwner() !== null && this._sitzungsWeg())),
    neuTauschen: () => {
      // Ein gelungener Tausch nach Ablauf gibt die Erneuerung nach einer Abweisung wieder frei —
      // sonst endete die zweite 12-h-Frist eines langen Tages im Satz statt im Tausch (Befund 8).
      void this._stillErneut().then((neu) => { if (neu) this._nachAbweisung = ''; });
    },
    hinweisen: () => {
      if (readAccessBlock() === null) return;
      this._store.addBotMessage(this.t('auth.expiresSoon'), false, [], [AUTH_QR_MARKER]);
      this._cdr.markForCheck();
    },
  });

  /** Nach einer Abweisung wird je stillem Weg (`_stillerWeg`) höchstens einmal neu getauscht —
   *  sonst liefe jeder Zug in denselben Kreis, wenn der Server Ticket oder Sitzung selbst nicht
   *  mehr annimmt. */
  private _nachAbweisung = '';

  /** Gibt die Züge frei, die auf den stillen Tausch warten (S-4). */
  private _ticketSperre: (() => void) | null = null;

  /** Was der Knopf in der Fußzeile zeigt — Entscheidung in `session/auth-button`. */
  readonly authButton = computed(() =>
    authButtonState(this.mcpAuthBase(), this._hasAccessBlock(), this._sitzungsWeg()));

  /** Name der Person aus der Sitzung der Seite (SA-9): nur im Arbeitsspeicher, nur am Knopf. */
  private readonly _angemeldetAls = signal('');

  /** Plan 2026-11-19 (B4): der Name, den das Backend in der Antwort eines Zuges nennt
   *  (`auth_display_name`, aus `/auth/status`) — für die Anmeldung von Hand und per Ticket. Nur im
   *  Arbeitsspeicher; geräumt bei Abmelden, Abweisung und neuem Block. */
  private readonly _nameAusDemZug = signal('');

  /** Der Name am Konto-Knopf (Initialen, Name, Menü): der aus der Sitzung der Seite geht vor. Abgemeldet
   *  zeigt der Knopf ihn nicht — auch wenn `_angemeldetAls` den Namen der letzten Anmeldung noch hält
   *  (Abmelden räumt ihn nicht). */
  readonly anzeigename = computed(() => this._angemeldetAls() || this._nameAusDemZug());

  /** B4: den Namen aus der Antwort übernehmen — nur Text, nur mit Block, nur für den Block, mit dem
   *  der Zug hinausging, und nicht über einen Namen aus der Sitzung der Seite. Ein Zug ohne Namen
   *  (Server gerade nicht prüfbar) lässt den bisherigen stehen. */
  private _nameUebernehmen(wert: unknown): void {
    if (typeof wert !== 'string' || this._angemeldetAls()) return;
    // nach Zeichen gekürzt, nicht nach UTF-16-Einheiten — sonst bliebe ein halbes Surrogatpaar
    const name = Array.from(wert.trim()).slice(0, NAME_AUS_DEM_ZUG_MAX).join('').trim();
    const block = readAccessBlock();
    if (!name || block === null || this._api.letzterZugBlock !== block) return;
    this._nameAusDemZug.set(name);
  }

  /** Der Server wies den Block eines Zugs ab. Das gilt dem Block, mit dem der Zug hinausging:
   *  ist inzwischen keiner mehr da (die Wache hat ihn verworfen und es gesagt) oder ein anderer
   *  (sie hat für die neue Person getauscht), trifft die Abweisung ihn nicht (Review 2026-11-15). */
  private _zugAbgewiesen(): void {
    const jetzt = readAccessBlock();
    const gesendet = this._api.letzterZugBlock;
    if (jetzt === null || (typeof gesendet === 'string' && gesendet !== jetzt)) return;
    this._anmeldungAbgewiesen();
  }

  /** Der Server wies den Block ab (Paket 10, Kurzaudit A-3): weg damit, der Knopf
   *  bietet wieder „Anmelden“ an, und ein Satz sagt, warum. */
  private _anmeldungAbgewiesen(): void {
    clearAccessBlock();
    this._blockVerworfen();
    // Nach einem Abmelden ist eine Abweisung keine Nachricht wert (Review 2026-11-07, Befund 8).
    if (isSignedOut()) return;
    // Plan 2026-11-07 (RB-1): ein Block vom stillen Weg lief nach 12 h ab, oder die Sitzung der
    // Seite gehört inzwischen jemand anderem — still neu tauschen, einmal je Weg. Erst wenn das
    // nicht geht, erfährt es die Person.
    const weg = this._stillerWeg();
    if (weg && weg !== this._nachAbweisung) {
      this._nachAbweisung = weg;
      void this._stillErneut().then((neu) => {
        if (!neu) this._store.addBotMessage(this.t('auth.expired'));
        this._cdr.markForCheck();
      });
      return;
    }
    this._store.addBotMessage(this.t('auth.expired'));
  }

  /** Klick auf den Anmelde-/Abmelde-Knopf.
   *
   *  Abmelden räumt NUR den Zugangsblock, nicht das Gespräch — dafür sitzt der
   *  Neustart-Knopf daneben. Anmelden startet SYNCHRON: der Klick ist die
   *  Nutzergeste, ohne die der Browser das Anmeldefenster blockt. */
  onAuthClick(): void {
    if (this.authButton() === 'signOut') {
      // Plan 2026-11-07 (RB-2): das Backend widerruft den Block am MCP-Server. Hier sofort aus dem
      // Tab — er reist ausdrücklich mit, also schadet das Löschen dem Widerruf nicht.
      const block = readAccessBlock();
      // SA-8: mit einem Block aus der Sitzung endet nur der Zugang des Chatbots, nicht die Sitzung.
      const beendetText = sessionBlockOwner() !== null ? 'auth.signedOutSession' : 'auth.signedOut';
      clearAccessBlock();
      markSignedOut();
      this._blockVerworfen();
      void (block ? this._api.abmelden(block) : Promise.resolve(false)).then((beendet) => {
        this._store.addBotMessage(this.t(beendet ? beendetText : 'auth.signedOutLocal'));
        this._cdr.markForCheck();
      });
      return;
    }
    if (this._sitzungsWeg()) {
      this._ausDerSitzungAnmelden();
      return;
    }
    this._signInAndRefresh();
  }

  /** „Anmelden“ auf einer Seite des Repositorys (SA-8): erst die Sitzung der Seite. Gelingt das
   *  nicht, sagt ein Satz, warum — mit dem Chip für die Anmeldung von Hand, wenn die Anlage sie
   *  anbietet (der Chip ist dann die Nutzergeste, die das Anmeldefenster braucht). */
  private _ausDerSitzungAnmelden(): void {
    clearSignedOut();   // der Klick hebt das Abmelden auf (R2/CB-9)
    void this._tauscheSitzung().then((angemeldet) => {
      if (angemeldet) {
        this._nachAbweisung = '';
        return;
      }
      const text = this.t(
        this._sitzungsAusgang === 'no-session' ? 'auth.sessionNone' : 'auth.sessionFailed');
      const vonHand = this.mcpAuthBase().trim() ? [AUTH_QR_MARKER] : [];
      this._store.addBotMessage(text, false, [], vonHand);
      this._cdr.markForCheck();
    });
  }

  /** Anmelden und danach den Knopf nachziehen. Beide Auslöser — dieser Knopf
   *  und der `__auth__`-Chip — laufen hier durch, sonst stünde der Knopf nach
   *  einer Anmeldung über den Chip weiter auf „Anmelden". */
  private _signInAndRefresh(): void {
    const vorher = readAccessBlock();
    void this.startSignIn().then(() => {
      const angemeldet = readAccessBlock() !== null;
      // Eine Anmeldung von Hand hebt das Abmelden auf (R2/CB-9).
      if (angemeldet) clearSignedOut();
      // Ein neuer Block: der Name am Knopf gehörte zur Sitzung der Seite. Bricht die Person das
      // Anmeldefenster ab, bleibt er (Review 2026-11-15).
      if (readAccessBlock() !== vorher) {
        this._angemeldetAls.set('');
        this._nameAusDemZug.set('');
      }
      this._hasAccessBlock.set(angemeldet);
      this._fortsetzenNeu();     // K2a: nach der Anmeldung fragen, mit diesem Block
      if (angemeldet) {
        void this._standNachladen();   // Z-1: der Lauf der Person, nun angemeldet (Review PR #51, W4)
        void this._wiederkehrNachDerAnmeldung();   // AS-4c, Befund 5
      }
    });
  }

  /** FS-2 (Plan 2026-11-20, F0): der Chip, der gedrückt wurde, während der Kontext-Gruß lud — er
   *  geht ab, wenn der Gruß gelungen ist (`_laden`); die Chip-Reihe zeigt ihn als gedrückt. */
  readonly vorgemerkterChip = signal<string | null>(null);
  /** Wann er gedrückt wurde — ein Doppelklick hebt die Vormerkung nicht gleich wieder auf. */
  private _chipUm = 0;
  /** F0-Review (Befund 4): was mit dem vorgemerkten Chip geschah (vorgemerkt, gesendet,
   *  aufgehoben) — der Text der Live-Region neben dem Verlauf. */
  readonly chipMeldung = signal('');
  /** Regel A: lädt gerade der Kontext-Gruß? Nur er sagt es dazu (`_laden`). */
  private readonly _gruss = signal(false);
  /** Regel C: die Uhr der Schonfrist — sie läuft, solange eine ungefragte Antwort erst seit
   *  weniger als `CHIP_FRIST_MS` im Bild steht (`_ungefragt`); sonst leer. */
  private readonly _schonfrist = signal<ReturnType<typeof setTimeout> | undefined>(undefined);
  /** Die Standard-Chips sind gesperrt (`aria-disabled`, ein Klick bleibt wirkungslos): während
   *  jedes Ladens außer dem Kontext-Gruß (Regel B) und in der Schonfrist nach einer ungefragten
   *  Antwort (Regel C). Ein Chip darf nie etwas beantworten, das die Person nicht gesehen hat. */
  readonly chipsGesperrt = computed(() => !!this._schonfrist() || (this.isLoading() && !this._gruss()));

  /** Das Laden setzen. `chip` sagt nur der Kontext-Gruß dazu (Regel A): beim Start darf dann ein
   *  Chip-Klick warten; am Ende heißt es, der Gruß ist gelungen — der vorgemerkte Chip geht ab,
   *  hier und nur hier. Wartet schon ein anderer Auftrag (Gastseite, „Stand prüfen“), hat der den
   *  Vortritt: der Chip gälte sonst dessen Antwort.
   *
   *  Jeder andere Wechsel lässt den vorgemerkten Chip verfallen — im Zweifel zu: ein Zug der
   *  Person beginnt, oder der Gruß endet ohne Erfolg (Fehler, Frist: was auf dem Server geschah,
   *  ist unbekannt). */
  private _laden(an: boolean, chip = false): void {
    const reif = !an && chip && !this._wartendeAuftraege.length && this.vorgemerkterChip();
    if (!reif) this._chipFaellt();
    this._gruss.set(an && chip);
    this.isLoading.set(an);
    if (reif) {
      this.vorgemerkterChip.set(null);
      this.chipMeldung.set(this.t('chips.gesendet'));
      // nicht `onQuickReply`: die Schonfrist nach der Antwort des Grußes (Regel C) gilt neuen
      // Klicks — dieser Chip wurde vorher gewählt
      routeQuickReply(reif, this._routingCtx);
    }
  }

  /** Regel C: eine Antwort erscheint, um die niemand bat (Kontext-Gruß, Seiten-Ping,
   *  automatisches Abholen; seit dem S1-Review auch Auftrag und Ablauf-Start der Gastseite, „Stand
   *  prüfen“ und der Direktstart: `_ungebeten`). Das Laden endet im selben Augenblick — ein Klick,
   *  der schon unterwegs war, träfe einen Chip, bevor jemand die Antwort lesen konnte (auch einen
   *  neuen, der unter den Zeiger rutschte). Die Standard-Chips und die Knöpfe in den Blöcken
   *  (`modulTreffer.beschaeftigt`) bleiben deshalb eine kurze Frist gesperrt. */
  private _ungefragt(): void {
    clearTimeout(this._schonfrist());
    const uhr = (ms: number) => setTimeout(() => this._schonfrist.set(undefined), ms);
    // S1-Review 9: gesperrt ist sofort, gezählt wird erst ab dem nächsten Bild — die Blase ist beim
    // Aufruf noch nicht gezeichnet, und eine lange Antwort braucht dafür spürbar. Die erste Uhr ist
    // der Rückfall für einen verdeckten Tab (dort kommt kein Bild): sie läuft länger.
    const rueckfall = uhr(3 * CHIP_FRIST_MS);
    this._schonfrist.set(rueckfall);
    requestAnimationFrame(() => {
      // neu begonnen, schon zu Ende — oder das Widget ist weg (dann läuft keine Uhr nach)
      if (this._zerstoert || this._schonfrist() !== rueckfall) return;
      clearTimeout(rueckfall);
      this._schonfrist.set(uhr(CHIP_FRIST_MS));
    });
  }

  /** Klick der Person auf einen Standard-Quick-Reply (Action-Pill | Text).
   *
   *  Die Regel (Plan 2026-11-20, „Drittes Review: Warteschlange vereinfacht“) — ein Chip
   *  beantwortet nie etwas, das die Person nicht gesehen hat:
   *   A  Vorgemerkt wird ein Klick NUR, während der Kontext-Gruß lädt (`sendContextPing`, auch der
   *      Neugruß nach einem Sprachwechsel; FS-2: er zeigt keine Lade-Blase, der Klick fiele sonst
   *      still weg). Der Server beantwortet ihn ohne LLM; er öffnet weder Freigabe noch Frage und
   *      führt keinen Ablauf weiter. Gesendet wird der vorgemerkte Chip nur, wenn der Gruß
   *      gelungen ist; bei Fehler, Frist oder unbekanntem Ausgang verfällt er — angesagt
   *      („Vormerkung aufgehoben“).
   *   B  Jedes andere Laden gilt als Zug der Person — auch der Seiten-Ping, der einen Ablauf
   *      weiterführt: die Chips sind gesperrt (`chipsGesperrt`,
   *      `aria-disabled`), der Klick bleibt wirkungslos und wird nicht nachgeholt.
   *   C  Nach einer ungefragten Antwort bleiben sie noch `CHIP_FRIST_MS` gesperrt (`_ungefragt`),
   *      gezählt ab dem nächsten Bild.
   *  Was hier als Text hinausgeht, trägt `environment.eingabe: 'chip'` (S1-Review 5): der Server
   *  nimmt per Klick gesendeten Text nie als Zustimmung zu einer offenen Schreib-Vorschau — das
   *  kann nur der Chip unter der Vorschau (Aktion mit ihrer Kennung) und getippter Text.
   *  Bleibt: ein zweiter Klick hebt die Vormerkung auf; sie verfällt mit dem Gespräch und sobald
   *  ein Zug der Person beginnt. Der Anmelde-Chip geht immer sofort: er sendet nichts, und das
   *  Anmeldefenster braucht den Klick selbst (sonst blockt es der Browser). Lotsen-Chips
   *  (`__guide__`, `__fuehrung__`) kommen hier nicht an — sie navigieren (`onGuideQuickReply`). */
  onQuickReply(reply: string, umschalten = true): void {
    if (!isAuthQuickReply(reply)) {
      if (this.chipsGesperrt()) return;
      if (this.isLoading()) {
        this._chipVormerken(reply, umschalten);
        return;
      }
    }
    routeQuickReply(reply, this._routingCtx);
  }

  /** FS-2: den Chip merken — nach einem gelungenen Kontext-Gruß geht er ab (`_laden`). Ein Zug je
   *  Wartezeit: der letzte Klick gilt. Derselbe Chip noch einmal hebt die Vormerkung auf
   *  (Umschalter, passend zu `aria-pressed`); ein Doppelklick nicht. `umschalten = false` für
   *  Knöpfe, die die Vormerkung nicht zeigen (Eulen-Kopf, `startFuehrung`): dort bestätigt ein
   *  zweiter Klick nur, statt still aufzuheben. */
  private _chipVormerken(reply: string, umschalten = true): void {
    const um = Date.now();
    if (this.vorgemerkterChip() === reply) {
      if (umschalten && um - this._chipUm >= CHIP_FRIST_MS) this._chipFaellt();
      return;
    }
    this._chipUm = um;
    this.vorgemerkterChip.set(reply);
    // Mit dem Namen des Chips: ersetzt ein zweiter den vorgemerkten, wechselt der Text der
    // Live-Region — ein gleicher Text würde nicht noch einmal angesagt.
    this.chipMeldung.set(`${actionQuickReplyLabel(reply)}: ${this.t('chips.vorgemerkt')}`);
  }

  /** Der vorgemerkte Chip verfällt (aufgehoben, Gespräch gewechselt, Zug der Person, Gruß
   *  gescheitert, Widget weg). Angesagt, nicht still. */
  private _chipFaellt(): void {
    if (this.vorgemerkterChip() === null) return;
    this.vorgemerkterChip.set(null);
    this.chipMeldung.set(this.t('chips.verworfen'));
  }

  /** Klick auf einen Guide-Quick-Reply (`__guide__|…`) — Same-Tab-Navigation. */
  onGuideQuickReply(qr: string): void {
    const url = guideQuickReplyTarget(qr, this._routingCtx);
    // AS-7b: der Weg einer Führung darf auf derselben Herkunft auch ohne Vertrauensliste gehen
    if (url) this.onGuideNavigate(url, qr.startsWith(FUEHRUNG_QR_PREFIX));
  }

  /** Bot-getriebene „Bring mich hin"-Navigation — T-3-fail-closed über den
   *  Resolver; nur der window-Sprung ist hier (Verbatim ALT 1093-1097). */
  onGuideNavigate(url: string | undefined, gleicheHerkunft = false): void {
    const finalUrl = resolveGuideNavTarget(url, this._routingCtx, gleicheHerkunft);
    if (!finalUrl) return;
    try { window.location.href = finalUrl; }
    catch { window.open(finalUrl, '_self', 'noopener'); }
  }

  /** Enter (ohne Shift) sendet; Shift+Enter erlaubt Zeilenumbruch. Während einer
   *  IME-Eingabe bestätigt Enter die Komposition und sendet nicht (Paket 10, L-9);
   *  Safari meldet sie nur über `keyCode` 229. */
  onKeydown(event: KeyboardEvent): void {
    if (event.isComposing || event.keyCode === 229) return;
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.sendMessage();
    }
  }

  /** Debug-Panel ein-/ausblenden. */
  toggleDebug(): void {
    this.showDebug.update(v => !v);
  }

  // ── Sammlungs-Aktionen + Pagination (8-2i) ──────────────────────
  // Dünne Delegates auf `controllers/collection-actions.ts` über den in 8-4S-d1
  // gebauten Context; die Card-List meldet nur, WAS geklickt wurde.

  /** „Inhalte" — Sammlung im Chat auflisten (ALT `browseCollection`). */
  browseCollection(nodeId: string, title: string): Promise<void> {
    return browseCollection(nodeId, title, this._contexts.collectionActions);
  }

  /** „Lernpfad" — Lernpfad aus der Sammlung generieren. */
  generateLearningPath(nodeId: string, title: string): Promise<void> {
    return generateLearningPath(nodeId, title, this._contexts.collectionActions);
  }

  /** „Inhalt anzeigen" — Volltext des Materials im Chat öffnen (M17).
   *  Beide Karten-Oberflächen melden hierher: die Gruppen-Box (Default) und
   *  das Flach-Grid. */
  showContentText(nodeId: string, title: string): Promise<void> {
    return showContentText(nodeId, title, this._contexts.collectionActions);
  }

  /** „Mehr anzeigen" — schon geladene Karten aufdecken (client-seitig). */
  showMoreCards(msgId: string): void {
    showMoreCards(msgId, this._contexts.collectionActions);
  }

  /** „Weitere laden" — nächste Seite aus der Sammlung holen (server-seitig). */
  loadMoreCards(msgId: string): Promise<void> {
    return loadMore(msgId, this._contexts.collectionActions);
  }

  // ── Sprache (8-4S-f3) ───────────────────────────────────────────
  // Dünne Delegates; Aufnahme-/TTS-Logik liegt in `speech.service.ts`.

  /** Mikro-Aufnahme starten/stoppen (Transkript geht als Turn raus). */
  toggleRecording(): Promise<void> {
    return this._speech.toggleRecording();
  }

  /** **Public** — die Kennung, die als `?bsid=` zu vertrauten Hosts reisen darf:
   *  die Sitzungs-ID nur mit `persist-session`, sonst `''` (Paket 19, Review zu
   *  H-4). Ohne persist soll die Kennung nirgends liegen bleiben — das WLO-Widget
   *  am Ziel (persist an) legte eine mitgereiste ID sonst bei sich ab. */
  uebergabeKennung(): string {
    const p = this.persistSession();
    return p === true || p === 'true' ? this.sessionId : '';
  }

  /** **Public** — laufende Aufnahme stoppen und verwerfen, ohne Transkription und
   *  ohne Senden (Paket 19, M-13). Die Widget-Hülle ruft es beim Zuklappen. */
  discardRecording(): void {
    this._speech.verwerfen();
  }

  /** Bot-Antwort vorlesen (bzw. laufende Ausgabe stoppen). */
  speakText(text: string): void {
    this._speech.speakText(text);
  }

  /** Vorlese-Automatik an/aus — Button in der Widget-Kopfzeile (ALT
   *  `chatRef?.toggleAutoSpeak()`, chat.component.ts:937-939). */
  toggleAutoSpeak(): void {
    this._speech.toggleAutoSpeak();
  }

  /** Lotsen-Env (`guide_mode` + Host) für jede Anfrage setzen. Die Entscheidung
   *  trifft die Widget-Hülle beim Config-Boot (ALT: gemeinsamer `ApiService` via
   *  DI; hier besitzt die Shell ihren Client, daher dieser Delegate). */
  setGuideEnv(guideMode: boolean, host: string): void {
    this._api.setGuideEnv(guideMode, host);
  }

  /** Welche Maschine diesen Einbau beantwortet (`''` = Vorgabe des Backends).
   *  Delegate wie `setGuideEnv` — die Entscheidung trifft die Widget-Hülle aus
   *  ihrem Host-Attribut, der Client trägt sie an jedem Zug mit. */
  setEngine(mode: string): void {
    this._api.setEngine(mode);
  }

  /** In welcher Form dieser Einbau sein Ergebnis erwartet (`null` = gar keins).
   *  Delegate wie `setEngine` — die Entscheidung trifft die Widget-Hülle aus
   *  ihrem Host-Attribut, der Client trägt sie an jedem Zug mit. */
  setResultSchema(schema: Record<string, any> | null): void {
    this._api.setResultSchema(schema);
  }

  /** N4: Gesamtanleitung fuer diese Einbettung — durchgereicht an den Client. */
  setMasterSkill(an: boolean | null): void {
    this._api.setMasterSkill(an);
  }

  /** O-C: gruppiert diese Anwendung die Treffer? Delegate wie `setEngine` —
   *  die Hülle löst ihr Host-Attribut auf, der Client trägt es an jedem Zug mit.
   *  Bis 2026-08-18 war der Schalter rein visuell und erreichte das Modell nie. */
  setInlineResultGrouping(an: boolean): void {
    this._api.setInlineResultGrouping(an);
  }

  /** O-A: was der Gastgeber erlaubt (`read-only` | `curate` | `full`). */
  setToolMode(modus: string): void {
    this._api.setToolMode(modus);
  }

  /** Paket AS-8b: diese Einbettung ist eine Probe der Studio-Vorschau (Trockenlauf). */
  setProbe(an: boolean): void {
    this.probe.set(an);
    this._api.setProbe(an);
  }

  /** Plan 2026-11-10, TB-E2: Gespräch der Studio-Vorschau — zählt nicht als Betrieb. */
  setVorschau(an: boolean): void {
    this._api.setVorschau(an);
  }

  /** **Public API** (O-B) — Schnellantworten fuer die naechsten Zuege hart
   *  setzen. `[]` oder `null` gibt sie wieder frei. */
  setQuickReplies(chips: string[] | null): void {
    this._api.setQuickReplies(chips);
  }

  /** **Public API** (O-B2) — Chip-Gesamtzahl des Mix-Modus: Host-Chips zuerst,
   *  das Modell fuellt bis zur Zahl auf. `null` = kein Mix (hartes
   *  Ueberschreiben wie bisher). Nur zusammen mit `setQuickReplies` wirksam. */
  setQuickRepliesMax(max: number | null): void {
    this._api.setQuickRepliesMax(max);
  }

  /** **Public API** (G1) — der Gastanwendung ihren Rahmen mitgeben: „so bist du
   *  hier zu verstehen". Der Text erscheint NICHT im Verlauf; er reist als
   *  System-Block mit und wirkt in beiden Maschinen.
   *
   *  `trigger` unterscheidet die beiden Fälle, nach denen gefragt wurde:
   *
   *  * `'next'` (Vorgabe) — der Rahmen wartet auf die nächste Eingabe der
   *    Person und reist dann unsichtbar mit. Das ist der ehrliche Weg: es
   *    entsteht kein Zug, den niemand ausgelöst hat.
   *  * `'now'` — zusätzlich sofort ein Zug. Der braucht einen sichtbaren Anlass,
   *    sonst sähe die Person eine Antwort auf eine Frage, die sie nie gestellt
   *    hat (dieselbe Entscheidung wie bei `startTask` oben). Deshalb `message`:
   *    die kurze Zeile, die als Auftrags-Blase erscheint, während die lange
   *    Anweisung unsichtbar bleibt. Ohne `message` steht der Anweisungstext
   *    selbst in der Blase — nie gar nichts. */
  setHostInstruction(
    text: string, opts?: { trigger?: 'next' | 'now'; message?: string },
  ): Promise<void> {
    const rahmen = (text ?? '').trim();
    this._api.setHostInstruction(rahmen || null);
    if (opts?.trigger !== 'now' || !rahmen) return Promise.resolve();
    return this.startTask((opts.message || '').trim() || rahmen);
  }

  /** Startet die Führung über die Webseite (Eulen-Kopf der Widget-Hülle). Seit dem Tour-Rückbau
   *  (Plan 2026-12-11) der Ablauf `FUEHRUNG_ABLAUF`: gesendet wird der Start-Chip der Begrüßung,
   *  der genau ihn startet (Beschriftung der Redaktion) — als wäre er geklickt, also mit denselben
   *  Sperr- und Vormerkregeln (`onQuickReply`); nur hebt ein zweiter Klick die Vormerkung nicht
   *  auf, die Eule zeigt sie nicht. Trägt die Begrüßung keinen, geht dieselbe Direktaktion mit
   *  `chip: true` und der Beschriftung `greeting.reply.tour` hinaus: der Server startet per Chip
   *  jeden per Knopf startbaren Ablauf, sonst antwortet sein gewöhnlicher Start ehrlich (etwa
   *  „Anmeldung fehlt“). Kein Rückfall auf reinen Text. */
  startFuehrung(): void {
    const chip = this.startReplies().find((qr) => {
      const p = parseActionQuickReply(qr);
      return p?.action === 'ablauf_starten' && p.params['ablauf'] === FUEHRUNG_ABLAUF;
    });
    this.onQuickReply(chip ?? fuehrungsStartChip(this.t('greeting.reply.tour')), false);
  }

  /** Effektive Trust-Liste: Kern-WLO-Domains (immer trusted) + `[trustedHosts]`. */
  private _effectiveTrustedDomains(): string[] {
    const dynamic = this.trustedHosts();
    return [...CORE_TRUSTED_DOMAINS, ...(Array.isArray(dynamic) ? dynamic : [])];
  }

  // ── Lebenszyklus + Public API (8-4S-e5) ─────────────────────────
  // Dünne Angular-Hooks + Host-API; Logik in `lifecycle.ts`/`scroll-follow.ts`.

  /** Boot: Base-URL/Speech/pageContext/Session-Kaskade + Resume vs. Begrüßung. */
  ngOnInit(): void {
    // Review U1-d1 (Plan §3.4): vor dem ersten Zug — das Backend bietet nur Modul-Werkzeuge an, die
    // dieses Widget zeigen kann.
    this._api.setUiModule(Object.keys(this._modulRegister));
    this._lifecycle.init();
    // C1-f1: Die Sprache, die das Widget ANZEIGT, ist auch die, in der das
    // Backend antworten soll. Ohne das schickte `environment.locale` den
    // Browser (`navigator.language`) — ein englisch gestelltes Widget bekam
    // eine deutsche Antwort.
    this._api.setUiLocale(this.locale());
  }

  /** Markdown-Cache verwerfen, wenn sich etwas ändert, das im **gerenderten
   *  HTML** steckt, aber nicht im Cache-Key (`sender|session|text`):
   *
   *  - Trusted-Hosts (async vom Host/Backend): sonst behielten gecachte Bubbles
   *    ihr `target="_blank"` und ihre bsid-freien hrefs für jetzt vertraute
   *    Hosts. Verbatim ALT 214-222.
   *  - Sprache (C1-c): die Icon-Labels des Renderers und die Extern-Warnung
   *    sind übersetzt; ohne Reset bliebe der Verlauf nach dem Umschalten in der
   *    alten Sprache stehen. In C1-b3 gefunden, mit dem Umschalter fällig. */
  ngOnChanges(changes: {
    trustedHosts?: { previousValue?: string[]; currentValue?: string[]; firstChange?: boolean };
    locale?: { previousValue?: Locale; currentValue?: Locale; firstChange?: boolean };
  }): void {
    const hosts = changes.trustedHosts;
    if (hosts && !hosts.firstChange
      && JSON.stringify(hosts.previousValue || []) !== JSON.stringify(hosts.currentValue || [])) {
      this.render.clearCache();
    }
    const sprache = changes.locale;
    if (sprache && !sprache.firstChange && sprache.previousValue !== sprache.currentValue) {
      this.render.clearCache();
      this._api.setUiLocale(this.locale());  // C1-f1: ab dem nächsten Zug
      this._lifecycle.relocalizeWelcome();   // Startnachricht vor der ersten Frage
      this._lifecycle.regreetForLocale();    // Seitengruß in der neuen Sprache (Paket 7, T2)
    }
  }

  /** Aufgeschobene Scroll-Wünsche einlösen (erst nach CD+Paint, finale Höhe). */
  ngAfterViewChecked(): void {
    this._scroll.afterViewChecked();
  }

  /** Auto-Follow-Observer + Speech-Cluster (Mikro/TTS, Privacy!) beim Zerstören
   *  trennen. Verbatim-Teilung aus ALT ngOnDestroy 428-446. */
  ngOnDestroy(): void {
    this._zerstoert = true;
    clearTimeout(this._schonfrist());
    this._chipFaellt();   // ein Gruß, der noch lädt, sendet danach nichts mehr
    this._frist.vergessen();
    for (const steuerung of this._nachfragen) steuerung.abort();
    // Wartende Aufträge gehen mit dem Widget; ihr Promise hängt nicht für immer.
    for (const wartend of this._wartendeAuftraege.splice(0)) wartend.fertig();
    this._scroll.destroy();
    this._speech.destroy();
    this._themenbaum.beenden();
  }

  /** Public API: frische Session + Begrüßung (Header-Restart). */
  restart(): void {
    this.eingabeGesperrt.set(false);
    this._lifecycle.restart();
    this._fortsetzenNeu();
  }

  /** Public API: Session leeren und frisch starten (Host-Seite). */
  resetSession(): void {
    this.eingabeGesperrt.set(false);
    this._lifecycle.resetSession();
    this._fortsetzenNeu();
  }

  /** Public API: Seitenkontext zur Laufzeit ergänzen (SPA ohne Reload). */
  updateContext(ctx: Record<string, any>): void {
    this._lifecycle.updateContext(ctx);
  }

  /** Public API: SPA-Navigation — Seitenkontext ersetzen + Kontext-Ping anbieten. */
  onSpaContextChange(newContext: Record<string, any>): void {
    this._lifecycle.onSpaContextChange(newContext);
  }

  /** **Public** — auf die letzte Nachricht scrollen (WidgetComponent beim Öffnen). */
  scrollToLatest(): void {
    this._scroll.scrollToLatest();
  }
}
