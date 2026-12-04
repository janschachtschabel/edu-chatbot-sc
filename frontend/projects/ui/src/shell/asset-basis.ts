/**
 * Basis für Nicht-API-Ressourcen des Widgets (Paket BA-4): OAuth-Rückkehrseite, nachgeladene
 * Modul-Bündel, Logo. Sie werden ohne Kopfzeilen geladen (Skript-Tag, Fenster) und kämen hinter dem
 * b-api-Dienste-Proxy ohne Frontend-Schlüssel nicht durch — deshalb das Attribut `asset-url` mit dem
 * direkten Host. Ohne `asset-url` gilt `api-url`, also alles wie bisher.
 */
export function assetBasis(assetUrl: string, apiUrl: string): string {
  return (assetUrl || '').trim() || apiUrl;
}
