# 2026-12-15 – Themenbaum ↔ Redaktion: Ereignisse, Format v2, Ändern per Text

Branch `themenbaum-redaktion`. Plan: `docs/plans/2026-12-15-themenbaum-redaktion-events.md`
(Entscheide RE-1…RE-16, Pakete TE-0…TE-7). Ein Themenbaum-Entwurf aus dem Chat lässt sich jetzt
mit der großen Bearbeitungsansicht einer Gastseite abgleichen, etwa der Redaktionsumgebung. Intern
gilt das Format v2 des Themenbaumgenerators. Geschrieben wird nach wie vor nichts: Anlegen in WLO
kommt später über den MCP.

## Entscheide (Nutzer 15.12.)

- **Namen der Ereignisse:** `collectionTreeProposed` (raus) und `collectionTreeConfirmed` (herein),
  wie vom Team gewünscht. `…Discarded` entfällt.
- **Wann gefeuert wird:**
  - nach jedem Erzeugen und jeder Änderung,
  - sofort beim Knopf „In großer Ansicht bearbeiten“.
- **Rückweg live:** Er geht während der Bearbeitung beliebig oft, der jüngste Stand gilt. Ob die
  Redaktion die `proposal_id` vorhält, ist offen. Fehlt sie, gilt der jüngste Vorschlag.
- **Jetzt umgesetzt:** alles aus dem Plan. Später kommt nur eine allgemeine Verwaltung der
  Ereignisse im Studio (Plan §7).

## Was sich ändert

- **Widget**
  - Neues Attribut `collection-tree-events`.
  - Das Widget feuert `collectionTreeProposed` am Element (`bubbles`, `composed`), entprellt um
    800 ms. Der Umschlag sieht so aus:
    `{type: "boerdi.collection-tree", version: 1, proposal_id, revision, intent, in_ablauf, tree}`.
  - Der Rückweg geht über `collectionTreeConfirmed` an `document.body` oder über
    `element.confirmCollectionTree(detail)`. Die Methode löst mit `{ok, grund?}` auf.
  - Ein offener Block übernimmt den Stand an Ort und Stelle (Systemfeld `uebernahme`). Ist der
    Block nicht mehr offen, öffnet die Direktaktion `apply_collection_tree` einen neuen. Den gerade
    übernommenen Stand schickt das Widget nicht wieder hinaus.
  - Code in `ui/src/host-events/collection-tree.ts`.
- **Modul `ui_strukturentwurf`**
  - Format v2 ohne Verlust: Kurztitel, Rahmen für Fach, Stufe und Zielgruppe (URIs), `status`,
    `herkunft`, `konfidenz` und Kennungen bis 64 Zeichen.
  - Oben steht ein Kopf für die Vorgaben mit Auswahl aus den Vokabularen. Jeder Punkt kann
    abweichen oder „wie oben“ bleiben.
  - Eingaben werden geprüft: Ein leerer Titel sperrt „Übernehmen“, Texte werden auf die Grenzen
    gekürzt, Fach, Stufe und Zielgruppe gibt es nur aus der Liste.
  - Der Status setzt sich selbst: nach einer Änderung `changed`, nach dem Verschieben `moved`.
  - Neu ist der Knopf „In großer Ansicht bearbeiten“. Ein Stand aus der Redaktion kommt als
    Rückgängig-Schritt mit Hinweisen.
  - Die Vokabular-Kopie `entwurf-vokabular.generated.ts` erzeugt `scripts/entwurf-vokabular.mjs`.
    Die CI prüft sie mit `--pruefen`.
- **Backend**
  - Neues Paket `themenbaum_v2/`:
    - Schema, Vokabular-Kopie (Stand 24.11.) und Prüfung,
    - Umwandlung zwischen Entwurf und v2,
    - Schreibform für später,
    - Nachbau des Generator-Verfahrens unter `verfahren/` (Stand `854ec1d`, Apache-2.0, Lizenz
      liegt bei),
    - Treiber `local` / `generator`.
  - Öffentliche Endpunkte ohne KI und ohne Speichern, mit denselben Bremsen wie der
    Themenbaum-Zweig:
    - `POST /api/ui/strukturentwurf/vorschlag` (Entwurf → v2),
    - `POST /api/ui/strukturentwurf/redaktion` (v2 → geprüfter Entwurf auf der Basis des Blocks).
  - Prüfung des Rückwegs wie bei einer Eingabe der Person:
    - Format und Grenzen: Tiefe 4, oben 30, 15 je Punkt, 250 insgesamt.
    - Vokabular-URIs; unbekannte fallen mit Hinweis weg.
    - Die `node_id` der Inhalte kommt nie von der Seite.
  - Neue Direktaktion `apply_collection_tree`.
  - Neues Argument `aendern` an `ui_strukturentwurf` (mit `vorlage`). „Füge X hinzu“ und „lege A
    und B zusammen“ gehen als `refine` an das Verfahren v2. Änderungen und Rückfragen erreichen die
    KI, sie stellt die Rückfragen als Schnellantworten.
  - Beschreibungen und Schlagworte der Person gehen weiter an kein Modell. Sie gelten danach wieder;
    nur ein ausdrückliches `describe` an genau diesem Punkt ersetzt sie.
  - Neue Einstellungen:
    - `TOPIC_TREE_DRIVER=classic` (Vorgabe): neue Entwürfe wie bisher, Ändern per Text über den
      Nachbau.
    - `local` oder `generator`: v2 baut auch Entwürfe zu einem Thema. Dokument, Material und Ordner
      bleiben beim bisherigen Dienst, weil dort Moderation und Volltext-Regeln hängen.
    - `TOPIC_TREE_GENERATOR_URL`: Adresse des Generators.
- **Vertrag und Doku**
  - `docs/schemas/collection-tree-{proposed,confirmed}.schema.json`; ein Test prüft die echte
    Ausgabe dagegen.
  - `docs/browser-plugin-einbindung.md` §6b und Beispielseite `/widget/redaktion-demo.html`.
  - Studio-Referenz: Attribut und beide Ereignisse.

## Abweichungen vom Plan

- **Server ohne Gedächtnis:** `proposal_id` ist die Kennung des Blocks, die Revision zählt das
  Widget.
- **RE-9(b) ohne Knöpfe:** Statt der Knöpfe „Im Ablauf weiterbearbeiten“ / „Nur ansehen“ zeigt der
  Chat den Stand an Ort und Stelle, bei einem geschlossenen Block als neuen Entwurf. Einen
  Ablauf-Start mit dem Entwurf als Startdaten gibt es nicht.
- **Endpunkt-Name:** `…/vorschlag` statt `…/v2`.
- **Entwürfe zu einem Thema bleiben vorerst beim bisherigen Dienst (`classic`):** Umstellen erst
  nach einem Vergleichslauf (Golden/Eval startet der Nutzer).
- **Dokumenttyp bleibt `wlo.sammlungsstruktur@1`:** Vorgänge und das Studio lesen ihn; die neuen
  Felder sind optional, alte Entwürfe bleiben lesbar.

## Offen

- Rückmeldung des Entwicklers der Redaktionsumgebung, vor allem: Hält sie `proposal_id` vor?
  Braucht sie `contents`/`unassigned`? Fragen in Plan §8.
- Vergleich des Nachbaus mit dem Generator und Läufe gegen gpt-6-luna / AcademicCloud.
- `fulltext.ref` / `items_ref` laden nichts.
- An Dokument-Schritten des Ablaufs ist `aus_dokument` fest gesetzt; dort geht Ändern per Text
  erst nach dem Ablauf.

## Deploy

- Das Widget-Bündel neu bauen (Attribut, Ereignisse, Modul).
- Keine Migration.
- Neue optionale Einstellungen siehe `deploy/.env.example`.
