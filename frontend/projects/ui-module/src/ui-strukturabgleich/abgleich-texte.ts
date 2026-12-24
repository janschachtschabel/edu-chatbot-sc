/**
 * Texte von `ui_strukturabgleich` (Paket U4), Deutsch und Englisch. Zahlen über `Intl.NumberFormat`,
 * Einzahl/Mehrzahl über `Intl.PluralRules` — nie zusammengesetzt. Fremdtext (Titel) setzt das Element
 * immer als `textContent`. Zahl und
 * Einheit hält ein geschütztes Leerzeichen zusammen. Das Repository heißt sichtbar edu-sharing (Plan 2026-12-24, UE-1).
 */
export type Sprache = 'de' | 'en';
export type Art = 'vorhanden' | 'aehnlich' | 'neu';

interface AbgleichTexte {
  marke: string;
  ohneEntwurf: string;
  mit: string;
  ohneTitel: string;
  art: Record<Art, string>;
  nichtGefunden: string;
  zusammenfassung: (z: { vorhanden: number; aehnlich: number; neu: number; ungewiss: number; nurInWlo: number }) => string;
  inhalte: (n: number) => string;
  inEdu: string;
  nurInWlo: (gezeigt: number, gesamt: number) => string;
  nurInWloLeer: string;
  ebene: (n: number) => string;
  unter: (titel: string) => string;
  gekuerzt: string;
  unvollstaendig: string;
  nurBisEbene: (n: number) => string;
  direkt: string;
  leer: string;
  oeffnet: string;
  treffer: (n: number) => string;
  legende: string;
  baum: string;
  allesAuf: string;
  allesZu: string;
  genauer: string;
  summe: (z: { neu: number; ungewiss: number; aehnlich: number; luecken: number }) => string;
  luecke: string;
  luecken: (n: number) => string;
  lueckenHinweis: (bis: number) => string;
  geraten: string;
  geratenHinweis: string;
  gezaehltVon: (gezaehlt: number, alle: number) => string;
  nichtZustande: string;
  gesperrt: string;
  keineLuecken: (bis: number) => string;
  nichtGezaehlt: string;
  filterUnbekannt: string;
  beispiele: string;
}

function zahl(sprache: Sprache, n: number): string {
  return new Intl.NumberFormat(sprache).format(n);
}

function mehrzahl(sprache: Sprache, n: number, eins: string, viele: string): string {
  return new Intl.PluralRules(sprache).select(n) === 'one' ? eins : viele;
}

const DE: AbgleichTexte = {
  marke: 'Abgleich',
  ohneEntwurf: 'mit edu-sharing',
  mit: 'mit der Sammlung',
  ohneTitel: 'in edu-sharing',
  art: { vorhanden: 'Vorhanden', aehnlich: 'Ähnlich', neu: 'Neu' },
  nichtGefunden: 'Nicht gefunden',
  zusammenfassung: (z) => `${zahl('de', z.vorhanden)} vorhanden · ${zahl('de', z.aehnlich)} ähnlich · ${zahl('de', z.neu)} neu · ${z.ungewiss ? `${zahl('de', z.ungewiss)} nicht gefunden · ` : ''}${zahl('de', z.nurInWlo)} nur in edu-sharing`,
  inhalte: (n) => `${zahl('de', n)}\u00a0${mehrzahl('de', n, 'Inhalt', 'Inhalte')}`,
  inEdu: 'in edu-sharing:',
  nurInWlo: (gezeigt, gesamt) => (gezeigt < gesamt
    ? `Nur in edu-sharing (${zahl('de', gezeigt)} von ${zahl('de', gesamt)})` : `Nur in edu-sharing (${zahl('de', gesamt)})`),
  nurInWloLeer: 'Jede Sammlung hat einen Knoten im Entwurf.',
  ebene: (n) => `Ebene ${n}`,
  unter: (titel) => `unter ${titel}`,
  gekuerzt: 'Die Sammlung ist größer als hier gezeigt. „Nicht gefunden“ heißt: dort nicht mitgeliefert, nicht sicher neu.',
  unvollstaendig: 'Die Sammlung wurde nicht vollständig gelesen. „Nicht gefunden“ heißt: dort nicht gelesen, nicht sicher neu.',
  nurBisEbene: (n) => `Gezählt wird nur für Ebene 1 bis ${n}.`,
  direkt: 'Die Zahl der Inhalte zählt, was direkt in einer Sammlung liegt.',
  leer: 'Der Entwurf hat keine Knoten zum Abgleichen.',
  oeffnet: 'öffnet in einem neuen Tab',
  treffer: (n) => `${zahl('de', n)}\u00a0Treffer`,
  legende: 'Inhalte: in der Sammlung · Treffer: in ganz edu-sharing',
  baum: 'Knoten des Entwurfs im Abgleich',
  allesAuf: 'Alles aufklappen',
  allesZu: 'Alles zuklappen',
  genauer: 'Genauer',
  summe: (z) => `darunter ${[z.neu && `${zahl('de', z.neu)} neu`, z.ungewiss && `${zahl('de', z.ungewiss)} nicht gefunden`,
    z.aehnlich && `${zahl('de', z.aehnlich)} ähnlich`].filter(Boolean).join(', ') || 'alle vorhanden'}${z.luecken ? `, ${zahl('de', z.luecken)} ${mehrzahl('de', z.luecken, 'Lücke', 'Lücken')}` : ''}`,
  luecke: 'Lücke',
  luecken: (n) => `Lücken (${zahl('de', n)})`,
  lueckenHinweis: (bis) => `Lücken sind Knoten mit höchstens ${zahl('de', bis)} Treffern in ganz edu-sharing – nicht nur in dieser Sammlung.`,
  geraten: '(geschätzt)',
  geratenHinweis: '„(geschätzt)“ heißt: Fach oder Stufe sind geschätzt.',
  gezaehltVon: (g, a) => `${zahl('de', g)} von ${zahl('de', a)} Knoten gezählt`,
  nichtZustande: 'Die Zählung kam nicht zustande – über Lücken lässt sich nichts sagen.',
  gesperrt: 'Treffer zu zählen ist hier gerade nicht möglich.',
  keineLuecken: (bis) => `Zu jedem gezählten Knoten gibt es in edu-sharing mehr als ${zahl('de', bis)} Treffer.`,
  nichtGezaehlt: 'nicht gezählt',
  filterUnbekannt: 'Treffer ließen sich nicht zählen: Fach oder Bildungsstufe des Entwurfs kennt edu-sharing nicht.',
  beispiele: 'Beispiele:',
};

const EN: AbgleichTexte = {
  marke: 'Comparison',
  ohneEntwurf: 'with edu-sharing',
  mit: 'with the collection',
  ohneTitel: 'in edu-sharing',
  art: { vorhanden: 'Exists', aehnlich: 'Similar', neu: 'New' },
  nichtGefunden: 'Not found',
  zusammenfassung: (z) => `${zahl('en', z.vorhanden)} exist · ${zahl('en', z.aehnlich)} similar · ${zahl('en', z.neu)} new · ${z.ungewiss ? `${zahl('en', z.ungewiss)} not found · ` : ''}${zahl('en', z.nurInWlo)} only in edu-sharing`,
  inhalte: (n) => `${zahl('en', n)}\u00a0${mehrzahl('en', n, 'item', 'items')}`,
  inEdu: 'in edu-sharing:',
  nurInWlo: (gezeigt, gesamt) => (gezeigt < gesamt
    ? `Only in edu-sharing (${zahl('en', gezeigt)} of ${zahl('en', gesamt)})` : `Only in edu-sharing (${zahl('en', gesamt)})`),
  nurInWloLeer: 'Every collection has a node in the draft.',
  ebene: (n) => `Level ${n}`,
  unter: (titel) => `under ${titel}`,
  gekuerzt: 'The collection is larger than shown here. “Not found” means: not delivered there, not surely new.',
  unvollstaendig: 'The collection was not read completely. “Not found” means: not read there, not surely new.',
  nurBisEbene: (n) => `Only levels 1 to ${n} are counted.`,
  direkt: 'The number of items counts what lies directly in a collection.',
  leer: 'The draft has no nodes to compare.',
  oeffnet: 'opens in a new tab',
  treffer: (n) => `${zahl('en', n)}\u00a0${mehrzahl('en', n, 'match', 'matches')}`,
  legende: 'Items: in the collection · matches: in all of edu-sharing',
  baum: 'Nodes of the draft in the comparison',
  allesAuf: 'Expand all',
  allesZu: 'Collapse all',
  genauer: 'Details',
  summe: (z) => `below: ${[z.neu && `${zahl('en', z.neu)} new`, z.ungewiss && `${zahl('en', z.ungewiss)} not found`,
    z.aehnlich && `${zahl('en', z.aehnlich)} similar`].filter(Boolean).join(', ') || 'all exist'}${z.luecken ? `, ${zahl('en', z.luecken)} ${mehrzahl('en', z.luecken, 'gap', 'gaps')}` : ''}`,
  luecke: 'Gap',
  luecken: (n) => `Gaps (${zahl('en', n)})`,
  lueckenHinweis: (bis) => `Gaps are nodes with at most ${zahl('en', bis)} matches in all of edu-sharing – not just in this collection.`,
  geraten: '(estimated)',
  geratenHinweis: '“(estimated)” means: subject or level are estimated.',
  gezaehltVon: (g, a) => `${zahl('en', g)} of ${zahl('en', a)} nodes counted`,
  nichtZustande: 'The count did not come through – nothing can be said about gaps.',
  gesperrt: 'Counting matches is not possible here right now.',
  keineLuecken: (bis) => `Every counted node has more than ${zahl('en', bis)} matches in edu-sharing.`,
  nichtGezaehlt: 'not counted',
  filterUnbekannt: 'Matches could not be counted: edu-sharing does not know the subject or level of the draft.',
  beispiele: 'Examples:',
};

export function texte(sprache: Sprache): AbgleichTexte {
  return sprache === 'en' ? EN : DE;
}
