# ui_inhaltsrahmen

Zeigt ein fertiges Arbeitsergebnis als gerahmte Box: Verlaufsplan, Unterrichtsreihe,
Arbeitsblatt, Lernpfad, Zeugnis, Brief, Fachtext, Volltext eines Materials oder eine
vorgeschlagene Änderung an WLO. Nachfolger der Dokument-Box (bis U1-b3 `ui/src/inline-doc/`, Paket U1-b),
gleiches Aussehen, gleiche Klassen (`.inline-document*`).

- **Eingabe:** `titel`, `art`, `markdown` (`manifest.json`). `volltext` und `schreib_vorschau`
  setzt nur das System, nie die KI.
- **Kann:** Drucken (Druckansicht, daraus auch PDF) und Herunterladen als Markdown
  (`<titel>.md`, Titel als Überschrift). Beides über den Modul-Host.
- **Schriftgröße:** `kontext().schriftSkala` aus den Anzeige-Regeln
  (`inline_documents.font_size_percent`, 70–100 %).
- **Freigabe-Box (Paket N4):** Mit dem Feld `freigabe` (nur System, `x-nur-system`) zeigt die Box
  die Vorschau eines Kestra-Flows über den MCP: Zahl, überschriebene Felder (beim Metadaten-Flow;
  sonst „Dieser Auftrag schreibt in edu-sharing: {Flow}“), Probleme getrennt, Liste eingeklappt (nach Ordner
  gruppiert, bei mehr als 20 Einträgen Filter und „Weitere zeigen“, je 20; nach
  dem letzten Mal steht der Fokus auf dem ersten neuen Eintrag) und die
  Knöpfe „Freigeben“/„Abbrechen“ (Fähigkeit `auftrag`). Nach der Entscheidung eine Zeile
  „Entscheidung gesendet: …“ (`role="status"`), nach dem nächsten Zug „nicht mehr offen“.
  Scheitert das Senden, öffnet die Shell genau diese Box wieder; ist unklar, ob die Entscheidung ankam
  (Frist, Abbruch, 5xx), sagt der Satz es (`unklar` in der Antwort von `auftrag`). Ein zweiter Klick
  startet nichts doppelt: das Backend löst jede Vorlage nur einmal ein.
  Hilfen: `freigabe.ts`, `freigabe-liste.component.*`.
  Drucken und Herunterladen bleiben auch hier und nach der Entscheidung: Sie geben die Textfassung
  (was überschrieben wird, welche Inhalte), die die Quittung nicht mehr zeigt.
- **Überschriften:** Der Titel ist eine `h3`; die im Text bekommen per `aria-level` die Ebenen darunter. Druck und Datei
  behalten die Ebenen des Markdowns.
- **Langer Titel:** bricht um, Symbol und Knöpfe bleiben an der ersten Zeile.
- **Grenzen:** fragt sonst nichts ab. DOCX-Download kommt später (Entscheid U-F3).
- **Hilfen:** `inhaltsrahmen.ts` — Symbol und Bezeichnung je Art (de/en), Dateiname,
  Inhalt der Markdown-Datei.
