// @vitest-environment jsdom
import { provideHttpClient, withXhr } from "@angular/common/http";
import {
  HttpTestingController,
  provideHttpClientTesting,
} from "@angular/common/http/testing";
import { provideZonelessChangeDetection } from "@angular/core";
import { provideRouter } from "@angular/router";
import { ComponentFixture, TestBed } from "@angular/core/testing";
import { describe, expect, it } from "vitest";

import {
  STUDIO_LOCALE_STORAGE_KEY,
  StudioLanguageService,
} from "../i18n/studio-language.service";
import {
  compareToolsets,
  kennungAus,
  McpRegistryComponent,
  modellPraefix,
} from "./mcp-registry.component";

const tick = (): Promise<unknown> =>
  new Promise((resolve) => setTimeout(resolve, 0));

const SERVERS = [
  {
    id: "wlo-mcp",
    name: "WLO",
    url: "http://intern:8080/mcp",
    description: "Primär",
    enabled: true,
    tools: ["search_wlo_all"],
    tool_descriptions: { search_wlo_all: "Sucht alles" },
    url_source: "env",
    url_env_var: "MCP_SERVER_URL",
    url_vorgabe: "http://intern:8080/mcp",
    url_readonly: false,
  },
  {
    id: "extra",
    name: "Extra",
    url: "https://extra.example/mcp",
    description: "",
    enabled: false,
    tools: [],
  },
];

/** `GET /agent-center/mcp-status` — der Eintrag des Hauptservers zeigt, welche Art erkannt ist. */
const STATUS = {
  url: "http://intern:8080/mcp", software: "edu-sharing-mcp", line: "core", contract: "auto",
  known: true, tool_count: 45, fetched_at: null, catalog_missing: [], detected_line: "core",
};

/** Offene Abrufe des Stands beantworten (nach dem Laden und nach jedem Speichern). */
async function flushStatus(
  fixture: ComponentFixture<McpRegistryComponent>, http: HttpTestingController,
  status: object = STATUS,
): Promise<void> {
  await fixture.whenStable();
  for (const r of http.match("/studio/api/agent-center/mcp-status")) r.flush(status);
  await tick();
  await fixture.whenStable();
}

interface Harness {
  fixture: ComponentFixture<McpRegistryComponent>;
  el: HTMLElement;
  http: HttpTestingController;
}

async function mount(
  servers: unknown[] = SERVERS,
  /** Paket 4, D5: die Version im Kopf `X-Config-Version`. */
  version?: number,
): Promise<Harness> {
  TestBed.resetTestingModule();
  // Siehe rag-ingest.component.spec.ts — jsdom meldet `en-US`.
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, "de");
  TestBed.configureTestingModule({
    providers: [
      provideZonelessChangeDetection(),
      provideHttpClient(withXhr()),
      provideHttpClientTesting(),
      provideRouter([]), // Paket 15: Verweis auf die Seite „Werkzeuge“
    ],
  });
  const fixture = TestBed.createComponent(McpRegistryComponent);
  fixture.componentRef.setInput("section", {
    panel: "mcp-registry",
    labelKey: "curated.wissen.mcp.label",
    hintKey: "curated.wissen.mcp.hint",
  });
  fixture.componentRef.setInput("open", true);
  const http = TestBed.inject(HttpTestingController);
  await fixture.whenStable();
  http.expectOne("/studio/api/config/mcp-servers").flush(
    servers,
    version === undefined ? undefined : { headers: { "X-Config-Version": String(version) } },
  );
  await tick();
  await flushStatus(fixture, http);
  return { fixture, el: fixture.nativeElement as HTMLElement, http };
}

describe("McpRegistryComponent", () => {
  it("lists every registered server", async () => {
    // Über die Feldwerte und nicht über `textContent`: die Namen stehen in
    // `<input [value]>`, wo sie kein Textknoten sind. Bis C1-d3c ging der Test
    // dennoch durch — das `sr`-Bruchstück am Entfernen-Knopf trug den Namen
    // zufällig in den Text. Mit dem Knopfnamen in `aria-label` ist dieser
    // Umweg weg, und die Prüfung sieht jetzt hin, wo der Wert wirklich steht.
    const { el } = await mount();
    expect(el.querySelectorAll(".mr-row")).toHaveLength(2);
    expect(
      Array.from(el.querySelectorAll<HTMLInputElement>(".mr-name")).map(
        (i) => i.value,
      ),
    ).toEqual(["WLO", "Extra"]);
  });

  it("shows each tool with the description the live server reported", async () => {
    // `get_node_details` and `get_nodes_details` differ by one letter; the
    // description is the only thing that tells them apart.
    const { el } = await mount();
    const tag = el.querySelector(".mr-tool");
    expect(tag?.textContent).toContain("search_wlo_all");
    expect(tag?.getAttribute("title")).toBe("Sucht alles");
  });

  it("lässt die Adresse des Hauptservers pflegen und nennt die Vorgabe (Plan 2026-12-09, S12)", async () => {
    const { el, fixture } = await mount();
    const url = el.querySelectorAll<HTMLInputElement>(".mr-url")[0];
    expect(url.disabled).toBe(false);
    const hilfe = el.querySelectorAll(".mr-row")[0].querySelector(".mr-help");
    expect(hilfe?.textContent).toContain("MCP_SERVER_URL");
    expect(hilfe?.textContent).toContain("http://intern:8080/mcp");
    // Kennung und Entfernen bleiben gesperrt, „Verbinden“ (Übernahme fremder Werkzeuge) fehlt
    expect(el.querySelectorAll<HTMLInputElement>(".mr-id")[0].disabled).toBe(true);
    expect(el.querySelectorAll<HTMLButtonElement>(".mr-del")[0].disabled).toBe(true);
    expect(el.querySelectorAll(".mr-row")[0].querySelector(".mr-connect")).toBeNull();

    url.value = "https://mcp.example.org/mcp";
    url.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    expect(fixture.componentInstance.servers()[0].url).toBe("https://mcp.example.org/mcp");
    expect(fixture.componentInstance.dirty()).toBe(true);
  });

  it("stellt die Server-Linie des Hauptservers ein und erklärt seine Rechte", async () => {
    const { el, fixture } = await mount();
    const zeile = el.querySelectorAll(".mr-row")[0];
    expect(zeile.textContent).toContain("Anmeldung");
    const linie = zeile.querySelector<HTMLSelectElement>(".mh-vertrag")!;
    linie.value = "core";
    linie.dispatchEvent(new Event("change"));
    await fixture.whenStable();
    expect(fixture.componentInstance.servers()[0].vertrag).toBe("core");
  });

  it("zeigt eine gespeicherte Art vorausgewählt und aufgeklappt (Review 10.12. 2)", async () => {
    const { el } = await mount([{ ...SERVERS[0], vertrag: "core", vertrag_vorgabe: "auto" }, SERVERS[1]]);
    const zeile = el.querySelectorAll(".mr-row")[0];
    const linie = zeile.querySelector<HTMLSelectElement>(".mh-vertrag")!;
    expect(linie.value).toBe("core");
    expect(zeile.querySelector<HTMLDetailsElement>(".mh-erweitert")!.open).toBe(true);
    // „automatisch“ und „Vorgabe“ sind hier dasselbe — eine Option, als empfohlen benannt
    expect(Array.from(linie.options).map((o) => o.value)).toEqual(["", "wlo-1.8", "core"]);
    expect(linie.options[0].textContent).toContain("Automatisch erkennen (empfohlen)");
    expect(linie.options[1].textContent).toContain("älterer Server");
    expect(linie.options[2].textContent).toContain("neuerer Server");
  });

  it("bietet „automatisch“ eigens an, wenn der Betrieb eine Art vorgibt", async () => {
    const { el } = await mount([{ ...SERVERS[0], vertrag_vorgabe: "wlo-1.8" }, SERVERS[1]]);
    const zeile = el.querySelectorAll(".mr-row")[0];
    const linie = zeile.querySelector<HTMLSelectElement>(".mh-vertrag")!;
    expect(Array.from(linie.options).map((o) => o.value)).toEqual(["", "auto", "wlo-1.8", "core"]);
    expect(linie.options[0].textContent).toContain("Vorgabe des Betriebs");
    expect(linie.options[0].textContent).toContain("älterer Server");
    expect(zeile.querySelector<HTMLDetailsElement>(".mh-erweitert")!.open).toBe(false);
  });

  it("sagt ohne Aufklappen, welche Art des Servers erkannt ist", async () => {
    const { el } = await mount();
    const art = el.querySelectorAll(".mr-row")[0].querySelector(".mh-erkannt")!.textContent!;
    expect(art.replace(/\s+/g, " ")).toContain("edu-sharing-mcp (neuerer Server)");
    expect(art).toContain("automatisch erkannt");
  });

  it("sagt, wenn die Art noch nicht erkannt ist", async () => {
    const { el, fixture, http } = await mount();
    fixture.componentInstance.reg.version.set(99);
    await flushStatus(fixture, http, { ...STATUS, known: false, software: "" });
    expect(el.querySelector(".mh-erkannt")!.textContent).toContain("noch nicht erkannt");
  });

  it("warnt sichtbar, wenn die fest eingestellte Art nicht zum Server passt (Auswertung 10.12.)", async () => {
    const { el, fixture, http } = await mount();
    fixture.componentInstance.reg.version.set(98);
    await flushStatus(fixture, http, { ...STATUS, line: "wlo-1.8", contract: "wlo-1.8" });
    const warnung = el.querySelectorAll(".mr-row")[0].querySelector(".mh-widerspruch");
    expect(warnung?.getAttribute("role")).toBe("alert");
    expect(warnung?.textContent).toContain("edu-sharing-mcp");
    expect(warnung?.textContent).toContain("Automatisch erkennen");
  });

  it("warnt nicht bei erkannter oder passender Art", async () => {
    const { el, fixture, http } = await mount();
    expect(el.querySelector(".mh-widerspruch")).toBeNull();
    fixture.componentInstance.reg.version.set(97);
    await flushStatus(fixture, http, { ...STATUS, contract: "core" });
    expect(el.querySelector(".mh-widerspruch")).toBeNull();
  });

  it("markiert den Hauptserver in der Liste und stellt ihn nach oben", async () => {
    const { el } = await mount([SERVERS[1], SERVERS[0]]);
    const koepfe = Array.from(el.querySelectorAll(".mr-summary"));
    expect(koepfe[0].textContent).toContain("WLO");
    expect(koepfe[0].querySelector(".mr-badge")?.textContent).toContain("Hauptserver");
    expect(koepfe[1].querySelector(".mr-badge")).toBeNull();
  });

  it("erklärt am gesperrten Entfernen den Austausch und springt zur Adresse", async () => {
    const { el } = await mount();
    const zeile = el.querySelectorAll<HTMLDetailsElement>(".mr-row")[0];
    zeile.open = true;
    expect(zeile.textContent).toContain("nur austauschen");
    zeile.querySelector<HTMLButtonElement>(".mr-zur-adresse")!.click();
    expect(document.activeElement).toBe(zeile.querySelector(".mr-url"));
  });

  it("verbindet das Adressfeld des Hauptservers mit seiner Regel (WCAG 1.3.1)", async () => {
    const { el } = await mount();
    const url = el.querySelectorAll<HTMLInputElement>(".mr-url")[0];
    const id = url.getAttribute("aria-describedby");
    expect(id).toBeTruthy();
    expect(el.querySelector(`#${id}`)?.textContent).toContain("MCP_SERVER_URL");
  });

  it("zählt beim Hauptserver, was der Server live meldet, nicht die hinterlegte Liste", async () => {
    const { el } = await mount([{ ...SERVERS[0], tools: ["a", "b", "c"],
      tool_descriptions: { a: "A", b: "B" } }, SERVERS[1]]);
    expect(el.querySelectorAll(".mr-sum-meta")[0].textContent).toContain("2 Werkzeuge");
  });

  it("verweist vom Hauptserver auf seine Werkzeuge", async () => {
    const { el } = await mount();
    const link = el.querySelectorAll(".mr-row")[0].querySelector<HTMLAnchorElement>(".mh-werkzeuge");
    expect(link?.getAttribute("href")).toBe("/werkzeuge?server=wlo-mcp");
  });

  it("nennt die Vorgabe auch auf Englisch als Wert im Satz", async () => {
    const { el, fixture } = await mount();
    TestBed.inject(StudioLanguageService).toggle();
    await fixture.whenStable();
    const hilfe = el.querySelectorAll(".mr-row")[0].querySelector(".mr-help");
    expect(hilfe?.textContent).toContain("MCP_SERVER_URL");
    expect(hilfe?.querySelector("code")).toBeNull();
  });

  it("gibt dem Entfernen-Knopf einen zugänglichen Namen mit seinem Server", async () => {
    // Zwei Zeilen, zweimal „Entfernen" — bis C1-d3c stand das Ziel in einem
    // `sr`-Bruchstück, das sich nicht übersetzen liess (C1-d3a).
    const { el } = await mount();
    expect(el.querySelector(".mr-row .sr")).toBeNull();
    expect(
      el
        .querySelectorAll<HTMLButtonElement>(".mr-del")[1]
        .getAttribute("aria-label"),
    ).toBe("Entfernen — Extra");
  });

  it("marks itself unsaved as soon as something is changed", async () => {
    const { el, fixture } = await mount();
    expect(fixture.componentInstance.dirty()).toBe(false);
    const toggle = el.querySelectorAll<HTMLInputElement>(".mr-enabled")[1];
    toggle.checked = true;
    toggle.dispatchEvent(new Event("change"));
    await fixture.whenStable();
    expect(fixture.componentInstance.dirty()).toBe(true);
  });

  it("saves the whole registry, because the endpoint replaces it", async () => {
    const { el, fixture, http } = await mount();
    const toggle = el.querySelectorAll<HTMLInputElement>(".mr-enabled")[1];
    toggle.checked = true;
    toggle.dispatchEvent(new Event("change"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".mr-save")?.click();
    await fixture.whenStable();

    const req = http.expectOne("/studio/api/config/mcp-servers");
    expect(req.request.method).toBe("PUT");
    const sent = req.request.body as {
      servers: { id: string; enabled: boolean }[];
    };
    expect(sent.servers.map((s) => s.id)).toEqual(["wlo-mcp", "extra"]);
    expect(sent.servers[1].enabled).toBe(true);
  });

  it("surfaces the server’s reason when a save is refused", async () => {
    // An internal URL is rejected by the SSRF gate; "gespeichert" would be a lie.
    // (Seit 2026-12-04 verlangt eine geänderte Adresse erst ein Verbinden — hier ändert sich
    // deshalb der Name; welche Meldung der Server schickt, ist für diesen Test gleich.)
    const { el, fixture, http } = await mount();
    const name = el.querySelectorAll<HTMLInputElement>(".mr-name")[1];
    name.value = "Anders";
    name.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".mr-save")?.click();
    await fixture.whenStable();

    http
      .expectOne("/studio/api/config/mcp-servers")
      .flush(
        { detail: "MCP-Server 'extra': private Adresse" },
        { status: 400, statusText: "Bad Request" },
      );
    await tick();
    await fixture.whenStable();

    expect(el.querySelector('[role="alert"]')?.textContent?.trim()).toBe(
      "MCP-Server 'extra': private Adresse",
    );
    expect(fixture.componentInstance.dirty()).toBe(true); // still unsaved, honestly
  });

  it("adds a server locally and only writes it on save", async () => {
    const { el, fixture, http } = await mount();
    el.querySelector<HTMLButtonElement>(".mr-add")?.click();
    await fixture.whenStable();
    expect(el.querySelectorAll(".mr-row")).toHaveLength(3);
    http.verify(); // nothing written yet
    expect(fixture.componentInstance.dirty()).toBe(true);
  });

  it("refuses to save a server without a kennung, which the store drops silently", async () => {
    // `save_mcp_servers` skips every entry without an id (config_loader/mcp.py),
    // so a filled-in row with no kennung would just be gone after saving.
    const { el, fixture, http } = await mount();
    el.querySelector<HTMLButtonElement>(".mr-add")?.click();
    await fixture.whenStable();

    const save = el.querySelector<HTMLButtonElement>(".mr-save");
    expect(save?.disabled).toBe(true);
    expect(el.textContent).toContain("Kennung");
    save?.click();
    await fixture.whenStable();
    http.verify(); // nothing written

    // Mit Adresse und Kennung lässt er sich ausdrücklich ohne Werkzeuge eintragen.
    const ohne = (): HTMLButtonElement => el.querySelector<HTMLButtonElement>(".mr-ohne")!;
    const url = el.querySelectorAll<HTMLInputElement>(".mr-url")[2];
    url.value = "https://neu.example/mcp";
    url.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    // Review 4, MINOR-5: auch ohne Kennung — „Ohne Werkzeuge“ leitet sie aus dem Host ab.
    expect(ohne().disabled).toBe(false);
  });

  it("hält eine neue Zeile beim Tippen der Kennung offen (Review-Runde 2)", async () => {
    // `[open]="!server.id"` klappte die Zeile beim ersten Zeichen zu — der Fokus war weg.
    const { el, fixture } = await mount();
    el.querySelector<HTMLButtonElement>(".mr-add")?.click();
    await fixture.whenStable();
    const zeile = el.querySelectorAll<HTMLDetailsElement>(".mr-row")[2];
    expect(zeile.open).toBe(true);
    const id = zeile.querySelector<HTMLInputElement>(".mr-id")!;
    id.value = "n";
    id.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    expect(el.querySelectorAll<HTMLDetailsElement>(".mr-row")[2].open).toBe(true);
    // Die gespeicherten Server bleiben zu.
    expect(el.querySelectorAll<HTMLDetailsElement>(".mr-row")[0].open).toBe(false);
  });

  it("bricht einen eben angelegten Server ab und verwirft Änderungen (Rundgang 3)", async () => {
    const { el, fixture } = await mount();
    el.querySelector<HTMLButtonElement>(".mr-add")?.click();
    await fixture.whenStable();
    expect(el.querySelectorAll(".mr-row")).toHaveLength(3);
    const abbrechen = Array.from(el.querySelectorAll<HTMLButtonElement>(".mr-row")[2]
      .querySelectorAll("button")).find((b) => b.textContent?.trim() === "Abbrechen")!;
    // Review A-4 (WCAG 2.5.3): der Name enthält das sichtbare Wort.
    expect(abbrechen.getAttribute("aria-label")).toMatch(/^Abbrechen/);
    abbrechen.click();
    await fixture.whenStable();
    expect(el.querySelectorAll(".mr-row")).toHaveLength(2);
    expect(fixture.componentInstance.dirty()).toBe(false);
    // Review A-5: der Knopf verschwindet mit seiner Zeile — der Fokus geht zu „Server hinzufügen“.
    expect(document.activeElement?.classList.contains("mr-add")).toBe(true);

    // „Verwerfen“ nimmt jede ungespeicherte Änderung zurück.
    const id = el.querySelectorAll<HTMLInputElement>(".mr-id")[0];
    id.value = "geaendert";
    id.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    const verwerfen = Array.from(el.querySelectorAll<HTMLButtonElement>("button"))
      .find((b) => b.textContent?.trim() === "Verwerfen")!;
    expect(verwerfen.disabled).toBe(false);
    verwerfen.click();
    await fixture.whenStable();
    expect(fixture.componentInstance.dirty()).toBe(false);
    expect(document.activeElement?.classList.contains("mr-add")).toBe(true);
    expect(el.querySelectorAll<HTMLInputElement>(".mr-id")[0].value).not.toBe("geaendert");
  });

  it("removes a server from the list it is about to save", async () => {
    const { el, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".mr-del")[1].click();
    await fixture.whenStable();
    expect(el.querySelectorAll(".mr-row")).toHaveLength(1);
    expect(fixture.componentInstance.servers().map((s) => s.id)).toEqual([
      "wlo-mcp",
    ]);
  });
});

describe("compareToolsets", () => {
  it("nennt beide Richtungen getrennt", () => {
    expect(compareToolsets(["a", "b", "c"], ["b", "c", "d"])).toEqual({
      missing: ["a"],
      extra: ["d"],
    });
  });

  it("meldet nichts, wenn beide Seiten dasselbe führen — Reihenfolge zählt nicht", () => {
    expect(compareToolsets(["a", "b"], ["b", "a"])).toEqual({
      missing: [],
      extra: [],
    });
  });
});

// ── Paket 4, D5 (externes Audit F14): Speichern mit Konfliktschutz ────────────

async function zweitenEinschalten(h: Harness): Promise<void> {
  const toggle = h.el.querySelectorAll<HTMLInputElement>(".mr-enabled")[1];
  toggle.checked = true;
  toggle.dispatchEvent(new Event("change"));
  await h.fixture.whenStable();
  h.el.querySelector<HTMLButtonElement>(".mr-save")?.click();
  await h.fixture.whenStable();
}

describe("McpRegistryComponent — Konflikt beim Speichern (Paket 4, D5)", () => {
  it("speichert gegen die Version aus X-Config-Version", async () => {
    const h = await mount(SERVERS, 4);
    await zweitenEinschalten(h);
    const req = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(req.request.body.expected_version).toBe(4);
  });

  it("schreibt ohne X-Config-Version nicht bedingungslos, sondern legt nur an (Paket 20)", async () => {
    const h = await mount(SERVERS);
    await zweitenEinschalten(h);
    const req = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(req.request.body.create).toBe(true);
    expect(req.request.body).not.toHaveProperty("expected_version");
  });

  it("zeigt nach 409 den Hinweis und speichert trotzdem gegen die gemeldete Version", async () => {
    const h = await mount(SERVERS, 4);
    await zweitenEinschalten(h);
    h.http.expectOne("/studio/api/config/mcp-servers").flush(
      { detail: { message: "x", version: 6, updated_by: "studio",
                  updated_at: "2026-10-03T20:41:00+00:00" } },
      { status: 409, statusText: "Conflict" });
    await tick();
    await h.fixture.whenStable();
    expect(h.el.querySelector("studio-save-conflict")?.textContent).toContain("inzwischen");
    expect(h.fixture.componentInstance.dirty()).toBe(true);

    const trotzdem = [...h.el.querySelectorAll<HTMLButtonElement>("studio-save-conflict button")]
      .find((b) => b.textContent?.includes("Trotzdem speichern"));
    trotzdem!.click();
    await h.fixture.whenStable();
    const req = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(req.request.body.expected_version).toBe(6);
  });
});

// ── Paket 15: Server als zugeklappte Zeilen; die Schalter stehen auf „Werkzeuge“ ──
describe("McpRegistryComponent — Server-Zeilen (Paket 15)", () => {
  const MIT_FREIGABE = [
    {
      ...SERVERS[0],
      tools: ["search_wlo_all", "search_skill", "fremd_x"],
      tool_descriptions: { search_wlo_all: "Sucht alles", search_skill: "Skills", fremd_x: "X" },
      werkzeuge_aus: ["search_skill"],
      werkzeuge_im_katalog: ["search_skill", "search_wlo_all"],
    },
    SERVERS[1],
  ];

  it("zeigt jeden Server als zugeklappte Zeile mit Status und Werkzeug-Zahl", async () => {
    const { el } = await mount(MIT_FREIGABE);
    const zeilen = Array.from(el.querySelectorAll<HTMLDetailsElement>("details.mr-row"));
    expect(zeilen).toHaveLength(2);
    expect(zeilen.every((z) => !z.open)).toBe(true);
    const kopf = zeilen[0].querySelector("summary")!.textContent!.replace(/\s+/g, " ");
    expect(kopf).toContain(MIT_FREIGABE[0].name);
    expect(kopf).toContain("3 Werkzeuge, 1 aus");
  });

  it("klappt einen neuen Server gleich auf — er muss ausgefüllt werden", async () => {
    const { el, fixture } = await mount(MIT_FREIGABE);
    el.querySelector<HTMLButtonElement>(".mr-add")!.click();
    await fixture.whenStable();
    const neu = Array.from(el.querySelectorAll<HTMLDetailsElement>("details.mr-row")).at(-1)!;
    expect(neu.open).toBe(true);
  });

  it("schaltet Werkzeuge nicht hier, sondern verweist auf die Seite „Werkzeuge“", async () => {
    const { el } = await mount(MIT_FREIGABE);
    expect(el.querySelector('input[type="checkbox"][data-werkzeug]')).toBeNull();
    expect(el.querySelector('a[href^="/werkzeuge?server="]')).not.toBeNull();
    // Ein Werkzeug, das der Chatbot nicht kennt, sagt das weiter.
    expect(el.textContent).toContain("kennt der Chatbot nicht");
  });
});

describe("McpRegistryComponent — Server hinzufügen: Adresse → Verbinden → Auswahl (2026-12-04)", () => {
  const GEFUNDEN = [
    { name: "suche", description: "Sucht.", input_schema: { type: "object" }, read_only: true },
    { name: "aendere", description: "Ändert.", input_schema: { type: "object" }, read_only: false },
  ];
  const DISCOVER = "/studio/api/config/mcp-servers/discover";

  async function tippe(h: Harness, input: HTMLInputElement, wert: string): Promise<void> {
    input.value = wert;
    input.dispatchEvent(new Event("input"));
    await h.fixture.whenStable();
  }

  /** In Zeile `zeile` auf „Verbinden“ drücken und die Antwort des Servers einspielen. */
  async function verbinde(h: Harness, zeile: number, antwort: object, status = 200): Promise<void> {
    h.el.querySelectorAll<HTMLElement>(".mr-row")[zeile]
      .querySelector<HTMLButtonElement>(".mr-connect")!.click();
    await h.fixture.whenStable();
    const req = h.http.expectOne((r) => r.url === DISCOVER);
    // MCP-Review 2026-12-11 (Befund 5): die Adresse im Rumpf, nie in der Abfrage (Zugriffslog)
    expect(req.request.params.has("url")).toBe(false);
    expect(typeof req.request.body?.url).toBe("string");
    if (status === 200) req.flush(antwort);
    else req.flush(antwort, { status, statusText: "Bad Gateway" });
    await tick();
    await h.fixture.whenStable();
  }

  async function neuerServer(h: Harness, url = "https://fmt.example/mcp"): Promise<void> {
    h.el.querySelector<HTMLButtonElement>(".mr-add")!.click();
    await h.fixture.whenStable();
    await tick();
    await tippe(h, h.el.querySelectorAll<HTMLInputElement>(".mr-url")[2], url);
  }

  const zeile = (h: Harness, i: number): HTMLElement =>
    h.el.querySelectorAll<HTMLElement>(".mr-row")[i];

  it("beginnt mit der Adresse: Fokus im Adressfeld, Hinzufügen erst nach dem Verbinden", async () => {
    const h = await mount();
    await neuerServer(h);
    expect(document.activeElement?.id).toBe("mr-url-2");
    expect(h.el.querySelector<HTMLButtonElement>(".mr-commit")!.disabled).toBe(true);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
    // Solange eine neue Zeile offen ist, legt „Server hinzufügen“ keine zweite an.
    expect(h.el.querySelector<HTMLButtonElement>(".mr-add")!.disabled).toBe(true);
    // Das Feld „Server prüfen“ gibt es nicht mehr.
    expect(h.el.querySelector(".mr-discover, .mr-discover-url")).toBeNull();
  });

  it("füllt nach dem Verbinden Name, Beschreibung und Kennung vor und wählt alle Werkzeuge vor", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, {
      url: "https://fmt.example/mcp",
      server: { name: "fmt-methodendatenbank", description: "Methoden finden." },
      tools: GEFUNDEN,
    });
    const req = h.fixture.componentInstance.servers()[2];
    expect(req.name).toBe("fmt-methodendatenbank");
    expect(req.description).toBe("Methoden finden.");
    expect(req.id).toBe("fmt-methodendatenbank");
    expect(req.enabled).toBe(true);
    // Alles bleibt änderbar.
    expect(zeile(h, 2).querySelector<HTMLInputElement>(".mr-name")!.disabled).toBe(false);
    expect(zeile(h, 2).querySelector<HTMLInputElement>(".mr-id")!.value).toBe("fmt-methodendatenbank");

    // Echte Häkchen mit Beschriftung, alle an — auch das nicht als lesend gekennzeichnete.
    const boxen = Array.from(zeile(h, 2).querySelectorAll<HTMLInputElement>("input.mr-wahl-an"));
    expect(boxen).toHaveLength(2);
    expect(boxen.every((b) => b.checked && !b.disabled && b.closest("label"))).toBe(true);
    expect(zeile(h, 2).querySelector('[data-wahl="suche"]')!.textContent).toContain("laut Server lesend");
    expect(zeile(h, 2).querySelector('[data-wahl="aendere"]')!.textContent)
      .toContain("nicht als lesend gekennzeichnet");
    // Fokus auf die Liste, Ergebnis in der dauerhaften Live-Region.
    expect(document.activeElement?.id).toBe("mr-werkzeuge-2");
    const ansage = h.el.querySelector(".mr-ansage[role='status']")!.textContent!;
    expect(ansage).toContain("Verbunden");
    expect(ansage).toContain("2 Werkzeuge, davon 2 angeboten");
    expect(zeile(h, 2).querySelector(".mr-kein-lesend")).toBeNull();
    expect(h.el.querySelector<HTMLButtonElement>(".mr-commit")!.disabled).toBe(false);
  });

  it("überschreibt beim Verbinden nichts, was schon eingetragen ist", async () => {
    const h = await mount();
    await neuerServer(h);
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-name")!, "Mein Name");
    await verbinde(h, 2, { server: { name: "fremd", description: "x" }, tools: [] });
    expect(h.fixture.componentInstance.servers()[2].name).toBe("Mein Name");
    expect(h.fixture.componentInstance.servers()[2].id).toBe("mein-name");
    expect(zeile(h, 2).textContent).toContain("meldet aber kein Werkzeug");
  });

  it("sagt deutlich, wenn kein Werkzeug als lesend gekennzeichnet ist", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "x" }, tools: [GEFUNDEN[1]] });
    expect(zeile(h, 2).querySelector(".mr-kein-lesend")?.textContent)
      .toContain("Kein Werkzeug ist vom Server als lesend gekennzeichnet");
  });

  it("schreibt die Auswahl als `werkzeuge_aus` und speichert mit „Server hinzufügen“", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "FMT" }, tools: GEFUNDEN });
    const aendere = zeile(h, 2).querySelector<HTMLInputElement>('[data-wahl="aendere"] input')!;
    aendere.checked = false;
    aendere.dispatchEvent(new Event("change"));
    await h.fixture.whenStable();
    expect(h.fixture.componentInstance.servers()[2].werkzeuge_aus).toEqual(["aendere"]);
    expect(zeile(h, 2).querySelector(".mr-sum-meta")!.textContent).toContain("2 Werkzeuge, davon 1 angeboten");

    zeile(h, 2).querySelector<HTMLButtonElement>(".mr-alle-aus")!.click();
    await h.fixture.whenStable();
    expect(h.fixture.componentInstance.servers()[2].werkzeuge_aus).toEqual(["aendere", "suche"]);
    zeile(h, 2).querySelector<HTMLButtonElement>(".mr-alle-an")!.click();
    await h.fixture.whenStable();
    expect(h.fixture.componentInstance.servers()[2].werkzeuge_aus).toEqual([]);

    h.el.querySelector<HTMLButtonElement>(".mr-commit")!.click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(put.request.method).toBe("PUT");
    const neu = put.request.body.servers[2];
    expect(neu).toMatchObject({ id: "fmt", url: "https://fmt.example/mcp", enabled: true,
      tools: ["suche", "aendere"], werkzeuge_aus: [], werkzeugauswahl: true });
    expect(neu.tool_schemas.map((t: { name: string; read_only: boolean }) => [t.name, t.read_only]))
      .toEqual([["suche", true], ["aendere", false]]);
  });

  it("trägt einen Server ausdrücklich ohne Werkzeuge ein", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h);
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-id")!, "spaeter");
    h.el.querySelector<HTMLButtonElement>(".mr-ohne")!.click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(put.request.body.servers[2]).toMatchObject({ id: "spaeter", tools: [],
      werkzeugauswahl: true });
  });

  it("zeigt einen gescheiterten Handschlag am Feld und im Zustand", async () => {
    const h = await mount();
    await neuerServer(h, "https://tot.example/mcp");
    await verbinde(h, 2, { detail: "Verbindung fehlgeschlagen: timeout (Fehlernummer F-1)" }, 502);
    const feld = zeile(h, 2).querySelector<HTMLInputElement>(".mr-url")!;
    expect(feld.getAttribute("aria-invalid")).toBe("true");
    const fehler = h.el.querySelector(`#${feld.getAttribute("aria-describedby")}`)!;
    expect(fehler.textContent).toContain("Fehlernummer F-1");
    expect(zeile(h, 2).querySelector(".mr-sum-meta")!.textContent).toContain("nicht erreichbar (");
    expect(document.activeElement).toBe(feld);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-commit")!.disabled).toBe(true);
  });

  it("lädt bei einem eingetragenen Server neu und markiert neue und weggefallene Werkzeuge", async () => {
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, tools: ["suche", "alt"],
        tool_schemas: [{ name: "suche", description: "", read_only: true },
                       { name: "alt", description: "", read_only: true }],
        werkzeuge_aus: ["suche"] },
    ]);
    const knopf = zeile(h, 1).querySelector<HTMLButtonElement>(".mr-connect")!;
    expect(knopf.textContent).toContain("Werkzeuge neu laden");
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("2 Werkzeuge, davon 1 angeboten");
    await verbinde(h, 1, { server: { name: "anders" }, tools: GEFUNDEN });
    // Bekannte behalten ihre Wahl, neue kommen angehakt dazu; Name bleibt.
    expect(zeile(h, 1).querySelector<HTMLInputElement>('[data-wahl="suche"] input')!.checked).toBe(false);
    expect(zeile(h, 1).querySelector<HTMLInputElement>('[data-wahl="aendere"] input')!.checked).toBe(true);
    expect(zeile(h, 1).querySelector('[data-wahl="aendere"] .mr-marke--neu')).not.toBeNull();
    expect(zeile(h, 1).querySelector('[data-wahl="suche"] .mr-marke--neu')).toBeNull();
    expect(zeile(h, 1).querySelector(".mr-weggefallen")!.textContent).toContain("alt");
    expect(h.fixture.componentInstance.servers()[1].name).toBe("Extra");
    expect(h.fixture.componentInstance.dirty()).toBe(true);
  });

  it("verlangt nach einer Adressänderung ein neues Verbinden vor dem Speichern", async () => {
    const h = await mount();
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://neu.example/mcp");
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
    expect(zeile(h, 1).querySelector(".mr-verbinden-noetig")).not.toBeNull();
    expect(zeile(h, 1).querySelector(".mr-connect")!.textContent).toContain("Verbinden");
    await verbinde(h, 1, { server: { name: "x" }, tools: GEFUNDEN });
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(false);
  });

  it("sagt bei einem nie verbundenen Server „noch nicht verbunden“ statt „nicht erreichbar“", async () => {
    const h = await mount([SERVERS[0], { ...SERVERS[1], enabled: true }]);
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("noch nicht verbunden");
    expect(zeile(h, 1).textContent).not.toContain("beim Laden nicht erreichbar");
  });

  it("lässt den WLO-Server unverändert: kein Verbinden, Katalog fest", async () => {
    const h = await mount();
    expect(zeile(h, 0).querySelector(".mr-connect")).toBeNull();
    expect(zeile(h, 0).querySelector("input.mr-wahl-an")).toBeNull();
    expect(zeile(h, 0).querySelector(".mr-sum-meta")!.textContent).toContain("1 Werkzeug, 0 aus");
  });

  it("markiert übernommene, nicht als lesend gekennzeichnete Werkzeuge nur als Merkmal", async () => {
    const { el } = await mount([
      SERVERS[0],
      {
        ...SERVERS[1], enabled: true, tools: ["suche", "aendere"],
        tool_schemas: GEFUNDEN, werkzeuge_aus: [], werkzeuge_im_katalog: ["aendere", "suche"],
      },
    ]);
    expect(el.querySelector('li[data-werkzeug="suche"]')?.textContent).not.toContain("gekennzeichnet");
    expect(el.querySelector('li[data-werkzeug="aendere"]')?.textContent)
      .toContain("nicht als lesend gekennzeichnet");
    expect(el.querySelector('li[data-werkzeug="aendere"]')?.textContent).not.toContain("kennt der Chatbot nicht");
  });

  // ── Review 2026-12-04 ─────────────────────────────────────────────────────
  it("M1: zeigt bei einem Alt-Eintrag den Hinweis und zählt nur lesende als angeboten", async () => {
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, tools: ["suche", "aendere"],
        tool_schemas: GEFUNDEN, werkzeuge_aus: [] },
    ]);
    expect(zeile(h, 1).querySelector(".mr-altstand")?.textContent).toContain("altem Stand");
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("2 Werkzeuge, davon 1 angeboten");
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    expect(h.fixture.componentInstance.servers()[1].werkzeugauswahl).toBe(true);
    expect(zeile(h, 1).querySelector(".mr-altstand")).toBeNull();
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("2 Werkzeuge, davon 2 angeboten");
  });

  it("M3: verwirft das Ergebnis, wenn sich die Adresse während des Verbindens geändert hat", async () => {
    const h = await mount();
    await neuerServer(h);
    zeile(h, 2).querySelector<HTMLButtonElement>(".mr-connect")!.click();
    await h.fixture.whenStable();
    // Während des Verbindens sind Adresse und Häkchen gesperrt …
    expect(zeile(h, 2).querySelector<HTMLInputElement>(".mr-url")!.readOnly).toBe(true);
    // … ändert sich die Adresse trotzdem (Programm), gilt das Ergebnis nicht.
    h.fixture.componentInstance.setUrl(2, "https://anders.example/mcp");
    h.http.expectOne((r) => r.url === DISCOVER).flush({ server: { name: "x" }, tools: GEFUNDEN });
    await tick();
    await h.fixture.whenStable();
    const s = h.fixture.componentInstance.servers()[2];
    expect(s.tools).toEqual([]);
    expect(s.name).toBe("");
    expect(zeile(h, 2).querySelector("input.mr-wahl-an")).toBeNull();
    expect(h.fixture.componentInstance.mussVerbinden(2)).toBe(true);
  });

  it("M4: sperrt Entfernen, Verwerfen, Hinzufügen und Speichern, solange eine Zeile verbindet", async () => {
    const h = await mount();
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-name")!, "geaendert");
    zeile(h, 1).querySelector<HTMLButtonElement>(".mr-connect")!.click();
    await h.fixture.whenStable();
    const knopf = (text: string): HTMLButtonElement => Array.from(
      h.el.querySelectorAll<HTMLButtonElement>("button")).find((b) => b.textContent?.trim() === text)!;
    expect(h.el.querySelectorAll<HTMLButtonElement>(".mr-del")[1].disabled).toBe(true);
    expect(knopf("Verwerfen").disabled).toBe(true);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-add")!.disabled).toBe(true);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
    h.fixture.componentInstance.remove(1); // auch der direkte Aufruf tut nichts
    expect(h.fixture.componentInstance.servers()).toHaveLength(2);
    h.http.expectOne((r) => r.url === DISCOVER).flush({ server: {}, tools: GEFUNDEN });
    await tick();
    await h.fixture.whenStable();
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(false);
  });

  it("m2: zeigt verworfene Werkzeuge mit Grund, ohne Häkchen, und übernimmt sie nicht", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "x" }, tools: [
      ...GEFUNDEN, { name: "riesig", description: "", read_only: true, verworfen: "schema_zu_gross" },
    ] });
    const li = zeile(h, 2).querySelector('[data-wahl="riesig"]')!;
    expect(li.querySelector("input")).toBeNull();
    expect(li.textContent).toContain("Eingabeschema zu groß");
    expect(h.fixture.componentInstance.servers()[2].tools).toEqual(["suche", "aendere"]);
    expect(zeile(h, 2).querySelector(".mr-sum-meta")!.textContent).toContain("2 Werkzeuge, davon 2 angeboten");
  });

  it("m3: Zurücktippen auf die gespeicherte Adresse hebt die Sperre auf", async () => {
    const h = await mount();
    const feld = zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!;
    await tippe(h, feld, "https://neu.example/mcp");
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
    // n1: der Hinweis hängt am Adressfeld.
    expect(h.el.querySelector(`#${feld.getAttribute("aria-describedby")}`)?.textContent)
      .toContain("erst verbinden");
    await tippe(h, feld, "https://extra.example/mcp/");
    expect(h.fixture.componentInstance.mussVerbinden(1)).toBe(false);
    expect(zeile(h, 1).querySelector(".mr-verbinden-noetig")).toBeNull();
  });

  it("m4/n3: zugängliche Namen nennen den Server; der Knopf der neuen Zeile heißt „Server speichern“", async () => {
    const h = await mount();
    expect(zeile(h, 1).querySelector(".mr-connect")!.getAttribute("aria-label")).toBe("Verbinden — Extra");
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "FMT" }, tools: GEFUNDEN });
    expect(zeile(h, 2).querySelector(".mr-connect")!.getAttribute("aria-label"))
      .toBe("Verbinden — FMT"); // neue Zeile: der Name kommt nach dem Verbinden dazu
    expect(zeile(h, 2).querySelector(".mr-alle-an")!.getAttribute("aria-label")).toBe("Alle an — FMT");
    expect(zeile(h, 2).querySelector(".mr-alle-aus")!.getAttribute("aria-label")).toBe("Alle aus — FMT");
    expect(h.el.querySelector(".mr-commit")!.textContent?.trim()).toBe("Server speichern");
  });
  it("MAJOR-1: „Ohne Werkzeuge“ nach dem Verbinden speichert keine Werkzeuge", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "FMT" }, tools: GEFUNDEN });
    h.el.querySelector<HTMLButtonElement>(".mr-ohne")!.click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(put.request.body.servers[2]).toMatchObject({
      id: "fmt", tools: [], tool_schemas: [], werkzeuge_aus: [], werkzeugauswahl: true });
  });

  it("MAJOR-1: verbinden mit A, Adresse B, „Ohne Werkzeuge“ — nichts von A geht mit", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h, "https://a.example/mcp");
    await verbinde(h, 2, { server: { name: "A" }, tools: GEFUNDEN });
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-url")!, "https://b.example/mcp");
    h.el.querySelector<HTMLButtonElement>(".mr-ohne")!.click();
    await h.fixture.whenStable();
    const gesendet = h.http.expectOne("/studio/api/config/mcp-servers").request.body.servers[2];
    expect(gesendet).toMatchObject({ url: "https://b.example/mcp", tools: [], tool_schemas: [] });
  });

  it("NIT-4: Entfernen einer früheren Zeile lässt die neue Zeile neu und offen", async () => {
    const h = await mount();
    await neuerServer(h);
    h.fixture.componentInstance.remove(1);
    await h.fixture.whenStable();
    expect(h.fixture.componentInstance.neueZeile()).toBe(1);
    const rows = h.el.querySelectorAll<HTMLDetailsElement>(".mr-row");
    expect(rows).toHaveLength(2);
    expect(rows[1].open).toBe(true);
    expect(rows[1].querySelector(".mr-commit")).not.toBeNull();
  });
  it("Review 3, MAJOR-2: X gespeichert → Y verbinden → X zurück: es gilt der Werkzeugstand von X", async () => {
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, tools: ["alt"], werkzeugauswahl: true,
        tool_schemas: [{ name: "alt", description: "", read_only: true }], werkzeuge_aus: [] },
    ], 3);
    const feld = zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!;
    await tippe(h, feld, "https://y.example/mcp");
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    expect(h.fixture.componentInstance.servers()[1].tools).toEqual(["suche", "aendere"]);
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://extra.example/mcp");
    const s = h.fixture.componentInstance.servers()[1];
    expect(s.tools).toEqual(["alt"]);
    expect(s.tool_schemas?.map((t) => t.name)).toEqual(["alt"]);
    expect(zeile(h, 1).querySelector("input.mr-wahl-an")).toBeNull();
    expect(h.fixture.componentInstance.mussVerbinden(1)).toBe(false);
    expect(h.fixture.componentInstance.dirty()).toBe(false);
  });

  it("Review 3, MAJOR-2: Y verbinden → Z tippen verlangt neues Verbinden", async () => {
    const h = await mount();
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://y.example/mcp");
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://z.example/mcp");
    expect(h.fixture.componentInstance.mussVerbinden(1)).toBe(true);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
  });

  it("Review 3, MINOR-1: „Ohne Werkzeuge“ ist gesperrt, solange eine andere Zeile verbinden muss", async () => {
    const h = await mount();
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://y.example/mcp");
    await neuerServer(h);
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-id")!, "neu");
    expect(h.el.querySelector<HTMLButtonElement>(".mr-ohne")!.disabled).toBe(true);
    // Auch der direkte Aufruf speichert nicht, und „Speichern“ sagt, warum.
    await h.fixture.componentInstance.ohneWerkzeuge(2);
    h.http.verify();
    await h.fixture.componentInstance.save();
    await h.fixture.whenStable();
    expect(h.el.querySelector(".cs-status")!.textContent).toContain("erst verbinden");
  });

  it("Review 3, NIT-1: nach dem Entfernen bei offener neuer Zeile steht der Fokus in ihr", async () => {
    const h = await mount();
    await neuerServer(h);
    h.el.querySelectorAll<HTMLButtonElement>(".mr-del")[1].click();
    await h.fixture.whenStable();
    await tick();
    expect(document.activeElement?.id).toBe("mr-url-1");
  });

  // ── Review 5 ──────────────────────────────────────────────────────────────
  const KONFLIKT = { detail: { message: "x", version: 6, updated_by: "studio",
    updated_at: "2026-10-03T20:41:00+00:00" } };

  async function konfliktNachVerbinden(h: Harness): Promise<void> {
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://y.example/mcp");
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    h.el.querySelector<HTMLButtonElement>(".mr-save")!.click();
    await h.fixture.whenStable();
    h.http.expectOne("/studio/api/config/mcp-servers").flush(KONFLIKT,
      { status: 409, statusText: "Conflict" });
    await tick();
    await h.fixture.whenStable();
  }

  const konfliktKnopf = (h: Harness, text: string): HTMLButtonElement =>
    [...h.el.querySelectorAll<HTMLButtonElement>("studio-save-conflict button")]
      .find((b) => b.textContent?.includes(text))!;

  it("Review 5, MINOR-4: verbinden → 409 → „Trotzdem speichern“ schreibt den verbundenen Katalog", async () => {
    const h = await mount(SERVERS, 4);
    await konfliktNachVerbinden(h);
    expect(h.fixture.componentInstance.katalogAdresse(1)).toBe("https://y.example/mcp");
    konfliktKnopf(h, "Trotzdem speichern").click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(put.request.body.expected_version).toBe(6);
    expect(put.request.body.servers[1]).toMatchObject({ url: "https://y.example/mcp",
      tools: ["suche", "aendere"], werkzeugauswahl: true });
  });

  for (const knopf of ["Neu laden", "Verwerfen"]) {
    it(`Review 5, MINOR-4: verbinden → 409 → „${knopf}“ setzt den Zustand zurück`, async () => {
      const h = await mount(SERVERS, 4);
      await konfliktNachVerbinden(h);
      const b = knopf === "Neu laden" ? konfliktKnopf(h, knopf) : [...h.el.querySelectorAll<HTMLButtonElement>(
        ".cs-actions button")].find((x) => x.textContent?.trim() === knopf)!;
      b.click();
      await h.fixture.whenStable();
      h.http.expectOne("/studio/api/config/mcp-servers").flush(SERVERS,
        { headers: { "X-Config-Version": "6" } });
      await tick();
      await h.fixture.whenStable();
      const c = h.fixture.componentInstance;
      expect(c.katalogAdresse(1)).toBe("https://extra.example/mcp");
      expect(c.verbindung(1).tools).toBeNull();
      expect(c.mussVerbinden(1)).toBe(false);
      expect(c.conflict()).toBeNull();
      expect(c.dirty()).toBe(false);
    });
  }

  it("Review 5, MINOR-4: Verwerfen ohne Konflikt nach Verbinden an neuer Adresse", async () => {
    const h = await mount(SERVERS, 4);
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://y.example/mcp");
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    [...h.el.querySelectorAll<HTMLButtonElement>(".cs-actions button")]
      .find((x) => x.textContent?.trim() === "Verwerfen")!.click();
    await h.fixture.whenStable();
    const c = h.fixture.componentInstance;
    expect(c.servers()[1].url).toBe("https://extra.example/mcp");
    expect(c.katalogAdresse(1)).toBe("https://extra.example/mcp");
    expect(c.mussVerbinden(1)).toBe(false);
    expect(c.dirty()).toBe(false);
    h.http.verify();
  });

  it("Review 5, MINOR-1: zweimal dieselbe Kennung sperrt das Speichern mit Hinweis", async () => {
    const h = await mount([SERVERS[0], SERVERS[1],
      { ...SERVERS[1], url: "https://zwei.example/mcp" }]);
    expect(h.el.querySelector(".mr-kennung-kollision")!.textContent).toContain("„extra“ und „extra“");
  });

  it("Review 5, MINOR-2: gespeichert ohne Adresse und unverändert sperrt die Liste nicht", async () => {
    const h = await mount([SERVERS[0], { ...SERVERS[1], url: "" },
      { ...SERVERS[1], id: "zwei", url: "https://zwei.example/mcp" }]);
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-name")!, "geaendert");
    expect(h.fixture.componentInstance.mussVerbinden(1)).toBe(false);
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(false);
  });

  it("Review 5, MINOR-3: gespeicherte verworfene Werkzeuge zählen nicht und nennen den Grund", async () => {
    const h = await mount([SERVERS[0], { ...SERVERS[1], enabled: true, werkzeugauswahl: true,
      tools: ["suche", "aendere"], tool_schemas: GEFUNDEN, werkzeuge_aus: [],
      werkzeuge_verworfen: { aendere: "schema_ungueltig" } }]);
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("1 Werkzeug, davon 1 angeboten");
    expect(zeile(h, 1).querySelector('[data-werkzeug="aendere"] .mr-verworfen')!.textContent)
      .toContain("Steuerzeichen");
  });

  it("Review 5, NIT-3: ein weiterer Eintrag mit der WLO-Adresse bekommt den Hinweis und zählt nicht", async () => {
    const h = await mount([SERVERS[0], { ...SERVERS[1], enabled: true, werkzeugauswahl: true,
      url: "http://intern:8080/mcp/", tools: ["suche"], tool_schemas: [GEFUNDEN[0]],
      werkzeuge_aus: [] }]);
    expect(zeile(h, 1).querySelector(".mr-wlo-adresse")).not.toBeNull();
    expect(zeile(h, 1).querySelector(".mr-sum-meta")!.textContent).toContain("davon 0 angeboten");
    expect(zeile(h, 0).querySelector(".mr-wlo-adresse")).toBeNull();
  });

  it("Review 10.12. (7): gilt die Vorgabe, bleibt das Feld leer, zeigt sie als Platzhalter und erkennt die WLO-Adresse weiter", async () => {
    const h = await mount([{ ...SERVERS[0], url: "", url_source: "env", url_vorgabe: "http://intern:8080/mcp" },
      { ...SERVERS[1], enabled: true, werkzeugauswahl: true, url: "http://intern:8080/mcp/",
        tools: ["suche"], tool_schemas: [GEFUNDEN[0]], werkzeuge_aus: [] }]);
    const feld = zeile(h, 0).querySelector<HTMLInputElement>(".mr-url")!;
    expect(feld.value).toBe("");
    expect(feld.placeholder).toBe("http://intern:8080/mcp");
    expect(zeile(h, 0).querySelector(".mr-sum-url")!.textContent).toContain("http://intern:8080/mcp");
    expect(zeile(h, 1).querySelector(".mr-wlo-adresse")).not.toBeNull();
  });

  // ── Review 4 ──────────────────────────────────────────────────────────────
  /** Zeichen für Zeichen tippen: erst bis zum gemeinsamen Anfang löschen, dann anhängen —
   *  nach jedem Ereignis `pruefe` (außer beim Ziel). */
  async function tippeZeichenweise(h: Harness, i: number, ziel: string,
      pruefe: (wert: string) => void): Promise<void> {
    const feld = (): HTMLInputElement => zeile(h, i).querySelector<HTMLInputElement>(".mr-url")!;
    let wert = feld().value;
    let gemeinsam = 0;
    while (gemeinsam < Math.min(wert.length, ziel.length) && wert[gemeinsam] === ziel[gemeinsam]) {
      gemeinsam++;
    }
    while (wert.length > gemeinsam) {
      wert = wert.slice(0, -1);
      await tippe(h, feld(), wert);
      if (wert !== ziel) pruefe(wert);
    }
    while (wert.length < ziel.length) {
      wert = ziel.slice(0, wert.length + 1);
      await tippe(h, feld(), wert);
      if (wert !== ziel) pruefe(wert);
    }
  }

  it("Review 4, MAJOR-1: Alt-Eintrag X → Y verbinden → zeichenweise zurück zu X: gespeicherter Stand", async () => {
    const X = "https://extra.example/mcp";
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, url: X, tools: ["alt"],
        tool_schemas: [{ name: "alt", description: "", read_only: true }], werkzeuge_aus: [] },
    ], 3);
    const c = h.fixture.componentInstance;
    const speichern = (): HTMLButtonElement => h.el.querySelector<HTMLButtonElement>(".mr-save")!;
    expect(c.katalogAdresse(1)).toBe(X);
    await tippeZeichenweise(h, 1, "https://y.example/mcp", () => {
      expect(c.mussVerbinden(1)).toBe(true);
    });
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    expect(c.katalogAdresse(1)).toBe("https://y.example/mcp");
    expect(c.servers()[1].werkzeugauswahl).toBe(true);
    // Zwischenschritte gehören zu keinem Katalog: nie speicherbar, auch nicht beim ersten
    // Abweichen (dort hing früher die Wiederherstellung).
    await tippeZeichenweise(h, 1, X, () => {
      expect(c.mussVerbinden(1)).toBe(true);
      expect(speichern().disabled).toBe(true);
    });
    const s = c.servers()[1];
    expect(s.tools).toEqual(["alt"]);
    expect(s.tool_schemas?.map((t) => t.name)).toEqual(["alt"]);
    expect(s.werkzeugauswahl).toBeUndefined();
    expect(c.katalogAdresse(1)).toBe(X);
    expect(c.mussVerbinden(1)).toBe(false);
    expect(c.dirty()).toBe(false);
  });

  it("Review 4, MAJOR-1: Y verbinden → weg und zeichenweise zurück zu Y: Ys Katalog gilt wieder", async () => {
    const h = await mount();
    const c = h.fixture.componentInstance;
    const Y = "https://y.example/mcp";
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, Y);
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!, "https://y.example/mcpx");
    expect(c.mussVerbinden(1)).toBe(true);
    expect(zeile(h, 1).querySelector("input.mr-wahl-an")).toBeNull();
    await tippeZeichenweise(h, 1, Y, () => expect(c.mussVerbinden(1)).toBe(true));
    expect(c.mussVerbinden(1)).toBe(false);
    expect(c.servers()[1].tools).toEqual(["suche", "aendere"]);
    expect(zeile(h, 1).querySelectorAll("input.mr-wahl-an")).toHaveLength(2);
  });

  it("Review 4, MINOR-1/3/8: nennt jeden Verwerfgrund in eigenen Worten", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "x" }, tools: [
      { name: "a", description: "", verworfen: "name_ungueltig" },
      { name: "b", description: "", verworfen: "schema_ungueltig" },
      { name: "c", description: "", verworfen: "zu_viele_werkzeuge" },
      { name: "d", description: "", verworfen: "namenskollision" },
    ] });
    const text = (n: string): string =>
      zeile(h, 2).querySelector(`[data-wahl="${n}"] .mr-verworfen`)!.textContent ?? "";
    expect(text("a")).toContain("Leerraum am Rand");
    expect(text("b")).toContain("Steuerzeichen");
    expect(text("c")).toContain("Mehr als 64 Werkzeuge");
    expect(text("d")).toContain("kollidiert");
  });

  it("Review 4, NIT-5: gleichnamige verworfene Werkzeuge stehen beide da", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "x" }, tools: [
      { name: "?", description: "", verworfen: "name_ungueltig" },
      { name: "?", description: "", verworfen: "name_ungueltig" },
      ...GEFUNDEN,
    ] });
    expect(zeile(h, 2).querySelectorAll('[data-wahl="?"]')).toHaveLength(2);
  });

  it("Review 4, MINOR-4: beim Alt-Eintrag sind nicht lesende jetzt angeboten — und markiert", async () => {
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, tools: ["suche", "aendere"],
        tool_schemas: GEFUNDEN, werkzeuge_aus: [] },
    ]);
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    const li = (n: string): Element => zeile(h, 1).querySelector(`[data-wahl="${n}"]`)!;
    expect(li("aendere").querySelector<HTMLInputElement>("input")!.checked).toBe(true);
    expect(li("aendere").querySelector(".mr-marke--neu-angeboten")?.textContent).toContain("jetzt angeboten");
    expect(li("suche").querySelector(".mr-marke--neu-angeboten")).toBeNull();
    // Abgewählt ist es nicht mehr „jetzt angeboten“.
    li("aendere").querySelector<HTMLInputElement>("input")!.click();
    await h.fixture.whenStable();
    expect(li("aendere").querySelector(".mr-marke--neu-angeboten")).toBeNull();
  });

  it("Review 4, NIT-6: zweimal neu laden — neu und weggefallen bleiben am gespeicherten Stand", async () => {
    const h = await mount([
      SERVERS[0],
      { ...SERVERS[1], enabled: true, tools: ["suche", "alt"], werkzeugauswahl: true,
        tool_schemas: [{ name: "suche", description: "", read_only: true },
                       { name: "alt", description: "", read_only: true }], werkzeuge_aus: [] },
    ]);
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    await verbinde(h, 1, { server: {}, tools: GEFUNDEN });
    expect(zeile(h, 1).querySelector('[data-wahl="aendere"] .mr-marke--neu')).not.toBeNull();
    expect(zeile(h, 1).querySelector(".mr-weggefallen")!.textContent).toContain("alt");
  });

  it("Review 4, MINOR-5: kein „Nicht speicherbar“ für die neue, noch nicht verbundene Zeile", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h, "https://neu-host.example/mcp");
    expect(h.el.querySelector(".mr-unvollstaendig")).toBeNull();
    await verbinde(h, 2, { server: { name: "FMT" }, tools: GEFUNDEN });
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-id")!, "");
    expect(h.el.querySelector(".mr-unvollstaendig")).not.toBeNull();
  });

  it("Review 4, MINOR-5: „Ohne Werkzeuge“ leitet eine fehlende Kennung aus dem Host ab", async () => {
    const h = await mount(SERVERS, 3);
    await neuerServer(h, "https://neu-host.example/mcp");
    h.el.querySelector<HTMLButtonElement>(".mr-ohne")!.click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(put.request.body.servers[2]).toMatchObject({ id: "neu-host", tools: [] });
  });

  it("Review 4, MINOR-6: während des Speicherns verbindet weder Knopf noch Eingabetaste", async () => {
    const h = await mount(SERVERS, 3);
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-name")!, "geaendert");
    h.el.querySelector<HTMLButtonElement>(".mr-save")!.click();
    await h.fixture.whenStable();
    const put = h.http.expectOne("/studio/api/config/mcp-servers");
    expect(h.fixture.componentInstance.saving()).toBe(true);
    const knopf = zeile(h, 1).querySelector<HTMLButtonElement>(".mr-connect")!;
    expect(knopf.getAttribute("aria-disabled")).toBe("true");
    knopf.click();
    zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!
      .dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    await h.fixture.whenStable();
    h.http.expectNone((r) => r.url === DISCOVER);
    put.flush({ status: "saved", count: 2, version: 4 });
    await tick();
  });

  it("Review 4, MINOR-7: Kennungen mit demselben Modellpräfix sperren das Speichern mit Hinweis", async () => {
    const h = await mount([SERVERS[0], { ...SERVERS[1], id: "a.b" },
      { ...SERVERS[1], id: "a_b", url: "https://zwei.example/mcp" }]);
    expect(h.el.querySelector(".mr-kennung-kollision")!.textContent).toContain("„a.b“ und „a_b“");
    await tippe(h, zeile(h, 1).querySelector<HTMLInputElement>(".mr-name")!, "geaendert");
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(true);
    await h.fixture.componentInstance.save();
    h.http.verify();
    await tippe(h, zeile(h, 2).querySelector<HTMLInputElement>(".mr-id")!, "anders");
    expect(h.el.querySelector(".mr-kennung-kollision")).toBeNull();
    expect(h.el.querySelector<HTMLButtonElement>(".mr-save")!.disabled).toBe(false);
  });

  it("Review 4, NIT-3: der Fokus bleibt beim Verbinden-Knopf, die Adresse wird nur lesbar", async () => {
    const h = await mount();
    const knopf = zeile(h, 1).querySelector<HTMLButtonElement>(".mr-connect")!;
    knopf.focus();
    knopf.click();
    await h.fixture.whenStable();
    expect(knopf.disabled).toBe(false);
    expect(knopf.getAttribute("aria-disabled")).toBe("true");
    expect(document.activeElement).toBe(knopf);
    expect(zeile(h, 1).querySelector<HTMLInputElement>(".mr-url")!.readOnly).toBe(true);
    knopf.click(); // gesperrt: kein zweiter Abruf
    h.http.expectOne((r) => r.url === DISCOVER).flush({ server: {}, tools: GEFUNDEN });
    await tick();
  });

  it("Review 4, NIT-4: das Häkchen beschreibt sich mit dem Merkmal „lesend“", async () => {
    const h = await mount();
    await neuerServer(h);
    await verbinde(h, 2, { server: { name: "x" }, tools: GEFUNDEN });
    const kasten = zeile(h, 2).querySelector<HTMLInputElement>('[data-wahl="suche"] input')!;
    const merkmal = h.el.querySelector(`#${kasten.getAttribute("aria-describedby")}`)!;
    expect(merkmal.textContent).toContain("laut Server lesend");
    const zweiter = zeile(h, 2).querySelector<HTMLInputElement>('[data-wahl="aendere"] input')!;
    expect(h.el.querySelector(`#${zweiter.getAttribute("aria-describedby")}`)!.textContent)
      .toContain("nicht als lesend gekennzeichnet");
  });
});

describe("kennungAus", () => {
  it("leitet aus dem Namen ab, sonst aus dem Host", () => {
    expect(kennungAus("FMT Methoden-Datenbank", "", [])).toBe("fmt-methoden-datenbank");
    expect(kennungAus("Übungen für Schüler", "", [])).toBe("uebungen-fuer-schueler");
    expect(kennungAus("", "https://srv1997791.hstgr.cloud/mcp", [])).toBe("srv1997791");
    expect(kennungAus("", "kaputt", [])).toBe("server");
  });

  it("Review 5, NIT-1: der Modellpräfix zählt Codepunkte wie Python", () => {
    expect(modellPraefix("a\u{1F600}b")).toBe("a_b");
    expect(modellPraefix("\u{1F600}".repeat(31))).toBe("_".repeat(30));
  });

  it("Review 4, MINOR-7: vergleicht mit dem Modellpräfix vergebener Kennungen", () => {
    const lang = "a".repeat(30);
    expect(kennungAus("a".repeat(35), "", [lang + "zz"])).toBe("a".repeat(28) + "-2");
  });

  it("hängt eine Zahl an, wenn die Kennung vergeben ist, und bleibt bei 30 Zeichen", () => {
    expect(kennungAus("wlo-mcp", "", ["wlo-mcp"])).toBe("wlo-mcp-2");
    expect(kennungAus("x".repeat(40), "", []).length).toBe(30);
    expect(kennungAus("x".repeat(40), "", ["x".repeat(30)])).toHaveLength(30);
  });
});

describe("McpRegistryComponent — Werkzeug fehlt am Server (Paket 11)", () => {
  it("sagt beim Werkzeug, dass der Server es nicht führt", async () => {
    const { el } = await mount([
      {
        ...SERVERS[0],
        tools: ["search_wlo_all", "search_skill"],
        werkzeuge_aus: [],
        werkzeuge_im_katalog: ["search_skill", "search_wlo_all"],
        werkzeuge_fehlen_am_server: ["search_skill"],
      },
      SERVERS[1],
    ]);
    const zeile = el.querySelector('li[data-werkzeug="search_skill"]')!;
    expect(zeile.textContent).toContain("führt der Server derzeit nicht");
    const andere = el.querySelector('li[data-werkzeug="search_wlo_all"]')!;
    expect(andere.textContent).not.toContain("führt der Server derzeit nicht");
  });
});
