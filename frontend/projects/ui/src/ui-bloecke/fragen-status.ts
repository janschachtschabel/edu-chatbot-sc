/**
 * Zustand abfragender UI-Blöcke im Widget (Paket U1-d1).
 *
 * Der Server schließt die offene Frage mit jedem Zug der Person (`services/ui_antwort`) und leitet
 * im Verlauf `beantwortet`/`veraltet` ab (`ui_module/antwort.status_ableiten`). Das Widget zieht
 * sofort nach: der beantwortete Block zeigt nur noch die Antwort, jede andere offene Frage wird
 * veraltet. Reine Funktionen über der Nachrichtenliste; unveränderte Nachrichten behalten ihre
 * Identität (OnPush, `track`).
 */
import type { UiBlock } from '@boerdi/ui-module';

import type { ChatMessage } from '../grouping/message-types';
import { sitzungsWache } from '../session/session-id';

function mitBloecken(
  msgs: ChatMessage[], aendern: (msg: ChatMessage, block: UiBlock) => UiBlock,
): ChatMessage[] {
  let geaendert = false;
  const neu = msgs.map((msg) => {
    const bloecke = msg.ui?.ui_bloecke;
    if (!bloecke?.length) return msg;
    const ersetzt = bloecke.map((b) => aendern(msg, b));
    if (ersetzt.every((b, i) => b === bloecke[i])) return msg;
    geaendert = true;
    return { ...msg, ui: { ...msg.ui, ui_bloecke: ersetzt } };
  });
  return geaendert ? neu : msgs;
}

const offen = (b: UiBlock) => b.art === 'abfragen' && b.status === 'offen';

/** Den Block `blockId` der Nachricht `nachrichtId` als beantwortet vermerken — nur, solange er offen ist. */
export function alsBeantwortet(
  msgs: ChatMessage[], nachrichtId: string, blockId: string, antwort: Record<string, unknown>,
): ChatMessage[] {
  return mitBloecken(msgs, (msg, b) =>
    msg.id === nachrichtId && b.block_id === blockId && offen(b)
      ? { ...b, status: 'beantwortet', antwort } : b);
}

/** Review U1-d1, Befund 7: Der Zug mit der Antwort kam nie beim Server an (Netz, Fehlerblase ohne
 *  `connected`) — die lokal beantwortete Frage ist wieder offen; dort ist sie es ja auch. */
export function wiederOffen(msgs: ChatMessage[], nachrichtId: string, blockId: string): ChatMessage[] {
  return mitBloecken(msgs, (msg, b) =>
    msg.id === nachrichtId && b.block_id === blockId && b.art === 'abfragen' && b.status === 'beantwortet'
      ? { ...b, status: 'offen', antwort: null } : b);
}

/** Der Server nahm den Zug an, wies ihn aber mit „versuch es noch einmal“ ab (Drosselung, ausgefallene
 *  Prüfung) und führt die Frage weiter als offen (`ui.frage_wieder_offen`). */
export function frageWiederOffen(msgs: ChatMessage[], blockId: string): ChatMessage[] {
  return mitBloecken(msgs, (_msg, b) =>
    b.block_id === blockId && b.art === 'abfragen' && (b.status === 'beantwortet' || b.status === 'veraltet')
      ? { ...b, status: 'offen', antwort: null } : b);
}

/** Paket N4: die Freigabe-Box eines Auftrags (Inhaltsrahmen mit `freigabe`) — ab dem nächsten Zug
 *  nur noch Quittung, wie der Verlauf sie ableitet (`ui_module/antwort.status_ableiten`). */
const freigabeBox = (b: UiBlock) =>
  b.modul === 'ui_inhaltsrahmen' && b.status === 'nur_anzeige' && !!b.daten?.['freigabe'];

/** Review UE-E, Befund 1: die Entscheidung dieser Box kam nicht (oder nicht sicher) an — genau sie zeigt
 *  ihre Knöpfe wieder. Das Backend löst eine Kennung höchstens einmal ein; war sie es schon, sagt die Antwort auf
 *  den zweiten Klick, was daraus wurde (`services/ablauf/auftrag_vermerk`). */
export function freigabeWiederOffen(msgs: ChatMessage[], ablauf: string, freigabe: string): ChatMessage[] {
  return mitBloecken(msgs, (_msg, b) => {
    const f = b.daten?.['freigabe'] as { ablauf?: unknown; id?: unknown } | undefined;
    return b.status === 'veraltet' && b.modul === 'ui_inhaltsrahmen' && f?.ablauf === ablauf && f.id === freigabe
      ? { ...b, status: 'nur_anzeige' } : b;
  });
}

/** Jede noch offene Frage ist ab dem nächsten Zug der Person veraltet. */
export function offeneFragenSchliessen(msgs: ChatMessage[]): ChatMessage[] {
  return mitBloecken(msgs, (_msg, b) => (offen(b) || freigabeBox(b) ? { ...b, status: 'veraltet' } : b));
}

/** Schließt mit jedem Zug die offenen Fragen und öffnet sie wieder, wenn der Zug nie beim Server ankam — dort sind
 *  sie dann noch offen. Eine Instanz je Shell: nur so sieht ein alter Zug, dass inzwischen ein späterer lief. */
export class FragenSchluss {
  private zug = 0;

  constructor(
    private readonly aendern: (updater: (msgs: ChatMessage[]) => ChatMessage[]) => void,
    private readonly sessionId: () => string,
  ) {}

  /** Alle offenen Fragen schließen. Der Rückgabewert öffnet genau diese wieder, mit ihrem Stand davor —
   *  nicht nach einem späteren Zug und nicht in einer anderen Sitzung. */
  schliessen(): () => void {
    const zug = ++this.zug;
    const veraltet = sitzungsWache(this.sessionId);
    const vorher = new Map<string, UiBlock['status']>();
    const schluessel = (msg: ChatMessage, b: UiBlock) => `${msg.id} ${b.block_id}`;
    this.aendern((msgs) => {
      for (const msg of msgs) {
        for (const b of msg.ui?.ui_bloecke ?? []) if (offen(b) || freigabeBox(b)) vorher.set(schluessel(msg, b), b.status);
      }
      return offeneFragenSchliessen(msgs);
    });
    return () => {
      if (zug !== this.zug || veraltet() || !vorher.size) return;
      this.aendern((msgs) => mitBloecken(msgs, (msg, b) => {
        const status = vorher.get(schluessel(msg, b));
        return status && b.status === 'veraltet' ? { ...b, status } : b;
      }));
    };
  }
}
