# Bäume: gleiche Pfeile, klarere Bedienung im Themenbaum-Entwurf (2026-12-25)

Rückmeldung nach 0.9.3, mit Bildschirmfotos.

## Pfeile (alle Bäume: Sammlungsbaum, Entwurf, Strukturabgleich, Upload)

- Alle Äste sind gleich lang. Was sich aufklappen lässt, trägt dahinter das Zeichen ›, ein Blatt nur den Pfeil.
  Vorher reichte der Pfeil beim Blatt bis zum Titel, beim aufklappbaren Thema nur bis zum Zeichen.
- Titel stehen an derselben Stelle wie zuvor. Regeln in `_baum/_linien.scss` (ohne die Zusätze „offen“/„zu“).
- Sammlungsbaum: Linien und Pfeile stehen sofort. Seit #138 waren sie verborgen, bis feststand, welche Unterthemen
  selbst welche haben (ein eigener Abruf, denn edu-sharing liefert je Abruf zwei Ebenen) — das sah aus, als
  baue sich der Baum langsam auf. Jetzt wartet nur das Zeichen ›.

## Themenbaum-Entwurf

- „Unterknoten“ und „Auf gleicher Ebene“ (vorher „Knoten danach“) zeigen ihr Wort immer. Schmal standen dort nur
  Symbole; das „+“ (gleiche Ebene) wurde für „Unterknoten“ gehalten.
- „Knoten bearbeiten“ endet mit „Fertig“ (zurück in den Baum) und sagt, dass Änderungen sofort gelten.
- „Übernehmen“ heißt „Ganzen Entwurf übernehmen“; Hinweis und Statuszeile sagen, dass sich der Entwurf danach hier
  nicht mehr ändern lässt.
- Geht ein Schritt nicht (etwa eine fünfte Ebene), steht der Grund sichtbar unter der Leiste. Bisher hörten ihn nur
  Vorleser.

- Der eingeblendete Name eines Symbols steht jetzt unter dem Knopf und fängt keine Klicks ab. Über dem Knopf läge er
  auf den Hinzufügen-Knöpfen (Review: ein Klick dort konnte den Knoten löschen).

## Deploy

Neues Image (Backend und Widget), Seite einmal hart neu laden. Keine Migration, keine Seeds.
