/**
 * The JSON-Schema subset the config areas actually emit.
 *
 * Measured 2026-07-25 over all 32 distinct area models: only `$defs`/`$ref`
 * (26 models), `anyOf` (11, always a `X | None` union), arrays, objects and
 * `additionalProperties` occur. `oneOf`, `allOf`, `const`, `discriminator`,
 * `patternProperties`, `prefixItems` and `if/then` still do not — which is why
 * this project renders schemas itself instead of pulling in a general
 * JSON-Schema form library (9-3).
 *
 * Re-measured 2026-08-11 with `01-base/pricing` (K3): `minimum` joins the set,
 * emitted by that area's `ge=0` price fields.
 *
 * Nachgemessen 2026-08-13 (S3), nachdem die Fixture neu erzeugt wurde: die
 * Aussage „kein `enum`" stimmte nicht mehr. `01-base/engine` deklariert
 * `mode` und `agent.write_mode` als `Literal` (A0–A6, 2026-08-12) und
 * `01-base/pricing` die Währung mit einem `pattern`; beides kam nach der
 * letzten Messung dazu und blieb unbemerkt, weil die Fixture seither nicht
 * neu erzeugt worden war. Der Umschalter Muster/Agent stand deshalb als
 * FREITEXTFELD im Formular. `enum` rendert seit S3 als Auswahlfeld.
 *
 * `maximum` und `pattern` liest der Mapper NICHT: der Server weist eine
 * Verletzung auf PUT zurück, und dort gehört die Prüfung hin. Sie stehen hier
 * nur, damit der Typ ehrlich beschreibt, was wirklich ausgeliefert wird.
 * Ebenso `maxLength` und `maxItems` (Paket 4, D8: die Deckel der zusätzlichen
 * Krisen- und PII-Begriffe in `01-base/safety-config`).
 *
 * Dazu kommen mit S2 `x-choices` und `x-catalog`. Sie sind KEIN
 * JSON-Schema-Vokabular, sondern eine Erweiterung dieses Projekts — daher der
 * `x-`-Präfix. Unterschied zu `enum`: ein `enum` entsteht aus einem `Literal`
 * und ist damit zugleich eine Speichersperre; `x-choices` zeichnet einen
 * Vorrat aus, ohne einen Bestandswert außerhalb davon unspeicherbar zu machen
 * (Begründung in `config_models/_shared.py`). Für die Bedienung sind beide
 * dasselbe: ein Auswahlfeld.
 *
 * Fields outside this set are simply absent from the type; the mapper falls
 * back to a `raw` field rather than guessing, so an unforeseen shape degrades
 * to "edit it in the YAML tab" instead of silently dropping data.
 */
export interface JsonSchema {
  readonly $ref?: string;
  readonly $defs?: Readonly<Record<string, JsonSchema>>;
  readonly type?: string;
  readonly title?: string;
  readonly description?: string;
  readonly default?: unknown;
  readonly properties?: Readonly<Record<string, JsonSchema>>;
  readonly required?: readonly string[];
  readonly items?: JsonSchema;
  readonly additionalProperties?: JsonSchema | boolean;
  readonly anyOf?: readonly JsonSchema[];
  readonly minimum?: number;
  readonly maximum?: number;
  readonly pattern?: string;
  readonly maxLength?: number;
  /** AS-1: z. B. der Name eines Testfalls — der Server prüft es, das Formular trägt es nur. */
  readonly minLength?: number;
  readonly maxItems?: number;
  /** Aus einem `Literal` im Modell — geschlossen UND vom Server erzwungen. */
  readonly enum?: readonly string[];
  /** Geschlossener Wertevorrat ohne Speichersperre -> ebenfalls Auswahlfeld. */
  readonly 'x-choices'?: readonly string[];
  /** Name eines Katalogs aus `GET /api/config/choices` -> Vorschlagsliste. */
  readonly 'x-catalog'?: string;
  /** Paket C (Plan 2026-11-20, `Catalog(…, fest=True)`): der Katalog ist GESCHLOSSEN -> eine echte
   *  Auswahl statt eines Textfelds mit Vorschlägen. Keine Speichersperre: ein Bestandswert außerhalb
   *  bleibt sichtbar und markiert, was nicht geht, sagt die Prüfung des Servers. */
  readonly 'x-catalog-fest'?: boolean;
  /** An einer Liste (ST-2i): das Nachbarfeld, das EINEN ihrer Einträge
   *  hervorhebt (`tour_reply`) -> ein Radio je Zeile. */
  readonly 'x-marker'?: string;
  /** An einem begrenzten Zahlfeld (ST-2h): `slider` -> Schieberegler. */
  readonly 'x-widget'?: string;
  /** Schrittweite des Reglers. */
  readonly 'x-step'?: number;
  /** Schwellen, an denen der Wert seine Wirkung ändert -> Zonen des Reglers. */
  readonly 'x-thresholds'?: readonly number[];
  /** Der Code setzt den Wert fest (ST-6) -> gesperrt, „fest aktiv". */
  readonly 'x-fixed'?: boolean;
  /** Der Inhalt des Bereichs (ST-4) -> sein Abschnitt steht vorn und offen. */
  readonly 'x-primary'?: boolean;
  /** Paket 4c, B2 (`Vorgabe()`): bei dieser Liste heißt `null` „es gilt die Vorgabe“. */
  readonly 'x-vorgabe'?: boolean;
  /** Paket K2c-1 (`NurBei()`): das Feld gilt nur, wenn das Nachbarfeld `feld` einen der `werte`
   *  trägt (ein Schritt zeigt die Felder seines Typs). Das Ausblenden folgt in K2c-2. */
  readonly 'x-nur-bei'?: { readonly feld: string; readonly werte: readonly string[] };
  /** Paket E (Plan 2026-11-20): eine Map Sprache → Text (`dict[str, str]`) -> feste Zeilen Deutsch
   *  und Englisch statt freier Schlüssel. Seit Paket C tragen die Modelle sie (`Sprachen()`,
   *  Wächter `tests/test_config_sprachen_hint.py`). */
  readonly 'x-sprachen'?: boolean;
}
