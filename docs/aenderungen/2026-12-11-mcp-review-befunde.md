# 2026-12-11 – Befunde aus dem Review der MCP-Anbindung behoben

Review mit `open-code-review-delegate` über die MCP-Anbindung des Chatbots und ihre
Studio-Konfiguration: 8 Befunde (1 hoch, 1 mittel, 6 niedrig), alle am Quelltext geprüft.
Branch `mcp-review-befunde`.

## Was sich ändert

- **Skill-Katalog-Hinweis nur aus vertrauenswürdigen Werkzeugen (hoch).**
  `skill_registry_note` hängt seinen Hinweis außerhalb des Rahmens für fremde Texte an, also
  als „unsere Anweisung“. Bisher reichte dafür ein JSON-Stück irgendwo im Text eines beliebigen
  Werkzeugs, auch eines Fremdservers, einer Webseite oder eines Freitext-Werkzeugs. Jetzt gilt:
  - Kein Hinweis für Fremdwerkzeuge (`server__werkzeug`) und für Freitext- und Web-Werkzeuge.
  - Der Katalog muss am Anfang des Werkzeugtexts stehen (`load_leading`). JSON mitten in Prosa
    zählt nicht mehr.
  - Kennungen (`nodeId`, Sammlung, Katalog) müssen einzeilige Kennungen sein
    (`[A-Za-z0-9][A-Za-z0-9_-]{0,63}`). Eine Kennung mit Zeilenumbruch fällt weg.
- **`Retry-After` mit Nicht-ASCII-Ziffern (mittel).** `"²".isdigit()` ist wahr, `int("²")` wirft
  einen Fehler. Diese Angabe gilt jetzt als nicht lesbar. Die Anmeldeabfrage nimmt dann ihre
  Vorgabe-Wartezeit, statt abzubrechen. `Retry-After: 0` bleibt 0.
- **Ablehnung eines Zweitservers kostet nicht mehr die Anmeldung (niedrig).** Ein 401/403 eines
  weiteren Servers zählt als Werkzeugfehler. Nur der Hauptserver bekommt den Zugangsblock, also
  verwirft nur seine Ablehnung die Anmeldung für den Zug.
- **Adressprüfung auch für weitere Server bei jedem Aufruf (niedrig).** `_open_session` prüft
  jede Adresse vor dem Aufruf erneut (60-s-Zwischenspeicher, wie beim Hauptserver), ebenso die
  Bereitschaftsprobe `GET /ready` (`schutz._bereit`). Eine Adresse, die inzwischen auf eine
  interne Adresse zeigt (DNS-Rebinding), wird nicht mehr angefragt. Die Vorgabe aus der Umgebung
  bleibt ausgenommen.
- **Keine Zugangsdaten in Server-Adressen (niedrig).**
  - `nutzer:geheim@` wird jetzt für jeden Server abgewiesen, auch in der Werkzeugsuche
    („Verbinden“). Bisher galt das nur für den Hauptserver.
  - Die Logs des MCP-Wegs (Transport, Wiederholung, Ausfall-Schalter, Budget, Fremdwerkzeuge,
    Werkzeugbeschreibungen, Werkzeugsuche) nennen die Adresse nur noch ohne Zugangsdaten, Abfrage
    und Anker (`anzeige_adresse`).
  - Das Studio schickt die Adresse der Werkzeugsuche im Rumpf (`{"url": …}`) statt in der
    Abfrage, damit sie nicht in Zugriffslogs landet. Die Abfrage bleibt als Rückfall angenommen.
    Der API-Vertrag (`docs/api/openapi-v1.json`) ist neu erzeugt.
- **`PUT /api/config/mcp-servers` prüft gegen das Bereichsmodell (niedrig).** Ein ungültiges
  Dokument gibt 422, wie bei Formular, Rohtext und Wiederherstellen. Vorher machte etwa
  `tools` als Text die Zuordnung still zu einem Teilwort-Vergleich.
- **Formular und Rohtext schützen den Hauptserver wie die Liste (niedrig).**
  `PUT /api/config/data/05-knowledge/mcp-servers` und `PUT /api/config/file` verlangen jetzt
  den Eintrag `wlo-mcp`; ohne ihn gibt es 400. Ein neuer Hauptserver braucht denselben
  Handschlag wie über `PUT /mcp-servers`. Nach einem Wechsel holen beide Wege die Werkzeugliste
  neu, wie die Liste.
- **Studio-Texte der MCP-Seite siezen (niedrig).** Zwei Hinweise in `i18n/catalogue/mcp.ts`. Die
  übrigen Studio-Kataloge duzen teils noch (18 Dateien). Das geht als eigene Aufgabe.

## Nach dem zweiten Review

- Eine abgewiesene Adresse ist ein Werkzeugfehler (`tool`, keine Wiederholung). Sie wird als
  gedrosselte Warnung geloggt, nicht als ERROR bei jedem Aufruf.
- Auch die Meldung „Ausfall-Schalter offen“ nennt die Adresse ohne Zugangsdaten.
- Der Prüfspeicher der Adressen verwirft abgelaufene Einträge.
- Ein leerer Hauptserver-Eintrag (= Vorgabe) zählt beim Abmelden als Hauptserver.
- Tests, die Sitzungen zu `*.test`-Adressen öffnen, schalten die DNS-Prüfung ab. Die
  Prüfung selbst testet `test_hauptserver.py`.

## Bekannte Grenzen

- Die Prüfung gilt je Adresse für 60 s. Zwischen Prüfung und Verbindung kann ein Name noch
  umschlagen; nur eine fest angeheftete IP schlösse das.
- Wiederherstellen und `import-config` laufen nicht über die neuen Schritte vor und nach dem
  Speichern: keine Pflicht für `wlo-mcp`, kein Handschlag und kein Neuabruf nach einem
  Hauptserverwechsel. Gesicherte Stände enthalten den Hauptserver-Eintrag, weil
  `save_mcp_servers` ihn immer setzt. Die Prüfung auf öffentliche Adressen läuft dort weiterhin.
  Ein Stand, der einen weiteren Server mit Zugangsdaten in der Adresse enthält, lässt sich daher
  nicht mehr einspielen (400). Zuerst die Zugangsdaten aus der Adresse entfernen.

## Betrieb

Keine Migration, keine neue Umgebungsvariable. Wer eine Server-Adresse mit Zugangsdaten
gespeichert hat, kann die Liste erst wieder speichern, wenn die Zugangsdaten aus der Adresse
entfernt sind.

## Prüfung

- Backend, gezielt (MCP, Konfiguration, Anmeldung, Hauptserver): 329 bestanden, 78 übersprungen
  (Postgres-Tests laufen in der CI). Dazu `ruff check .`, beide Vertragsprüfungen und der
  OpenAPI-Vertragstest.
- Studio: 2560 Tests bestanden, `npm run lint` und `check:docs` sauber.
