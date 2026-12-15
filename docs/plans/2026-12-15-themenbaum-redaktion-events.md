# Plan: Themenbaum ↔ Redaktionsumgebung (Events) und Format v2 des Generators

Stand 2026-12-15. **Freigegeben am 15.12.** (Entscheide RE-1…RE-16 angenommen, Umfang TE-0…TE-7 in
einer Anpassung; nur die generische Event-Verwaltung §7 wartet).

## 1 Ziel

Die Redaktionsumgebung bekommt eine große Bearbeitungsansicht für Themenbäume. Der Chatbot
reicht jeden Themenbaum, den er erzeugt oder ändert, als Event an die Gastseite weiter. Er nimmt
den dort bearbeiteten Baum über ein Event zurück und arbeitet damit weiter. Intern, im Event und
später gegenüber dem Generator gilt **ein** Format: das von v2 des Themenbaumgenerators
(`POST /v2/topic-tree`, `schema_version 2.0`). Bis der Generator angebunden ist, macht der Chatbot
dessen Verfahren selbst. Geschrieben wird später über den MCP (Entscheid steht). Dieses Paket
reicht bis Anzeige und Anpassung.

## 2 Ausgangslage (gelesen am 15.12.)

**Chatbot** (`edu-chatbot-sc`, main `a6a66ed`):
- Der bearbeitbare Baum ist das UI-Modul `ui_strukturentwurf`, Format `wlo.sammlungsstruktur@1`.
  Knoten tragen `id`, `titel`, `beschreibung`, `keywords`, `fach`, `bildungsstufe`, `wlo_id`,
  `inhalte`, `kinder`. Deckel: Tiefe 4, 30 oben, 15 je Knoten, 250 gesamt. Fach und Stufe lassen
  sich im Modul nicht bearbeiten. Fach ist Freitext, Stufe ein Enum aus WLO-Labels.
- Änderungen meldet das Modul per `host.vormerken(...)`; „Übernehmen“ geht per `ui_antwort` zum
  Backend. Angenommen wird nur eine Antwort zur offenen Frage der Sitzung (`services/ui_antwort.py`).
- Erzeugt wird im Backend (`services/strukturentwurf_*.py`): eine Ebene je Aufruf, Zuordnung,
  Dokument, Ordner, Vokabular-Angleich. Fünf KI-Schritte im Ablauf `06-ablaeufe/themenbaum.yaml`.
  Der Ablauf legt keine Sammlungen an.
- Events an die Gastseite: `dispatchHostEvent()` feuert auf **`window`**
  (`ui/src/host-events/event-names.ts:52`), Namen `boerdi:*` plus Altname `badboerdi:*`, jeweils
  opt-in. Ein Zuhörer auf `document.body` erreicht ein Event auf `window` **nicht**. Das Beispiel
  der Redaktion hört aber genau dort.
- Zuhörer im Widget: nur `boerdi:page-action`. Paket 19 (N-6) hat einen `window`-Zuhörer entfernt,
  weil jedes Skript der Gastseite Ereignisse unterschieben kann. Die JS-API am Element
  (`element-api.ts`: `startAblauf`, `updateContext` …) ist der geprüfte Weg herein.

**Generator v2** (`topic-tree-generator-11-2026`, `854ec1d`, Apache-2.0):
- Anfrage `{mode: create|refine, use_case: topic|document|folders|contents, topic, items, folders,
  folders_use, current_tree, feedback, frame, shape, hints, options, preset}`.
- Antwort `{metadata, collection: [Knoten], unassigned, changes, questions, warnings}`.
  Knoten: `key` (`k-<slug>`, stabil), `nodeId?`, `title`, `shorttitle` (≤ 20), `status`, `origin`,
  `confidence?`, `properties` (`cm:title`, `ccm:collectionshorttitle`, `cm:description`,
  `cclom:general_keyword`, `ccm:taxonid`, `ccm:educationalcontext`,
  `ccm:educationalintendedenduserrole`, alles Listen), `contents[{id, nodeId?, confidence}]`,
  `subcollections`.
- `frame` (Fach, Stufe, Zielgruppe als URIs) gilt für jeden Knoten ohne eigenen Wert. Das ist die
  gewünschte Vorgabe „einmal für alle Knoten“.
- Verfahren: Gerüst in einem Aufruf (nur Titel), Beschreibungen in 10er-Paketen, Zuordnung in
  40er-Paketen, Gliederung deterministisch gelesen, Ordner übernommen. Ändern: acht Operationen
  (`add, remove, rename, edit, move, merge, split, describe`), außer `split` ohne Sprachmodell;
  Freitext wird in einem Aufruf in dieselben Operationen übersetzt; gesperrte Äste.
- Vokabulare liegen als Kopie bei (OEH, Stand 24.11.). Grenzen: Tiefe 3 (bis 4), 20 je Ebene.

**edu-sharing 12** `createCollectionTree` (OpenAPI der Testinstanz): Rumpf = Wurzelknoten
`{title, description, color, type, scope, properties: {key: [str]}, children}`. Eine Transaktion;
Reihenfolge nur global per `order=true`; Antwort spiegelt die Form, ohne eigene Kennung je Knoten.
Die v2-Knoten lassen sich darauf ohne Verlust abbilden (`title`, `cm:description` →
`description`, übrige `properties`, `subcollections` → `children`).

## 3 Entscheide (angenommen 15.12.)

| Nr. | Frage | Empfehlung |
|---|---|---|
| RE-1 | Event-Namen | `collectionTreeProposed` (raus) und `collectionTreeConfirmed` (rein), wie vom Team gewünscht. Dazu zusätzlich `boerdi:collection-tree-proposed` nach unserer Konvention, damit die Studio-Referenz einheitlich bleibt. |
| RE-2 | Wo das Event entsteht | Am Element `<boerdi-chat>` mit `bubbles` und `composed`. Es steigt so zu `body`, `document` und `window` auf; das Beispiel der Redaktion (`document.body.addEventListener`) funktioniert unverändert. |
| RE-3 | Einschalten | Opt-in per Attribut `collection-tree-events` am Element (wie die übrigen `emit-*`). Ohne Attribut geht nichts hinaus und nichts herein. Andere Einbettungen bleiben unberührt. |
| RE-4 | `collectionTreeDiscarded` | Nicht einführen. Verwirft die Redaktion, bleibt der Entwurf im Chat einfach stehen; es gibt nichts, was der Chat dann tun müsste. Ein unbekanntes Event wird ignoriert. Bei Bedarf später nachrüstbar. |
| RE-5 | Wann `…Proposed` feuert | Nach jedem Erzeugen und nach jeder Änderung im Chat (entprellt, 800 ms), jeweils mit dem ganzen Baum. Zusätzlich der Knopf „In großer Ansicht bearbeiten“ im Modul; er feuert dasselbe Event mit `intent: "edit"`. Der Knopf erscheint nur, wenn das Attribut gesetzt ist. |
| RE-6 | Format im Event | Umschlag `{type: "boerdi.collection-tree", version: 1, proposal_id, revision, intent: "update"|"edit", in_ablauf: bool, tree}`. `tree` = Antwort von v2 ohne `generation.usage` (`metadata`, `collection`, `unassigned`, `changes`, `questions`, `warnings`). |
| RE-7 | Rückweg herein | Zwei gleichwertige Wege: der Zuhörer auf `document.body` für `collectionTreeConfirmed` (wie im Beispiel) und die Methode `confirmCollectionTree(detail)` am Element. Beide nur mit Attribut. `detail = {proposal_id, based_on_revision, tree: {metadata?, collection}}`. |
| RE-8a | `proposal_id` bei der Redaktion | Nutzer 15.12.: Ob die Redaktion die Kennung vorhält, ist offen — erst so bauen und die Rückmeldung ihres Entwicklers abwarten. Der Rückweg muss **während** der Bearbeitung live gehen: beliebig viele `…Confirmed` zu einem Vorschlag, jeweils der neueste Stand gilt. |
| RE-8 | Prüfung der Rückgabe | Wie eine Eingabe der Person, nicht wie eine Anweisung: `proposal_id` muss ein Vorschlag dieser Sitzung sein (sonst stilles Verwerfen mit Log). Schema v2 streng, Deckel (Tiefe 4, 250 Knoten, Textlängen), Kennungen, Vokabular-URIs gegen die Kopie (unbekannte Werte fallen mit Hinweis weg), Text im Prompt nur im Rahmen für Fremdtext. Ein Rückweg löst nie selbst ein Schreiben aus. |
| RE-9 | Verhalten nach `…Confirmed` | (a) Ablauf läuft und wartet am Entwurf: Baum wird zum bearbeiteten Entwurf der Person, der Chat zeigt ihn neu mit Hinweis „Aus der Bearbeitungsansicht übernommen“ und den Änderungen in Kurzform. (b) Kein Ablauf, Entwurf bekannt: Chat zeigt den neuen Stand und bietet „Im Ablauf weiterbearbeiten“ (startet `themenbaum` mit dem Entwurf als Startdaten) und „Nur ansehen“ an. (c) Unbekannter Vorschlag: nichts. (d) Widget geschlossen: wird verarbeitet und beim Öffnen gezeigt. |
| RE-10 | Internes Format | v2 wird das Format im Chatbot, in Stufen: erst Adapter am Rand (Events), dann Modul, Dienste und Ablage auf v2. Alte Entwürfe (`@1`) werden beim Lesen umgewandelt. |
| RE-10a | Präzisierung RE-10 (15.12., beim Einlesen) | Der gespeicherte Entwurf des Moduls (`wlo.sammlungsstruktur`) wird **verlustfrei zu v2**: er trägt künftig `key`, `kurztitel`, `status`, `herkunft`, `konfidenz` und die Vokabular-URIs (`fach_uri[]`, `stufe_uri[]`, `rolle_uri[]`) sowie den Rahmen (`rahmen`) der Wurzel. An jeder Grenze (Event, Generator, später MCP) gilt das v2-Format; ein Rundlauf v2 → Entwurf → v2 ist durch Tests belegt. Die deutschen Feldnamen bleiben, weil 34 Backend-Dateien und 130 Tests darauf bauen — ein reines Umbenennen brächte Risiko ohne Nutzen. |
| RE-11 | Verfahren bis zum Generator | Das v2-Verfahren in den Chatbot übernehmen, hinter einer Schnittstelle `themenbaum_dienst` mit zwei Treibern: `lokal` (Nachbau) und `generator` (HTTP v2 über die b-api, Vorgabe aus). Gleiches Anfrage- und Antwortformat, der Wechsel ist dann ein Schalter. Nachbau mit Apache-2.0-Hinweis auf die Herkunft. |
| RE-12 | Vokabulare | Kopie der Generator-Vokabulare mitliefern (Fach, Bildungsstufe, Zielgruppe; ohne Netz zur Laufzeit), gleicher Stand wie der Generator. Im Modul Auswahlfelder statt Freitext. |
| RE-13 | Vorgaben für alle Knoten | Im Kopf des Moduls: Fach, Bildungsstufe, Zielgruppe einmal wählen (= `frame`). Sie gelten für jeden Knoten ohne eigenen Wert. Am Knoten erscheint „wie oben“, abweichend wählbar. Kein Einzelpflegen nötig. |
| RE-13a | Bearbeitung konsistent (Nutzer 15.12.) | Jede Bearbeitung im Modul (Leiste, Detailfeld, Vorgaben-Kopf, Tasten) prüft ihre Eingabe sofort nach denselben Regeln wie das Backend: Titel Pflicht und ≤ 120, Kurztitel ≤ 20 (sonst aus dem Titel gekürzt), Beschreibung ≤ 300, Schlagworte ≤ 8 × 40, Vokabularwerte nur aus der Liste (kein Freitext), Tiefe ≤ 4, Kinder ≤ 15, oben ≤ 30, gesamt ≤ 250, Keys eindeutig und stabil (neue Knoten bekommen neue Keys, verschobene behalten ihre). Verstöße: Aktion gesperrt mit Grund (Knopf `aria-disabled` + Hinweis), Feldfehler am Feld. Geteilte Regeln: Frontend `entwurf-regeln.ts` und Backend `strukturentwurf.py` aus demselben Manifest-Schema; ein Test vergleicht die Grenzwerte beider Seiten. Rückgaben der Redaktion durchlaufen dieselbe Prüfung im Backend. |
| RE-14 | Ändern per Text | Im Chat „füge X hinzu“, „lege A und B zusammen“: `refine` mit `feedback.text`; gezielte Leistenaktionen im Modul = `feedback.changes`. Rückfragen des Verfahrens (`questions`) stellt der Chat als Knöpfe. |
| RE-15 | Event-Verwaltung im Studio | Jetzt nur dokumentieren: beide Events in der Studio-Referenz (`HOST_EVENTS`) und in `docs/browser-plugin-einbindung.md`. Eine Verwaltung (Liste, Abschalten je Event, Protokoll) als Folgepaket vordenken (§7), nicht bauen. |
| RE-16 | Schreiben | Außerhalb dieses Pakets. Die Abbildung v2 → `createCollectionTree` wird beschrieben und getestet, aufgerufen wird sie nicht. |

## 4 Datenfluss

```
Chat erzeugt/ändert Baum (v2)
  └─ Modul ui_strukturentwurf zeigt ihn
       └─ Shell: collectionTreeProposed {proposal_id, revision, tree}  ──▶ Gastseite (body)
                                                                       große Ansicht bearbeitet
Gastseite: collectionTreeConfirmed {proposal_id, based_on_revision, tree}
  └─ Widget: Attribut gesetzt? proposal_id dieser Sitzung? → POST /api/ui/strukturentwurf/redaktion
       └─ Backend: Schema, Deckel, Vokabular, Abgleich mit dem Vorschlag (changes)
            ├─ Ablauf wartet → Entwurf der Person, Ablauf geht weiter
            └─ sonst → Entwurf zeigen + Angebot „Im Ablauf weiterbearbeiten“
```

`revision` zählt je Vorschlag hoch. Kommt ein `…Confirmed` zu einer älteren Revision, während der
Chat schon weiter geändert hat, gilt der Stand der Redaktion. Der Chat sagt dann, welche eigenen
Änderungen dadurch verworfen werden (Kurzliste aus dem Vergleich).

## 5 Pakete (Reihenfolge)

| Paket | Inhalt | Ergebnis |
|---|---|---|
| **TE-0** | Vertrag: JSON-Schemas für Umschlag und v2-Teilmenge (`docs/schemas/`), Abschnitt in `docs/browser-plugin-einbindung.md`, Beispielseite für die Redaktion (`widget/src/redaktion-demo.html`). | Die Redaktion kann gegen den Vertrag bauen. |
| **TE-1** | v2-Modelle im Backend (pydantic), Umwandlung `@1 ↔ v2`, Keys `k-<slug>`, Abbildung v2 → `createCollectionTree` (nur Funktion + Test). | Ein Format, verlustfrei hin und zurück. |
| **TE-2** | Raus: `collectionTreeProposed` am Element, Attribut, Entprellung, Knopf „In großer Ansicht bearbeiten“. | Redaktion sieht jeden Stand. |
| **TE-3** | Herein: Zuhörer + Methode, Endpunkt `POST /api/ui/strukturentwurf/redaktion`, Prüfung (RE-8), Verhalten (RE-9), Änderungsliste. | Rückweg mit und ohne Ablauf. |
| **TE-4** | Modul auf v2: Kurztitel, Vorgaben-Kopf (RE-13), Auswahlfelder aus der Vokabular-Kopie (RE-12), Anzeige „wie oben“; **alle Bearbeitungswege an das Format angepasst und mit Eingabeprüfung (RE-13a)**. | Vokabulargerechte, stimmige Metadaten ohne Handarbeit. |
| **TE-5** | Verfahren `lokal` nach v2: `topic`, `document`, `folders`, `contents`, kombiniert, Zuordnung, `refine` (Operationen + Freitext), `questions`. Treiber `generator` vorbereitet, aus. | Gleiches Ergebnisformat wie der Generator. |
| **TE-6** | Ablauf `themenbaum.yaml` auf den neuen Dienst; Ändern per Text im Chat (RE-14); alte Entwürfe in Vorgängen lesbar. | Ablauf durchgängig auf v2. |
| **TE-7** | Studio-Referenz: beide Events, Attribut, Umschlag. Änderungsnotiz. | Sichtbar für Betreiber. |

Nutzer 15.12.: alle Pakete in dieser Anpassung. Reihenfolge wie oben; TE-0 bis TE-3 bringen den
Austausch schon mit einem Adapter `@1 → v2`, TE-4 bis TE-6 stellen das Innenleben um. Ein Branch
`themenbaum-redaktion`, Commits je Paket und Thema; PR nach Review, Suite und CI.

## 6 Risiken

- **Unterschobene Bäume** über das Event (N-6): Opt-in, `proposal_id` der Sitzung, Prüfung wie
  Eingabe der Person, kein Schreiben aus dem Rückweg.
- **Großer Umbau** von `ui_strukturentwurf` (viele Tests, Golden-Fälle): stufenweise, Adapter zuerst.
- **Deckel unterschiedlich** (Generator Tiefe 3/20 je Ebene, Chatbot Tiefe 4/30 oben): beim Nachbau
  die Generator-Grenzen übernehmen, beim Rückweg die weiteren Chatbot-Deckel (nichts der Redaktion
  geht verloren).
- **Vokabular-Kopie veraltet**: Stand im Repo vermerkt, Skript zum Erneuern aus dem Generator.
- **Kosten**: Nachbau übernimmt die Sparsamkeit (Gerüst nur Titel, Pakete, Prompt-Cache).
- **Generator-Doku** nennt veraltete Operationsnamen (`delete`, `assign` …) — maßgeblich ist der Code.

## 7 Folgepaket vorgedacht: Event-Verwaltung (nicht in diesem Plan)

Ein Verzeichnis aller Host-Events (raus/rein, Name, Umschlag, Attribut), im Studio als Liste mit
Schalter je Event (Vorgabe aus dem Attribut, Studio als Obergrenze wie bei den Kestra-Flows),
Zählern und einem kleinen Protokoll der letzten Rückwege (abgewiesen/angenommen, ohne Inhalt).
Lohnt erst bei mehr als zwei, drei Event-Paaren oder einer zweiten Gastanwendung.

## 8 Offene Fragen an die Redaktion

- Braucht die große Ansicht die Inhalte (`contents`) und `unassigned`, oder nur die Struktur?
- Soll sie Rückfragen (`questions`) und Warnungen anzeigen?
- Schickt sie den ganzen Baum zurück (Annahme) oder nur Änderungen?
- Darf sie Knoten mit `nodeId` (bestehende WLO-Sammlungen) verändern, oder nur neue?

## 9 Aufgabenliste

Jede Phase beginnt mit Schritt 0: `/better-coding-workflow` (bei UI zusätzlich `/better-coding-frontend`).

**TE-1 Backend-Kern** (`backend/src/boerdi/themenbaum_v2/`)
1. `schema.py`: pydantic-Modelle v2 (Antwort, Anfrage-Teile `frame/shape/hints/options/feedback`), Apache-2.0-Herkunftsvermerk. Test: Beispielantwort des Generators validiert, Fremdfelder fallen weg.
2. `vokabular.py` + `daten/*.json` (Kopie Generator, Stand `854ec1d`): Label ↔ URI, `kennt(feld, uri)`. Test: bekannte/unbekannte URI, Label-Auflösung „Primarstufe“.
3. `umwandlung.py`: `entwurf_aus_v2(antwort) → daten` und `v2_aus_entwurf(daten) → antwort`, Keys `k-<slug>` stabil. Test: Rundlauf verlustfrei, alter Entwurf ohne Keys bekommt Keys.
4. `pruefung.py`: `pruefe_v2(roh) → (baum, hinweise)` – Schema, Deckel, Keys eindeutig, Vokabular (unbekannt → entfernt + Hinweis). Test je Regel.
5. `schreibform.py`: `collection_tree_body(antwort)` → Rumpf `createCollectionTree`. Test: Struktur, Properties, Beschreibung.

**TE-0 Vertrag**: `docs/schemas/collection-tree-proposed.schema.json`, `…-confirmed.schema.json`, Abschnitt in `docs/browser-plugin-einbindung.md`, `widget/src/redaktion-demo.html`.

**TE-2 Raus**: Attribut `collection-tree-events`; Shell feuert `collectionTreeProposed` am Element (bubbles, composed) nach Erzeugen/Ändern (entprellt 800 ms) und auf Knopf (`intent: edit`); Umschlag aus Backend-Umwandlung (Endpunkt `POST /api/ui/strukturentwurf/v2` liefert v2 zum Entwurf). Tests: Spec Shell, Element-API, Event erreicht `body`-Zuhörer.

**TE-3 Herein**: Zuhörer `document.body` + Methode `confirmCollectionTree`; Endpunkt `POST /api/ui/strukturentwurf/redaktion` (Sitzung, `proposal_id`, Revision, Prüfung RE-8, Verhalten RE-9). Tests Backend + Frontend.

**TE-4 Modul**: Kurztitel-Feld, Vorgaben-Kopf mit Auswahl (Fach/Stufe/Zielgruppe), Knoten-Override „wie oben“, Eingabeprüfung RE-13a für alle Bearbeitungswege, Keys bei Hinzufügen/Teilen. Tests je Weg.

**TE-5 Verfahren lokal**: Nachbau der Generator-Pipeline (`themenbaum_v2/verfahren/…`), Treiber `generator` (HTTP, aus). Tests mit Attrappen-LLM je Use Case + refine-Operationen.

**TE-6 Ablauf**: KI-Schritte nutzen den neuen Dienst; Freitext-Ändern im Chat; `questions` als Knöpfe. Ablauf-Beispieltests.

**TE-7 Doku**: Studio-Referenz `HOST_EVENTS`, Änderungsnotiz, `docs/ui-module.md`.
