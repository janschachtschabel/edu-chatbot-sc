import { describe, expect, it } from 'vitest';

import { alsJson, alsMarkdown, dateiname, DOKUMENTTYP, type EntwurfDaten } from './entwurf-export';

/** Paket U2-e (T-12): Herunterladen als JSON und Markdown. TV-5: der Baum v2 (`wlo.themenbaum@2`). */
const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
const LEHRER = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';
const DATEN: EntwurfDaten = {
  metadata: { title: 'Optik', generation: { frame: { discipline_uri: [PHYSIK] }, boerdi: { quelle: 'ki' } } },
  collection: [
    { key: 'k1', title: 'Licht', properties: { 'cm:description': ['Wie Licht sich ausbreitet.'],
      'cclom:general_keyword': ['Strahl', 'Schatten'] }, subcollections: [{ key: 'k1-1', title: 'Quellen' }] },
    { key: 'k2', title: 'Farben' },
  ],
};

const BESCHRIFTUNG = { fach: 'Fach', stufe: 'Bildungsstufe', rolle: 'Zielgruppe', schlagworte: 'Schlagworte' };

describe('entwurf-export', () => {
  it('JSON trägt den Dokumenttyp und den Baum v2', () => {
    const json = JSON.parse(alsJson(DATEN));
    expect(json.typ).toBe(DOKUMENTTYP);
    expect(DOKUMENTTYP).toBe('wlo.themenbaum@2');
    expect(json.collection[0].subcollections[0].title).toBe('Quellen');
    expect(json.metadata.generation.frame.discipline_uri).toEqual([PHYSIK]);
    expect(json.unassigned).toEqual([]);
  });

  it('Markdown ist eine eingerückte Liste mit Beschreibung und Schlagworten', () => {
    expect(alsMarkdown(DATEN, BESCHRIFTUNG, { fach: 'Physik', stufe: 'Sekundarstufe I' })).toBe([
      '# Optik', '', 'Fach: Physik · Bildungsstufe: Sekundarstufe I', '',
      '- **Licht** — Wie Licht sich ausbreitet.',
      '  Schlagworte: Strahl, Schatten',
      '  - **Quellen**',
      '- **Farben**', '',
    ].join('\n'));
  });

  it('MS-1: Markdown zeigt alle Werte — Zielgruppe im Kopf, eigene Werte am Punkt', () => {
    const md = alsMarkdown(DATEN, BESCHRIFTUNG, { fach: 'Physik, Chemie', stufe: 'Sekundarstufe I, Sekundarstufe II',
      rolle: 'Lehrer/in' }, (k) => (k.key === 'k2' ? 'Fach: Biologie, Chemie · Zielgruppe: Lerner/in' : ''));
    expect(md.split('\n')).toEqual([
      '# Optik', '',
      'Fach: Physik, Chemie · Bildungsstufe: Sekundarstufe I, Sekundarstufe II · Zielgruppe: Lehrer/in', '',
      '- **Licht** — Wie Licht sich ausbreitet.',
      '  Schlagworte: Strahl, Schatten',
      '  - **Quellen**',
      '- **Farben**',
      '  Fach: Biologie, Chemie · Zielgruppe: Lerner/in', '',
    ]);
    expect(JSON.parse(alsJson({ ...DATEN, metadata: { ...DATEN.metadata, generation: { frame: {
      discipline_uri: [PHYSIK, 'http://w3id.org/openeduhub/vocabs/discipline/100'], intended_end_user_role_uri: [LEHRER] } } } }))
      .metadata.generation.frame.discipline_uri).toHaveLength(2);
  });

  it('Markdown: ohne Rahmen die Freitexte der Chatbot-Angaben', () => {
    const md = alsMarkdown({ ...DATEN, metadata: { title: 'Optik', generation: { boerdi: { fach: 'Physik frei' } } } },
      BESCHRIFTUNG);
    expect(md.split('\n')[2]).toBe('Fach: Physik frei');
  });

  it('Markdown: Freitexte als Liste mit „, “ verbunden, auch die Zielgruppe (MS-Nachzug)', () => {
    const md = alsMarkdown({ ...DATEN, metadata: { title: 'Optik', generation: { boerdi: {
      fach: ['Physik', 'Chemie'], bildungsstufe: ['Sekundarstufe I', 'Sekundarstufe II'], zielgruppe: 'Lehrer/in' } } } },
    BESCHRIFTUNG);
    expect(md.split('\n')[2]).toBe('Fach: Physik, Chemie · Bildungsstufe: Sekundarstufe I, Sekundarstufe II · Zielgruppe: Lehrer/in');
  });

  it('Dateinamen ohne Sonderzeichen', () => {
    expect(dateiname('Optik in Klasse 8!', 'json')).toBe('optik-in-klasse-8.json');
    expect(dateiname('Größen & Maße', 'md')).toBe('groessen-masse.md');
    expect(dateiname('  ', 'md')).toBe('entwurf.md');
  });
});

describe('entwurf-export — Review U2 (Befund 7, 13)', () => {
  it('Markdown: ein Zeilenumbruch beginnt keine Zeile, Auszeichnungen und HTML sind maskiert', () => {
    const md = alsMarkdown({ metadata: { title: 'T' }, collection: [
      { key: 'a', title: '**fett**\n# Kopf', properties: { 'cm:description': ['<script>x</script>'],
        'cclom:general_keyword': ['a_b'] } }] }, BESCHRIFTUNG);
    const zeilen = md.split('\n');
    expect(zeilen).toContain('- **\\*\\*fett\\*\\* # Kopf** — \\<script\\>x\\</script\\>');
    expect(zeilen).toContain('  Schlagworte: a\\_b');
    expect(zeilen.some((z) => z.startsWith('# Kopf'))).toBe(false);
  });

  it('JSON trägt „gekuerzt“ unter den Chatbot-Angaben', () => {
    const json = JSON.parse(alsJson({ ...DATEN, metadata: { title: 'T', generation: { boerdi: { gekuerzt: true } } } }));
    expect(json.metadata.generation.boerdi.gekuerzt).toBe(true);
  });
});

describe('entwurf-export — Format v2 (Plan 2026-12-15, TE-4/TV-5)', () => {
  it('JSON trägt Beschreibung, Rahmen, Version und die Punktfelder — nie uebernahme und gelesen', () => {
    const json = JSON.parse(alsJson({
      metadata: { title: 'Optik', description: 'Ein Baum.', version: 'v2', generation: {
        frame: { discipline_uri: [PHYSIK] },
        boerdi: { quelle: 'ki', uebernahme: { quelle: 'redaktion', zaehler: 4, hinweise: ['x'] },
          gelesen: [{ name: 'd', zeichen: 1, weg: 'ganz', anfang: '', abschnitte: [] }] },
      } },
      collection: [{ key: 'k1', title: 'Licht', shorttitle: 'Li', nodeId: 'n-1', status: 'changed',
        properties: { 'ccm:educationalintendedenduserrole': [LEHRER] } }],
    }));
    expect(json.metadata).toMatchObject({ description: 'Ein Baum.', version: 'v2',
      generation: { frame: { discipline_uri: [PHYSIK] }, boerdi: { quelle: 'ki' } } });
    expect(json.collection[0]).toMatchObject({ shorttitle: 'Li', nodeId: 'n-1', status: 'changed',
      properties: { 'ccm:educationalintendedenduserrole': [LEHRER] } });
    expect(json.metadata.generation.boerdi).not.toHaveProperty('uebernahme');
    expect(json.metadata.generation.boerdi).not.toHaveProperty('gelesen');
    expect(json.typ).toBe('wlo.themenbaum@2');
  });
});
