/**
 * Die Agent-Steuerzentrale (ST-8): die Panels, die ST-8 auf der Seite „Agent &
 * Maschine" neben Umschalter, Master-Skill und Tester stellt.
 *
 * Die Abschnittstexte (`curated.agent.*`) stehen hier und nicht in `curated.ts`:
 * jene Datei liegt schon über der Größen-Richtlinie (Aufräumpunkt im Plan).
 */
import type { CataloguePart } from './catalogue-part';

export const AGENT_CENTER: CataloguePart = {
  de: {
    'curated.agent.tools.label': 'Werkzeuge und Sperren',
    'curated.agent.tools.hint':
      'Welche Werkzeuge der Agent in einem Chat-Zug bekommt und was ihm eines davon nehmen '
      + 'kann. Die Spalte „Anbieten“ schaltet Werkzeuge der MCP-Server ein und aus.',

    'agentTools.loading': 'Werkzeugliste wird geladen …',
    'agentTools.summary.one':
      'Ein gewöhnlicher Chat-Zug im Agent-Modus bekommt {offered} von {count} Werkzeug.',
    'agentTools.summary.other':
      'Ein gewöhnlicher Chat-Zug im Agent-Modus bekommt {offered} von {count} Werkzeugen.',
    'agentTools.caption':
      'Werkzeuge der Agent-Schleife nach Art: ob ein gewöhnlicher Zug sie bekommt und wann sie '
      + 'fehlen. „Anbieten“ schreibt die Server-Liste; jede andere Sperre wird dort gepflegt, '
      + 'wo sie steht.',
    'agentTools.col.tool': 'Werkzeug',
    'agentTools.col.herkunft': 'Herkunft',
    'agentTools.col.anbieten': 'Anbieten',
    'agentTools.herkunft.eingebaut': 'Eingebaut',
    'agentTools.herkunft.wlo': 'WLO-MCP',
    'agentTools.herkunft.fremd': 'Fremd-MCP',
    'agentTools.schalter': '{name} dem Modell anbieten',
    'agentTools.schalter.fest': 'fest',
    'agentTools.schalter.laedt': 'wird geladen …',
    'agentTools.schalter.unbekannt': 'unbekannt',
    'agentTools.col.offered': 'Im Zug',
    'agentTools.col.locks': 'Wann es fehlt',
    'agentTools.offered.yes': 'ja',
    'agentTools.offered.no': 'nein',
    'agentTools.noLocks': 'immer dabei',
    'agentTools.diversion':
      'Erkennt die Sicherheitsprüfung eine Krise, eine Drohung oder eine harte Sperre der '
      + 'Moderation, antwortet statt der Schleife das Schutzmuster — in diesem Zug gibt es dann '
      + 'kein Werkzeug. Die Sperren unten gelten für Züge, in denen die Schleife antwortet.',
    'agentTools.group.read': 'Lesend',
    'agentTools.group.read.hint': 'Repository und Web',
    'agentTools.group.curation': 'Kuratierend',
    'agentTools.group.curation.hint': 'schreiben im Repository, brauchen einen hinterlegten Zugang',
    'agentTools.group.external': 'Extern',
    'agentTools.group.external.hint':
      'lesende Werkzeuge weiterer MCP-Server, übernommen unter Wissen → MCP-Server',
    'agentTools.group.virtual': 'Virtuell',
    'agentTools.group.virtual.hint':
      'beantwortet der Chatbot selbst; Wissenssuche, Dokument, Box und Ergebnis hier abschaltbar',
    'agentTools.pageLink': 'Seite {page}',
    'agentTools.signal.pii': 'persönliche Daten in der Nachricht',
    'agentTools.lock.hidden':
      'Abgeschaltet (search_skill von Haus aus) — hier in der Spalte „Anbieten“ einschaltbar.',
    'agentTools.lock.needsAccess':
      'Nur mit persönlicher WLO-Anmeldung — oder mit dem Gastkonto, wenn es unter '
      + '„Betrieb“ schreiben darf.',
    'agentTools.lock.toolMode': 'Fehlt in Einbettungen mit tool-mode {modes}.',
    'agentTools.lock.safetyFixed':
      'Fällt weg, wenn das Regex-Gate {signals} erkennt (fest im Code).',
    'agentTools.lock.policy.one': 'Fällt weg, wenn die Policy-Regel {rules} greift.',
    'agentTools.lock.policy.other': 'Fällt weg, wenn eine der Policy-Regeln {rules} greift.',
    'agentTools.lock.knowledgeAreas': 'Nur mit mindestens einem Wissensbereich für den Agenten.',
    'agentTools.lock.materialTemplatesOff': 'Im Studio abgeschaltet (Materialformate → Materialtypen → Gemeinsam für alle Materialtypen).',
    'agentTools.lock.hostSchema': 'Nur wenn die Einbettung ein Ergebnis-Schema erklärt.',
    'agentTools.lock.sessionDocument': 'Nur wenn die Person im Chat ein Dokument hat lesen lassen.',
    // U1-d2: UI-Module als Werkzeuge (`environment.ui_module`).
    'agentTools.lock.widgetModule':
      'Nur wenn das Widget das Modul meldet — ältere Widgets, Gastanwendungen mit eigenem Client '
      + 'und der Studio-Probelauf bekommen es nicht.',
    // Review U1-e, Befund 8: UI-Module mit Datenquelle.
    'agentTools.lock.dataSource':
      'Nur wenn sein Werkzeug {tool} angeboten wird — fehlt es (Schalter, Sperre, tool-mode), '
      + 'fehlt das Modul mit.',
    // U1-f: Schalter der Seite „UI-Module“.
    'agentTools.lock.studioOff': 'Auf der Seite „UI-Module“ abgeschaltet.',
    'agentTools.lock.switchedOff': 'Hier abgeschaltet.',
    'agentTools.col.genutzt': 'Genutzt (30 Tage)',
    'agentTools.nie': 'nie',
    // Plan 2026-12-11 (W1/W2)
    'agentTools.warn.ui_inhaltsrahmen':
      'Ohne die Box kommen Arbeitsergebnisse (Verlaufsplan, Arbeitsblatt usw.) als Text in die '
      + 'Antwort, ohne Drucken und Download. Abläufe, die die Box als Schritt zeigen, bleiben '
      + 'davon unberührt. Trotzdem abschalten?',
    'agentTools.warn.liefere_ergebnis':
      'Ohne die Ergebnislieferung bekommt eine Gastanwendung, die ein Ergebnisschema mitschickt, '
      + 'kein maschinenlesbares Ergebnis mehr (result bleibt leer); der Chat antwortet weiter als '
      + 'Text. Trotzdem abschalten?',
    'agentTools.engineSaved': 'Gespeichert — gilt ab dem nächsten Zug.',
    'agentTools.engineConflict':
      'Die Einstellung wurde inzwischen anderswo geändert. Die Liste ist neu geladen — bitte noch '
      + 'einmal schalten.',
    'agentTools.details': 'Was das Modell sieht',
    'agentTools.details.description': 'Beschreibung',
    'agentTools.details.parameters': 'Eingabeschema (Parameter)',
    'agentTools.details.noParameters': 'Keine Parameter.',
    'agentTools.lock.serverLacks':
      'Der bereitgestellte MCP-Server führt dieses Werkzeug nicht. Es wird angeboten, sobald er '
      + 'es kann.',
    'agentTools.lock.workflowOnly':
      'Die KI bekommt dieses Werkzeug nie. Nur ein Ablauf-Schritt mit Freigabe ruft es — für '
      + 'Dateien, die der Ablauf selbst abgelegt hat.',
    // Plan 2026-12-17, Teil B: unbekannte Werkzeuge des Hauptservers
    'agentTools.group.server_extra': 'Weitere des Hauptservers',
    'agentTools.group.server_extra.hint':
      'Werkzeuge, die der Hauptserver führt und der Katalog des Chatbots nicht kennt — ohne '
      + 'Karten; lesende ab Werk an, schreibende ab Werk aus und nur mit Bestätigung der Person',
    'agentTools.lock.offByDefault':
      'Schreibt — ab Werk abgeschaltet. Eingeschaltet nur mit persönlicher Anmeldung und nur '
      + 'nach Vorschau und Bestätigungs-Knopf der Person.',
    'agentTools.lock.overBudget':
      'Über der Obergrenze von {limit} weiteren Werkzeugen (bzw. rund 3 000 Tokens) — nicht '
      + 'angeboten. Schalten Sie ein anderes ab, um Platz zu machen.',
    'agentTools.lock.discarded': 'Vom Chatbot verworfen ({reason}) — nicht angeboten.',
    'agentTools.writes': 'Schreibt im Repository',
    'agentTools.writes.destructive': 'Schreibt im Repository — vom Server als zerstörend gekennzeichnet',
    'agentTools.writes.twoStep': 'Vorschau und Bestätigung beim Server',
    'agentTools.writes.ownStep': 'Vorschau und Bestätigung durch den Chatbot',
    'agentTools.warn.schreibendEin':
      'Dieses Werkzeug kennt der Katalog des Chatbots nicht, und es schreibt im Repository. Die '
      + 'KI legt jede Änderung als Vorschau vor; ausgeführt wird erst nach dem Bestätigungs-Knopf '
      + 'der angemeldeten Person. Einschalten?',
    // Plan 2026-12-09: Werkzeugverwaltung — Abläufe, fehlende Parameter, Filter, Server-Kasten
    'agentTools.lock.serverLacksTools':
      'Der angebundene MCP-Server führt Werkzeuge nicht, die dieser Ablauf braucht: {tools}. Der '
      + 'Ablauf wird weder vorgeschlagen noch gestartet.',
    'agentTools.lock.serverParams.one':
      'Der Server kennt den Parameter {params} nicht — er wird dem Modell nicht angeboten.',
    'agentTools.lock.serverParams.other':
      'Der Server kennt die Parameter {params} nicht — sie werden dem Modell nicht angeboten.',
    'agentTools.lock.noAgentTrigger':
      'Ohne Auslöser „KI schlägt vor“ bietet die KI diesen Ablauf nicht an.',
    'agentTools.lock.needsSignIn': 'Nur mit persönlicher WLO-Anmeldung.',
    'agentTools.lock.documentReadingOff':
      'Braucht „Nur hier im Chat lesen“ — auf der Seite „UI-Module“ (Hochladen) ausgeschaltet.',
    'agentTools.lock.unknownPrecondition':
      'Eine Voraussetzung des Ablaufs kennt diese Version nicht — er startet nicht.',
    'agentTools.group.workflow': 'Abläufe',
    'agentTools.group.workflow.hint':
      'aktive Abläufe, die die KI vorschlagen kann — ein- und ausschalten auf der Seite „Abläufe“',
    'agentTools.herkunft.ablauf': 'Ablauf',
    'agentTools.filter.label': 'Werkzeuge filtern',
    'agentTools.filter.text': 'Suche',
    'agentTools.filter.textHint': 'Name oder Beschreibung',
    'agentTools.filter.herkunft': 'Herkunft',
    'agentTools.filter.alle': 'alle',
    'agentTools.filter.nurFehlend': 'nur, was ein Zug nicht bekommt',
    'agentTools.filter.shown': '{shown} von {count} Werkzeugen gezeigt.',
    'agentTools.filter.server': 'Nur Werkzeuge des Servers {server}.',
    'agentTools.filter.serverAlle': 'Alle Server zeigen',
    'agentTools.serverLink.text':
      'Adresse, Server-Linie und Stand der Werkzeugliste des Hauptservers pflegen Sie unter',
    'agentTools.serverLink.link': 'Wissen → MCP-Server',
    'mcpStatus.loading': 'Stand wird geladen …',
    'mcpStatus.title': 'Angebundener MCP-Server',
    'mcpStatus.url': 'Adresse',
    'mcpStatus.software': 'Meldet sich als',
    'mcpStatus.softwareUnknown': 'noch keine Auskunft',
    'mcpStatus.line': 'Server-Linie',
    'mcpStatus.line.wlo-1.8': 'WLO-MCP 1.8 (Werkzeugnamen wie im Katalog)',
    'mcpStatus.line.core': 'edu-sharing-mcp (eigene Werkzeugnamen, der Chatbot übersetzt)',
    'mcpStatus.contract.auto': 'automatisch erkannt',
    'mcpStatus.contract.fixed': 'fest eingestellt ({value})',
    'mcpStatus.tools': 'Werkzeugliste',
    'mcpStatus.toolsKnown': '{count} Werkzeuge, übernommen {time}',
    'mcpStatus.toolsUnknown':
      'Der Server hat seine Werkzeugliste noch nicht genannt. Bis dahin bietet der Chatbot den '
      + 'Katalog an — ohne die Kuratier-Werkzeuge, die erst neuere Server führen.',
    'mcpStatus.missing.one': '{count} Werkzeug des Katalogs führt dieser Server nicht',
    'mcpStatus.missing.other': '{count} Werkzeuge des Katalogs führt dieser Server nicht',
    'mcpStatus.missingNone': 'Der Server führt alle Werkzeuge des Katalogs.',
    'mcpStatus.refresh': 'Liste neu abrufen',
    'mcpStatus.refreshing': 'wird abgerufen …',
    'mcpStatus.refreshFailed':
      'Der Server hat nicht brauchbar geantwortet. Die bisherige Liste gilt weiter.',
    'mcpStatus.refreshSame': 'Neu abgerufen — keine Änderung.',
    'mcpStatus.refreshAdded': 'Neu: {names}',
    'mcpStatus.refreshRemoved': 'Weggefallen: {names}',
    'mcpStatus.refreshChanged': '{name}: Parameter {params}',
    'mcpStatus.paramsAdded': 'neu {names}',
    'mcpStatus.paramsRemoved': 'weg {names}',
    'mcpStatus.help.title': 'Den MCP-Server austauschen — so geht es',
    'mcpStatus.help.1':
      'Adresse und Server-Linie stehen im Eintrag des Hauptservers unter „Wissen → MCP-Server“. '
      + 'Leer gilt die Vorgabe aus MCP_SERVER_URL. Nach dem Speichern wirkt die neue Adresse ohne '
      + 'Neustart.',
    'mcpStatus.help.2':
      'Der Chatbot erkennt am Handschlag, welche Art von Server antwortet, und übersetzt die '
      + 'Werkzeugnamen. Nur wenn das nicht greift (etwa hinter einem vorgeschalteten Dienst), die '
      + 'Server-Linie fest einstellen: wlo-1.8 oder core.',
    'mcpStatus.help.3':
      'Danach hier „Liste neu abrufen“. Die Seite „Werkzeuge“ zeigt, was der Server nicht führt: diese '
      + 'Werkzeuge, ihre fehlenden Parameter und die Abläufe, die sie brauchen, bietet der Chatbot '
      + 'nicht an. Filter „nur, was ein Zug nicht bekommt“ zeigt sie gesammelt. Der Knopf gleicht '
      + 'den Backend-Prozess ab, der ihn beantwortet; laufen mehrere, holen die übrigen die Liste '
      + 'innerhalb weniger Minuten von selbst.',
    'mcpStatus.help.4':
      'Die Anmeldung mit dem eigenen WLO-Konto richtet der Betrieb des MCP-Servers ein (dort '
      + 'AUTH_PRIVATE_KEY, für OAuth PUBLIC_BASE_URL). Ohne sie liest der Chatbot nur öffentlich.',
    'mcpStatus.help.5':
      'Die Schalter auf der Seite „Werkzeuge“ gelten je Werkzeug und bleiben beim Austausch erhalten.',

    'curated.agent.skills.label': 'Skill-Verzeichnis',
    'curated.agent.skills.hint':
      'Welche Skills eine Sammlung für den Agenten freigibt — aus ihrem Registry-Dokument im '
      + 'Repository.',
    'agentSkills.field': 'Sammlungs-ID',
    'agentSkills.fieldHint':
      'Die Kennung (nodeId) einer Sammlung — in der Adresse ihrer Seite im Repository '
      + 'hinter „id=“.',
    'agentSkills.lookup': 'Skills anzeigen',
    'agentSkills.loading': 'Wird geholt …',
    'agentSkills.error.empty': 'Bitte eine Sammlungs-ID eingeben.',
    'agentSkills.error.format':
      'Nur die Kennung: Buchstaben, Ziffern und Bindestriche, höchstens 64 Zeichen — ohne '
      + 'Adresse drumherum.',
    'agentSkills.loaded': 'Verzeichnis geladen.',
    'agentSkills.document': 'Registry-Dokument:',
    'agentSkills.newTab': '(öffnet einen neuen Tab)',
    'agentSkills.count.one': '{count} freigegebener Skill',
    'agentSkills.count.other': '{count} freigegebene Skills',
    'agentSkills.truncated':
      'Die Liste ist womöglich unvollständig: der Server hat die Suche oder die Liste gekappt.',
    'agentSkills.context': 'Kontext: {context}',
    'agentSkills.keywords': 'Stichworte: {keywords}',
    'agentSkills.unresolved': 'Im Dokument genannt, aber nicht gefunden',
    'agentSkills.unresolvedNoNode': '{title} — ohne Kennung im Dokument',
    'agentSkills.reason.no_registry':
      'Diese Sammlung führt kein Registry-Dokument — sie gibt keine Skills frei.',
    'agentSkills.reason.collection_not_found': 'Eine Sammlung mit dieser Kennung gibt es nicht.',
    'agentSkills.reason.unreadable': 'Das Registry-Dokument ließ sich nicht lesen.',
    'agentSkills.reason.unknown': 'Kein Verzeichnis ({reason}).',
    'agentSkills.mode': 'Suchen nach',
    'agentSkills.mode.collection': 'Sammlungs-ID',
    'agentSkills.mode.term': 'Suchbegriff',
    'agentSkills.termField': 'Suchbegriff',
    'agentSkills.termHint': 'Findet Skills im Bestand des MCP-Servers, unabhängig von einer Sammlung.',
    'agentSkills.search': 'Skills suchen',
    'agentSkills.searching': 'Wird gesucht …',
    'agentSkills.error.termEmpty': 'Bitte einen Suchbegriff eingeben.',
    'agentSkills.error.termLong': 'Höchstens {max} Zeichen.',
    'agentSkills.searchOff':
      'Die Suche per Suchbegriff ist auf dem MCP-Server nicht aktiv — weiter geht es über die '
      + 'Kennung einer Sammlung.',
    'agentSkills.found.one': '{count} Skill gefunden',
    'agentSkills.found.other': '{count} Skills gefunden',
    'agentSkills.noHits': 'Keine Skills zu „{query}“ gefunden.',
    'agentSkills.searchTruncated':
      'Es können mehr als {count} Skills passen; ein genauerer Suchbegriff grenzt die Liste ein.',
    'agentSkills.edit': 'Bearbeiten',
    'agentSkills.editOf': ': {title} im Editor',
  },
  en: {
    'curated.agent.tools.label': 'Tools and locks',
    'curated.agent.tools.hint':
      'Which tools the agent gets in a chat turn and what can take one of them away. '
      + 'The “Offer” column switches tools of the MCP servers on and off.',

    'agentTools.loading': 'Loading the tool list …',
    'agentTools.summary.one': 'A plain chat turn in agent mode gets {offered} of {count} tool.',
    'agentTools.summary.other': 'A plain chat turn in agent mode gets {offered} of {count} tools.',
    'agentTools.caption':
      'Tools of the agent loop by kind: whether a plain turn gets them and when they are '
      + 'missing. “Offer” writes the server list; every other lock is maintained where it '
      + 'lives.',
    'agentTools.col.tool': 'Tool',
    'agentTools.col.herkunft': 'Origin',
    'agentTools.col.anbieten': 'Offer',
    'agentTools.herkunft.eingebaut': 'Built-in',
    'agentTools.herkunft.wlo': 'WLO MCP',
    'agentTools.herkunft.fremd': 'External MCP',
    'agentTools.schalter': 'Offer {name} to the model',
    'agentTools.schalter.fest': 'fixed',
    'agentTools.schalter.laedt': 'loading …',
    'agentTools.schalter.unbekannt': 'unknown',
    'agentTools.col.offered': 'In the turn',
    'agentTools.col.locks': 'When it is missing',
    'agentTools.offered.yes': 'yes',
    'agentTools.offered.no': 'no',
    'agentTools.noLocks': 'always there',
    'agentTools.diversion':
      'If the safety check detects a crisis, a threat or a hard block by the moderation, the '
      + 'protective pattern answers instead of the loop — that turn has no tool at all. The locks '
      + 'below apply to turns the loop answers.',
    'agentTools.group.read': 'Reading',
    'agentTools.group.read.hint': 'repository and web',
    'agentTools.group.curation': 'Curating',
    'agentTools.group.curation.hint': 'write to the repository, need a stored access',
    'agentTools.group.external': 'External',
    'agentTools.group.external.hint': 'read-only tools of further MCP servers, adopted under Knowledge → MCP servers',
    'agentTools.group.virtual': 'Virtual',
    'agentTools.group.virtual.hint':
      'answered by the chatbot itself; knowledge search, document, box and result can be switched off here',
    'agentTools.pageLink': 'Page {page}',
    'agentTools.signal.pii': 'personal data in the message',
    'agentTools.lock.hidden':
      'Switched off (search_skill by default) — switch it on here in the “Offer” column.',
    'agentTools.lock.needsAccess':
      'Only with a personal WLO sign-in — or with the guest account, if it may write '
      + '(see “Operation”).',
    'agentTools.lock.toolMode': 'Missing in embeddings with tool-mode {modes}.',
    'agentTools.lock.safetyFixed':
      'Dropped when the regex gate detects {signals} (fixed in code).',
    'agentTools.lock.policy.one': 'Dropped when the policy rule {rules} applies.',
    'agentTools.lock.policy.other': 'Dropped when one of the policy rules {rules} applies.',
    'agentTools.lock.knowledgeAreas': 'Only with at least one knowledge area for the agent.',
    'agentTools.lock.materialTemplatesOff': 'Switched off in the Studio (Material formats → Material types → Shared by all material types).',
    'agentTools.lock.hostSchema': 'Only when the embedding declares a result schema.',
    'agentTools.lock.sessionDocument': 'Only when the person has had a document read in the chat.',
    'agentTools.lock.widgetModule':
      'Only when the widget reports the module — older widgets, host apps with their own client '
      + 'and the Studio test run do not get it.',
    'agentTools.lock.dataSource':
      'Only when its tool {tool} is offered — if that is missing (switch, block, tool-mode), the '
      + 'module is missing too.',
    'agentTools.lock.studioOff': 'Switched off on the “UI modules” page.',
    'agentTools.lock.switchedOff': 'Switched off here.',
    'agentTools.col.genutzt': 'Used (30 days)',
    'agentTools.nie': 'never',
    'agentTools.warn.ui_inhaltsrahmen':
      'Without the box, work results (lesson plan, worksheet and so on) arrive as text in the '
      + 'answer, without printing and download. Workflows that show the box as a step are not '
      + 'affected. Switch off anyway?',
    'agentTools.warn.liefere_ergebnis':
      'Without result delivery, a host application that sends a result schema no longer gets a '
      + 'machine-readable result (result stays empty); the chat still answers as text. Switch '
      + 'off anyway?',
    'agentTools.engineSaved': 'Saved — applies from the next turn.',
    'agentTools.engineConflict':
      'The setting was changed elsewhere in the meantime. The list has been reloaded — please '
      + 'switch again.',
    'agentTools.details': 'What the model sees',
    'agentTools.details.description': 'Description',
    'agentTools.details.parameters': 'Input schema (parameters)',
    'agentTools.details.noParameters': 'No parameters.',
    'agentTools.lock.serverLacks':
      'The deployed MCP server does not provide this tool. It is offered as soon as the server '
      + 'does.',
    'agentTools.lock.workflowOnly':
      'The AI never gets this tool. Only a workflow step with approval calls it — for files the '
      + 'workflow stored itself.',
    // Plan 2026-12-17, part B: unknown tools of the main server
    'agentTools.group.server_extra': 'More from the main server',
    'agentTools.group.server_extra.hint':
      'tools the main server provides and the chatbot catalogue does not know — without cards; '
      + 'reading ones on by default, writing ones off by default and only with the person\'s '
      + 'confirmation',
    'agentTools.lock.offByDefault':
      'Writes — switched off by default. Once switched on, only with a personal sign-in and only '
      + 'after a preview and the person\'s confirmation button.',
    'agentTools.lock.overBudget':
      'Above the limit of {limit} further tools (or about 3,000 tokens) — not offered. Switch '
      + 'another one off to make room.',
    'agentTools.lock.discarded': 'Discarded by the chatbot ({reason}) — not offered.',
    'agentTools.writes': 'Writes to the repository',
    'agentTools.writes.destructive': 'Writes to the repository — marked as destructive by the server',
    'agentTools.writes.twoStep': 'Preview and confirmation at the server',
    'agentTools.writes.ownStep': 'Preview and confirmation by the chatbot',
    'agentTools.warn.schreibendEin':
      'The chatbot catalogue does not know this tool, and it writes to the repository. The AI '
      + 'presents every change as a preview; it runs only after the signed-in person presses the '
      + 'confirmation button. Switch it on?',
    // Plan 2026-12-09: tool management — workflows, missing parameters, filters, server box
    'agentTools.lock.serverLacksTools':
      'The connected MCP server does not provide tools this workflow needs: {tools}. The workflow '
      + 'is neither suggested nor started.',
    'agentTools.lock.serverParams.one':
      'The server does not know the parameter {params} — it is not offered to the model.',
    'agentTools.lock.serverParams.other':
      'The server does not know the parameters {params} — they are not offered to the model.',
    'agentTools.lock.noAgentTrigger':
      'Without the trigger “AI suggests” the AI does not offer this workflow.',
    'agentTools.lock.needsSignIn': 'Only with a personal WLO sign-in.',
    'agentTools.lock.documentReadingOff':
      'Needs “Only read here in the chat” — switched off on the page “UI modules” (upload).',
    'agentTools.lock.unknownPrecondition':
      'This version does not know one of the workflow’s preconditions — it does not start.',
    'agentTools.group.workflow': 'Workflows',
    'agentTools.group.workflow.hint':
      'active workflows the AI can suggest — switched on and off on the page “Workflows”',
    'agentTools.herkunft.ablauf': 'Workflow',
    'agentTools.filter.label': 'Filter tools',
    'agentTools.filter.text': 'Search',
    'agentTools.filter.textHint': 'name or description',
    'agentTools.filter.herkunft': 'Origin',
    'agentTools.filter.alle': 'all',
    'agentTools.filter.nurFehlend': 'only what a turn does not get',
    'agentTools.filter.shown': 'Showing {shown} of {count} tools.',
    'agentTools.filter.server': 'Only tools of server {server}.',
    'agentTools.filter.serverAlle': 'Show all servers',
    'agentTools.serverLink.text':
      'Address, server line and tool list status of the primary server are maintained under',
    'agentTools.serverLink.link': 'Knowledge → MCP servers',
    'mcpStatus.loading': 'Loading status …',
    'mcpStatus.title': 'Connected MCP server',
    'mcpStatus.url': 'Address',
    'mcpStatus.software': 'Identifies as',
    'mcpStatus.softwareUnknown': 'no answer yet',
    'mcpStatus.line': 'Server line',
    'mcpStatus.line.wlo-1.8': 'WLO MCP 1.8 (tool names as in the catalogue)',
    'mcpStatus.line.core': 'edu-sharing-mcp (own tool names, the chatbot translates)',
    'mcpStatus.contract.auto': 'detected automatically',
    'mcpStatus.contract.fixed': 'set explicitly ({value})',
    'mcpStatus.tools': 'Tool list',
    'mcpStatus.toolsKnown': '{count} tools, taken over {time}',
    'mcpStatus.toolsUnknown':
      'The server has not named its tool list yet. Until then the chatbot offers the catalogue — '
      + 'without the curation tools that only newer servers provide.',
    'mcpStatus.missing.one': 'This server does not provide {count} catalogue tool',
    'mcpStatus.missing.other': 'This server does not provide {count} catalogue tools',
    'mcpStatus.missingNone': 'The server provides every catalogue tool.',
    'mcpStatus.refresh': 'Fetch list again',
    'mcpStatus.refreshing': 'fetching …',
    'mcpStatus.refreshFailed': 'The server gave no usable answer. The previous list stays in use.',
    'mcpStatus.refreshSame': 'Fetched again — no change.',
    'mcpStatus.refreshAdded': 'New: {names}',
    'mcpStatus.refreshRemoved': 'Gone: {names}',
    'mcpStatus.refreshChanged': '{name}: parameters {params}',
    'mcpStatus.paramsAdded': 'new {names}',
    'mcpStatus.paramsRemoved': 'gone {names}',
    'mcpStatus.help.title': 'Replacing the MCP server — how it works',
    'mcpStatus.help.1':
      'Address and server line live in the primary server’s entry under “Knowledge → MCP servers”. '
      + 'Left empty, the default from MCP_SERVER_URL applies. A new address takes effect after '
      + 'saving, without a restart.',
    'mcpStatus.help.2':
      'The chatbot recognises from the handshake which kind of server answers and translates the '
      + 'tool names. Only if that fails (for instance behind a gateway), fix the server line: '
      + 'wlo-1.8 or core.',
    'mcpStatus.help.3':
      'Then use “Fetch list again” here. The “Tools” page shows what the server lacks: the chatbot does '
      + 'not offer these tools, their missing parameters or the workflows that need them. The '
      + 'filter “only what a turn does not get” collects them. The button updates the backend '
      + 'process that answers it; if several run, the others fetch the list on their own within a '
      + 'few minutes.',
    'mcpStatus.help.4':
      'Sign-in with a personal WLO account is set up by whoever runs the MCP server (there '
      + 'AUTH_PRIVATE_KEY, for OAuth PUBLIC_BASE_URL). Without it the chatbot reads public content '
      + 'only.',
    'mcpStatus.help.5':
      'The switches on the “Tools” page apply per tool and survive a replacement.',

    'curated.agent.skills.label': 'Skill directory',
    'curated.agent.skills.hint':
      'Which skills a collection approves for the agent — from its registry document in the '
      + 'repository.',
    'agentSkills.field': 'Collection ID',
    'agentSkills.fieldHint':
      'The identifier (nodeId) of a collection — in the address of its page in the repository, '
      + 'after “id=”.',
    'agentSkills.lookup': 'Show skills',
    'agentSkills.loading': 'Fetching …',
    'agentSkills.error.empty': 'Please enter a collection ID.',
    'agentSkills.error.format':
      'Only the identifier: letters, digits and hyphens, at most 64 characters — without the '
      + 'address around it.',
    'agentSkills.loaded': 'Directory loaded.',
    'agentSkills.document': 'Registry document:',
    'agentSkills.newTab': '(opens a new tab)',
    'agentSkills.count.one': '{count} approved skill',
    'agentSkills.count.other': '{count} approved skills',
    'agentSkills.truncated':
      'The list may be incomplete: the server capped the search or the list.',
    'agentSkills.context': 'Context: {context}',
    'agentSkills.keywords': 'Keywords: {keywords}',
    'agentSkills.unresolved': 'Named in the document but not found',
    'agentSkills.unresolvedNoNode': '{title} — no identifier in the document',
    'agentSkills.reason.no_registry':
      'This collection has no registry document — it approves no skills.',
    'agentSkills.reason.collection_not_found': 'There is no collection with this identifier.',
    'agentSkills.reason.unreadable': 'The registry document could not be read.',
    'agentSkills.reason.unknown': 'No directory ({reason}).',
    'agentSkills.mode': 'Search by',
    'agentSkills.mode.collection': 'Collection ID',
    'agentSkills.mode.term': 'Search term',
    'agentSkills.termField': 'Search term',
    'agentSkills.termHint': 'Finds skills the MCP server knows about, independent of any collection.',
    'agentSkills.search': 'Search skills',
    'agentSkills.searching': 'Searching …',
    'agentSkills.error.termEmpty': 'Please enter a search term.',
    'agentSkills.error.termLong': 'At most {max} characters.',
    'agentSkills.searchOff':
      'Search by term is not active on the MCP server — continue with the identifier of a '
      + 'collection.',
    'agentSkills.found.one': '{count} skill found',
    'agentSkills.found.other': '{count} skills found',
    'agentSkills.noHits': 'No skills found for “{query}”.',
    'agentSkills.searchTruncated': 'More than {count} skills may match; a more specific term narrows the list.',
    'agentSkills.edit': 'Edit',
    'agentSkills.editOf': ': {title} in the editor',
  },
};
