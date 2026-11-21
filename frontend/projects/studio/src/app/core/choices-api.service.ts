/**
 * Die Kataloge, aus denen ein Formularfeld seine Vorschläge zieht (S4).
 *
 * Gehalten statt bei jedem Feld geholt: ein Bereichs-Formular hat leicht ein
 * Dutzend Katalog-Felder, und alle zeigen auf dieselben sieben Listen. Der
 * erste Abruf gilt für die ganze Sitzung; ein zweiter Aufruf von `prime()`
 * hängt sich an den laufenden an, statt einen weiteren zu starten.
 *
 * Ein Fehlschlag ist kein Fehlerzustand der Oberfläche: ohne Kataloge bleibt
 * das Feld ein normales Textfeld, so wie vor S3. Er wird deshalb geschluckt und
 * nirgends festgehalten — ein Formular soll nicht daran scheitern, dass eine
 * Bedienhilfe nicht kam, und ein Merker, den niemand liest, ist nur Ballast.
 */
import { Injectable, inject, signal } from '@angular/core';

import { StudioApi } from './studio-api.service';

export interface ChoiceEntry {
  readonly value: string;
  /** Die fertige (deutsche) Beschriftung des Servers — der Rückfall, wo `titel` und `art` fehlen. */
  readonly label: string;
  /** Bereichsschlüssel für den Sprung ins Formular; leer = keine eigene Seite. */
  readonly area: string;
  /**
   * Review Studio, Befund 9 (Plan 2026-11-20): die Angaben einzeln, damit das Studio die
   * Beschriftung je Sprache setzt (`katalog-label.ts`) und Werkzeuge gruppiert. Fehlen an Katalogen,
   * die nur Wert und Beschriftung haben (Muster, Personas …).
   */
  readonly art?: 'dienst' | 'lesend' | 'schreibend' | 'modul' | 'flow';
  /** Der Eintrag schreibt ins Repository (ein Flow, ein schreibendes Werkzeug). */
  readonly schreibt?: boolean;
  /** Der Titel je Sprache (ein UI-Modul, der kurze Name eines Flows). */
  readonly titel?: Readonly<Record<string, string>>;
}

export type ChoiceCatalogs = Readonly<Record<string, readonly ChoiceEntry[]>>;

@Injectable({ providedIn: 'root' })
export class ChoicesApi {
  private readonly api = inject(StudioApi);
  private readonly loaded = signal<ChoiceCatalogs>({});
  private inFlight: Promise<void> | null = null;
  /** Review 12.11., Befund 10: nur die Antwort des jüngsten Abrufs zählt. */
  private generation = 0;

  /** Leer, solange nichts geladen ist — nie `undefined`. */
  readonly catalogs = this.loaded.asReadonly();

  /** Holt die Kataloge einmal. Mehrfach zu rufen ist erlaubt und billig. */
  prime(): Promise<void> {
    const meine = this.generation;
    this.inFlight ??= this.api
      .get<ChoiceCatalogs>('/config/choices')
      .then((katalog) => {
        if (meine === this.generation) this.loaded.set(katalog);
      })
      .catch(() => {
        // Bewusst still: das Feld fällt auf Freitext zurück, und ein Formular
        // mit einer roten Meldung über eine fehlende Vorschlagsliste wäre
        // lauter als der Schaden.
        // ein späterer Versuch darf es nochmal probieren — nicht, wenn längst ein neuerer läuft
        // (Review TW-6, Befund 9)
        if (meine === this.generation) this.inFlight = null;
      });
    return this.inFlight;
  }

  /**
   * Neu holen, etwa nach dem Speichern eines Bereichs, aus dem ein Katalog entsteht (Review KF,
   * Befund 6: eine eben freigegebene Kestra-Flow-Freigabe fehlte sonst bis zum Neuladen im Feld
   * „Flow“). Die alten Vorschläge bleiben stehen, bis die neuen da sind.
   */
  neuLaden(): Promise<void> {
    this.generation += 1;
    this.inFlight = null;
    return this.prime();
  }

  entries(catalog: string | undefined): readonly ChoiceEntry[] {
    return catalog ? (this.catalogs()[catalog] ?? []) : [];
  }

  /**
   * Die Einträge eines Katalogs — `null`, solange er nicht geladen ist (Review Studio, Befund 3).
   * `entries` gibt in beiden Fällen `[]`; ein geschlossenes Feld muss aber unterscheiden, ob es
   * nichts zu wählen GIBT (geladen und leer) oder ob der Abruf fehlt (dann bleibt es Freitext).
   */
  geladen(catalog: string | undefined): readonly ChoiceEntry[] | null {
    return catalog ? (this.catalogs()[catalog] ?? null) : null;
  }

  /** Der Bereichsschlüssel zu einem Wert, oder `''` wenn es keinen gibt. */
  areaFor(catalog: string | undefined, value: string): string {
    return this.entries(catalog).find((e) => e.value === value)?.area ?? '';
  }
}
