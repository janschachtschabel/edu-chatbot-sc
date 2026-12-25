import { describe, expect, it } from 'vitest';

import {
  type Ablehnung, anzahl, ausruecken, type Baum, bereinigt, beschreibung, BESCHREIBUNG_ZEICHEN, eigeneWerte,
  eigenerKurztitel, einruecken, finde, hinzufuegen, type EntwurfKnoten, HOECHSTE_TIEFE, HOECHSTENS_KINDER,
  HOECHSTENS_OBEN, KENNUNG_ZEICHEN, KEYWORD_ZEICHEN, KEYWORDS, KURZTITEL_ZEICHEN, kurztitelAus, leereTitel, loeschen,
  neueKennung, neuerPunkt, rahmenWerte, schlagwortListe, setzeFelder, setzeRahmen, setzeVokabular, TITEL_ZEICHEN,
  verschieben, verwaisteInhalte, VOKABULAR_WERTE, wirksameWerte, type Wurzel,
} from './entwurf-regeln';
import { schlagworte } from './entwurf-ansicht';
import { optionen } from './entwurf-vokabular';
import { HOCHSCHULFAECHER } from './entwurf-vokabular.generated';
import { EntwurfZustand } from './entwurf-zustand';
import manifest from './manifest.json';

/**
 * Paket U2-e (Plan 2026-11-04, T-11): die Bearbeitungsregeln des Strukturentwurfs ohne Angular —
 * unveränderliche Bäume, jede Regel gibt den neuen Baum oder einen Grund zurück, warum nicht.
 * TV-5: auf dem Baum v2 (`key`, `title`, `subcollections`, `properties`, `contents`).
 */
const p = (key: string, title: string, mehr: Partial<EntwurfKnoten> = {}): EntwurfKnoten => ({ key, title, ...mehr });
const mit = (key: string, title: string, unten: EntwurfKnoten[]): EntwurfKnoten => p(key, title, { subcollections: unten });

const BAUM: Baum = [
  mit('a', 'A', [p('a1', 'A1'), p('a2', 'A2')]),
  p('b', 'B'),
  mit('c', 'C', [mit('c1', 'C1', [p('c11', 'C11')])]),
];

const titel = (b: Baum): string =>
  b.map((k) => (k.subcollections?.length ? `${k.title}(${titel(k.subcollections)})` : k.title)).join(' ');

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
    expect(finde(neu, 'a1')?.knoten).toMatchObject({ title: 'Neu', properties: { 'cclom:general_keyword': ['x'] } });
    expect(finde(BAUM, 'a1')?.knoten.title).toBe('A1');
    expect(neu[1]).toBe(BAUM[1]);                      // unberührte Zweige bleiben dieselben
  });

  it('fügt einen Unterpunkt und einen Punkt danach ein', () => {
    const kind = ok(hinzufuegen(BAUM, 'b', 'kind', p('n1', 'N')));
    expect(titel(kind.baum)).toBe('A(A1 A2) B(N) C(C1(C11))');
    const danach = ok(hinzufuegen(BAUM, 'a1', 'danach', p('n2', 'N')));
    expect(titel(danach.baum)).toBe('A(A1 N A2) B C(C1(C11))');
    const oben = ok(hinzufuegen([], null, 'danach', p('n3', 'N')));
    expect(titel(oben.baum)).toBe('N');
  });

  it('ein Unterpunkt unter Ebene 4 wird abgelehnt', () => {
    const tief = ok(hinzufuegen(BAUM, 'c11', 'kind', p('d', 'D'))).baum;
    expect(finde(tief, 'd')?.ebene).toBe(HOECHSTE_TIEFE);
    expect(hinzufuegen(tief, 'd', 'kind', p('e', 'E'))).toEqual({ grund: 'tiefe' });
  });

  it('löscht samt Unterpunkten und nennt, wohin der Fokus geht', () => {
    const r = ok(loeschen(BAUM, 'a'));
    expect(titel(r.baum)).toBe('B C(C1(C11))');
    expect(r.fokus).toBe('b');
    expect(ok(loeschen(BAUM, 'a2')).fokus).toBe('a1');           // letztes Geschwister → davor
    expect(ok(loeschen(BAUM, 'c11')).fokus).toBe('c1');           // einziges Kind → Eltern
    expect(ok(loeschen([p('x', 'X')], 'x')).fokus).toBeNull();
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
    const vier: Baum = [p('x', 'X'), mit('y', 'Y', [mit('y1', 'Y1', [mit('y2', 'Y2', [p('y3', 'Y3')])])])];
    expect(einruecken(vier, 'y')).toEqual({ grund: 'tiefe' });
  });

  it('höchstens 15 Unterpunkte und 250 Punkte', () => {
    const voll: Baum = [mit('v', 'V', Array.from({ length: 15 }, (_, i) => p(`v${i}`, 'K')))];
    expect(hinzufuegen(voll, 'v', 'kind', p('z', 'Z'))).toEqual({ grund: 'kinder' });
    expect(hinzufuegen(voll, 'v3', 'danach', p('z', 'Z'))).toEqual({ grund: 'kinder' });
    const viele: Baum = Array.from({ length: 25 }, (_, i) =>
      mit(`o${i}`, 'O', Array.from({ length: 9 }, (_, j) => p(`o${i}-${j}`, 'K'))));
    expect(anzahl(viele)).toBe(250);
    expect(hinzufuegen(viele, 'o0-1', 'danach', p('z', 'Z'))).toEqual({ grund: 'gesamt' });
  });

  it('neue Kennungen sind eindeutig und passen zur Form', () => {
    const eins = neueKennung(BAUM);
    expect(eins).toMatch(/^[A-Za-z0-9_-]{1,40}$/);
    const neu = ok(hinzufuegen(BAUM, 'b', 'kind', p(eins, 'N'))).baum;
    expect(neueKennung(neu)).not.toBe(eins);
  });

  it('zweites Review N3, MINOR 3: was wieder im Baum hängt, steht nicht zugleich unter „nicht zugeordnet“', () => {
    const ausgang: Baum = [p('a', 'A', { contents: [{ id: '1', nodeId: 'n-1' }] })];
    // nach dem Senden (Rest trägt 1) und „Rückgängig“ (der Punkt mit 1 ist zurück)
    expect(verwaisteInhalte(ausgang, [{ id: '1', reason: 'no_matching_node' }, { id: '2', reason: 'off_topic' }], ausgang))
      .toEqual([{ id: '2', reason: 'off_topic' }]);
    // gelöscht: der Verweis geht samt `nodeId` nach `unassigned`
    expect(verwaisteInhalte(ausgang, [], [])).toEqual([{ id: '1', nodeId: 'n-1', reason: 'no_matching_node' }]);
  });
});

// ── Plan 2026-12-15, TE-4/TV-5: Format v2 im Modul (RE-12, RE-13, RE-13a) ───────────────────────
const PHYSIK = 'http://w3id.org/openeduhub/vocabs/discipline/460';
const CHEMIE = 'http://w3id.org/openeduhub/vocabs/discipline/100';
const SEK1 = 'http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1';
const LEHRER = 'http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher';
const FACH = 'ccm:taxonid';
const ROLLE = 'ccm:educationalintendedenduserrole';

describe('entwurf-regeln — Grenzwerte wie das Manifest (RE-13a)', () => {
  const d = manifest.eingabe.$defs;
  const felder = d.felder.properties;
  const props = d.props.properties;

  it('Titel, Kurztitel, Beschreibung, Schlagworte, Vokabularwerte, Kennung', () => {
    expect(felder.title.maxLength).toBe(TITEL_ZEICHEN);
    expect(felder.shorttitle.maxLength).toBe(KURZTITEL_ZEICHEN);
    expect(KURZTITEL_ZEICHEN).toBe(20);
    expect(props['cm:description'].items.maxLength).toBe(BESCHREIBUNG_ZEICHEN);
    expect(d.metadata.properties.description.maxLength).toBe(BESCHREIBUNG_ZEICHEN);
    expect(props['cclom:general_keyword'].maxItems).toBe(KEYWORDS);
    expect(props['cclom:general_keyword'].items.maxLength).toBe(KEYWORD_ZEICHEN);
    for (const f of ['ccm:taxonid', 'ccm:educationalcontext', 'ccm:educationalintendedenduserrole'] as const) {
      expect(props[f].maxItems).toBe(VOKABULAR_WERTE);
    }
    expect(d.uris.maxItems).toBe(VOKABULAR_WERTE);
    expect(felder.key.pattern).toBe(`^[A-Za-z0-9_-]{1,${KENNUNG_ZEICHEN}}$`);
    expect(manifest.eingabe.properties.collection.maxItems).toBe(HOECHSTENS_OBEN);
    expect(d.ebene1.properties.subcollections.maxItems).toBe(HOECHSTENS_KINDER);
  });

  it('die Werte der Vokabular-Kopie sind URIs (das Schema nimmt nur URIs)', () => {
    const muster = new RegExp(d.uris.items.pattern);
    for (const f of ['fach', 'stufe', 'rolle'] as const) for (const o of optionen(f)) expect(o.uri).toMatch(muster);
    expect(optionen('rolle').map((o) => o.label)).toContain('Lehrer/in');
  });

  it('eine neue Kennung passt ins Schema', () => {
    expect(neueKennung(BAUM)).toMatch(new RegExp(felder.key.pattern));
  });
});

describe('entwurf-regeln — Kurztitel, Deckel, Status (TE-4)', () => {
  it('Kurztitel wie umwandlung.kurztitel: ganze Wörter bis 20, sonst hart gekürzt', () => {
    expect(kurztitelAus('Optik')).toBe('Optik');
    expect(kurztitelAus('Ausbreitung des Lichts im Raum')).toBe('Ausbreitung des');
    expect(kurztitelAus('Donaudampfschifffahrtsgesellschaft')).toBe('Donaudampfschifffahr');
  });

  it('Felder werden gedeckelt; ein leerer Kurztitel heißt wieder „abgeleitet“', () => {
    const neu = ok(setzeFelder(BAUM, 'b', {
      titel: 'x'.repeat(200), kurztitel: 'Ein sehr langer Kurztitel', beschreibung: 'y'.repeat(400),
    }));
    const k = finde(neu, 'b')!.knoten;
    expect(k.title).toHaveLength(TITEL_ZEICHEN);
    expect(k.shorttitle).toBe('Ein sehr langer Kurz');
    expect(k.properties?.['ccm:collectionshorttitle']).toEqual(['Ein sehr langer Kurz']);
    expect(beschreibung(k)).toHaveLength(BESCHREIBUNG_ZEICHEN);
    const leer = finde(ok(setzeFelder(neu, 'b', { kurztitel: '  ' })), 'b')!.knoten;
    expect(eigenerKurztitel(leer)).toBe('');
    expect(leer.shorttitle).toBe(kurztitelAus('x'.repeat(TITEL_ZEICHEN)));
  });

  it('Review UE-E, Befund 4: kein Deckel halbiert ein Emoji', () => {
    const lang = (n: number) => `${'x'.repeat(n - 1)}🦉🦉`;
    const erwartet = (n: number) => `${'x'.repeat(n - 1)}🦉`;
    const roh = p('b', lang(TITEL_ZEICHEN), { properties: { 'cm:description': [lang(BESCHREIBUNG_ZEICHEN)] } });
    const neu = ok(setzeFelder([p('b', 'B')], 'b', {
      titel: lang(TITEL_ZEICHEN), kurztitel: lang(KURZTITEL_ZEICHEN), beschreibung: lang(BESCHREIBUNG_ZEICHEN),
    }))[0];
    expect([neu.title, neu.shorttitle, beschreibung(neu)])
      .toEqual([erwartet(TITEL_ZEICHEN), erwartet(KURZTITEL_ZEICHEN), erwartet(BESCHREIBUNG_ZEICHEN)]);
    const [b] = bereinigt([roh], 'Neu');
    expect([b.title, beschreibung(b)]).toEqual([erwartet(TITEL_ZEICHEN), erwartet(BESCHREIBUNG_ZEICHEN)]);
    expect(schlagworte(lang(KEYWORD_ZEICHEN), KEYWORDS, KEYWORD_ZEICHEN)).toEqual([erwartet(KEYWORD_ZEICHEN)]);
  });

  it('ein abgeleiteter Kurztitel folgt dem Titel, ein eigener bleibt; cm:title folgt dem Titel', () => {
    const baum: Baum = [neuerPunkt('a', 'Optik', { title: 'T' })];
    const neu = finde(ok(setzeFelder(baum, 'a', { titel: 'Ausbreitung des Lichts im Raum' })), 'a')!.knoten;
    expect(neu).toMatchObject({ shorttitle: 'Ausbreitung des', properties: { 'cm:title': ['Ausbreitung des Lichts im Raum'],
      'ccm:collectionshorttitle': ['Ausbreitung des'] } });
    const eigen = ok(setzeFelder(baum, 'a', { kurztitel: 'Licht' }));
    expect(finde(ok(setzeFelder(eigen, 'a', { titel: 'Wellen' })), 'a')!.knoten.shorttitle).toBe('Licht');
  });

  it('TV-8 (Review, MAJOR 1): Titel kurz leer — der abgeleitete Kurztitel, cm:title und der Kurztitel bleiben', () => {
    const start: Baum = [p('a', 'Ausbreitung des Lichts im Raum', { shorttitle: 'Ausbreitung des', status: 'unchanged',
      properties: { 'cm:title': ['Ausbreitung des Lichts im Raum'], 'ccm:collectionshorttitle': ['Ausbreitung des'] } })];
    const leer = ok(setzeFelder(start, 'a', { titel: '' }));
    const neu = ok(setzeFelder(leer, 'a', { titel: 'Neuer Titel für die Optik' }));
    const k = finde(neu, 'a')!.knoten;
    expect(k.shorttitle).toBe('Neuer Titel für die');
    expect(k.properties).toEqual({ 'cm:title': ['Neuer Titel für die Optik'], 'ccm:collectionshorttitle': ['Neuer Titel für die'] });
    expect(eigenerKurztitel(k)).toBe('');
    // ein eigener Kurztitel bleibt auch über einen leeren Titel
    const eigen = ok(setzeFelder(start, 'a', { kurztitel: 'Licht' }));
    const zurueck = ok(setzeFelder(ok(setzeFelder(eigen, 'a', { titel: '' })), 'a', { titel: 'Wellen' }));
    expect(finde(zurueck, 'a')!.knoten).toMatchObject({ shorttitle: 'Licht',
      properties: { 'cm:title': ['Wellen'], 'ccm:collectionshorttitle': ['Licht'] } });
    // auch der Zwischenstand geht bereinigt nicht verloren: Ersatztitel, Kurztitel daraus
    const [b] = bereinigt(leer, 'Neuer Punkt');
    expect(b).toMatchObject({ title: 'Neuer Punkt', shorttitle: 'Neuer Punkt',
      properties: { 'cm:title': ['Neuer Punkt'], 'ccm:collectionshorttitle': ['Neuer Punkt'] } });
    const [c] = bereinigt(neu, 'X');
    expect(c).toMatchObject({ shorttitle: 'Neuer Titel für die',
      properties: { 'cm:title': ['Neuer Titel für die Optik'], 'ccm:collectionshorttitle': ['Neuer Titel für die'] } });
  });

  it('TV-8 (Review 2, MINOR 2): ein eigener Kurztitel überlebt das Neutippen des Titels Zeichen für Zeichen', () => {
    const z = new EntwurfZustand(() => undefined);
    z.eingaben({
      metadata: { title: 'Fächer', schema_version: '2.0' },
      collection: [{ key: 'a', title: 'Biologie', shorttitle: 'Bio', status: 'unchanged',
        properties: { 'cm:title': ['Biologie'], 'ccm:collectionshorttitle': ['Bio'] } }],
      unassigned: [],
    }, { blockId: 'b1', sprache: 'de', nurLesen: false } as never);
    z.aktivieren('a');
    z.feldBetreten('titel');
    for (const t of ['', 'B', 'Bi', 'Bio', 'Bioc', 'Bioch', 'Biochemie']) z.feldAendern('titel', t);
    z.feldGeschlossen();
    const k = finde(z.struktur, 'a')!.knoten;
    expect(k).toMatchObject({ title: 'Biochemie', shorttitle: 'Bio',
      properties: { 'cm:title': ['Biochemie'], 'ccm:collectionshorttitle': ['Bio'] } });
    // ein abgeleiteter Kurztitel folgt weiter: neue Feldsitzung, Kurztitel gleich dem Titel
    z.feldBetreten('titel');
    z.feldAendern('titel', 'Bio');
    z.feldGeschlossen();
    z.feldBetreten('titel');
    for (const t of ['Bio', 'Bioc', 'Biochemie']) z.feldAendern('titel', t);
    expect(finde(z.struktur, 'a')!.knoten.shorttitle).toBe('Biochemie');
  });

  it('MS-Fix2 (Review NIT 10): fremde Fächer kommen aus den Daten und gehen mit neuen Daten', () => {
    const HS = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n044';
    const HS2 = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0';
    const daten = (fach: string[], rahmen: string[] = []) => ({
      metadata: { title: 'Fächer', schema_version: '2.0', generation: { frame: { discipline_uri: rahmen } } },
      collection: [{ key: 'a', title: 'A', properties: { 'ccm:taxonid': fach } }],
      unassigned: [],
    });
    const z = new EntwurfZustand(() => undefined);
    const kontext = { blockId: 'b1', sprache: 'de', nurLesen: true } as never;
    z.eingaben(daten([HS, optionen('fach')[0].uri], [HS2]), kontext);
    expect([...z.fremdeFaecher].sort()).toEqual([HS, HS2].sort());
    z.eingaben(daten([optionen('fach')[0].uri]), kontext);
    expect([...z.fremdeFaecher]).toEqual([]);
  });

  it('TV-8 (Review 2, MINOR 3): ein Kurztitel nur in ccm:collectionshorttitle wird übernommen, nicht ersetzt', () => {
    const nurProp: Baum = [p('a', 'Biologie', { shorttitle: '',
      properties: { 'cm:title': ['Biologie'], 'ccm:collectionshorttitle': ['Bio'] } })];
    expect(eigenerKurztitel(nurProp[0])).toBe('Bio');
    expect(bereinigt(nurProp, 'X')[0]).toMatchObject({ shorttitle: 'Bio', properties: { 'ccm:collectionshorttitle': ['Bio'] } });
    const ohneFeld: Baum = [p('a', 'Biologie', { properties: { 'ccm:collectionshorttitle': ['Bio'] } })];
    expect(bereinigt(ohneFeld, 'X')[0].shorttitle).toBe('Bio');
    const umbenannt = finde(ok(setzeFelder(nurProp, 'a', { titel: 'Biochemie' })), 'a')!.knoten;
    expect(umbenannt).toMatchObject({ shorttitle: 'Bio', properties: { 'ccm:collectionshorttitle': ['Bio'] } });
  });

  it('TV-8 (Review 2, MAJOR 1): Kurztitel zählt Codepunkte wie baum_bau.kurztitel', () => {
    expect(kurztitelAus('😀'.repeat(15) + ' Ende')).toBe('😀'.repeat(15) + ' Ende');
    expect(kurztitelAus('😀'.repeat(25))).toBe('😀'.repeat(20));
  });

  it('leere Titel werden gefunden (sperren „Übernehmen“)', () => {
    const neu = ok(setzeFelder(BAUM, 'c1', { titel: '  ' }));
    expect(leereTitel(neu)).toEqual(['c1']);
    expect(leereTitel(BAUM)).toEqual([]);
  });

  it('Feldänderung: unchanged → changed, moved bleibt, suggested → changed ohne Konfidenz, neu bleibt neu', () => {
    const baum: Baum = [
      p('u', 'U', { status: 'unchanged' }), p('m', 'M', { status: 'moved' }),
      p('s', 'S', { status: 'suggested', confidence: 0.4 }), p('n', 'N', { status: 'new' }),
    ];
    let neu = baum;
    for (const id of ['u', 'm', 's', 'n']) neu = ok(setzeFelder(neu, id, { beschreibung: 'neu' }));
    expect(neu.map((k) => k.status)).toEqual(['changed', 'moved', 'changed', 'new']);
    expect(finde(neu, 's')!.knoten).not.toHaveProperty('confidence');
  });

  it('Umsortieren lässt den Status; Ein- und Ausrücken: unchanged/changed → moved (Vorrang)', () => {
    const baum: Baum = [
      p('a', 'A', { status: 'unchanged' }), p('b', 'B', { status: 'unchanged' }), p('c', 'C', { status: 'changed' }),
    ];
    expect(finde(ok(verschieben(baum, 'b', -1)), 'b')!.knoten.status).toBe('unchanged');
    expect(finde(ok(verschieben(baum, 'b', -1)), 'a')!.knoten.status).toBe('unchanged');
    const ein = ok(einruecken(baum, 'b'));
    expect(finde(ein, 'b')).toMatchObject({ ebene: 2, knoten: { status: 'moved' } });
    expect(finde(ok(ausruecken(ein, 'b')), 'b')!.knoten.status).toBe('moved');
    expect(finde(ok(einruecken(baum, 'c')), 'c')!.knoten.status).toBe('moved');
  });

  it('bereinigt trimmt Titel und Kurztitel, ersetzt leere Titel', () => {
    const [k, leer] = bereinigt([p('a', ' A  B ', { shorttitle: ' Kurz ' }), p('b', '  ')], 'X');
    expect(k).toMatchObject({ title: 'A B', shorttitle: 'Kurz' });
    expect(leer.title).toBe('X');
  });

  it('Nutzer 15.12. (TV-5): Kurztitel, nodeId, Rolle und alle Properties bleiben über jede Bearbeitung', () => {
    const k = p('a', 'Optik', { shorttitle: 'Opt', nodeId: 'n-1', status: 'unchanged',
      properties: { 'cm:title': ['Optik'], 'ccm:collectionshorttitle': ['Opt'], [ROLLE]: [LEHRER] } });
    let baum: Baum = [k, p('b', 'B')];
    baum = ok(setzeFelder(baum, 'a', { titel: 'Optik und Licht', beschreibung: 'D', keywords: ['k'] }));
    baum = ok(verschieben(baum, 'a', 1));
    baum = ok(einruecken(baum, 'a'));
    baum = ok(ausruecken(baum, 'a'));
    const [, a] = bereinigt(baum, 'X');
    expect(a).toMatchObject({ key: 'a', title: 'Optik und Licht', shorttitle: 'Opt', nodeId: 'n-1', status: 'moved' });
    expect(a.properties).toMatchObject({ 'ccm:collectionshorttitle': ['Opt'], [ROLLE]: [LEHRER],
      'cm:description': ['D'], 'cclom:general_keyword': ['k'] });
    expect(schlagwortListe(a)).toEqual(['k']);
  });
});

describe('entwurf-regeln — Vokabular und Rahmen (RE-12/RE-13)', () => {
  const W: Wurzel = { title: 'T', frame: { discipline_uri: [PHYSIK] } };

  it('wirksame Werte: die des Punkts, sonst der Rahmen; „eigene“ nur, wenn sie vom Rahmen abweichen', () => {
    expect(rahmenWerte(W, 'fach')).toEqual([PHYSIK]);
    expect(rahmenWerte({ title: 'T', frame: { discipline_uri: [`${PHYSIK}/`, 'Physik'] } }, 'fach')).toEqual([PHYSIK]);
    expect(wirksameWerte(p('a', 'A'), W, 'fach')).toEqual([PHYSIK]);
    expect(wirksameWerte(p('a', 'A', { properties: { [FACH]: [CHEMIE] } }), W, 'fach')).toEqual([CHEMIE]);
    expect(eigeneWerte(p('a', 'A', { properties: { [FACH]: [`${CHEMIE}/`] } }), W, 'fach')).toEqual([CHEMIE]);
    expect(eigeneWerte(p('a', 'A', { properties: { [FACH]: [PHYSIK] } }), W, 'fach')).toEqual([]);   // wie Vorgabe
  });

  it('Punktwerte setzen (MS-1): eine Liste; leer = „wie Vorgabe“ (der Punkt trägt den Rahmen)', () => {
    const chemie = finde(ok(setzeVokabular(BAUM, 'b', 'fach', [CHEMIE], W)), 'b')!.knoten;
    expect(chemie.properties?.[FACH]).toEqual([CHEMIE]);
    const zwei = finde(ok(setzeVokabular(BAUM, 'b', 'fach', [CHEMIE, `${PHYSIK}/`, CHEMIE], W)), 'b')!.knoten;
    expect(zwei.properties?.[FACH]).toEqual([CHEMIE, PHYSIK]);          // normalisiert, ohne Doppel
    expect(eigeneWerte(zwei, W, 'fach')).toEqual([CHEMIE, PHYSIK]);
    const oben = finde(ok(setzeVokabular([chemie], 'b', 'fach', [], W)), 'b')!.knoten;
    expect(oben.properties?.[FACH]).toEqual([PHYSIK]);
    expect(eigeneWerte(oben, W, 'fach')).toEqual([]);
    const ohneRahmen = finde(ok(setzeVokabular([chemie], 'b', 'fach', [], { title: 'T' })), 'b')!.knoten;
    expect(ohneRahmen.properties).not.toHaveProperty(FACH);
    const rolle = finde(ok(setzeVokabular(BAUM, 'b', 'rolle', [LEHRER], W)), 'b')!.knoten;
    expect(rolle.properties).toEqual({ [ROLLE]: [LEHRER] });
  });

  it('Nutzer 15.12. (TV-5): nur Werte aus der Vokabular-Kopie — nie Freitext oder fremde URIs', () => {
    expect(setzeVokabular(BAUM, 'b', 'fach', ['http://example.org/x'], W)).toEqual({ grund: 'wert' });
    expect(setzeVokabular(BAUM, 'b', 'fach', [CHEMIE, 'Physik'], W)).toEqual({ grund: 'wert' });
    expect(setzeVokabular(BAUM, 'b', 'fach', [SEK1], W)).toEqual({ grund: 'wert' });
    expect(setzeRahmen(BAUM, W, 'stufe', [SEK1, PHYSIK])).toEqual({ grund: 'wert' });
    expect(setzeRahmen(BAUM, W, 'rolle', ['Lehrer'])).toEqual({ grund: 'wert' });
    // was ein Punkt an Fremdem trägt, fällt beim Bereinigen weg
    const [k] = bereinigt([p('a', 'A', { properties: { [FACH]: ['Physik', 'http://x.org/a', CHEMIE] } })], 'X');
    expect(k.properties?.[FACH]).toEqual([CHEMIE]);
  });

  it('MS-E7: von Hand bis 500 Werte je Feld (die Generierung nimmt 20); ein bekanntes Hochschulfach bleibt wählbar', () => {
    expect(VOKABULAR_WERTE).toBe(500);
    // jedes bekannte Fach (70 + Hochschulfächer, rund 410) — weniger als die Grenze, nichts lehnt ab
    const alle = [...optionen('fach').map((o) => o.uri),
      ...HOCHSCHULFAECHER.split(' ').map((n) => `http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/${n}`)];
    expect(alle.length).toBeGreaterThan(30);
    expect(alle.length).toBeLessThanOrEqual(VOKABULAR_WERTE);
    const dreissig = alle.slice(0, 30);
    const gesetzt = ok(setzeVokabular(BAUM, 'b', 'fach', dreissig, W));
    expect(finde(gesetzt, 'b')!.knoten.properties?.[FACH]).toHaveLength(30);
    expect(ok(setzeRahmen(BAUM, W, 'fach', dreissig)).wurzel.frame?.discipline_uri).toHaveLength(30);
    expect(ok(setzeRahmen(BAUM, W, 'fach', alle)).wurzel.frame?.discipline_uri).toHaveLength(alle.length);
    const HS = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/n0';
    const hs = finde(ok(setzeVokabular(BAUM, 'b', 'fach', [HS, CHEMIE], W)), 'b')!.knoten;
    expect(hs.properties?.[FACH]).toEqual([HS, CHEMIE]);
  });

  it('Rahmen setzen (MS-1): eine Liste ersetzt den Rahmen des Felds, die anderen Felder bleiben', () => {
    const mehrere: Wurzel = { title: 'T', frame: { discipline_uri: [PHYSIK, CHEMIE], intended_end_user_role_uri: [LEHRER] } };
    const r = ok(setzeRahmen(BAUM, mehrere, 'fach', [CHEMIE]));
    expect(r.wurzel.frame).toEqual({ discipline_uri: [CHEMIE], educational_context_uri: [],
      intended_end_user_role_uri: [LEHRER] });
    const stufe = ok(setzeRahmen(BAUM, mehrere, 'stufe', [SEK1]));
    expect(stufe.wurzel.frame).toMatchObject({ educational_context_uri: [SEK1], discipline_uri: [PHYSIK, CHEMIE] });
    const beide = ok(setzeRahmen(BAUM, W, 'fach', [PHYSIK, `${CHEMIE}/`, PHYSIK]));
    expect(beide.wurzel.frame?.discipline_uri).toEqual([PHYSIK, CHEMIE]);
  });

  it('keine Vorgabe: der Rahmen wird leer, Punkte „wie Vorgabe“ verlieren den Wert', () => {
    const baum: Baum = [p('a', 'A', { properties: { [FACH]: [PHYSIK] } })];
    const r = ok(setzeRahmen(baum, W, 'fach', []));
    expect(r.wurzel.frame?.discipline_uri).toEqual([]);
    expect(r.baum[0].properties).not.toHaveProperty(FACH);
    const ohne = ok(setzeRahmen(BAUM, W, 'stufe', []));
    ohne.baum.forEach((k, i) => expect(k).toBe(BAUM[i]));    // nichts geändert: unberührt
  });

  it('Punkte „wie Vorgabe“ folgen dem neuen Rahmen; Bestand und Vorschläge werden changed, eigene Werte bleiben', () => {
    const baum: Baum = [
      mit('a', 'A', [p('a1', 'A1', { properties: { [FACH]: [PHYSIK] } })]),
      p('b', 'B', { status: 'unchanged', properties: { [FACH]: [PHYSIK] } }),
      p('c', 'C', { status: 'suggested', confidence: 0.5 }),
      p('d', 'D', { status: 'unchanged', properties: { [FACH]: [CHEMIE] } }),
    ];
    const r = ok(setzeRahmen(baum, W, 'fach', [CHEMIE]));
    expect(r.baum[0].properties?.[FACH]).toEqual([CHEMIE]);
    expect(r.baum[0].subcollections?.[0].properties?.[FACH]).toEqual([CHEMIE]);
    expect(r.baum[1]).toMatchObject({ status: 'changed', properties: { [FACH]: [CHEMIE] } });
    // TV-8 (Review, NIT 7): ein Rahmenwechsel ist eine Feldänderung — wie setzeFelder
    expect(r.baum[2]).toMatchObject({ status: 'changed', properties: { [FACH]: [CHEMIE] } });
    expect(r.baum[2]).not.toHaveProperty('confidence');
    expect(r.baum[3]).toBe(baum[3]);                      // eigener Wert (jetzt gleich dem Rahmen), unberührt
  });

  it('MS-1: „wie Vorgabe“ ist ein Mengenvergleich — gleiche Werte in anderer Reihenfolge folgen dem Rahmen', () => {
    const zwei: Wurzel = { title: 'T', frame: { discipline_uri: [PHYSIK, CHEMIE] } };
    const baum: Baum = [
      p('a', 'A', { status: 'new', properties: { [FACH]: [CHEMIE, PHYSIK] } }),
      p('b', 'B', { status: 'moved', properties: { [FACH]: [CHEMIE] } }),
    ];
    expect(eigeneWerte(baum[0], zwei, 'fach')).toEqual([]);
    const r = ok(setzeRahmen(baum, zwei, 'fach', [PHYSIK]));
    expect(r.baum[0]).toMatchObject({ status: 'new', properties: { [FACH]: [PHYSIK] } });
    expect(r.baum[1]).toBe(baum[1]);
  });

  it('ein neuer Punkt trägt Titel, abgeleiteten Kurztitel und die Werte des Rahmens', () => {
    expect(neuerPunkt('n', 'Ausbreitung des Lichts im Raum', W)).toEqual({
      key: 'n', title: 'Ausbreitung des Lichts im Raum', shorttitle: 'Ausbreitung des', status: 'new',
      properties: { 'cm:title': ['Ausbreitung des Lichts im Raum'], 'ccm:collectionshorttitle': ['Ausbreitung des'],
        [FACH]: [PHYSIK] },
      contents: [], subcollections: [],
    });
  });
});
