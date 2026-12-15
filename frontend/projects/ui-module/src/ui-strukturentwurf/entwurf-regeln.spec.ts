import { describe, expect, it } from 'vitest';

import {
  type Ablehnung, anzahl, ausruecken, type Baum, bereinigt, BESCHREIBUNG_ZEICHEN, eigeneWerte, einruecken, finde,
  hinzufuegen, type EntwurfKnoten, HOECHSTE_TIEFE, HOECHSTENS_KINDER, HOECHSTENS_OBEN, KENNUNG_ZEICHEN, KEYWORD_ZEICHEN,
  KEYWORDS, KURZTITEL_ZEICHEN, kurztitelAus, leereTitel, loeschen, neueKennung, rahmenWerte, setzeFelder, setzeRahmen,
  setzeVokabular, TITEL_ZEICHEN, verschieben, verwaisteInhalte, VOKABULAR_WERTE, wirksameWerte, type Wurzel,
} from './entwurf-regeln';
import { optionen } from './entwurf-vokabular';
import manifest from './manifest.json';

/**
 * Paket U2-e (Plan 2026-11-04, T-11): die Bearbeitungsregeln des Strukturentwurfs ohne Angular —
 * unveränderliche Bäume, jede Regel gibt den neuen Baum oder einen Grund zurück, warum nicht.
 */
const BAUM: readonly EntwurfKnoten[] = [
  { id: 'a', titel: 'A', kinder: [{ id: 'a1', titel: 'A1' }, { id: 'a2', titel: 'A2' }] },
  { id: 'b', titel: 'B' },
  { id: 'c', titel: 'C', kinder: [{ id: 'c1', titel: 'C1', kinder: [{ id: 'c11', titel: 'C11' }] }] },
];

const titel = (b: readonly EntwurfKnoten[]): string =>
  b.map((k) => (k.kinder?.length ? `${k.titel}(${titel(k.kinder)})` : k.titel)).join(' ');

function ok<T>(r: T): Exclude<T, Ablehnung> {
  if (r && typeof r === 'object' && 'grund' in r) throw new Error(`abgelehnt: ${(r as Ablehnung).grund}`);
  return r as Exclude<T, Ablehnung>;
}

describe('entwurf-regeln', () => {
  it('findet einen Knoten samt Ebene und Eltern', () => {
    expect(finde(BAUM, 'c11')).toMatchObject({ ebene: 3, eltern: 'c1', index: 0 });
    expect(finde(BAUM, 'x')).toBeNull();
    expect(anzahl(BAUM)).toBe(7);
  });

  it('ändert Felder unveränderlich', () => {
    const neu = ok(setzeFelder(BAUM, 'a1', { titel: 'Neu', keywords: ['x'] }));
    expect(finde(neu, 'a1')?.knoten).toMatchObject({ titel: 'Neu', keywords: ['x'] });
    expect(finde(BAUM, 'a1')?.knoten.titel).toBe('A1');
    expect(neu[1]).toBe(BAUM[1]);                      // unberührte Zweige bleiben dieselben
  });

  it('fügt einen Unterpunkt und einen Punkt danach ein', () => {
    const kind = ok(hinzufuegen(BAUM, 'b', 'kind', { id: 'n1', titel: 'N' }));
    expect(titel(kind.baum)).toBe('A(A1 A2) B(N) C(C1(C11))');
    const danach = ok(hinzufuegen(BAUM, 'a1', 'danach', { id: 'n2', titel: 'N' }));
    expect(titel(danach.baum)).toBe('A(A1 N A2) B C(C1(C11))');
    const oben = ok(hinzufuegen([], null, 'danach', { id: 'n3', titel: 'N' }));
    expect(titel(oben.baum)).toBe('N');
  });

  it('ein Unterpunkt unter Ebene 4 wird abgelehnt', () => {
    const tief = ok(hinzufuegen(BAUM, 'c11', 'kind', { id: 'd', titel: 'D' })).baum;
    expect(finde(tief, 'd')?.ebene).toBe(HOECHSTE_TIEFE);
    expect(hinzufuegen(tief, 'd', 'kind', { id: 'e', titel: 'E' })).toEqual({ grund: 'tiefe' });
  });

  it('löscht samt Unterpunkten und nennt, wohin der Fokus geht', () => {
    const r = ok(loeschen(BAUM, 'a'));
    expect(titel(r.baum)).toBe('B C(C1(C11))');
    expect(r.fokus).toBe('b');
    expect(ok(loeschen(BAUM, 'a2')).fokus).toBe('a1');           // letztes Geschwister → davor
    expect(ok(loeschen(BAUM, 'c11')).fokus).toBe('c1');           // einziges Kind → Eltern
    expect(ok(loeschen([{ id: 'x', titel: 'X' }], 'x')).fokus).toBeNull();
  });

  it('verschiebt innerhalb der Geschwister', () => {
    expect(titel(ok(verschieben(BAUM, 'b', -1)))).toBe('B A(A1 A2) C(C1(C11))');
    expect(titel(ok(verschieben(BAUM, 'a1', 1)))).toBe('A(A2 A1) B C(C1(C11))');
    expect(verschieben(BAUM, 'a', -1)).toEqual({ grund: 'oben' });
    expect(verschieben(BAUM, 'c', 1)).toEqual({ grund: 'unten' });
  });

  it('rückt ein (letztes Kind des Punkts davor) und aus (Geschwister nach dem Eltern)', () => {
    expect(titel(ok(einruecken(BAUM, 'b')))).toBe('A(A1 A2 B) C(C1(C11))');
    expect(einruecken(BAUM, 'a')).toEqual({ grund: 'erster' });
    expect(titel(ok(ausruecken(BAUM, 'a1')))).toBe('A(A2) A1 B C(C1(C11))');
    expect(ausruecken(BAUM, 'b')).toEqual({ grund: 'oberste' });
  });

  it('Einrücken hält die Tiefe ein — der ganze Zweig zählt', () => {
    // C hat zwei Ebenen darunter; unter B eingerückt kommen C1 und C11 auf Ebene 3 und 4: erlaubt.
    const r = ok(einruecken(BAUM, 'c'));
    expect(finde(r, 'c11')?.ebene).toBe(4);
    // Ein Zweig mit vier Ebenen unter einen Punkt eingerückt hätte eine fünfte.
    const vier: EntwurfKnoten[] = [{ id: 'x', titel: 'X' }, {
      id: 'y', titel: 'Y', kinder: [{ id: 'y1', titel: 'Y1', kinder: [{ id: 'y2', titel: 'Y2', kinder: [{ id: 'y3', titel: 'Y3' }] }] }],
    }];
    expect(einruecken(vier, 'y')).toEqual({ grund: 'tiefe' });
  });

  it('höchstens 15 Unterpunkte und 250 Punkte', () => {
    const voll: EntwurfKnoten[] = [{ id: 'v', titel: 'V', kinder: Array.from({ length: 15 }, (_, i) => ({ id: `v${i}`, titel: 'K' })) }];
    expect(hinzufuegen(voll, 'v', 'kind', { id: 'z', titel: 'Z' })).toEqual({ grund: 'kinder' });
    expect(hinzufuegen(voll, 'v3', 'danach', { id: 'z', titel: 'Z' })).toEqual({ grund: 'kinder' });
    const viele: EntwurfKnoten[] = Array.from({ length: 25 }, (_, i) => ({
      id: `o${i}`, titel: 'O', kinder: Array.from({ length: 9 }, (_, j) => ({ id: `o${i}-${j}`, titel: 'K' })),
    }));
    expect(anzahl(viele)).toBe(250);
    expect(hinzufuegen(viele, 'o0-1', 'danach', { id: 'z', titel: 'Z' })).toEqual({ grund: 'gesamt' });
  });

  it('neue Kennungen sind eindeutig und passen zur Form', () => {
    const eins = neueKennung(BAUM);
    expect(eins).toMatch(/^[A-Za-z0-9_-]{1,40}$/);
    const mit = ok(hinzufuegen(BAUM, 'b', 'kind', { id: eins, titel: 'N' })).baum;
    expect(neueKennung(mit)).not.toBe(eins);
  });

  it('zweites Review N3, MINOR 3: was wieder im Baum hängt, steht nicht zugleich unter „nicht zugeordnet“', () => {
    const ausgang: readonly EntwurfKnoten[] = [{ id: 'a', titel: 'A', inhalte: [{ i: 1, name: 'eins' }] }];
    // nach dem Senden (Rest trägt 1) und „Rückgängig“ (der Punkt mit 1 ist zurück)
    expect(verwaisteInhalte(ausgang, [{ i: 1, name: 'eins' }, { i: 2, name: 'zwei' }], ausgang))
      .toEqual([{ i: 2, name: 'zwei' }]);
    expect(verwaisteInhalte(ausgang, [], [])).toEqual([{ i: 1, name: 'eins' }]);
  });
});

// ── Plan 2026-12-15, TE-4: Format v2 im Modul (RE-12, RE-13, RE-13a) ───────────────────────────
const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
const SEK1 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1';
const LEHRER = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';

describe('entwurf-regeln — Grenzwerte wie das Manifest (RE-13a)', () => {
  const felder = manifest.eingabe.$defs.felder.properties;
  const wurzel = manifest.eingabe.properties;

  it('Titel, Kurztitel, Beschreibung, Schlagworte, Vokabularwerte, Kennung', () => {
    expect(felder.titel.maxLength).toBe(TITEL_ZEICHEN);
    expect(felder.kurztitel.maxLength).toBe(KURZTITEL_ZEICHEN);
    expect(KURZTITEL_ZEICHEN).toBe(20);
    expect(felder.beschreibung.maxLength).toBe(BESCHREIBUNG_ZEICHEN);
    expect(wurzel.beschreibung.maxLength).toBe(BESCHREIBUNG_ZEICHEN);
    expect(felder.keywords.maxItems).toBe(KEYWORDS);
    expect(felder.keywords.items.maxLength).toBe(KEYWORD_ZEICHEN);
    for (const f of ['fach_uri', 'stufe_uri', 'rolle_uri'] as const) {
      expect(felder[f].maxItems).toBe(VOKABULAR_WERTE);
      expect(wurzel.rahmen.properties[f].maxItems).toBe(VOKABULAR_WERTE);
    }
    expect(felder.id.pattern).toBe(`^[A-Za-z0-9_-]{1,${KENNUNG_ZEICHEN}}$`);
    expect(wurzel.knoten.maxItems).toBe(HOECHSTENS_OBEN);
    expect(manifest.eingabe.$defs.ebene1.properties.kinder.maxItems).toBe(HOECHSTENS_KINDER);
  });

  it('die Labels der Vokabular-Kopie passen zum Schema (Bildungsstufe aus der Liste, Fach ≤ 60)', () => {
    const stufen = manifest.eingabe.$defs.stufe.enum as string[];
    for (const o of optionen('stufe')) expect(stufen).toContain(o.label);
    for (const o of optionen('fach')) expect(o.label.length).toBeLessThanOrEqual(felder.fach.maxLength);
    expect(optionen('rolle').map((o) => o.label)).toContain('Lehrer/in');
  });

  it('eine neue Kennung passt ins Schema', () => {
    expect(neueKennung(BAUM)).toMatch(new RegExp(felder.id.pattern));
  });
});

describe('entwurf-regeln — Kurztitel, Deckel, Status (TE-4)', () => {
  it('Kurztitel wie umwandlung.kurztitel: ganze Wörter bis 20, sonst hart gekürzt', () => {
    expect(kurztitelAus('Optik')).toBe('Optik');
    expect(kurztitelAus('Ausbreitung des Lichts im Raum')).toBe('Ausbreitung des');
    expect(kurztitelAus('Donaudampfschifffahrtsgesellschaft')).toBe('Donaudampfschifffahr');
  });

  it('Felder werden gedeckelt; leerer Kurztitel fällt weg', () => {
    const neu = ok(setzeFelder(BAUM, 'b', {
      titel: 'x'.repeat(200), kurztitel: 'Ein sehr langer Kurztitel', beschreibung: 'y'.repeat(400),
    }));
    const k = finde(neu, 'b')!.knoten;
    expect(k.titel).toHaveLength(TITEL_ZEICHEN);
    expect(k.kurztitel).toBe('Ein sehr langer Kurz');
    expect(k.beschreibung).toHaveLength(BESCHREIBUNG_ZEICHEN);
    expect(finde(ok(setzeFelder(neu, 'b', { kurztitel: '  ' })), 'b')!.knoten).not.toHaveProperty('kurztitel');
  });

  it('leere Titel werden gefunden (sperren „Übernehmen“)', () => {
    const neu = ok(setzeFelder(BAUM, 'c1', { titel: '  ' }));
    expect(leereTitel(neu)).toEqual(['c1']);
    expect(leereTitel(BAUM)).toEqual([]);
  });

  it('Feldänderung: unchanged → changed, moved bleibt, suggested → changed ohne Konfidenz, neu bleibt ohne', () => {
    const baum: Baum = [
      { id: 'u', titel: 'U', status: 'unchanged' }, { id: 'm', titel: 'M', status: 'moved' },
      { id: 's', titel: 'S', status: 'suggested', konfidenz: 0.4 }, { id: 'n', titel: 'N' },
    ];
    let neu = baum;
    for (const id of ['u', 'm', 's', 'n']) neu = ok(setzeFelder(neu, id, { beschreibung: 'neu' }));
    expect(neu.map((k) => k.status)).toEqual(['changed', 'moved', 'changed', undefined]);
    expect(finde(neu, 's')!.knoten).not.toHaveProperty('konfidenz');
  });

  it('Umsortieren lässt den Status; Ein- und Ausrücken: unchanged/changed → moved (Vorrang)', () => {
    const baum: Baum = [
      { id: 'a', titel: 'A', status: 'unchanged' }, { id: 'b', titel: 'B', status: 'unchanged' },
      { id: 'c', titel: 'C', status: 'changed' },
    ];
    expect(finde(ok(verschieben(baum, 'b', -1)), 'b')!.knoten.status).toBe('unchanged');
    expect(finde(ok(verschieben(baum, 'b', -1)), 'a')!.knoten.status).toBe('unchanged');
    const ein = ok(einruecken(baum, 'b'));
    expect(finde(ein, 'b')).toMatchObject({ ebene: 2, knoten: { status: 'moved' } });
    expect(finde(ok(ausruecken(ein, 'b')), 'b')!.knoten.status).toBe('moved');
    expect(finde(ok(einruecken(baum, 'c')), 'c')!.knoten.status).toBe('moved');
  });

  it('bereinigt trimmt den Kurztitel und lässt leere weg', () => {
    const [k] = bereinigt([{ id: 'a', titel: 'A', kurztitel: ' Kurz ' }, { id: 'b', titel: 'B', kurztitel: ' ' }], 'X');
    expect(k.kurztitel).toBe('Kurz');
    expect(bereinigt([{ id: 'b', titel: 'B', kurztitel: ' ' }], 'X')[0]).not.toHaveProperty('kurztitel');
  });
});

describe('entwurf-regeln — Vokabular und Rahmen (RE-12/RE-13)', () => {
  const W: Wurzel = { titel: 'T', fach: 'Physik', rahmen: { fach_uri: [PHYSIK] } };

  it('wirksame Werte: eigene, sonst der Rahmen; alte Entwürfe mit nur Label werden erschlossen', () => {
    expect(rahmenWerte({ titel: 'T', fach: 'physik', bildungsstufe: 'Sekundarstufe I' }, 'fach')).toEqual([PHYSIK]);
    expect(rahmenWerte({ titel: 'T', bildungsstufe: 'Sekundarstufe I' }, 'stufe')).toEqual([SEK1]);
    expect(rahmenWerte({ titel: 'T', fach: 'Freitext' }, 'fach')).toEqual([]);
    expect(wirksameWerte({ id: 'a', titel: 'A' }, W, 'fach')).toEqual([PHYSIK]);
    expect(wirksameWerte({ id: 'a', titel: 'A', fach_uri: [CHEMIE] }, W, 'fach')).toEqual([CHEMIE]);
    expect(eigeneWerte({ id: 'a', titel: 'A', fach_uri: [`${PHYSIK}/`] }, 'fach')).toEqual([PHYSIK]);
  });

  it('Punktwert setzen: Label folgt; gleich dem Rahmen oder null = „wie oben“ (nichts gespeichert)', () => {
    const chemie = finde(ok(setzeVokabular(BAUM, 'b', 'fach', CHEMIE, W)), 'b')!.knoten;
    expect(chemie).toMatchObject({ fach_uri: [CHEMIE], fach: 'Chemie' });
    const oben = finde(ok(setzeVokabular([chemie], 'b', 'fach', PHYSIK, W)), 'b')!.knoten;
    expect(oben).not.toHaveProperty('fach_uri');
    expect(oben).not.toHaveProperty('fach');
    expect(finde(ok(setzeVokabular([chemie], 'b', 'fach', null, W)), 'b')!.knoten).not.toHaveProperty('fach');
    const rolle = finde(ok(setzeVokabular(BAUM, 'b', 'rolle', LEHRER, W)), 'b')!.knoten;
    expect(rolle).toEqual({ id: 'b', titel: 'B', rolle_uri: [LEHRER] });
  });

  it('nur Werte aus der Liste', () => {
    expect(setzeVokabular(BAUM, 'b', 'fach', 'http://example.org/x', W)).toEqual({ grund: 'wert' });
    expect(setzeVokabular(BAUM, 'b', 'fach', SEK1, W)).toEqual({ grund: 'wert' });
    expect(setzeRahmen(BAUM, W, 'stufe', PHYSIK)).toEqual({ grund: 'wert' });
  });

  it('Rahmen setzen: [uri], Wurzel-Label folgt; mehrere Werte weichen einer neuen Wahl', () => {
    const mehrere: Wurzel = { titel: 'T', fach: 'Physik', rahmen: { fach_uri: [PHYSIK, CHEMIE], rolle_uri: [LEHRER] } };
    const r = ok(setzeRahmen(BAUM, mehrere, 'fach', CHEMIE));
    expect(r.wurzel).toMatchObject({ fach: 'Chemie', rahmen: { fach_uri: [CHEMIE], rolle_uri: [LEHRER] } });
    const stufe = ok(setzeRahmen(BAUM, mehrere, 'stufe', SEK1));
    expect(stufe.wurzel).toMatchObject({ bildungsstufe: 'Sekundarstufe I', rahmen: { stufe_uri: [SEK1], fach_uri: [PHYSIK, CHEMIE] } });
  });

  it('keine Vorgabe: URIs und Label weg (sonst erschlösse das Backend das Label neu)', () => {
    const r = ok(setzeRahmen(BAUM, W, 'fach', null));
    expect(r.wurzel).not.toHaveProperty('fach');
    expect(r.wurzel).not.toHaveProperty('rahmen');
    r.baum.forEach((k, i) => expect(k).toBe(BAUM[i]));    // ohne eigene Werte und Status: unberührt
  });

  it('Punkte mit eigenem Wert gleich dem neuen Rahmen verlieren ihn; Bestandspunkte ohne Wert werden changed', () => {
    const baum: Baum = [
      { id: 'a', titel: 'A', fach_uri: [CHEMIE], fach: 'Chemie', kinder: [{ id: 'a1', titel: 'A1', fach_uri: [CHEMIE] }] },
      { id: 'b', titel: 'B', status: 'unchanged' },
      { id: 'c', titel: 'C', status: 'suggested', konfidenz: 0.5 },
      { id: 'd', titel: 'D', status: 'unchanged', fach_uri: [PHYSIK] },
    ];
    const r = ok(setzeRahmen(baum, W, 'fach', CHEMIE));
    expect(r.baum[0]).toEqual({ id: 'a', titel: 'A', kinder: [{ id: 'a1', titel: 'A1' }] });
    expect(r.baum[1].status).toBe('changed');
    expect(r.baum[2]).toEqual(baum[2]);                   // Vorschläge bleiben
    expect(r.baum[3]).toBe(baum[3]);                      // eigener Wert, unberührt
  });
});
