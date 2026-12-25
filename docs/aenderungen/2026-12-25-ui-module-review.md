# UI-Module: Befunde aus dem Gesamt-Review behoben (25.12.2026)

Review aller neun UI-Module samt Einbettung und Backend durch drei unabhängige Prüfungen und einen
Durchgang im Browser (320 px, dunkel, RTL mit doppelter Schrift). Ergebnis: vier schwere Befunde, keine
kritischen; dazu kleinere.

## Schwere Befunde

- **Antwort ging verloren:** War der Chat beschäftigt, galt die Antwort aus einem Modul als angekommen.
  Jetzt ist die Frage wieder offen, ebenso die übrigen Fragen, die dieser Zug geschlossen hatte.
- **Baum aus der Redaktion:** Die erste erneute Rückgabe an einen Entwurf, der selbst aus der Redaktion
  kam, wurde still verworfen. Server und Widget zählen jetzt gleich.
- **Strukturabgleich:** Punkte unter einem Zweig, den edu-sharing nicht lieferte, galten sicher als „neu“.
  Jetzt steht dort „nicht vollständig gelesen“.
- **Dieselbe Datei zweimal in einer Auswahl:** Das zweite Hochladen löschte das erste Dokument. In
  gleicher Rolle bleibt es jetzt mit seiner Kennung, in anderer Rolle gibt es zwei.

## Kleinere

- Weist der Server einen Zug mit „versuch es noch einmal“ ab (Drosselung, Prüfung ausgefallen), bleibt die
  Frage offen (`ui.frage_wieder_offen`, neu und optional).
- Lädt ein Modul nicht, gibt es „Erneut versuchen“.
- Upload: Systemdateien und versteckte Ordner verdrängen keine echten Dateien mehr.
- Auftrag: nach abgelaufener Anmeldung lässt sich der Stand wieder prüfen.
- Entwurf: Baum springt beim Tippen nicht zurück, „Alles aufklappen“ hält den gewählten Knoten im Bild,
  „Rückgängig“ auch nach dem Löschen des letzten Knotens, zu große Entwürfe sind gesperrt.
- Sammlung ohne Unterthemen und nicht lesbare Zweige bekommen einen eigenen Satz.
- Symbole wachsen mit der Schrift, der Suchbegriff in der Trefferliste wird nicht mehr abgeschnitten.

## Nachprüfung

Zwei weitere unabhängige Prüfungen der Korrekturen: kein schwerer Befund, die kleineren sind behoben.

- Ist ungewiss, ob ein Zug ankam (Frist, 5xx), öffnet nur die eigene Modul-Antwort wieder.
- Eine wieder geöffnete Frage ist auch nach dem Neuladen offen.
- Titel aus der Redaktion („Suizid-Prävention“) gelten bei der Prüfung als Namen: Hinweis, keine Sperre.
- Upload: Ein gewählter Ordner mit Punkt vorn („.NET Grundlagen“) wird angenommen.

Offen: Bearbeitet die Person den Entwurf, gehen alle Titel durch die Krisenmuster, auch unveränderte.
Bei ausgelastetem Modell bleibt eine beantwortete Frage geschlossen.

## Deploy

Backend und Widget zusammen (ein Image), keine Migration.
