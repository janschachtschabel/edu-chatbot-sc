/**
 * Werkzeuge und Sperren (ST-8b) — welche Werkzeuge der Agent in einem Chat-Zug
 * bekommt und was ihm eines davon nehmen kann.
 *
 * Jede Sperre wird dort gepflegt, wo sie wirkt, und die Zeile verweist auf die Seite dazu.
 * Die festen Sperren des Regex-Gates stehen im Code; die Zeile sagt das, statt einen Ort zu
 * versprechen, an dem man sie ändern könnte. Seit Paket 15 trägt jedes Server-Werkzeug hier
 * seinen Schalter (`werkzeuge_aus` der MCP-Server-Liste, `McpRegistryStore`) — vorher stand er
 * nur im MCP-Panel unter „Wissen“, die Liste hier war lesend.
 *
 * Geladen erst beim Aufklappen, wie der Master-Skill.
 */
import {
  ChangeDetectionStrategy, Component, computed, effect, inject, input, signal, untracked,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import type { AgentTool, AgentToolLock } from '../core/agent-center-api.service';
import { AgentCenterApi } from '../core/agent-center-api.service';
import { AsyncData } from '../core/async-data';
import { ConfigApi } from '../core/config-api.service';
import { injectFocus } from '../core/inject-focus';
import { McpRegistryStore } from '../core/mcp-registry-store';
import { NutzungApi } from '../core/nutzung-api.service';
import { StudioAnsicht } from '../core/studio-ansicht.service';
import { StudioApi } from '../core/studio-api.service';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { STUDIO_VIEWS } from '../studio-views';
import {
  type Herkunft, type HerkunftArt, type Schalter, type ToolFilter, filterTools, firstSentence,
  groupTools, herkunftVon, lockLink, lockText, schalterFuer,
} from './agent-tools';
import type { CuratedPanelSection } from './curated-views';
import { EingebauteSchalter } from './eingebaute-schalter';
import { SaveConflictComponent } from './save-conflict.component';

/** Erlaubnisliste statt zusammengesetztem Schlüssel: eine neue Art kommt roh durch. */
const GROUP_KEYS: ReadonlyMap<string, string> = new Map([
  ['read', 'agentTools.group.read'],
  ['curation', 'agentTools.group.curation'],
  ['external', 'agentTools.group.external'],
  ['server_extra', 'agentTools.group.server_extra'],
  ['virtual', 'agentTools.group.virtual'],
  ['workflow', 'agentTools.group.workflow'],
]);

/** W4: Zeitraum der Spalte „Genutzt“. */
const NUTZUNG_TAGE = 30;

/** Plan 2026-12-09: die Herkünfte im Filter, in der Reihenfolge der Tabelle. */
const HERKUENFTE: readonly HerkunftArt[] = ['wlo', 'fremd', 'eingebaut', 'ablauf'];

@Component({
  selector: 'studio-agent-tools',
  imports: [RouterLink, SaveConflictComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './agent-tools.component.html',
  styleUrl: './agent-tools.component.scss',
})
export class AgentToolsComponent {
  private readonly api = inject(AgentCenterApi);
  private readonly nutzungApi = inject(NutzungApi);
  private readonly router = inject(Router);
  private readonly lang = inject(StudioLanguageService);
  protected readonly t = this.lang.t;

  readonly section = input.required<CuratedPanelSection>();
  readonly open = input(false);

  readonly list = new AsyncData(() => this.api.tools(), this.t);
  /** Paket 15: die Server-Liste, deren `werkzeuge_aus` die Schalter schreiben. */
  readonly reg = new McpRegistryStore(inject(StudioApi), this.t);
  /** R3-g (WCAG 2.4.3): nach dem Speichern auf Statuszeile bzw. Fehler — nur, wenn der Fokus mit den
   *  gesperrten Knöpfen verloren ging; in einer zerstörten Ansicht gar nicht (NG0911). */
  private readonly fokusNachSpeichern = injectFocus({ nurWennVerloren: true });
  readonly dirty = this.reg.dirty;
  /** Plan 2026-12-11 (W4): Aufrufe der letzten 30 Tage (Betrieb) — was nie genutzt wird, fällt
   *  auf. Fehlt die Statistik (Protokoll aus, Fehler), bleibt die Spalte bei „–“. */
  readonly nutzung = new AsyncData(() => {
    const bis = new Date();
    const von = new Date(bis.getTime() - NUTZUNG_TAGE * 86_400_000);
    return this.nutzungApi.werkzeuge(von.toISOString(), bis.toISOString(), 'production');
  }, this.t);
  private readonly aufrufe = computed(() =>
    new Map((this.nutzung.value()?.werkzeuge ?? []).map((w) => [w.name, w.aufrufe])));
  /** Plan 2026-12-11 (W1): Schalter der eingebauten Werkzeuge — schreiben sofort. */
  readonly eingebaut = new EingebauteSchalter(inject(ConfigApi), this.t);
  /** Plan 2026-12-09: Filter über der Tabelle (Text, Herkunft, nur Fehlendes). */
  // S12: `?server=<kennung>` aus „Wissen → MCP-Server“ zeigt nur dessen Werkzeuge
  readonly filter = signal<ToolFilter>({
    text: '', herkunft: 'alle', nurFehlend: false,
    server: inject(ActivatedRoute).snapshot.queryParamMap.get('server') ?? '',
  });
  readonly herkuenfte = HERKUENFTE;
  readonly shown = computed(() =>
    filterTools(this.list.value()?.tools ?? [], this.filter(), this.reg.servers()));
  readonly groups = computed(() => groupTools(this.shown()));
  readonly filtered = computed(() => {
    const f = this.filter();
    return f.text.trim() !== '' || f.herkunft !== 'alle' || f.nurFehlend || !!f.server;
  });
  readonly summary = computed(() => {
    const tools = this.list.value()?.tools ?? [];
    return this.lang.plural('agentTools.summary', tools.length, {
      offered: tools.filter((tool) => tool.offered).length,
    });
  });

  protected readonly firstSentence = firstSentence;
  private readonly ansicht = inject(StudioAnsicht).ansicht;

  /** Wo die Sperre gepflegt wird — im Arbeitsbereich, der gerade offen ist (Review PR #18). */
  lockLink(lock: AgentToolLock): string | null {
    return lockLink(lock, this.ansicht());
  }

  private loaded = false;

  constructor() {
    effect(() => {
      if (this.open()) untracked(() => this.ensureLoaded());
    });
  }

  onToggle(event: Event): void {
    if ((event.target as HTMLDetailsElement).open) this.ensureLoaded();
  }

  schalter(tool: AgentTool): Schalter | null {
    return schalterFuer(tool, this.reg.servers());
  }

  /** Woher das Werkzeug kommt — Art, Server und Host; ein fremdes nennt seinen Server auch,
   *  solange die Liste lädt. */
  herkunft(tool: AgentTool): Herkunft {
    return herkunftVon(tool, this.reg.servers());
  }

  serverZeile(h: Herkunft): string {
    return [h.server, h.host].filter((teil) => teil !== '').join(' · ');
  }

  /** „fest“ nur, wo es stimmt: ohne Server-Liste weiß die Seite nicht, was schaltbar ist. */
  ohneSchalter(tool: AgentTool): string {
    if (tool.kind !== 'virtual' && this.reg.loading()) return this.t('agentTools.schalter.laedt');
    if (tool.kind !== 'virtual' && this.reg.loadError()) {
      return this.t('agentTools.schalter.unbekannt');
    }
    return this.t('agentTools.schalter.fest');
  }

  /** Nach einem Konflikt: Server-Liste und Tabelle — die zeigt, was ein Zug jetzt bekommt. */
  neuLaden(): void {
    void this.reg.load();
    void this.list.reload();
  }

  /** Bietet der Chatbot das Werkzeug laut (bearbeiteter) Server-Liste an? */
  an(schalter: Schalter): boolean {
    const server = this.reg.servers()[schalter.index];
    return !!server && this.reg.isSwitchedOn(server, schalter.name, schalter.liste ?? 'aus');
  }

  /** Teil B: ein schreibendes unbekanntes Werkzeug fragt vor dem Einschalten nach; abgelehnt
   *  springt der Haken zurück. */
  setze(schalter: Schalter, an: boolean, feld?: HTMLInputElement): void {
    if (an && schalter.liste === 'an' && !window.confirm(this.t('agentTools.warn.schreibendEin'))) {
      if (feld) feld.checked = false;
      return;
    }
    this.reg.setSwitchedOn(schalter.index, schalter.name, an, schalter.liste ?? 'aus');
  }

  /** Teil B: was ein schreibendes Werkzeug des Hauptservers tut — eine Zeile unter der
   *  Beschreibung. */
  schreibHinweis(tool: AgentTool): string {
    const art = this.t(tool.destructive ? 'agentTools.writes.destructive' : 'agentTools.writes');
    const weg = this.t(tool.two_step ? 'agentTools.writes.twoStep' : 'agentTools.writes.ownStep');
    return `${art} · ${weg}`;
  }

  /** W1: Box und Ergebnis fragen vor dem Abschalten nach; abgelehnt springt der Haken zurück. */
  async eingebautSetzen(tool: AgentTool, an: boolean, feld: HTMLInputElement): Promise<void> {
    if (!an && tool.switch_warn && !window.confirm(this.t(`agentTools.warn.${tool.name}`))) {
      feld.checked = true;
      return;
    }
    // Review W1, MINOR 2: nach einem Fehler zeigt der Haken wieder den gespeicherten Stand —
    // `[checked]` allein schriebe ihn nicht zurück, die Zeile bleibt dieselbe (gleicher Wert)
    if (!(await this.eingebaut.setze(tool.name, an))) feld.checked = !an;
    await this.list.reload();
  }

  /** W4: Aufrufe der letzten 30 Tage; „nie“ für ein angebotenes ohne Aufruf. */
  genutzt(tool: AgentTool): string {
    if (!this.nutzung.value()) return '–';
    const n = this.aufrufe().get(tool.name) ?? 0;
    if (n > 0) return String(n);
    return tool.offered ? this.t('agentTools.nie') : '0';
  }

  /** W2: das Eingabeschema lesbar eingerückt. */
  schema(tool: AgentTool): string {
    return tool.parameters ? JSON.stringify(tool.parameters, null, 2) : '';
  }

  /** Speichern, danach die Tabelle neu: was ein Zug bekommt, hat sich womöglich geändert. */
  async speichern(force = false): Promise<void> {
    await this.reg.save(force);
    if (!this.reg.dirty()) void this.list.reload();
    // R3-g (WCAG 2.4.3): die Knöpfe sind gesperrt — der Fokus fiele sonst auf body; nach einem
    // Fehler auf die Meldung (die Statuszeile bliebe leer, Querschnitts-Review Befund 3)
    this.fokusNachSpeichern(this.reg.saveError() ? '.at-speicherfehler' : '.cs-status');
  }

  setFilter(teil: Partial<ToolFilter>): void {
    this.filter.update((f) => ({ ...f, ...teil }));
  }

  /** „Alle Server zeigen“: auch `?server=` weg, sonst filterte ein Neuladen wieder. */
  alleServer(): void {
    this.setFilter({ server: '' });
    void this.router.navigate([], { queryParams: { server: null },
      queryParamsHandling: 'merge', replaceUrl: true });
  }

  lockText(lock: AgentToolLock): string {
    return lockText(lock, this.lang);
  }

  groupLabel(kind: string): string {
    const key = GROUP_KEYS.get(kind);
    return key ? this.t(key) : kind;
  }

  groupHint(kind: string): string {
    const key = GROUP_KEYS.get(kind);
    return key ? this.t(`${key}.hint`) : '';
  }

  pageLabel(slug: string): string {
    const view = STUDIO_VIEWS.find((v) => v.slug === slug);
    return this.t('agentTools.pageLink', { page: view ? this.t(view.labelKey) : slug });
  }

  private ensureLoaded(): void {
    if (this.loaded) return;
    this.loaded = true;
    void this.list.reload();
    void this.reg.load();
    void this.nutzung.reload();
  }
}
