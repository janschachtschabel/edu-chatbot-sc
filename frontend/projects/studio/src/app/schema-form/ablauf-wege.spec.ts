import { describe, expect, it } from 'vitest';

import { bildAus, KASTEN_B, KASTEN_H, masse, schriftFaktor, wegeVon } from './ablauf-bild';
import { schrittFolge } from './ablauf-folge';
import { zielPlan } from './ablauf-wege';

/**
 * Bild-Nachtrag (Plan 2026-11-20): das Bild zeichnet in der Grundansicht nur den geraden Weg zum
 * nächsten Schritt. Wohin ein Schritt sonst führt, steht als Ziel IM Kasten; wie viele Schritte
 * hierher springen, als Zahl. Bögen gibt es nur für EINEN Schritt (`wegeVon`) — oder für alle, wenn
 * die Redaktion es so einstellt.
 */
const ABLAUF = { schritte: [
  { id: 'start', typ: 'werkzeug', werkzeug: 'w', bei_fehler: 'hilfe' },
  { id: 'frage', typ: 'nachricht', optionen: [
    { id: 'a', label: { de: 'Ja' }, ziel: 'weg_a' },
    { id: 'b', label: { de: 'Nein' }, ziel: 'ende' },
    { id: 'c', label: { de: 'Vielleicht' }, ziel: 'weg_a' }],
    freitext: { ziel: 'ende', schreibt: 'x' } },
  { id: 'weg_a', typ: 'nachricht', weiter: 'gibtsnicht' },
  { id: 'hilfe', typ: 'nachricht', optionen: [{ id: 'z', label: { de: 'Zurück' }, ziel: 'frage' }] },
  { id: 'ende', typ: 'ende' },
] };

describe('bildAus — Ziele im Kasten statt Bögen', () => {
  const bild = bildAus(schrittFolge(ABLAUF));
  const [start, frage, wegA, hilfe, ende] = bild.kaesten;

  it('gerade ist der Weg zum folgenden Schritt — auch wenn eine Wahl dorthin führt, und nur einmal', () => {
    const gerade = bild.linien.filter((l) => l.gerade).map((l) => [l.von, l.nach]);
    // start → frage (regulär), frage → weg_a (zwei Schnellantworten, EINE Linie), hilfe → ende? nein: Wahl → frage
    expect(gerade).toEqual([[0, 1], [1, 2]]);
  });

  it('je Ziel ein Eintrag: gleiche Ziele zusammengefasst, der gerade Weg fehlt, „bei Fehler“ zuletzt', () => {
    expect(start.ziele.map((z) => [z.ziel, z.nach, z.fehler])).toEqual([['hilfe', 3, true]]);
    // frage: weg_a ist der folgende Schritt (gerade) — als Ziel bleibt nur „ende“, mit beiden Wegen
    expect(frage.ziele.map((z) => [z.ziel, z.nach, z.fehler])).toEqual([['ende', 4, false]]);
    expect(frage.ziele[0].wege.map((w) => [w.art, w.beschriftung])).toEqual([['wahl', 'Nein'], ['freitext', '']]);
    expect(frage.naechster?.wege.map((w) => w.beschriftung)).toEqual(['Ja', 'Vielleicht']);
    expect(start.naechster?.ziel).toBe('frage');
    expect(ende.ziele).toEqual([]);
    expect(ende.naechster).toBeNull();
  });

  it('ein Ziel, das es nicht gibt, steht da — ohne Stelle', () => {
    expect(wegA.ziele.map((z) => [z.ziel, z.nach])).toEqual([['gibtsnicht', null]]);
    expect(wegA.unbekannt).toBe(true);
  });

  it('zählt je Kasten die Schritte, die hierher SPRINGEN (ohne den geraden Weg von oben)', () => {
    expect(bild.kaesten.map((k) => k.von)).toEqual([[], [3], [], [0], [1]]);
  });

  it('ein Schritt, den nur Sprünge erreichen, beginnt einen Zweig', () => {
    // weg_a folgt gerade auf frage; hilfe und ende erreicht nur ein Sprung; der erste Schritt nie
    expect(bild.kaesten.map((k) => k.zweig)).toEqual([false, false, false, true, true]);
    // vor einem Zweig ist der Abstand größer als sonst
    const abstand = (oben: typeof start, unten: typeof start) => unten.y - (oben.y + oben.hoehe);
    expect(abstand(wegA, hilfe)).toBeGreaterThan(abstand(start, frage));
  });

  it('ein Kasten mit Zielen ist höher; die Kästen überdecken sich nicht', () => {
    expect(ende.hoehe).toBe(KASTEN_H);
    expect(frage.hoehe).toBeGreaterThan(KASTEN_H);
    for (let i = 1; i < bild.kaesten.length; i += 1) {
      expect(bild.kaesten[i].y).toBeGreaterThan(bild.kaesten[i - 1].y + bild.kaesten[i - 1].hoehe);
    }
    expect(bild.hoehe).toBeGreaterThanOrEqual(ende.y + ende.hoehe);
    expect(hilfe.ziele.length).toBe(1);
  });
});

describe('zielPlan — wie viele Ziele ein Kasten zeigt', () => {
  // U1 (Review Studio): je Ziel eine Zeile — „Ja → grundlage“ braucht die Breite des Kastens.
  it('bis drei Ziele steht alles da — je Ziel eine Zeile, Fehlerweg und „endet hier“ in eigenen', () => {
    expect(zielPlan(0, false, false)).toEqual({ zeigen: 0, fehler: false, mehr: 0, aufklappbar: false, zeilen: 0 });
    expect(zielPlan(2, false, false).zeilen).toBe(2);
    expect(zielPlan(3, true, false)).toEqual({ zeigen: 3, fehler: true, mehr: 0, aufklappbar: false, zeilen: 4 });
    // ein „+1“ nähme denselben Platz wie das dritte Ziel
    expect(zielPlan(3, false, false)).toEqual({ zeigen: 3, fehler: false, mehr: 0, aufklappbar: false, zeilen: 3 });
    expect(zielPlan(1, false, false, true).zeilen).toBe(2);
  });

  it('ab vier: die ersten zwei und „+n“ — aufgeklappt alle', () => {
    expect(zielPlan(6, false, false)).toEqual({ zeigen: 2, fehler: false, mehr: 4, aufklappbar: true, zeilen: 3 });
    // aufgeklappt: sechs Ziele und „weniger“
    expect(zielPlan(6, false, true)).toEqual({ zeigen: 6, fehler: false, mehr: 0, aufklappbar: true, zeilen: 7 });
  });

  it('Befund 17: der Fehlerweg bleibt auch zugeklappt sichtbar — „+n“ verbirgt nur gewöhnliche Ziele', () => {
    expect(zielPlan(4, true, false)).toEqual({ zeigen: 2, fehler: true, mehr: 2, aufklappbar: true, zeilen: 4 });
    expect(zielPlan(4, true, true)).toEqual({ zeigen: 4, fehler: true, mehr: 0, aufklappbar: true, zeilen: 6 });
    // … ebenso die Zeile „endet hier“
    expect(zielPlan(5, true, false, true).zeilen).toBe(5);
  });
});

describe('schrittZiele — Befund 5: ein Lauf, der ausläuft, steht da', () => {
  const folge = schrittFolge({ schritte: [
    { id: 'wahl', typ: 'verzweigung', weiter: [{ wenn_gewaehlt: 'a', dann: 'x' }] },
    { id: 'mit', typ: 'verzweigung', weiter: [{ wenn_gewaehlt: 'a', dann: 'x' }, { sonst: 'x' }] },
    { id: 'x', typ: 'ende' },
    { id: 'letzter', typ: 'nachricht' },
  ] });
  const bild = bildAus(folge);

  it('eine Verzweigung ohne `sonst` endet, wenn keine Regel greift; der letzte Schritt ohne Ende-Schritt', () => {
    expect(bild.kaesten.map((k) => k.endet)).toEqual(['keine-regel', null, null, 'ohne-ende']);
  });

  it('die Zeile „endet hier“ zählt zur Höhe des Kastens', () => {
    const [wahl, mit, ende, letzter] = bild.kaesten;
    expect(wahl.hoehe).toBeGreaterThan(mit.hoehe);
    expect(letzter.hoehe).toBeGreaterThan(ende.hoehe);
  });

  it('U2: der erste Kasten ist der Start, ein `ende`-Schritt ein Ende', () => {
    expect(bild.kaesten.map((k) => [k.start, k.ende])).toEqual([[true, false], [false, false], [false, true], [false, false]]);
  });
});

describe('masse — Befund 4: die Geometrie folgt der Grundschrift (SC 1.4.4)', () => {
  it('bei 16 px gelten die Grundmaße, bei 20 px ist alles um ein Viertel größer', () => {
    expect(masse(1).kastenB).toBe(KASTEN_B);
    expect(masse(1.25).kastenB).toBe(KASTEN_B * 1.25);
    expect(masse(1.25).kastenH).toBeGreaterThan(masse(1).kastenH);
    const gross = bildAus(schrittFolge(ABLAUF), new Set(), masse(1.25));
    const normal = bildAus(schrittFolge(ABLAUF));
    expect(gross.kaesten[1].breite).toBe(normal.kaesten[1].breite * 1.25);
    expect(gross.kaesten[1].hoehe).toBeGreaterThan(normal.kaesten[1].hoehe);
    expect(gross.hoehe).toBeGreaterThan(normal.hoehe);
    expect(gross.breiteWege).toBeGreaterThan(normal.breiteWege);
  });

  it('liest den Faktor aus der Schriftgröße der Wurzel; Unlesbares zählt als 16 px', () => {
    expect(schriftFaktor('16px')).toBe(1);
    expect(schriftFaktor('20px')).toBe(1.25);
    expect(schriftFaktor('')).toBe(1);
    expect(schriftFaktor('normal')).toBe(1);
    expect(schriftFaktor('0px')).toBe(1);
  });
});

describe('bildAus — viele Ziele', () => {
  const schritte = [
    { id: 'wahl', typ: 'verzweigung', weiter: [
      { wenn_gewaehlt: 'a', dann: 'z1' }, { wenn_gewaehlt: 'b', dann: 'z2' }, { wenn_gewaehlt: 'c', dann: 'z3' },
      { wenn_gewaehlt: 'd', dann: 'z4' }, { wenn_gewaehlt: 'e', dann: 'z5' }, { sonst: 'z6' }] },
    ...['x', 'z1', 'z2', 'z3', 'z4', 'z5', 'z6'].map((id) => ({ id, typ: 'ende' })),
  ];

  it('zeigt die ersten zwei Ziele und merkt den Rest; aufgeklappt wächst der Kasten', () => {
    const zu = bildAus(schrittFolge({ schritte })).kaesten[0];
    expect(zu.ziele.length).toBe(6);
    expect(zu.sichtbar.map((z) => z.ziel)).toEqual(['z1', 'z2']);
    expect([zu.mehr, zu.aufklappbar]).toEqual([4, true]);
    const offen = bildAus(schrittFolge({ schritte }), new Set([0]));
    expect(offen.kaesten[0].sichtbar.length).toBe(6);
    expect(offen.kaesten[0].hoehe).toBeGreaterThan(zu.hoehe);
    // alles darunter rückt mit
    expect(offen.kaesten[1].y).toBeGreaterThan(bildAus(schrittFolge({ schritte })).kaesten[1].y);
  });
});

describe('wegeVon — die Wege EINES Schritts', () => {
  const bild = bildAus(schrittFolge(ABLAUF));

  it('hinaus: je Ziel ein Weg (der gerade ohne Bogen); herein: je Schritt, der hierher springt', () => {
    const frage = wegeVon(bild, 1);
    expect(frage.map((w) => [w.richtung, w.von, w.nach, w.gerade])).toEqual([
      ['aus', 1, 2, true], ['aus', 1, 4, false], ['ein', 3, 1, false]]);
    expect(wegeVon(bild, 0).map((w) => [w.richtung, w.nach, w.fehler])).toEqual([
      ['aus', 1, false], ['aus', 3, true]]);
    // ein unbekanntes Ziel hat keinen Weg
    expect(wegeVon(bild, 2)).toEqual([]);
  });

  it('alle Wege herein teilen sich EINE Spur, alle Wege hinaus die daneben — der Fehlerweg hat seine eigene', () => {
    const viele = bildAus(schrittFolge({ schritte: [
      { id: 'a', typ: 'nachricht', weiter: 'ziel' },
      { id: 'b', typ: 'nachricht', weiter: 'ziel' },
      { id: 'c', typ: 'nachricht', weiter: 'ziel' },
      { id: 'ziel', typ: 'modul', modul: 'ui_x', bei_fehler: 'a',
        optionen: [{ id: 'x', label: { de: 'X' }, ziel: 'weit' }, { id: 'y', label: { de: 'Y' }, ziel: 'nah' }] },
      { id: 'fueller', typ: 'ende' },
      { id: 'nah', typ: 'ende' },
      { id: 'weit', typ: 'ende' },
    ] }));
    const wege = wegeVon(viele, 3);
    const herein = wege.filter((w) => w.richtung === 'ein');
    // a und b springen (c führt gerade hinein und ist ohnehin gezeichnet)
    expect(herein.map((w) => [w.von, w.spur])).toEqual([[0, 0], [1, 0]]);
    const hinaus = wege.filter((w) => w.richtung === 'aus');
    // elf Sprünge aus einer Verzweigung wären sonst elf Linien nebeneinander: so ist es EIN Stamm
    expect(hinaus.map((w) => [w.nach, w.spur, w.fehler])).toEqual([[6, 1, false], [5, 1, false], [0, 2, true]]);
    // ohne Wege herein rückt alles eine Spur nach innen
    expect(wegeVon(viele, 0).map((w) => [w.richtung, w.nach, w.spur])).toEqual([['aus', 3, 1], ['ein', 0, 0]]);
    expect(wegeVon(viele, 1).map((w) => [w.nach, w.spur])).toEqual([[3, 0]]);
  });

  it('die Fläche für die Wege eines Schritts ist schmaler als die für alle Wege', () => {
    const schritte = [
      ...Array.from({ length: 12 }, (_, i) => ({ id: `s${i}`, typ: 'nachricht', weiter: 'ende' })),
      { id: 'ende', typ: 'ende' }];
    const viele = bildAus(schrittFolge({ schritte }));
    expect(viele.breiteWege).toBeLessThan(viele.breite);
    expect(viele.breiteWege).toBeGreaterThan(viele.kaesten[0].breite);
  });
});
