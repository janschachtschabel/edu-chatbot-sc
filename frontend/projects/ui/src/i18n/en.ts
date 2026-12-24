/**
 * English catalogue (C1-c). Same keys as `de.ts`, which stays the fallback:
 * a gap here shows German, never emptiness.
 *
 * Built into the bundle, not fetched — measured at the C1-b1 gate there is
 * enough budget headroom (see `docs/plans/2026-08-02-c1-i18n.md`, "Korrektur
 * 2026-08-02"). No second request means no loading state, no error path and no
 * flash of the wrong language.
 *
 * Typography follows the *target* language, not the source: English uses
 * “curly double quotes” where German uses „…" — the German catalogue's comment
 * on `widget.nav.*` reserved exactly that freedom. Placeholders (`{title}`) are
 * identical to the German ones by contract; a spec pins that.
 */
import { Catalogue } from './dictionary';

export const EN: Catalogue = {
  // ── Custom element shell (widget.component.html) ───────────────────
  // EU AI Act Art. 50 — see the German catalogue for the reasoning.
  'chat.aiGenerated': 'AI-generated answer',
  'widget.open': 'Open chat',
  'widget.close': 'Close',
  'widget.restart': 'New chat',

  'widget.size.larger': 'Enlarge chat',
  'widget.size.smaller': 'Shrink chat',

  'widget.fuehrungStart': 'Start the guided tour of the website',
  'widget.fuehrungHint': 'Click me — I will show you around',

  'widget.status.thinking': 'thinking …',
  'widget.status.speaking': 'speaking …',

  'widget.speech.on': 'Speech output on',
  'widget.speech.off': 'Speech output off',
  'widget.debug.on': 'Debug on',
  'widget.debug.off': 'Debug off',

  /** Accessible name of the language toggle — it names the TARGET language,
   *  because that is what the button does. */
  'widget.language.toDe': 'Switch to German',
  'widget.language.toEn': 'Switch to English',

  'widget.nav.askBefore': 'Shall I take you to “',
  'widget.nav.askAfter': '”?',
  'widget.nav.confirm': 'Take me there',
  'widget.nav.cancel': 'Stay here',

  // ── Chat shell: history, print bars, input footer ──────────────────
  'chat.log': 'Chat history',
  'chat.probe': 'Preview · dry run — nothing is written',
  'chat.speak': 'Read aloud',
  'chat.speakStop': 'Stop',
  'chat.record.start': 'Start voice input',
  'chat.record.stop': 'Stop recording',
  'chat.send': 'Send',
  'chat.hostTask': 'Task from the page',
  'chat.hostAblauf': 'Start workflow',
  'chat.hostRedaktion': 'Topic tree from the editing view',
  'wiederkehr.anmelden': 'Sign in to WLO to continue your work.',
  'wiederkehr.nichts': 'I cannot find anything to continue for this sign-in.',
  'wiederkehr.spaeter': 'I cannot check that right now — please try again shortly.',

  'chat.input.label': 'Message to BOERDi',
  'chat.input.placeholder': 'Type a message…',
  'chat.input.thinking': 'Boerdi is thinking…',
  'chat.input.gesperrt': 'A job is running – continue with the buttons.',
  'fortsetzen.hinweis': '“{titel}” is still waiting in an earlier conversation (last activity {datum}).',
  'fortsetzen.knopf': 'Continue',
  'fortsetzen.schliessen': 'Close notice',
  'fortsetzen.pruefen': 'Check status',
  'vorgaenge.knopf': 'My tasks',
  'vorgaenge.knopfOffen': '{anzahl} open',
  'vorgaenge.knopfHier': 'a job is running here',
  'vorgaenge.titel': 'My tasks in other conversations',
  'vorgaenge.schliessen': 'Close list',
  'vorgaenge.laedt': 'Loading list …',
  'vorgaenge.fehler': 'The list could not be loaded.',
  'vorgaenge.erneut': 'Try again',
  'vorgaenge.leer': 'Nothing is open in other conversations.',
  'vorgaenge.stand': '{status} · last activity {datum}',
  'vorgaenge.status.aktiv': 'Open',
  'vorgaenge.status.wartet_auftrag': 'Job running',
  'vorgaenge.status.wartet_person': 'Waiting for you',
  'vorgaenge.fortsetzen': 'Continue',
  'vorgaenge.fortsetzenName': 'Continue “{titel}”',
  'vorgaenge.loeschen': 'Delete',
  'vorgaenge.loeschenName': 'Delete “{titel}”',
  'vorgaenge.frage': 'Delete “{titel}”? The collected data will be lost and a running job will be stopped here.',
  'vorgaenge.ja': 'Yes, delete',
  'vorgaenge.nein': 'Keep',
  'vorgaenge.geloescht': '“{titel}” deleted.',
  'vorgaenge.geloeschtAuftragWeiter': '“{titel}” deleted. Its job keeps running at the b-api until it ends there — this access may not stop it there.',
  'vorgaenge.lauf.laeuft': 'Running',
  'vorgaenge.lauf.person': 'Waiting for you',
  'vorgaenge.lauf.ki': 'The AI is working',
  'vorgaenge.lauf.freigabe': 'Waiting for your approval',
  'vorgaenge.lauf.seite': 'Waiting for you to open the page',
  'vorgaenge.lauf.beendet': 'Workflow finished',
  'vorgaenge.loeschFehler': '“{titel}” could not be deleted. The list has been reloaded.',
  // AS-Ub: the workflow bar above the input
  'ablauf.leiste.region': 'Running workflow',
  'ablauf.leiste.schritt': 'Step {nr} of {von}',
  'ablauf.leiste.status.laeuft': 'running',
  'ablauf.leiste.status.person': 'waiting for you',
  'ablauf.leiste.stand': '{schritt}, {status}',
  'ablauf.leiste.status.ki': 'the AI is working',
  'ablauf.leiste.status.auftrag': 'job running',
  'ablauf.leiste.status.freigabe': 'waiting for your approval',
  'ablauf.leiste.status.seite': 'waiting for you to open the page',
  'ablauf.leiste.abbrechen': 'Cancel workflow',
  'ablauf.leiste.spaeter': 'Collapse',
  'ablauf.leiste.pausiert': '“{titel}” is waiting — continue here when you are ready.',
  'ablauf.leiste.zeigen': 'Expand',
  'ablauf.leiste.daten': 'Collected data ({anzahl})',
  'chat.input.recording': 'Recording… click Stop to finish',

  'chat.print.learningPathTitle': 'Print learning path as PDF',
  'chat.print.learningPath': 'Print learning path / save as PDF',
  'chat.print.materialTitle': 'Print material as PDF',
  'chat.print.canvas': 'Print {label} / save as PDF',
  'chat.print.canvasFallback': 'Material',

  // ── Flat card list (card-list.component) ───────────────────────────
  'cards.browse': 'Contents',
  'cards.learningPath': 'Learning path',
  'cards.topicPage': 'Topic page',
  'cards.topicPageMore': 'Show more topic pages',
  'cards.topicTooltip.single': 'Open topic page',
  'cards.topicTooltip.more': 'Topic page ({variant}) — more available',
  'cards.showContent': 'Show content',
  'cards.skills.one': '1 skill approved',
  'cards.skills.many': '{count} skills approved',
  'cards.pagination.count': '{visible} of {total} results',
  'cards.pagination.showMore': 'Show more',
  'cards.pagination.loadMore': 'Load more',
  'cards.pagination.loading': 'Loading…',

  // ── Result boxes (result-groups.component) ─────────────────────────
  'groups.topics': 'Topic pages',
  'groups.collections': 'Collections',
  'groups.materials': 'Selected items',
  'groups.web': 'Web page contents',
  'groups.showContent': 'Show contents of {title} in the chat',
  'groups.webItem': '{title} (web page)',
  'groups.webItemUntitled': 'Web page',
  'groups.cta.withTerm': 'Results for “{term}”',
  'groups.cta.all': 'All results in search',
  'groups.cta.sub': 'Show all matching items',
  'groups.ctaTooltip.all': 'Show all results in search',
  'groups.ctaTooltip.withTerm': 'Show all results in search for “{term}”',

  // ── Topic-page swimlanes (swimlanes.component) ─────────────────────
  'swimlanes.heading': '{heading} (excerpt)',
  'swimlanes.headingFallback': 'Contents',
  'swimlanes.cta.title': 'Go to the full topic page: {title}',
  'swimlanes.cta.label': 'Go to the topic page “{title}”',
  'swimlanes.cta.sub': 'View all contents on the topic page',

  // ── Content types (C1-b3) ──────────────────────────────────────────
  'contentType.topicPage': 'Topic page',
  'contentType.collection': 'Collection',
  'contentType.video': 'Video',
  'contentType.worksheet': 'Worksheet',
  'contentType.interactive': 'Interactive content',
  'contentType.audio': 'Audio',
  'contentType.quiz': 'Quiz',
  'contentType.presentation': 'Presentation',
  'contentType.exercise': 'Exercise',
  'contentType.course': 'Course',
  'contentType.website': 'Web page',
  'contentType.material': 'Material',
  'contentType.fallback': 'Content',

  // ── Stream loading phases (phase-label) ────────────────────────────
  'phase.connected': 'Connecting …',
  'phase.safety_classify': 'Understanding your request …',
  'phase.context': 'Loading session context …',
  'phase.policy': 'Checking data protection …',
  'phase.pattern': 'Choosing the right answer …',
  'phase.wlo_search': 'Searching WLO contents …',
  'phase.topic_content': 'Loading topic page contents …',
  'phase.response': 'Composing the answer …',
  'phase.query_meta': 'Search results compiled',
  'phase.agent_iteration': 'Working out the next step …',
  'phase.agent_tool': 'Working with WLO contents …',
  'phase.fromHistory': 'Connection interrupted — fetching the answer …',

  // ── Link warning (trusted-host + markdown-renderer) ────────────────
  'link.external': 'Caution! External URL.',
  'link.externalSr': 'external link, opens in a new tab',

  // ── Quick-reply chips (C1-b4) ──────────────────────────────────────
  'chips.guideFallback': 'Take me there',
  'chips.guideTitle': 'Go to the page in this tab',
  'chips.vorgemerkt': 'Queued – will be sent as soon as the chat is ready. Select again to cancel.',
  'chips.gesendet': 'Queued reply sent',
  'chips.verworfen': 'Queued reply cancelled',
  'chips.gesperrt': 'Available again once the answer has arrived',

  // ── Bot error bubbles (C1-b4) ──────────────────────────────────────
  'error.browseCollection': 'Sorry, I could not load the contents of “{title}”. Please try again!',
  'error.contentText': 'Sorry, I could not load the content of “{title}”. Please try again!',
  'error.learningPath': 'Sorry, I could not create the learning path for “{title}”. Please try again!',
  'error.draftFromCollection': 'Sorry, I could not open the structure of “{title}” as a draft. Please try again!',
  'error.auftragAbholen': 'I could not fetch the result of the job just now. Tap “Check status” again in a moment.',
  'error.auftragAbbrechen': 'I could not cancel the job just now. Please try again in a moment.',
  'error.auftragFreigabe': 'Your decision did not get through just now. Please try again in a moment.',
  'error.auftragFreigabeUnklar': 'I cannot tell whether your decision got through. Please choose again in the '
    + 'preview: if it had already arrived, I will tell you, and nothing starts twice.',
  'error.antwortAnzeige': 'The answer has arrived but cannot be displayed. Reload the page.',
  'error.transcription': 'Voice input could not be processed. Please type your message.',
  'error.micDenied': 'I cannot reach your microphone. Allow access in your browser '
    + 'or simply type your question.',
  'error.generic': 'Sorry, something went wrong. Please try again.',
  'error.genericNumber': 'Sorry, something went wrong. Please try again. (Error number: {nummer})',
  'debug.laedt': 'Loading diagnostics view …',
  'debug.ladeFehler': 'The diagnostics view could not be loaded. Switching it off and on again retries.',
  'debug.onlyInStudio': 'The full diagnostics of this answer (persona, signals, trace, cost) are in the Studio under “Sessions”.',
  'debug.ui.pattern': 'Pattern',
  'debug.ui.intent': 'Intent',
  'debug.ui.state': 'State',
  'debug.ui.tools': 'Tools',
  'error.rateLimited': 'A lot of requests are arriving at once right now. Please '
    + 'wait a moment and then send your message again.',
  'error.rateLimitedWait': 'A lot of requests are arriving at once right now. '
    + 'Please send your message again in {sekunden} s.',
  'error.busy': 'One moment — I am still answering your previous message. '
    + 'Please send this one again shortly.',
  'error.probeOhneRecht': 'The preview needs a valid Studio sign-in. Please sign in to the '
    + 'Studio again and restart the preview.',
  'error.stale': 'This is taking unusually long — please ask your question again in '
    + 'a moment. If my answer does finish after all, you will find it '
    + 'in the history the next time you open the chat.',

  // ── Greeting: the FALLBACK only (C1-b4) ────────────────────────────
  /** The regular case is editorial content from `welcome-config.yaml` and stays
   *  German by decision — these six only appear when host and studio config
   *  deliver nothing. */
  'greeting.default': 'Hey, great to have you here! I am Boerdi, the clever owl of '
    + 'WissenLebtOnline.\nI can show you how to bring your knowledge or '
    + 'learning content into the age of AI. Or I can help you find '
    + 'existing content in our database.',
  'greeting.reset': 'Hello! How can I help you?',
  'greeting.reply.aiAge': 'How do I bring my content into the age of AI?',
  'greeting.reply.search': 'I am looking for content on a topic.',
  'greeting.reply.tour': 'Guide me through the website step by step.',
  'greeting.reply.about': 'What is WissenLebtOnline?',

  // ── Print window (print-utils) ─────────────────────────────────────
  'print.button': '🖨 Print / Save as PDF',
  'print.docTitle': '{title} – BadBoerdi',
  'print.learningPath': 'Learning path',
  'print.usedContents': 'Contents used ({count})',
  'print.meta': 'BadBoerdi · {date}',
  'print.footer': 'Created with BadBoerdi · WirLernenOnline.de · {date}',
  'print.popupBlockedMaterial': 'Please allow pop-ups for this page in order to print the material.',
  'print.popupBlockedLearningPath': 'Please allow pop-ups for this page in order to print the learning path.',

  // ── WLO sign-in (C5-c2) ────────────────────────────────────────────
  'auth.signIn': 'Sign in with your WLO account',
  'auth.done': 'You are signed in with your WLO account. From now on I act in your name.',
  'auth.denied': 'Understood, no sign-in. I can still search and show things — I cannot change anything in WLO.',
  'auth.popupBlocked': 'Your browser blocked the sign-in window. Please allow pop-ups for this page, then tap the chip again.',
  'auth.unavailable': 'This installation does not offer WLO sign-in. Searching and showing still work.',
  'auth.timeout': 'Nothing came back from the sign-in. You can try again at any time.',
  'auth.cancelled': 'Sign-in cancelled — the sign-in window was closed. You can try again at any time.',
  'auth.failed': 'The sign-in did not work. Please try again.',
  'auth.konto.aus': 'Sign in – not signed in',
  'auth.konto.an': 'Account – signed in as {name}',
  'auth.konto.anOhneName': 'Account – signed in',
  'auth.konto.abmelden': 'Sign out',
  'auth.signedInAs': 'Signed in as {name}',
  'auth.signedIn': 'Signed in',
  'auth.signedOutSession': 'Signed out. I am searching anonymously again. You stay signed in to WLO itself.',
  'auth.sessionNone': 'Nobody is signed in to WLO on this page right now. Sign in there, then tap “Sign in” again.',
  'auth.sessionFailed': 'I could not take over your WLO session just now. Please try again in a moment.',
  'auth.signedOut': 'Signed out. I am searching anonymously again — the access has ended.',
  'auth.signedOutLocal': 'Signed out. I am searching anonymously again — the access is gone from this tab. Whether it has also ended at WLO could not be confirmed just now.',
  'auth.expiresSoon': 'Your WLO sign-in expires in a few minutes. Feel free to sign in again so I can keep changing things in WLO for you.',
  'auth.expired': 'Your WLO sign-in is no longer valid, probably it expired. I continued without it — to change things in WLO, please sign in again.',

  // ── Prepared change in the repository (E4) ─────────────────────────
  'prepared.done': 'Done — the change is saved in the repository.',
  'prepared.blocked': 'I am not allowed to carry out this change from here. Nothing was changed.',
  'prepared.signedOut': 'You are not signed in to the repository right now, so I changed '
    + 'nothing. Sign in on this tab and tell me again.',
  'prepared.unreachable': 'I could not establish with the repository who you are. '
    + 'Nothing was changed.',
  'prepared.failed': 'The repository refused the change. Nothing was changed.',

  // ── Format values, not texts ───────────────────────────────────────
  /** `lang` marking of the print document (WCAG 3.1.1). */
  'format.htmlLang': 'en',
  /** BCP-47 tag for `toLocaleDateString` in the print window. `en-GB` and not
   *  `en-US`: WLO is a European offering, so "2 August 2026" over "August 2". */
  'format.dateLocale': 'en-GB',
};
