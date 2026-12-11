import { signal } from '@angular/core';

import type { PanelSizeStep } from '../element/attr';
import { OWL_HINT_KEY, eulenMerker, isValidSessionId } from '../session/session-id';
import { computeInitialExpanded } from './widget-init';

/** Seams, die die Zustandsmaschine beim Öffnen/Schließen braucht — alle als
 *  deferred Arrows, damit jeder Zugriff live gegen den echten Zustand geht. */
export interface PanelStateContext {
  /** Session-ID der Chat-Shell. `undefined`/`''` = noch nicht bereit (der
   *  Owl-Hinweis pollt dann kurz nach). */
  sessionId: () => string | undefined;
  /** Nachrichten-Liste ans Ende scrollen (nach dem Öffnen). */
  scrollToLatest: () => void;
  /** Eingabefeld fokussieren (nach dem Öffnen). */
  focusInput: () => void;
  /** Floating-Button fokussieren (nach dem Schließen). */
  focusFab: () => void;
  /** Laufende Mikrofon-Aufnahme stoppen und verwerfen — nichts transkribieren,
   *  nichts senden (Paket 19, Audit 2026-10-31 M-13). Zugeklappt ist die
   *  Aufnahme-Anzeige unsichtbar; das Mikrofon liefe sonst ungesehen weiter. */
  discardRecording: () => void;
  /** `cb` ausführen, NACHDEM Angular gerendert hat.
   *
   *  8-6: ALT stapelte hier zwei `requestAnimationFrame` — unter zone.js war die
   *  Prüfung am Ende des Klick-Turns schon gelaufen, das DOM also aktuell. Im
   *  zoneless Betrieb gilt das nicht mehr, und rAF ist zusätzlich die falsche
   *  Uhr: in einem nicht komponierenden Tab (Hintergrund-Tab, verborgenes Panel)
   *  feuert es überhaupt nicht — live nachgemessen. Solange das Panel noch
   *  `display: none` trägt, ist ein `focus()` darin ein stiller No-Op.
   *  Die Hülle liefert hier `afterNextRender`. */
  afterRender: (cb: () => void) => void;
}

/**
 * PanelState — die Auf/Zu-Zustandsmaschine der Widget-Hülle: `expanded`,
 * der `everExpanded`-Lazy-Mount-Latch und der einmalige Owl-Hinweis.
 * Port von ALT `widget.component.ts` (setExpanded 499-545, Public API 476-494,
 * Escape 460-463, _maybeShowOwlHint 551-568).
 *
 * simplify: ALT hält `expanded`/`everExpanded`/`hintActive` als plain Felder und
 * stößt Change-Detection per `cdr.markForCheck()` + `zone.run()` an (nötig, weil
 * Host-Seiten die Public API außerhalb der Angular-Zone aufrufen). Hier sind alle
 * drei Signals — im zoneless Betrieb plant ein Signal-Write die Prüfung selbst.
 * Der `markForCheck`-Seam entfällt damit ersatzlos; Verhalten identisch.
 */
export class PanelState {
  /** Panel offen? Steuert `.expanded` + `.boerdi-panel--hidden` im Template. */
  readonly expanded = signal(false);
  /** Lazy-Mount-Latch: beim allerersten Öffnen `true` und dann konstant, damit
   *  die Chat-Shell im DOM bleibt und ihren Zustand (Nachrichten, Karten) über
   *  ein Collapse hinweg behält. Wer das Widget nie öffnet, zahlt nichts. */
  readonly everExpanded = signal(false);
  /** Owl-Kopf wackelt + Sprechblase (3 s, einmal pro Session). */
  readonly hintActive = signal(false);
  /** U2a — Größenstufe des Panels. Zwei feste Stufen statt freier Größe
   *  (Nutzer-Entscheid): ein Ziehgriff müsste Maße speichern, gegen den
   *  Viewport kappen und am Rand des Shadow-DOM auf Zeigerereignisse hören.
   *
   *  Eigene Achse neben `expanded`: wer vergrößert und zuklappt, will beim
   *  nächsten Öffnen nicht wieder das kleine Panel sehen. Bewusst NICHT
   *  persistiert — die Stufe gehört zum Besuch, nicht zum Gerät. */
  readonly sizeStep = signal<PanelSizeStep>('small');

  private _owlHintDone = false;
  private _owlHintTries = 0;
  private readonly _owlHintTimers = new Set<ReturnType<typeof setTimeout>>();

  constructor(private readonly ctx: PanelStateContext) {
    // Review zu H-4: ein Eintrag aus der Zeit vor Paket 19 trug die volle ID.
    // Weg damit schon beim Boot — nicht erst, wenn jemand das Panel öffnet.
    try {
      if (isValidSessionId(localStorage.getItem(OWL_HINT_KEY))) localStorage.removeItem(OWL_HINT_KEY);
    } catch { /* ignore */ }
  }

  /** Boot-Entscheidung (ALT ngOnInit 260-266): initial-state / ?bsid= /
   *  wartender Ablauf. Bewusst NICHT über `setExpanded` — beim Boot gibt es noch
   *  nichts zu scrollen und keinen Fokus zu setzen. */
  initExpanded(initialState: 'collapsed' | 'expanded'): void {
    const open = computeInitialExpanded(initialState);
    this.expanded.set(open);
    if (open) this.everExpanded.set(true);
  }

  /** Anfangsstufe aus dem Host-Attribut `size`. Wie `initExpanded` eine reine
   *  Boot-Zuweisung — der Umschalter darunter ist der Bedienweg. */
  initSize(step: PanelSizeStep): void {
    this.sizeStep.set(step);
  }

  /** Umschalter der Eingabezeile: klein ⇄ groß. */
  toggleSize(): void {
    this.sizeStep.update((s) => (s === 'small' ? 'large' : 'small'));
  }

  /** Zentraler Setter — alle Öffnen/Schließen-Pfade (Toggle-Button, Public API,
   *  `initial-state`-Attribut) laufen hier zusammen. Verbatim ALT 499-545. */
  setExpanded(open: boolean): void {
    if (this.expanded() === open) return;
    this.expanded.set(open);
    if (open) this.everExpanded.set(true);

    // Beim Öffnen: Nachrichten-Liste ans Ende scrollen, damit der User die
    // letzten Bot-Antworten sieht (wichtig für `openChatbot()`-Aufrufe vom
    // Host — sonst wäre der lange zurückliegende Verlauf-Anfang sichtbar).
    // Beides erst NACH dem Rendern: vorher trägt das Panel noch
    // `display: none` (Scroll-Höhe 0, `focus()` wirkungslos).
    if (open) {
      this._maybeShowOwlHint();
      try {
        this.ctx.afterRender(() => {
          try { this.ctx.scrollToLatest(); } catch { /* ignore */ }
          // A11y: Fokus ins Eingabefeld, sobald das Panel sichtbar ist —
          // Tastatur-Nutzer können sofort tippen, ohne erst hinzutabben.
          try { this.ctx.focusInput(); } catch { /* ignore */ }
        });
      } catch { /* ignore */ }
    } else {
      // M-13: zugeklappt (auch per Escape) ist die Aufnahme-Anzeige unsichtbar.
      try { this.ctx.discardRecording(); } catch { /* ignore */ }
      // A11y: Fokus zurück auf den FAB — er wird beim Schließen erst neu
      // gerendert, existiert also vorher gar nicht.
      try {
        this.ctx.afterRender(() => {
          try { this.ctx.focusFab(); } catch { /* ignore */ }
        });
      } catch { /* ignore */ }
    }
  }

  /** Umschalten (FAB- und Schließen-Button). */
  toggle(): void {
    this.setExpanded(!this.expanded());
  }

  /** A11y: Escape schließt das offene Panel — Tastatur-Nutzer erwarten das.
   *  Der Listener sitzt am Host-Element, feuert also nur bei Fokus im Widget. */
  onEscape(): void {
    if (this.expanded()) this.setExpanded(false);
  }

  /** Owl-Hinweis anstoßen, falls fällig. Öffentlich, weil die Hülle ihn auf den
   *  Auto-Open-Pfaden (`?bsid=`, wartender Ablauf) selbst auslösen muss: dort setzt
   *  `initExpanded` die Signals direkt und `setExpanded` läuft nie (ALT 310). */
  showOwlHintIfDue(): void {
    this._maybeShowOwlHint();
  }

  /** Beim Entfernen des Widgets: offene Hinweis-Timer abräumen (Audit
   *  2026-09-29) — die Gastseite kann das Custom Element jederzeit aushängen. */
  destroy(): void {
    this._owlHintDone = true;
    for (const t of this._owlHintTimers) clearTimeout(t);
    this._owlHintTimers.clear();
  }

  private _owlHintTimer(fn: () => void, ms: number): void {
    const t = setTimeout(() => {
      this._owlHintTimers.delete(t);
      fn();
    }, ms);
    this._owlHintTimers.add(t);
  }

  /** Einmaliger Owl-Hinweis beim ersten Öffnen einer Session: Kopf wackelt +
   *  Sprechblase 3 s, dann weg. Das localStorage-Flag hängt an der Session-ID —
   *  „Neuer Chat" (neue ID) hintet erneut, Reopen/Reload derselben Session
   *  nicht. Verbatim ALT 551-568; seit Paket 19 (H-4) steht dort nur ein
   *  Prüfwert der ID (`eulenMerker`), nie die ID selbst — auch nicht bei
   *  `persist-session="false"`. Ein alter Eintrag mit voller ID wird beim
   *  nächsten Öffnen überschrieben. */
  private _maybeShowOwlHint(): void {
    if (this._owlHintDone) return;
    const sid = this.ctx.sessionId();
    if (!sid) {
      // Shell/sessionId noch nicht bereit → kurz später erneut (max ~4 s).
      if (this._owlHintTries++ < 20) this._owlHintTimer(() => this._maybeShowOwlHint(), 200);
      return;
    }
    this._owlHintDone = true;
    const merker = eulenMerker(sid);
    let last = '';
    try { last = localStorage.getItem(OWL_HINT_KEY) || ''; } catch { /* ignore */ }
    if (last === merker) return;  // diese Session schon gehinted
    try { localStorage.setItem(OWL_HINT_KEY, merker); } catch { /* ignore */ }
    this.hintActive.set(true);
    this._owlHintTimer(() => this.hintActive.set(false), 3000);
  }
}
