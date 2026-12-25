# Themenbaum aus edu-sharing: Pfeile wie im Entwurf (25.12.2026)

Im Baum „Themen aus edu-sharing“ sahen alle Unterthemen erst aufklappbar aus (Zeichen und kurzer Pfeil). Beim
Anklicken eines Themas ohne Unterthemen verschwand das Zeichen, der Pfeil wurde länger, daneben stand „keine
Unterthemen“ — und es blieb so.

Jetzt prüft das Widget beim Aufklappen still, welche Unterthemen selbst welche haben. Themen ohne Unterthemen
haben gleich den langen Pfeil wie im Themenbaum-Entwurf, nur aufklappbare tragen das Zeichen. Ein Klick ändert
daran nichts mehr.

- Je aufgeklapptem Thema ein Abruf über den vorhandenen Endpunkt `/api/ui/themenbaum/zweig`. Die Titel stehen
  sofort da, Pfeile und Zeichen folgen mit der Antwort (gemessen rund 1 s).
- Scheitert der Abruf oder dauert er über 4 s, verhält sich der Baum wie bisher.

**Deploy:** neues Image (Widget), keine Migration, kein Seeds-Abgleich.
