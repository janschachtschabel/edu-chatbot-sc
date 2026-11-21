// @vitest-environment jsdom
import { provideZonelessChangeDetection } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { describe, expect, it } from "vitest";

import type { AblaufZeile } from "../core/ablauf-api.service";
import { STUDIO_LOCALE_STORAGE_KEY, StudioLanguageService } from "../i18n/studio-language.service";
import { ablaufZusatz } from "./ablauf-notiz";

/**
 * Paket F (Plan 2026-11-20): die Liste der Abläufe sagt je Ablauf in Worten, wodurch er startet
 * („Startet durch: …“) und was er verwendet („Verwendet: …“) — an/aus als Etikett, nicht als Farbe.
 */
function zeile(id: string, mehr: Partial<AblaufZeile> = {}): AblaufZeile {
  return { key: `06-ablaeufe/${id}`, id, titel: { de: id.toUpperCase() }, aktiv: true,
           ausloeser: [], module: [], befunde: 0, lesbar: true, ...mehr };
}

function zusatz(z: AblaufZeile, sprache = "de") {
  TestBed.resetTestingModule();
  sessionStorage.setItem(STUDIO_LOCALE_STORAGE_KEY, sprache);
  TestBed.configureTestingModule({ providers: [provideZonelessChangeDetection()] });
  const lang = TestBed.inject(StudioLanguageService);
  return ablaufZusatz(z, lang.t, lang.plural);
}

describe("ablaufZusatz — „Startet durch“ (Paket F)", () => {
  it("nennt jeden Auslöser in Worten, mit Zahl und Beispiel der Wendungen", () => {
    const z = zusatz(zeile("fuehrung", {
      ausloeser: ["knopf", "text", "agent", "modul", "extern", "seite"],
      wendungen: 12, wendung_beispiel: "zeig mir die Seite", seiten_muster: 3,
      start_module: ["ui_upload"], tour_chip: true, tour_stand: "ersetzt",
    }));
    expect(z.badge).toBe("an");
    expect(z.zeilen?.[0]).toBe(
      "Startet durch: Knopf · Tour-Chip (ersetzt die eingebaute Tour) · "
      + "getippt (12 Wendungen, z. B. „zeig mir die Seite“) · KI schlägt vor · "
      + "Modul-Antwort (ui_upload) · Gastseite · Seite (3 Muster)");
  });

  it("eine einzige Wendung steht selbst da, ohne „z. B.“", () => {
    expect(zusatz(zeile("a", { ausloeser: ["text"], wendungen: 1, wendung_beispiel: "zeig" })).zeilen?.[0])
      .toBe("Startet durch: getippt („zeig“)");
  });

  it("ein Text-Auslöser ohne Wendung sagt es", () => {
    expect(zusatz(zeile("a", { ausloeser: ["text"] })).zeilen?.[0])
      .toBe("Startet durch: getippt (keine Wendung eingetragen)");
  });

  it("R2-a: der Direktstart der KI steht als Text da", () => {
    expect(zusatz(zeile("a", { ausloeser: ["knopf", "agent"], direkt: true })).zeilen?.[0])
      .toBe("Startet durch: Knopf · KI startet direkt");
  });

  it("eine unbekannte Art steht mit ihrem Namen da, ein Modul-Auslöser ohne Modul ohne Klammer", () => {
    expect(zusatz(zeile("a", { ausloeser: ["neu", "modul"] })).zeilen?.[0])
      .toBe("Startet durch: neu · Modul-Antwort");
  });

  it("aus steht als Etikett und im Satz — die eingerichteten Auslöser bleiben lesbar", () => {
    const z = zusatz(zeile("a", { aktiv: false, ausloeser: ["extern", "seite"], seiten_muster: 1 }));
    expect(z.badge).toBe("aus");
    expect(z.zeilen?.[0]).toBe("Startet nicht (aus) – eingerichtet: Gastseite · Seite (1 Muster)");
    expect(zusatz(zeile("a", { aktiv: false })).zeilen?.[0]).toBe("Startet nicht (aus)");
  });

  it("an, aber ohne Auslöser: startet durch nichts", () => {
    expect(zusatz(zeile("a")).zeilen?.[0]).toBe("Startet durch: nichts (kein Auslöser eingerichtet)");
  });

  it("der Tour-Chip sagt, welche Führung gilt", () => {
    const mit = (mehr: Partial<AblaufZeile>) =>
      zusatz(zeile("f", { ausloeser: ["knopf"], tour_chip: true, ...mehr })).zeilen?.[0];
    expect(mit({ tour_stand: "ersetzt" }))
      .toBe("Startet durch: Knopf · Tour-Chip (ersetzt die eingebaute Tour)");
    expect(mit({ tour_stand: "eingebaut" }))
      .toBe("Startet durch: Knopf · Tour-Chip (eingebaute Tour gilt: Ablauf nicht startbar)");
    // Review F/G (F8): der Chip gehört dem ersten aktiven Ablauf — auch wenn der nicht startet
    expect(mit({ tour_stand: "anderer" }))
      .toBe("Startet durch: Knopf · Tour-Chip (ein früherer Ablauf mit Tour-Chip geht vor)");
    // aus: die eingebaute Tour gilt — der Zusatz behauptete sonst das Gegenteil
    expect(mit({ aktiv: false, tour_stand: "eingebaut" }))
      .toBe("Startet nicht (aus) – eingerichtet: Knopf · Tour-Chip (eingebaute Tour gilt: Ablauf aus)");
    // ohne Knopf steht der Chip vorn
    expect(zusatz(zeile("f", { ausloeser: ["text"], wendungen: 1, wendung_beispiel: "tour",
                               tour_chip: true, tour_stand: "eingebaut" })).zeilen?.[0])
      .toBe("Startet durch: Tour-Chip (eingebaute Tour gilt: Ablauf nicht startbar) · getippt („tour“)");
  });

  it("Review F/G: Anmeldung, ausgeschaltete Tour und ein ausgeschalteter Ablauf stehen richtig da", () => {
    const mit = (mehr: Partial<AblaufZeile>, sprache = "de") =>
      zusatz(zeile("f", { ausloeser: ["knopf"], tour_chip: true, ...mehr }), sprache).zeilen?.[0];
    // F6: mit Voraussetzung „Anmeldung“ ersetzt der Ablauf die Tour nur für Angemeldete
    expect(mit({ tour_stand: "nur_angemeldet" }))
      .toBe("Startet durch: Knopf · Tour-Chip (ersetzt die eingebaute Tour nur für Angemeldete)");
    expect(mit({ tour_stand: "nur_angemeldet" }, "en"))
      .toBe("Started by: button · tour chip (replaces the built-in tour only for signed-in people)");
    // F7: ist die Web-Tour aus, gilt sie nicht — dann ist keine Führung aktiv
    expect(mit({ tour_stand: "keine" }))
      .toBe("Startet durch: Knopf · Tour-Chip (keine Führung aktiv: Ablauf nicht startbar)");
    expect(mit({ aktiv: false, tour_stand: "keine" }))
      .toBe("Startet nicht (aus) – eingerichtet: Knopf · Tour-Chip (keine Führung aktiv: Ablauf aus)");
    expect(mit({ tour_stand: "keine" }, "en"))
      .toBe("Started by: button · tour chip (no guide active: workflow cannot start)");
    expect(mit({ aktiv: false, tour_stand: "keine" }, "en"))
      .toBe("Does not start (off) – set up: button · tour chip (no guide active: workflow off)");
    // F8: aus, und ein anderer Ablauf hält den Chip — kein „geht vor“, was gilt, steht dort
    expect(mit({ aktiv: false, tour_stand: "aus" }))
      .toBe("Startet nicht (aus) – eingerichtet: Knopf · Tour-Chip");
    expect(mit({ tour_stand: "anderer" }, "en"))
      .toBe("Started by: button · tour chip (an earlier workflow with the tour chip takes precedence)");
    // ein Stand, den dieses Studio noch nicht kennt: der Chip steht ohne Behauptung da
    expect(mit({ tour_stand: "neu" })).toBe("Startet durch: Knopf · Tour-Chip");
  });

  it("Befunde stehen vor dem Satz — sie lesen sich sonst wie ein Auslöser", () => {
    expect(zusatz(zeile("a", { ausloeser: ["knopf"], befunde: 1 })).zeilen?.[0])
      .toBe("1 Befund · Startet durch: Knopf");
    expect(zusatz(zeile("a", { aktiv: false, befunde: 2 })).zeilen?.[0])
      .toBe("2 Befunde · Startet nicht (aus)");
  });

  it("ein unlesbares Dokument sagt nur das — ohne Etikett und ohne zweite Zeile", () => {
    expect(zusatz(zeile("kaputt", { lesbar: false, aktiv: false })))
      .toEqual({ note: "kaputt", zeilen: ["passt nicht zum Modell — öffnen und reparieren"] });
  });

  it("Listenlayout: die Kennung steht allein als Zusatz, die Sätze sind Fließzeilen", () => {
    const z = zusatz(zeile("a", { ausloeser: ["knopf"], werkzeuge: ["x"] }));
    expect(z).toEqual({ badge: "an", note: "a", zeilen: ["Startet durch: Knopf", "Verwendet: 1 Werkzeug"] });
    // ohne „Verwendet“ nur eine Zeile
    expect(zusatz(zeile("a", { ausloeser: ["knopf"] })).zeilen).toEqual(["Startet durch: Knopf"]);
  });

  it("folgt der Sprache", () => {
    const z = zusatz(zeile("f", {
      ausloeser: ["knopf", "text", "agent", "seite"], wendungen: 2, wendung_beispiel: "show me",
      seiten_muster: 1, tour_chip: true, tour_stand: "ersetzt",
    }), "en");
    expect(z.badge).toBe("on");
    expect(z.zeilen?.[0]).toBe(
      "Started by: button · tour chip (replaces the built-in tour) · "
      + "typed (2 phrases, e.g. “show me”) · AI suggests · page (1 pattern)");
  });
});

describe("ablaufZusatz — „Verwendet“ (Paket F)", () => {
  it("zählt Kestra-Flows, Werkzeuge und UI-Module; die Module mit Namen (die Suche findet sie)", () => {
    const z = zusatz(zeile("a", {
      werkzeuge: ["search_wlo_all", "get_collection_overview", "metadaten_lesen"],
      ui_module: ["ui_upload", "ui_strukturentwurf"],
      flows: ["edusharing.chatbot/node-metadata-write"], flow_schreibt: true,
    }));
    expect(z.zeilen?.[1]).toBe(
      "Verwendet: 1 Kestra-Flow (schreibt ins Repository) · 3 Werkzeuge · "
      + "2 UI-Module (ui_upload, ui_strukturentwurf)");
  });

  it("ohne schreibenden Flow fehlt der Zusatz; Einzahl und Mehrzahl stimmen", () => {
    expect(zusatz(zeile("a", { werkzeuge: ["x"], ui_module: ["ui_upload"], flows: ["a/b", "a/c"] })).zeilen?.[1])
      .toBe("Verwendet: 2 Kestra-Flows · 1 Werkzeug · 1 UI-Modul (ui_upload)");
  });

  // Review F/G (F12): gezählt sind alle Flows — „schreibt“ gilt nicht für jeden
  it("mehrere Flows, von denen einer schreibt: „mindestens einer“", () => {
    const z = zeile("a", { flows: ["a/b", "a/c"], flow_schreibt: true });
    expect(zusatz(z).zeilen?.[1])
      .toBe("Verwendet: 2 Kestra-Flows (mindestens einer schreibt ins Repository)");
    expect(zusatz(z, "en").zeilen?.[1])
      .toBe("Uses: 2 Kestra flows (at least one writes to the repository)");
  });

  it("verwendet der Ablauf nichts davon, steht keine zweite Zeile da", () => {
    expect(zusatz(zeile("a", { ausloeser: ["knopf"] })).zeilen?.[1]).toBeUndefined();
  });

  it("steht auch bei einem ausgeschalteten Ablauf", () => {
    expect(zusatz(zeile("a", { aktiv: false, werkzeuge: ["x"] })).zeilen?.[1]).toBe("Verwendet: 1 Werkzeug");
  });

  it("folgt der Sprache", () => {
    expect(zusatz(zeile("a", { werkzeuge: ["x", "y"], ui_module: ["ui_upload"],
                               flows: ["a/b"], flow_schreibt: true }), "en").zeilen?.[1])
      .toBe("Uses: 1 Kestra flow (writes to the repository) · 2 tools · 1 UI module (ui_upload)");
  });
});
