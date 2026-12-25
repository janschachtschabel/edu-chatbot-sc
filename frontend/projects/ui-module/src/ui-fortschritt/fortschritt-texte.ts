/**
 * Texte von `<boerdi-ui-fortschritt>` (Paket K1b), Deutsch und Englisch. Die Uhrzeit über `Intl`;
 * der Satz aus den Block-Daten (`text`) setzt das Element immer als `textContent`.
 */
export type Sprache = 'de' | 'en';

const DE = {
  titel: 'Auftrag im Hintergrund',
  laeuft: 'Läuft noch …',
  prueft: 'Der Stand wird geprüft …',
  stoerung: 'Den Stand kann ich gerade nicht abrufen – ich versuche es weiter.',
  stoerungManuell: 'Den Stand kann ich gerade nicht abrufen – versuch es gleich noch einmal mit „Jetzt prüfen“.',
  fertig: 'Fertig – das Ergebnis wird abgeholt …',
  fehlerAuftrag: 'Der Auftrag ist nicht gelungen – gleich steht im Chat, wie es weitergeht.',
  abgeholt: 'Erledigt – die Antwort steht im Chat.',
  abgeschlossen: 'Dieser Auftrag ist abgeschlossen.',
  halt: 'Den Stand sehe ich nur, solange du angemeldet bist. Melde dich an und prüfe dann erneut.',
  abgewiesen: 'Den Stand dieses Auftrags darf ich mit deiner Anmeldung nicht abrufen – melde dich neu an und starte den Ablauf noch einmal.',
  manuell: 'Ich frage nicht mehr von selbst nach. Mit „Jetzt prüfen“ siehst du den Stand.',
  nurLesen: 'Dieser Auftrag wird hier nicht mehr verfolgt.',
  zuletzt: (zeit: string) => `Zuletzt geprüft um ${zeit} Uhr.`,
  /** K6: „k von n fertig“ — die Zahlen schon nach der Sprache formatiert. */
  fortschritt: (fertig: string, gesamt: string) => `${fertig} von ${gesamt} fertig`,
  /** Durchtest Paket K: gescheiterte getrennt — „, m fehlgeschlagen“ hinter „k von n fertig“. */
  fehlgeschlagen: (anzahl: string) => `, ${anzahl} fehlgeschlagen`,
  jetzt: 'Jetzt prüfen',
  abholen: 'Ergebnis abholen',
  abbrechen: 'Auftrag abbrechen',
  balken: 'Auftrag läuft',
};

export type FortschrittTexte = typeof DE;

const EN: FortschrittTexte = {
  titel: 'Job in the background',
  laeuft: 'Still running …',
  prueft: 'Checking the status …',
  stoerung: 'I can’t fetch the status right now – I’ll keep trying.',
  stoerungManuell: 'I can’t fetch the status right now – try “Check now” again in a moment.',
  fertig: 'Done – fetching the result …',
  fehlerAuftrag: 'The job did not succeed – the chat will say how to go on in a moment.',
  abgeholt: 'Done – the answer is in the chat.',
  abgeschlossen: 'This job is finished.',
  halt: 'I can only see the status while you are signed in. Sign in, then check again.',
  abgewiesen: 'I am not allowed to fetch the status of this job with your sign-in – please sign in again and start the workflow once more.',
  manuell: 'I no longer check on my own. Use “Check now” to see the status.',
  nurLesen: 'This job is no longer tracked here.',
  zuletzt: (zeit: string) => `Last checked at ${zeit}.`,
  fortschritt: (fertig: string, gesamt: string) => `${fertig} of ${gesamt} done`,
  fehlgeschlagen: (anzahl: string) => `, ${anzahl} failed`,
  jetzt: 'Check now',
  abholen: 'Fetch result',
  abbrechen: 'Cancel job',
  balken: 'Job running',
};

export function texte(sprache: Sprache): FortschrittTexte {
  return sprache === 'en' ? EN : DE;
}

/** K6: eine Zahl in der Sprache (Tausender: „1.200“ bzw. „1,200“). */
export function zahl(sprache: Sprache, n: number): string {
  return new Intl.NumberFormat(sprache === 'en' ? 'en-GB' : 'de-DE').format(n);
}

export function uhrzeit(sprache: Sprache, ms: number): string {
  return new Intl.DateTimeFormat(sprache === 'en' ? 'en-GB' : 'de-DE', { hour: '2-digit', minute: '2-digit' })
    .format(new Date(ms));
}
