/**
 * Der angebundene Haupt-MCP-Server auf der Seite „Werkzeuge“ (Plan 2026-12-09, Werkzeugverwaltung).
 *
 * Zeigt, mit welchem Server der Chatbot spricht (Adresse, Linie, Stand der Werkzeugliste, was
 * vom Katalog fehlt), holt die Liste auf Knopfdruck neu und nennt den Unterschied. Die Schritte
 * zum Austausch stehen darunter — die Adresse selbst ist bewusst keine Studio-Einstellung
 * (Zugangsblöcke gehen an diese Adresse).
 */
import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';

import type { McpServerInfo, ToolRefresh } from '../core/agent-center-api.service';
import { AgentCenterApi } from '../core/agent-center-api.service';
import { StudioLanguageService } from '../i18n/studio-language.service';

@Component({
  selector: 'studio-mcp-server-status',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './mcp-server-status.component.html',
  styleUrl: './mcp-server-status.component.scss',
})
export class McpServerStatusComponent {
  private readonly api = inject(AgentCenterApi);
  private readonly lang = inject(StudioLanguageService);
  protected readonly t = this.lang.t;

  readonly server = input.required<McpServerInfo>();
  /** Nach einem Neuabruf: die Tabelle darüber neu laden. */
  readonly refreshed = output<void>();

  readonly busy = signal(false);
  readonly result = signal<ToolRefresh | null>(null);
  readonly error = signal<string | null>(null);

  readonly helpSteps = ['1', '2', '3', '4', '5'];

  lineText(line: string): string {
    const key = `mcpStatus.line.${line}`;
    const text = this.t(key);
    return text === key ? line : text;
  }

  contractText(contract: string): string {
    return contract === 'auto'
      ? this.t('mcpStatus.contract.auto')
      : this.t('mcpStatus.contract.fixed', { value: contract });
  }

  fetchedText(info: McpServerInfo): string {
    const zeit = info.fetched_at
      ? new Intl.DateTimeFormat(this.lang.i18n.locale(), { dateStyle: 'short', timeStyle: 'medium' })
        .format(new Date(info.fetched_at))
      : '';
    return this.t('mcpStatus.toolsKnown', { count: info.tool_count, time: zeit });
  }

  missingText(count: number): string {
    return this.lang.plural('mcpStatus.missing', count, {});
  }

  /** Der Unterschied als kurze Sätze; leer = keine Änderung. */
  changes(r: ToolRefresh): string[] {
    const saetze: string[] = [];
    if (r.added.length) saetze.push(this.t('mcpStatus.refreshAdded', { names: r.added.join(', ') }));
    if (r.removed.length) {
      saetze.push(this.t('mcpStatus.refreshRemoved', { names: r.removed.join(', ') }));
    }
    for (const c of r.changed) {
      const teile = [
        ...(c.added_params.length
          ? [this.t('mcpStatus.paramsAdded', { names: c.added_params.join(', ') })] : []),
        ...(c.removed_params.length
          ? [this.t('mcpStatus.paramsRemoved', { names: c.removed_params.join(', ') })] : []),
      ];
      saetze.push(this.t('mcpStatus.refreshChanged', { name: c.name, params: teile.join('; ') }));
    }
    return saetze;
  }

  async refresh(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.result.set(null);
    try {
      this.result.set(await this.api.refreshTools());
      this.refreshed.emit();
    } catch (err) {
      this.error.set(err instanceof Error ? err.message : String(err));
    } finally {
      this.busy.set(false);
    }
  }
}
