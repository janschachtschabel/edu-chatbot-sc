import { describe, expect, it } from 'vitest';

import { kurzText, schrittAnhang } from './ablauf-schritt';

/**
 * Paket B/D (Plan 2026-11-20): was an einem Schritt hängt (Werkzeug, UI-Modul, Kestra-Flow, die
 * Werkzeuge eines KI-Abschnitts, die Zielseite) und sein Kurztext — für Ablaufbild, Schrittfolge und
 * die Liste der Schritte.
 */
describe('schrittAnhang', () => {
  it('Werkzeug, Modul und Flow je nach Art des Schritts', () => {
    expect(schrittAnhang({ typ: 'werkzeug', werkzeug: 'search_wlo_content' }))
      .toEqual({ art: 'werkzeug', name: 'search_wlo_content', voll: 'search_wlo_content' });
    expect(schrittAnhang({ typ: 'modul', modul: 'ui_entscheidung' }))
      .toEqual({ art: 'modul', name: 'ui_entscheidung', voll: 'ui_entscheidung' });
  });

  it('der Flow kurz: der Teil nach dem letzten Schrägstrich; „schreibt“ aus repo_schreibt', () => {
    expect(schrittAnhang({ typ: 'auftrag', flow: 'wlo/prod/node-metadata-write', repo_schreibt: true }))
      .toEqual({ art: 'flow', name: 'node-metadata-write', voll: 'wlo/prod/node-metadata-write', schreibt: true });
    expect(schrittAnhang({ typ: 'auftrag', flow: 'themenbaum' }))
      .toEqual({ art: 'flow', name: 'themenbaum', voll: 'themenbaum' });
  });

  it('der KI-Abschnitt trägt seine Werkzeuge — auch keine', () => {
    expect(schrittAnhang({ typ: 'agent', agent: { werkzeuge: ['a', 'b', 7] } }))
      .toEqual({ art: 'ki', name: '', voll: 'a, b', werkzeuge: ['a', 'b'] });
    expect(schrittAnhang({ typ: 'agent' })).toEqual({ art: 'ki', name: '', voll: '', werkzeuge: [] });
  });

  it('die Seite: ein Pfad bleibt, eine volle Adresse zeigt kurz ihren Pfad', () => {
    expect(schrittAnhang({ typ: 'seite', url: '/home/redaktionen/' }))
      .toEqual({ art: 'seite', name: '/home/redaktionen/', voll: '/home/redaktionen/' });
    expect(schrittAnhang({ typ: 'seite', url: 'https://wp-test.wirlernenonline.de/mitmachen/?a=1' }))
      .toEqual({ art: 'seite', name: '/mitmachen/?a=1', voll: 'https://wp-test.wirlernenonline.de/mitmachen/?a=1' });
    // ohne Pfad sagt der Rechner mehr als „/“
    expect(schrittAnhang({ typ: 'seite', url: 'https://wirlernenonline.de/' })?.name).toBe('wirlernenonline.de');
  });

  it('nichts, wo nichts hängt — und ein Wert einer anderen Art zählt nicht', () => {
    expect(schrittAnhang({ typ: 'nachricht', werkzeug: 'liegt_noch_da' })).toBeNull();
    expect(schrittAnhang({ typ: 'werkzeug' })).toBeNull();
    expect(schrittAnhang({ typ: 'seite', url: '' })).toBeNull();
    expect(schrittAnhang(null)).toBeNull();
    expect(schrittAnhang(['x'])).toBeNull();
  });
});

describe('kurzText', () => {
  it('die ersten Wörter des deutschen Texts, Umbrüche geglättet', () => {
    expect(kurzText({ text: { de: 'Worum soll es\n\ngehen?', en: 'What is it about?' } }))
      .toBe('Worum soll es gehen?');
  });

  it('kürzt an der Wortgrenze mit Auslassung', () => {
    const lang = 'Welche Grundlage möchtest du für den Themenbaum nutzen — ein Thema, ein Dokument oder Ordner?';
    const kurz = kurzText({ text: { de: lang } });
    expect(kurz.endsWith('…')).toBe(true);
    expect(kurz.length).toBeLessThanOrEqual(61);
    expect(lang.startsWith(kurz.slice(0, -1).trimEnd())).toBe(true);
    expect(kurz).not.toMatch(/\s…$/);
  });

  it('ohne Deutsch die erste Sprache; ein Text als Zeichenkette; sonst leer', () => {
    expect(kurzText({ text: { en: 'Only English' } })).toBe('Only English');
    expect(kurzText({ text: 'Schlicht' })).toBe('Schlicht');
    expect(kurzText({ text: null })).toBe('');
    expect(kurzText({})).toBe('');
    expect(kurzText('x')).toBe('');
  });
});
