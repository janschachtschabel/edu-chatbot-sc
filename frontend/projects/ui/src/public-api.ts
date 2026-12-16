/**
 * Public surface of the shared `@boerdi/ui` source library (consumed by the
 * widget and — from P9 — the studio app via tsconfig path mapping; never
 * published, so no ng-packagr build step).
 *
 * P8: 8-1 seeded the theme layer; 8-2 adds `session/` (session-id + trusted
 * host, V5-unified), then markdown, chips, cards, swimlanes, ui-bloecke and the
 * page-context detector.
 */
export { applyPrimaryColor, isValidCssColor } from './theme/primary-color';

export {
  deleteSessionCookie,
  generateSessionId,
  isValidSessionId,
  readSessionCookie,
  resolvePersistedSessionId,
  writeSessionCookie,
  writeSessionEverywhere,
} from './session/session-id';
export type { ResolvedSessionId, SessionCookieConfig } from './session/session-id';

export {
  buildTrustedDomains,
  CORE_TRUSTED_DOMAINS,
  externalLinkWarning,
  isTrustedHost,
  mergeTrustedDomains,
  normalizeTrustedDomain,
  withBsid,
} from './session/trusted-host';
export { maybeRewriteOutgoingLink, resolveGuideNavUrl } from './session/link-handoff';
export type { LinkHandoffContext, OutgoingLinkContext } from './session/link-handoff';
// BA-4: Frontend-Schlüssel der b-api (Widget-Attribut `api-key`).
export { bapiKeyHeaders, holdBapiKey } from './session/bapi-key';

// ── Sprache (C1): Kern aus C1-a, Seam aus C1-b1, Quellen aus C1-c ─────
// Die Quellen-Leser standen bis C1-c bewusst NICHT hier — ihr einziger
// Verbraucher war `WidgetLanguage` in derselben Bibliothek. Mit C1-d1 hat das
// Studio seine eigene, vom Widget unabhängige Spracheinstellung; damit gibt es
// den zweiten Verbraucher, und erst jetzt sind sie öffentlich.
//
// NICHT exportiert bleiben: die Kataloge `DE`/`EN` (das sind Widget-Texte, das
// Studio bringt eigene mit), `createTranslator` (nur `I18n` ruft es auf) und
// `readHostLocale` — die Host-Quelle gibt es nur für ein eingebettetes Element;
// beim Studio wäre `<html lang>` die eigene Ausgabe, nicht eine Quelle.
export { I18n } from './i18n/i18n';
export type { TranslateFn } from './i18n/i18n';
export {
  DEFAULT_LOCALE, SUPPORTED_LOCALES, nextLocale, normalizeLocale, resolveLocale,
} from './i18n/locale';
export type { Locale, LocaleSources } from './i18n/locale';
export type { Catalogue, TranslationParams } from './i18n/dictionary';
export {
  readBrowserLocale, readStoredLocale, writeStoredLocale,
} from './i18n/locale-sources';
// C1-d4b2: Auszeichnung mitten im Satz. `einsetzen` bleibt bibliotheks-intern —
// `splitRich` ist sein einziger Aufrufer ausser `createTranslator`.
export { splitRich } from './i18n/rich-text';
export type { RichKind, RichSegment } from './i18n/rich-text';

export { ICONS } from './icons/icons';
export type { IconName } from './icons/icons';
export { SafeSvgPipe } from './icons/safe-svg.pipe';

export { stripLatex } from './markdown/latex';
export { MarkdownRenderer } from './markdown/markdown-renderer';
export type { MarkdownRenderContext } from './markdown/markdown-renderer';

export {
  ACTION_QR_PREFIX,
  actionQuickReplyLabel,
  isActionQuickReply,
  parseActionQuickReply,
} from './chips/action-qr';
export type { ParsedActionQr } from './chips/action-qr';
export {
  GUIDE_QR_PREFIX,
  guideQuickReplyLabel,
  guideQuickReplyUrl,
  isGuideQuickReply,
  shouldHideGuideQuickReply,
} from './chips/guide-qr';
export { QuickRepliesComponent } from './chips/quick-replies.component';

export { detectPageContext } from './page-context/page-context-detector';
export type { DetectedContext } from './page-context/page-context-detector';

export {
  getCardCollectionUrl,
  getCardIcon,
  getCardPrimaryUrl,
  getContentTypeLabel,
  isInhalt,
  isSammlung,
  isThemenseite,
} from './cards/card-utils';
export { getLicenseShort } from './cards/license';
export type { WloCard } from './cards/card-types';
export { WloCardTileComponent } from './cards/wlo-card-tile.component';
export { CardListComponent } from './cards/card-list.component';
export type { CardAction } from './cards/card-list.component';

export {
  cardTooltip,
  displayContent,
  groupedCollectionCards,
  groupedContentCards,
  groupedContentCardsCount,
  groupedSearchTerm,
  groupedSearchUrl,
  groupedTopicCards,
  groupedWebLinks,
  hasGroupedResults,
  isTourMessage,
  itemTooltip,
  searchCtaTooltip,
} from './grouping/result-grouping';
export type { GroupingContext } from './grouping/result-grouping';
export type {
  ChatMessage,
  ChatResponse,
  ContextSnapshot,
  DebugInfo,
  PaginationInfo,
  PolicyDecision,
  QueryMetaEntry,
  SafetyDecision,
  SwimlaneBox,
  ToolOutcome,
  TopicPageView,
  TraceEntry,
  UiInfo,
  WebLink,
} from './grouping/message-types';
// Paket BU-3: das Debug-Panel ist ein nachgeladenes Element (`nachgeladen/ui-debug-panel/`) mit der
// Hülle `debug/debug-panel-huelle.component.ts` in der Shell.
export { DebugPanelHuelleComponent } from './debug/debug-panel-huelle.component';
export { ResultGroupsComponent } from './grouping/result-groups.component';
export type { ResultGroupsContext } from './grouping/result-grouping';
export { SwimlanesComponent } from './grouping/swimlanes.component';

export {
  parseSseBlock,
  postChat,
  StreamHttpError,
  streamChat,
  StreamServerError,
  StreamStaleError,
} from './stream/stream-client';
export type { ChatStreamEvent, PostChatOptions, StreamChatOptions } from './stream/stream-client';

export { BOERDI_LOGO_DATA_URL, BOERDI_LOGO_SVG, boerdiLogoUrl } from './branding/boerdi-logo';
export {
  PRINTABLE_CANVAS_RE,
  printCanvasMaterial,
  printMarkdownDocument,
  printMdToHtml,
  safePrintHref,
} from './print/print-utils';
export { printLearningPath } from './print/print-lernpfad';

export { ContextGreetingController } from './controllers/context-greeting.controller';
export type { ContextGreetingContext } from './controllers/context-greeting.controller';
export {
  browseCollection,
  generateLearningPath,
  loadMore,
  showContentText,
  showMoreCards,
} from './controllers/collection-actions';
export type { CollectionActionsContext } from './controllers/collection-actions';
export { SpeechService } from './speech/speech.service';
export { ohneMarkdownEscapes } from './speech/tts-text';
export type { SpeechContext } from './speech/speech.service';

export {
  _attrEnum, _attrIsTrue, _attrJsonObject, _attrJsonStringArray, _attrNichtAus, _attrPositiveInt,
  _attrTriState,
  PANEL_SIZE_STEPS, TOOL_MODES, WIDGET_THEMES, resolveTheme,
} from './element/attr';
export type { PanelSizeStep, WidgetTheme } from './element/attr';
export {
  maybeDispatchGuideNavigate,
  maybeDispatchGuideSuggestion,
  maybeDispatchRoutingDebug,
} from './host-events/host-events';
export type { GuideSuggestionPayload, HostEventsContext, RoutingDebugPayload } from './host-events/host-events';
export {
  COLLECTION_TREE_CONFIRMED, COLLECTION_TREE_PROPOSED, type CollectionTreeErgebnis, type CollectionTreeUmschlag,
} from './host-events/collection-tree';

// ── Widget-Hülle (8-5): Chat-Shell + die Bausteine, die die Hülle verdrahtet ──
export {
  ChatShellComponent, type WiederkehrAusgang, ablaufStartPruefen, START_JSON_MAX, START_SCHLUESSEL_MAX,
} from './shell/chat-shell.component';
export { wiederkehrKennung } from './stream/offene-vorgaenge';
export { computeInitialExpanded, resolveMergedPageContext } from './widget/widget-init';
export {
  headerNavHrefWithBsid,
  headerNavIconSvg,
  parseGuideModeConfig,
  pickLocalized,
} from './widget/guide-mode-config';
export type { HeaderNavButton, ParsedGuideModeConfig } from './widget/guide-mode-config';
export { fuehrungsChips } from './widget/fuehrung-angebote';
export type { AblaufSeite } from './widget/fuehrung-angebote';
export { PanelState } from './widget/panel-state';
export type { PanelStateContext } from './widget/panel-state';
export { GuideBoot } from './widget/guide-boot';
export type { GuideBootContext } from './widget/guide-boot';
export { GuideNav } from './widget/guide-nav';
export type { GuideNavContext } from './widget/guide-nav';
export { HostBridges } from './widget/host-bridges';
export type { HostBridgesContext } from './widget/host-bridges';
export { WidgetLanguage } from './widget/widget-language';
export { fehlerKurz } from './obs/fehler-kurz';
export type { WidgetLanguageContext } from './widget/widget-language';
