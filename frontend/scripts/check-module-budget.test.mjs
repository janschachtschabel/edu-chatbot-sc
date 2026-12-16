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

test('ein Bündel über der Grenze je Modul (20 kB gzip) fällt durch', () => {
  // Zufallsbytes komprimieren kaum: base64 aus 21 kB ≈ 21 kB gzip (zwischen 20 und 22 kB).
  const ort = verzeichnis({ 'ui-gross.0123abcd.js': randomBytes(21_000).toString('base64') });
  const { fehler, module } = pruefe(ort);
  assert.ok(module[0].gzip > 20_000 && module[0].gzip < 22_000, `gzip ${module[0].gzip}`);
  assert.equal(fehler.length, 1);
  assert.match(fehler[0], /ui-gross.*> 20000 B/);
});

test('benannte Ausnahmen: ui-upload bis 26 kB, ui-strukturentwurf bis 22 kB gzip', () => {
  const inhalt = randomBytes(21_000).toString('base64');   // zwischen 20 und 22 kB gzip
  const { fehler } = pruefe(verzeichnis({ 'ui-upload.0123abcd.js': inhalt, 'ui-uploadx.0123abcd.js': inhalt }));
  assert.equal(fehler.length, 1);
  assert.match(fehler[0], /^ui-uploadx/);
  // ~25 kB gzip: über der alten Ausnahme (24 kB), unter der neuen
  assert.deepEqual(pruefe(verzeichnis({ 'ui-upload.0123abcd.js': randomBytes(25_000).toString('base64') })).fehler, []);
  const gross = pruefe(verzeichnis({ 'ui-upload.0123abcd.js': randomBytes(27_000).toString('base64') }));
  assert.deepEqual(pruefe(verzeichnis({ 'ui-strukturentwurf.0123abcd.js': randomBytes(21_000).toString('base64') })).fehler, []);
  assert.match(pruefe(verzeichnis({ 'ui-strukturentwurf.0123abcd.js': randomBytes(23_000).toString('base64') })).fehler[0], /ui-strukturentwurf.*> 22000 B/);
  assert.match(gross.fehler[0], /ui-upload.*> 26000 B/);
});

test('alle zusammen höchstens 60 kB gzip', () => {
  const dateien = {};
  // je ~12 kB gzip (unter der Einzelgrenze), sechs zusammen ~73 kB
  for (let i = 0; i < 6; i++) dateien[`ui-m${i}.0123abc${i}.js`] = randomBytes(12_000).toString('base64');
  const { fehler } = pruefe(verzeichnis(dateien));
  assert.ok(fehler.some((f) => /zusammen/.test(f)));
});

test('fremde Dateien im Verzeichnis sind ein Fehler (nur gehashte Bündel)', () => {
  const { fehler } = pruefe(verzeichnis({ 'ui-a.0123abcd.js': 'x', 'notiz.txt': 'y' }));
  assert.ok(fehler.some((f) => /notiz\.txt/.test(f)));
});
