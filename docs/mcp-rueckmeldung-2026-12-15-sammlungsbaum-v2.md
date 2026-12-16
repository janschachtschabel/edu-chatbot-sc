# Rückmeldung an den MCP: Sammlungsbaum im Format v2 anlegen (2026-12-15)

**Anlass:** Der Chatbot erzeugt Themenbäume nur noch im Format v2 des Themenbaumgenerators
(`janschachtschabel/topic-tree-generator-11-2026`). Das betrifft Entwurf, Bearbeitung und die
Übergabe an die Redaktionsumgebung per Event. Dieses Format kennt je Punkt mehr Angaben, als
`wlo_create_collection_tree` heute annimmt.

**Gelesen:** dein Stand in `wlo-mcp-server-sc` (`c5770b9`, `src/tools/curation-tree.ts`). Am MCP ist
nichts geändert. Das hier ist nur Rückmeldung und Wunsch.

**Wo es eilt:** Ausgeliefert wird der Baum heute über die Events an die Redaktion. Dort gehen alle
Felder mit. Der Schreibweg über den MCP folgt später; bis dahin ist nichts davon blockierend.

## 1 Befund

`wlo_create_collection_tree` nimmt je Knoten `title`, `description`, `discipline`,
`educationalContext`, `keywords` und `children`, bis Tiefe 4. Die Schemata sind `strict()`, also
lehnt der Server jedes weitere Feld ab. Bei bestehenden Sammlungen gleichen Titels übernimmt
`onExisting: merge` sie über den Titel (Groß/Klein und Leerzeichen egal).

Im Format v2 hat ein Punkt zusätzlich:

| Feld v2 | Repository-Eigenschaft | Heute beim Anlegen |
|---|---|---|
| `shorttitle` | `ccm:collectionshorttitle` | geht verloren |
| `properties["ccm:educationalintendedenduserrole"]` (Zielgruppe/Rolle, URI) | `ccm:educationalintendedenduserrole` | geht verloren |
| `nodeId` (Punkt ist eine bestehende Sammlung) | – | nur über Titelgleichheit erkennbar |
| `properties["ccm:taxonid"]`, `["ccm:educationalcontext"]` als **URI** | wie genannt | als Label/Alias/URI angenommen, passt |

## 2 Wünsche

| Nr | Wunsch | Warum |
|---|---|---|
| **SB-1** | Je Knoten optional `shorttitle` (bis 20 Zeichen, wie im Generator) → `ccm:collectionshorttitle`. Auch in `shared` nicht nötig. | Der Kurztitel wird erzeugt und von der Redaktion gepflegt; beim Anlegen fehlt er heute. |
| **SB-2** | Je Knoten und in `shared` optional `intendedEndUserRole` (Label/Alias/URI wie bei `discipline`, Liste bis 20) → `ccm:educationalintendedenduserrole`. Gleiche Regel wie bei `discipline`: der Wert des Knotens ersetzt den aus `shared`. | Die Rolle ist Teil der Vorgaben, die die Person einmal für den ganzen Baum setzt. |
| **SB-3** | Je Knoten optional `nodeId`: Der Punkt IST diese bestehende Sammlung. Sie wird nicht angelegt und nicht umbenannt; ihre `children` entstehen unter ihr. Der Server prüft, dass `nodeId` unter `parentCollectionId` liegt (sonst Fehler `not_in_tree`) und dass die Anmeldung dort schreiben darf. | Der Chatbot kennt bei Bäumen aus dem Bestand die IDs. Der Titelabgleich trifft falsch, wenn die Person einen bestehenden Punkt umbenannt hat oder zwei Geschwister gleich heißen. |
| **SB-4** | Werte von `discipline`, `educationalContext` und (neu) `intendedEndUserRole` **nur aus dem Vokabular** annehmen. Eine URI, die das Vokabular nicht kennt, ist ein Fehler `unknown_vocab_value` mit dem Wert, statt still zu fallen. Das Vokabular sollte vollständig sein, z. B. kennt die Label-Liste heute `…/educationalContext/hochschule` nicht. | Die Redaktion arbeitet mit denselben OEH/SkoHub-Vokabularen. Ein still verlorener oder unbekannter Wert macht das Matching kaputt. |
| **SB-5** (optional) | Statt eigener Feldnamen den Knoten im Format v2 annehmen (`title`, `shorttitle`, `nodeId`, `properties: {key: [str]}`, `subcollections`), mit erlaubten Schlüsseln `cm:description`, `cclom:general_keyword`, `ccm:taxonid`, `ccm:educationalcontext`, `ccm:educationalintendedenduserrole`, `ccm:collectionshorttitle`. | Dann gibt es eine Abbildung weniger, und neue Felder kommen ohne Werkzeugänderung dazu. Nur, wenn es dir in den Plan passt; SB-1…SB-4 genügen. |
| **SB-6** | Oben im `tree` mehr als 15 Punkte annehmen — bis 30 (wie der Chatbot), oder eine eigene Grenze für die oberste Ebene. Die übrigen Grenzen (15 Kinder je Knoten, Tiefe 4, 250 Knoten) bleiben. | Der Chatbot erlaubt oben 30 Punkte (Generator: Hauptthemen), der MCP nimmt im `tree` höchstens 15 (`MAX_CHILDREN` gilt auch oben). Mehrere Aufrufe brauchten je eine eigene Bestätigung. Bis dahin sagt der Chatbot der Person vor dem Aufruf, dass sie oben zusammenfassen muss (Dienst `baum_aus_entwurf`). |

Die Grenzen passen nicht ganz (korrigiert 16.12., TV-8): Tiefe 4, 15 Kinder je Knoten und 250
Knoten insgesamt passen; **oben** nimmt der MCP im `tree` aber höchstens 15 Punkte, der Chatbot
erlaubt 30 (SB-6). Sonst ist der Chatbot enger: Titel 120, Beschreibung 300, 8 Schlagworte. Fach
und Stufe gehen seit TV-8 mit allen Werten eines Punkts als Liste (der MCP nimmt bis zu 20), beide
nur, wenn das Vokabular des Servers sie kennt.

## 3 Was der Chatbot danach tut

- Die Abbildung (`strukturentwurf_bestand.baum_aus_entwurf`) gibt `shorttitle`, Rolle und
  `nodeId` mit, sobald die Fähigkeitsabfrage sie meldet. Ohne Meldung bleibt alles wie heute.
- Dafür wäre ein Eintrag in `faehigkeiten.kennt` hilfreich, z. B.
  `wlo_create_collection_tree.shorttitle`, `.intendedEndUserRole` und `.nodeId`.
- Das Gegenstück im Chatbot ist ein kleines Paket nach deiner Umsetzung.
