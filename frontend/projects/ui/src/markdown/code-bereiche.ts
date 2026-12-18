/**
 * Vorverarbeitung nur außerhalb von Code (Plan 2026-12-17, Teil B, 3. Review).
 *
 * Der Renderer ersetzt vor `marked` Backend-Marker (Canvas, `@@ICON:…@@`) und wandelt LaTeX. In
 * einem Code-Zaun oder Inline-Code steht aber wörtlicher Text — etwa die Angaben, die die Person
 * in der Bestätigungs-Box prüft. Ersetzt der Renderer dort, sieht sie etwas anderes, als gesendet
 * wird. Darum: Zäune (``` und ~~~, mindestens drei, geschlossen nur von einem gleichartigen,
 * mindestens so langen Zaun — wie CommonMark) und Code-Spans (gleich lange Backtick-Läufe)
 * bleiben unberührt; nur der Rest geht durch `fn`.
 */

const _OEFFNEN = /^ {0,3}(`{3,}|~{3,})/;
// Ein Code-Span: ein Lauf von n Backticks, beendet von einem Lauf von genau n Backticks — nur
// innerhalb eines Absatzes; ein maskierter Rückstrich (ungerade viele `\` davor) öffnet nichts
// (Nach-Review MINOR-A: sonst galt Text als Code, den marked als Text zeigt).
const _SPAN = /(?<=(?:^|[^\\`])(?:\\\\)*)(`+)(?!`)(?:(?!\n[ \t]*\n)[\s\S])*?(?<!`)\1(?!`)/g;

function _ohneSpans(text: string, fn: (s: string) => string): string {
  let aus = '';
  let pos = 0;
  for (const m of text.matchAll(_SPAN)) {
    aus += fn(text.slice(pos, m.index)) + m[0];
    pos = (m.index ?? 0) + m[0].length;
  }
  return aus + fn(text.slice(pos));
}

/** `md` mit `fn` auf alles außerhalb von Code-Zäunen und Code-Spans angewandt. */
export function ausserhalbVonCode(md: string, fn: (s: string) => string): string {
  // CRLF wie marked: als Zeilenende (Nach-Review MINOR-A — sonst schloss kein Zaun).
  const zeilen = md.replace(/\r\n?/g, '\n').split('\n');
  const teile: string[] = [];
  let frei: string[] = [];
  let zaun: { zeichen: string; laenge: number } | null = null;
  const freiAbgeben = (): void => {
    if (frei.length) teile.push(_ohneSpans(frei.join('\n'), fn));
    frei = [];
  };
  for (const zeile of zeilen) {
    if (zaun) {
      teile.push(zeile);
      const zu = zeile.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/);
      if (zu && zu[1][0] === zaun.zeichen && zu[1].length >= zaun.laenge) zaun = null;
      continue;
    }
    const auf = zeile.match(_OEFFNEN);
    // Ein Backtick-Zaun darf in seiner Infozeile keinen Backtick tragen (CommonMark).
    if (auf && !(auf[1][0] === '`' && zeile.slice(auf[0].length).includes('`'))) {
      freiAbgeben();
      teile.push(zeile);
      zaun = { zeichen: auf[1][0], laenge: auf[1].length };
      continue;
    }
    frei.push(zeile);
  }
  freiAbgeben();
  return teile.join('\n');
}
