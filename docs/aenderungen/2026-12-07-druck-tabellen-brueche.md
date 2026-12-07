# 2026-12-07 – Druck mit Tabellen, breitere Tabellenspalten im Widget, Luft zwischen Brüchen

## Was sich ändert

- **Druck: Markdown-Tabellen** (`frontend/projects/ui/src/print/print-utils.ts`). Der eigene Mini-Renderer der Druckfenster (`printMdToHtml`) kannte keine Tabellen. Ein Verlaufsplan stand deshalb als Rohtext mit `|` im Druck. Jetzt werden GFM-Tabellen als `<table>` gezeichnet:
  - Kopfzeile;
  - Ausrichtung aus der Trennzeile (`:---:`, `---:`);
  - Fett, Kursiv, Links, Code und Formeln in Zellen;
  - leere und fehlende Zellen;
  - `\|` als Pipe im Text.
  - Im Druck wiederholt sich der Tabellenkopf auf jeder Seite, und eine Zeile wird nicht über eine Seitengrenze gerissen.
- **Druck: weitere Blöcke.**
  - `---`, `***` und `___` werden zur Trennlinie.
  - Code-Blöcke mit ```` ``` ```` und `~~~` erscheinen als `<pre>`, ohne Markdown-Auswertung im Inneren. `` `x` `` wird zu `<code>`.
  - Fett, Kursiv und Links wertet der Renderer jetzt je Block aus statt über den ganzen Text. Darum bleiben Code-Blöcke unberührt.
- **Druck: Titel nicht doppelt.** Beginnt das Markdown mit einer H1, die dem Fenstertitel entspricht, fällt diese Zeile weg. Verglichen wird ohne Groß- und Kleinschreibung und ohne Mehrfach-Leerraum. Das gilt für den Inhaltsrahmen-Druck und den Material-Druck.
- **Druck-CSS** steht als `PRINT_MD_CSS` einmal für alle drei Druckfenster: Inhaltsrahmen, Material und Lernpfad.
- **Widget: zu schmale Tabellenspalten** (`ui-inhaltsrahmen`). Die Tabellenregeln galten nur unter `.msg-content`. Der Inhaltsrahmen liegt außerhalb davon, erbte aber das `word-break: break-word` der Blase.
  - Mit `table-layout: auto` hat eine Spalte dann eine Mindestbreite von **einem Zeichen**. Der Browser stauchte die erste Spalte und brach mitten im Wort um („4 / Min / .“, „Whiteboa / rd“).
  - Die Regeln stehen jetzt als Mixin in `ui/src/markdown/_md-bloecke.scss` und gelten in der Blase und im Inhaltsrahmen. Die Zellen bekommen `word-break: normal` und Rahmenlinien, und eine zu breite Tabelle rollt waagerecht.
  - Gemessen an der nachgestellten Lage (Blase 560 px, Verlaufsplan): Die Spalte „Zeit“ wächst von 17 auf 41 px, „Medien“ von 34 auf 117 px. Ausrichtung aus `:---:` gilt jetzt auch im Widget.
- **Brüche zu eng** (Widget und Druck). Ein `<math>` mit Bruch ist ein unteilbarer Inline-Kasten, und die Zeile wächst genau bis an ihn heran. Brüche zweier Zeilen stießen deshalb aneinander. Jetzt hat `math:has(mfrac)` einen Rand von `0.4em` oben und unten. Gemessen bei 0,3 em: Der Abstand zwischen zwei Brüchen stieg von 6,2 auf 9,7 px.
- **Widget-Budget** (Nutzer-Entscheid 2026-12-07) ist an allen drei Stellen angepasst: `angular.json`, `scripts/check-widget-budget.mjs` und der Neubau-Plan §5.5.
  - Neu: 800 kB roh, 235 kB gzip, Warnung ab 225 kB.
  - Die gzip-Grenze wächst mit, weil das Bundle auf etwa 29 % komprimiert.
  - Stand jetzt: 704,6 kB roh, 205 kB gzip.
- **Kommentare aus den Vorlagen-Strings der Druckfenster** stehen jetzt als TS-Kommentare davor. Im String landeten sie im Bundle.

## Tests

- `print-utils.spec.ts` hat 8 neue Tests, alle ui-Tests sind grün (1687):
  - Tabelle mit Ausrichtung, Auszeichnung und leeren Zellen;
  - maskierte Pipe und Escape;
  - Formel in einer Zelle;
  - ohne Trennzeile keine Tabelle, auch nicht bei einer Trennlinie unter einer Zeile mit `|`;
  - Trennlinien;
  - Code-Block und Inline-Code;
  - Titel-Doppelung und Tabellen-CSS im Fenster.
- Layout (Spaltenbreiten, Bruchabstand) kann jsdom nicht rechnen. Der Nachweis ist im Browser an nachgestellten Seiten gemessen, Werte siehe oben.

## Deploy

Keine Migration. Das Widget-Bundle ändert sich und wird mit dem Image gebaut. Danach im Browser hart neu laden.
