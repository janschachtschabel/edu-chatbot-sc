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
    'mcp.urlFromEnv': 'Kommt aus der Umgebungsvariable {env} und wird hier nicht gespeichert.',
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
      'Welche Werkzeuge der Chatbot dem Modell anbietet, schaltest du für alle Server an einer '
      + 'Stelle:',
    'mcp.tool.schalterLink': 'Seite „Werkzeuge“',
    'mcp.remove': 'Entfernen',
    /** Zugänglicher Name desselben Knopfs: mehrere Zeilen tragen denselben
     *  sichtbaren Text. Beginnt mit ihm (WCAG 2.5.3 „Label in Name"). */
    'mcp.removeFor': 'Entfernen — {name}',
    'mcp.primaryFixed': 'Der Primär-Server lässt sich nicht entfernen.',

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
      'Kein Werkzeug ist vom Server als lesend gekennzeichnet. Prüfe vor dem Speichern, welche '
      + 'du anbietest – der Chatbot ruft sie ohne eigene Rückfrage auf.',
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
    'mcp.urlFromEnv': 'Comes from the environment variable {env} and is not stored here.',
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
    'mcp.primaryFixed': 'The primary server cannot be removed.',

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
