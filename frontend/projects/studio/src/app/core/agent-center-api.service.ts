/**
 * Die Agent-Steuerzentrale, wie das Studio sie liest (ST-8): `/api/agent-center`.
 *
 * Nur lesend. Die Routen stehen neben `/api/master-skill` und nicht unter
 * `/api/agent`, der sich mit `AGENT_OPEN` ohne Anmeldung öffnen lässt.
 */
import { Injectable, inject } from '@angular/core';

import { StudioApi } from './studio-api.service';

/**
 * Wann ein Werkzeug fehlt (`services/agent_tool_overview.py`). `code` sagt, welche
 * Stelle es nimmt; die übrigen Felder tragen die Werte dazu.
 */
export interface AgentToolLock {
  readonly code: string;
  /** `tool_mode`: die Werte des Einbettungs-Attributs, die es nehmen. */
  readonly modes?: readonly string[];
  /** `safety_fixed`: `crisis` | `threat` | `pii`. */
  readonly signals?: readonly string[];
  /** `policy`: die Kennungen der Regeln. */
  readonly rules?: readonly string[];
  /** `data_source` (U1-e): das MCP-Werkzeug, aus dem das UI-Modul seine Daten holt. */
  readonly tool?: string;
  /** `server_lacks` an einem Ablauf (Plan 2026-12-09): die Werkzeuge, die der Server nicht führt. */
  readonly tools?: readonly string[];
  /** `server_params`: Parameter unserer Beschreibung, die der Server nicht kennt. */
  readonly params?: readonly string[];
  /** `over_budget` (Plan 2026-12-17, Teil B): die Obergrenze weiterer Werkzeuge. */
  readonly limit?: number;
  /** `discarded` (Teil B): warum der Chatbot das Werkzeug verwirft. */
  readonly reason?: string;
}

export interface AgentTool {
  readonly name: string;
  /** `read` | `curation` | `virtual`. */
  readonly kind: string;
  /** Was das Modell über das Werkzeug liest. */
  readonly description: string;
  /** Bekommt ein gewöhnlicher Chat-Zug im Agent-Modus es? */
  readonly offered: boolean;
  readonly locks: readonly AgentToolLock[];
  /** `external` only (Paket 15): der Server und der Name dort — der Modellname ist bereinigt
   *  und gekürzt, aus ihm ließe sich der Schalter nicht sicher zurückfinden. */
  readonly server_id?: string;
  readonly tool?: string;
  /** `server_extra` (Plan 2026-12-17, Teil B): schreibt es, ist es vom Server als zerstörend
   *  gekennzeichnet, führt es den Bestätigungsschlüssel selbst (`two_step`)? */
  readonly writes?: boolean;
  readonly destructive?: boolean;
  readonly two_step?: boolean;
  /** Plan 2026-12-11 (W2): die Parameter, wie das Modell sie sieht (JSON-Schema); `null`, wo es
   *  keine gibt. */
  readonly parameters?: Record<string, unknown> | null;
  /** W1: `engine` — der Schalter steht hier (Bereich `01-base/engine`, `werkzeuge_aus`); sonst
   *  `null` (Schalter am Server oder auf einer anderen Seite). */
  readonly switch?: string | null;
  readonly switch_on?: boolean | null;
  /** W1: Abschalten ändert, was die Person sieht — vorher nachfragen. */
  readonly switch_warn?: boolean;
}

/** Der angebundene Haupt-MCP-Server, wie der Chatbot ihn sieht (Plan 2026-12-09). */
export interface McpServerInfo {
  readonly url: string;
  /** `serverInfo.name`, leer solange unbekannt. */
  readonly software: string;
  /** Server-Linie: `wlo-1.8` oder `core`. */
  readonly line: string;
  /** `MCP_CONTRACT`: `auto` oder fest gesetzt. */
  readonly contract: string;
  /** Am Handschlag erkannte Linie, auch bei fest eingestellter Art; `null` ohne Liste. */
  readonly detected_line: string | null;
  /** Hat der Server seine Werkzeugliste genannt? */
  readonly known: boolean;
  readonly tool_count: number;
  /** Wann die gültige Liste übernommen wurde (UTC, ISO). */
  readonly fetched_at: string | null;
  /** Werkzeuge unseres Katalogs, die der Server nicht führt (interne Namen). */
  readonly catalog_missing: readonly string[];
}

export interface AgentToolList {
  readonly tools: readonly AgentTool[];
  readonly server?: McpServerInfo;
}

/** Ergebnis von „Liste neu abrufen“: der Unterschied zur vorigen Liste. */
export interface ToolRefresh {
  readonly ok: boolean;
  readonly added: readonly string[];
  readonly removed: readonly string[];
  readonly changed: readonly {
    readonly name: string;
    readonly added_params: readonly string[];
    readonly removed_params: readonly string[];
  }[];
}

/** Ein freigegebener Skill (`services/agent_skill_directory.py`). Fremd
 *  beschriebener Text aus dem Repositorium — als reiner Text zeigen. */
export interface SkillEntry {
  readonly node_id: string;
  readonly title: string;
  readonly description: string;
  readonly keywords: readonly string[];
  readonly context: string;
  readonly url: string;
  /** Der md-editor des Repositoriums — auf das Original, nie auf einen Verweis (Paket F). */
  readonly edit_url: string;
}

/**
 * Skills per Suchbegriff (`GET /api/agent-center/skills/search`, Paket F3).
 * `available: false`: der MCP-Server bietet `search_skill` nicht an — dann über
 * die Sammlungs-ID suchen. `truncated`: so viele Treffer wie erbeten (Server
 * ohne Gesamtzahl) — die Liste kann gekappt sein.
 */
export interface SkillSearch {
  readonly query: string;
  readonly available: boolean;
  readonly entries: readonly SkillEntry[];
  readonly truncated?: boolean;
}

export interface SkillDirectory {
  readonly collection_id: string;
  /** `null`, wenn die Sammlung kein Registry-Dokument führt; `reason` sagt warum. */
  readonly registry: { readonly node_id: string; readonly title: string; readonly url: string } | null;
  readonly entries: readonly SkillEntry[];
  /** Im Dokument genannt, im Repositorium nicht gefunden. */
  readonly unresolved: readonly { readonly node_id: string; readonly title: string }[];
  /** `collection_not_found` | `no_registry` | `unreadable` — vom MCP-Server. */
  readonly reason: string | null;
  /** Die Suche oder die Liste wurde gekappt: womöglich unvollständig. */
  readonly truncated: boolean;
}

/**
 * Ein Glied der Kette eines Chat-Zugs (`services/agent_prompt_preview.py`).
 * `head` und `master_skill` tragen ihren Wortlaut; die Glieder danach hängen am
 * einzelnen Zug und kommen nur als Kennung.
 */
export interface PromptChainItem {
  readonly id: string;
  readonly text?: string | null;
  readonly chars?: number;
  /** Nur `master_skill`: `on` | `off` | `no_node` | `failed`. */
  readonly state?: string;
  readonly node_id?: string;
  readonly sha256?: string | null;
  readonly error?: string | null;
}

export interface PromptPreview {
  readonly locale: string;
  readonly chain: readonly PromptChainItem[];
  /** Die Werkzeug-Beschreibungen gehen jede Runde mit — Zahl und Umfang. `ui_module` (U1-d2):
   *  die Modul-Werkzeuge, nicht mitgezählt — sie kommen nur dazu, wenn das Widget sie meldet. */
  readonly tools: {
    readonly count: number;
    readonly chars: number;
    readonly ui_module?: { readonly names: readonly string[]; readonly chars: number };
  };
}

@Injectable({ providedIn: 'root' })
export class AgentCenterApi {
  private readonly api = inject(StudioApi);

  tools(): Promise<AgentToolList> {
    return this.api.get<AgentToolList>('/agent-center/tools');
  }

  /** Plan 2026-12-09, S12: nur die Angaben zum Hauptserver (Seite „Wissen → MCP-Server“). */
  mcpStatus(): Promise<McpServerInfo> {
    return this.api.get<McpServerInfo>('/agent-center/mcp-status');
  }

  refreshTools(): Promise<ToolRefresh> {
    return this.api.post<ToolRefresh>('/agent-center/tools/refresh', null);
  }

  skills(collection: string): Promise<SkillDirectory> {
    return this.api.get<SkillDirectory>('/agent-center/skills', { collection });
  }

  searchSkills(q: string): Promise<SkillSearch> {
    return this.api.get<SkillSearch>('/agent-center/skills/search', { q });
  }

  prompt(locale: string): Promise<PromptPreview> {
    return this.api.get<PromptPreview>('/agent-center/prompt', { locale });
  }
}
