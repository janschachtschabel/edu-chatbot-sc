/**
 * Die Werkzeugliste der Agent-Seite, aufbereitet (ST-8b).
 *
 * Reine Logik, ohne DOM prüfbar. Die Liste selbst baut der Server aus denselben
 * Quellen wie der Zug (`services/agent_tool_overview.py`); hier wird sie nur
 * gruppiert und in Sätze übersetzt.
 */
import type { AgentTool, AgentToolLock } from '../core/agent-center-api.service';
import type { Engine } from '../core/effects-api.service';
import type { McpServer } from '../core/mcp-registry-store';
import type { StudioLanguageService } from '../i18n/studio-language.service';
import { heimatSeite } from './area-homes';

/** Was `lockText` von der Sprache braucht — im Test ohne Angular zu bauen. */
export type LockWords = Pick<StudioLanguageService, 't' | 'plural' | 'listOr'>;

export interface ToolGroup {
  readonly kind: string;
  readonly tools: readonly AgentTool[];
}

/** Lesend vorn: das sind die Werkzeuge, die jeder Zug hat. */
const KIND_ORDER = ['read', 'curation', 'server_extra', 'external', 'virtual', 'workflow'];

export function groupTools(tools: readonly AgentTool[]): ToolGroup[] {
  const kinds = [...KIND_ORDER, ...new Set(tools.map((t) => t.kind).filter((k) => !KIND_ORDER.includes(k)))];
  return kinds
    .map((kind) => ({ kind, tools: tools.filter((t) => t.kind === kind) }))
    .filter((group) => group.tools.length > 0);
}

/**
 * Der erste Satz einer Werkzeug-Beschreibung.
 *
 * Ein Satz endet an `.`, `!` oder `?` vor einem Großbuchstaben — so trennen
 * „z.B. 'welche …'" und „(max. 50)" nicht. Ein Absatz endet ihn ebenfalls.
 */
export function firstSentence(text: string): string {
  const absatz = text.split(/\n\s*\n/)[0];
  const ende = /[.!?](?=\s+[A-ZÄÖÜ])/.exec(absatz);
  return (ende ? absatz.slice(0, ende.index + 1) : absatz).trim();
}

/**
 * Anlass im Regex-Gate → Katalog-Schlüssel; ein unbekannter kommt roh durch. Nur
 * persönliche Daten: Krise und Drohung nehmen keine einzelnen Werkzeuge, dann
 * antwortet das Schutzmuster statt der Schleife (Hinweis über der Tabelle).
 */
const SIGNAL_KEYS: ReadonlyMap<string, string> = new Map([
  ['pii', 'agentTools.signal.pii'],
]);

/** Wann das Werkzeug fehlt, als Satz. Ein unbekannter Code kommt roh durch. */
export function lockText(lock: AgentToolLock, w: LockWords): string {
  switch (lock.code) {
    case 'hidden':
      return w.t('agentTools.lock.hidden');
    case 'needs_access':
      return w.t('agentTools.lock.needsAccess');
    case 'tool_mode':
      return w.t('agentTools.lock.toolMode', { modes: w.listOr(lock.modes ?? []) });
    case 'safety_fixed': {
      const signals = (lock.signals ?? []).map((s) => {
        const key = SIGNAL_KEYS.get(s);
        return key ? w.t(key) : s;
      });
      return w.t('agentTools.lock.safetyFixed', { signals: w.listOr(signals) });
    }
    case 'policy': {
      const rules = lock.rules ?? [];
      return w.plural('agentTools.lock.policy', rules.length, { rules: w.listOr(rules) });
    }
    case 'knowledge_areas':
      return w.t('agentTools.lock.knowledgeAreas');
    case 'host_schema':
      return w.t('agentTools.lock.hostSchema');
    // Plan 2026-11-16, Durchtest TG-7 (M2): `dokument_lesen` nur mit einem gelesenen Dokument.
    case 'session_document':
      return w.t('agentTools.lock.sessionDocument');
    case 'widget_module':
      return w.t('agentTools.lock.widgetModule');
    case 'data_source':
      return w.t('agentTools.lock.dataSource', { tool: lock.tool ?? '' });
    case 'studio_off':
      return w.t('agentTools.lock.studioOff');
    // Plan 2026-12-11 (W1): der Schalter steht in derselben Zeile
    case 'switched_off':
      return w.t('agentTools.lock.switchedOff');
    // N4: der bereitgestellte MCP-Server führt das Werkzeug (noch) nicht. Plan 2026-12-09: bei
    // einem Ablauf mit den Werkzeugen, die ihm fehlen.
    case 'server_lacks':
      return lock.tools?.length
        ? w.t('agentTools.lock.serverLacksTools', { tools: lock.tools.join(', ') })
        : w.t('agentTools.lock.serverLacks');
    // Plan 2026-12-09: Parameter unserer Beschreibung, die der Server nicht kennt — nicht angeboten.
    case 'server_params': {
      const params = lock.params ?? [];
      return w.plural('agentTools.lock.serverParams', params.length, { params: params.join(', ') });
    }
    case 'no_agent_trigger':
      return w.t('agentTools.lock.noAgentTrigger');
    // Review 10.12.: die übrigen Voraussetzungen eines Ablaufs (ohne Anmeldung betrachtet)
    case 'needs_sign_in':
      return w.t('agentTools.lock.needsSignIn');
    case 'document_reading_off':
      return w.t('agentTools.lock.documentReadingOff');
    case 'unknown_precondition':
      return w.t('agentTools.lock.unknownPrecondition');
    // Paket H: nie im Angebot der KI — nur ein Ablauf-Schritt mit Freigabe ruft es.
    case 'workflow_only':
      return w.t('agentTools.lock.workflowOnly');
    // Materialvorlagen 2026-12-07: der Schalter im Panel „Materialtypen“.
    case 'material_templates_off':
      return w.t('agentTools.lock.materialTemplatesOff');
    // Plan 2026-12-17, Teil B: unbekannte Werkzeuge des Hauptservers
    case 'off_by_default':
      return w.t('agentTools.lock.offByDefault');
    case 'over_budget':
      return w.t('agentTools.lock.overBudget', { limit: lock.limit ?? '' });
    case 'discarded':
      return w.t('agentTools.lock.discarded', { reason: lock.reason ?? '' });
    default:
      return lock.code;
  }
}

/** Die Studio-Seite, auf der die Sperre gepflegt wird — `null`, wo es keine gibt. Die Seite
 *  „Werkzeuge“ ist gemeinsam: das Regelwerk steht je Arbeitsbereich woanders (Review PR #18). */
export function lockLink(lock: AgentToolLock, ansicht: Engine): string | null {
  switch (lock.code) {
    case 'policy':
      return heimatSeite('01-base/policy', ansicht);
    case 'knowledge_areas':
      return 'wissen';
    // U1-f: die Schalter der UI-Module.
    case 'studio_off':
      return 'ui-module';
    // Review U1 gesamt: ein Modul mit Datenquelle fehlt mit seinem Werkzeug — dessen Schalter.
    case 'data_source':
      return 'werkzeuge';
    case 'material_templates_off':
      return 'material-formate';
    case 'no_agent_trigger':
    case 'unknown_precondition':
      return 'ablaeufe';
    case 'document_reading_off':
      return 'ui-module';
    default:
      return null;
  }
}

/** Wo ein Werkzeug an- und abgeschaltet wird: Server (Index in der Liste), Name dort, Anzeige. */
export interface Schalter {
  readonly index: number;
  readonly name: string;
  readonly server: string;
  /** Teil B: `an` — der Schalter schreibt `werkzeuge_an` (schreibende, ab Werk aus); sonst
   *  `werkzeuge_aus`. */
  readonly liste?: 'an';
}

/** Wie `fremdwerkzeuge._PRIMARY_ID` im Backend. */
const WLO_SERVER_ID = 'wlo-mcp';

/**
 * Paket 15: der Schalter eines Werkzeugs — `werkzeuge_aus` des Servers, dessen Katalog es
 * führt. Fremde Werkzeuge heißen im Zug `server__werkzeug`. Eingebaute (virtuelle) und
 * Werkzeuge ohne Katalog-Eintrag tragen keinen: dort wirkt ein Schalter nicht.
 */
export function schalterFuer(tool: AgentTool, servers: readonly McpServer[]): Schalter | null {
  // Abläufe schaltet die Seite „Abläufe“ (aktiv, Auslöser) — hier kein Schalter.
  if (tool.kind === 'virtual' || tool.kind === 'workflow') return null;
  // Teil B: am Hauptserver, Name beim Server aus der Zeile; kein Katalog-Eintrag nötig
  if (tool.kind === 'server_extra') {
    const index = servers.findIndex((s) => s.id === WLO_SERVER_ID);
    if (index < 0 || !tool.tool) return null;
    const schalter = { index, name: tool.tool, server: servers[index].name || servers[index].id };
    return tool.writes ? { ...schalter, liste: 'an' } : schalter;
  }
  // Fremd: Server und Originalname aus der Zeile; WLO: nur am WLO-Server — ein fremder Server
  // mit gleichnamigem Werkzeug ist ein anderer Namensraum (Review-Runde 2).
  const fremd = tool.kind === 'external';
  const serverId = fremd ? tool.server_id : WLO_SERVER_ID;
  const name = fremd ? tool.tool : tool.name;
  if (!serverId || !name) return null;
  const index = servers.findIndex((s) => s.id === serverId
    && (s.werkzeuge_im_katalog ?? []).includes(name));
  if (index < 0) return null;
  return { index, name, server: servers[index].name || servers[index].id };
}

/** Paket 16, C7: woher ein Werkzeug kommt — nach Art, unabhängig davon, ob es einen Schalter
 *  trägt (das Schreibwerkzeug hat keinen und kommt doch vom WLO-MCP). */
export type HerkunftArt = 'eingebaut' | 'wlo' | 'fremd' | 'ablauf';

export interface Herkunft {
  readonly art: HerkunftArt;
  /** Anzeigename des Servers; seine Kennung, solange die Server-Liste fehlt. */
  readonly server: string;
  readonly host: string;
}

export function herkunftVon(tool: AgentTool, servers: readonly McpServer[]): Herkunft {
  if (tool.kind === 'virtual') return { art: 'eingebaut', server: '', host: '' };
  if (tool.kind === 'workflow') return { art: 'ablauf', server: '', host: '' };
  const art: HerkunftArt = tool.kind === 'external' ? 'fremd' : 'wlo';
  const id = art === 'fremd' ? tool.server_id ?? '' : WLO_SERVER_ID;
  const eintrag = servers.find((s) => s.id === id);
  return { art, server: eintrag ? eintrag.name || eintrag.id : id, host: hostVon(eintrag?.url || eintrag?.url_vorgabe) };
}

function hostVon(url: string | undefined): string {
  if (!url) return '';
  try {
    return new URL(url).host;
  } catch {
    // Eine noch nicht gespeicherte, halbe Eingabe im MCP-Panel — dann eben ohne Host.
    return '';
  }
}

/** Plan 2026-12-09: die Filter über der Tabelle. `nurFehlend`: was ein gewöhnlicher Zug nicht
 *  bekommt — dort steht in „Wann es fehlt“ der Grund. */
export interface ToolFilter {
  readonly text: string;
  readonly herkunft: HerkunftArt | 'alle';
  readonly nurFehlend: boolean;
  /** S12: nur die Werkzeuge dieses Servers (Kennung; leer = alle) — Verweis aus „Wissen“. */
  readonly server?: string;
}

/** Die Kennung des Servers, der ein Werkzeug führt — leer bei eingebauten und Abläufen. */
function serverKennung(tool: AgentTool): string {
  if (tool.kind === 'external') return tool.server_id ?? '';
  return ['read', 'curation', 'server_extra'].includes(tool.kind) ? WLO_SERVER_ID : '';
}

export function filterTools(tools: readonly AgentTool[], filter: ToolFilter,
                            servers: readonly McpServer[]): AgentTool[] {
  const suche = filter.text.trim().toLocaleLowerCase();
  return tools.filter((tool) =>
    (!suche || tool.name.toLocaleLowerCase().includes(suche)
      || tool.description.toLocaleLowerCase().includes(suche))
    && (filter.herkunft === 'alle' || herkunftVon(tool, servers).art === filter.herkunft)
    && (!filter.server || serverKennung(tool) === filter.server)
    && (!filter.nurFehlend || !tool.offered));
}

/** Plan 2026-12-11 (W1): `werkzeuge_aus` nach dem Umlegen eines Schalters — ohne Doppelte; andere
 *  Einträge bleiben, wie sie sind. */
export function werkzeugeAusNach(aus: readonly string[], name: string, an: boolean): string[] {
  const ohne = aus.filter((n) => n !== name);
  return an ? ohne : [...ohne, name];
}
