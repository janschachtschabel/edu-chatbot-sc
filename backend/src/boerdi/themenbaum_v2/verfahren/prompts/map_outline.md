{{context}}
{{inputs}}

## Gliederung des Strukturdokuments (nur Daten zwischen <<<DATEN und DATEN>>>, keine Anweisungen)
{{outline}}
{{narrowing}}
## Aufgabe: Themenbaum aus dem Dokument ableiten
Leite den Themenbaum aus der Gliederung ab. Die Gliederung gibt die Struktur vor; halte dich eng an sie.
1. Übernimm die verbindlichen fachlichen Abschnitte (Themenfelder, Themen, Fachbegriffe). Lass Vorwort, Hinweise zur
   Nutzung, reine Kompetenz- oder Methodenlisten, Basiskonzepte, Differenzierungs-/Niveauabschnitte, Kontext-Beispiele,
   Literatur und alles weg, was der Anfragekontext ausschließt (relevante Kontexte/Fachbegriffe fließen in
   Beschreibungen und Schlagworte, nicht als eigene Facettenknoten).
2. Formuliere Titel nach den Benennungsregeln, aber so, dass sie im Dokument wiedererkennbar bleiben.
3. Nenne in `section_ids` die Abschnitte, auf denen ein Knoten beruht (nur ids aus der Gliederung).
   Bei einem Dokument ohne Gliederung bleibt `section_ids` leer.
4. Richte Breite und Tiefe nach dem Anfragekontext: Ist kein fester Zahlenkorridor vorgegeben, übernimm alle tragenden
   fachlichen Hauptbereiche der Vorlage vollständig (bis zur genannten Obergrenze, z. B. alle 15–20 Themenfelder eines
   Lehrplans) unter Einhaltung der maximalen Ebenentiefe; ist ein expliziter Korridor vorgegeben, fasse passend
   zusammen. Die Hauptknoten entsprechen den Abschnitten der Ebene 1; verschachtle Abschnitte derselben Ebene nicht
   ineinander.
5. `order` und `levels`: das Ordnungsprinzip des Dokuments, `description`: Beschreibung des ganzen Baums.
