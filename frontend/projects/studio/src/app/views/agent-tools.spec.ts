import { I18n } from '@boerdi/ui';
import { describe, expect, it } from 'vitest';

import type { AgentTool } from '../core/agent-center-api.service';
import { STUDIO_DE } from '../i18n/de';
import { STUDIO_EN } from '../i18n/en';
import type { McpServer } from '../core/mcp-registry-store';
import {
  type LockWords, type ToolFilter, filterTools, firstSentence, groupTools, herkunftVon, lockLink,
  lockText, schalterFuer, werkzeugeAusNach,
} from './agent-tools';

function wörter(locale: 'de' | 'en'): LockWords {
  const i18n = new I18n(STUDIO_DE, { en: STUDIO_EN });
  i18n.setLocale(locale);
  const t = (key: string, params?: Record<string, string | number>): string => i18n.t(key, params);
  return {
    t,
    plural: (key, count, params) => t(`${key}.${count === 1 ? 'one' : 'other'}`, { count, ...params }),
    listOr: (parts) => new Intl.ListFormat(locale, { type: 'disjunction' }).format(parts),
  };
}

function werkzeug(name: string, kind: string): AgentTool {
  return { name, kind, description: '', offered: true, locks: [] };
}

describe('groupTools (ST-8b)', () => {
  it('ordnet lesend, kuratierend, virtuell und behält die Reihenfolge je Gruppe', () => {
    const gruppen = groupTools([
      werkzeug('ui_inhaltsrahmen', 'virtual'),
      werkzeug('wlo_create_content', 'curation'),
      werkzeug('search_wlo_content', 'read'),
      werkzeug('get_skill', 'read'),
    ]);
    expect(gruppen.map((g) => [g.kind, g.tools.map((t) => t.name)])).toEqual([
      ['read', ['search_wlo_content', 'get_skill']],
      ['curation', ['wlo_create_content']],
      ['virtual', ['ui_inhaltsrahmen']],
    ]);
  });

  it('stellt eine unbekannte Art als eigene Gruppe ans Ende und lässt leere weg', () => {
    const gruppen = groupTools([werkzeug('neu', 'plugin'), werkzeug('get_skill', 'read')]);
    expect(gruppen.map((g) => g.kind)).toEqual(['read', 'plugin']);
  });
});

describe('firstSentence (ST-8b)', () => {
  it('nimmt den ersten Satz', () => {
    expect(firstSentence('Holt den Volltext. Nutze das nur, wenn …')).toBe('Holt den Volltext.');
  });

  // Die Werkzeug-Beschreibungen sind deutsch und voller Abkürzungen.
  it('trennt nicht an Abkürzungen oder Zahlen', () => {
    expect(firstSentence("Filtert eine Sammlung — z.B. 'welche Videos'. Danach mehr."))
      .toBe("Filtert eine Sammlung — z.B. 'welche Videos'.");
    expect(firstSentence('Bulk-Abfrage (max. 50). Spart Round-Trips.')).toBe('Bulk-Abfrage (max. 50).');
  });

  it('endet am ersten Absatz und nimmt einen Text ohne Satzende ganz', () => {
    expect(firstSentence('Erste Zeile\n\nZweiter Absatz. Mehr.')).toBe('Erste Zeile');
    expect(firstSentence('Ohne Punkt am Ende')).toBe('Ohne Punkt am Ende');
    expect(firstSentence('')).toBe('');
  });
});

describe('lockText (ST-8b)', () => {
  it('sagt je Sperre, wann das Werkzeug fehlt', () => {
    const de = wörter('de');
    // Paket 7 (S5): im Studio je MCP-Server ein- und abschaltbar.
    expect(lockText({ code: 'hidden' }, de))
      .toBe('Abgeschaltet (search_skill von Haus aus) — hier in der Spalte „Anbieten“ einschaltbar.');
    // Paket 7 (S4): schreiben nur mit persönlicher Anmeldung oder Gastkonto-Erlaubnis.
    expect(lockText({ code: 'needs_access' }, de))
      .toBe('Nur mit persönlicher WLO-Anmeldung — oder mit dem Gastkonto, wenn es unter '
        + '„Betrieb“ schreiben darf.');
    expect(lockText({ code: 'tool_mode', modes: ['read-only'] }, de))
      .toBe('Fehlt in Einbettungen mit tool-mode read-only.');
    expect(lockText({ code: 'safety_fixed', signals: ['pii'] }, de))
      .toBe('Fällt weg, wenn das Regex-Gate persönliche Daten in der Nachricht erkennt '
        + '(fest im Code).');
    expect(lockText({ code: 'knowledge_areas' }, de))
      .toBe('Nur mit mindestens einem Wissensbereich für den Agenten.');
    expect(lockText({ code: 'material_templates_off' }, de))
      .toBe('Im Studio abgeschaltet (Materialformate → Materialtypen → Gemeinsam für alle '
        + 'Materialtypen).');
    expect(lockText({ code: 'host_schema' }, de))
      .toBe('Nur wenn die Einbettung ein Ergebnis-Schema erklärt.');
    // Plan 2026-11-16, Durchtest TG-7 (M2): `dokument_lesen` nur mit gelesenem Dokument.
    expect(lockText({ code: 'session_document' }, de))
      .toBe('Nur wenn die Person im Chat ein Dokument hat lesen lassen.');
    expect(lockText({ code: 'session_document' }, wörter('en'))).not.toContain('agentTools.');
    // U1-d2: UI-Module als Werkzeuge nur, wenn das Widget sie meldet.
    expect(lockText({ code: 'widget_module' }, de))
      .toBe('Nur wenn das Widget das Modul meldet — ältere Widgets, Gastanwendungen mit eigenem '
        + 'Client und der Studio-Probelauf bekommen es nicht.');
    expect(lockText({ code: 'widget_module' }, wörter('en'))).not.toContain('agentTools.');
    // Review U1-e, Befund 8: ein Modul mit Datenquelle fehlt mit seinem Werkzeug.
    expect(lockText({ code: 'data_source', tool: 'browse_collection_tree' }, de))
      .toBe('Nur wenn sein Werkzeug browse_collection_tree angeboten wird — fehlt es (Schalter, '
        + 'Sperre, tool-mode), fehlt das Modul mit.');
    expect(lockText({ code: 'data_source', tool: 'browse_collection_tree' }, wörter('en')))
      .toContain('browse_collection_tree');
    // U1-f: auf der Seite „UI-Module“ abgeschaltet — neutral, denn der Code steht auch bei einem
    // ganz abgeschalteten Modul, nicht nur bei „für den Agenten“ aus (Review U1-f, #7).
    expect(lockText({ code: 'studio_off' }, de))
      .toBe('Auf der Seite „UI-Module“ abgeschaltet.');
    expect(lockText({ code: 'studio_off' }, wörter('en')))
      .toBe('Switched off on the “UI modules” page.');
    // N4: der bereitgestellte MCP-Server führt das Werkzeug (noch) nicht.
    expect(lockText({ code: 'server_lacks' }, de))
      .toBe('Der bereitgestellte MCP-Server führt dieses Werkzeug nicht. Es wird angeboten, '
        + 'sobald er es kann.');
    expect(lockText({ code: 'server_lacks' }, wörter('en')))
      .toBe('The deployed MCP server does not provide this tool. It is offered as soon as the '
        + 'server does.');
    // Paket H: ein Werkzeug, das nur ein Ablauf-Schritt mit Freigabe ruft.
    expect(lockText({ code: 'workflow_only' }, de))
      .toBe('Die KI bekommt dieses Werkzeug nie. Nur ein Ablauf-Schritt mit Freigabe ruft es — '
        + 'für Dateien, die der Ablauf selbst abgelegt hat.');
    expect(lockText({ code: 'workflow_only' }, wörter('en')))
      .toBe('The AI never gets this tool. Only a workflow step with approval calls it — for '
        + 'files the workflow stored itself.');
  });

  it('nennt Policy-Regeln mit ihrer Kennung, in Einzahl und Mehrzahl', () => {
    const de = wörter('de');
    expect(lockText({ code: 'policy', rules: ['keine-wikipedia'] }, de))
      .toBe('Fällt weg, wenn die Policy-Regel keine-wikipedia greift.');
    expect(lockText({ code: 'policy', rules: ['keine-wikipedia', 'policy-rule'] }, de))
      .toBe('Fällt weg, wenn eine der Policy-Regeln keine-wikipedia oder policy-rule greift.');
  });

  it('zeigt einen unbekannten Code und einen unbekannten Anlass roh', () => {
    const de = wörter('de');
    expect(lockText({ code: 'warp' }, de)).toBe('warp');
    expect(lockText({ code: 'safety_fixed', signals: ['nebel'] }, de))
      .toBe('Fällt weg, wenn das Regex-Gate nebel erkennt (fest im Code).');
  });

  it('spricht Englisch', () => {
    const en = wörter('en');
    expect(lockText({ code: 'tool_mode', modes: ['read-only', 'curate'] }, en))
      .toBe('Missing in embeddings with tool-mode read-only or curate.');
    expect(lockText({ code: 'safety_fixed', signals: ['pii'] }, en))
      .toBe('Dropped when the regex gate detects personal data in the message (fixed in code).');
  });
});

describe('lockLink (ST-8b)', () => {
  it('führt zur Seite, auf der die Sperre gepflegt wird', () => {
    expect(lockLink({ code: 'policy', rules: ['x'] }, 'pattern')).toBe('identitaet');
    // Review PR #18: im Agent-Arbeitsbereich steht das Regelwerk auf „Rolle & Schutz“ —
    // „Identität & Schutz“ gehört zum anderen Arbeitsbereich.
    expect(lockLink({ code: 'policy', rules: ['x'] }, 'agent')).toBe('agent-rolle');
    expect(lockLink({ code: 'knowledge_areas' }, 'agent')).toBe('wissen');
    expect(lockLink({ code: 'studio_off' }, 'pattern')).toBe('ui-module');
    // Materialvorlagen 2026-12-07: der Schalter steht im Panel „Materialtypen“ — in beiden Modi.
    expect(lockLink({ code: 'material_templates_off' }, 'agent')).toBe('material-formate');
    // Review U1 gesamt, Befund 19: ein UI-Modul mit Datenquelle hängt am Schalter seines Werkzeugs.
    expect(lockLink({ code: 'data_source', tool: 'browse_collection_tree' }, 'agent')).toBe('werkzeuge');
    expect(lockLink({ code: 'safety_fixed', signals: ['pii'] }, 'agent')).toBeNull();
    expect(lockLink({ code: 'tool_mode', modes: ['curate'] }, 'pattern')).toBeNull();
  });
});


describe('schalterFuer (Paket 15)', () => {
  const server = (id: string, katalog: string[]): McpServer => ({
    id, name: id.toUpperCase(), url: '', description: '', enabled: true,
    werkzeuge_im_katalog: katalog,
  });
  const SERVERS = [server('wlo-mcp', ['get_skill', 'search_skill']), server('fremd', ['suche'])];

  it('findet den Server, dessen Katalog das Werkzeug führt', () => {
    expect(schalterFuer(werkzeug('get_skill', 'read'), SERVERS))
      .toEqual({ index: 0, name: 'get_skill', server: 'WLO-MCP' });
  });

  it('nimmt bei fremden Werkzeugen Server und Originalnamen aus der Zeile (Review-Runde 2)', () => {
    // Der Modellname ist bereinigt und gekürzt — zurückrechnen ging bei langen Namen schief.
    const lang = 'ein_sehr_langes_werkzeug_mit_vielen_zeichen.v2';
    const servers = [...SERVERS, server('fremd.dienst', [lang])];
    const zeile = { ...werkzeug('fremd_dienst__ein_sehr_langes_werkzeug_mit', 'external'),
      server_id: 'fremd.dienst', tool: lang };
    expect(schalterFuer(zeile, servers)).toEqual({ index: 2, name: lang, server: 'FREMD.DIENST' });
    expect(schalterFuer({ ...werkzeug('fremd__suche', 'external'), server_id: 'fremd', tool: 'suche' },
      SERVERS)).toEqual({ index: 1, name: 'suche', server: 'FREMD' });
  });

  it('schaltet WLO-Werkzeuge nur am WLO-Server, nie an einem gleichnamigen fremden', () => {
    const vorn = [server('fremd', ['get_skill']), server('wlo-mcp', ['get_skill'])];
    expect(schalterFuer(werkzeug('get_skill', 'read'), vorn))
      .toEqual({ index: 1, name: 'get_skill', server: 'WLO-MCP' });
  });

  it('hat keinen Schalter für eingebaute und nicht schaltbare Werkzeuge', () => {
    expect(schalterFuer(werkzeug('ui_inhaltsrahmen', 'virtual'), SERVERS)).toBeNull();
    expect(schalterFuer(werkzeug('wlo_create_content', 'curation'), SERVERS)).toBeNull();
    expect(schalterFuer(werkzeug('fremd__schreibe', 'external'), SERVERS)).toBeNull();
  });
});

describe('herkunftVon (Paket 16, C7)', () => {
  const servers = [
    { id: 'wlo-mcp', name: 'WLO', url: 'https://wlo.example/mcp', description: '', enabled: true },
    { id: 'wikidata', name: 'Wikidata', url: 'https://wd.example:8443/mcp', description: '',
      enabled: true },
  ] as McpServer[];
  const tool = (t: Partial<AgentTool>): AgentTool =>
    ({ name: 'x', kind: 'read', offered: true, description: '', locks: [], ...t }) as AgentTool;

  it('nennt die Art unabhängig vom Schalter, dazu Server und Host', () => {
    expect(herkunftVon(tool({ kind: 'read' }), servers))
      .toEqual({ art: 'wlo', server: 'WLO', host: 'wlo.example' });
    expect(herkunftVon(tool({ kind: 'curation' }), servers).art).toBe('wlo');
    expect(herkunftVon(tool({ kind: 'external', server_id: 'wikidata' }), servers))
      .toEqual({ art: 'fremd', server: 'Wikidata', host: 'wd.example:8443' });
    expect(herkunftVon(tool({ kind: 'virtual' }), servers))
      .toEqual({ art: 'eingebaut', server: '', host: '' });
  });

  it('nennt beim Hauptserver den Host der Vorgabe, wenn das Adressfeld leer ist (Review 10.12.)', () => {
    const mitVorgabe = [{ id: 'wlo-mcp', name: 'WLO', url: '', url_vorgabe: 'https://wlo.example/mcp',
      description: '', enabled: true }] as McpServer[];
    expect(herkunftVon(tool({ kind: 'read' }), mitVorgabe).host).toBe('wlo.example');
  });

  it('nennt die Server-Kennung, solange die Liste fehlt, und verträgt eine kaputte URL', () => {
    expect(herkunftVon(tool({ kind: 'external', server_id: 'wikidata' }), []))
      .toEqual({ art: 'fremd', server: 'wikidata', host: '' });
    const kaputt = [{ ...servers[0], url: 'kein url' }] as McpServer[];
    expect(herkunftVon(tool({ kind: 'read' }), kaputt))
      .toEqual({ art: 'wlo', server: 'WLO', host: '' });
  });
});

describe('Werkzeugverwaltung (Plan 2026-12-09)', () => {
  const de = wörter('de');

  it('nennt die Werkzeuge, die der Server für einen Ablauf nicht führt', () => {
    const text = lockText({ code: 'server_lacks', tools: ['wlo_create_collection_tree'] }, de);
    expect(text).toContain('wlo_create_collection_tree');
  });

  it('nennt die Parameter, die der Server nicht kennt', () => {
    const text = lockText({ code: 'server_params', params: ['excludeNodeIds', 'task'] }, de);
    expect(text).toContain('excludeNodeIds');
    expect(text).not.toBe('server_params');
  });

  it('sagt, wenn ein Ablauf keinen KI-Auslöser hat, und verweist auf die Seite Abläufe', () => {
    expect(lockText({ code: 'no_agent_trigger' }, de)).not.toBe('no_agent_trigger');
    expect(lockLink({ code: 'no_agent_trigger' }, 'agent')).toBe('ablaeufe');
  });

  it('erklärt die übrigen Voraussetzungen eines Ablaufs (Review 10.12.)', () => {
    for (const code of ['needs_sign_in', 'document_reading_off', 'unknown_precondition']) {
      expect(lockText({ code }, de)).not.toBe(code);
    }
    expect(lockLink({ code: 'document_reading_off' }, 'agent')).toBe('ui-module');
    expect(lockLink({ code: 'unknown_precondition' }, 'agent')).toBe('ablaeufe');
  });

  it('stellt Abläufe als eigene Gruppe hinter die übrigen, ohne Schalter', () => {
    const gruppen = groupTools([werkzeug('ablauf-baum', 'workflow'), werkzeug('get_skill', 'read')]);
    expect(gruppen.map((g) => g.kind)).toEqual(['read', 'workflow']);
    expect(schalterFuer(werkzeug('ablauf-baum', 'workflow'), [])).toBeNull();
    expect(herkunftVon(werkzeug('ablauf-baum', 'workflow'), []).art).toBe('ablauf');
  });

  it('filtert nach Text, Herkunft und „nur, was fehlt“', () => {
    const tools: AgentTool[] = [
      { ...werkzeug('search_wlo_all', 'read'), offered: true },
      { ...werkzeug('wlo_create_collection_tree', 'curation'), offered: false },
      { ...werkzeug('ablauf-baum', 'workflow'), description: 'Themenbaum erstellen', offered: false },
    ];
    const namen = (f: Partial<ToolFilter>) =>
      filterTools(tools, { text: '', herkunft: 'alle', nurFehlend: false, ...f }, []).map((t) => t.name);
    expect(namen({})).toHaveLength(3);
    expect(namen({ text: 'themenbaum' })).toEqual(['ablauf-baum']);
    expect(namen({ herkunft: 'wlo' })).toEqual(['search_wlo_all', 'wlo_create_collection_tree']);
    expect(namen({ nurFehlend: true })).toEqual(['wlo_create_collection_tree', 'ablauf-baum']);
  });

  it('filtert nach Server (Verweis aus „Wissen → MCP-Server“)', () => {
    const tools: AgentTool[] = [
      werkzeug('search_wlo_all', 'read'),
      { ...werkzeug('fremd__suche', 'external'), server_id: 'fremd', tool: 'suche' },
      werkzeug('ablauf-baum', 'workflow'),
    ];
    const namen = (server: string) => filterTools(
      tools, { text: '', herkunft: 'alle', nurFehlend: false, server }, []).map((t) => t.name);
    expect(namen('wlo-mcp')).toEqual(['search_wlo_all']);
    expect(namen('fremd')).toEqual(['fremd__suche']);
    expect(namen('')).toHaveLength(3);
  });
});


describe('eingebaute Schalter (Plan 2026-12-11, W1)', () => {
  it('schaltet ab und wieder an, ohne Doppelte und ohne fremde Einträge zu verlieren', () => {
    expect(werkzeugeAusNach([], 'ui_inhaltsrahmen', false)).toEqual(['ui_inhaltsrahmen']);
    expect(werkzeugeAusNach(['ui_inhaltsrahmen'], 'ui_inhaltsrahmen', false)).toEqual(['ui_inhaltsrahmen']);
    expect(werkzeugeAusNach(['wissen_suchen', 'ui_inhaltsrahmen'], 'ui_inhaltsrahmen', true))
      .toEqual(['wissen_suchen']);
  });

  it('nennt die eigene Sperre ohne Verweis auf eine andere Seite', () => {
    const lock = { code: 'switched_off' };
    expect(lockText(lock, wörter('de'))).toBe('Hier abgeschaltet.');
    expect(lockText(lock, wörter('en'))).toBe('Switched off here.');
    expect(lockLink(lock, 'agent')).toBeNull();
  });

  it('ein eingebautes mit Schalter trägt keinen Server-Schalter', () => {
    const tool: AgentTool = { ...werkzeug('ui_inhaltsrahmen', 'virtual'), switch: 'engine', switch_on: true };
    expect(schalterFuer(tool, [])).toBeNull();
  });
});

describe('Weitere Werkzeuge des Hauptservers (Plan 2026-12-17, Teil B)', () => {
  const primaer: McpServer = {
    id: 'wlo-mcp', name: 'WLO MCP', url: '', description: '', enabled: true,
    werkzeuge_im_katalog: ['get_skill'],
  };
  const lesend: AgentTool = { ...werkzeug('wlo-mcp__list_qa_pairs', 'server_extra'),
    server_id: 'wlo-mcp', tool: 'list_qa_pairs', writes: false };
  const schreibend: AgentTool = { ...werkzeug('wlo-mcp__create_qa_pair', 'server_extra'),
    server_id: 'wlo-mcp', tool: 'create_qa_pair', writes: true };

  it('schaltet lesende über werkzeuge_aus, schreibende über werkzeuge_an — am Hauptserver', () => {
    const fremd: McpServer = { ...primaer, id: 'fremd', werkzeuge_im_katalog: ['list_qa_pairs'] };
    expect(schalterFuer(lesend, [fremd, primaer]))
      .toEqual({ index: 1, name: 'list_qa_pairs', server: 'WLO MCP' });
    expect(schalterFuer(schreibend, [primaer]))
      .toEqual({ index: 0, name: 'create_qa_pair', server: 'WLO MCP', liste: 'an' });
    expect(schalterFuer(lesend, [fremd])).toBeNull();
  });

  it('zählt zur Herkunft WLO und steht nach den kuratierenden', () => {
    expect(herkunftVon(lesend, [primaer]).art).toBe('wlo');
    expect(groupTools([lesend, werkzeug('wlo_create_content', 'curation'),
      werkzeug('fremd__x', 'external')]).map((g) => g.kind))
      .toEqual(['curation', 'server_extra', 'external']);
    const filter: ToolFilter = { text: '', herkunft: 'alle', nurFehlend: false, server: 'wlo-mcp' };
    expect(filterTools([lesend], filter, [primaer])).toEqual([lesend]);
  });

  it('nennt ab Werk aus, Budget und Verwurf in beiden Sprachen', () => {
    for (const sprache of ['de', 'en'] as const) {
      const w = wörter(sprache);
      for (const lock of [{ code: 'off_by_default' }, { code: 'over_budget', limit: 8 },
        { code: 'discarded', reason: 'schema_zu_gross' }]) {
        const text = lockText(lock, w);
        expect(text).not.toBe(lock.code);
        expect(text).not.toContain('{');
      }
      expect(lockText({ code: 'over_budget', limit: 8 }, w)).toContain('8');
    }
  });
});
