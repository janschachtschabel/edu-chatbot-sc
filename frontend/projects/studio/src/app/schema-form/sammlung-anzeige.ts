/**
 * Paket E (Plan 2026-11-20): was eine Liste oder Map über sich zeigt — ihr Leerzustand und ob sie
 * ein Text je Sprache ist. Wie `ListItems` und `MapEntries` aus `SchemaFieldComponent` gelöst: die
 * Komponente rendert und rekursiert, die Regeln der Anzeige stehen hier (`leer-stand.ts`,
 * `sprach-map.ts`).
 */
import { computed } from '@angular/core';

import type { StudioLanguageService } from '../i18n/studio-language.service';
import type { ValuePath } from './form-value';
import { sammlungsStand, standText } from './leer-stand';
import type { SchemaField } from './schema-to-fields';
import { istSprachMap } from './sprach-map';

/** Was die Anzeige von ihrem Feld liest — `SchemaFieldComponent` erfüllt es. */
export interface SammlungHost {
  readonly field: () => SchemaField;
  readonly path: () => ValuePath;
  /** Der gespeicherte Wert … */
  readonly value: () => unknown;
  /** … und der angezeigte (fehlt der Schlüssel: die Vorgabe des Schemas). */
  readonly wert: () => unknown;
}

export class SammlungsAnzeige {
  /** Eine Map Sprache → Text (`x-sprachen`): feste Zeilen statt Schlüssel │ Wert. Allein aus dem
   *  Schema — ohne Vermutung und ohne Gedächtnis (Review Studio, Befund 8). */
  readonly sprachMap = computed(() => istSprachMap(this.host.field()));

  /** Wie es um die Liste oder Map steht; eine Sprach-Map zeigt ihre Zeilen immer. */
  private readonly stand = computed(
    () => (this.sprachMap() ? null : sammlungsStand(this.host.field(), this.host.value())));

  /** Der Zähler in der Legende — nur, wo es etwas zu zählen gibt („(0)“ las sich wie gesetzt). Eine
   *  Liste mit Vorgabe, ausdrücklich geleert, behält ihn: dort heißt 0 „keine“. */
  readonly zaehler = computed(() => {
    const stand = this.stand();
    return stand?.art === 'anzahl' ? stand.anzahl : stand?.art === 'leer' ? 0 : null;
  });

  /** Die kurze Zeile in der leeren Sammlung. Bei „es gilt die Vorgabe“ sagt es schon die Zeile mit
   *  dem Knopf „Vorgabe wiederherstellen“. */
  readonly leerText = computed(() => {
    const stand = this.stand();
    if (!stand || stand.art === 'anzahl' || stand.art === 'vorgabe') return null;
    return stand.art === 'leer' ? this.lang.t('schemaField.emptyList') : standText(stand, this.lang);
  });

  /** Solange nichts eingetragen ist, wartet der Hilfetext hinter „Wozu dient das?“. */
  readonly hinweisZu = computed(() => {
    const stand = this.stand();
    return stand !== null && stand.art !== 'anzahl';
  });

  constructor(
    private readonly host: SammlungHost,
    private readonly lang: Pick<StudioLanguageService, 't' | 'plural'>,
  ) {}
}
