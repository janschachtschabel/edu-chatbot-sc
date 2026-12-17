# 2026-12-17 – Themenbaum-Entwurf: Baum zuerst, Bearbeiten zugeklappt

Branch `themenbaum-gestaltung`. Anlass: Rückmeldung zum UI-Modul „Strukturentwurf“ (Themenbaum-Entwurf im
Widget). In der Seitenleiste (~460 px, das Modul ist dort rund 330 px breit) nahmen die Vorgaben oben und
der immer offene Bearbeitungsbereich unten rund zwei Bildschirmhöhen ein; der Baum war nur ein Streifen.

**Was neu ist**

- **Reihenfolge:** Kopf (Herkunft, Titel, Zahl der Knoten) → „Alles aufklappen“ und Baum → Umbau-Leiste →
  zugeklappte Bereiche („Knoten bearbeiten“, „Vorgaben für alle Knoten“, nicht zugeordnete Inhalte,
  „Hinweise zur Struktur“) → Übernehmen/Herunterladen.
- **Umbau-Leiste:** eine Zeile direkt unter dem Baum, bezogen auf den markierten Knoten. „Unterknoten“
  und „Knoten danach“ mit Symbol (└+ bzw. +) und Wort, sobald das Modul breit genug ist (ab ~520 px);
  Hoch, Runter, Einrücken, Ausrücken, Löschen, Rückgängig als Symbolknöpfe. Jeder Knopf hat seinen Namen
  (`aria-label`) und zeigt ihn als kleinen Hinweis bei Hover und Tastaturfokus (Esc blendet ihn aus).
  Knöpfe 24–32 px je nach Breite, auch bei 320 px und 200 % Zoom in einer Zeile; von rechts nach links
  gespiegelt. Symbole als Daten (Material Symbols, Ast-Plus eigene Zeichnung), kein Netz, kein Font.
- **„Knoten bearbeiten: <Titel>“:** zugeklappt unter der Leiste, folgt der Auswahl; einmal aufgeklappt
  bleibt es offen. Innen Titel, Kurztitel, Beschreibung, Schlagworte, darunter zugeklappt „Fach,
  Bildungsstufe, Zielgruppe: wie oben“ (bzw. „eigene Wahl bei …“). Nach „Unterknoten“/„Knoten danach“
  und mit F2 klappt es auf, der Fokus geht ins Titelfeld.
- **„Vorgaben für alle Knoten: …“:** ein zugeklappter Bereich mit Zusammenfassung („Physik ·
  Sekundarstufe I“, bei vielen Werten „Physik, Chemie +2“, ohne Werte „keine“); aufgeklappt die drei
  Felder wie bisher.
- Unverändert: Funktionen, Tasten im Baum, Ereignisse, Antwortformat; nach „Übernehmen“ (nur lesend)
  keine Bearbeiten-Elemente.

**Tests:** Unit (`ui-strukturentwurf.element.spec.ts`, neuer Block „Gestaltung 2026-12-17“) und
`e2e/strukturentwurf.spec.ts`: Reihenfolge, Bereiche ab Werk zu, Bearbeiten folgt der Auswahl und bleibt
offen, Zusammenfassung der Vorgaben, Leiste einzeilig bei 320/460/1100 px, 200 % Zoom und rtl,
Hinweis bei Tastaturfokus und Hover (im Modul, Kontrast ≥ 4,5:1 im dunklen Schema), Tastatur-Durchlauf.
Bestehende E2E klappen die Bereiche vor dem Zugriff auf.

**Deploy:** Widget-Bundle neu bauen (Modulstil `ui-strukturentwurf.stil.generated.ts` erzeugt). Modul
24,5 kB gzip (Grenze 30 kB).

## Review-Befunde (unabhängiges Review, 0 CRITICAL/MAJOR)

- **Esc und Hinweise (WCAG 1.4.13):** Esc blendet nur einen wirklich sichtbaren Hinweis aus — bei Hover
  oder Tastaturfokus. Ein Knopf, der nach einem Mausklick den Fokus per Skript bekam, zeigt keinen Hinweis;
  dort schließt Esc wie bisher das Widget. Chrome setzt `:focus-visible` bei jedem Tastendruck, darum merkt
  sich der Knopf beim Fokussieren, ob es ein Tastaturfokus war (`data-tastatur`). Ein Hover-Hinweis lässt
  sich auch dann ausblenden, wenn der Fokus woanders liegt (Fenster-Hörer im Einfangen). Im Feld hat dessen
  Esc Vorrang, Esc auf der Gastseite bleibt ihr. Ein breiter Hinzufügen-Knopf (mit Wort, ohne Hinweis)
  lässt Esc durch.
- **Strg+Z** wirkt auch mit dem Fokus in der Leiste (nach „Löschen“ steht er auf dem Knopf, die Ansage nennt
  Strg+Z); der Fokus bleibt am Knopf.
- **Gruppenname der Leiste** „Umbauen: <Titel>“ / „Restructure: <Titel>“ (vorher „Bearbeiten: …“, klang
  wie „Knoten bearbeiten“).
- **Zusammenfassung der Vorgaben** kürzt je Feld mit „ · “ („Physik · Sekundarstufe I +1“); die Werte
  stehen isoliert in `<bdi>`.
- **Ohne Container-Abfragen** feste 32 px große Knöpfe (die Zeile bricht dann notfalls um); die
  breitenabhängige Größe nur unter `@supports (container-type: inline-size)`.
- **Fokus** auf den Zusammenfassungen „Hinweise zur Struktur“ und „Nicht zugeordnet“/„Inhalte dieses
  Knotens“ übersteht das Neuzeichnen (`data-fokus`).
- Tests: E2E Mausklick → Esc schließt, Hover-Hinweis bei Fokus im Eingabefeld, breiter Hinzufügen-Knopf;
  Unit Strg+Z in der Leiste, Vorgabe ändern/Rückgängig bei offenem Bereich, Fokus bei neuem Kontext.
