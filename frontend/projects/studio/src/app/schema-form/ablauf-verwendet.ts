/**
 * Paket B (Plan 2026-11-20, Nachtrag): „Verwendet“ — was ein Ablauf einsetzt und wo.
 *
 * Werkzeuge (aus Werkzeug-Schritten und aus den Werkzeugen der KI-Abschnitte), UI-Module und
 * Kestra-Flows, je mit den Schritten, die sie nutzen; dazu die Seiten einer Führung mit den Rechnern
 * ihrer Adressen. Aus dem offenen Entwurf gerechnet, ohne Server — wie die Schrittfolge
 * (`ablauf-folge.ts`): ein Entwurf mit falscher Form ergibt eine leere Übersicht statt eines Fehlers.
 *
 * Review Studio, Befund 6 (Plan 2026-11-20): ein UI-Modul, das die KI als Werkzeug bekommt
 * (`agent.werkzeuge`), ist ein UI-Modul — es stand sonst zweimal da (unter „Werkzeuge“ und unter
 * „UI-Module“), und die Zahlen wichen von der Liste der Abläufe ab, die der Server rechnet. Was ein
 * Modul ist, sagt der geladene Katalog (`ablauf_module`); ohne ihn die Vorsilbe `ui_`.
 */
import { adressRechner, schrittAnhang } from './ablauf-schritt';
import { istObjekt, text } from './roh';

/** Ein Schritt, der etwas nutzt: seine Stelle in `schritte` und seine Kennung. */
export interface SchrittOrt {
  readonly nr: number;
  readonly id: string;
}

export interface Verwendung {
  /** Ungekürzt — ein Flow mit seinem Namensraum. */
  readonly name: string;
  /** Nur UI-Module: der Titel aus dem Katalog („Ordner und Dateien“) — fehlt ohne Katalog oder Titel. */
  readonly titel?: string;
  /** In der Reihenfolge des Ablaufs, je Schritt einmal. */
  readonly schritte: readonly SchrittOrt[];
  /** Nur Flows: ein Schritt damit schreibt ins Repository (`repo_schreibt`). */
  readonly schreibt: boolean;
}

export interface VerwendeteSeiten {
  readonly schritte: readonly SchrittOrt[];
  /** Die Rechner der vollen Adressen, je einmal — ein Pfad (`/home/`) nennt keinen. */
  readonly hosts: readonly string[];
}

export interface Verwendet {
  readonly werkzeuge: readonly Verwendung[];
  readonly module: readonly Verwendung[];
  readonly flows: readonly Verwendung[];
  readonly seiten: VerwendeteSeiten | null;
}

type Sammlung = Map<string, { schritte: SchrittOrt[]; schreibt: boolean }>;

function merke(sammlung: Sammlung, name: string, ort: SchrittOrt, schreibt = false): void {
  const da = sammlung.get(name) ?? { schritte: [], schreibt: false };
  if (!da.schritte.some((s) => s.nr === ort.nr)) da.schritte.push(ort);
  da.schreibt ||= schreibt;
  sammlung.set(name, da);
}

const liste = (sammlung: Sammlung): Verwendung[] =>
  [...sammlung].map(([name, { schritte, schreibt }]) => ({ name, schritte, schreibt }));

/** Die Vorsilbe der UI-Module — der Rückfall, solange der Katalog nicht geladen ist. */
const MODUL_VORSILBE = 'ui_';

/**
 * Die Übersicht eines Ablaufs (`AblaufArea`) im Entwurf. `katalog`: der Katalog der UI-Module, Name →
 * Titel (`''` ohne Titel); `null`: nicht geladen.
 */
export function verwendetAus(ablauf: unknown, katalog: ReadonlyMap<string, string> | null = null): Verwendet {
  const schritte = istObjekt(ablauf) && Array.isArray(ablauf['schritte']) ? ablauf['schritte'] : [];
  const istModul = (name: string): boolean => (katalog ? katalog.has(name) : name.startsWith(MODUL_VORSILBE));
  const werkzeuge: Sammlung = new Map();
  const module: Sammlung = new Map();
  const flows: Sammlung = new Map();
  const seiten: SchrittOrt[] = [];
  const hosts = new Set<string>();

  schritte.forEach((schritt: unknown, nr) => {
    const eintrag = istObjekt(schritt) ? schritt : {};
    const ort: SchrittOrt = { nr, id: text(eintrag['id']) };
    const anhang = schrittAnhang(schritt);
    if (eintrag['typ'] === 'seite') {
      seiten.push(ort);
      const host = anhang ? adressRechner(anhang.voll) : '';
      if (host) hosts.add(host);
      return;
    }
    if (!anhang) return;
    if (anhang.art === 'werkzeug') merke(werkzeuge, anhang.voll, ort);
    else if (anhang.art === 'ki') for (const name of anhang.werkzeuge ?? []) merke(istModul(name) ? module : werkzeuge, name, ort);
    else if (anhang.art === 'modul') merke(module, anhang.voll, ort);
    else if (anhang.art === 'flow') merke(flows, anhang.voll, ort, anhang.schreibt === true);
  });

  return {
    werkzeuge: liste(werkzeuge),
    module: liste(module).map((m) => (katalog?.get(m.name) ? { ...m, titel: katalog.get(m.name) } : m)),
    flows: liste(flows),
    seiten: seiten.length ? { schritte: seiten, hosts: [...hosts] } : null,
  };
}

/** Der Ablauf setzt nichts davon ein — die Übersicht zeigt dann nichts. */
export function verwendetLeer(v: Verwendet): boolean {
  return !v.werkzeuge.length && !v.module.length && !v.flows.length && !v.seiten;
}
