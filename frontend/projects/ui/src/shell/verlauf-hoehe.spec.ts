// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';

import { verlaufHoeheMelden } from './verlauf-hoehe';

afterEach(() => vi.unstubAllGlobals());

describe('verlaufHoeheMelden', () => {
  it('meldet die Höhe und behält sie, solange die Gastseite das Widget ausblendet', () => {
    let melde = () => {};
    vi.stubGlobal('ResizeObserver', class { constructor(f: () => void) { melde = f; } observe() {} disconnect() {} });
    const verlauf = document.createElement('div');
    let hoehe = 480;
    Object.defineProperty(verlauf, 'clientHeight', { get: () => hoehe });
    verlaufHoeheMelden(verlauf);
    const stand = () => verlauf.style.getPropertyValue('--verlauf-hoehe');
    melde();
    expect(stand()).toBe('480px');
    hoehe = 0;                                       // display: none
    melde();
    expect(stand()).toBe('480px');
    hoehe = 300;
    melde();
    expect(stand()).toBe('300px');
  });
});
