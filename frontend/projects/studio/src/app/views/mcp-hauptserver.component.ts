/**
 * Plan 2026-12-09, S12: was nur der Hauptserver im Eintrag unter „Wissen → MCP-Server“ trägt —
 * seine Rolle, die erkannte Art des Servers (fest einstellbar unter „Erweitert“), seine Rechte,
 * der Verweis auf seine Werkzeuge und (aufgeklappt) Stand und Neuabruf der Werkzeugliste.
 * Adresse, Name und Schalter stehen in der Zeile darüber wie bei jedem Server.
 */
import {
  ChangeDetectionStrategy, Component, computed, effect, inject, input, output, signal, untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';

import { AgentCenterApi } from '../core/agent-center-api.service';
import { AsyncData } from '../core/async-data';
import { type McpServer, PRIMAER_ID } from '../core/mcp-registry-store';
import { StudioLanguageService } from '../i18n/studio-language.service';
import { McpServerStatusComponent } from './mcp-server-status.component';

/** Die Arten, die der Eintrag `vertrag` nennen darf (wie `config_loader/mcp._VERTRAEGE`). */
const ARTEN = ['wlo-1.8', 'core'] as const;

/** Gibt der Betrieb nichts Festes vor, ist „Vorgabe“ dasselbe wie „automatisch“. */
function istAuto(vertrag: string | undefined): boolean {
  return !vertrag || vertrag === 'auto';
}

@Component({
  selector: 'studio-mcp-hauptserver',
  imports: [RouterLink, McpServerStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './mcp-hauptserver.component.html',
  styleUrl: './mcp-hauptserver.component.scss',
})
export class McpHauptserverComponent {
  private readonly api = inject(AgentCenterApi);
  protected readonly t = inject(StudioLanguageService).t;

  readonly server = input.required<McpServer>();
  /** Fortlaufende Nummer der Zeile — für eindeutige Kennungen der Felder. */
  readonly index = input.required<number>();
  /** Gespeicherte Fassung der Liste — ändert sie sich, lädt die erkannte Art neu (Review 10.12. 2). */
  readonly fassung = input<number | null>(null);
  readonly vertragChange = output<string>();

  readonly primaerId = PRIMAER_ID;
  /** Der Stand lädt erst beim ersten Aufklappen (er fragt den Server). */
  readonly standOffen = signal(false);
  /** Welche Art gerade gilt — liest nur den Stand des Chatbots, fragt den Server nicht. */
  readonly status = new AsyncData(() => this.api.mcpStatus(), this.t);

  /** Die Auswahl: leer (Vorgabe) zuerst; „automatisch“ eigens nur, wenn der Betrieb etwas
   *  Festes vorgibt oder es so gespeichert ist. */
  readonly optionen = computed(() => {
    const s = this.server();
    const auto = !istAuto(s.vertrag_vorgabe) || s.vertrag === 'auto';
    return [
      { wert: '', text: this.vorgabeText() },
      ...(auto ? [{ wert: 'auto', text: this.t('mcp.hauptserver.artAuto') }] : []),
      ...ARTEN.map((art) => ({ wert: art, text: this.artName(art) })),
    ];
  });

  /** Fest eingestellt → „Erweitert“ steht offen, damit die Festlegung sichtbar bleibt. */
  readonly festgelegt = computed(() => !!this.server().vertrag);

  readonly erkannt = computed(() => {
    if (this.status.error()) return this.t('mcp.hauptserver.artFehler');
    const info = this.status.value();
    if (!info) return this.t('mcp.hauptserver.ermitteln');
    if (!info.known && info.contract === 'auto') return this.t('mcp.hauptserver.unerkannt');
    const art = this.artName(info.line);
    return this.t(info.contract === 'auto' ? 'mcp.hauptserver.erkannt' : 'mcp.hauptserver.fest',
      { art });
  });

  /** Auswertung 10.12.: fest eingestellte Art, die nicht zum gemeldeten Server passt — dann
   *  übersetzt der Chatbot jeden Werkzeugnamen falsch, und das Modell bekommt keine Werkzeuge. */
  readonly widerspruch = computed(() => {
    const info = this.status.value();
    if (!info || info.contract === 'auto' || !info.detected_line
      || info.detected_line === info.contract) return null;
    return this.t('mcp.hauptserver.widerspruch',
      { fest: this.artName(info.contract), erkannt: this.artName(info.detected_line) });
  });

  constructor() {
    effect(() => {
      this.fassung();
      untracked(() => void this.status.reload());
    });
  }

  artName(art: string): string {
    const key = `mcp.hauptserver.art.${art}`;
    const text = this.t(key);
    return text === key ? art : text;
  }

  private vorgabeText(): string {
    const vorgabe = this.server().vertrag_vorgabe;
    return istAuto(vorgabe)
      ? this.t('mcp.hauptserver.artAutoEmpfohlen')
      : this.t('mcp.hauptserver.artVorgabe', { art: this.artName(vorgabe ?? '') });
  }

  onStandToggle(event: Event): void {
    if ((event.target as HTMLDetailsElement).open) this.standOffen.set(true);
  }
}
