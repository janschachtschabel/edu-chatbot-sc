/**
 * Text nach Codepunkten kürzen (Review UE-E, Befund 4). `slice(0, n)` zählt UTF-16-Einheiten und halbiert ein
 * Emoji an der Grenze; das halbe Zeichen lässt sich im Backend nicht speichern (JSONB). Codepunkte zählen auch
 * Python und JSON Schema (`maxLength`).
 */
export const kuerze = (text: string, zeichen: number): string => [...text].slice(0, zeichen).join('');
