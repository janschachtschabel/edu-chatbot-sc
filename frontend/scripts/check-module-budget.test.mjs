// Tests für scripts/check-module-budget.mjs (Paket U3-0). Lauf: node --test scripts/check-module-budget.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { pruefe } from './check-module-budget.mjs';

function verzeichnis(dateien) {
  const ort = mkdtempSync(join(tmpdir(), 'modbudget-'));
  for (const [name, inhalt] of Object.entries(dateien)) writeFileSync(join(ort, name), inhalt);
  return ort;
}

test('kleine Bündel bestehen; gemessen wird gzip', () => {
  const ort = verzeichnis({ 'ui-a.0123abcd.js': 'x'.repeat(50_000) });   // komprimiert winzig
  const { fehler, module } = pruefe(ort);
  assert.deepEqual(fehler, []);
  assert.equal(module.length, 1);
  assert.ok(module[0].gzip < 1000);
});

test('ein Bündel über der Grenze je Modul (30 kB gzip) fällt durch — für jedes Modul gleich', () => {
  // Zufallsbytes komprimieren kaum: base64 aus 31 kB ≈ 31 kB gzip. Nutzer-Entscheid 16.12.2026: keine
  // benannten Ausnahmen mehr, auch ui-upload und ui-strukturentwurf nicht.
  const inhalt = randomBytes(31_000).toString('base64');
  for (const name of ['ui-gross', 'ui-upload', 'ui-strukturentwurf']) {
    const { fehler, module } = pruefe(verzeichnis({ [`${name}.0123abcd.js`]: inhalt }));
    assert.ok(module[0].gzip > 30_000 && module[0].gzip < 32_000, `gzip ${module[0].gzip}`);
    assert.equal(fehler.length, 1);
    assert.match(fehler[0], new RegExp(`^${name}\\..*> 30000 B`));
  }
  // ~27 kB gzip: früher über jeder Grenze, jetzt darunter
  assert.deepEqual(pruefe(verzeichnis({ 'ui-gross.0123abcd.js': randomBytes(27_000).toString('base64') })).fehler, []);
});

test('alle zusammen höchstens 75 kB gzip', () => {
  const dateien = {};
  // je ~12 kB gzip (unter der Einzelgrenze): sechs zusammen ~73 kB bestehen, sieben ~85 kB nicht
  for (let i = 0; i < 6; i++) dateien[`ui-m${i}.0123abc${i}.js`] = randomBytes(12_000).toString('base64');
  assert.deepEqual(pruefe(verzeichnis(dateien)).fehler, []);
  dateien['ui-m6.0123abc6.js'] = randomBytes(12_000).toString('base64');
  const { fehler, summe } = pruefe(verzeichnis(dateien));
  assert.ok(summe > 75_000, `summe ${summe}`);
  assert.ok(fehler.some((f) => /zusammen.*> 75000 B/.test(f)));
});

test('fremde Dateien im Verzeichnis sind ein Fehler (nur gehashte Bündel)', () => {
  const { fehler } = pruefe(verzeichnis({ 'ui-a.0123abcd.js': 'x', 'notiz.txt': 'y' }));
  assert.ok(fehler.some((f) => /notiz\.txt/.test(f)));
});
