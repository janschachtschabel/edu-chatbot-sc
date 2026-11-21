import { describe, expect, it } from 'vitest';

import { ABLAEUFE_SEITE } from './ablaeufe-seite';
import { FIELDS_ABLAEUFE } from './fields-ablaeufe';

/**
 * Review der Pakete F und G (Plan 2026-11-20): der Hinweis am Feld „Davon: schreiben ins
 * Repository“ der Kestra-Freigabe sagt, was die Kennzeichnung ist — und was nicht.
 */
describe('ablaeufe-seite — Hinweis zur Kennzeichnung „schreibt ins Repository“ (Review F/G)', () => {
  const hinweis = (sprache: 'de' | 'en') =>
    ABLAEUFE_SEITE[sprache]['feld.KestraFlowsSettings.schreibende_flows.hint'];

  // G3: die Kennzeichnung ist eine Angabe der Redaktion — der Chatbot sieht nicht in den Flow
  it('sagt, dass die Kennzeichnung nichts freigibt und ein fehlender Eintrag ohne Freigabe startet', () => {
    expect(hinweis('de')).toContain('Die Kennzeichnung gibt nichts frei');
    expect(hinweis('de')).toContain('startet ohne Freigabe');
    expect(hinweis('en')).toContain('Marking a flow enables nothing');
    expect(hinweis('en')).toContain('starts without approval');
  });

  // G2: eine Anlage, die nur über die Umgebung freigibt, kennzeichnet aus deren Flows
  it('nennt die Regel bei leerer Liste: die Freigabe des Servers', () => {
    for (const sprache of ['de', 'en'] as const) {
      expect(hinweis(sprache)).toContain('B_API_JOBS_FLOWS');
    }
    expect(hinweis('de')).toContain('ist sie leer');
    expect(hinweis('en')).toContain('if it is empty');
  });

  // G5: ein Wort („Repository“), und der Vermerk am Schritt mit seiner Beschriftung
  it('nennt den Vermerk am Schritt mit dessen Beschriftung', () => {
    expect(hinweis('de')).toContain(`„${FIELDS_ABLAEUFE.de['feld.Schritt.repo_schreibt.label']}“`);
    expect(hinweis('en')).toContain(`“${FIELDS_ABLAEUFE.en['feld.Schritt.repo_schreibt.label']}”`);
    expect(hinweis('de')).not.toContain('Repositorium');
  });
});
