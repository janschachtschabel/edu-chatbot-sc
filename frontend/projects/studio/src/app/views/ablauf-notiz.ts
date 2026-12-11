/**
 * Was eine Zeile in der Liste der Abläufe über den Titel hinaus sagt (AS-0, Paket F — Plan
 * 2026-11-20): an/aus als Etikett, die Kennung und in Worten, wodurch der Ablauf startet
 * („Startet durch: Knopf · getippt (…)“), darunter was er verwendet („Verwendet: …“). Die Kennung
 * steht allein als Zusatz (Schreibmaschinenschrift), die beiden Sätze sind Fließzeilen der Liste
 * (`ListEntry.zeilen`: Schrift der Oberfläche, je höchstens zweizeilig).
 * Text statt Farbe (WCAG 1.4.1): ein ausgeschalteter oder fehlerhafter Ablauf steht so auch
 * vorgelesen und in Schwarzweiß fest. Gerechnet hat der Server (`GET /api/config/ablaeufe`); hier
 * entstehen nur die Sätze.
 */
import type { AblaufZeile } from '../core/ablauf-api.service';
import type { ListEntry } from '../schema-form/entry-list.component';

type T = (key: string, params?: Record<string, string | number>) => string;
type Plural = (key: string, count: number, params?: Record<string, string | number>) => string;

/** Etikett (an/aus), Kennung und die Fließzeilen („Startet durch“, „Verwendet“) eines Eintrags. */
export type AblaufZusatz = Pick<ListEntry, 'note' | 'badge' | 'zeilen'>;

const TRENNER = ' · ';

export function ablaufZusatz(zeile: AblaufZeile, t: T, plural: Plural): AblaufZusatz {
  if (!zeile.lesbar) return { note: zeile.id, zeilen: [t('ablaeufe.notiz.unlesbar')] };
  // Befunde vor dem Satz: dahinter läsen sie sich wie ein weiterer Auslöser
  const start = [
    ...(zeile.befunde ? [plural('ablaeufe.notiz.befunde', zeile.befunde)] : []),
    startSatz(zeile, t, plural),
  ].join(TRENNER);
  const verwendet = verwendetSatz(zeile, t, plural);
  return {
    badge: t(zeile.aktiv ? 'ablaeufe.notiz.an' : 'ablaeufe.notiz.aus'),
    note: zeile.id,
    zeilen: verwendet ? [start, verwendet] : [start],
  };
}

/** „Startet durch: …“ — ausgeschaltet „Startet nicht (aus) – eingerichtet: …“. */
function startSatz(zeile: AblaufZeile, t: T, plural: Plural): string {
  const wege = zeile.ausloeser.map((art) => ausloeserText(art, zeile, t, plural));
  const chip = startchipText(zeile, t);
  // Der Startchip startet wie ein Knopf: er steht hinter ihm, ohne Knopf vorn
  if (chip) wege.splice(zeile.ausloeser.indexOf('knopf') + 1, 0, chip);
  const liste = wege.join(TRENNER);
  if (!zeile.aktiv) return liste ? t('ablaeufe.start.ausMit', { liste }) : t('ablaeufe.start.aus');
  return liste ? t('ablaeufe.start.durch', { liste }) : t('ablaeufe.start.keiner');
}

function ausloeserText(art: string, zeile: AblaufZeile, t: T, plural: Plural): string {
  switch (art) {
    case 'knopf': return t('ablaeufe.start.knopf');
    case 'extern': return t('ablaeufe.start.extern');
    // R2-a: der Direktstart der KI steht als Text dabei, nicht nur im Dokument
    case 'agent': return t(zeile.direkt ? 'ablaeufe.start.agentDirekt' : 'ablaeufe.start.agent');
    case 'text': {
      const zahl = zeile.wendungen ?? 0;
      return zahl
        ? plural('ablaeufe.start.text', zahl, { beispiel: zeile.wendung_beispiel ?? '' })
        : t('ablaeufe.start.textLeer');
    }
    case 'modul': {
      const module = (zeile.start_module ?? []).join(', ');
      return module ? t('ablaeufe.start.modul', { module }) : t('ablaeufe.start.modulOhne');
    }
    case 'seite': return plural('ablaeufe.start.seite', zeile.seiten_muster ?? 0);
    // eine Art, die dieses Studio noch nicht kennt, steht mit ihrem Namen da
    default: return art;
  }
}

/**
 * Plan 2026-12-11 (Tour-Rückbau): wo der Ablauf als Startchip steht (`startchip_in` des Servers,
 * `startchip.angeboten_in`) — „Start-Chip (Begrüßung, Seiten-Pill home)“. Meldet der Server, dass
 * der Chip im Widget nicht erscheint (`startchip_startbar: false` — aus, kein Knopf-Auslöser,
 * Pflichtfelder, offene Voraussetzung), steht „– erscheint nicht“ dahinter (R5b-3); das Warum
 * sagt „Prüfen“.
 */
function startchipText(zeile: AblaufZeile, t: T): string {
  const orte = (zeile.startchip_in ?? []).map((ort) => ort === 'begruessung'
    ? t('ablaeufe.start.chip.begruessung')
    : t('ablaeufe.start.chip.seite', { art: ort }));
  if (!orte.length) return '';
  const text = t('ablaeufe.start.chip', { orte: orte.join(', ') });
  return zeile.startchip_startbar === false
    ? t('ablaeufe.start.chipVerborgen', { chip: text })
    : text;
}

/**
 * „Verwendet: …“ — leer, wenn der Ablauf nichts davon einsetzt. Die Flows stehen vorn: die Zeile
 * ist in der Liste auf zwei Zeilen gekürzt, und „schreibt ins Repository“ soll nicht als Erstes
 * abgeschnitten werden. Die UI-Module stehen mit Namen da — die Suche der Liste findet so vom Modul zu seinen
 * Abläufen (Review AS-0, Befund 8).
 */
function verwendetSatz(zeile: AblaufZeile, t: T, plural: Plural): string {
  const flows = zeile.flows?.length ?? 0;
  const werkzeuge = zeile.werkzeuge?.length ?? 0;
  const module = zeile.ui_module ?? [];
  const teile: string[] = [];
  if (flows) {
    teile.push(plural(
      zeile.flow_schreibt ? 'ablaeufe.verwendet.flowsSchreibt' : 'ablaeufe.verwendet.flows', flows));
  }
  if (werkzeuge) teile.push(plural('ablaeufe.verwendet.werkzeuge', werkzeuge));
  if (module.length) {
    teile.push(plural('ablaeufe.verwendet.module', module.length, { namen: module.join(', ') }));
  }
  return teile.length ? t('ablaeufe.verwendet', { liste: teile.join(TRENNER) }) : '';
}
