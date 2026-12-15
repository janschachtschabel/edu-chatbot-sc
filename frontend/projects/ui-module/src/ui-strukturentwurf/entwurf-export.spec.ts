import { describe, expect, it } from 'vitest';

import { alsJson, alsMarkdown, dateiname, DOKUMENTTYP, type EntwurfDaten } from './entwurf-export';

/** Paket U2-e (T-12): Herunterladen als JSON (`wlo.sammlungsstruktur@1`) und Markdown. */
const DATEN: EntwurfDaten = {
  titel: 'Optik', quelle: 'ki', fach: 'Physik', bildungsstufe: 'Sekundarstufe I',
  knoten: [
    { id: 'k1', titel: 'Licht', beschreibung: 'Wie Licht sich ausbreitet.', keywords: ['Strahl', 'Schatten'],
      kinder: [{ id: 'k1-1', titel: 'Quellen' }] },
    { id: 'k2', titel: 'Farben' },
  ],
};

const BESCHRIFTUNG = { fach: 'Fach', stufe: 'Bildungsstufe', schlagworte: 'Schlagworte' };

describe('entwurf-export', () => {
  it('JSON trägt den Dokumenttyp und die Struktur', () => {
    const json = JSON.parse(alsJson(DATEN));
    expect(json.typ).toBe(DOKUMENTTYP);
    expect(json.knoten[0].kinder[0].titel).toBe('Quellen');
    expect(json.fach).toBe('Physik');
  });

  it('Markdown ist eine eingerückte Liste mit Beschreibung und Schlagworten', () => {
    expect(alsMarkdown(DATEN, BESCHRIFTUNG)).toBe([
      '# Optik', '', 'Fach: Physik · Bildungsstufe: Sekundarstufe I', '',
      '- **Licht** — Wie Licht sich ausbreitet.',
      '  Schlagworte: Strahl, Schatten',
      '  - **Quellen**',
      '- **Farben**', '',
    ].join('\n'));
  });

  it('Dateinamen ohne Sonderzeichen', () => {
    expect(dateiname('Optik in Klasse 8!', 'json')).toBe('optik-in-klasse-8.json');
    expect(dateiname('Größen & Maße', 'md')).toBe('groessen-masse.md');
    expect(dateiname('  ', 'md')).toBe('entwurf.md');
  });
});

describe('entwurf-export — Review U2 (Befund 7, 13)', () => {
  it('Markdown: ein Zeilenumbruch beginnt keine Zeile, Auszeichnungen und HTML sind maskiert', () => {
    const md = alsMarkdown({ titel: 'T', quelle: 'ki', knoten: [
      { id: 'a', titel: '**fett**\n# Kopf', beschreibung: '<script>x</script>', keywords: ['a_b'] }] }, BESCHRIFTUNG);
    const zeilen = md.split('\n');
    expect(zeilen).toContain('- **\\*\\*fett\\*\\* # Kopf** — \\<script\\>x\\</script\\>');
    expect(zeilen).toContain('  Schlagworte: a\\_b');
    expect(zeilen.some((z) => z.startsWith('# Kopf'))).toBe(false);
  });

  it('JSON trägt „gekuerzt“', () => {
    expect(JSON.parse(alsJson({ ...DATEN, gekuerzt: true })).gekuerzt).toBe(true);
  });
});

describe('entwurf-export — Format v2 (Plan 2026-12-15, TE-4)', () => {
  it('JSON trägt beschreibung, rahmen, version und die Punktfelder — nie uebernahme und gelesen', () => {
    const json = JSON.parse(alsJson({
      ...DATEN, beschreibung: 'Ein Baum.', version: 'v2',
      rahmen: { fach_uri: ['http://w3id.org/openeduhub/vocabs/discipline/460'] },
      knoten: [{ id: 'k1', titel: 'Licht', kurztitel: 'Li', status: 'changed',
        rolle_uri: ['http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher'] }],
      uebernahme: { quelle: 'redaktion', zaehler: 4, hinweise: ['x'] },
      gelesen: [{ name: 'd', zeichen: 1, weg: 'ganz', anfang: '', abschnitte: [] }],
    }));
    expect(json).toMatchObject({ beschreibung: 'Ein Baum.', version: 'v2',
      rahmen: { fach_uri: ['http://w3id.org/openeduhub/vocabs/discipline/460'] } });
    expect(json.knoten[0]).toMatchObject({ kurztitel: 'Li', status: 'changed' });
    expect(json).not.toHaveProperty('uebernahme');
    expect(json).not.toHaveProperty('gelesen');
    expect(json.typ).toBe('wlo.sammlungsstruktur@1');      // vom Backend als Typ gelesen — bleibt
  });
});
