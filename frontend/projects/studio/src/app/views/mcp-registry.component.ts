/**
 * The MCP server registry (9-4e) — which tool servers the bot may call.
 *
 * Uses `/config/mcp-servers` rather than the generic area endpoints, and that
 * is the whole reason this is a panel and not a schema form: the GET enriches
 * every server with the tool descriptions its live handshake reported, and the
 * PUT runs the SSRF check on each URL. A schema form would show neither.
 *
 * The PUT replaces the registry, so there is one save for the whole list —
 * per-row saves would be N requests that can half-fail.
 *
 * 2026-12-04: ein weiterer Server wird über „Server hinzufügen“ angelegt — Adresse zuerst,
 * „Verbinden“, dann Name/Beschreibung vorbefüllt und die Werkzeuge per Häkchen gewählt.
 */
import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal }
  from '@angular/core';
import { RouterLink } from '@angular/router';

import { describeApiError } from '../core/async-data';
import { injectFocus } from '../core/inject-focus';
import {
  type DiscoveredTool, type McpServer, McpRegistryStore, PRIMAER_ID,
} from '../core/mcp-registry-store';
import { StudioApi } from '../core/studio-api.service';
import { StudioLanguageService } from '../i18n/studio-language.service';
import type { CuratedPanelSection } from './curated-views';
import { McpHauptserverComponent } from './mcp-hauptserver.component';
import { SaveConflictComponent } from './save-conflict.component';

/**
 * Was die Registry von einem Server erwartet, gegen das, was er wirklich führt.
 *
 * `missing` ist die gefährliche Richtung: diese Werkzeuge werden dem Modell
 * angeboten, der Server kennt sie nicht, und jeder Aufruf endet in
 * `MCP error: …` — ein verbrannter Zug. `extra` ist bloss ein Hinweis.
 */
export function compareToolsets(
  expected: readonly string[], actual: readonly string[],
): { missing: string[]; extra: string[] } {
  const offered = new Set(actual);
  const registered = new Set(expected);
  return {
    missing: expected.filter((name) => !offered.has(name)),
    extra: actual.filter((name) => !registered.has(name)),
  };
}

/** Eine Adresse vergleichbar machen: ohne Leerraum am Rand und nachgestellten Schrägstrich. */
function cutAddress(url: string): string {
  return url.trim().replace(/\/+$/, '');
}

/**
 * Zwei Adressen für den Vergleich vergleichbar machen. Ohne das Abschneiden des
 * nachgestellten Schrägstrichs griffe der Abgleich daneben und täte still
 * nichts — statt zu sagen, dass er nichts tut.
 */
function sameAddress(a: string, b: string): boolean {
  return cutAddress(a) !== '' && cutAddress(a) === cutAddress(b);
}

/** Plan 2026-12-09, S12: der Hauptserver — seine Adresse ist pflegbar, Kennung und Eintrag
 *  bleiben fest, er übernimmt keine fremden Werkzeuge (`url_env_var` trägt nur er). */
export function istPrimaer(server: McpServer): boolean {
  return server.id === PRIMAER_ID && !!server.url_env_var;
}

/** Der Server-Teil des Modellnamens `kennung__werkzeug` — wie `domain/fremdwerkzeug.modellpraefix`.
 *  Zwei Kennungen mit demselben teilten sich den Namensraum (Review 4, MINOR-7). */
export function modellPraefix(id: string): string {
  // Review 5, NIT-1: wie Python — je Codepunkt (u-Flag, Array.from), nicht je UTF-16-Einheit.
  return Array.from(id.replace(/[^A-Za-z0-9_-]/gu, '_')).slice(0, 30).join('');
}

/**
 * Eine Kennung aus dem Servernamen (oder dem Host der Adresse) ableiten: klein, nur
 * `a-z0-9-`, höchstens 30 Zeichen (so viel nimmt der Modell-Namensraum `kennung__werkzeug`).
 * Ist sie schon vergeben, hängt eine Zahl an.
 */
export function kennungAus(name: string, url: string, vergeben: readonly string[]): string {
  const host = ((): string => {
    try { return new URL(url).hostname.split('.')[0] ?? ''; } catch { return ''; }
  })();
  const basis = (name.trim() || host)
    .toLowerCase()
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss')
    .normalize('NFKD').replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 30)
    .replace(/-+$/, '') || 'server';
  const belegt = new Set(vergeben.map(modellPraefix));
  if (!belegt.has(basis)) return basis;
  for (let n = 2; ; n++) {
    const kandidat = `${basis.slice(0, 30 - String(n).length - 1)}-${n}`;
    if (!belegt.has(kandidat)) return kandidat;
  }
}

/** Der Stand des Verbindens je Zeile — nur in dieser Sitzung, Laden/Speichern setzt zurück. */
interface Verbindung {
  readonly busy: boolean;
  readonly error: string;
  /** Die Adresse, gegen die zuletzt erfolgreich verbunden wurde ('' = noch nie). */
  readonly url: string;
  /** Was der Server dabei meldete — null, solange nicht verbunden. */
  readonly tools: readonly DiscoveredTool[] | null;
  /** Die gespeicherten Werkzeuge — für „neu“ und „weggefallen“ (Review 4, NIT-6). */
  readonly vorher: readonly string[] | null;
  /** Die gespeichert angebotenen — für „neu angeboten“ (Review 4, MINOR-4). */
  readonly vorherAngeboten: readonly string[] | null;
  /** Review 4, MAJOR-1: die Adresse, zu der `tools`, `tool_schemas`, `werkzeuge_aus` und
   *  `werkzeugauswahl` der Zeile in dieser Sitzung gehören (verbunden oder „ohne Werkzeuge“);
   *  undefined = der gespeicherte Stand. */
  readonly katalog?: string;
}

const LEER: Verbindung = {
  busy: false, error: '', url: '', tools: null, vorher: null, vorherAngeboten: null,
};

interface DiscoverAntwort {
  readonly server?: { readonly name?: string; readonly description?: string };
  readonly tools?: DiscoveredTool[];
}

@Component({
  selector: 'studio-mcp-registry',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, SaveConflictComponent, McpHauptserverComponent],
  templateUrl: './mcp-registry.component.html',
  styleUrl: './mcp-registry.component.scss',
})
export class McpRegistryComponent {
  private readonly api = inject(StudioApi);
  private readonly lang = inject(StudioLanguageService);
  protected readonly t = this.lang.t;

  readonly section = input.required<CuratedPanelSection>();
  readonly open = input(false);

  /** Paket 15: dieselbe Logik wie die Seite „Werkzeuge“ (`McpRegistryStore`), aber eine eigene
   *  Instanz — beide schreiben dieselbe Server-Liste, je mit eigener Version und eigenem 409. */
  readonly reg = new McpRegistryStore(this.api, this.t);
  readonly servers = this.reg.servers;
  readonly loading = this.reg.loading;
  readonly loadError = this.reg.loadError;
  readonly saving = this.reg.saving;
  readonly saveError = this.reg.saveError;
  readonly status = this.reg.status;
  readonly conflict = this.reg.conflict;
  readonly dirty = this.reg.dirty;
  readonly incomplete = this.reg.incomplete;

  /** Je Zeile (Index) der Stand des Verbindens. Solange eine Zeile verbindet, verschiebt nichts
   *  die Zeilen (`beschaeftigt` sperrt Entfernen, Verwerfen, Laden, Hinzufügen, Speichern). */
  readonly verbindungen = signal<ReadonlyMap<number, Verbindung>>(new Map());
  /** Je Zeile ihr Platz im gespeicherten Stand — null für eine neu angelegte (Review m3). */
  private readonly herkunft = signal<readonly (number | null)[]>([]);
  /** Ein Satz für die dauerhafte Live-Region (Paket 4b, B2) — das Ergebnis des Verbindens. */
  readonly ansage = signal('');

  /** Review M4: verbindet gerade eine Zeile? Dann bleibt die Liste, wie sie ist. */
  readonly beschaeftigt = computed(() => [...this.verbindungen().values()].some((v) => v.busy));

  verbindung(index: number): Verbindung {
    return this.verbindungen().get(index) ?? LEER;
  }

  private setVerbindung(index: number, patch: Partial<Verbindung>): void {
    this.verbindungen.update((alt) => {
      const neu = new Map(alt);
      neu.set(index, { ...(alt.get(index) ?? LEER), ...patch });
      return neu;
    });
  }

  private herkunftZuruecksetzen(): void {
    this.herkunft.set(this.servers().map((_, i) => i));
  }

  /** Der gespeicherte Stand dieser Zeile — undefined bei einer neu angelegten (Review m3). */
  private gespeicherterStand(index: number): McpServer | undefined {
    const platz = this.herkunft()[index];
    return platz === null || platz === undefined ? undefined : this.reg.gespeichert()[platz];
  }

  /**
   * Review 4, MAJOR-1: die Adresse, zu der Werkzeuge, Schemas, Abwahl und `werkzeugauswahl` der
   * Zeile gehören — nach dem Laden die gespeicherte, nach dem Verbinden (oder „Ohne Werkzeuge“)
   * diese; null bei einer neuen Zeile, die noch nie verbunden war.
   */
  katalogAdresse(index: number): string | null {
    const v = this.verbindung(index);
    if (v.katalog !== undefined) return v.katalog;
    return this.gespeicherterStand(index)?.url ?? null;
  }

  readonly istPrimaer = istPrimaer;

  /** 10.12.: der Hauptserver wird ausgetauscht, nicht entfernt — der Knopf am gesperrten
   *  „Entfernen“ führt ins Adressfeld derselben Zeile. */
  zurAdresse(si: number): void {
    const feld = document.getElementById(`mr-url-${si}`) as HTMLInputElement | null;
    feld?.focus();
    feld?.select();
  }

  /** Gespeichert wird nur, wenn der Katalog zur Adresse im Feld gehört (Review 4, MAJOR-1). */
  mussVerbinden(index: number): boolean {
    const server = this.servers()[index];
    if (!server || istPrimaer(server)) return false;
    const katalog = this.katalogAdresse(index);
    // Review 5, MINOR-2: gespeichert ohne Adresse und noch immer ohne — das gehört zusammen.
    if (katalog !== null && cutAddress(katalog) === '' && cutAddress(server.url) === '') {
      return false;
    }
    return katalog === null || !sameAddress(katalog, server.url);
  }

  /** Review 5, NIT-3: ein weiterer Eintrag mit der Adresse des WLO-Servers — die Laufzeit
   *  bietet seine Werkzeuge nie an (sonst bekäme er den Zugangsblock der Person). */
  wloAdresse(server: McpServer): boolean {
    if (istPrimaer(server)) return false;
    const wlo = this.servers().find((s) => istPrimaer(s));
    // Review 10.12. (7): gilt die Vorgabe, ist das Feld leer — dann zählt ihre (bereinigte) Adresse
    return !!wlo && sameAddress(wlo.url || wlo.url_vorgabe || '', server.url);
  }

  /** Was der Server beim Verbinden meldete — nur, solange die Adresse im Feld dieselbe ist. */
  gefunden(index: number): readonly DiscoveredTool[] | null {
    const v = this.verbindung(index);
    const server = this.servers()[index];
    return v.tools !== null && !!server && sameAddress(v.url, server.url) ? v.tools : null;
  }

  /** Review 4, MINOR-7: zwei Kennungen mit demselben Modellpräfix — wie der PUT (422). */
  readonly kennungKollision = computed((): readonly [string, string] | null => {
    const gesehen = new Map<string, string>();
    for (const s of this.servers()) {
      if (istPrimaer(s) || s.id === 'wlo-mcp' || !s.id) continue;
      const frueher = gesehen.get(modellPraefix(s.id));
      // Review 5, MINOR-1: auch zweimal dieselbe Kennung (wie der PUT, 422).
      if (frueher !== undefined) return [frueher, s.id];
      gesehen.set(modellPraefix(s.id), s.id);
    }
    return null;
  });

  /** Review 4, MINOR-5: „Nicht speicherbar“ nicht für die neue Zeile, die erst verbinden muss —
   *  die Kennung kommt mit dem Verbinden. */
  readonly unvollstaendigAnzeigen = computed(() => this.servers().some((s, i) =>
    !s.id.trim() && !(i === this.neueZeile() && this.mussVerbinden(i))));

  /** Fehlt einer ANDEREN Zeile die Kennung? Dann speichert „Ohne Werkzeuge“ nicht. */
  andereUnvollstaendig(index: number): boolean {
    return this.servers().some((s, i) => i !== index && !s.id.trim());
  }

  readonly verbindenOffen = computed(() => {
    this.verbindungen();
    this.herkunft();
    return this.servers().some((_, i) => this.mussVerbinden(i));
  });

  /** „Verbinden“ bei neuer Zeile, geänderter Adresse oder ohne Werkzeuge; sonst „neu laden“. */
  verbindenText(index: number, server: McpServer): string {
    if (this.verbindung(index).busy) return this.t('mcp.connect.busy');
    return this.t(this.verbindenNeu(index, server) ? 'mcp.connect.go' : 'mcp.connect.reload');
  }

  /** Review m4: der zugängliche Name nennt den Server — der sichtbare Text steht vorn. */
  verbindenLabel(index: number, server: McpServer): string | null {
    if (this.verbindung(index).busy) return null;
    const key = this.verbindenNeu(index, server) ? 'mcp.connect.goFor' : 'mcp.connect.reloadFor';
    return this.t(key, { server: this.serverLabel(server) });
  }

  serverLabel(server: McpServer): string {
    return server.name.trim() || server.url.trim() || this.t('mcp.neu');
  }

  private verbindenNeu(index: number, server: McpServer): boolean {
    return index === this.neueZeile() || this.mussVerbinden(index)
      || this.namenVon(server).length === 0;
  }

  /** Die Werkzeugnamen eines weiteren Servers: übernommene Schemas, sonst die Liste. */
  private namenVon(server: McpServer): string[] {
    const schemas = (server.tool_schemas ?? []).map((t) => t.name);
    return schemas.length > 0 ? schemas : [...(server.tools ?? [])];
  }

  /** Was der Chatbot wirklich anbietet — wie `domain/fremdwerkzeug`: nur übernommene, nicht
   *  abgewählte; bei einem Alt-Eintrag nur die lesenden (Review M1). */
  private angebotenNamen(server: McpServer): string[] {
    if (this.wloAdresse(server)) return [];
    const aus = new Set(server.werkzeuge_aus ?? []);
    const verworfen = server.werkzeuge_verworfen ?? {};
    return (server.tool_schemas ?? []).filter((t) => !aus.has(t.name) && !(t.name in verworfen)
      && (server.werkzeugauswahl === true || t.read_only === true)).map((t) => t.name);
  }

  /** Review 5, MINOR-3: warum die Laufzeit ein gespeichertes Werkzeug verwirft ('' = nicht). */
  verworfenGespeichert(server: McpServer, name: string): string {
    const grund = (server.werkzeuge_verworfen ?? {})[name];
    return grund ? this.grundText(grund) : '';
  }

  private angebotenZahl(server: McpServer): number {
    return this.angebotenNamen(server).length;
  }

  /** Zustand eines weiteren Servers statt „beim Laden nicht erreichbar“. */
  zustand(index: number, server: McpServer): string {
    const v = this.verbindung(index);
    if (v.busy) return this.t('mcp.connect.busy');
    if (v.error) return this.t('mcp.zustand.fehler', { grund: v.error });
    // Review 5, MINOR-3: verworfene zählen nicht.
    const verworfen = server.werkzeuge_verworfen ?? {};
    const namen = this.namenVon(server).filter((n) => !(n in verworfen));
    if (namen.length === 0) {
      return this.t(this.gefunden(index) !== null ? 'mcp.zustand.leer' : 'mcp.zustand.nichtVerbunden');
    }
    return this.lang.plural('mcp.zustand.werkzeuge', namen.length,
      { an: this.angebotenZahl(server) });
  }

  /** Review M1: übernommen mit dem alten Studio — dort zählen nur die lesenden. */
  altstand(index: number, server: McpServer): boolean {
    return !istPrimaer(server) && server.werkzeugauswahl !== true
      && (server.tool_schemas ?? []).length > 0 && this.gefunden(index) === null;
  }

  /** Beim Neuladen: Werkzeuge, die gespeichert nicht eingetragen waren (Review 4, NIT-6). */
  istNeu(index: number, name: string): boolean {
    const vorher = this.verbindung(index).vorher;
    return !!vorher && vorher.length > 0 && !vorher.includes(name);
  }

  /** Review 4, MINOR-4: eingetragen, aber bisher nicht angeboten (etwa ein nicht lesendes eines
   *  Alt-Eintrags) und jetzt angehakt — die Wahl ändert sich still, also sagen. */
  neuAngeboten(index: number, name: string): boolean {
    const v = this.verbindung(index);
    const server = this.servers()[index];
    return !!v.vorher && !!v.vorherAngeboten && !!server && v.vorher.includes(name)
      && !v.vorherAngeboten.includes(name) && this.isOffered(server, name);
  }

  /** Beim Neuladen: gespeichert eingetragen, aber vom Server nicht mehr angeboten. */
  weggefallen(index: number): string[] {
    const v = this.verbindung(index);
    const tools = this.gefunden(index);
    if (!v.vorher || !tools) return [];
    return compareToolsets(v.vorher, tools.map((t) => t.name)).missing;
  }

  /** Meldet der Server Werkzeuge, aber keines als lesend? Dann ein deutlicher Hinweis. */
  keinesLesend(index: number): boolean {
    const tools = (this.gefunden(index) ?? []).filter((t) => !t.verworfen);
    return tools.length > 0 && !tools.some((t) => t.read_only === true);
  }

  /** Review m2 / Review 4, MINOR-1: warum die Laufzeit ein gemeldetes Werkzeug verwürfe. */
  verworfenGrund(tool: DiscoveredTool): string {
    return this.grundText(tool.verworfen ?? '');
  }

  private grundText(grund: string): string {
    switch (grund) {
      case 'namenskollision': return this.t('mcp.verworfen.namenskollision');
      case 'name_ungueltig': return this.t('mcp.verworfen.nameUngueltig');
      case 'schema_ungueltig': return this.t('mcp.verworfen.schemaUngueltig');
      case 'zu_viele_werkzeuge': return this.t('mcp.verworfen.zuViele');
      default: return this.t('mcp.verworfen.schemaZuGross');
    }
  }

  /** Der Server führt das Werkzeug derzeit nicht — eingeschaltet scheiterte jeder Aufruf. */
  fehltAmServer(server: McpServer, name: string): boolean {
    return (server.werkzeuge_fehlen_am_server ?? []).includes(name);
  }

  /** Übernommen, aber vom Server nicht als lesend gekennzeichnet — nur ein Merkmal. */
  isWriting(server: McpServer, name: string): boolean {
    return (server.tool_schemas ?? []).some((t) => t.name === name && t.read_only !== true);
  }

  private loaded = false;

  constructor() {
    effect(() => {
      if (this.open()) this.ensureLoaded();
    });
  }

  onToggle(event: Event): void {
    if ((event.target as HTMLDetailsElement).open) this.ensureLoaded();
  }

  private ensureLoaded(): void {
    if (this.loaded) return;
    this.loaded = true;
    void this.load();
  }

  async load(): Promise<void> {
    if (this.beschaeftigt()) return;
    this.verbindungen.set(new Map());
    this.neueZeile.set(null);
    await this.reg.load();
    this.herkunftZuruecksetzen();
  }

  toolsOf(server: McpServer): { name: string; description: string }[] {
    return (server.tools ?? []).map((name) => ({
      name,
      description: server.tool_descriptions?.[name] ?? '',
    }));
  }

  /** Paket 15: der Kopf einer zugeklappten Server-Zeile — „3 Werkzeuge, 1 aus“. */
  werkzeugZahl(server: McpServer): string {
    // S12: der Hauptserver kann wechseln — was er live meldet, nicht die hinterlegte Liste
    const live = istPrimaer(server) ? server.tool_descriptions : undefined;
    const n = live ? Object.keys(live).length : (server.tools ?? []).length;
    return this.lang.plural('mcp.werkzeugZahl', n, { aus: (server.werkzeuge_aus ?? []).length });
  }

  isOffered(server: McpServer, name: string): boolean {
    return this.reg.isOffered(server, name);
  }

  hasSwitch(server: McpServer, name: string): boolean {
    return this.reg.hasSwitch(server, name);
  }

  edit(index: number, patch: Partial<McpServer>): void {
    this.reg.edit(index, patch);
  }

  /** Die Adresse eines weiteren Servers ändern — weicht sie vom gespeicherten Stand ab, wird
   *  erst nach neuem Verbinden gespeichert. */
  setUrl(index: number, url: string): void {
    this.reg.edit(index, { url });
    this.setVerbindung(index, { error: '' });
    // Review 4, MAJOR-1: der Katalog der Zeile gehört zu `katalogAdresse`. Steht wieder die
    // gespeicherte Adresse da, der Katalog stammt aber von einer anderen, gilt wieder der
    // gespeicherte Werkzeugstand — gleich, über wie viele Zwischenschritte getippt wurde.
    // Sonst bleibt der Katalog, und `mussVerbinden` sperrt das Speichern.
    const v = this.verbindung(index);
    const gespeichert = this.gespeicherterStand(index);
    if (v.katalog !== undefined && gespeichert && sameAddress(gespeichert.url ?? '', url)
        && !sameAddress(v.katalog, url)) {
      this.reg.edit(index, {
        tools: gespeichert.tools, tool_schemas: gespeichert.tool_schemas,
        werkzeuge_aus: gespeichert.werkzeuge_aus, werkzeugauswahl: gespeichert.werkzeugauswahl,
        werkzeuge_verworfen: gespeichert.werkzeuge_verworfen,
      });
      this.setVerbindung(index, {
        katalog: undefined, tools: null, vorher: null, vorherAngeboten: null, url: '' });
    }
  }

  /** Review 3, MINOR-1: muss eine ANDERE Zeile erst verbinden? Dann speichert auch „Ohne
   *  Werkzeuge“ nicht — es speichert die ganze Liste. */
  andereMussVerbinden(index: number): boolean {
    return this.servers().some((_, i) => i !== index && this.mussVerbinden(i));
  }

  /** Ein Werkzeug an- oder abwählen (schreibt `werkzeuge_aus`, wie die Seite „Werkzeuge“). */
  setAngeboten(index: number, name: string, an: boolean): void {
    this.reg.setOffered(index, name, an);
  }

  alleAngeboten(index: number, an: boolean): void {
    const server = this.servers()[index];
    if (!server) return;
    this.edit(index, { werkzeuge_aus: an ? [] : [...this.namenVon(server)].sort() });
  }

  /** Die eben angelegte Zeile — sie steht offen, bis gespeichert, geladen oder entfernt. */
  readonly neueZeile = signal<number | null>(null);
  /** Review A-5: „Abbrechen“ verschwindet mit seiner Zeile, „Verwerfen“ sperrt sich selbst —
   *  ohne neues Ziel fiele der Fokus auf `<body>` (WCAG 2.4.3). */
  private readonly focus = injectFocus();

  add(): void {
    if (this.neueZeile() !== null || this.beschaeftigt()) return;
    this.reg.add();
    this.herkunft.update((h) => [...h, null]);
    const index = this.servers().length - 1;
    this.neueZeile.set(index);
    // Adresse zuerst: der Fokus steht gleich im Adressfeld der neuen Zeile.
    this.focus(`#mr-url-${index}`);
  }

  remove(index: number): void {
    if (this.beschaeftigt()) return;
    this.reg.remove(index);
    this.herkunft.update((h) => h.filter((_, i) => i !== index));
    // Review 2, NIT-4: eine neue Zeile hinter der entfernten rückt mit auf, statt zu vergessen,
    // dass sie neu ist (sonst klappte sie zu und verlöre „Abbrechen“).
    const neu = this.neueZeile();
    const bleibt = neu === null || neu === index ? null : neu > index ? neu - 1 : neu;
    this.neueZeile.set(bleibt);
    // Die Zustände der folgenden Zeilen rücken mit ihren Zeilen auf.
    this.verbindungen.update((alt) => {
      const neu = new Map<number, Verbindung>();
      for (const [i, v] of alt) {
        if (i < index) neu.set(i, v);
        else if (i > index) neu.set(i - 1, v);
      }
      return neu;
    });
    // Review 3, NIT-1: steht eine neue Zeile offen, ist „Server hinzufügen“ gesperrt — dann ihr
    // Adressfeld; die Kette nimmt das erste bedienbare Ziel.
    this.focus('.mr-add', ...(bleibt === null ? [] : [`#mr-url-${bleibt}`]));
  }

  /** Rundgang 3: alle ungespeicherten Änderungen zurück — auch ein angelegter Server. */
  verwerfen(): void {
    if (this.beschaeftigt()) return;
    this.ansage.set('');
    if (this.conflict()) {
      // Nach einem Konflikt ist der gemerkte Stand veraltet — neu vom Server (wie der Store).
      this.reg.conflict.set(null);
      void this.load();
    } else {
      this.reg.discard();
      this.neueZeile.set(null);
      this.verbindungen.set(new Map());
      this.herkunftZuruecksetzen();
    }
    this.focus('.mr-add');
  }

  async save(force = false): Promise<void> {
    // Review 3, MINOR-1: nicht still abbrechen — sagen, warum nicht gespeichert wurde.
    if (this.beschaeftigt()) {
      this.status.set(this.t('mcp.connect.busy'));
      return;
    }
    if (this.verbindenOffen()) {
      this.status.set(this.t('mcp.connect.verbindenNoetig'));
      return;
    }
    const kollision = this.kennungKollision();
    if (kollision) {
      this.status.set(this.t('mcp.kennungKollision', { a: kollision[0], b: kollision[1] }));
      return;
    }
    await this.reg.save(force);
    if (!this.reg.saveError() && !this.reg.conflict()) {
      this.neueZeile.set(null);
      this.verbindungen.set(new Map());
      this.herkunftZuruecksetzen();
    }
  }

  /** Ausdrücklich ohne Werkzeuge eintragen (der Server ist etwa gerade nicht erreichbar). */
  async ohneWerkzeuge(index: number): Promise<void> {
    const server = this.servers()[index];
    if (!server?.url.trim() || istPrimaer(server) || this.beschaeftigt() || this.saving()
        || this.andereMussVerbinden(index) || this.andereUnvollstaendig(index)) return;
    // Review 2, MAJOR-1: ohne Werkzeuge heißt ohne — auch wenn vorher (an einer anderen Adresse)
    // verbunden wurde, gehen dessen Werkzeuge nicht mit.
    const patch: Partial<McpServer> = {
      tools: [], tool_schemas: [], werkzeuge_aus: [], werkzeugauswahl: true,
      werkzeuge_verworfen: {} };
    // Review 4, MINOR-5: ohne Verbinden kommt keine Kennung vom Server — aus Name oder Host.
    if (!server.id.trim()) {
      const andere = this.servers().filter((_, i) => i !== index).map((s) => s.id);
      patch.id = kennungAus(server.name, server.url.trim(), andere);
    }
    this.edit(index, patch);
    this.setVerbindung(index, { ...LEER, katalog: server.url });
    await this.save();
  }

  /**
   * Den Server unter der Adresse der Zeile befragen: Name und Beschreibung vorbefüllen (nur leere
   * Felder), die Kennung ableiten, alle Werkzeuge übernehmen und vorauswählen (Nutzer-Entscheid
   * 2026-12-04: auch nicht als lesend gekennzeichnete; `werkzeugauswahl` am Eintrag). Beim
   * Neuladen behalten bekannte Werkzeuge ihre Wahl, neue kommen angehakt dazu. Was die Laufzeit
   * verwürfe (`verworfen`), wird gezeigt, aber nicht übernommen. Nie beim WLO-Server.
   */
  async verbinden(index: number): Promise<void> {
    const server = this.servers()[index];
    const url = server?.url.trim() ?? '';
    // Review 4, MINOR-6: nicht während des Speicherns — das Ergebnis träfe einen Stand, den
    // das Speichern gleich als gespeichert festschreibt.
    if (!server || istPrimaer(server) || !url || this.verbindung(index).busy
        || this.saving()) return;
    this.setVerbindung(index, { busy: true, error: '' });
    this.ansage.set('');
    try {
      // MCP-Review 2026-12-11 (Befund 5): die Adresse im Rumpf — in der Abfrage stünde sie in
      // Zugriffslogs.
      const antwort = await this.api.post<DiscoverAntwort>(
        '/config/mcp-servers/discover', { url },
      );
      // Review M3: nach dem Warten den Eintrag neu lesen — wurde inzwischen die Adresse
      // geändert, gehört das Ergebnis zu einer anderen Adresse und wird verworfen.
      const aktuell = this.servers()[index];
      if (!aktuell || !sameAddress(aktuell.url, url)) {
        this.setVerbindung(index, { busy: false });
        return;
      }
      const tools = antwort.tools ?? [];
      const nutzbar = tools.filter((t) => !t.verworfen);
      const namen = nutzbar.map((t) => t.name);
      const neu = index === this.neueZeile();
      // Review 4, NIT-6/MINOR-4: verglichen wird mit dem gespeicherten Stand, nicht mit dem
      // vorigen Neuladen dieser Sitzung.
      const alt = this.gespeicherterStand(index);
      const vorher = alt ? this.namenVon(alt) : null;
      const vorherAngeboten = alt ? this.angebotenNamen(alt) : null;
      const patch: Partial<McpServer> = {
        tools: namen,
        tool_schemas: nutzbar.map((t) => ({
          name: t.name, description: t.description,
          input_schema: t.input_schema ?? {}, read_only: t.read_only === true,
        })),
        werkzeuge_aus: (aktuell.werkzeuge_aus ?? []).filter((n) => namen.includes(n)),
        werkzeugauswahl: true,
        // Der gespeicherte Befund gilt für den alten Katalog; der neue ist schon gefiltert.
        werkzeuge_verworfen: {},
      };
      const name = aktuell.name.trim() || (antwort.server?.name ?? '').trim();
      if (!aktuell.name.trim() && name) patch.name = name;
      if (!aktuell.description.trim() && antwort.server?.description) {
        patch.description = antwort.server.description;
      }
      if (!aktuell.id.trim()) {
        const andere = this.servers().filter((_, i) => i !== index).map((s) => s.id);
        patch.id = kennungAus(name, url, andere);
      }
      if (neu) patch.enabled = true;
      this.edit(index, patch);
      this.setVerbindung(index, {
        busy: false, error: '', url, tools, vorher, vorherAngeboten, katalog: url });
      const zustand = this.zustand(index, this.servers()[index]);
      this.ansage.set(this.t('mcp.ansage.verbunden', { zustand }));
      this.focus(`#mr-werkzeuge-${index}`);
    } catch (err) {
      const grund = describeApiError(err, this.t);
      this.setVerbindung(index, { busy: false, error: grund });
      this.ansage.set(grund);
      this.focus(`#mr-url-${index}`);
    }
  }
}
