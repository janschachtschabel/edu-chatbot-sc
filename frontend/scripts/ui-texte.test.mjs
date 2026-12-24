// Plan 2026-12-24, UE-1: In sichtbaren Texten der UI-Module heißt das Repository edu-sharing.
// Lauf: node --test scripts/ui-texte.test.mjs
//
// Ein Wächter für alle Module, auch künftige: Er liest die Quellen statt der (oft nicht exportierten)
// Texttabellen — jedes Zeichenketten-Literal samt Vorlagen, HTML-Vorlagen und die Titel der Manifeste.
// Kommentare zählen nicht; Schlüssel und Adressen (`wlo`, `wlo.themenbaum@2`, `wirlernenonline.de`)
// sind klein geschrieben. Beschreibungen in Manifesten liest die KI, sie bleiben.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const QUELLE = fileURLToPath(new URL('../projects/ui-module/src', import.meta.url));
const NAME = /WLO|WirLernenOnline/;
const ohneKommentar = (html) => html.replace(/<!--[\s\S]*?-->/g, '');

/** Die Zeichenketten einer TypeScript-Quelle, die den alten Namen nennen. */
function ausTs(quelltext) {
  const funde = [];
  const besuche = (knoten) => {
    if (ts.isStringLiteralLike(knoten) || ts.isTemplateHead(knoten) || ts.isTemplateMiddleOrTemplateTail(knoten)) {
      if (NAME.test(ohneKommentar(knoten.text))) funde.push(knoten.text.trim().slice(0, 120));
    }
    ts.forEachChild(knoten, besuche);
  };
  besuche(ts.createSourceFile('x.ts', quelltext, ts.ScriptTarget.Latest, true));
  return funde;
}

const dateien = readdirSync(QUELLE, { recursive: true, withFileTypes: true })
  .filter((d) => d.isFile()).map((d) => join(d.parentPath, d.name));

test('der Wächter findet Texte, Vorlagen mit Lücken und übergeht Kommentare', () => {
  assert.deepEqual(ausTs("const a = 'in WLO'; // WLO\n/* WLO */ const b = 'wlo.themenbaum@2';"), ['in WLO']);
  assert.equal(ausTs('const t = (n: number) => `${n} Inhalte in WLO: ${n}`;').length, 1);
  assert.equal(ausTs('const t = `<p>WLO</p><!-- WLO -->`; const u = `<p>x</p><!-- WLO -->`;').length, 1);
});

test('kein sichtbarer Text der UI-Module nennt WLO', () => {
  const quellen = dateien.filter((d) => /\.(ts|html)$/.test(d) && !/\.(spec|fixture|generated)\.ts$/.test(d));
  assert.ok(quellen.length > 50, `nur ${quellen.length} Quellen gefunden`);
  const funde = quellen.flatMap((d) => {
    const text = readFileSync(d, 'utf8');
    const treffer = d.endsWith('.ts') ? ausTs(text) : (NAME.test(ohneKommentar(text)) ? ['Vorlage'] : []);
    return treffer.map((t) => `${relative(QUELLE, d)}: ${t}`);
  });
  assert.deepEqual(funde, []);
});

test('kein Titel eines Manifests nennt WLO', () => {
  const manifeste = dateien.filter((d) => d.endsWith('manifest.json'));
  assert.ok(manifeste.length >= 9);
  for (const d of manifeste) {
    assert.doesNotMatch(JSON.stringify(JSON.parse(readFileSync(d, 'utf8')).titel), NAME, relative(QUELLE, d));
  }
});
