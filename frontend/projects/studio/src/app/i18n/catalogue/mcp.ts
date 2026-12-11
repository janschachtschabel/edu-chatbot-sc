/**
 * Die MCP-Registry (C1-d3c): welche Werkzeug-Server der Bot rufen darf, und
 * das Verbinden eines Servers (Adresse → Werkzeuge auswählen → hinzufügen, 2026-12-04).
 *
 * Eigener Teil und nicht zusammen mit dem Wissen (`knowledge.ts`): beide sitzen
 * zwar auf der Seite „Wissen", sind aber verschiedene Sachen — Werkzeug-Server
 * gegen eigene Dokumente. Wer eine Beschriftung sucht, sucht in einem von
 * beiden, nicht in einer Datei mit 68 Einträgen.
 */
import type { CataloguePart } from './catalogue-part';

export const MCP: CataloguePart = {
  de: {
    'mcp.loading': 'Die Registry wird geladen …',

    // ── Ein Server-Eintrag ──────────────────────────────────────────
    'mcp.field.active': 'Aktiv',
    'mcp.field.id': 'Kennung',
    'mcp.field.name': 'Name',
    'mcp.field.url': 'Adresse',
    'mcp.field.description': 'Beschreibung',
    /** Der Name der Umgebungsvariablen reist als Platzhalterwert und steht
     *  nicht im Satz — Muster von `login.passwordEnv`. Kostet die
     *  `<code>`-Auszeichnung und hält den Satz als Ganzes übersetzbar. */
    'mcp.urlVorgabe':
      'Leer gilt die Vorgabe aus der Umgebungsvariable {env}: {vorgabe}. Eine hier eingetragene '
      + 'Adresse muss öffentlich erreichbar sein und mit https beginnen.',
    /** 10.12.: der Eintrag `wlo-mcp` ist der Hauptserver — in der Liste markiert. */
    'mcp.hauptserver.badge': 'Hauptserver',
    'mcp.hauptserver.rolle':
      'Über diesen Server sucht der Chatbot in WirLernenOnline. Weitere Server ergänzen ihn.',
    'mcp.hauptserver.linie': 'Art des MCP-Servers',
    'mcp.hauptserver.art.wlo-1.8': 'WLO-MCP (älterer Server, Version 1.8)',
    'mcp.hauptserver.art.core': 'edu-sharing-mcp (neuerer Server)',
    'mcp.hauptserver.artAutoEmpfohlen': 'Automatisch erkennen (empfohlen)',
    'mcp.hauptserver.artAuto': 'Automatisch erkennen',
    'mcp.hauptserver.artVorgabe': 'Vorgabe des Betriebs: {art}',
    'mcp.hauptserver.erkannt': '{art} – automatisch erkannt',
    'mcp.hauptserver.fest': '{art} – fest eingestellt',
    'mcp.hauptserver.ermitteln': 'wird ermittelt …',
    'mcp.hauptserver.unerkannt': 'noch nicht erkannt – der Server hat noch nicht geantwortet',
    'mcp.hauptserver.artFehler': 'gerade nicht abrufbar',
    'mcp.hauptserver.erweitert': 'Art des Servers festlegen (erweitert)',
    'mcp.hauptserver.widerspruch': 'Die Art ist fest auf „{fest}“ eingestellt, der Server meldet sich aber als „{erkannt}“. So findet der Chatbot keine Werkzeuge. Wählen Sie unter „Art des Servers festlegen (erweitert)“ die Einstellung „Automatisch erkennen“.',
    'mcp.hauptserver.linieHilfe':
      'Die beiden Server-Arten nennen dieselben Werkzeuge verschieden (etwa search_wlo_all bzw. '
      + 'search_all). Der Chatbot erkennt beim Verbinden, welche antwortet, und übersetzt. Nur '
      + 'festlegen, wenn die Erkennung nicht klappt – etwa wenn sich der Server hinter einem '
      + 'vorgeschalteten Dienst anders meldet.',
    'mcp.hauptserver.rechte':
      'Dieser Server ist der Hauptserver. Er bekommt die Anmeldung der Personen (Zugangsblock und '
      + 'übernommene Repository-Sitzung mit der IP-Adresse der Person), das Dienst-Token, den '
      + 'Client-Schlüssel und die Trace-Kennung des Chatbots; das Widget schickt die Anmeldung an '
      + 'seine Adresse, und er bekommt, was Personen suchen und ablegen. Nach einem Wechsel gehen auch bestehende '
      + 'Anmeldungen dorthin — nur einen vertrauenswürdigen Server eintragen. Die Werkzeugliste '
      + 'holt der Chatbot nach dem Speichern selbst neu.',
    'mcp.hauptserver.werkzeuge': 'Werkzeuge dieses Servers ansehen und schalten',
    'mcp.hauptserver.stand': 'Stand der Werkzeugliste und neu abrufen',
    'mcp.noTools': 'Keine Werkzeuge gemeldet — der Server war beim Laden nicht erreichbar.',
    /** Paket 7 (S5): Werkzeuge je Server an- und abschalten. */
    'mcp.tool.unknown': 'kennt der Chatbot nicht — wird nicht angeboten',
    'mcp.tool.serverMissing':
      'führt der Server derzeit nicht — eingeschaltet scheitert jeder Aufruf, bis der Server es wieder anbietet',
    // Paket 15: Server als zugeklappte Zeilen; geschaltet wird auf der Seite „Werkzeuge“.
    'mcp.neu': 'Neuer Server',
    'mcp.status.an': 'aktiv',
    'mcp.status.aus': 'ausgeschaltet',
    'mcp.werkzeugZahl.one': '{count} Werkzeug, {aus} aus',
    'mcp.werkzeugZahl.other': '{count} Werkzeuge, {aus} aus',
    'mcp.tool.aus': 'dem Modell nicht angeboten',
    'mcp.tool.schalterDort':
      'Welche Werkzeuge der Chatbot dem Modell anbietet, schalten Sie für alle Server an einer '
      + 'Stelle:',
    'mcp.tool.schalterLink': 'Seite „Werkzeuge“',
    'mcp.remove': 'Entfernen',
    /** Zugänglicher Name desselben Knopfs: mehrere Zeilen tragen denselben
     *  sichtbaren Text. Beginnt mit ihm (WCAG 2.5.3 „Label in Name"). */
    'mcp.removeFor': 'Entfernen — {name}',
    'mcp.primaryFixed':
      'Der Hauptserver lässt sich nicht entfernen, nur austauschen: oben unter „Adresse“ einen '
      + 'anderen eintragen und speichern. Leer gilt wieder die Vorgabe des Betriebs.',
    'mcp.primaryFixedLink': 'Zur Adresse',

    // ── Speichern ───────────────────────────────────────────────────
    'mcp.add': 'Server hinzufügen',
    'mcp.abbrechenNeu': 'Abbrechen',
    'mcp.abbrechenNeuFor': 'Abbrechen – neuen Server verwerfen',
    'mcp.save': 'Registry speichern',
    'mcp.incomplete':
      'Nicht speicherbar: Jeder Server braucht eine Kennung — Einträge ohne '
      + 'Kennung verwirft der Server beim Speichern.',

    /** Review n3: der Knopf der neuen Zeile speichert — „Server hinzufügen“ legt die Zeile an. */
    'mcp.commit': 'Server speichern',
    'mcp.ohne': 'Ohne Werkzeuge hinzufügen',
    'mcp.ohneFor': 'Ohne Werkzeuge hinzufügen – Server eintragen, ohne zu verbinden',
    'mcp.connect.verbindenNoetig': 'Adresse geändert – erst verbinden, dann speichern.',

    // ── Verbinden (2026-12-04): Adresse zuerst, dann Werkzeuge auswählen ──
    'mcp.connect.go': 'Verbinden',
    'mcp.connect.reload': 'Werkzeuge neu laden',
    'mcp.connect.busy': 'Verbinde …',
    /** Review m4: zugängliche Namen mit dem Server, sichtbarer Text vorn (WCAG 2.5.3). */
    'mcp.connect.goFor': 'Verbinden — {server}',
    'mcp.connect.reloadFor': 'Werkzeuge neu laden — {server}',
    'mcp.tools.alleAnFor': 'Alle an — {server}',
    'mcp.tools.alleAusFor': 'Alle aus — {server}',
    /** Review M1: Einträge aus dem alten Studio (ohne `werkzeugauswahl`). */
    'mcp.tools.altstand':
      'Werkzeugauswahl aus altem Stand – angeboten werden nur die als lesend gekennzeichneten. '
      + 'Werkzeuge neu laden und speichern, um alle anzubieten.',
    /** Review m2: was die Laufzeit verwürfe. */
    'mcp.verworfen.schemaZuGross':
      'Eingabeschema zu groß – der Chatbot bietet dieses Werkzeug nicht an.',
    'mcp.verworfen.namenskollision':
      'Name kollidiert nach dem Kürzen mit einem anderen Werkzeug – wird nicht angeboten.',
    'mcp.verworfen.nameUngueltig':
      'Name leer, mit Leerraum am Rand oder mit unsichtbaren Zeichen – wird nicht angeboten.',
    'mcp.verworfen.schemaUngueltig':
      'Eingabeschema enthält unsichtbare oder Steuerzeichen in Feldnamen oder festen Werten – '
      + 'wird nicht angeboten.',
    'mcp.verworfen.zuViele':
      'Mehr als 64 Werkzeuge oder zu viel Eingabeschema für einen Server – wird nicht angeboten.',
    'mcp.kennungKollision':
      'Die Kennungen „{a}“ und „{b}“ ergeben denselben Werkzeug-Namensraum – bitte eine ändern.',
    'mcp.connect.hint':
      'Erst die Adresse eintragen und verbinden – Name, Beschreibung und Werkzeuge kommen vom '
      + 'Server und bleiben änderbar.',
    'mcp.tools.title': 'Werkzeuge des Servers',
    'mcp.tools.hint':
      'Angehakte Werkzeuge bietet der Chatbot dem Modell an (als „Kennung__Werkzeug“). '
      + 'Ändern geht auch später auf der Seite „Werkzeuge“.',
    'mcp.tools.alleAn': 'Alle an',
    'mcp.tools.alleAus': 'Alle aus',
    'mcp.tools.lesend': 'laut Server lesend',
    'mcp.tools.nichtLesend': 'nicht als lesend gekennzeichnet',
    'mcp.tools.neu': 'neu',
    'mcp.tools.neuAngeboten': 'jetzt angeboten',
    'mcp.wloAdresse':
      'Das ist die Adresse des WLO-Servers – die Werkzeuge dieses Eintrags bietet der Chatbot '
      + 'nicht an.',
    'mcp.tools.weggefallen': 'Nicht mehr vom Server angeboten – fällt beim Speichern weg:',
    'mcp.tools.keinLesend':
      'Kein Werkzeug ist vom Server als lesend gekennzeichnet. Prüfen Sie vor dem Speichern, '
      + 'welche Sie anbieten – der Chatbot ruft sie ohne eigene Rückfrage auf.',
    'mcp.tools.keine': 'Der Server ist erreichbar, meldet aber kein Werkzeug.',
    // Zustand eines weiteren Servers (statt „beim Laden nicht erreichbar“).
    'mcp.zustand.nichtVerbunden': 'noch nicht verbunden',
    'mcp.zustand.fehler': 'nicht erreichbar ({grund})',
    'mcp.zustand.leer': 'verbunden, kein Werkzeug',
    'mcp.zustand.werkzeuge.one': '{count} Werkzeug, davon {an} angeboten',
    'mcp.zustand.werkzeuge.other': '{count} Werkzeuge, davon {an} angeboten',
    'mcp.ansage.verbunden': 'Verbunden: {zustand}.',
  },

  en: {
    'mcp.loading': 'Loading the registry …',

    'mcp.field.active': 'Active',
    'mcp.field.id': 'Identifier',
    'mcp.field.name': 'Name',
    'mcp.field.url': 'Address',
    'mcp.field.description': 'Description',
    'mcp.urlVorgabe':
      'Left empty, the default from the environment variable {env} applies: {vorgabe}. An address '
      + 'entered here must be publicly reachable and start with https.',
    'mcp.hauptserver.badge': 'Primary server',
    'mcp.hauptserver.rolle':
      'The chatbot searches WirLernenOnline through this server. Further servers add to it.',
    'mcp.hauptserver.linie': 'Kind of MCP server',
    'mcp.hauptserver.art.wlo-1.8': 'WLO-MCP (older server, version 1.8)',
    'mcp.hauptserver.art.core': 'edu-sharing-mcp (newer server)',
    'mcp.hauptserver.artAutoEmpfohlen': 'Detect automatically (recommended)',
    'mcp.hauptserver.artAuto': 'Detect automatically',
    'mcp.hauptserver.artVorgabe': 'Operator default: {art}',
    'mcp.hauptserver.erkannt': '{art} – detected automatically',
    'mcp.hauptserver.fest': '{art} – set explicitly',
    'mcp.hauptserver.ermitteln': 'being determined …',
    'mcp.hauptserver.unerkannt': 'not detected yet – the server has not answered yet',
    'mcp.hauptserver.artFehler': 'not available right now',
    'mcp.hauptserver.erweitert': 'Set the kind of server (advanced)',
    'mcp.hauptserver.widerspruch': 'The kind is set to “{fest}”, but the server reports itself as “{erkannt}”. The chatbot then finds no tools. Choose “Detect automatically” under “Set the kind of server (advanced)”.',
    'mcp.hauptserver.linieHilfe':
      'The two kinds of server name the same tools differently (for instance search_wlo_all and '
      + 'search_all). The chatbot detects on connecting which one answers and translates. Only set '
      + 'it if detection fails – for instance when the server reports differently behind a '
      + 'gateway.',
    'mcp.hauptserver.rechte':
      'This is the primary server. It receives the personal sign-in of users (access block and '
      + 'adopted repository session with the person’s IP address), the chatbot’s service token, '
      + 'client key and trace ID; the widget sends sign-ins to its address, and it receives what '
      + 'people search for and store. After a change, existing sign-ins go there too — only '
      + 'enter a server you trust. The chatbot fetches the tool list again by itself after saving.',
    'mcp.hauptserver.werkzeuge': 'View and switch this server’s tools',
    'mcp.hauptserver.stand': 'Tool list status and fetch again',
    'mcp.noTools': 'No tools reported — the server was unreachable while loading.',
    'mcp.tool.unknown': 'not known to the chatbot — not offered',
    'mcp.tool.serverMissing':
      'not provided by the server right now — every call fails until the server offers it again',
    'mcp.neu': 'New server',
    'mcp.status.an': 'active',
    'mcp.status.aus': 'switched off',
    'mcp.werkzeugZahl.one': '{count} tool, {aus} off',
    'mcp.werkzeugZahl.other': '{count} tools, {aus} off',
    'mcp.tool.aus': 'not offered to the model',
    'mcp.tool.schalterDort':
      'Which tools the chatbot offers to the model is switched for all servers in one place:',
    'mcp.tool.schalterLink': 'page “Tools”',
    'mcp.remove': 'Remove',
    'mcp.removeFor': 'Remove — {name}',
    'mcp.primaryFixed':
      'The primary server cannot be removed, only replaced: enter another one under “Address” '
      + 'above and save. Left empty, the operator default applies again.',
    'mcp.primaryFixedLink': 'Go to address',

    'mcp.add': 'Add server',
    'mcp.abbrechenNeu': 'Cancel',
    'mcp.abbrechenNeuFor': 'Cancel – discard the new server',
    'mcp.save': 'Save registry',
    'mcp.incomplete':
      'Cannot save: every server needs an identifier — entries without one are '
      + 'dropped on save.',

    'mcp.commit': 'Save server',
    'mcp.ohne': 'Add without tools',
    'mcp.ohneFor': 'Add without tools – register the server without connecting',
    'mcp.connect.verbindenNoetig': 'Address changed – connect first, then save.',

    'mcp.connect.go': 'Connect',
    'mcp.connect.reload': 'Reload tools',
    'mcp.connect.busy': 'Connecting …',
    'mcp.connect.goFor': 'Connect — {server}',
    'mcp.connect.reloadFor': 'Reload tools — {server}',
    'mcp.tools.alleAnFor': 'All on — {server}',
    'mcp.tools.alleAusFor': 'All off — {server}',
    'mcp.tools.altstand':
      'Tool selection from an older version – only tools marked read-only are offered. '
      + 'Reload the tools and save to offer all of them.',
    'mcp.verworfen.schemaZuGross':
      'Input schema too large – the chatbot does not offer this tool.',
    'mcp.verworfen.namenskollision':
      'Name collides with another tool after shortening – not offered.',
    'mcp.verworfen.nameUngueltig':
      'Name empty, with surrounding whitespace or with invisible characters – not offered.',
    'mcp.verworfen.schemaUngueltig':
      'Input schema contains invisible or control characters in field names or fixed values – '
      + 'not offered.',
    'mcp.verworfen.zuViele':
      'More than 64 tools or too much input schema for one server – not offered.',
    'mcp.kennungKollision':
      'The identifiers “{a}” and “{b}” result in the same tool namespace – please change one.',
    'mcp.connect.hint':
      'Enter the address and connect first – name, description and tools come from the server '
      + 'and stay editable.',
    'mcp.tools.title': 'Tools of the server',
    'mcp.tools.hint':
      'The chatbot offers checked tools to the model (as “id__tool”). You can change this later '
      + 'on the page “Tools”.',
    'mcp.tools.alleAn': 'All on',
    'mcp.tools.alleAus': 'All off',
    'mcp.tools.lesend': 'read-only according to the server',
    'mcp.tools.nichtLesend': 'not marked as read-only',
    'mcp.tools.neu': 'new',
    'mcp.tools.neuAngeboten': 'now offered',
    'mcp.wloAdresse':
      'This is the address of the WLO server – the chatbot does not offer the tools of this '
      + 'entry.',
    'mcp.tools.weggefallen': 'No longer offered by the server – dropped on save:',
    'mcp.tools.keinLesend':
      'No tool is marked as read-only by the server. Check which ones you offer before saving – '
      + 'the chatbot calls them without asking first.',
    'mcp.tools.keine': 'The server is reachable but reports no tool.',
    'mcp.zustand.nichtVerbunden': 'not connected yet',
    'mcp.zustand.fehler': 'unreachable ({grund})',
    'mcp.zustand.leer': 'connected, no tool',
    'mcp.zustand.werkzeuge.one': '{count} tool, {an} of them offered',
    'mcp.zustand.werkzeuge.other': '{count} tools, {an} of them offered',
    'mcp.ansage.verbunden': 'Connected: {zustand}.',
  },
};
