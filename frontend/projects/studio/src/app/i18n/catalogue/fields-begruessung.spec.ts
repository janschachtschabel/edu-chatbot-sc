import { describe, expect, it } from 'vitest';

import { FIELDS_BEGRUESSUNG } from './fields-begruessung';

/**
 * Review R5b-5 (Plan 2026-12-11, Tour-Rückbau): die Hilfetexte der Start-Chips und Seiten-Pills
 * nennen alle Bedingungen, unter denen ein Ablauf-Chip erscheint (`domain/startchips.py`), und
 * sprechen die Arten mit den Klartexten der Auswahl an — nicht mit Rohwerten wie „ablauf“.
 */
describe('Hilfetexte Begrüßung und Kontext-Aktionen', () => {
  const de = FIELDS_BEGRUESSUNG.de as Record<string, string>;
  const en = FIELDS_BEGRUESSUNG.en as Record<string, string>;

  it('eine Pill ohne Art fällt weg — der Satz steht am Feld „Art“', () => {
    expect(de['feld.ContextPill.kind.hint']).toContain('Ohne Art fällt die Pill weg.');
    expect(en['feld.ContextPill.kind.hint']).toContain('Without a kind the pill is dropped.');
  });

  for (const feld of ['feld.StartChip.ablauf.hint', 'feld.ContextPill.ablauf.hint']) {
    it(`${feld}: nennt jede Bedingung für den Chip`, () => {
      for (const teil of ['eingeschaltet', 'Knopf', 'KI', 'Seite', 'Pflichtfelder',
                          'Voraussetzung', 'Anmeldung', 'ausgeschaltet']) {
        expect(de[feld]).toContain(teil);
      }
      for (const teil of ['switched on', 'button', 'AI', 'page', 'required fields',
                          'precondition', 'sign-in', 'switched off']) {
        expect(en[feld]).toContain(teil);
      }
    });
  }

  it('nennt die Arten mit dem Klartext der Auswahl, nicht mit dem Rohwert', () => {
    const felder = ['feld.StartChip.ablauf.hint', 'feld.ContextPill.ablauf.hint',
                    'feld.ContextPill.kind.hint', 'feld.ContextPill.action.hint',
                    'feld.ContextPill.label.hint', 'feld.ContextPill.label_en.hint',
                    'feld.StartChip.label.hint', 'feld.StartChip.label_en.hint',
                    'feld.StartChip.kind.hint', 'feld.WelcomeBlock.start_chips.hint',
                    'feld.ContextActionsBlock.report_url.hint', 'feld.ContextPill.url.hint'];
    // Rohwerte der Auswahl „Art“ als ganzes Wort (die Aktionskennungen wie browse_collection
    // bleiben: sie sind die Klartexte ihrer eigenen Auswahl)
    const roh = /\b(text|action|report|ablauf)\b/;
    for (const feld of felder) {
      expect(de[feld], feld).not.toMatch(roh);
      expect(en[feld], feld).not.toMatch(/\bablauf\b|kind (text|action|report|workflow)\b/);
    }
    expect(de['feld.StartChip.ablauf.hint']).toContain('„Ablauf starten“');
    expect(en['feld.StartChip.ablauf.hint']).toContain('“Start workflow”');
  });
});
