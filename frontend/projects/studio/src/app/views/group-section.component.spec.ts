// @vitest-environment jsdom
import { provideHttpClient, withXhr } from "@angular/common/http";
import {
  HttpTestingController,
  provideHttpClientTesting,
} from "@angular/common/http/testing";
import { provideZonelessChangeDetection } from "@angular/core";
import { ComponentFixture, TestBed } from "@angular/core/testing";
import { provideRouter } from "@angular/router";
import { describe, expect, it } from "vitest";

import { STUDIO_LOCALE_STORAGE_KEY } from "../i18n/studio-language.service";
import { AREA_SCHEMAS } from "../schema-form/area-schemas.fixture";
import type { CuratedSection } from "./curated-views";
import { GroupSectionComponent } from "./group-section.component";

const PATTERNS: CuratedSection = {
  area: "03-patterns",
  kind: "group",
  labelKey: "curated.patterns.patterns.label",
  hintKey: "curated.patterns.patterns.hint",
};

/** Dieselbe Gruppe, aber mit ALTs Reiter-Gliederung (A7). */
const PATTERNS_TABS: CuratedSection = { ...PATTERNS, feature: "pattern-tabs" };

const ELEMENTS = {
  patterns: [
    {
      id: "M01",
      label: "Orientierung",
      file: "03-patterns/m01-orientierung.md",
    },
    { id: "M02", label: "Suche", file: "03-patterns/m02-suche.md" },
  ],
  personas: [
    { id: "lehrkraft", label: "Lehrkraft", file: "04-personas/lehrkraft.md" },
  ],
};

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

/** Die sichtbaren Einträge als „Name · Kennung“ (Paket 6, S1: Liste│Editor). */
function eintraege(el: HTMLElement): string[] {
  return Array.from(el.querySelectorAll(".ol-entry")).map((b) =>
    `${b.querySelector(".ol-title")?.textContent?.trim()} · ${b.querySelector(".ol-note")?.textContent?.trim()}`);
}

interface Harness {
  fixture: ComponentFixture<GroupSectionComponent>;
  el: HTMLElement;
  http: HttpTestingController;
}

async function mount(section: CuratedSection = PATTERNS): Promise<Harness> {
  TestBed.resetTestingModule();
  // jsdom meldet `navigator.language === 'en-US'` (C1-c-Fund); die deutschen
  // Zusagen unten brauchen deshalb die oberste Sprachquelle.
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, "de");
  TestBed.configureTestingModule({
    providers: [
      provideZonelessChangeDetection(),
      provideHttpClient(withXhr()),
      provideHttpClientTesting(),
      provideRouter([]),
    ],
  });
  const fixture = TestBed.createComponent(GroupSectionComponent);
  fixture.componentRef.setInput("section", section);
  fixture.componentRef.setInput("open", true);
  const http = TestBed.inject(HttpTestingController);
  await fixture.whenStable();
  http.expectOne("/studio/api/config/elements").flush(ELEMENTS);
  await tick();
  await fixture.whenStable();
  return { fixture, el: fixture.nativeElement as HTMLElement, http };
}

/**
 * Die Kataloge der Vorschlagslisten abräumen (S4).
 *
 * Sobald ein Muster-Dokument gerendert ist, holt das Formular einmal
 * `/config/choices` — `frontmatter.rag_areas` und `frontmatter.tools` tragen
 * eine Vorschlagsliste. Das ist kein Laden des Dokuments und darf die Zusage
 * „für M02 wurde nichts geladen" nicht kippen; deshalb wird es hier getrennt
 * beantwortet, statt `verify()` nachzugeben.
 *
 * Duldsam (`match` statt `expectOne`): der Dienst hält die Kataloge, also holt
 * sie nur das erste Formular eines Tests.
 */
function settleChoices(http: HttpTestingController): void {
  http.match("/studio/api/config/choices").forEach((req) => req.flush({}));
  // Paket 6, S4: das erste offene Muster holt den Wissens-Katalog für den
  // Hinweis „wirksame Bereiche“ — ebenfalls kein Laden des Dokuments.
  http.match("/studio/api/config/data/05-knowledge/rag-config")
    .forEach((req) => req.flush({ area: "05-knowledge/rag-config", data: {}, type: "yaml" }));
}

/** Answer the schema+data pair for one document of the group. */
function answerDoc(
  http: HttpTestingController,
  key: string,
  data: Record<string, unknown>,
): void {
  http
    .expectOne(`/studio/api/config/schema/${key}`)
    .flush(AREA_SCHEMAS["03-patterns"]);
  http
    .expectOne(`/studio/api/config/data/${key}`)
    .flush({ area: key, data, type: "md" });
}

describe("GroupSectionComponent", () => {
  it("zeigt mit `dokumente` nur diese Dokumente, ohne Anlegen und Löschen (Paket 14, B2)", async () => {
    const { el } = await mount({ ...PATTERNS, dokumente: ["M02"] } as CuratedSection);
    expect(eintraege(el).map((e) => e.split(" · ")[0])).toEqual(["Suche"]);
    // Gezählt wird die Auswahl, nicht die ganze Gruppe — sonst stünde „1 von 2“ ohne Suche.
    expect(el.textContent).toContain("1 Eintrag");
    expect(el.textContent).not.toContain("1 von 2");
    expect(el.querySelector(".gs-new")).toBeNull();
    el.querySelector<HTMLButtonElement>(".ol-entry")!.click();
    await new Promise((r) => setTimeout(r, 0));
    expect(el.querySelector(".gs-actions")).toBeNull();
  });

  it("zeigt mit `felder` / `ohneFelder` nur diesen Ausschnitt des Dokuments (Paket 15)", async () => {
    const ids = (el: HTMLElement) => Array.from(el.querySelectorAll("textarea, input, select"))
      .map((e) => e.id).filter((id) => id.includes("frontmatter") || id.endsWith("body"));
    for (const [ausschnitt, erwartet] of [
      [{ felder: ["body"] }, (i: string[]) => i.length > 0 && i.every((x) => x.endsWith("body"))],
      [{ ohneFelder: ["body"] }, (i: string[]) => i.length > 0 && !i.some((x) => x.endsWith("body"))],
    ] as const) {
      const { el, http, fixture } = await mount({ ...PATTERNS, ...ausschnitt } as CuratedSection);
      el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
      await fixture.whenStable();
      answerDoc(http, "03-patterns/m01-orientierung", { frontmatter: { id: "M01" }, body: "x" });
      settleChoices(http);
      await tick();
      await fixture.whenStable();
      expect(erwartet(ids(el)), JSON.stringify(ausschnitt) + " " + ids(el).join(",")).toBe(true);
    }
  });

  it("bietet den YAML-Austausch nur bei Abläufen an (Plan 2026-12-01)", async () => {
    const { el } = await mount();
    expect(el.querySelector("studio-ablauf-austausch")).toBeNull();
    expect(el.textContent).not.toContain("Als YAML herunterladen");
  });

  it("lists the documents of its group with their labels", async () => {
    const { el } = await mount();
    expect(eintraege(el)).toEqual(["Orientierung · M01", "Suche · M02"]);
  });

  it("hält Liste und Editor, wenn ein Neuladen scheitert (Review PR #51, S1)", async () => {
    const { el, http, fixture } = await mount();
    void fixture.componentInstance.loadList();
    http.expectOne("/studio/api/config/elements")
      .flush({ detail: "weg" }, { status: 500, statusText: "Server Error" });
    await tick();
    await fixture.whenStable();
    expect(eintraege(el)).toEqual(["Orientierung · M01", "Suche · M02"]);
    expect(el.querySelector(".cs-state--error[role=alert]")).not.toBeNull();
    expect(el.querySelector(".cs-state--error button")).not.toBeNull();
  });

  it("reads the other group from the same response", async () => {
    const { el } = await mount({
      area: "04-personas",
      kind: "group",
      labelKey: "curated.dimensionen.personas.label",
      hintKey: "curated.dimensionen.personas.hint",
    });
    expect(eintraege(el)).toEqual(["Lehrkraft · lehrkraft"]);
  });

  it("loads a document when it is picked, addressed by its own key", async () => {
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[1].click();
    await fixture.whenStable();

    answerDoc(http, "03-patterns/m02-suche", {
      frontmatter: { id: "M02" },
      body: "# Suche",
    });
    await tick();
    await fixture.whenStable();
    expect(fixture.componentInstance.editor.doc()).toEqual({
      frontmatter: { id: "M02" },
      body: "# Suche",
    });
  });

  it("refuses to switch documents with unsaved changes", async () => {
    // Switching would silently drop them — the list is not a discard control.
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", {
      frontmatter: {},
      body: "alt",
    });
    await tick();
    await fixture.whenStable();

    fixture.componentInstance.editor.setDoc({ frontmatter: {}, body: "neu" });
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[1].click();
    await fixture.whenStable();

    settleChoices(http);
    http.verify(); // no load for M02
    expect(fixture.componentInstance.selected()).toBe(
      "03-patterns/m01-orientierung",
    );
    expect(el.textContent).toContain("speichern oder verwerfen");
  });

  it("saves the WHOLE document of the selected entry", async () => {
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", {
      frontmatter: { id: "M01" },
      body: "alt",
      eigener_schluessel: 1,
    });
    await tick();
    await fixture.whenStable();

    fixture.componentInstance.editor.setDoc({
      frontmatter: { id: "M01" },
      body: "neu",
      eigener_schluessel: 1,
    });
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-save")?.click();
    await fixture.whenStable();

    const req = http.expectOne(
      "/studio/api/config/data/03-patterns/m01-orientierung",
    );
    expect(req.request.body).toEqual({
      data: { frontmatter: { id: "M01" }, body: "neu", eigener_schluessel: 1 },
    });
  });

  it("creates a new document under a key derived from the name", async () => {
    const { el, http, fixture } = await mount();
    const input = el.querySelector<HTMLInputElement>(".gs-new-name");
    input!.value = "M03 Kuratieren";
    input!.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-new-go")?.click();
    await fixture.whenStable();

    // Paket 6, S1: der Server leitet den Schlüssel ab und baut das Dokument.
    const req = http.expectOne("/studio/api/config/documents");
    expect(req.request.method).toBe("POST");
    expect(req.request.body).toEqual({
      group: "03-patterns", id: "m03-kuratieren", label: "M03 Kuratieren",
    });
    req.flush({ status: "created", key: "03-patterns/m03-kuratieren", version: 1 });
    await tick();
    await fixture.whenStable();
    // the list is re-read so the new entry appears, and the new one is opened
    http.expectOne("/studio/api/config/elements").flush(ELEMENTS);
    await tick();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m03-kuratieren", {
      frontmatter: { id: "m03-kuratieren", label: "M03 Kuratieren" }, body: "",
    });
    await tick();
    await fixture.whenStable();
    expect(fixture.componentInstance.selected()).toBe("03-patterns/m03-kuratieren");
  });

  it("sends the name as it is — the server writes the document, not a YAML text", async () => {
    // Vorher baute das Studio die Frontmatter als Text und musste den Namen
    // quoten (`Kuratieren: schnell` war kein gültiges YAML). Seit Paket 6
    // geht der Name als JSON-Feld zum Server.
    const { el, http, fixture } = await mount();
    const input = el.querySelector<HTMLInputElement>(".gs-new-name");
    input!.value = "Kuratieren: schnell";
    input!.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-new-go")?.click();
    await fixture.whenStable();

    const req = http.expectOne("/studio/api/config/documents");
    expect(req.request.body.label).toBe("Kuratieren: schnell");
    expect(req.request.body.id).toBe("kuratieren-schnell");
  });

  it("refuses to create while the open document has unsaved changes", async () => {
    // Creating switches the selection, which would drop those edits without
    // a word — the same trap as switching entries.
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", {
      frontmatter: {},
      body: "alt",
    });
    await tick();
    await fixture.whenStable();
    fixture.componentInstance.editor.setDoc({ frontmatter: {}, body: "neu" });

    const input = el.querySelector<HTMLInputElement>(".gs-new-name");
    input!.value = "M03 Kuratieren";
    input!.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-new-go")?.click();
    await fixture.whenStable();

    settleChoices(http);
    http.verify(); // nothing written, nothing switched
    expect(fixture.componentInstance.selected()).toBe(
      "03-patterns/m01-orientierung",
    );
    expect(fixture.componentInstance.editor.doc()).toEqual({
      frontmatter: {},
      body: "neu",
    });
  });

  it("clears a refusal notice once something actually happens", async () => {
    // The live region kept announcing "please save first" long after the save.
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", {
      frontmatter: {},
      body: "alt",
    });
    await tick();
    await fixture.whenStable();

    fixture.componentInstance.editor.setDoc({ frontmatter: {}, body: "neu" });
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[1].click(); // refused
    await fixture.whenStable();
    expect(fixture.componentInstance.wechselZu()).not.toBeNull();

    el.querySelector<HTMLButtonElement>(".gs-save")?.click();
    await fixture.whenStable();
    http
      .expectOne("/studio/api/config/data/03-patterns/m01-orientierung")
      .flush({
        area: "03-patterns/m01-orientierung",
        data: { frontmatter: {}, body: "neu" },
        type: "md",
      });
    await tick();
    await fixture.whenStable();

    expect(fixture.componentInstance.notice()).toBe("");
    expect(fixture.componentInstance.wechselZu()).toBeNull();
    expect(el.querySelector(".cs-status")?.textContent?.trim()).toBe(
      "Gespeichert.",
    );
  });

  it("holt nach einem abgewiesenen Speichern die Meldung ins Bild (Rückmeldung 11.11.)", async () => {
    // Die Meldung stand unter den Knöpfen, außer Sicht — der Stand blieb still ungespeichert.
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", { frontmatter: {}, body: "alt" });
    await tick();
    await fixture.whenStable();

    fixture.componentInstance.editor.setDoc({ frontmatter: {}, body: "neu" });
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-save")?.click();
    await fixture.whenStable();
    http.expectOne("/studio/api/config/data/03-patterns/m01-orientierung").flush(
      { detail: "Ablauf nicht ausführbar: Schritt metadaten: Flow nicht freigeschaltet" },
      { status: 400, statusText: "Bad Request" });
    await tick();
    await fixture.whenStable();

    const fehler = el.querySelector<HTMLElement>(".cs-state--error[role=alert]");
    expect(fehler?.textContent).toContain("nicht freigeschaltet");
    expect(document.activeElement).toBe(fehler);
    expect(fixture.componentInstance.editor.verwerfbar()).toBe(true);   // der Entwurf bleibt
  });

  it("fragt beim gesperrten Wechsel an der Liste und wechselt nach „Verwerfen“ (Rückmeldung 11.11.)", async () => {
    // Nach einem abgewiesenen Speichern stand der Hinweis nur unter dem Formular — die Liste
    // reagierte scheinbar nicht mehr.
    const { el, http, fixture } = await mount();
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await fixture.whenStable();
    answerDoc(http, "03-patterns/m01-orientierung", { frontmatter: {}, body: "alt" });
    await tick();
    await fixture.whenStable();

    fixture.componentInstance.editor.setDoc({ frontmatter: {}, body: "neu" });
    el.querySelectorAll<HTMLButtonElement>(".ol-entry")[1].click();
    await fixture.whenStable();
    const frage = el.querySelector<HTMLElement>(".gs-list [role=alert]");
    expect(frage?.textContent).toContain("speichern oder verwerfen");
    const knoepfe = [...(frage?.querySelectorAll<HTMLButtonElement>("button") ?? [])];
    expect(knoepfe.map((k) => k.textContent?.trim())).toEqual(["Verwerfen und wechseln", "Hier bleiben"]);
    // Rückmeldung 11.11. (2): bei gescrollter Liste stand sie außer Sicht — der Fokus holt sie her,
    // auf „Hier bleiben“ (Review 12.11., Befund 2: nie auf die zerstörerische Wahl)
    expect(document.activeElement).toBe(knoepfe[1]);

    knoepfe[0].click();
    await fixture.whenStable();
    settleChoices(http);
    answerDoc(http, "03-patterns/m02-suche", { frontmatter: {}, body: "zwei" });
    await tick();
    await fixture.whenStable();
    expect(fixture.componentInstance.selected()).toBe("03-patterns/m02-suche");
    expect(fixture.componentInstance.editor.verwerfbar()).toBe(false);
    expect(el.querySelector(".gs-list [role=alert]")).toBeNull();
  });

  it("refuses a name that would overwrite an existing document", async () => {
    const { el, http, fixture } = await mount();
    const input = el.querySelector<HTMLInputElement>(".gs-new-name");
    input!.value = "m01 orientierung";
    input!.dispatchEvent(new Event("input"));
    await fixture.whenStable();
    el.querySelector<HTMLButtonElement>(".gs-new-go")?.click();
    await fixture.whenStable();

    http.verify(); // no request — the server would refuse it anyway (409)
    expect(el.textContent).toContain("gibt es schon");
  });
});

// ── A7: Reiter im Pattern-Formular ──────────────────────────────────

/**
 * Beschriftungen der sichtbaren Felder — der Reiter-Schnitt in einem Wort.
 * Skalare stehen in `<label>`, Listen/Gruppen in `<legend>`
 * (`schema-field.component.html`); beides zählt als sichtbares Feld. Seit ST-1
 * steht der Rohschlüssel klein hinter der Katalog-Beschriftung (`.sf-key`) —
 * gezählt wird er, damit der Schnitt am Schlüssel prüfbar bleibt.
 */
function fieldLabels(el: HTMLElement): string[] {
  return Array.from(el.querySelectorAll("label, legend"))
    .map((l) => (
      l.querySelector(".sf-key")?.textContent?.trim()
      ?? l.textContent?.trim().split(/\s+/)[0]
      ?? ""
    ))
    .filter(Boolean);
}

async function mountWithDoc(section: CuratedSection): Promise<Harness> {
  const h = await mount(section);
  h.el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
  await h.fixture.whenStable();
  answerDoc(h.http, "03-patterns/m01-orientierung", {
    frontmatter: { id: "M01", label: "Orientierung", tools: [] },
    body: "# Text",
  });
  await tick();
  await h.fixture.whenStable();
  return h;
}

describe("GroupSectionComponent mit Feld-Reitern", () => {
  it("teilt das Pattern-Formular in ALTs fünf Reiter", async () => {
    const { el } = await mountWithDoc(PATTERNS_TABS);
    const tabs = Array.from(el.querySelectorAll('[role="tab"]')).map((t) =>
      t.textContent?.trim(),
    );
    expect(tabs).toEqual([
      "Identität",
      "Antwort-Form",
      "Tools & Wissen",
      "Slots & Degradation",
      "Anweisungen",
    ]);
  });

  it("zeigt nur die Felder des offenen Reiters", async () => {
    const { el, fixture } = await mountWithDoc(PATTERNS_TABS);
    expect(fieldLabels(el)).toContain("label");
    expect(fieldLabels(el)).not.toContain("tools");

    const tools = Array.from(
      el.querySelectorAll<HTMLButtonElement>('[role="tab"]'),
    ).find((t) => t.textContent?.includes("Tools"))!;
    tools.click();
    await fixture.whenStable();

    expect(fieldLabels(el)).toContain("tools");
    expect(fieldLabels(el)).not.toContain("label");
  });

  it("verbindet Reiter und Feldbereich, wie die Reiterleiste es zusagt", async () => {
    // `#tab-x` steuert `#panel-x` (tab-bar.component.ts) — sonst zeigt die
    // Zusage ins Leere und ein Screenreader findet den Bereich nicht.
    const { el } = await mountWithDoc(PATTERNS_TABS);
    const tab = el.querySelector<HTMLElement>(
      '[role="tab"][aria-selected="true"]',
    )!;
    const panel = el.querySelector<HTMLElement>('[role="tabpanel"]')!;
    expect(panel.id).toBe(tab.getAttribute("aria-controls"));
    expect(panel.getAttribute("aria-labelledby")).toBe(tab.id);
  });

  it("nennt bei einem Feldfehler den Reiter, in dem er steckt", async () => {
    // Ohne den Reiter-Namen suchte man ein gesperrtes Speichern in fünf Reitern.
    // Geprüft wird die Meldung selbst, nicht die Seite: „Tools & Wissen" steht
    // ohnehin in der Reiterleiste — eine Zusicherung auf `el.textContent` wäre
    // immer erfüllt (beim Rot-Grün-Nachweis aufgefallen).
    const { el, fixture } = await mountWithDoc(PATTERNS_TABS);
    fixture.componentInstance.editor.setFieldErrors(["frontmatter.tools"]);
    await fixture.whenStable();

    const blocked = Array.from(el.querySelectorAll('[role="alert"]'))
      .map((p) => p.textContent ?? "")
      .find((text) => text.includes("Nicht speicherbar"));
    expect(blocked).toContain("frontmatter.tools");
    expect(blocked).toContain('Reiter „Tools & Wissen"');
  });

  it("lässt ein Formular ohne das Merkmal ungeteilt", async () => {
    const { el } = await mountWithDoc(PATTERNS);
    expect(el.querySelector('[role="tablist"]')).toBeNull();
    expect(fieldLabels(el)).toEqual(expect.arrayContaining(["label", "tools"]));
  });
});

// ── Paket 4, D5 (externes Audit F14) ──────────────────────────────────────────

async function neuesDokument(h: Harness, name: string): Promise<void> {
  const input = h.el.querySelector<HTMLInputElement>(".gs-new-name");
  input!.value = name;
  input!.dispatchEvent(new Event("input"));
  await h.fixture.whenStable();
  h.el.querySelector<HTMLButtonElement>(".gs-new-go")?.click();
  await h.fixture.whenStable();
}

describe("GroupSectionComponent — Anlegen und Konflikt (Paket 4, D5)", () => {
  it("legt nur an und nimmt die Kennung aus dem ganzen Titel", async () => {
    // „Neue Zielgruppe" und „Neue Lehrkraft" ergaben beide die Kennung `neue`,
    // und das Speichern war ein Upsert: das zweite ersetzte ein Bestehendes.
    const h = await mount();
    await neuesDokument(h, "Neue Zielgruppe");
    // Die Route legt nur an (409, wenn es den Schlüssel schon gibt).
    const req = h.http.expectOne("/studio/api/config/documents");
    expect(req.request.method).toBe("POST");
    expect(req.request.body.id).toBe("neue-zielgruppe");
  });

  it("schreibt die Kennung als Zeichenkette, auch wenn sie wie eine Zahl aussieht", async () => {
    // Prüfer 2026-10-04: YAML 1.1 liest `2024` als Zahl und `no` als
    // Wahrheitswert; das Modell verlangt eine Zeichenkette, und das Anlegen
    // scheiterte mit 422 „passt nicht zum Schema“.
    const h = await mount();
    await neuesDokument(h, "2024");
    const req = h.http.expectOne("/studio/api/config/documents");
    expect(req.request.body.id).toBe("2024");
  });

  it("sagt bei 409, dass es die Kennung schon gibt", async () => {
    // Die Liste im Browser kann veraltet sein — der Server entscheidet.
    const h = await mount();
    await neuesDokument(h, "Neue Zielgruppe");
    h.http.expectOne("/studio/api/config/documents").flush(
      { detail: { message: "x", version: 1, updated_by: "studio-form",
                  updated_at: "2026-10-03T20:41:00+00:00" } },
      { status: 409, statusText: "Conflict" });
    await tick();
    await h.fixture.whenStable();
    expect(h.el.textContent).toContain("gibt es schon");
  });

  it("zeigt nach einem Konflikt beim Speichern den Hinweis und speichert trotzdem", async () => {
    const h = await mount();
    h.el.querySelectorAll<HTMLButtonElement>(".ol-entry")[0].click();
    await h.fixture.whenStable();
    const key = "03-patterns/m01-orientierung";
    h.http.expectOne(`/studio/api/config/schema/${key}`).flush(AREA_SCHEMAS["03-patterns"]);
    h.http.expectOne(`/studio/api/config/data/${key}`).flush({
      area: key, data: { frontmatter: { id: "M01" }, body: "alt" }, type: "md", version: 2,
    });
    await tick();
    await h.fixture.whenStable();
    settleChoices(h.http);
    h.fixture.componentInstance.editor.setDoc({ frontmatter: { id: "M01" }, body: "neu" });
    await h.fixture.whenStable();
    h.el.querySelector<HTMLButtonElement>(".gs-save")?.click();
    await h.fixture.whenStable();
    const erster = h.http.expectOne(`/studio/api/config/data/${key}`);
    expect(erster.request.body.expected_version).toBe(2);
    erster.flush(
      { detail: { message: "x", version: 3, updated_by: "studio-form",
                  updated_at: "2026-10-03T20:41:00+00:00" } },
      { status: 409, statusText: "Conflict" });
    await tick();
    await h.fixture.whenStable();
    expect(h.el.querySelector("studio-save-conflict")?.textContent).toContain("inzwischen");

    const trotzdem = [...h.el.querySelectorAll<HTMLButtonElement>("studio-save-conflict button")]
      .find((b) => b.textContent?.includes("Trotzdem speichern"));
    trotzdem!.click();
    await h.fixture.whenStable();
    expect(h.http.expectOne(`/studio/api/config/data/${key}`).request.body.expected_version)
      .toBe(3);
  });
});
