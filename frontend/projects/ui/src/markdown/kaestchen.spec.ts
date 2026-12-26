// @vitest-environment jsdom
import type { SafeHtml } from '@angular/platform-browser';
import { describe, expect, it } from 'vitest';

import { DE } from '../i18n/de';
import { createTranslator } from '../i18n/dictionary';
import { MarkdownRenderer } from './markdown-renderer';

/** Rendert über den echten Weg (marked → DOMPurify → Kästchen) und liefert das DOM. */
function dom(md: string): HTMLElement {
  const r = new MarkdownRenderer({
    bypassSecurityTrustHtml: (html) => html as unknown as SafeHtml,
    sessionId: () => 'bb-test',
    t: createTranslator(DE, DE),
    isHostTrusted: () => false,
    withBsid: (url) => url ?? '',
  });
  const div = document.createElement('div');
  div.innerHTML = r.render(md) as unknown as string;
  return div;
}

const kaesten = (el: HTMLElement) => [...el.querySelectorAll('input')];

describe('Kästchen zum Ankreuzen im Chat (Nutzermeldung 2026-12-26)', () => {
  it('zeigt Quiz-Antworten mit Kästchen, der Text ist die Beschriftung', () => {
    const el = dom('Frage?\n\n- [ ] A. 30.000 km\n- [x] B. **300.000** km');
    expect(kaesten(el).map((k) => [k.type, k.checked, k.disabled])).toEqual([
      ['checkbox', false, false], ['checkbox', true, false]]);
    expect(kaesten(el).map((k) => k.labels![0].textContent)).toEqual(['A. 30.000 km', 'B. 300.000 km']);
    expect(el.textContent).not.toMatch(/KASTEN|\[[ x]\]/);
  });

  it('auch bei Leerzeilen zwischen den Punkten und fettem Anfang', () => {
    const el = dom('- [ ] **A** eins\n\n- [ ] zwei\n\n- [x] **C**');
    expect(kaesten(el).map((k) => k.labels![0].textContent!.trim())).toEqual(['A eins', 'zwei', 'C']);
    expect(kaesten(el).map((k) => k.checked)).toEqual([false, false, true]);
  });

  it('nimmt Unterlisten nicht in die Beschriftung', () => {
    const el = dom('- [ ] oben\n  - [ ] unten\n  - ohne');
    expect(kaesten(el).map((k) => k.labels![0].textContent!.trim())).toEqual(['oben', 'unten']);
    expect(el.querySelectorAll('li.bb-kasten-punkt').length).toBe(2);
    expect(el.querySelector('label ul')).toBeNull();
  });

  it('setzt Kästchen in Tabellenzellen und benennt sie', () => {
    const el = dom('| Aufgabe | Zeit | Erledigt |\n|---|---|---|\n| Lesen | 5 | [ ] |\n| Üben | 9 | [x] |');
    expect(kaesten(el).map((k) => [k.getAttribute('aria-label'), k.checked])).toEqual([
      ['Lesen – Erledigt', false], ['Üben – Erledigt', true]]);
  });

  it('Kästchen in der ersten Spalte heißen nach dem Text der Zeile, ohne Text nach der Zeilennummer', () => {
    const el = dom('| Kreuz | Aussage |\n|---|---|\n| [ ] | A eins |\n| [ ] | B zwei |\n| [ ] | [ ] |');
    expect(kaesten(el).map((k) => k.getAttribute('aria-label'))).toEqual(
      ['A eins – Kreuz', 'B zwei – Kreuz', 'Kreuz – 3', 'Aussage – 3']);
  });

  it('lässt Klammern in Text und Code stehen', () => {
    const el = dom('Kreuze [ ] an\n\n```\n- [ ] roh\n```');
    expect(kaesten(el)).toEqual([]);
    expect(el.textContent).toContain('- [ ] roh');
  });

  it('der Filter bleibt streng: Formularelemente aus dem Modelltext fallen weiter weg', () => {
    const el = dom('- [ ] A <input name="pw" type="password">\n\n<label>x<input type="checkbox" name="y"></label>');
    expect(kaesten(el).length).toBe(1);
    expect(kaesten(el)[0].getAttributeNames()).toEqual(['type']);
    expect(el.querySelector('form, [name]')).toBeNull();
  });

  it('ein nachgemachter Platzhalter im Text wird kein Kästchen', () => {
    expect(kaesten(dom('- @@KASTEN-abc-1@@ x'))).toEqual([]);
  });
});
