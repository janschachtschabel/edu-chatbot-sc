import { describe, expect, it } from 'vitest';

import { FIELDS_TOUR } from './fields-tour';

/**
 * F0/A-Review (Plan 2026-11-20, Befund 7): der Hilfetext von „Tour aktiv“ sagte, ein Ablauf mit
 * Tour-Chip ersetze die Web-Tour „in jedem Fall“. Das stimmt nicht (`graph/nodes/tour.py`,
 * `ausloeser.ersetzt_tour`): eine laufende Tour läuft zu Ende, wer den Ablauf nicht starten kann,
 * bekommt die Tour, und getippte Bitten gehen nur an den Ablauf, wenn er sie als Wendung trägt.
 */
describe('Hilfetext „Tour aktiv“', () => {
  const de = (FIELDS_TOUR.de as Record<string, string>)['feld.WebsiteTourBlock.enabled.hint'];
  const en = (FIELDS_TOUR.en as Record<string, string>)['feld.WebsiteTourBlock.enabled.hint'];

  it('verspricht kein „in jedem Fall“', () => {
    expect(de).not.toContain('in jedem Fall');
    expect(en).not.toContain('in any case');
  });

  it('nennt die drei Ausnahmen', () => {
    expect(de).toContain('läuft zu Ende');
    expect(de).toContain('nicht starten kann');
    expect(de).toContain('eigene Wendung');
    expect(en).toContain('finishes');
    expect(en).toContain('cannot start');
    expect(en).toContain('own phrase');
  });

  it('verweist für den Stand auf die Liste der Abläufe', () => {
    expect(de).toContain('Abläufe → Liste zeigt, welche Führung gilt');
    expect(en).toContain('Workflows → the list shows which tour applies');
  });
});
