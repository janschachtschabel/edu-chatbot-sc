import { provideZonelessChangeDetection, reflectComponentType } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ChatShellComponent } from '@boerdi/ui';
import { MCP_ACCESS_STORAGE_KEY } from '@boerdi/ui/session/mcp-access';
import { ChatApiClient } from '@boerdi/ui/stream/chat-api';

import { WidgetComponent } from './widget.component';

/**
 * Widget-Hülle (8-5g). Charakterisierung dessen, was ALT über die Komponente
 * gefahren hat und hier nicht schon in den `ui/widget/`-Modulen gepinnt ist:
 * die Lotsen-Banner-Logik (ALT-Block „Lotsen-Banner (handlePageAction)",
 * spec:123-162), das Attribut→Zustand-Mapping und die gerenderte Chrome.
 *
 * ALT hat das Rendern bewusst NICHT getestet („würde die ChatComponent booten"
 * → Netzwerk). Hier geht das: die Shell hängt am Lazy-Mount-Gate, also rendert
 * bei geschlossenem Panel nur der FAB — ohne jeden Netzwerkpfad. `fetch` wird
 * trotzdem gestubbt, weil `ngOnInit` den Config-Boot anstößt.
 */
function mount(): ComponentFixture<WidgetComponent> {
  return TestBed.createComponent(WidgetComponent);
}

/** Shadow-Root, wenn vorhanden — sonst das Host-Element. */
function rootOf(f: ComponentFixture<WidgetComponent>): ParentNode {
  const host = f.nativeElement as HTMLElement;
  return host.shadowRoot ?? host;
}

describe('WidgetComponent', () => {
  beforeEach(() => {
    localStorage.clear();
    // Seit C1-c ist die Sprache eine Eingabe wie jede andere: jsdom meldet
    // `navigator.language === 'en-US'`, die Hülle spräche also standardmässig
    // englisch. Diese Suite charakterisiert den deutschen Wortlaut, also stellt
    // sie eine deutsche Seite her — die Quelle, die dafür da ist. Ein eigener
    // Test nimmt das `[lang]` wieder weg und belegt die Browser-Quelle.
    sessionStorage.clear();
    document.documentElement.setAttribute('lang', 'de');
    history.replaceState({}, '', '/');
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    TestBed.configureTestingModule({
      imports: [WidgetComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
    document.documentElement.removeAttribute('lang');
  });

  it('nimmt collectionTreeConfirmed auch ohne Attribut an — die Ereignisse sind immer an (16.12.)', async () => {
    // Die Shell meldet Vorschläge ohne Attribut (Nutzer-Entscheid 15.12.); der Rückweg muss
    // dieselbe Regel haben, sonst bekommt eine Gastseite nach Anleitung (ohne Attribut) `aus`.
    const f = mount();
    const c = f.componentInstance as any;
    const ohne = await c.confirmCollectionTree({ tree: { collection: [] } });
    expect(ohne.grund).not.toBe('aus');
    f.componentRef.setInput('collectionTreeEvents', 'false');
    const aus = await c.confirmCollectionTree({ tree: { collection: [] } });
    expect(aus).toEqual({ ok: false, grund: 'aus' });
  });

  it('faengt edu-sharing-Links per Vorgabe NICHT ab (Opt-in, Y2 2026-08-20)', () => {
    // Wer abfaengt, uebernimmt die Navigation: ohne behandeltes `linkClicked`
    // waere jeder Klick tot. Deshalb ist die Vorgabe aus — nur eine
    // Gastanwendung, die das Ereignis verdrahtet, schaltet sie ein.
    const f = mount();
    const c = f.componentInstance as any;
    expect(c.interceptEduSharingLinks()).toBe(false);
  });

  it('hat genau diese Host-Attribute (§5.5-Kontrakt)', () => {
    // Der Attribut-Satz IST der öffentliche Vertrag der Web-Komponente, und er
    // steht zusätzlich in der Studio-Architektur-Referenz
    // (`projects/studio/src/app/views/widget-contract-data.ts`, HOST_ATTRIBUTES).
    // Ändert sich der Satz hier, muss die Referenz mit — ein dokumentiertes
    // Attribut, das seinen Konsumenten nie erreicht, ist in diesem Projekt schon
    // zweimal passiert (`data-position` 8-5, `inline-result-grouping` 8-7).
    const inputs = (reflectComponentType(WidgetComponent)?.inputs ?? [])
      .map((i) => i.templateName).sort();
    expect(inputs).toEqual([
      'ablaufStart', 'ablaufStartDaten', 'apiKey', 'apiUrl', 'assetUrl', 'autoContext', 'collectionTreeEvents', 'embedMode', 'emitGuideSuggestion', 'emitQueryMeta', 'emitRoutingDebug',
      'engine', 'fortsetzenAuftrag', 'fortsetzenVorgang', 'greeting', 'initialState', 'inlineResultGrouping',
      'interceptEduSharingLinks', 'language', 'masterSkill', 'pageContext',
      'persistSession', 'position',
      'primaryColor', 'probe', 'quickReplies', 'quickRepliesMax', 'resultSchema', 'sessionCookieDomain',
      'sessionCookieMaxAge',
      'sessionKey', 'showCards', 'showDebugButton', 'showLanguageButtons', 'showWelcome',
      'size', 'startReplies', 'theme', 'ticket', 'toolMode', 'trustedDomains', 'vorschau',
    ]);
  });

  // ── Begrüßung je Einbau (Nutzer-Entscheid 2026-08-14) ───────────────────
  // Der Text konnte schon immer überschrieben werden (`greeting`), die Chips
  // nicht — und abschalten ließ sich weder das eine noch das andere. Beides
  // hängt an derselben Nachricht, deshalb stehen die Fälle beieinander.

  it('start-replies überschreibt die Studio-Chips', () => {
    const f = mount();
    const c = f.componentInstance as any;
    c.guide.startReplies.set(['Aus dem Studio']);
    f.componentRef.setInput('startReplies', '["Eigener Chip","Noch einer"]');
    f.detectChanges();
    expect(c.resolvedStartReplies()).toEqual(['Eigener Chip', 'Noch einer']);
  });

  it('start-replies="[]" schaltet die Chips ab, statt auf die Config zurückzufallen', () => {
    // Der Fall, der die Signatur `string[] | null` rechtfertigt: ohne die
    // Unterscheidung „leer" / „nicht gesetzt" wäre genau das hier unmöglich.
    const f = mount();
    const c = f.componentInstance as any;
    c.guide.startReplies.set(['Aus dem Studio']);
    f.componentRef.setInput('startReplies', '[]');
    f.detectChanges();
    expect(c.resolvedStartReplies()).toEqual([]);
  });

  it('ohne start-replies gilt weiter die Studio-Config', () => {
    const f = mount();
    const c = f.componentInstance as any;
    c.guide.startReplies.set(['Aus dem Studio']);
    f.detectChanges();
    expect(c.resolvedStartReplies()).toEqual(['Aus dem Studio']);
  });

  it('AS-7b: passt die Seite zu einer Führung, gibt die Hülle das Angebot an die Shell — ein gesetztes start-replies gewinnt', () => {
    const f = mount();
    const c = f.componentInstance as any;
    c.guide.startReplies.set(['Aus dem Studio']);
    c.guide.ablaufSeiten.set([{ id: 'fuehrung', titel: { de: 'Führung' }, muster: [`${location.pathname}*`] }]);
    f.detectChanges();
    expect(c.fuehrungsAngebote().map((a: any) => a.id)).toEqual(['fuehrung']);
    expect(c.resolvedStartReplies()).toEqual(['Aus dem Studio']);   // die Begrüßung setzt ihn vorn ein
    f.componentRef.setInput('startReplies', '[]');
    f.detectChanges();
    expect(c.fuehrungsAngebote()).toEqual([]);
  });

  it('show-welcome erreicht die Shell — Vorgabe an, "false" aus', () => {
    // Gebunden statt gelesen: ein Attribut, das seinen Konsumenten nicht
    // erreicht, ist in diesem Projekt schon zweimal passiert (siehe oben).
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();
    const shell = f.debugElement.query(By.directive(ChatShellComponent));
    expect(shell.componentInstance.showWelcome()).toBe(true);

    f.componentRef.setInput('showWelcome', 'false');
    f.detectChanges();
    expect(shell.componentInstance.showWelcome()).toBe('false');
  });

  // ── `ticket` — die Betriebsform „das Repositorium bettet ein" ────────────
  it('sammelt das Ticket einmal ein und tilgt das Attribut aus dem DOM', () => {
    // md-editor-Regel „ein Ticket darf nirgends liegenbleiben", hier fürs DOM:
    // nach dem Boot sieht weder eine Serialisierung der Seite noch ein spätes
    // Skript der Gastseite den Wert am Element. Der WERT überlebt in
    // `ticketOnce`, weil das Tilgen über die Element-Brücke den Input leert —
    // die Shell bekäme ihn sonst nie.
    const f = mount();
    (f.nativeElement as HTMLElement).setAttribute('ticket', 'TICKET_abc123def456');
    f.componentRef.setInput('ticket', 'TICKET_abc123def456');
    f.detectChanges();

    expect(f.componentInstance.ticketOnce()).toBe('TICKET_abc123def456');
    expect((f.nativeElement as HTMLElement).getAttribute('ticket')).toBeNull();
  });

  it('ohne Ticket bleibt alles, wie es war — kein leerer Tilgungs-Lauf', () => {
    const f = mount();
    f.detectChanges();
    expect(f.componentInstance.ticketOnce()).toBe('');
  });

  // ── U4a: `theme` ───────────────────────────────────────────────────────
  // Das Widget folgte bisher ausschliesslich dem geerbten `color-scheme` der
  // Gastseite. Das bleibt die Vorgabe; `theme` ist der Ausweg fuer Gastseiten,
  // die selbst keins setzen (oder das falsche).
  //
  // Gesetzt wird der Inline-Stil am HOST-Element, nicht — wie bei `embed-mode`
  // und `size` — eine Host-Klasse mit CSS-Regel dahinter: dort haengen jeweils
  // viele Regeln an der Stufe, hier ist es genau EINE Deklaration mit einem
  // Wert. Der Inline-Stil ist ausserdem das, was der Test wirklich beobachten
  // kann; eine Klasse belegte nur die Markierung, nicht ihre Wirkung (jsdom
  // wertet keine Stylesheets aus).

  it('theme="dark" setzt color-scheme am Host — die Token im Shadow-Root erben es', () => {
    const f = mount();
    f.componentRef.setInput('theme', 'dark');
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).style.colorScheme).toBe('dark');
  });

  it('theme="light" ebenso', () => {
    const f = mount();
    f.componentRef.setInput('theme', 'light');
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).style.colorScheme).toBe('light');
  });

  it('ohne theme (und bei Unfug) setzt das Widget nichts — die Gastseite entscheidet', () => {
    const f = mount();
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).style.colorScheme).toBe('');
    f.componentRef.setInput('theme', 'nachtmodus');
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).style.colorScheme).toBe('');
  });

  it('theme laesst sich zur Laufzeit wieder auf auto zuruecknehmen', () => {
    // Eine Gastseite mit eigenem Hell/Dunkel-Umschalter setzt das Attribut um.
    // Bliebe der alte Wert als Inline-Stil stehen, waere das Widget dauerhaft
    // von der Seite abgekoppelt — genau die Falle, die `null` (statt `'light'`)
    // als Auto-Wert vermeidet.
    const f = mount();
    f.componentRef.setInput('theme', 'dark');
    f.detectChanges();
    f.componentRef.setInput('theme', 'auto');
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).style.colorScheme).toBe('');
  });

  // ── U1: rahmenloser Einbettungs-Modus ──────────────────────────────────
  // `embed-mode="frameless"` ist der Einbau IN eine fremde Oberfläche: die
  // Gastanwendung stellt Rahmen und Navigation, das Widget nur Verlauf und
  // Eingabe. Deshalb entfallen FAB, Kopfzeile und Panel-Rahmen — und das
  // Lazy-Mount-Gate MUSS offen sein, denn es gibt keinen Knopf, der es öffnet.

  it('embed-mode="frameless": kein FAB, keine Kopfzeile, Chat sofort da', () => {
    const f = mount();
    f.componentRef.setInput('embedMode', 'frameless');
    f.detectChanges();
    const root = rootOf(f);
    expect(root.querySelector('.boerdi-fab')).toBeNull();
    expect(root.querySelector('.boerdi-panel-header')).toBeNull();
    expect(root.querySelector('boerdi-chat-shell')).not.toBeNull();
  });

  it('embed-mode="frameless" markiert die Hülle, damit das SCSS greifen kann', () => {
    const f = mount();
    f.componentRef.setInput('embedMode', 'frameless');
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-widget--frameless')).not.toBeNull();
  });

  // U2a — Größenstufe. Das Attribut setzt nur den ANFANG; danach gehört die
  // Stufe dem Panel, weil der Umschalter in der Eingabezeile sie verändert.

  it('size="large" startet auf der großen Stufe und markiert die Hülle', () => {
    const f = mount();
    f.componentRef.setInput('size', 'large');
    f.componentRef.setInput('embedMode', 'frameless'); // Panel ohne Klick sichtbar
    f.detectChanges();
    expect(f.componentInstance.sizeStep()).toBe('large');
    expect(rootOf(f).querySelector('.boerdi-widget--large')).not.toBeNull();
  });

  it('ohne size bleibt es klein — Bestands-Embeds ändern sich nicht', () => {
    const f = mount();
    f.componentRef.setInput('embedMode', 'frameless');
    f.detectChanges();
    expect(f.componentInstance.sizeStep()).toBe('small');
    expect(rootOf(f).querySelector('.boerdi-widget--large')).toBeNull();
  });

  it('unbekannte size fällt auf „klein"', () => {
    const f = mount();
    f.componentRef.setInput('size', 'riesig');
    f.detectChanges();
    expect(f.componentInstance.sizeStep()).toBe('small');
  });

  it('toggleSize() schaltet die Stufe und die Markierung um', () => {
    const f = mount();
    f.componentRef.setInput('embedMode', 'frameless');
    f.detectChanges();
    f.componentInstance.toggleSize();
    f.detectChanges();
    expect(f.componentInstance.sizeStep()).toBe('large');
    expect(rootOf(f).querySelector('.boerdi-widget--large')).not.toBeNull();
  });

  it('rahmenlos fordert die Shell NICHT auf, den Größen-Knopf zu zeigen', () => {
    // Dort bestimmt die Gastanwendung die Maße — ein Knopf „vergrößern", der
    // nichts vergrößert, wäre eine Lüge.
    const f = mount();
    f.componentRef.setInput('embedMode', 'frameless');
    f.detectChanges();
    expect(rootOf(f).querySelector('.btn-size')).toBeNull();
  });

  // U6 — Reihenfolge der Kopfzeilen-Symbole. Die Navigations-Knöpfe (Startseite,
  // Fachportale, Suche) kommen aus der Redaktions-Config und stehen jetzt VORN,
  // abgesetzt von den code-gebundenen Umschaltern; Schließen bleibt ganz rechts.

  it('Navigations-Knöpfe stehen vor den code-gebundenen Umschaltern', () => {
    const f = mount();
    f.componentRef.setInput('showDebugButton', true);
    (f.componentInstance as unknown as { guide: { headerNavButtons: { set: (v: unknown[]) => void } } })
      .guide.headerNavButtons.set([
        { id: 'home', label: 'Startseite', icon: 'home', url: 'https://x.test/' },
      ]);
    f.detectChanges();
    (rootOf(f).querySelector('.boerdi-fab') as HTMLElement).click();
    f.detectChanges();
    const kinder = Array.from(rootOf(f).querySelector('.boerdi-header-actions')!.children);
    const navIdx = kinder.findIndex((c) => c.classList.contains('boerdi-nav-group'));
    const schliessen = kinder.findIndex((c) => c.classList.contains('boerdi-close'));
    expect(navIdx, 'Navigations-Gruppe vorhanden').toBeGreaterThanOrEqual(0);
    expect(navIdx, 'Gruppe ganz vorn').toBe(0);
    expect(schliessen, 'Schließen ganz rechts').toBe(kinder.length - 1);
  });

  it('unbekannter embed-mode fällt auf „panel" — ein Tippfehler der Gastseite darf nichts kaputt machen', () => {
    const f = mount();
    f.componentRef.setInput('embedMode', 'vollbild');
    f.detectChanges();
    const root = rootOf(f);
    expect(root.querySelector('.boerdi-fab')).not.toBeNull();
    expect(root.querySelector('boerdi-chat-shell')).toBeNull();
  });

  it('rendert geschlossen nur den FAB (Lazy-Mount-Gate zu — keine Chat-Shell)', () => {
    const f = mount();
    f.detectChanges();
    const root = rootOf(f);
    expect(root.querySelector('.boerdi-fab')).not.toBeNull();
    expect(root.querySelector('.boerdi-panel')).toBeNull();
    expect(root.querySelector('boerdi-chat-shell')).toBeNull();
  });

  it('FAB-Klick öffnet das Panel samt Kopfzeile; der FAB verschwindet', () => {
    const f = mount();
    f.detectChanges();
    (rootOf(f).querySelector('.boerdi-fab') as HTMLElement).click();
    f.detectChanges();
    const root = rootOf(f);
    expect(root.querySelector('.boerdi-panel')).not.toBeNull();
    expect(root.querySelector('.boerdi-panel-header')).not.toBeNull();
    expect(root.querySelector('.boerdi-fab')).toBeNull();
  });

  it('offenes Panel enthält die Chat-Shell — und ihre Stile landen im Shadow-Root', () => {
    // Die Shell nutzt Emulated Encapsulation, die Hülle Shadow DOM. Dass Angular
    // die Stile verschachtelter Komponenten in den Shadow-Root injiziert, ist die
    // Voraussetzung dafür, dass der Chat im Widget überhaupt gestylt aussieht —
    // darum hier explizit geprüft und nicht angenommen.
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    const root = rootOf(f);
    expect(root.querySelector('boerdi-chat-shell')).not.toBeNull();
    expect(root.querySelector('.chat-wrapper')).not.toBeNull();
    const css = Array.from(root.querySelectorAll('style')).map(s => s.textContent ?? '').join('\n');
    expect(css).toContain('.chat-wrapper');   // Shell-Stile
    expect(css).toContain('.boerdi-panel');   // Hüllen-Stile
  });

  it('Panel bleibt nach dem Schließen im DOM, nur versteckt (Zustand überlebt)', () => {
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    (rootOf(f).querySelector('.boerdi-close') as HTMLElement).click();
    f.detectChanges();
    const panel = rootOf(f).querySelector('.boerdi-panel');
    expect(panel).not.toBeNull();
    expect(panel?.classList.contains('boerdi-panel--hidden')).toBe(true);
  });

  it('Kopfzeilen-Status wird angesagt (role="status", 8-6)', () => {
    // „denkt nach …" / „spricht …" steht AUSSERHALB des `role="log"`-Bereichs
    // und wäre für Screenreader sonst stumm — es ist aber die einzige Rückmeldung,
    // dass der Bot arbeitet bzw. gerade vorliest.
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    const holder = rootOf(f).querySelector('.boerdi-title-text');
    expect(holder?.getAttribute('role')).toBe('status');
    expect(holder?.getAttribute('aria-live')).toBe('polite');
  });

  it('Kopfzeilen-Buttons und FAB haben einen eigenen Fokus-Ring (8-6, SC 2.4.7)', () => {
    // Auf dem dunkelblauen Panel-Kopf ist der Browser-Standardring kaum
    // sichtbar; ALT hatte `:focus-visible` nur am Eulen-Kopf.
    const f = mount();
    f.detectChanges();
    const css = Array.from(rootOf(f).querySelectorAll('style')).map(s => s.textContent ?? '').join('\n');
    expect(css).toContain('.boerdi-action-btn:focus-visible');
    expect(css).toContain('.boerdi-close:focus-visible');
    expect(css).toContain('.boerdi-fab:focus-visible');
  });

  // ── U4b: Kopfzeile auf einer M3-Fläche statt auf dem Markenband ────────
  // Bis U4b war die Kopfzeile ein dunkelblaues Band mit weißer Schrift — ein
  // fester Hellwert je Farbe, der das geerbte `color-scheme` bewusst ignorierte.
  // Diese beiden Tests pinnen die Umkehrung an ihrer Wurzel: kein `#fff` und
  // keine Markenfarbe mehr als FLÄCHE, sondern die Systemtoken. Sie sehen keine
  // Farben (jsdom rendert nicht) — sie sehen, aus welcher QUELLE die Farbe
  // kommt, und genau das ist die Eigenschaft, die hell und dunkel zugleich
  // trägt. Der gemessene Kontrast steht im Plan (U4b, beide Schemata).
  function styleOf(f: ComponentFixture<WidgetComponent>): string {
    return Array.from(rootOf(f).querySelectorAll('style')).map(s => s.textContent ?? '').join('\n');
  }
  /** Der Regelblock eines Selektors aus dem ausgelieferten Stylesheet. */
  function ruleBlock(css: string, selector: string): string {
    const at = css.indexOf(selector + '{') >= 0 ? selector + '{' : selector + ' {';
    const start = css.indexOf(at);
    return start < 0 ? '' : css.slice(start, css.indexOf('}', start));
  }

  it('Kopfzeile ist eine M3-Fläche, kein Markenband mehr (U4b)', () => {
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    const block = ruleBlock(styleOf(f), '.boerdi-panel-header');
    expect(block, 'Regelblock .boerdi-panel-header nicht gefunden').not.toBe('');
    expect(block).toContain('--mat-sys-surface-container');
    expect(block).toContain('--mat-sys-on-surface');
    expect(block).not.toContain('--boerdi-primary');
    expect(block).not.toMatch(/#fff|255,\s*255,\s*255/);
  });

  it('kein fester Weißwert mehr in Kopfzeile und Aktions-Knöpfen (U4b)', () => {
    // Weiß war nur richtig, solange DAHINTER garantiert Dunkelblau lag. Auf
    // einer hellen Fläche verschwinden Symbol, Rand und Fokusring — lautlos.
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    const css = styleOf(f);
    // `.boerdi-owl-mini` steht bewusst NICHT in dieser Liste: die weiße Scheibe
    // hinter dem Logo ist der Kontrastträger für ein Bild mit festen eigenen
    // Farben — dieselbe begründete Ausnahme wie beim FAB. Ein Bild kann nicht
    // mitkippen, also kippt sein Untergrund auch nicht.
    for (const selector of [
      '.boerdi-action-btn', '.boerdi-action-btn.is-on', '.boerdi-action-btn.is-off',
      '.boerdi-action-btn--neutral', '.boerdi-close',
    ]) {
      const block = ruleBlock(css, selector);
      expect(block, `Regelblock ${selector} nicht gefunden`).not.toBe('');
      expect(block, `${selector} trägt noch einen festen Weißwert`)
        .not.toMatch(/#fff|255,\s*255,\s*255/);
    }
  });

  it('FAB und Schließen-Button tragen ein aria-label (Icon-only-Buttons)', () => {
    const f = mount();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Chat öffnen');
    (rootOf(f).querySelector('.boerdi-fab') as HTMLElement).click();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-close')?.getAttribute('aria-label')).toBe('Schließen');
  });

  it('rendert die Hülle beim Sprachwechsel neu (C1-b1, seit C1-c über den echten Knopf)', () => {
    // Die übrigen Tests hier belegen nur den deutschen Wortlaut — dass die
    // Bindungen tatsächlich AUF DIE SPRACHE reagieren, würden sie auch dann
    // bestehen, wenn die Texte weiterhin fest im Template stünden.
    //
    // Bis C1-b4 musste dieser Test dafür eine eigene `I18n`-Instanz
    // unterschieben. Seit C1-c gibt es den Umschalter, also fährt er den
    // Produktionsweg — und belegt damit zugleich den eingebauten EN-Katalog.
    const f = mount();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Chat öffnen');

    f.componentInstance.toggleLanguage();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Open chat');
  });

  it('reicht die Sprache bis in die Chat-Shell durch (C1-b2)', () => {
    // Die Kette Hülle → `[translate]` → Shell-Template ist die eigentliche
    // Verdrahtung von C1-b2. Sie hier zu prüfen ist der einzige Weg, sie als
    // GANZE zu belegen — die Shell-Specs sehen nur ihre eigene Seite davon.
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    expect(rootOf(f).querySelector('.btn-send')?.getAttribute('aria-label')).toBe('Senden');

    f.componentInstance.toggleLanguage();
    f.detectChanges();
    expect(rootOf(f).querySelector('.btn-send')?.getAttribute('aria-label')).toBe('Send');
  });

  it('der Umschalter sitzt in der Kopfzeile und nennt die Zielsprache (C1-c)', () => {
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    const knopf = rootOf(f).querySelector('.boerdi-lang-btn') as HTMLElement;
    expect(knopf).not.toBeNull();
    expect(knopf.getAttribute('aria-label')).toBe('Auf Englisch umschalten');
    expect(knopf.textContent?.trim()).toBe('EN');
    // Das Kürzel ist Zierat wie die Icons der Nachbarknöpfe; der zugängliche
    // Name ist der ganze Satz.
    expect(knopf.querySelector('.boerdi-lang-code')?.getAttribute('aria-hidden')).toBe('true');

    knopf.click();
    f.detectChanges();
    expect(knopf.getAttribute('aria-label')).toBe('Switch to German');
    expect(knopf.textContent?.trim()).toBe('DE');
  });

  it('language="en" schaltet die Oberfläche um (Element-Attribut, C1-c)', () => {
    const f = mount();
    f.componentRef.setInput('language', 'en');
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Open chat');
  });

  it('ohne Attribut und ohne [lang] entscheidet der Browser (C1-c)', () => {
    // jsdom meldet `en-US`. Die übrigen Tests dieser Suite setzen deshalb
    // `<html lang="de">` — dieser hier nimmt es weg und belegt damit, dass die
    // schwächste Quelle wirklich angeschlossen ist.
    document.documentElement.removeAttribute('lang');
    const f = mount();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Open chat');
  });

  it('die Nutzerwahl schlägt das Attribut — auch wenn der Host es neu setzt', () => {
    // Ohne das spränge die Sprache beim nächsten Rendern zurück, und der
    // Umschalter wirkte wie ein Fehler.
    const f = mount();
    f.componentRef.setInput('language', 'en');
    f.detectChanges();
    f.componentInstance.toggleLanguage();          // Nutzer will Deutsch
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Chat öffnen');

    f.componentRef.setInput('language', 'en');     // Host setzt erneut
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-fab')?.getAttribute('aria-label')).toBe('Chat öffnen');
  });

  it('primary-color landet validiert auf der Host-Custom-Property', () => {
    const f = mount();
    f.componentRef.setInput('primaryColor', '#0b7285');
    f.detectChanges();
    const host = f.nativeElement as HTMLElement;
    expect(host.style.getPropertyValue('--boerdi-primary')).toBe('#0b7285');
    // Ungültige Eingabe der Host-Seite räumt den Override ab (CSS-Default greift).
    f.componentRef.setInput('primaryColor', 'url(javascript:alert(1))');
    f.detectChanges();
    expect(host.style.getPropertyValue('--boerdi-primary')).toBe('');
  });

  it('initial-state="expanded" startet offen', () => {
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(true);
  });

  it('spätere initial-state-Änderung schaltet um (ALT ngOnChanges, !firstChange)', () => {
    const f = mount();
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(false);
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(true);
    f.componentRef.setInput('initialState', 'collapsed');
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(false);
  });

  it('Public API: open/close/toggle/isChatbotOpen sind idempotent', () => {
    const f = mount();
    f.detectChanges();
    const c = f.componentInstance;
    c.openChatbot();
    c.openChatbot();
    expect(c.isChatbotOpen()).toBe(true);
    c.toggleChatbot();
    expect(c.isChatbotOpen()).toBe(false);
    c.closeChatbot();
    expect(c.isChatbotOpen()).toBe(false);
  });

  it('Escape schließt das offene Panel, bei geschlossenem ist es ein No-Op', () => {
    const f = mount();
    f.detectChanges();
    const c = f.componentInstance;
    c.onEscapeKey();
    expect(c.isChatbotOpen()).toBe(false);
    c.openChatbot();
    c.onEscapeKey();
    expect(c.isChatbotOpen()).toBe(false);
  });

  it('Guide-Env erreicht die Shell auch beim Default-Embed (Lazy-Mount)', async () => {
    // Die Shell hängt am Lazy-Gate: beim Default `initial-state="collapsed"` ist
    // sie beim Auflösen des Config-Boots noch nicht gemountet. Ein direkter
    // `this.shell()?.setGuideEnv(...)` wäre dort still verschluckt worden — der
    // Chat-Client hätte dauerhaft `guide_mode: false` gesendet und damit den
    // Backend-Default `True` überschrieben (Lotsen-Modus aus für die häufigste
    // Embed-Variante). Deshalb zieht ein Effect es nach dem Mount nach.
    //
    // Spion am Prototyp, nicht an der Instanz: die Instanz existiert erst nach
    // dem Öffnen, der Aufruf soll aber unabhängig vom Zeitpunkt sichtbar sein.
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setGuideEnv');
    const f = mount();
    f.detectChanges();
    await Promise.resolve();          // GuideBoot.load() auflösen lassen
    expect(spy).not.toHaveBeenCalled();   // noch keine Shell → nichts zu setzen

    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();

    expect(spy).toHaveBeenCalled();
    expect(spy.mock.calls.at(-1)?.[0]).toBe(true);   // guide_mode
    spy.mockRestore();
  });

  // ── `result-schema` (Nutzer-Entscheid 2026-08-14) ────────────────────
  // Das Schema kommt je Einbau als Attribut. Custom-Element-Attribute sind
  // IMMER Zeichenketten — die Hülle muss also parsen, und zwar so, dass ein
  // Tippfehler auf der Gastseite den Chat nicht mitnimmt.

  it('result-schema erreicht die Shell als Objekt', () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setResultSchema');
    const f = mount();
    f.componentRef.setInput('resultSchema', '{"type":"object","required":["taxon_id"]}');
    f.componentInstance.openChatbot();
    f.detectChanges();

    expect(spy.mock.calls.at(-1)?.[0]).toEqual({ type: 'object', required: ['taxon_id'] });
    spy.mockRestore();
  });

  it('kaputtes JSON kippt den Chat nicht — es gilt als „kein Schema"', () => {
    // Ein Attribut ist Handarbeit einer fremden Seite. Ein fehlendes
    // Anführungszeichen darf höchstens die Zusatzfunktion kosten, nie den Chat.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setResultSchema');
    const f = mount();
    f.componentRef.setInput('resultSchema', '{type: object,,}');
    f.componentInstance.openChatbot();
    f.detectChanges();

    expect(spy.mock.calls.at(-1)?.[0]).toBeNull();
    expect(warn).toHaveBeenCalled();   // die Gastseite soll ihren Tippfehler finden
    spy.mockRestore();
    warn.mockRestore();
  });

  it('ein JSON-Array ist kein Schema-Objekt und gilt als keins', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setResultSchema');
    const f = mount();
    f.componentRef.setInput('resultSchema', '[1,2,3]');
    f.componentInstance.openChatbot();
    f.detectChanges();

    expect(spy.mock.calls.at(-1)?.[0]).toBeNull();
    spy.mockRestore();
    warn.mockRestore();
  });

  it('ohne Attribut wird null gemeldet — kein Schema ist auch eine Auskunft', () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setResultSchema');
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();

    expect(spy.mock.calls.at(-1)?.[0]).toBeNull();
    spy.mockRestore();
  });

  it('TB-E2: das Attribut vorschau erreicht die Shell — und nur ein wahrer Wert schaltet sie ein',
    () => {
      const f = mount();
      f.componentInstance.openChatbot();
      f.detectChanges();
      const shell = f.componentInstance.shell()! as any;
      const spy = vi.spyOn(shell, 'setVorschau');
      f.componentRef.setInput('vorschau', '');
      f.detectChanges();
      expect(spy.mock.calls.at(-1)?.[0]).toBe(true);
      f.componentRef.setInput('vorschau', 'nein');
      f.detectChanges();
      expect(spy.mock.calls.at(-1)?.[0]).toBe(false);
    });

  it('Tour-Rückbau: der Eulen-Kopf startet die Führung über die Shell (`startFuehrung`)', () => {
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();
    const shell = f.componentInstance.shell()! as any;
    const spy = vi.spyOn(shell, 'startFuehrung').mockImplementation(() => undefined);
    const kopf = rootOf(f).querySelector('.boerdi-owl-fuehrung') as HTMLButtonElement;
    expect(kopf.getAttribute('aria-label')).toBe('Führung über die Webseite starten');
    kopf.click();
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('Review Tour-Rückbau: der Eulen-Kopf zeigt die Chip-Sperre der Shell an (`aria-disabled`)', () => {
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();
    // die Regeln der Sperre pinnt die Shell (chat-shell-turn.spec) — hier zählt nur die Anzeige;
    // gesperrt per Schonfrist (Regel C), die gilt unabhängig vom Gruß, der beim Öffnen lädt
    const shell = f.componentInstance.shell()! as any;
    const kopf = rootOf(f).querySelector('.boerdi-owl-fuehrung') as HTMLButtonElement;
    expect(shell.chipsGesperrt()).toBe(false);
    expect(kopf.getAttribute('aria-disabled')).toBeNull();
    shell._schonfrist.set(1);
    f.detectChanges();
    expect(shell.chipsGesperrt()).toBe(true);
    expect(kopf.getAttribute('aria-disabled')).toBe('true');
    shell._schonfrist.set(undefined);
    f.detectChanges();
    expect(kopf.getAttribute('aria-disabled')).toBeNull();
  });

  it('Review Tour-Rückbau: der gesperrte Eulen-Kopf beschreibt die Sperre wie die Chips (`aria-describedby`)',
    () => {
      const f = mount();
      f.componentInstance.openChatbot();
      f.detectChanges();
      const shell = f.componentInstance.shell()! as any;
      const kopf = rootOf(f).querySelector('.boerdi-owl-fuehrung') as HTMLButtonElement;
      expect(kopf.getAttribute('aria-describedby')).toBeNull();
      shell._schonfrist.set(1);
      f.detectChanges();
      const id = kopf.getAttribute('aria-describedby');
      expect(id).toBeTruthy();
      const text = rootOf(f).querySelector(`#${id}`) as HTMLElement | null;
      // derselbe Text wie an den gesperrten Chips, visuell versteckt (wie dort per `hidden`)
      expect(text?.textContent?.trim()).toBe('Erst wieder wählbar, wenn die Antwort da ist');
      expect(text?.hidden).toBe(true);
      shell._schonfrist.set(undefined);
      f.detectChanges();
      expect(kopf.getAttribute('aria-describedby')).toBeNull();
    });

  it('AS-8b: das Attribut probe erreicht die Shell — und nur ein wahrer Wert schaltet sie ein', () => {
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();
    // ohne Attribut nie eine Probe (`_attrIsTrue('')` hieße sonst: an)
    expect(f.componentInstance.shell()?.probe()).toBe(false);
    f.componentRef.setInput('probe', 'true');
    f.componentInstance.openChatbot();
    f.detectChanges();
    expect(f.componentInstance.shell()?.probe()).toBe(true);
    f.componentRef.setInput('probe', 'nein');
    f.detectChanges();
    expect(f.componentInstance.shell()?.probe()).toBe(false);
  });

  it('Browser-Abnahme AS-8: startAblauf gleich nach dem Setzen von probe geht schon als Probe hinaus',
    () => {
      const f = mount();
      f.componentInstance.openChatbot();
      f.detectChanges();
      const shell = f.componentInstance.shell()! as any;
      let probeBeimStart: boolean | null = null;
      vi.spyOn(shell, 'startAblauf').mockImplementation(async () => { probeBeimStart = shell.probe(); });
      // wie die Studio-Vorschau: Attribut gesetzt, Start sofort — ohne Änderungserkennung dazwischen
      f.componentRef.setInput('probe', '');
      f.componentInstance.startAblauf('fuehrung');
      expect(probeBeimStart).toBe(true);
    });

  it('Review AS-8b, Befund 6: angemeldet und mit probe fragt die neue Shell nie nach offenen Vorgängen',
    async () => {
      sessionStorage.setItem(MCP_ACCESS_STORAGE_KEY, 'wlo-test-block');
      const frage = vi.spyOn(ChatApiClient.prototype, 'offeneVorgaenge').mockResolvedValue([]);
      try {
        const f = mount();
        f.componentRef.setInput('probe', '');
        f.componentInstance.openChatbot();
        f.detectChanges();
        await f.whenStable();
        f.detectChanges();
        expect(f.componentInstance.shell()?.probe()).toBe(true);
        expect(frage).not.toHaveBeenCalled();
      } finally {
        frage.mockRestore();
        sessionStorage.removeItem(MCP_ACCESS_STORAGE_KEY);
      }
    });

  it('inline-result-grouping="false" erreicht die Shell (sonst totes Host-Attribut)', () => {
    // Gefunden von e2e/chat.spec.ts: die Shell hat das Attribut seit 8-2i, die
    // Hülle reichte es aber nicht durch — am echten Embed war das flache
    // Karten-Grid also unerreichbar (gleiche Falle wie `data-position` in 8-5).
    const f = mount();
    f.componentRef.setInput('inlineResultGrouping', 'false');
    f.componentInstance.openChatbot();
    f.detectChanges();
    expect(f.componentInstance.shell()?.inlineResultGroupingBool).toBe(false);
  });

  // Paket 19, Audit 2026-10-31 N-6: `boerdi:query-meta` geht nur noch mit
  // `emit-query-meta` an `window`. Der eigene Ausgang `queryMeta` der Hülle hängt
  // am Angular-Ausgang der Shell — er verliert nichts und feuert nicht doppelt.
  it('queryMeta kommt über die Shell, ohne window-Ereignis (N-6)', () => {
    const f = mount();
    f.componentRef.setInput('emitQueryMeta', 'true');
    f.componentInstance.openChatbot();
    f.detectChanges();
    const gesehen: unknown[] = [];
    f.componentInstance.queryMeta.subscribe((d) => gesehen.push(d));
    f.componentInstance.shell()!.queryMeta.emit({ queries: [] });
    window.dispatchEvent(new CustomEvent('boerdi:query-meta', { detail: { queries: ['fremd'] } }));
    expect(gesehen).toEqual([{ queries: [] }]);
  });

  // Review zu N-6: der Output `queryMeta` wird über Angular Elements zum
  // DOM-Ereignis am Element — ohne Attribut darf er nicht feuern.
  it('ohne emit-query-meta feuert der Element-Output queryMeta nicht (N-6)', async () => {
    const f = mount();
    f.componentInstance.openChatbot();
    f.detectChanges();
    const shell = f.componentInstance.shell()! as any;
    vi.spyOn(shell._api, 'stream').mockResolvedValue({
      content: 'Antwort', session_id: 's', cards: [], quick_replies: [], debug: null, ui: {},
      page_action: null, pagination: null, query_metas: [{ search_term: 'mathe' }],
    });
    const gesehen: unknown[] = [];
    f.componentInstance.queryMeta.subscribe((d) => gesehen.push(d));
    shell.isLoading.set(false);
    await shell.sendMessage('frag');
    expect(gesehen).toEqual([]);
    f.componentRef.setInput('emitQueryMeta', 'true');
    f.detectChanges();
    shell.isLoading.set(false);
    await shell.sendMessage('noch mal');
    expect(gesehen).toEqual([{ queries: [{ search_term: 'mathe' }] }]);
  });

  it('emit-query-meta erreicht die Shell (sonst totes Host-Attribut)', () => {
    const f = mount();
    f.componentRef.setInput('emitQueryMeta', 'true');
    f.componentInstance.openChatbot();
    f.detectChanges();
    expect(f.componentInstance.shell()?.emitQueryMeta()).toBe('true');
  });

  // Paket 19, Review zu H-4: ohne `persist-session` reiste die Kennung trotzdem
  // als `?bsid=` (Kopfzeilen-Navigation, Klick-Umschreiber, Lotsen-Navigation).
  it('ohne persist-session gibt die Hülle keine Kennung zur Übergabe heraus (H-4)', () => {
    const f = mount();
    f.componentRef.setInput('persistSession', 'false');
    f.componentRef.setInput('trustedDomains', 'wirlernenonline.de');
    f.componentInstance.openChatbot();
    f.detectChanges();
    const c = f.componentInstance as any;
    c.shell().sessionId = 'bb-12345678-1234-4123-8123-123456789abc';
    const knopf = { id: 'h', label: 'Start', label_en: '', icon: 'home',
      url: 'https://wirlernenonline.de/', new_tab: false };
    expect(c.headerNavHref(knopf)).not.toContain('bsid=');
    expect(c.bridges.ctx.sessionId()).toBeFalsy();
    expect(c.guideNav.ctx.sessionId()).toBeFalsy();
    f.componentRef.setInput('persistSession', 'true');
    f.detectChanges();
    expect(c.headerNavHref(knopf)).toContain('bsid=');
  });

  it('resolvedPageContext trägt den widget-Marker (Backend-Session-Klassifizierung)', () => {
    const f = mount();
    f.detectChanges();
    expect(f.componentInstance.resolvedPageContext()['widget']).toBe(true);
  });

  // ── Der Rahmen der Gastanwendung am Lazy-Gate (G1) ────────────────────
  // Dieselbe Naht wie bei `setGuideEnv` und `startTask` oben: die Shell ist
  // erst nach einem Zyklus da. Der Fall ist hier aber der HÄUFIGSTE, nicht der
  // seltene — „Rahmen gleich beim Aufbau mitgeben" ist das, was eine Gastseite
  // als Erstes tut, und ohne Nachziehen verschwände er still.

  it('ein Rahmen vor dem Mount wartet und erreicht die Shell danach', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setHostInstruction')
      .mockResolvedValue(undefined);
    const f = mount();
    f.detectChanges();
    f.componentInstance.setHostInstruction('Du bist in der Redaktionsumgebung.');
    expect(spy).not.toHaveBeenCalled();          // noch keine Shell

    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();

    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0][0]).toBe('Du bist in der Redaktionsumgebung.');
    spy.mockRestore();
  });

  it('nur einmal: der wartende Rahmen ist nach dem Nachziehen verbraucht', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'setHostInstruction')
      .mockResolvedValue(undefined);
    const f = mount();
    f.componentInstance.setHostInstruction('einmalig');
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    f.detectChanges();                            // weitere Zyklen dürfen nichts wiederholen

    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  // ── Start eines Ablaufs von der Gastseite (AS-4b) ──────────────────────
  it('startAblauf vor dem Mount öffnet, wartet und erreicht die Shell danach', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const f = mount();
    f.detectChanges();
    f.componentInstance.startAblauf('baum', { sammlung: 'x' });
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();

    expect(f.componentInstance.isChatbotOpen()).toBe(true);
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0]).toEqual(['baum', { sammlung: 'x' }]);
    f.detectChanges();
    expect(spy).toHaveBeenCalledTimes(1);           // verbraucht
    spy.mockRestore();
  });

  it('die Attribute ablauf-start und ablauf-start-daten starten beim ersten Öffnen', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const f = mount();
    f.componentRef.setInput('ablaufStart', 'baum');
    f.componentRef.setInput('ablaufStartDaten', '{"sammlung": "x", "neu": true}');
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(spy).not.toHaveBeenCalled();               // das Attribut öffnet nicht von selbst

    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0]).toEqual(['baum', { sammlung: 'x', neu: true }]);
    spy.mockRestore();
  });

  it('Wiederöffnen startet nicht noch einmal (Review AS-4b, Befund 8)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const f = mount();
    f.componentRef.setInput('ablaufStart', 'baum');
    f.detectChanges();
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    f.componentInstance.closeChatbot();
    f.detectChanges();
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  it('startAblauf öffnet auch ein wieder geschlossenes Panel (Befund 3)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const f = mount();
    f.detectChanges();
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.componentInstance.closeChatbot();
    f.detectChanges();
    f.componentInstance.startAblauf('baum');
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(true);
    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  it('eine ungültige Kennung öffnet nichts und warnt (Befund 7)', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const f = mount();
    f.detectChanges();
    f.componentInstance.startAblauf('Nicht Gültig');
    expect(f.componentInstance.isChatbotOpen()).toBe(false);
    expect(warn.mock.calls.map(String).some((z) => z.includes('startAblauf'))).toBe(true);
    warn.mockRestore();
  });

  it('vor dem Mount gehen Auftrag und Ablauf in ihrer Reihenfolge ab (Befund 6)', async () => {
    const folge: string[] = [];
    const ablauf = vi.spyOn(ChatShellComponent.prototype, 'startAblauf')
      .mockImplementation(async () => { folge.push('ablauf'); });
    const zug = vi.spyOn(ChatShellComponent.prototype, 'startTask')
      .mockImplementation(async () => { folge.push('auftrag'); });
    const f = mount();
    f.detectChanges();
    f.componentInstance.startAblauf('baum');
    f.componentInstance.startTask('danach');
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(folge).toEqual(['ablauf', 'auftrag']);
    ablauf.mockRestore();
    zug.mockRestore();
  });

  // ── Wiederkehr (AS-4c) ────────────────────────────────────────────────
  it('fortsetzen-auftrag öffnet den Chat und erreicht die Shell', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'vorgangFortsetzen')
      .mockImplementation(async (_k, nachher) => { nachher?.('gefunden'); return 'gefunden'; });
    const f = mount();
    f.componentRef.setInput('fortsetzenAuftrag', 'job-42');
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(f.componentInstance.isChatbotOpen()).toBe(true);
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0][0]).toEqual({ auftrag: 'job-42' });
    spy.mockRestore();
  });

  it('das Attribut wirkt je Tab nur einmal (Review AS-4c, Befund 3)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'vorgangFortsetzen')
      .mockImplementation(async (_k, nachher) => { nachher?.('gefunden'); return 'gefunden'; });
    for (let i = 0; i < 2; i++) {
      const f = mount();
      f.componentRef.setInput('fortsetzenAuftrag', 'job-einmal');
      f.detectChanges();
      await Promise.resolve();
      f.detectChanges();
    }
    expect(spy).toHaveBeenCalledTimes(1);
    expect(JSON.stringify(sessionStorage)).not.toContain('job-einmal');   // nur ein Hash
    spy.mockRestore();
  });

  it('beide Attribute oder eine kaputte Kennung: nichts öffnet, eine Warnung (Befunde 4, 11)', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const f = mount();
    f.componentRef.setInput('fortsetzenVorgang', '0a1b2c3d-0000-4000-8000-000000000009');
    f.componentRef.setInput('fortsetzenAuftrag', 'job-42');
    f.detectChanges();
    f.componentInstance.vorgangFortsetzen({ auftrag: 'a b' });
    expect(f.componentInstance.isChatbotOpen()).toBe(false);
    expect(warn.mock.calls.map(String).filter((z) => z.includes('vorgangFortsetzen'))).toHaveLength(2);
    warn.mockRestore();
  });

  it('der Merker steht erst nach einem Ergebnis — ohne Anmeldung wirkt das Attribut wieder (AS-4, Befund 6)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'vorgangFortsetzen').mockResolvedValue('anmeldung');
    for (let i = 0; i < 2; i++) {
      const f = mount();
      f.componentRef.setInput('fortsetzenAuftrag', 'job-spaeter');
      f.detectChanges();
      await Promise.resolve();
      f.detectChanges();
      await Promise.resolve();
    }
    expect(spy).toHaveBeenCalledTimes(2);
    spy.mockRestore();
  });

  it('ablauf-start wirkt je Tab nur einmal (Querschnitts-Review AS-4, Befund 1)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    for (let i = 0; i < 2; i++) {
      const f = mount();
      f.componentRef.setInput('ablaufStart', 'einmal');
      f.componentRef.setInput('ablaufStartDaten', '{"a": 1}');
      f.detectChanges();
      f.componentInstance.openChatbot();
      f.detectChanges();
      await Promise.resolve();
      f.detectChanges();
    }
    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  it('ablauf-start ohne Öffnen geht beim Neuladen nicht verloren (Nachprüfung, Befund 2)', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const ohne = mount();
    ohne.componentRef.setInput('ablaufStart', 'spaeter');
    ohne.detectChanges();                            // nicht geöffnet — die Seite lädt neu
    const f = mount();
    f.componentRef.setInput('ablaufStart', 'spaeter');
    f.detectChanges();
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(spy).toHaveBeenCalledTimes(1);
    spy.mockRestore();
  });

  it('mit fortsetzen-* wirkt ablauf-start in diesem Aufruf nicht (Befund 2)', async () => {
    const ablauf = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const zurueck = vi.spyOn(ChatShellComponent.prototype, 'vorgangFortsetzen')
      .mockImplementation(async (_k, nachher) => { nachher?.('gefunden'); return 'gefunden'; });
    const f = mount();
    f.componentRef.setInput('ablaufStart', 'baum');
    f.componentRef.setInput('fortsetzenAuftrag', 'job-42');
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(zurueck).toHaveBeenCalledTimes(1);
    expect(ablauf).not.toHaveBeenCalled();
    ablauf.mockRestore();
    zurueck.mockRestore();
  });

  it('vorgangFortsetzen zur Laufzeit', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'vorgangFortsetzen')
      .mockImplementation(async (_k, nachher) => { nachher?.('gefunden'); return 'gefunden'; });
    const f = mount();
    f.detectChanges();
    f.componentInstance.vorgangFortsetzen({ vorgang: '0a1b2c3d-0000-4000-8000-000000000009' });
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();
    expect(spy.mock.calls[0][0]).toEqual({ vorgang: '0a1b2c3d-0000-4000-8000-000000000009' });
    spy.mockRestore();
  });

  it('kaputtes JSON in ablauf-start-daten startet nichts und nennt keine Werte', async () => {
    const spy = vi.spyOn(ChatShellComponent.prototype, 'startAblauf').mockResolvedValue(undefined);
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const f = mount();
    f.componentRef.setInput('ablaufStart', 'baum');
    f.componentRef.setInput('ablaufStartDaten', '{geheim: 1');
    f.detectChanges();
    f.componentInstance.openChatbot();
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();

    expect(spy).not.toHaveBeenCalled();
    // nur die eigene Warnung (der Kontext-Ping des Tests warnt ebenfalls)
    const eigene = warn.mock.calls.map(String).filter((z) => z.includes('ablauf-start-daten'));
    expect(eigene).toHaveLength(1);
    expect(eigene[0]).not.toContain('geheim');
    spy.mockRestore();
    warn.mockRestore();
  });

  it('„sofort" vor dem Mount: erst der Rahmen, dann der Zug', async () => {
    // Die Reihenfolge ist die ganze Zusage. Liefe der Zug zuerst, ginge genau
    // der eine Zug ohne den Rahmen, für den die Gastseite ihn gesetzt hat.
    const folge: string[] = [];
    const rahmen = vi.spyOn(ChatShellComponent.prototype, 'setHostInstruction')
      .mockImplementation(async () => { folge.push('rahmen'); });
    const zug = vi.spyOn(ChatShellComponent.prototype, 'startTask')
      .mockImplementation(async () => { folge.push('zug'); });
    const f = mount();
    f.componentInstance.setHostInstruction('Rahmen', { trigger: 'now', message: 'Los' });
    f.detectChanges();
    await Promise.resolve();
    f.detectChanges();

    expect(folge).toEqual(['rahmen', 'zug']);
    expect(zug.mock.calls[0][0]).toBe('Los');
    rahmen.mockRestore();
    zug.mockRestore();
  });
});

describe('WidgetComponent Lotsen-Banner (handlePageAction)', () => {
  beforeEach(() => {
    sessionStorage.clear();
    document.documentElement.setAttribute('lang', 'de');  // siehe oben (C1-c)
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    TestBed.configureTestingModule({
      imports: [WidgetComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
    document.documentElement.removeAttribute('lang');
  });

  it('navigate setzt das Banner-Target und trimmt die URL', () => {
    const c = mount().componentInstance;
    c.handlePageAction({ action: 'navigate', payload: { url: '  https://x.example/a  ', label: 'Ziel' } });
    expect(c.guideNavTarget()).toEqual({ url: 'https://x.example/a', label: 'Ziel' });
  });

  it('Label-Fallback-Kette: label → title → URL', () => {
    const c = mount().componentInstance;
    c.handlePageAction({ action: 'navigate', payload: { url: 'https://x.example', title: 'Titel' } });
    expect(c.guideNavTarget()?.label).toBe('Titel');
    c.handlePageAction({ action: 'navigate', payload: { url: 'https://y.example' } });
    expect(c.guideNavTarget()?.label).toBe('https://y.example');
  });

  it('ignoriert leere URLs, fremde Actions und null-Payloads', () => {
    const c = mount().componentInstance;
    c.handlePageAction({ action: 'navigate', payload: { url: '   ' } });
    c.handlePageAction({ action: 'open_canvas', payload: { url: 'https://x.example' } });
    c.handlePageAction({ action: 'navigate', payload: null });
    expect(c.guideNavTarget()).toBeNull();
  });

  it('cancelGuideNav blendet das Banner aus', () => {
    const c = mount().componentInstance;
    c.handlePageAction({ action: 'navigate', payload: { url: 'https://x.example', label: 'Z' } });
    c.cancelGuideNav();
    expect(c.guideNavTarget()).toBeNull();
  });

  it('Banner rendert Label + beide Buttons und räumt bei „Hier bleiben" ab', () => {
    const f = mount();
    f.componentRef.setInput('initialState', 'expanded');
    f.detectChanges();
    f.componentInstance.handlePageAction({
      action: 'navigate', payload: { url: 'https://x.example', label: 'Fachportal' },
    });
    f.detectChanges();
    const banner = rootOf(f).querySelector('.boerdi-nav-banner');
    expect(banner?.getAttribute('role')).toBe('alert');
    expect(banner?.textContent).toContain('Fachportal');
    const buttons = Array.from(banner?.querySelectorAll('button') ?? []);
    expect(buttons.map(b => b.textContent?.trim())).toEqual(['Bring mich hin', 'Hier bleiben']);
    (buttons[1] as HTMLElement).click();
    f.detectChanges();
    expect(rootOf(f).querySelector('.boerdi-nav-banner')).toBeNull();
  });

  it('confirmGuideNav navigiert NICHT auf untrusted Ziele (T7, fail-closed)', () => {
    const c = mount().componentInstance;
    const before = window.location.href;
    c.handlePageAction({ action: 'navigate', payload: { url: 'https://evil.example/phish' } });
    c.confirmGuideNav();
    expect(c.guideNavTarget()).toBeNull();
    expect(window.location.href).toBe(before);
  });
});

// ── C1-g1b: das Widget waehlt je Schluessel ─────────────────────────────
// Der Server liefert beide Fassungen (C1-g1a); die Wahl faellt hier, weil die
// Sprache zur Laufzeit umschaltbar ist und der Boot-Abruf nur einmal laeuft.

describe('WidgetComponent Config-Sprache (C1-g1b)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false }));
  });
  afterEach(() => vi.unstubAllGlobals());

  function withConfig(f: ComponentFixture<WidgetComponent>): void {
    const c = f.componentInstance as any;
    c.guide.configGreeting.set('Moin');
    c.guide.configGreetingEn.set('Hello');
    c.guide.startReplies.set(['Chip']);
    c.guide.startRepliesEn.set(['Chip EN']);
    c.guide.headerNavButtons.set([
      { id: 'h', label: 'Startseite', label_en: 'Home', icon: 'home',
        url: 'https://x.example', new_tab: false },
      { id: 'k', label: 'Ohne EN', label_en: '', icon: 'home',
        url: 'https://y.example', new_tab: false },
    ]);
  }

  it('deutsche Oberflaeche zeigt die deutsche Fassung', () => {
    const f = mount();
    withConfig(f);
    const c = f.componentInstance as any;
    expect(c.configGreeting()).toBe('Moin');
    expect(c.resolvedStartReplies()).toEqual(['Chip']);
    expect(c.headerNavLabel(c.headerNavButtons()[0])).toBe('Startseite');
  });

  it('englische Oberflaeche zeigt die englische Fassung', () => {
    const f = mount();
    withConfig(f);
    const c = f.componentInstance as any;
    c.lang.i18n.setLocale('en');
    expect(c.configGreeting()).toBe('Hello');
    expect(c.resolvedStartReplies()).toEqual(['Chip EN']);
    expect(c.headerNavLabel(c.headerNavButtons()[0])).toBe('Home');
  });

  it('ein leeres englisches Feld faellt auf das deutsche zurueck', () => {
    const f = mount();
    withConfig(f);
    const c = f.componentInstance as any;
    c.lang.i18n.setLocale('en');
    // „nicht gepflegt" heisst deutsch — nicht leer. Dieselbe Regel wie im
    // Backend-Loader (C1-g1a).
    expect(c.headerNavLabel(c.headerNavButtons()[1])).toBe('Ohne EN');
  });
});

// ── Paket 18E: Spur in der Konsole — die Fehlerart, nie der Text ─────────────
const MARKE = 'KANARIE7Q';
const ausgabe = (spy: { mock: { calls: unknown[][] } }): string =>
  spy.mock.calls.flat().map(String).join(' ');

describe('Paket 18E: Spur, wenn der Seitenkontext scheitert', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    TestBed.configureTestingModule({
      imports: [WidgetComponent],
      providers: [provideZonelessChangeDetection()],
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('die Navigation bricht nicht, und DEBUG nennt die Fehlerart, nie den Kontext', () => {
    const debug = vi.spyOn(console, 'debug').mockImplementation(() => {});
    const widget = mount().componentInstance as unknown as {
      shell: () => unknown;
      refreshPageContext(notify: boolean): void;
    };
    widget.shell = () => ({ onSpaContextChange: () => { throw new TypeError(MARKE); } });

    expect(() => widget.refreshPageContext(true)).not.toThrow();
    expect(debug).toHaveBeenCalledTimes(1);
    expect(ausgabe(debug)).toContain('TypeError');
    expect(ausgabe(debug)).not.toContain(MARKE);
  });
});
