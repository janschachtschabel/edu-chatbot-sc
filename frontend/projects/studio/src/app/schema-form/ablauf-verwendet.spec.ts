import { describe, expect, it } from 'vitest';

import { verwendetAus, verwendetLeer } from './ablauf-verwendet';

/**
 * Paket B (Plan 2026-11-20, Nachtrag): „Verwendet“ — welche Werkzeuge, UI-Module und Kestra-Flows
 * ein Ablauf einsetzt und in welchen Schritten, dazu die Seiten einer Führung. Aus dem offenen
 * Entwurf gerechnet, ohne Server.
 */
const ABLAUF = { schritte: [
  { id: 'frage', typ: 'modul', modul: 'ui_entscheidung' },
  { id: 'suche', typ: 'werkzeug', werkzeug: 'search_wlo_content' },
  { id: 'ki', typ: 'agent', agent: { werkzeuge: ['search_wlo_content', 'get_collection', 'get_collection'] } },
  { id: 'nochmal', typ: 'modul', modul: 'ui_entscheidung' },
  { id: 'upload', typ: 'modul', modul: 'ui_upload' },
  { id: 'schreiben', typ: 'auftrag', flow: 'wlo/node-metadata-write', repo_schreibt: true },
  { id: 'lesen', typ: 'auftrag', flow: 'wlo/themenbaum' },
  { id: 'text', typ: 'nachricht', werkzeug: 'liegt_noch_da', modul: 'auch' },
  { id: 'ende', typ: 'ende' },
] };

describe('verwendetAus', () => {
  const v = verwendetAus(ABLAUF);

  it('Werkzeuge aus Werkzeug-Schritten und KI-Abschnitten, je Schritt einmal, in der Reihenfolge des Ablaufs', () => {
    expect(v.werkzeuge).toEqual([
      { name: 'search_wlo_content', schreibt: false, schritte: [{ nr: 1, id: 'suche' }, { nr: 2, id: 'ki' }] },
      { name: 'get_collection', schreibt: false, schritte: [{ nr: 2, id: 'ki' }] },
    ]);
  });

  it('UI-Module nur aus Modul-Schritten', () => {
    expect(v.module.map((m) => [m.name, m.schritte.map((s) => s.id)])).toEqual([
      ['ui_entscheidung', ['frage', 'nochmal']], ['ui_upload', ['upload']]]);
  });

  it('Kestra-Flows mit dem vollen Namen; „schreibt“, sobald ein Schritt repo_schreibt trägt', () => {
    expect(v.flows.map((f) => [f.name, f.schreibt, f.schritte.map((s) => s.nr)])).toEqual([
      ['wlo/node-metadata-write', true, [5]], ['wlo/themenbaum', false, [6]]]);
  });

  it('ohne Seiten-Schritt keine Seiten; ein leerer oder kaputter Entwurf ist leer', () => {
    expect(v.seiten).toBeNull();
    expect(verwendetLeer(v)).toBe(false);
    for (const leer of [null, {}, { schritte: 'x' }, { schritte: [{ id: 'a', typ: 'nachricht' }, 7] }]) {
      expect(verwendetLeer(verwendetAus(leer))).toBe(true);
    }
  });
});

describe('verwendetAus — Seiten einer Führung', () => {
  it('zählt die Seiten-Schritte und nennt die Rechner ihrer Adressen', () => {
    const v = verwendetAus({ schritte: [
      { id: 'a', typ: 'seite', url: 'https://wp-test.wirlernenonline.de/home/' },
      { id: 'b', typ: 'seite', url: 'https://wp-test.wirlernenonline.de/mitmachen/' },
      { id: 'c', typ: 'seite', url: 'https://suche.wirlernenonline.de/' },
      { id: 'd', typ: 'nachricht' },
    ] });
    expect(v.seiten).toEqual({
      schritte: [{ nr: 0, id: 'a' }, { nr: 1, id: 'b' }, { nr: 2, id: 'c' }],
      hosts: ['wp-test.wirlernenonline.de', 'suche.wirlernenonline.de'],
    });
    expect(verwendetLeer(v)).toBe(false);
  });

  it('ein Pfad oder eine fehlende Adresse zählt als Seite, nennt aber keinen Rechner', () => {
    // Plan §6: jeder Seiten-Schritt trägt die volle Adresse; Pfade bleiben für die Einbettung
    const schritte = [{ id: 'a', typ: 'seite', url: '/home/' }, { id: 'b', typ: 'seite' },
      { id: 'c', typ: 'seite', url: 'https://' }];
    expect(verwendetAus({ schritte }).seiten).toEqual({
      schritte: [{ nr: 0, id: 'a' }, { nr: 1, id: 'b' }, { nr: 2, id: 'c' }], hosts: [] });
  });
});

describe('verwendetAus — Befund 6: ein UI-Modul unter den Werkzeugen der KI ist ein UI-Modul', () => {
  const ablauf = { schritte: [
    { id: 'frage', typ: 'modul', modul: 'ui_entscheidung' },
    { id: 'ki', typ: 'agent', agent: { werkzeuge: ['search_wlo_content', 'ui_entscheidung', 'linkbox'] } },
  ] };

  it('mit geladenem Katalog entscheidet er: das Modul steht EINMAL da, mit beiden Schritten und seinem Titel', () => {
    const module = new Map([['ui_entscheidung', 'Entscheidung'], ['linkbox', '']]);
    const v = verwendetAus(ablauf, module);
    expect(v.werkzeuge.map((w) => w.name)).toEqual(['search_wlo_content']);
    expect(v.module).toEqual([
      { name: 'ui_entscheidung', titel: 'Entscheidung', schreibt: false, schritte: [{ nr: 0, id: 'frage' }, { nr: 1, id: 'ki' }] },
      // im Katalog, auch ohne die Vorsilbe `ui_` — ohne Titel bleibt der Name
      { name: 'linkbox', schreibt: false, schritte: [{ nr: 1, id: 'ki' }] },
    ]);
  });

  it('ohne Katalog (nicht geladen) gilt die Vorsilbe `ui_`', () => {
    const v = verwendetAus(ablauf);
    expect(v.werkzeuge.map((w) => w.name)).toEqual(['search_wlo_content', 'linkbox']);
    expect(v.module.map((m) => [m.name, m.schritte.map((s) => s.id)])).toEqual([['ui_entscheidung', ['frage', 'ki']]]);
  });
});
