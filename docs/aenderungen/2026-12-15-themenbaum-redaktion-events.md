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

## Nach dem Review (zwei unabhängige Prüfungen: 7 MAJOR, alle behoben)

- **Ändern per Text an das Modell nur, was die Moderation sah:** Thema ist der Titel des Entwurfs.
  Punkte jenseits der Kompaktfassung gehen gesperrt und ohne Titel hinaus. Beschreibungen,
  Schlagworte, Kurztitel und Herkunft der Person fallen weg und kommen danach über den Schlüssel
  zurück.
- **Kosten:** Statt einer Beschreibung der Person steht ein Platzhalter im Baum. So beschreibt das
  Verfahren nur neue oder textlose Punkte neu; der Status wird gegen die Vorlage neu gerechnet.
- **Ehrliche Quittung:** Sie meldet nur Änderungen, die im Ergebnis stehen. Abgelehnte oder
  gedeckelte Änderungen (Codes wie `CHANGE_REJECTED`, `LIMIT_DEPTH`) nennt sie ausdrücklich.
- **Gemerkter Entwurf:** Er behält Rahmen, Version und Beschreibung. Dokumentfelder (`fundstelle`,
  `abschnitte`, `ausstehend`) und Herkunft kommen beim Rückweg aus der Basis zurück.
- **Öffentliche Endpunkte:** Rumpfgrenze 900 kB. Sie zählen nicht mehr in die Zugfenster der Sitzung;
  es gilt nur die Drossel je Adresse. Grund: Sie rechnen nur um und folgen jeder Bearbeitung, sonst
  bekäme die Person für ihre nächste Nachricht ein 429.
- **Direktaktion:** Hinweise kommen nie vom Client, jeder Text wird einzeilig, und der Kopf nennt
  keinen Titel mehr.
- **Widget:**
  - Ohne Änderung geht kein Vorschlag hinaus, auch kein Echo mehr.
  - Ein Baum zu einem geschlossenen Entwurf öffnet höchstens einen neuen Entwurf; weitere gehen an
    ihn.
  - Neue Rückgabegründe: `veraltet` (die Person hat inzwischen geändert, oder `based_on_revision`
    ist älter) und `wartet`.
  - Gemeldet werden nur Blöcke des Strukturentwurfs.
- **Status im Modul:** `moved` heißt wie in v2 „Eltern geändert“ und hat Vorrang. Umsortieren unter
  Geschwistern lässt den Status.
- **Vokabular im Modul:** wie im Backend. Alternativlabels zählen. Hochschulfächer gelten als
  bekannt, das Modul zeigt aber ihre URI, weil die Labels für das Modul zu groß sind. Bewusste
  Lücke: Labels der Hochschulfächer löst das Modul nicht in URIs auf, und eine unbekannte URI unter
  diesem Präfix verwirft erst das Backend. Sonst fallen unbekannte URIs weg.
- **Generator-Treiber:**
  - Gesamtfrist; eine Zeitüberschreitung gilt als `frist`.
  - Den Schlüssel bekommt nur derselbe Host über https.
  - Bewusst offen: Der Generator-Weg weist zu große Bäume ab, statt zu kürzen, und sein Verbrauch
    geht nicht in die Abrechnung.
- **Zweites Review (2 MAJOR, behoben):**
  - Ein Punkt der Vorlage, der ohne Änderung fehlt (der Deckel des Verfahrens kennt gesperrte Punkte
    nicht), macht das Ergebnis ungültig; der Entwurf bleibt dann, wie er ist.
  - Den Nachfolger eines geschlossenen Entwurfs nennt nur die Antwort der Direktaktion. Das Warten
    endet immer, auch ohne neuen Block.
  - Kennungen gehen als Ersatz `p1…pN` ans Verfahren, weil sie oft den Titel tragen.
  - Der Status rechnet gegen die angeglichene Vorlage; ein unberührter Vorschlag bleibt `suggested`.
    Ausnahme: ein Vorschlag ohne Beschreibung bekommt vom Verfahren eine und gilt danach als `changed`.
  - Ein geteilter Punkt steht in der Quittung.
- **Drittes Review (1 MAJOR, behoben):** Ein Zusammenlegen erklärte das Fehlen des ganzen Asts unter
  dem behaltenen Punkt. Jetzt erklärt nur `remove` einen Ast; `split` und die aufgenommenen Punkte
  eines `merge` erklären nur sich selbst. Ein Zusatz bei gleicher Kennung trifft keine Kennung der
  Antwort mehr.
- **Entscheid (RE-8):** Der Stand aus der Bearbeitungsansicht erreicht die KI wie eine Bearbeitung der
  Person, im Rahmen `[ENTWURF DER PERSON]` und moderiert wie dieser. Ein eigenes Merkmal
  „aus der Redaktion“ gibt es nicht; die Person hat ihn auf derselben Seite bestätigt.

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
