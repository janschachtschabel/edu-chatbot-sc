/**
 * Deutscher Katalog — die Standardsprache und zugleich der Rückfall für jede
 * andere. Deshalb ist er **eingebaut** und wird nicht nachgeladen: eine fehlende
 * Netzantwort darf die Oberfläche nie textlos lassen.
 *
 * Schlüssel sind flach und nach Ort benannt (`widget.*` = Hülle des Custom
 * Elements). Sie wachsen mit den Scheiben C1-b2 bis C1-b4; der Entwurf steht in
 * `docs/plans/2026-08-02-c1-i18n.md`.
 *
 * Die Texte sind aus den Templates übernommen, ZEICHENGETREU — inklusive
 * „ (U+201E) mit schlichtem " als Gegenstück, Halbgeviertstrich und
 * Auslassungspunkten. Bestehende Tests prüfen sie wörtlich.
 */
import { Catalogue } from './dictionary';

export const DE: Catalogue = {
  // ── Hülle des Custom Elements (widget.component.html) ──────────────
  // ── EU-AI-Act Art. 50: die Kennzeichnung ────────────────────────────
  // Nutzer müssen erkennen KÖNNEN, dass sie mit einer KI sprechen — nicht nur
  // einmal beim Start, sondern an der Antwort selbst. Deshalb steht der Hinweis
  // unter JEDER Bot-Blase und nicht bloss in der Begrüssung: wer mitten im
  // Verlauf einsteigt oder zurückscrollt, sieht ihn trotzdem.
  'chat.aiGenerated': 'KI-generierte Antwort',
  'widget.open': 'Chat öffnen',
  'widget.close': 'Schließen',
  'widget.restart': 'Neuer Chat',

  /** U2a — der Knopf benennt das ZIEL, nicht den Ist-Zustand: „groß" allein
   *  ließe offen, ob das der aktuelle oder der kommende Zustand ist. */
  'widget.size.larger': 'Chat vergrößern',
  'widget.size.smaller': 'Chat verkleinern',

  /** aria-label des Eulen-Knopfs: er startet die Führung über die Webseite
   *  (Ablauf `fuehrung`, Tour-Rückbau Plan 2026-12-11). */
  'widget.fuehrungStart': 'Führung über die Webseite starten',
  'widget.fuehrungHint': 'Klick mich — ich zeig dir die Seite',

  'widget.status.thinking': 'denkt nach …',
  'widget.status.speaking': 'spricht …',

  'widget.speech.on': 'Sprachausgabe an',
  'widget.speech.off': 'Sprachausgabe aus',
  'widget.debug.on': 'Debug an',
  'widget.debug.off': 'Debug aus',

  /** Zugänglicher Name des Sprach-Umschalters (C1-c). Er benennt die ZIEL-
   *  sprache, denn das ist, was der Knopf tut — nicht die aktive, die schon an
   *  der ganzen Oberfläche abzulesen ist. Ein Schlüssel je Ziel statt eines mit
   *  Platzhalter: „Auf Englisch umschalten" beugt im Deutschen den Sprachnamen,
   *  und die Zuordnung Ziel→Schlüssel bleibt eine Erlaubnisliste im Code —
   *  dasselbe Muster wie bei `formatPhaseLabel`. */
  'widget.language.toDe': 'Auf Deutsch umschalten',
  'widget.language.toEn': 'Auf Englisch umschalten',

  /** Lotsen-Banner. Bewusst zwei Schlüssel statt einem mit Platzhalter: das
   *  Ziel steht im Original fett (`<strong>`), und ein Platzhalter-Schlüssel
   *  müsste dafür Markup transportieren — mit einem Wert, der vom Bot kommt.
   *  So bringt außerdem jede Sprache ihre eigenen Anführungszeichen mit. */
  'widget.nav.askBefore': 'Soll ich dich zu „',
  'widget.nav.askAfter': '" bringen?',
  'widget.nav.confirm': 'Bring mich hin',
  'widget.nav.cancel': 'Hier bleiben',

  // ── Chat-Shell: Verlauf, Druckleisten, Eingabe-Footer ──────────────
  'chat.log': 'Chat-Verlauf',
  // Paket AS-8b: Probe der Studio-Vorschau
  'chat.probe': 'Probe · Trockenlauf — es wird nichts geschrieben',
  'chat.speak': 'Vorlesen',
  'chat.speakStop': 'Stop',
  'chat.record.start': 'Spracheingabe starten',
  'chat.record.stop': 'Aufnahme stoppen',
  'chat.send': 'Senden',
  'chat.hostTask': 'Auftrag der Seite',
  'chat.hostAblauf': 'Ablauf starten',
  'chat.hostRedaktion': 'Themenbaum aus der Bearbeitungsansicht',
  'wiederkehr.anmelden': 'Melde dich bei WLO an, dann geht es mit deiner Arbeit weiter.',
  'wiederkehr.nichts': 'Unter dieser Anmeldung finde ich dazu nichts mehr zum Fortsetzen.',
  'wiederkehr.spaeter': 'Das kann ich gerade nicht prüfen — versuch es gleich noch einmal.',
  /** An einer Ergebnis-Box aus dem Verlauf, die dort gekappt gespeichert ist. */

  'chat.input.label': 'Nachricht an BOERDi',
  'chat.input.placeholder': 'Nachricht eingeben…',
  'chat.input.thinking': 'Boerdi denkt nach…',
  'chat.input.gesperrt': 'Ein Auftrag läuft – weiter geht es mit den Knöpfen.',
  'fortsetzen.hinweis': 'In einem früheren Gespräch wartet noch „{titel}“ (zuletzt {datum}).',
  'fortsetzen.knopf': 'Fortsetzen',
  'fortsetzen.schliessen': 'Hinweis schließen',
  'fortsetzen.pruefen': 'Stand prüfen',
  'vorgaenge.knopf': 'Meine Vorgänge',
  // Plan 2026-11-20 (E-D2): der Name des Knopfs trägt, was Abzeichen und Markierung zeigen.
  'vorgaenge.knopfOffen': '{anzahl} offen',
  'vorgaenge.knopfHier': 'hier läuft ein Auftrag',
  'vorgaenge.titel': 'Meine Vorgänge in anderen Gesprächen',
  'vorgaenge.schliessen': 'Liste schließen',
  'vorgaenge.laedt': 'Liste wird geladen …',
  'vorgaenge.fehler': 'Die Liste ließ sich nicht laden.',
  'vorgaenge.erneut': 'Erneut versuchen',
  'vorgaenge.leer': 'In anderen Gesprächen ist nichts offen.',
  'vorgaenge.stand': '{status} · zuletzt {datum}',
  'vorgaenge.status.aktiv': 'Offen',
  'vorgaenge.status.wartet_auftrag': 'Auftrag läuft',
  'vorgaenge.status.wartet_person': 'Wartet auf dich',
  'vorgaenge.fortsetzen': 'Fortsetzen',
  'vorgaenge.fortsetzenName': '„{titel}“ fortsetzen',
  'vorgaenge.loeschen': 'Löschen',
  'vorgaenge.loeschenName': '„{titel}“ löschen',
  'vorgaenge.frage': '„{titel}“ löschen? Die gesammelten Daten gehen verloren, ein laufender Auftrag wird hier beendet.',
  'vorgaenge.ja': 'Ja, löschen',
  'vorgaenge.nein': 'Behalten',
  'vorgaenge.geloescht': '„{titel}“ gelöscht.',
  'vorgaenge.geloeschtAuftragWeiter': '„{titel}“ gelöscht. Sein Auftrag läuft bei der b-api weiter, bis er dort von selbst endet — dieser Zugang darf ihn dort nicht beenden.',
  'vorgaenge.lauf.laeuft': 'Läuft',
  'vorgaenge.lauf.person': 'Wartet auf dich',
  'vorgaenge.lauf.ki': 'Die KI ist dran',
  'vorgaenge.lauf.freigabe': 'Wartet auf deine Freigabe',
  'vorgaenge.lauf.seite': 'Wartet auf den Seitenwechsel',
  'vorgaenge.lauf.beendet': 'Ablauf beendet',
  'vorgaenge.loeschFehler': '„{titel}“ ließ sich nicht löschen. Die Liste ist neu geladen.',
  // Paket AS-Ub: die Ablauf-Leiste über dem Eingabefeld
  'ablauf.leiste.region': 'Laufender Ablauf',
  'ablauf.leiste.schritt': 'Schritt {nr} von {von}',
  'ablauf.leiste.status.laeuft': 'läuft',
  'ablauf.leiste.status.person': 'wartet auf dich',
  'ablauf.leiste.stand': '{schritt}, {status}',
  'ablauf.leiste.status.ki': 'die KI ist dran',
  'ablauf.leiste.status.auftrag': 'Auftrag läuft',
  'ablauf.leiste.status.freigabe': 'wartet auf deine Freigabe',
  'ablauf.leiste.status.seite': 'wartet auf den Seitenwechsel',
  'ablauf.leiste.abbrechen': 'Ablauf abbrechen',
  'ablauf.leiste.spaeter': 'Einklappen',
  'ablauf.leiste.pausiert': '„{titel}“ wartet — hier geht es weiter, wenn du so weit bist.',
  'ablauf.leiste.zeigen': 'Aufklappen',
  'ablauf.leiste.daten': 'Gesammelte Daten ({anzahl})',
  'chat.input.recording': 'Aufnahme läuft… Klicke Stop zum Beenden',

  'chat.print.learningPathTitle': 'Lernpfad als PDF drucken',
  'chat.print.learningPath': 'Lernpfad drucken / als PDF speichern',
  'chat.print.materialTitle': 'Material als PDF drucken',
  /** `{label}` ist der Canvas-Typ aus `print-gates` — dort noch deutsch
   *  hartkodiert, das räumt C1-b3 ab. Als Platzhalter, damit eine andere
   *  Sprache ihn auch woanders im Satz unterbringen kann. */
  'chat.print.canvas': '{label} drucken / als PDF speichern',
  /** Rückfall von `printableCanvasLabel`, wenn der Backend-Sentinel weder Typ
   *  noch Titel trägt. Typ und Titel selbst sind Backend-Daten und bleiben
   *  unübersetzt. */
  'chat.print.canvasFallback': 'Material',

  // ── Flache Card-Liste (card-list.component) ────────────────────────
  'cards.browse': 'Inhalte',
  'cards.learningPath': 'Lernpfad',
  'cards.topicPage': 'Themenseite',
  'cards.topicPageMore': 'Weitere Themenseiten anzeigen',
  'cards.topicTooltip.single': 'Themenseite öffnen',
  'cards.topicTooltip.more': 'Themenseite ({variant}) — weitere verfügbar',
  'cards.showContent': 'Inhalt anzeigen',
  // Skill-Hinweis an der Sammlungskachel. Getrennte Formen statt „1 Skill(s)",
  // wie schon bei ``cards.topicTooltip.*``.
  'cards.skills.one': '1 Skill freigegeben',
  'cards.skills.many': '{count} Skills freigegeben',
  'cards.pagination.count': '{visible} von {total} Ergebnissen',
  'cards.pagination.showMore': 'Mehr anzeigen',
  'cards.pagination.loadMore': 'Weitere laden',
  'cards.pagination.loading': 'Lade…',

  // ── Ergebnis-Boxen (result-groups.component) ───────────────────────
  'groups.topics': 'Themenseiten',
  'groups.collections': 'Sammlungen',
  'groups.materials': 'Ausgewählte Inhalte',
  'groups.web': 'Webseiten-Inhalte',
  'groups.showContent': 'Inhalt von {title} im Chat anzeigen',
  'groups.webItem': '{title} (Webseite)',
  'groups.webItemUntitled': 'Webseite',
  'groups.cta.withTerm': 'Treffer zur Suche „{term}“',
  'groups.cta.all': 'Alle Treffer in der Suche',
  'groups.cta.sub': 'Alle passenden Inhalte anzeigen',
  /** Tooltip derselben Box (C1-b3). Bewusst ZWEI ganze Sätze statt eines
   *  Präfixes plus angeklebtem Zusatz: eine andere Sprache stellt den Suchbegriff
   *  womöglich voran oder braucht eine andere Fügung. */
  'groups.ctaTooltip.all': 'Alle Treffer in der Suche anzeigen',
  'groups.ctaTooltip.withTerm': 'Alle Treffer in der Suche anzeigen zu „{term}“',

  // ── Themenseiten-Schwimmlinien (swimlanes.component) ───────────────
  'swimlanes.heading': '{heading} (Auszug)',
  'swimlanes.headingFallback': 'Inhalte',
  'swimlanes.cta.title': 'Zur vollständigen Themenseite: {title}',
  'swimlanes.cta.label': 'Zur Themenseite „{title}“',
  'swimlanes.cta.sub': 'Alle Inhalte auf der Themenseite ansehen',

  // ── Inhaltstypen (C1-b3) ───────────────────────────────────────────
  /** EIN Satz Schlüssel für zwei Verbraucher, weil beide denselben Begriff
   *  benennen: `card-utils.getContentTypeLabel` (Typzeile der Kachel) und die
   *  `@@ICON:…@@`-Labels des Markdown-Renderers (Tooltip am Inline-Treffer).
   *  Quelle der Namen ist das Backend (`_icon_name_for_card`).
   *
   *  NICHT dasselbe wie `cards.topicPage`/`cards.browse`: das sind Knopf-
   *  Beschriftungen. Gleicher Wortlaut auf Deutsch, aber eine Sprache darf den
   *  Knopf anders benennen als den Typ („Open topic page" vs. „Topic page"). */
  'contentType.topicPage': 'Themenseite',
  'contentType.collection': 'Sammlung',
  'contentType.video': 'Video',
  'contentType.worksheet': 'Arbeitsblatt',
  'contentType.interactive': 'Interaktiver Inhalt',
  'contentType.audio': 'Audio',
  'contentType.quiz': 'Quiz',
  'contentType.presentation': 'Präsentation',
  'contentType.exercise': 'Übung',
  'contentType.course': 'Kurs',
  'contentType.website': 'Webseite',
  'contentType.material': 'Material',
  /** Wenn die Karte gar keinen `learning_resource_type` mitbringt. */
  'contentType.fallback': 'Inhalt',

  // ── Lade-Phasen des Streams (phase-label) ──────────────────────────
  /** Der Schlüsselrest ist der SSE-`step` des Backends. Die Zuordnung bleibt
   *  eine Erlaubnisliste im Code: ein unbekannter Schritt muss `null` ergeben,
   *  sonst stünde der Schlüssel selbst als Ladehinweis in der Bubble. */
  'phase.connected': 'Verbinde …',
  'phase.safety_classify': 'Verstehe deine Anfrage …',
  'phase.context': 'Lade Sitzungs-Kontext …',
  'phase.policy': 'Prüfe Datenschutz …',
  'phase.pattern': 'Wähle die passende Antwort …',
  'phase.wlo_search': 'Durchsuche WLO-Inhalte …',
  'phase.topic_content': 'Lade Themenseiten-Inhalte …',
  'phase.response': 'Formuliere Antwort …',
  'phase.query_meta': 'Suchergebnisse zusammengestellt',
  /** Die beiden Schritte der Agent-Schleife (A6). Sie wechseln sich ab und sind
   *  im Agent-Modus das Einzige, was überhaupt Fortschritt zeigt. Bewusst OHNE
   *  Werkzeugnamen und ohne Richtungsangabe: ein Aufruf kann lesen oder eine
   *  Änderung vorbereiten, und beides zu unterscheiden ginge nur mit einer
   *  zweiten Werkzeugliste hier — die driftete gegen den Katalog des Backends. */
  'phase.agent_iteration': 'Überlege den nächsten Schritt …',
  'phase.agent_tool': 'Arbeite mit WLO-Inhalten …',
  /** Kein SSE-Schritt: das Widget setzt ihn selbst, wenn es nach einem Abbruch
   *  die Antwort aus dem Verlauf holt (Paket 7, P2). */
  'phase.fromHistory': 'Verbindung unterbrochen — ich hole die Antwort nach …',

  // ── Link-Warnung (trusted-host + markdown-renderer) ────────────────
  /** Ein Schlüssel für beide Erzeuger: `externalLinkWarning` setzt ihn an
   *  Karten- und Themenseiten-Links, der Markdown-Renderer an Bot-Links im
   *  Fließtext. Getrennte Schlüssel hießen: derselbe Tooltip, zwei Wortlaute. */
  'link.external': 'Achtung! Externe URL.',
  /** Audit 2026-11-25: Name des sichtbaren ↗ fremder Links im Fließtext (für Vorleser). */
  'link.externalSr': 'externer Link, öffnet in neuem Tab',

  // ── Schnellantwort-Chips (C1-b4) ───────────────────────────────────
  /** Rückfall, wenn das Backend im `__guide__|…`-Marker kein Label mitschickt.
   *  Bewusst NICHT mit `widget.nav.confirm` zusammengelegt, obwohl der Wortlaut
   *  gleich ist: dort beantwortet der Knopf eine gestellte Frage („Soll ich
   *  dich zu … bringen?"), hier steht der Chip für sich. Eine andere Sprache
   *  darf die Antwort kürzer fassen als den freistehenden Aufruf. */
  'chips.guideFallback': 'Bring mich hin',
  /** Tooltip des Guide-Chips: er navigiert im selben Tab, nicht in einem neuen. */
  'chips.guideTitle': 'Im aktuellen Tab zur Seite navigieren',
  /** FS-2 (Plan 2026-11-20): Beschreibung und Ansage eines Chips, der gedrückt wurde, während der
   *  Kontext-Gruß lud — er geht ab, wenn der Gruß gelungen ist. */
  'chips.vorgemerkt': 'Vorgemerkt – wird gesendet, sobald der Chat bereit ist. Erneut wählen hebt es auf.',
  /** F0-Review: Ansagen (Live-Region), wenn der vorgemerkte Chip abgeht bzw. verfällt. */
  'chips.gesendet': 'Vorgemerkte Antwort gesendet',
  'chips.verworfen': 'Vormerkung aufgehoben',
  /** Beschreibung der Chips, solange eine Antwort aussteht (auch beim Seiten-Ping) und
   *  einen Augenblick nach einer ungefragten Antwort (Schonfrist). */
  'chips.gesperrt': 'Erst wieder wählbar, wenn die Antwort da ist',

  // ── Fehler-Bubbles des Bots (C1-b4) ────────────────────────────────
  /** `{title}` ist der Sammlungs-/Material-Titel aus der Karte, also
   *  Backend-Inhalt — er wandert unübersetzt durch den Platzhalter. Die
   *  geraden Anführungszeichen sind aus dem Original übernommen; eine andere
   *  Sprache darf hier ihre eigenen setzen. */
  'error.browseCollection': 'Ich konnte die Inhalte von "{title}" leider nicht laden. Versuch es nochmal!',
  'error.contentText': 'Den Inhalt von "{title}" konnte ich leider nicht laden. Versuch es nochmal!',
  'error.learningPath': 'Den Lernpfad für "{title}" konnte ich leider nicht erstellen. Versuch es nochmal!',
  'error.draftFromCollection': 'Die Gliederung von "{title}" konnte ich leider nicht als Entwurf öffnen. Versuch es nochmal!',
  'error.auftragAbholen': 'Das Ergebnis des Auftrags konnte ich gerade nicht abholen. Tippe gleich noch einmal auf „Stand prüfen“.',
  'error.auftragAbbrechen': 'Den Auftrag konnte ich gerade nicht abbrechen. Versuch es gleich noch einmal.',
  'error.auftragFreigabe': 'Deine Entscheidung kam gerade nicht an. Versuch es gleich noch einmal.',
  'error.auftragFreigabeUnklar': 'Ich weiß gerade nicht, ob deine Entscheidung angekommen ist. Wähle in der '
    + 'Vorschau noch einmal: War sie schon da, sage ich es dir, und nichts startet doppelt.',
  'error.antwortAnzeige': 'Die Antwort ist da, lässt sich aber nicht anzeigen. Lade die Seite neu.',
  'error.transcription': 'Spracheingabe konnte nicht verarbeitet werden. Bitte tippe deine Nachricht.',
  /** Paket 19 (N-38): Mikrofon verweigert oder nicht vorhanden — vorher endete
   *  das stumm. Ein Satz für beide Fälle: die Abhilfe ist dieselbe. */
  'error.micDenied': 'Ich komme nicht an dein Mikrofon. Erlaube den Zugriff in deinem Browser '
    + 'oder tippe deine Frage einfach ein.',
  'error.generic': 'Entschuldigung, es ist ein Fehler aufgetreten. Bitte versuche es erneut.',
  /** Paket 18C/D: der Strom meldete eine Fehlernummer — im Studio führt sie zum Zug.
   *  Satzende wie in der gespeicherten Blase des Backends (`error.internal`). */
  'error.genericNumber': 'Entschuldigung, es ist ein Fehler aufgetreten. Bitte versuche es erneut. (Fehlernummer: {nummer})',
  /** Paket 18C/D: ohne Freigabe kein Debug-Block — das Debug-Panel sagt, wo er steht. */
  'debug.laedt': 'Diagnose-Ansicht wird geladen …',
  'debug.ladeFehler': 'Die Diagnose-Ansicht ließ sich nicht laden. Aus- und wieder einschalten versucht es erneut.',
  'debug.onlyInStudio': 'Die volle Diagnose dieser Antwort (Persona, Signale, Spur, Kosten) steht im Studio unter „Sessions“.',
  'debug.ui.pattern': 'Muster',
  'debug.ui.intent': 'Absicht',
  'debug.ui.state': 'Zustand',
  'debug.ui.tools': 'Werkzeuge',
  /** Paket 18F: zu viele Anfragen (429) — mit Wartezeit, wenn der Server sie nennt. Nicht
   *  „aus deinem Netz“ (Review 2026-10-30): hinter einem Proxy ohne
   *  TRUST_FORWARDED_FOR teilen sich alle Personen eine Adresse. */
  'error.rateLimited': 'Gerade kommen sehr viele Anfragen auf einmal an. Warte bitte '
    + 'einen Moment und schick deine Nachricht dann noch einmal.',
  'error.rateLimitedWait': 'Gerade kommen sehr viele Anfragen auf einmal an. Schick '
    + 'deine Nachricht bitte in {sekunden} s noch einmal.',
  /** Paket 7 (P1): noch läuft ein Zug derselben Sitzung (auch auf einer
   *  anderen Server-Kopie). Die Frage wurde NICHT beantwortet. */
  'error.busy': 'Einen Moment — ich beantworte noch deine vorige Nachricht. '
    + 'Schick diese bitte gleich noch einmal.',
  // Paket AS-8b: Probe der Studio-Vorschau ohne gültige Studio-Anmeldung (403)
  'error.probeOhneRecht': 'Die Probe braucht eine gültige Studio-Anmeldung. Bitte im Studio '
    + 'neu anmelden und die Vorschau neu starten.',
  /** B10: der Stream wird 100 s lang nicht fertig. */
  'error.stale': 'Das dauert gerade ungewöhnlich lange — bitte stell deine Frage '
    + 'gleich noch einmal. Falls meine Antwort doch noch fertig '
    + 'geworden ist, findest du sie beim nächsten Öffnen im Verlauf.',

  // ── Begrüßung: NUR der Rückfall (C1-b4) ────────────────────────────
  /** Diese sechs greifen erst, wenn Host bzw. Studio-Config nichts liefern
   *  (`greeting`/`startReplies`). Der Regelfall ist redaktioneller Inhalt aus
   *  `welcome-config.yaml` und bleibt deutsch — die Zweisprachigkeit der
   *  Config ist bewusst vertagt (siehe Entwurf, „Was C1 NICHT umfasst"). */
  'greeting.default': 'Hey, schön dass du da bist! Ich bin Boerdi, die schlaue Eule von '
    + 'WissenLebtOnline.\nIch kann dir zeigen, wie du deine Wissens- oder '
    + 'Lerninhalte ins KI-Zeitalter bringst? Oder ich kann dir helfen '
    + 'vorhandene Inhalte in unserer Datenbasis zu finden.',
  'greeting.reset': 'Hallo! Wie kann ich dir helfen?',
  /** Benannt nach ihrer Bedeutung, nicht nach ihrer Position: eine Sprache
   *  darf die Reihenfolge nicht verschieben, aber ein Umbau der Liste soll
   *  nicht stumm die falschen Texte verschieben. */
  'greeting.reply.aiAge': 'Wie bringe ich meine Inhalte ins KI-Zeitalter?',
  'greeting.reply.search': 'Ich suche Inhalte zu einem Thema.',
  'greeting.reply.tour': 'Führe mich systematisch durch die Webseite.',
  'greeting.reply.about': 'Was ist WissenLebtOnline?',

  // ── Druckfenster (print-utils) ─────────────────────────────────────
  /** Das Druckfenster ist ein zweites Dokument ohne Angular; es baut sein HTML
   *  als String. Deshalb liegen hier auch die beiden Formatwerte: `t` ist der
   *  einzige Kanal, über den die Sprache dort ankommt — ein zweiter (eine
   *  Locale als Extra-Parameter) wäre ein Weg mehr für dieselbe Sache. */
  'print.button': '🖨 Drucken / Als PDF speichern',
  'print.docTitle': '{title} – BadBoerdi',
  'print.learningPath': 'Lernpfad',
  'print.usedContents': 'Verwendete Inhalte ({count})',
  'print.meta': 'BadBoerdi · {date}',
  'print.footer': 'Erstellt mit BadBoerdi · WirLernenOnline.de · {date}',
  'print.popupBlockedMaterial': 'Bitte erlaube Pop-ups für diese Seite, um das Material zu drucken.',
  'print.popupBlockedLearningPath': 'Bitte erlaube Pop-ups für diese Seite, um den Lernpfad zu drucken.',

  // ── WLO-Anmeldung (C5-c2) ──────────────────────────────────────────
  /** Beschriftung des Anmelde-Chips. Sie steht HIER und nicht im Marker, den
   *  das Backend schickt: der Klick löst eine Handlung im Browser aus und
   *  sendet nichts — die Beschriftung ist damit Beiwerk dieser Oberfläche und
   *  folgt dem Sprachumschalter (Begründung in `chips/auth-qr.ts`). */
  'auth.signIn': 'Mit WLO-Konto anmelden',
  /** Die sechs Ausgänge des Vorgangs. Jeder bekommt einen eigenen Satz, weil
   *  sie verschiedene Antworten verlangen: „abgelehnt" ist eine Entscheidung,
   *  „blockiert" ein Hinweis mit Handlungsanweisung, „nicht angeboten" eine
   *  Eigenschaft dieser Installation. Ein gemeinsames „hat nicht geklappt"
   *  wäre für fünf der sechs Fälle schlicht unwahr. */
  'auth.done': 'Du bist mit deinem WLO-Konto angemeldet. Ab jetzt arbeite ich in deinem Namen.',
  'auth.denied': 'Alles klar, ohne Anmeldung. Ich kann weiter suchen und zeigen — in WLO ändern kann ich nichts.',
  'auth.popupBlocked': 'Der Browser hat das Anmeldefenster blockiert. Bitte erlaube Pop-ups für diese Seite und tippe den Chip noch einmal an.',
  'auth.unavailable': 'Diese Installation bietet die WLO-Anmeldung nicht an. Suchen und Zeigen geht trotzdem.',
  'auth.timeout': 'Von der Anmeldung ist nichts zurückgekommen. Du kannst es jederzeit noch einmal versuchen.',
  /** Paket 19 (N-37): das Anmeldefenster wurde geschlossen — vorher wartete das
   *  Widget fünf Minuten ohne Hinweis. */
  'auth.cancelled': 'Anmeldung abgebrochen — das Anmeldefenster wurde geschlossen. Du kannst es jederzeit noch einmal versuchen.',
  'auth.failed': 'Die Anmeldung hat nicht geklappt. Bitte versuch es noch einmal.',
  // Plan 2026-11-20 (E-D1): EIN Konto-Knopf. Abgemeldet sagt sein Name Handlung und Zustand;
  // angemeldet öffnet er ein Menü — sein Name sagt, wer angemeldet ist (Plan 2026-11-15: wer
  // handelt), der Kopf des Menüs ebenso, der Eintrag „Abmelden“ beendet nur die Anmeldung.
  'auth.konto.aus': 'Anmelden – nicht angemeldet',
  'auth.konto.an': 'Konto – angemeldet als {name}',
  'auth.konto.anOhneName': 'Konto – angemeldet',
  'auth.konto.abmelden': 'Abmelden',
  'auth.signedInAs': 'Angemeldet als {name}',
  'auth.signedIn': 'Angemeldet',
  'auth.signedOutSession': 'Abgemeldet. Ich suche wieder anonym. In WLO selbst bleibst du angemeldet.',
  'auth.sessionNone': 'In WLO ist auf dieser Seite gerade niemand angemeldet. Melde dich dort an und tippe danach noch einmal auf „Anmelden“.',
  'auth.sessionFailed': 'Deine WLO-Sitzung ließ sich gerade nicht übernehmen. Versuch es gleich noch einmal.',
  /** Bestätigung nach dem Abmelden — seit Plan 2026-11-07 (R2) widerruft das Backend den
   *  Zugang am MCP-Server. „beendet" nur, wenn der Server es bestätigt hat; sonst sagt
   *  `auth.signedOutLocal` genau, was feststeht. */
  'auth.signedOut': 'Abgemeldet. Ich suche wieder anonym — der Zugang ist beendet.',
  'auth.signedOutLocal': 'Abgemeldet. Ich suche wieder anonym — der Zugang ist aus diesem Tab entfernt. Ob er auch bei WLO beendet ist, ließ sich gerade nicht klären.',
  /** Plan 2026-11-07 (R1): eine Passwort-Anmeldung im Widget gilt 12 Stunden. */
  'auth.expiresSoon': 'Deine WLO-Anmeldung läuft in wenigen Minuten ab. Melde dich gern neu an, damit ich weiter für dich in WLO ändern kann.',
  /** Der Server wies den Zugang ab (Paket 10, A-3) — der Zug lief ohne ihn weiter. */
  'auth.expired': 'Deine WLO-Anmeldung gilt nicht mehr, vermutlich ist sie abgelaufen. Ich habe ohne sie weitergemacht — zum Ändern in WLO melde dich bitte neu an.',

  // ── Vorbereitete Änderung im Repositorium (E4) ─────────────────────
  /** Die fünf Ausgänge des Ausführers (`session/prepared-write.ts`). Vier davon
   *  sagen dasselbe Wichtigste — es wurde nichts geändert — und haben trotzdem
   *  je einen eigenen Satz: sie verlangen verschiedene nächste Schritte.
   *  `prepared.done` erscheint nur, wenn das Werkzeug drüben keinen eigenen
   *  Satz mitgegeben hat; sonst steht dort dessen genauere Fassung. */
  'prepared.done': 'Erledigt — die Änderung ist im Repositorium gespeichert.',
  'prepared.blocked': 'Diese Änderung darf ich von hier aus nicht ausführen. Es wurde nichts geändert.',
  'prepared.signedOut': 'Im Repositorium bist du gerade nicht angemeldet — deshalb habe ich '
    + 'nichts geändert. Melde dich in diesem Tab an und sag mir noch einmal Bescheid.',
  'prepared.unreachable': 'Ich konnte beim Repositorium nicht klären, wer du bist. '
    + 'Es wurde nichts geändert.',
  'prepared.failed': 'Das Repositorium hat die Änderung abgelehnt. Es wurde nichts geändert.',

  // ── Formatwerte, keine Texte ───────────────────────────────────────
  /** `lang`-Auszeichnung des Druckdokuments (WCAG 3.1.1). */
  'format.htmlLang': 'de',
  /** BCP-47-Tag für `toLocaleDateString` im Druckfenster. Ein Test prüft, dass
   *  jeder Katalogwert hier für `Intl` brauchbar ist. */
  'format.dateLocale': 'de-DE',
};
