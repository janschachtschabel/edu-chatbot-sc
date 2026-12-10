// @vitest-environment jsdom
import { provideHttpClient, withXhr } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import type { McpServerInfo } from '../core/agent-center-api.service';
import { STUDIO_LOCALE_STORAGE_KEY } from '../i18n/studio-language.service';
import { McpServerStatusComponent } from './mcp-server-status.component';

const REFRESH = '/studio/api/agent-center/tools/refresh';
const STATUS = '/studio/api/agent-center/mcp-status';
const tick = (): Promise<unknown> => new Promise((resolve) => setTimeout(resolve, 0));

const CORE: McpServerInfo = {
  url: 'https://mcp.example/mcp', software: 'edu-sharing-mcp', line: 'core', contract: 'auto',
  known: true, tool_count: 28, fetched_at: '2026-12-10T10:00:00+00:00',
  catalog_missing: ['wlo_create_collection_tree'], detected_line: 'core',
};

/** Plan 2026-12-09, S12: der Kasten holt seinen Stand selbst (`GET /agent-center/mcp-status`). */
async function mount(server: McpServerInfo) {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection(), provideHttpClient(withXhr()),
      provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(McpServerStatusComponent);
  let refreshed = 0;
  fixture.componentInstance.refreshed.subscribe(() => refreshed++);
  const http = TestBed.inject(HttpTestingController);
  await fixture.whenStable();
  http.expectOne(STATUS).flush(server);
  await tick();
  await fixture.whenStable();
  return {
    fixture, el: fixture.nativeElement as HTMLElement, http, refreshed: () => refreshed,
  };
}

describe('McpServerStatusComponent (Plan 2026-12-09)', () => {
  it('zeigt Linie, Software, Anzahl und was vom Katalog fehlt', async () => {
    const { el } = await mount(CORE);
    expect(el.textContent).toContain('edu-sharing-mcp');
    expect(el.textContent).toContain('automatisch erkannt');
    expect(el.textContent).toContain('28 Werkzeuge');
    expect(el.textContent).toContain('wlo_create_collection_tree');
  });

  it('sagt, wenn der Server seine Liste noch nicht genannt hat', async () => {
    const { el } = await mount({ ...CORE, known: false, software: '', tool_count: 0,
      fetched_at: null, catalog_missing: [] });
    expect(el.textContent).toContain('noch nicht genannt');
    expect(el.textContent).not.toContain('Katalogs führt dieser Server nicht');
  });

  it('holt die Liste neu, meldet den Unterschied und lädt die Tabelle neu', async () => {
    const { fixture, el, http, refreshed } = await mount(CORE);
    el.querySelector<HTMLButtonElement>('.mss-actions button')!.click();
    http.expectOne({ method: 'POST', url: REFRESH }).flush({
      ok: true, added: ['get_node_details'], removed: [],
      changed: [{ name: 'search_wlo_all', added_params: ['discipline'], removed_params: [] }],
    });
    await tick();
    await fixture.whenStable();
    http.expectOne(STATUS).flush(CORE);
    await tick();
    await fixture.whenStable();
    expect(el.textContent).toContain('Neu: get_node_details');
    expect(el.textContent).toContain('search_wlo_all: Parameter neu discipline');
    expect(refreshed()).toBe(1);
  });

  it('sagt, wenn der Server nicht brauchbar antwortete', async () => {
    const { fixture, el, http } = await mount(CORE);
    el.querySelector<HTMLButtonElement>('.mss-actions button')!.click();
    http.expectOne(REFRESH).flush({ ok: false, added: [], removed: [], changed: [] });
    await tick();
    await fixture.whenStable();
    http.expectOne(STATUS).flush(CORE);
    await tick();
    await fixture.whenStable();
    expect(el.textContent).toContain('bisherige Liste gilt weiter');
  });

  it('sagt, wenn der Stand nicht zu holen war, und bietet Erneut', async () => {
    TestBed.resetTestingModule();
    sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, 'de');
    TestBed.configureTestingModule({
      providers: [provideZonelessChangeDetection(), provideHttpClient(withXhr()),
        provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(McpServerStatusComponent);
    const http = TestBed.inject(HttpTestingController);
    await fixture.whenStable();
    http.expectOne(STATUS).flush('kaputt', { status: 502, statusText: 'Bad Gateway' });
    await tick();
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[role="alert"]')).not.toBeNull();
    expect(el.textContent).toContain('Erneut');
  });

  it('lädt den Stand neu, wenn sich der Anlass ändert (nach dem Speichern)', async () => {
    const { fixture, http } = await mount(CORE);
    fixture.componentRef.setInput('anlass', 7);
    await fixture.whenStable();
    http.expectOne(STATUS).flush(CORE);
    await tick();
    http.verify();
  });

  it('nennt beim gescheiterten Neuabruf die Meldung des Servers, nicht den rohen Fehler', async () => {
    const { fixture, el, http } = await mount(CORE);
    el.querySelector<HTMLButtonElement>('.mss-actions button')!.click();
    http.expectOne({ method: 'POST', url: REFRESH })
      .flush({ detail: 'Server antwortet nicht' }, { status: 502, statusText: 'Bad Gateway' });
    await tick();
    await fixture.whenStable();
    expect(el.querySelector('.mss-result')?.textContent).toContain('Server antwortet nicht');
    expect(el.querySelector('.mss-result')?.textContent).not.toContain('HTTP 502');
  });
});
