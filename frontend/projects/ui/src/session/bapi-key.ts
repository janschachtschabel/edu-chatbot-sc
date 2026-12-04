/**
 * Frontend-Schlüssel der b-api (Paket BA-4, Plan 2026-12-04 „Dienste über den b-api-Proxy“).
 *
 * Steht das Widget hinter dem Dienste-Proxy der b-api (`api-url=https://<b-api>/api/v1/proxy/boerdi-chat`),
 * braucht jeder Aufruf an diese Basis den Frontend-Schlüssel. Die b-api nimmt ihn aus dem Browser nur
 * als `Authorization: Bearer …` an (`X-API-KEY` steht nicht in ihrer CORS-Liste, gemessen 04.12.).
 *
 * Der Schlüssel ist öffentlich (er steht im Attribut der Seite) — geschützt wird er durch Rolle und
 * Kostengrenze bei der b-api, nicht hier. Trotzdem: nur im Arbeitsspeicher, nie im Web-Speicher, nie
 * im Log, und NUR an Adressen unter der API-Basis, für die er gesetzt wurde. Die Bindung an die Basis
 * (statt eines Werts für die ganze Seite) hält zwei Widgets auseinander: ein Widget ohne Schlüssel
 * löscht den des anderen nicht, und kein Schlüssel geht an den Host eines anderen Widgets (Review
 * BA-4, MINOR 1). Sitzungstausch (Repository-Host) und MCP (OAuth/Ticket) liegen nie unter der Basis.
 */

/** Obergrenze gegen Unsinn im Attribut; echte Schlüssel sind deutlich kürzer. */
const MAX_LENGTH = 512;
/** Sichtbare ASCII-Zeichen ohne Leerzeichen — kein Zeilenumbruch, also kein Kopfzeilen-Schmuggel. */
const FORM = /^[\x21-\x7e]+$/;

/** API-Basis (ohne Schrägstrich am Ende; `''` = gleiche Herkunft) → Schlüssel. */
const gehalten = new Map<string, string>();

function basisVon(apiUrl: string | null | undefined): string {
  return (apiUrl ?? '').trim().replace(/\/+$/, '');
}

function liegtUnter(url: string, basis: string): boolean {
  if (!basis) return url.startsWith('/') && !url.startsWith('//');
  return url.startsWith(`${basis}/`);
}

/**
 * Den Schlüssel aus dem Attribut `api-key` für die Basis `apiUrl` übernehmen; leer nimmt ihn für
 * diese Basis weg. `false` = Form ungültig (dann gilt für die Basis kein Schlüssel).
 */
export function holdBapiKey(roh: string | null | undefined, apiUrl: string | null | undefined): boolean {
  const basis = basisVon(apiUrl);
  const wert = (roh ?? '').trim();
  if (!wert) {
    gehalten.delete(basis);
    return true;
  }
  if (wert.length > MAX_LENGTH || !FORM.test(wert)) {
    gehalten.delete(basis);
    return false;
  }
  gehalten.set(basis, wert);
  return true;
}

/** Die Kopfzeile für einen Aufruf an `url` — leer, wenn `url` unter keiner Basis mit Schlüssel liegt. */
export function bapiKeyHeaders(url: string): Record<string, string> {
  let treffer = '';
  let laenge = -1;
  for (const [basis, schluessel] of gehalten) {
    if (basis.length > laenge && liegtUnter(url, basis)) {
      treffer = schluessel;
      laenge = basis.length;
    }
  }
  return treffer ? { Authorization: `Bearer ${treffer}` } : {};
}

/** Nur für Tests: alle Schlüssel vergessen. */
export function forgetAllBapiKeysForTest(): void {
  gehalten.clear();
}
