#!/usr/bin/env node
/**
 * Erzeugt die Vokabular-Auswahl des Strukturentwurfs (Plan 2026-12-15, RE-12/TE-4).
 *
 * Quelle: backend/src/boerdi/themenbaum_v2/daten/{discipline,educationalContext,intendedEndUserRole}.json
 * (Schnappschuss des Themenbaumgenerators, `entries`). Ausgabe (erzeugt, nie von Hand ändern):
 *   projects/ui-module/src/ui-strukturentwurf/entwurf-vokabular.generated.ts — je Feld (fach, stufe,
 *   rolle) die Optionen `{uri, label}`, nach Label sortiert (casefold, wie `vokabular.optionen` im
 *   Backend). So wählt das Modul ohne Netz aus genau den Werten, die das Backend prüft. Dazu
 *   `ALT`: Alternativlabels je Feld als `[label, uri]` (wie `vokabular.uri_fuer` im Backend).
 *   `HOCHSCHULFAECHER` (TV-8, Review MINOR 3): die Kennungen der Hochschulfächersystematik
 *   (`hochschulfaechersystematik.json`), die das Backend beim Fach ebenfalls kennt — nur die
 *   URI-Enden, durch Leerzeichen getrennt, ohne Labels (die wären fürs Modul-Budget zu groß).
 *
 * Aufruf: node scripts/entwurf-vokabular.mjs [--pruefen]
 *   --pruefen schreibt nichts und endet mit 1, wenn die Ausgabe veraltet ist (CI).
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const FELDER = { fach: 'discipline', stufe: 'educationalContext', rolle: 'intendedEndUserRole' };

/** Wie Pythons `str.casefold()` für die Labels der Vokabulare (ß → ss). */
const faltung = (text) => text.toLowerCase().replace(/ß/g, 'ss');

export function optionen(eintraege) {
  return eintraege
    .map((e) => ({ uri: e.uri, label: e.label }))
    .sort((a, b) => {
      const x = faltung(a.label);
      const y = faltung(b.label);
      return x < y ? -1 : x > y ? 1 : 0;
    });
}

/** Gemeinsamer Anfang aller URIs der Hochschulfächersystematik. */
export const HOCHSCHUL_PRAEFIX = 'http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/';

export function erzeugeText(daten) {
  const zeilen = [
    '// ERZEUGT von `node scripts/entwurf-vokabular.mjs` aus backend/src/boerdi/themenbaum_v2/daten/ — nicht von Hand ändern.',
    "import type { VokabularOption } from './entwurf-vokabular';",
    '',
  ];
  const staende = [];
  for (const [feld, name] of Object.entries(FELDER)) {
    const schema = daten[name];
    staende.push(schema.generated_at);
    zeilen.push(`export const ${feld.toUpperCase()}: readonly VokabularOption[] = [`);
    for (const o of optionen(schema.entries ?? [])) zeilen.push(`  ${JSON.stringify(o)},`);
    zeilen.push('];', '');
  }
  zeilen.push('/** Alternativlabels (klein) → URI, wie `vokabular.uri_fuer`. */',
    'export const ALT: Readonly<Record<string, readonly (readonly [string, string])[]>> = {');
  for (const [feld, name] of Object.entries(FELDER)) {
    const paare = (daten[name].entries ?? []).flatMap((e) => (e.alt ?? []).map((a) => [a.toLowerCase(), e.uri]));
    zeilen.push(`  ${feld}: [`, ...paare.map((x) => `    ${JSON.stringify(x)},`), '  ],');
  }
  zeilen.push('};', '');
  const hochschule = (daten.hochschulfaechersystematik?.entries ?? []).map((e) => {
    if (!e.uri.startsWith(HOCHSCHUL_PRAEFIX)) throw new Error(`Hochschulfach außerhalb des Schemas: ${e.uri}`);
    return e.uri.slice(HOCHSCHUL_PRAEFIX.length);
  });
  zeilen.push('/** Die URI-Enden der Hochschulfächersystematik (Fach), durch Leerzeichen getrennt. */',
    `export const HOCHSCHULFAECHER = ${JSON.stringify([...new Set(hochschule)].sort().join(' '))};`, '');
  zeilen.push(`/** Ältestes \`generated_at\` der Schnappschüsse. */`, `export const STAND = ${JSON.stringify(staende.sort()[0])};`, '');
  return zeilen.join('\n');
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..');
  const quelle = join(frontend, '..', 'backend', 'src', 'boerdi', 'themenbaum_v2', 'daten');
  const ziel = join(frontend, 'projects', 'ui-module', 'src', 'ui-strukturentwurf', 'entwurf-vokabular.generated.ts');
  const daten = Object.fromEntries([...Object.values(FELDER), 'hochschulfaechersystematik'].map((name) =>
    [name, JSON.parse(readFileSync(join(quelle, `${name}.json`), 'utf8').replace(/^\uFEFF/, ''))]));
  const text = erzeugeText(daten);
  const alt = existsSync(ziel) ? readFileSync(ziel, 'utf8').replace(/\r\n/g, '\n') : null;
  if (alt === text) {
    console.log('Vokabular des Strukturentwurfs: aktuell');
  } else if (process.argv.includes('--pruefen')) {
    console.error('Veraltet: entwurf-vokabular.generated.ts — node scripts/entwurf-vokabular.mjs ausführen.');
    process.exit(1);
  } else {
    writeFileSync(ziel, text);
    console.log('geschrieben: entwurf-vokabular.generated.ts');
  }
}
