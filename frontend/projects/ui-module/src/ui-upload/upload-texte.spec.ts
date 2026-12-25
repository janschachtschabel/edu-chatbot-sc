import { describe, expect, it } from 'vitest';

import manifest from './manifest.json';
import { groesse, texte } from './upload-texte';
import { uebertragenTexte } from './upload-uebertragen-texte';

/** Alle Texte eines Katalogs: Zeichenketten direkt, Funktionen über ihren Quelltext (Vorlagen). */
function alleTexte(wert: unknown): string[] {
  if (typeof wert === 'string') return [wert];
  if (typeof wert === 'function') return [String(wert)];
  if (wert && typeof wert === 'object') return Object.values(wert).flatMap(alleTexte);
  return [];
}

describe('Texte ui_upload (U3-1a)', () => {
  it('jede Warnung und jede Rolle gibt es auf Deutsch und Englisch, nicht gleich', () => {
    const de = texte('de');
    const en = texte('en');
    expect(Object.keys(en.warnung).sort()).toEqual(Object.keys(de.warnung).sort());
    for (const k of Object.keys(de.warnung) as (keyof typeof de.warnung)[]) {
      expect(de.warnung[k](3)).not.toBe(en.warnung[k](3));
    }
    expect(Object.keys(en.rolle).sort()).toEqual(Object.keys(de.rolle).sort());
  });

  it('Einzahl und Mehrzahl, Zahlen je Sprache formatiert', () => {
    expect(texte('de').dateien(1)).toBe('1 Datei');
    expect(texte('de').dateien(1234)).toBe('1.234 Dateien');
    expect(texte('en').dateien(1234)).toBe('1,234 files');
    expect(texte('en').ordner(1)).toBe('1 folder');
  });

  it('Größen in kB und MB mit einer Nachkommastelle', () => {
    expect(groesse('de', 1_500_000)).toBe('1,5 MB');
    expect(groesse('en', 1_500_000)).toBe('1.5 MB');
    expect(groesse('de', 12_300)).toBe('12 kB');
    expect(groesse('de', 10)).toBe('1 kB');
  });

  // Plan 2026-11-16, TG-1 (G-E4): das Upload-Feld stellt nur bereit — kein Knopf und kein Text nennt
  // ein Ziel wie den Themenbaum; was mit den Daten geschieht, klären Ablauf oder KI danach.
  it('TG-1: kein Text des Moduls nennt einen Themenbaum (de/en)', () => {
    for (const sprache of ['de', 'en'] as const) {
      const saetze = [...alleTexte(texte(sprache)), ...alleTexte(uebertragenTexte(sprache))];
      expect(saetze.length).toBeGreaterThan(50);
      expect(saetze.filter((s) => /themenbaum|topic.?tree/i.test(s))).toEqual([]);
    }
  });

  // Plan 2026-12-24, UE-1: sichtbar heißt das Repository edu-sharing; wo es nur um die Anmeldung geht, steht kein Name
  it('UE-1: kein sichtbarer Text des Moduls nennt WLO, Anmeldesätze nennen kein Repository (de/en)', () => {
    for (const sprache of ['de', 'en'] as const) {
      const t = texte(sprache);
      const u = uebertragenTexte(sprache);
      const saetze = [...alleTexte(t), ...alleTexte(u)];
      expect(saetze.length).toBeGreaterThan(50);
      expect(saetze.filter((s) => /WLO|WirLernenOnline/.test(s))).toEqual([]);
      for (const satz of [t.lesenNachAnmeldung, t.chatFehler.nur_angemeldet, u.fehler.nur_angemeldet, u.fehler.anmeldungen]) {
        expect(satz).not.toMatch(/edu-sharing/);
      }
    }
  });

  // UE-3: was vor dem Klick ohne Aufklappen dasteht, bleibt sachlich vollständig
  it('UE-3: vor dem Klick stehen Ziel, Dauer, KI und was neu gesetzt wird (de/en)', () => {
    const de = texte('de');
    const en = texte('en');
    // Chat: Namen und Text an Chat und KI-Modell, nur der Text bleibt, wie lange, der Entwurf als Ausnahme
    expect(de.kurzChat(24)).toBe('Der Chat und sein KI-Modell lesen Ordner- und Dateinamen und den Text; die Dateien selbst speichert er nicht. '
      + '24 Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht, ein Entwurf daraus bleibt.');
    expect(en.kurzChat(24)).toBe('The chat and its AI model read folder and file names and the text; the files themselves are not kept. '
      + '24 hours after last use the text is no longer available and will be deleted, a draft made from it stays.');
    // WLO vor der Vorschau: Karte (Ort, Dauer), Häkchen (KI, neu gesetzt), kurzer Satz (Namen, noch nichts abgelegt)
    expect(de.zeileWlo).toBe('Die Dateien bleiben in deinem Bereich in edu-sharing, bis du sie löschst.');
    expect(en.zeileWlo).toBe('The files stay in your area in edu-sharing until you delete them.');
    expect(en.hakenHinweis).toBe('An AI reads the text and sets title, description, keywords, subject, level, audience, type and language anew.');
    expect(de.kurzWlo).toBe('Die Vorschau legt noch nichts ab. Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.');
    expect(en.kurzWlo).toBe('The preview does not store anything yet. Folder and file names go to the chat and its AI model.');
    // Review: ohne Häkchen liest der Chat eine Gliederung trotzdem — nie „nur abgelegt“
    expect([de.hakenAus, en.hakenAus]).toEqual(['Ohne Häkchen entstehen keine Metadaten.', 'Without the tick, no metadata is created.']);
    // Review: was danach an das KI-Modell des Chats geht
    expect([de.entwurf(true, true), de.entwurf(true, false), de.entwurf(false, true), de.entwurf(false, false)]).toEqual([
      ' Für einen Entwurf liest das Chat-Modell danach auch die Metadaten und den Text der Gliederung.',
      ' Für einen Entwurf liest das Chat-Modell danach auch die Metadaten.',
      ' Für einen Entwurf liest das Chat-Modell danach auch den Text der Gliederung.', '']);
    expect([en.entwurf(true, true), en.entwurf(true, false), en.entwurf(false, true), en.entwurf(false, false)]).toEqual([
      ' For a draft, the chat model then also reads the metadata and the text of the outline.',
      ' For a draft, the chat model then also reads the metadata.',
      ' For a draft, the chat model then also reads the text of the outline.', '']);
    // über dem Knopf, der ablegt: der ganze Satz; er zitiert den Knopf wörtlich
    expect(de.datenschutzWlo).toBe('Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. „In edu-sharing ablegen und erschließen“ legt die Dateien '
      + 'in deinem Bereich in edu-sharing ab; dort bleiben sie, bis du sie löschst. Eine KI liest ihren Text und setzt Titel, '
      + 'Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu.');
    for (const sprache of ['de', 'en'] as const) {
      const t = texte(sprache);
      const u = uebertragenTexte(sprache);
      const zitat = (s: string) => (sprache === 'de' ? `„${s}“` : `“${s}”`);
      expect(t.datenschutzWlo).toContain(zitat(u.ablegenErschliessen));
      expect(t.datenschutzWloOhne).toContain(zitat(u.ablegen));
      expect(t.datenschutzChat(24)).toContain(zitat(t.hierLesen));
      expect(t.lesenNachAnmeldung).toContain(zitat(t.ort.chat));
      expect(t.chatFehler.ort_nicht_erlaubt).toContain(zitat(t.ort.chat));
      expect(t.ablageNachAnmeldung(true)).toContain(zitat(t.ort.wlo));
      expect(t.ablageNachAnmeldung(false)).toContain(zitat(t.ortWloAblegen));
      // „Genauer“ lässt diesen Satz weg, weil er schon darüber steht (`satzTeile`)
      for (const satz of [t.datenschutzWlo, t.datenschutzWloOhne, t.datenschutzChat(24)]) expect(satz.startsWith(`${t.namenAnChat} `)).toBe(true);
    }
  });

  // Plan 2026-11-17, Paket U4: ein Weg. Plan 2026-11-20, P2 (§4 Wortlaut): Frage, Orte und ein Knopf je Ort —
  // „Dateien lesen“ (Chat), „Zur Vorschau“ (WLO, der Klick legt noch nichts ab)
  it('P2/UE-2: Frage, Orte und Knöpfe (de/en)', () => {
    const de = texte('de');
    const en = texte('en');
    expect([de.frage, de.ort.chat, de.ort.wlo, de.ortWloAblegen, de.hierLesen, de.zurVorschau, de.nurNamen]).toEqual([
      'Was soll mit den Dateien passieren?', 'Nur lesen', 'Lesen und erschließen',
      'In edu-sharing ablegen', 'Dateien lesen', 'Zur Vorschau', 'Nur Namen lesen (Inhalte bleiben auf deinem Gerät)']);
    expect([en.frage, en.ort.chat, en.ort.wlo, en.ortWloAblegen, en.hierLesen, en.zurVorschau, en.nurNamen]).toEqual([
      'What should happen to the files?', 'Read only', 'Read and enrich', 'Store in edu-sharing',
      'Read files', 'Go to preview', 'Read names only (contents stay on your device)']);
    // zweites Review, 2: die Frist beginnt bei jeder Nutzung neu; Review der Oberfläche, 9: „ohne Anmeldung“
    // nur, wenn die Schalter es tragen; Paket C: „auch von Scans“ nur mit Texterkennung
    expect(de.erklaerChat(10, 24, true, true)).toBe('Nichts wird in edu-sharing abgelegt, keine Anmeldung nötig. Der Chat '
      + 'liest den Text (auch von Scans). 24 Stunden nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht. Bis 10 Dateien.');
    expect(de.erklaerChat(1, 1, false, false)).toBe('Nichts wird in edu-sharing abgelegt. Der Chat liest den Text. '
      + '1 Stunde nach der letzten Nutzung ist der Text nicht mehr abrufbar und wird gelöscht. Bis 1 Datei.');
    expect(en.erklaerChat(10, 24, false, false)).toBe('Nothing is stored in edu-sharing. The chat reads the text. '
      + '24 hours after last use the text is no longer available and will be deleted. Up to 10 files.');
    expect(de.erklaerWlo(true)).toBe('Deine Dateien werden Inhalte in deinem persönlichen Bereich in edu-sharing und bleiben dort. '
      + 'Eine KI liest den Text und erzeugt daraus Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache. Das dauert ein paar Minuten.');
    expect(de.erklaerWlo(false)).toBe('Deine Dateien werden Inhalte in deinem persönlichen Bereich in edu-sharing und bleiben dort.');
    // Review P2, Befund 3: der Grund in Klammern (Plan §4), ohne Code ohne Klammer
    expect(de.erklaerWloOhne(null)).toBe('Deine Dateien werden Inhalte in deinem persönlichen Bereich in edu-sharing und bleiben dort. '
      + 'Metadaten lassen sich gerade nicht erzeugen.');
    expect(de.erklaerWloOhne(de.ohneFlow.flow_nicht_freigegeben)).toContain('erzeugen (in diesem Chat nicht freigegeben).');
    expect(en.erklaerWloOhne(en.ohneFlow.dienst_nicht_erreichbar))
      .toContain('Metadata cannot be created right now (the service for it cannot be reached right now).');
    expect(Object.keys(en.ohneFlow)).toEqual(Object.keys(de.ohneFlow));
    expect([de.haken, de.hakenHinweis]).toEqual(['Metadaten erzeugen',
      'Eine KI liest den Text und setzt Titel, Beschreibung, Schlagworte, Fach, Stufe, Zielgruppe, Typ und Sprache neu.']);
    // Review P2, Befund 3: der Weg zur Anmeldung ist der Konto-Knopf in der Eingabezeile
    expect(de.nichtWaehlbar(de.gesperrt.nur_angemeldet)).toBe('nicht wählbar – melde dich über den Konto-Knopf unten an');
    expect(en.nichtWaehlbar(en.gesperrt.nur_angemeldet)).toBe('not available – sign in with the account button below');
    // Review P2, Befund 4: „ignorieren“ heißt in der Oberfläche „Nicht verwenden“
    expect(de.zuVieleStapel(200)).toBe('höchstens 200 Dateien auf einmal – bitte einige auf „Nicht verwenden“ stellen');
    expect(en.zuVieleStapel(200)).toBe("at most 200 files at once – please set some to “Don't use”");
    expect(de.mitAnmeldung(de.zuVieleHier(10))).toBe('zu viele Dateien für hier (höchstens 10) – mit Anmeldung geht es über edu-sharing');
    // Review TG-1, m4: der Name von „Weiter“ trägt die Beschriftung und sagt, was gesendet wird
    expect([de.gelesenBereit(1), en.gelesenBereit(1), en.gelesenBereit(2)]).toEqual([
      'Gelesen: 1 Datei. Mit „Weiter“ schickst du sie ab.', 'Read: 1 file. Use “Continue” to send it.',
      'Read: 2 files. Use “Continue” to send them.']);
    expect(de.weiterNachLesenName.startsWith(de.weiterNachLesen)).toBe(true);
    expect(en.weiterNachLesenName.startsWith(en.weiterNachLesen)).toBe(true);
  });

  // Review P1, NIT 7: in den Worten der Option „Nicht verwenden“; UK-E2: ein Kästchen statt zweier Knöpfe
  it('das Ordner-Kästchen spricht wie die Option „Nicht verwenden“ (de/en)', () => {
    const de = texte('de');
    const en = texte('en');
    expect([de.verwenden, de.verwendenIn('A'), de.vonDateien(2, 3), de.vonDateien(0, 1)])
      .toEqual(['verwenden', 'Dateien in A verwenden', '2 von 3 Dateien', '0 von 1 Datei']);
    expect([en.verwenden, en.verwendenIn('A'), en.vonDateien(2, 3), en.vonDateien(0, 1)])
      .toEqual(['use', 'Use files in A', '2 of 3 files', '0 of 1 file']);
    expect(Object.keys(en.merkmal)).toEqual(Object.keys(de.merkmal));
  });

  it('U4: jeder Fehlercode „Hier im Chat“ auf Deutsch und Englisch, die Grenzen der Sitzung dabei', () => {
    expect(Object.keys(texte('en').chatFehler).sort()).toEqual(Object.keys(texte('de').chatFehler).sort());
    expect(Object.keys(texte('de').chatFehler)).toEqual(expect.arrayContaining(['grenze_anzahl', 'grenze_gesamt']));
  });

  it('Review der Oberfläche, 1: die Sätze an der Grenze nennen keinen Weg, den es dort nicht gibt', () => {
    for (const t of [texte('de'), texte('en')]) {
      // kein Satz schickt mehr ins Repository; „nur mit Namen“ hängt die Ansicht nur an, wo es den Knopf gibt
      expect(t.chatFehler.grenze_anzahl).not.toMatch(/WLO|edu-sharing|Namen|names/);
      expect(t.chatFehler.grenze_gesamt).not.toMatch(/WLO|edu-sharing|Namen|names/);
    }
    expect(texte('de').chatFehler.grenze_gesamt).toContain('Mach ohne diese weiter');
  });

  it('zweites Review, 2 und 5: Frist nach der letzten Nutzung, Entwurf im Arbeitsstand, Ausweg bei voller Sitzung', () => {
    const de = texte('de');
    const en = texte('en');
    for (const satz of [de.datenschutzChat(24), de.bleibenHier(24)]) {
      expect(satz).toContain('24 Stunden nach der letzten Nutzung');
      expect(satz).toContain('ein daraus erstellter Entwurf bleibt im Arbeitsstand');
    }
    for (const satz of [en.datenschutzChat(24), en.bleibenHier(24)]) {
      expect(satz).toContain('24 hours after last use');
      expect(satz).toContain('a draft made from them stays in your work in progress');
    }
    expect(de.sitzungVoll(24, true)).toBe('hier im Chat ist für dieses Gespräch kein Platz mehr – wieder frei nach 24 Stunden '
      + 'ohne Nutzung oder mit „Arbeitsstand löschen“ – oder in edu-sharing ablegen');
    expect(en.sitzungVoll(1, false)).toBe('no room left here in the chat for this conversation – free again after 1 hour '
      + 'without use or with “Delete work in progress”');
    expect(de.dateiVon(2, 3)).toBe('Datei 2 von 3');
    expect(en.dateiVon(2, 3)).toBe('File 2 of 3');
  });

  // Review UK, 2: die Metadaten entstehen erst im nächsten Schritt des Ablaufs, nicht beim Ablegen
  it('ab dem Senden: Verbleib und wann es Metadaten gibt (de/en)', () => {
    const de = texte('de');
    const en = texte('en');
    expect(de.bleibtWlo(true)).toBe('Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst. Metadaten entstehen erst im nächsten Schritt.');
    expect(de.bleibtWlo(false)).toBe('Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst; Metadaten entstehen dabei nicht.');
    expect(en.bleibtWlo(true)).toBe('Folder and file names go to the chat and its AI model. Stored files stay in edu-sharing until you delete them. Metadata is created only in the next step.');
    expect(en.bleibtWlo(false)).toBe('Folder and file names go to the chat and its AI model. Stored files stay in edu-sharing until you delete them; no metadata is created.');
    // unklar, ob etwas ankam: nur der Verbleib
    expect(de.bleibtWlo(null)).toBe('Ordner- und Dateinamen gehen an den Chat und sein KI-Modell. Abgelegte Dateien bleiben in edu-sharing, bis du sie löschst.');
    expect(en.bleibtWlo(null)).toBe('Folder and file names go to the chat and its AI model. Stored files stay in edu-sharing until you delete them.');
    expect([de.namenAnChat, en.namenAnChat]).toEqual(['Ordner- und Dateinamen gehen an den Chat und sein KI-Modell.', 'Folder and file names go to the chat and its AI model.']);
  });

  // Plan 2026-11-16, TG-3a (G-E1): seit dem Teil `struktur` gehen auch die Dateinamen an den Chat.
  // Paket U4: der Satz richtet sich nach dem Ort und sagt, was wohin geht und wie lange
  it('U4: der Datenschutzsatz je Ort nennt Namen, Ziel und Dauer', () => {
    for (const t of [texte('de'), texte('en')]) {
      for (const satz of [t.datenschutz, t.datenschutzChat(24), t.datenschutzWlo, t.datenschutzWloOhne]) {
        expect(satz).toMatch(/^(Ordner- und Dateinamen gehen an den Chat und sein KI-Modell|Folder and file names go to the chat and its AI model)/);
      }
    }
    expect(texte('de').datenschutzChat(6)).toContain('bis zu 6 Stunden nach der letzten Nutzung');
    expect(texte('en').datenschutzChat(6)).toContain('up to 6 hours after last use');
    expect(texte('de').datenschutzWlo).toContain('bis du sie löschst');
    expect(texte('de').zeileWlo).toContain('bis du sie löschst');
    expect(texte('de').kurzChat(1)).toContain('1 Stunde nach der letzten Nutzung ist der Text nicht mehr abrufbar');
    expect(texte('de').datenschutzWloOhne).not.toContain('Titel');
    // P2: „Zur Vorschau“ legt nichts ab — erst der Knopf mit dem Namen des Orts
    expect(texte('de').kurzWlo).toContain('Die Vorschau legt noch nichts ab.');
    expect(texte('de').datenschutzWlo).toContain('„In edu-sharing ablegen und erschließen“ legt die Dateien');
    expect(texte('de').datenschutzWloOhne).toContain('„In edu-sharing ablegen“ legt die Dateien');
    expect(texte('en').datenschutzWlo).toContain('“Store in edu-sharing and enrich” stores the files');
    expect(texte('de').datenschutzChat(6)).toContain('„Dateien lesen“ schickt');
    for (const t of [texte('de'), texte('en')]) expect(alleTexte(t).join(' ')).not.toMatch(/„Hochladen“|“Upload”/);
  });
});

// Plan 2026-11-16, TG-1: das Manifest kennt kein Ziel mehr — `zweck` neutral, der alte Wert bleibt gültig.
describe('Manifest ui_upload (TG-1)', () => {
  const antwort = manifest.antwort as unknown as {
    properties: { aktion: { enum: string[] }; dokument: { required: string[]; properties: Record<string, unknown> } };
  };
  const zweck = (s: unknown) => (s as { properties: { zweck: { enum: string[] } } }).properties.zweck.enum;

  it('kein ziel am Dokument, keine Aktion ordner_als_entwurf', () => {
    // Plan 2026-11-17, Paket U4: dazu bereitgestellt (ein Upload-Weg, Feld ort)
    expect(antwort.properties.aktion.enum).toEqual(['erfasst', 'dokument', 'uebertragen', 'bereitgestellt']);
    expect(antwort.properties.dokument.required).not.toContain('ziel');
    expect(Object.keys(antwort.properties.dokument.properties)).not.toContain('ziel');
  });

  it('zweck bereitstellen, sammlungsstruktur bleibt gültig (Rückwärts)', () => {
    expect(zweck(manifest.eingabe)).toEqual(['bereitstellen', 'sammlungsstruktur']);
    expect(zweck(manifest.dienst.parameter)).toEqual(['bereitstellen', 'sammlungsstruktur']);
    expect(manifest.beispiele.every((b) => b.daten.zweck === 'bereitstellen')).toBe(true);
  });

  it('Beschreibung und wann ohne Themenbaum-Anweisung', () => {
    const text = [manifest.beschreibung, ...manifest.wann].join(' ');
    expect(text).not.toMatch(/themenbaum|entwurf/i);
  });
});

// Plan 2026-11-16, TG-3a: das Antwortschema kennt die Dateien je Ordner, das Manifest den Teil `struktur`.
describe('Manifest ui_upload (TG-3a)', () => {
  const antwort = manifest.antwort as unknown as {
    $defs: Record<string, { required?: string[]; properties: Record<string, { items?: { $ref?: string } }> }>;
    properties: { warnungen: { items: { enum: string[] } } };
  };

  it('jede Ordnerebene trägt `dateiliste` (nicht Pflicht — alte Antworten bleiben gültig)', () => {
    const ebenen = Object.entries(antwort.$defs).filter(([name]) => name.startsWith('ordner'));
    expect(ebenen).toHaveLength(9);
    for (const [, ebene] of ebenen) {
      expect(ebene.properties['dateiliste'].items?.$ref).toBe('#/$defs/datei');
      expect(ebene.required).not.toContain('dateiliste');
    }
    // Review TG-3a–c, R3-4: der Name ist Pflicht — außer bei Rolle „ignorieren“, dort verboten
    expect(antwort.$defs['datei'].required).toEqual(['i', 'endung', 'groesse', 'rolle']);
    const datei = antwort.$defs['datei'] as unknown as {
      if: { properties: { rolle: { const: string } } }; then: unknown; else: { required: string[] } };
    expect(datei.if.properties.rolle.const).toBe('ignorieren');
    expect(datei.then).toEqual({ not: { required: ['name'] } });
    expect(datei.else.required).toEqual(['name']);
  });

  it('die Warnung namen_gekuerzt und der Teil struktur', () => {
    expect(antwort.properties.warnungen.items.enum).toContain('namen_gekuerzt');
    expect((manifest as unknown as { vorgang: { schreibt: string[] } }).vorgang.schreibt)
      // Plan 2026-11-16, TG-3d: dazu die Verweise auf alle gelesenen Strukturdokumente
      // Paket U5: metadaten (quelle chatbot) aus „Hier im Chat“
      .toEqual(['structure', 'struktur', 'document', 'strukturdokument', 'metadaten']);
  });
});
