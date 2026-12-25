// Plan 2026-12-24, UE-1: In sichtbaren Texten der UI-Module heißt das Repository edu-sharing.
// Lauf: node --test scripts/ui-texte.test.mjs
//
// Ein Wächter für alle Module, auch künftige: Er liest die Quellen statt der (oft nicht exportierten)
// Texttabellen — jedes Zeichenketten-Literal samt Vorlagen, HTML-Vorlagen, `content` in SCSS und die Titel der
// Manifeste. „WirLernenOnline“ und „Wissenlebtonline“ findet er in jeder Schreibweise.
//
// Ausgeschlossen: Kommentare, Schlüssel (`wlo`, `wlo.themenbaum@2`), Adressen (`wirlernenonline.de`) und Daten —
// Beispiele und Beschreibungen in Manifesten (die liest die KI).
//
// Grenzen: „WLO“ zählt nur groß geschrieben (klein ist es ein Schlüssel). Ein zusammengesetzter Name
// ('W' + 'LO', Lücken in Vorlagen, Zeichen als Entität oder `\57` in CSS), Texte vom Backend und aus geteilten
// Paketen (`projects/ui`) sieht er nicht; in SCSS nur `content`, keine Variable dahinter.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const QUELLE = fileURLToPath(new URL('../projects/ui-module/src', import.meta.url));
const ADRESSE = /https?:\/\/\S+|\b(?:[\w-]+\.)*wirlernenonline\.de\b/gi;
const nennt = (text) => {
  const ohne = text.replace(ADRESSE, '');
  return /WLO/.test(ohne) || /wir\s?lernen\s?online|wissen\s?lebt\s?online/i.test(ohne);
};
const ohneKommentar = (html) => html.replace(/<!--[\s\S]*?-->/g, '');

/** Die Zeichenketten einer TypeScript-Quelle, die den alten Namen nennen. */
function ausTs(quelltext) {
  const funde = [];
  const besuche = (knoten) => {
    if (ts.isStringLiteralLike(knoten) || ts.isTemplateHead(knoten) || ts.isTemplateMiddleOrTemplateTail(knoten)) {
      if (nennt(ohneKommentar(knoten.text))) funde.push(knoten.text.trim().slice(0, 120));
    }
    ts.forEachChild(knoten, besuche);
  };
  besuche(ts.createSourceFile('x.ts', quelltext, ts.ScriptTarget.Latest, true));
  return funde;
}

/** Die Werte von `content` in einem Stilblatt, die den alten Namen nennen — ohne Kommentare, Zeichenketten bleiben ganz. */
function ausScss(quelltext) {
  const ohne = quelltext.replace(/("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, (_, text) => text ?? '');
  return [...ohne.matchAll(/(?<![\w-])content\s*:\s*((?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^;}"'])*)/g)]
    .map((m) => m[1].trim()).filter(nennt);
}

const dateien = readdirSync(QUELLE, { recursive: true, withFileTypes: true })
  .filter((d) => d.isFile()).map((d) => join(d.parentPath, d.name));

test('der Wächter findet Texte, Vorlagen mit Lücken und übergeht Kommentare', () => {
  assert.deepEqual(ausTs("const a = 'in WLO'; // WLO\n/* WLO */ const b = 'wlo.themenbaum@2';"), ['in WLO']);
  assert.equal(ausTs('const t = (n: number) => `${n} Inhalte in WLO: ${n}`;').length, 1);
  assert.equal(ausTs('const t = `<p>WLO</p><!-- WLO -->`; const u = `<p>x</p><!-- WLO -->`;').length, 1);
});

test('der Wächter findet die Langnamen in jeder Schreibweise, Adressen und Schlüssel nicht', () => {
  for (const text of ['Wissenlebtonline', 'Suche bei WISSENLEBTONLINE.', 'wirlernenonline', 'Wir lernen online', 'WirLernenOnline.']) {
    assert.equal(ausTs(`const t = '${text}';`).length, 1, text);
  }
  for (const text of ['https://wirlernenonline.de/WLO', 'wirlernenonline.de', 'suche.wirlernenonline.de', 'wlo', 'nicht_in_wlo']) {
    assert.deepEqual(ausTs(`const t = '${text}';`), [], text);
  }
});

test('der Wächter liest `content` in Stilblättern', () => {
  assert.deepEqual(ausScss('.a::after { content: "aus WLO; neu"; }'), ['"aus WLO; neu"']);
  assert.equal(ausScss(".a::after{content:'(' attr(data-n) ' bei wissenlebtonline)'}").length, 1);
  assert.deepEqual(ausScss('// content: "WLO"\n.a { /* content: "WLO" */ justify-content: center; content: none; }\n.wlo { content: "x"; }'), []);
});

test('kein sichtbarer Text der UI-Module nennt WLO', () => {
  const quellen = dateien.filter((d) => /\.(ts|html)$/.test(d) && !/\.(spec|fixture|generated)\.ts$/.test(d));
  assert.ok(quellen.length > 50, `nur ${quellen.length} Quellen gefunden`);
  const funde = quellen.flatMap((d) => {
    const text = readFileSync(d, 'utf8');
    const treffer = d.endsWith('.ts') ? ausTs(text) : (nennt(ohneKommentar(text)) ? ['Vorlage'] : []);
    return treffer.map((t) => `${relative(QUELLE, d)}: ${t}`);
  });
  assert.deepEqual(funde, []);
});

test('kein `content` in den Stilblättern der UI-Module nennt WLO', () => {
  const blaetter = dateien.filter((d) => d.endsWith('.scss'));
  assert.ok(blaetter.length >= 9, `nur ${blaetter.length} Stilblätter gefunden`);
  assert.deepEqual(blaetter.flatMap((d) => ausScss(readFileSync(d, 'utf8')).map((t) => `${relative(QUELLE, d)}: ${t}`)), []);
});

test('kein Titel eines Manifests nennt WLO', () => {
  const manifeste = dateien.filter((d) => d.endsWith('manifest.json'));
  assert.ok(manifeste.length >= 9);
  for (const d of manifeste) {
    assert.ok(!nennt(JSON.stringify(JSON.parse(readFileSync(d, 'utf8')).titel)), relative(QUELLE, d));
  }
});
