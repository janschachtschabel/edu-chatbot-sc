/**
 * Plan 2026-12-11 (W1): die Schalter der eingebauten Werkzeuge auf der Seite „Werkzeuge“.
 *
 * Sie schreiben `werkzeuge_aus` im Bereich `01-base/engine` — sofort beim Umlegen, nicht über den
 * Speichern-Knopf der Server-Liste (der gehört `werkzeuge_aus` der MCP-Server). Vor dem Schreiben
 * liest die Klasse den Bereich frisch und schreibt bedingt auf dessen Version: eine Änderung an
 * anderen Feldern der Engine-Seite geht so nie verloren, ein Rennen endet als Hinweis (409).
 */
import { signal } from '@angular/core';

import type { ConfigApi } from '../core/config-api.service';
import { saveCondition } from '../core/config-api.service';
import { describeApiError } from '../core/async-data';
import { StudioApiError } from '../core/studio-api-error';
import { werkzeugeAusNach } from './agent-tools';

export const ENGINE_BEREICH = '01-base/engine';

type Uebersetzen = (key: string, params?: Record<string, string | number>) => string;

export class EingebauteSchalter {
  readonly busy = signal(false);
  readonly status = signal('');
  readonly fehler = signal('');

  constructor(private readonly config: ConfigApi, private readonly t: Uebersetzen) {}

  /** Legt den Schalter um; `true`, wenn gespeichert. */
  async setze(name: string, an: boolean): Promise<boolean> {
    this.busy.set(true);
    this.status.set('');
    this.fehler.set('');
    try {
      const doc = await this.config.data(ENGINE_BEREICH);
      const bisher = Array.isArray(doc.data['werkzeuge_aus'])
        ? (doc.data['werkzeuge_aus'] as unknown[]).filter((n): n is string => typeof n === 'string')
        : [];
      await this.config.saveData(ENGINE_BEREICH,
        { ...doc.data, werkzeuge_aus: werkzeugeAusNach(bisher, name, an) },
        saveCondition(doc.version));
      this.status.set(this.t('agentTools.engineSaved'));
      return true;
    } catch (err) {
      this.fehler.set(err instanceof StudioApiError && err.status === 409
        ? this.t('agentTools.engineConflict') : describeApiError(err, this.t));
      return false;
    } finally {
      this.busy.set(false);
    }
  }
}
