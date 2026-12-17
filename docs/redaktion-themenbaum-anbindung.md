# Themenbaum-Entwürfe in der Redaktionsumgebung: die Anbindung

Für die Entwicklung der Redaktionsumgebung. Stand: 16.12.2026 (Themenbaum nur noch über Verfahren
und Format v2, Branch `themenbaum-nur-v2`).

## Worum es geht

Im Chat (BOERDi-Widget) entstehen Themenbäume als Entwurf. Die Redaktionsumgebung soll einen
solchen Entwurf in ihrer eigenen, großen Ansicht zeigen und bearbeiten lassen. Den bearbeiteten
Stand gibt sie an den Chat zurück.

Der Austausch läuft im Browser über zwei CustomEvents am Widget-Element:

| Richtung | Ereignis | Wann |
|---|---|---|
| Chat → Redaktion | `collectionTreeProposed` | Ein Entwurf steht im Chat, wurde geändert oder soll groß bearbeitet werden |
| Redaktion → Chat | `collectionTreeConfirmed` | Die Redaktion gibt einen (bearbeiteten) Baum zurück |

Die Redaktion ruft **keine** Server-Schnittstelle des Chatbots selbst auf. Das Widget erledigt
Umrechnung und Prüfung mit seinem Backend.

**Schreiben nach WLO gehört nicht dazu.** Der Chat legt über diese Anbindung nichts im Repository
an. Ob und wie die Redaktion den Baum später anlegt, entscheidet sie selbst. Im Chat geht das nur,
wenn die Person dort ausdrücklich übernimmt.

## 1. Einbinden

```html
<script src="https://<chatbot-host>/widget/boerdi-widget.js" defer></script>

<!-- Die Ereignisse kommen auch ohne collection-tree-events.
     "true" zeigt im Chat zusätzlich den Knopf „In großer Ansicht bearbeiten“. -->
<boerdi-chat
  api-url="https://<chatbot-host>"
  collection-tree-events="true">
</boerdi-chat>
```

Ohne den Knopf genügt `<boerdi-chat api-url="https://<chatbot-host>"></boerdi-chat>`.

Voraussetzungen:
- **Die Ereignisse sind immer an.** Jedes eingebettete Widget feuert sie; ein Attribut braucht es
  dafür nicht.
- **`collection-tree-events="true"` für die Redaktion.** Ausdrücklich gesetzt, zeigt der Entwurf
  im Chat zusätzlich den Knopf **„In großer Ansicht bearbeiten“**. Er feuert sofort einen
  Vorschlag mit `intent: "edit"`.
  - Ohne das Attribut fehlt nur der Knopf. Auf Seiten, die nicht zuhören, wäre er wirkungslos.
- **`collection-tree-events="false"` schaltet alles aus.** Dann geht kein Vorschlag hinaus, und
  jede Rückgabe wird mit `aus` abgewiesen.
  - Das Widget liest das Attribut bei jedem Ereignis neu; ein späteres `setAttribute` wirkt sofort.
  - Eine Verwaltung der Ereignisse im Studio ist für später vorgesehen.
- **Das UI-Modul „Strukturentwurf“** (`ui_strukturentwurf`) ist im Studio eingeschaltet. Ab Werk ist
  es an.

**Zum Ausprobieren** gibt es eine Beispielseite ohne Redaktionsumgebung:
`https://<chatbot-host>/widget/redaktion-demo.html`. Im Quelltext liegt sie unter
`frontend/projects/widget/src/redaktion-demo.html`. Sie zeigt jeden Vorschlag als JSON, und man
kann ihn bearbeitet zurückschicken.
Eine zweite Beispielseite zeigt den Baum so, wie eine Redaktionsumgebung ihn zeigen könnte:
`https://<chatbot-host>/widget/redaktion-baum-demo.html`
(`frontend/projects/widget/src/redaktion-baum-demo.html`). Links steht der Baum zum Bearbeiten
(Titel, Kurztitel, Beschreibung, Schlagworte; Knoten hinzufügen, löschen, verschieben, ein- und
ausrücken), rechts der Chat. „An den Chat zurückgeben“ ruft `confirmCollectionTree()`; das
Ergebnis steht neben dem Knopf, der Entwurf im Chat zeigt danach den bearbeiteten Stand. Mit
„Änderungen sofort zurückgeben“ geht jede Änderung nach einer Sekunde Ruhe zurück. Kommt aus dem
Chat ein neuer Stand, während eigene Änderungen offen sind, fragt die Seite, ob sie ihn laden soll.

**Wie ein Entwurf im Chat entsteht:**
- über den Ablauf „Themenbaum erstellen“ (aus einem Thema, einem Dokument, einer Gliederung oder
  einem Ordner),
- auf Bitte an die KI („Mach mir einen Themenbaum zu …“),
- über „Als Entwurf bearbeiten“ an einer bestehenden Sammlung.

## 2. Raus: `collectionTreeProposed`

Das Widget feuert das Ereignis am Element `<boerdi-chat>`, mit `bubbles: true` und
`composed: true`. Ein Zuhörer an `document.body` (oder am Element) hört es. An `window` geht es
nicht.

```js
document.body.addEventListener('collectionTreeProposed', (e) => {
  const v = e.detail;
  // v.proposal_id und v.revision merken — sie gehören in die Rückgabe
  zeigeBaum(v.tree, { bearbeiten: v.intent === 'edit' });
});
```

### `detail`

| Feld | Typ | Bedeutung |
|---|---|---|
| `type` | `"boerdi.collection-tree"` | fest |
| `version` | `1` | Version dieses Ereignisformats |
| `proposal_id` | string | Kennung des Vorschlags, also des Entwurfs im Chat. Gehört in die Rückgabe |
| `revision` | integer ≥ 1 | Zählt je Vorschlag hoch; der höchste Wert ist der aktuelle |
| `intent` | `"update"` \| `"edit"` | `update`: neuer Stand, entprellt. `edit`: die Person hat „In großer Ansicht bearbeiten“ gedrückt; die Ansicht sollte sich öffnen bzw. in den Vordergrund kommen |
| `in_ablauf` | boolean | Der Entwurf gehört zu einem laufenden Ablauf im Chat |
| `tree` | object | Der Baum im Format v2 (Abschnitt 4) |

**Wann es kommt:**
- sobald ein Entwurf im Chat erscheint,
- nach jeder Änderung daran, 2 s entprellt (höchstens 30 Vorschläge je Minute). Ein unveränderter Stand geht nicht noch einmal
  hinaus,
- sofort bei „In großer Ansicht bearbeiten“.

Der Stand, den die Redaktion selbst zurückgegeben hat, kommt nicht als Echo zurück.

Pro Chat kann es mehrere Vorschläge geben, je Entwurf einen. Unterscheiden lassen sie sich über
`proposal_id`.

## 3. Zurück: `collectionTreeConfirmed`

Die Rückgabe geht auf zwei gleichwertigen Wegen:

```js
// a) Ereignis an document.body
document.body.dispatchEvent(new CustomEvent('collectionTreeConfirmed', {
  detail: { proposal_id: v.proposal_id, based_on_revision: v.revision, tree: bearbeiteterBaum },
}));

// b) Methode am Element. Sie meldet das Ergebnis zurück, das Ereignis nicht.
const erg = await document.querySelector('boerdi-chat')
  .confirmCollectionTree({ proposal_id: v.proposal_id, based_on_revision: v.revision, tree: bearbeiteterBaum });
// erg = { ok: true }  oder  { ok: false, grund: 'veraltet' }
```

Weg b ist zu empfehlen, weil nur er sagt, ob der Baum angekommen ist.

### `detail`

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `tree` | ja | Der Baum im Format v2. Am einfachsten: der empfangene `tree`, bearbeitet |
| `proposal_id` | nein | Aus dem Vorschlag. Fehlt sie, gilt der jüngste Vorschlag dieses Widgets |
| `based_on_revision` | empfohlen | `revision` des Vorschlags, auf dem die Bearbeitung beruht |

### Verhalten

Die Rückgabe darf **beliebig oft je Vorschlag** gehen, zum Beispiel live während der Bearbeitung.
Es gilt der jüngste Stand.

Was mit dem Baum geschieht, hängt vom Entwurf im Chat ab:
- **Der Entwurf ist noch offen:** Der Chat übernimmt den Baum an Ort und Stelle. Er zeigt dazu
  „Aus der Bearbeitungsansicht übernommen“, und die Person kann das rückgängig machen.
- **Der Entwurf ist nicht mehr offen** (beantwortet oder übernommen): Der Chat legt einmal einen
  neuen Entwurf mit diesem Baum an. Das erscheint im Chat als neuer Schritt.
  - Weitere Bäume mit derselben `proposal_id` gehen an diesen neuen Entwurf.
  - Der neue Entwurf meldet sich danach mit einer eigenen `proposal_id`.

### Ergebnis (`grund` bei `ok: false`)

| `grund` | Bedeutung | Was tun |
|---|---|---|
| `aus` | Die Seite hat `collection-tree-events="false"` gesetzt | Attribut entfernen oder auf `true` setzen |
| `ungueltig` | `detail` oder `tree` ist kein Objekt | Aufruf prüfen |
| `unbekannt` | Dieses Widget kennt den Vorschlag nicht, etwa nach einem Gesprächswechsel | Auf den nächsten Vorschlag warten |
| `veraltet` | Die Person hat den Entwurf im Chat inzwischen selbst geändert, oder `based_on_revision` ist älter als der jüngste Vorschlag. Ihr Stand gilt | Den neuen Vorschlag abwarten (er ist schon unterwegs) und dort weiterarbeiten |
| `wartet` | Der Chat legt den Entwurf gerade neu an | Kurz warten und erneut senden |
| `abgelehnt` | Der Baum hat die Prüfung nicht bestanden oder ist zu groß (Abschnitt 5) | Baum korrigieren |
| `fehler` | Netz oder Server | Später erneut senden |

## 4. Das Format: Themenbaum v2

`tree` folgt dem Format v2 des Themenbaumgenerators (`topic-tree-generator`, `schema_version`
`"2.0"`). Formale Schemas für beide Ereignisse:
- `docs/schemas/collection-tree-proposed.schema.json`
- `docs/schemas/collection-tree-confirmed.schema.json`

### Beispiel (so erzeugt es der Chat)

```json
{
  "metadata": {
    "title": "Optik",
    "description": "Licht und seine Ausbreitung",
    "schema_version": "2.0",
    "version": "v1",
    "author": "BOERDi",
    "created_at": "2026-12-15T17:32:00+00:00",
    "vocab_labels": {
      "http://w3id.org/openeduhub/vocabs/discipline/460": "Physik",
      "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1": "Sekundarstufe I",
      "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher": "Lehrer/in"
    },
    "generation": {
      "frame": {
        "discipline_uri": ["http://w3id.org/openeduhub/vocabs/discipline/460"],
        "educational_context_uri": ["http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"],
        "intended_end_user_role_uri": ["http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"]
      }
    }
  },
  "collection": [
    {
      "key": "k1",
      "nodeId": "4f1c2a3b-5d6e-4f70-8a9b-0c1d2e3f4a5b",
      "title": "Ausbreitung des Lichts",
      "shorttitle": "Ausbreitung des",
      "status": "unchanged",
      "properties": {
        "cm:title": ["Ausbreitung des Lichts"],
        "ccm:collectionshorttitle": ["Ausbreitung des"],
        "cm:description": ["Geradlinige Ausbreitung, Schatten"],
        "cclom:general_keyword": ["Licht", "Schatten"],
        "ccm:taxonid": ["http://w3id.org/openeduhub/vocabs/discipline/460"],
        "ccm:educationalcontext": ["http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"],
        "ccm:educationalintendedenduserrole": ["http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"]
      },
      "contents": [],
      "subcollections": [
        {
          "key": "k1-1",
          "title": "Lichtquellen",
          "shorttitle": "Lichtquellen",
          "status": "new",
          "properties": {
            "cm:title": ["Lichtquellen"],
            "ccm:collectionshorttitle": ["Lichtquellen"],
            "ccm:taxonid": ["http://w3id.org/openeduhub/vocabs/discipline/460"],
            "ccm:educationalcontext": ["http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"],
            "ccm:educationalintendedenduserrole": ["http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"]
          },
          "contents": [],
          "subcollections": []
        }
      ]
    },
    {
      "key": "k2",
      "title": "Farben",
      "shorttitle": "Farben",
      "status": "suggested",
      "confidence": 0.7,
      "properties": {
        "cm:title": ["Farben"],
        "ccm:collectionshorttitle": ["Farben"],
        "ccm:taxonid": ["http://w3id.org/openeduhub/vocabs/discipline/460"],
        "ccm:educationalcontext": ["http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"],
        "ccm:educationalintendedenduserrole": ["http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"]
      },
      "contents": [],
      "subcollections": []
    }
  ],
  "unassigned": []
}
```

### Was mitgeht und was nicht

- **Mit:** der ganze Baum v2, wie der Chat ihn hält — je Knoten `key`, `title`, `shorttitle`,
  `nodeId` (falls die Sammlung in WLO schon besteht), `status`, `confidence`, `origin`,
  `properties` (auch die Zielgruppe `ccm:educationalintendedenduserrole`), `contents`; dazu
  `metadata` mit `vocab_labels` und dem Rahmen `generation.frame` (Fach, Stufe, Zielgruppe) sowie
  `unassigned`. Auch Felder, die der Chat beim Anlegen in WLO noch nicht nutzt (`shorttitle`,
  `nodeId`, Zielgruppe), gehen vollständig mit und bleiben beim Rückweg erhalten.
- **Nicht mit:** die Angaben, die nur der Chat braucht (`metadata.generation.boerdi`: Namen der
  Materialien, Fundstellen, Systemfelder). `generation` trägt im Vorschlag nur `frame`.
- **Nur Vokabularwerte:** Fach, Stufe und Zielgruppe stehen ausschließlich als URIs aus den
  OEH/SkoHub-Vokabularen im Baum (Schnappschuss wie im Themenbaumgenerator). Ein Fach oder eine
  Stufe als Freitext, die das Vokabular nicht kennt, bleibt im Chat und geht nie in ein Ereignis.
- **Materialien:** `contents`/`unassigned` tragen nur die Nummer (`id`) und `nodeId`, keine Namen.
  Wie die Redaktion Materialien künftig sieht, ist noch offen.

### `metadata`

| Feld | Bedeutung |
|---|---|
| `title` | Titel des ganzen Baums (bis 120 Zeichen). Er wird zur Wurzelsammlung |
| `description` | Beschreibung des Baums (bis 300 Zeichen) oder fehlt |
| `version` | Fassung des Entwurfs |
| `vocab_labels` | Anzeigenamen der vorkommenden Vokabular-URIs. Nur zur Anzeige; zählen tun die URIs |
| `generation.frame` | Die **einmaligen Vorgaben für alle Knoten**: Fach (`discipline_uri`), Bildungsstufe (`educational_context_uri`), Zielgruppe (`intended_end_user_role_uri`), je eine Liste von URIs |

Zum Rahmen (`generation.frame`, die „Vorgaben für alle Knoten“):
- Der Chat schreibt die Rahmenwerte zusätzlich an jeden Knoten, der keinen eigenen Wert hat. Wer nur
  die Knoten liest, sieht also schon die vollständigen Werte.
- Ändert die Redaktion den Wert an einem einzelnen Knoten, gilt er nur dort.

**Mehrere Werte je Feld** (seit 16.12.2026 auch im Chat wählbar):
- Rahmen und Knoten können mehrere Fächer, Stufen und Zielgruppen tragen, z. B. Sekundarstufe I
  **und** II. Das Format ist dafür unverändert — die Felder waren schon immer Listen.
- Der Chat nimmt beim Rückweg alle Werte an: bis 500 je Feld (mehr als jedes Vokabular hat),
  doppelte fallen weg. Nur wenn der Chat den Baum neu erzeugen oder vertiefen lässt, gibt er dem
  Verfahren höchstens 20 je Feld mit (mit Hinweis im Chat); der Entwurf selbst behält alle —
  auch wenn das Verfahren die gekürzten 20 als Rahmen zurückgibt, und neue Knoten mit diesen 20
  bekommen die vollen Werte.
- Bitte alle Werte anzeigen und alle zurückgeben, nicht nur den ersten — sonst gehen die übrigen
  beim Zurückspielen verloren.

**Wann ein Knoten dem Rahmen folgt** — Beispiel: der Rahmen sagt Fach = Mathematik, die Redaktion
ändert ihn auf Mathematik + Physik:

| Knoten | Wert am Knoten | Ergebnis |
|---|---|---|
| A | nichts eingetragen | übernimmt Mathematik + Physik |
| B | genau Mathematik (= der alte Rahmen) | übernimmt Mathematik + Physik |
| C | Chemie (eigener Wert) | bleibt Chemie |

Ein Knoten folgt also, wenn er leer ist oder genau dieselben Werte trägt wie der alte Rahmen. Die
Reihenfolge zählt nicht: „Physik, Mathematik“ = „Mathematik, Physik“. Wer das Fach für alle Knoten
ändern will, ändert es deshalb nur in `generation.frame`.

**Leere Listen:**
- Rahmen mitgeschickt, alle drei Listen leer → die Vorgaben werden **gelöscht**. Knoten, die nur dem
  Rahmen folgten (A und B), verlieren den Wert; Knoten mit eigenem Wert (C) behalten ihn.
- Rahmen gar nicht mitgeschickt → nichts ändert sich, der Rahmen des Chats bleibt.
- Leere Liste an einem einzelnen Knoten → löscht nichts, sondern heißt „wie der Rahmen“.

### Ein Knoten (`collection[]`, `subcollections[]`)

| Feld | Bedeutung |
|---|---|
| `key` | Kennung des Knotens, `^[A-Za-z0-9_-]{1,64}$`, eindeutig im Baum. **Bitte beim Bearbeiten behalten**: Daran erkennt der Chat einen Knoten wieder, auch wenn er umbenannt oder verschoben wurde. Neue Knoten bekommen eine neue, freie Kennung |
| `nodeId` | UUID der Sammlung in WLO, falls es sie schon gibt; sonst fehlt das Feld |
| `title` | Titel (bis 120 Zeichen). Wird im Repository zu `cm:title` |
| `shorttitle` | Kurztitel (bis 20 Zeichen). Ohne Angabe bildet der Chat ihn aus dem Titel. Wird zu `ccm:collectionshorttitle` |
| `status` | Bearbeitungsstand gegenüber dem Ausgangsbaum: `new`, `unchanged`, `changed`, `moved` (anderer Elternpunkt), `suggested` (Vorschlag der KI, noch nicht bestätigt) |
| `confidence` | 0–1, nur bei `suggested`: wie sicher die KI ist |
| `origin` | Herkunft des Knotens (z. B. aus welcher Gliederung), wenn bekannt |
| `properties` | edu-sharing-Eigenschaften, **jeder Wert eine Liste von Strings** (unten) |
| `contents` | Zugeordnete Materialien (unten) |
| `subcollections` | Unterknoten, gleiche Form |

`properties`, die der Chat setzt und liest:

| Schlüssel | Inhalt | Grenzen |
|---|---|---|
| `cm:title` | gleich `title` | – |
| `ccm:collectionshorttitle` | gleich `shorttitle` | – |
| `cm:description` | Beschreibung, ein Eintrag | 300 Zeichen |
| `cclom:general_keyword` | Schlagworte | 8 Stück à 40 Zeichen |
| `ccm:taxonid` | Fach: URIs aus `discipline` oder der Hochschulfächersystematik | 500 Werte |
| `ccm:educationalcontext` | Bildungsstufe: URIs aus `educationalContext` | 500 Werte |
| `ccm:educationalintendedenduserrole` | Zielgruppe: URIs aus `intendedEndUserRole` | 500 Werte |

Zu den `properties`:
- Weitere Schlüssel dürfen im Baum stehen. Der Chat übernimmt sie aber nicht in seinen Entwurf.
- Die URIs stammen aus den OEH-Vokabularen (`http://w3id.org/openeduhub/vocabs/...`).
- `ccm:taxonid`, `ccm:educationalcontext` und `ccm:educationalintendedenduserrole` tragen oft mehr
  als einen Wert (siehe oben „Mehrere Werte je Feld“ und „Leere Listen“).

Zu `contents`:
- Einträge haben die Form `{ "id": "3", "nodeId": "…", "confidence": 0.8 }`.
- `id` ist die Nummer, unter der der Chat das Material kennt. Die Redaktion kann Einträge zwischen
  Knoten **verschieben oder entfernen**, aber keine neuen anlegen: Einträge, deren `id` der Chat
  nicht kennt, fallen mit einem Hinweis weg.
- `nodeId` setzt immer der Chat aus seinem eigenen Stand. Ein Wert aus der Redaktion zählt nicht.

`unassigned` enthält Materialien ohne Knoten, in derselben Form wie `contents`.

`changes`, `questions` und `warnings` kann der Generator liefern. Beim Rückweg liest der Chat sie
nicht.

## 5. Was der Chat beim Rückweg prüft

Der zurückgegebene Baum gilt als Eingabe der Person, nicht als Anweisung. Das Backend prüft ihn:

| Prüfung | Folge bei Verstoß |
|---|---|
| Form v2 (Pflichtfelder, Typen) | `abgelehnt` |
| Tiefe höchstens 4 Ebenen, oben höchstens 30 Knoten, je Knoten höchstens 15 Unterknoten, insgesamt höchstens 250 | `abgelehnt` |
| `key` nach Muster und eindeutig | `abgelehnt` |
| Größe des ganzen Baums (höchstens 1 000 000 Bytes als JSON in UTF-8) | `abgelehnt` |
| Texte zu lang (Titel, Kurztitel, Beschreibung, Schlagworte) | gekürzt, mit Hinweis |
| Vokabular-URIs, die der Chat nicht kennt | fallen weg, mit Hinweis |
| Materialien, die der Chat nicht kennt | fallen weg, mit Hinweis |

Ein abgelehnter Baum ändert nichts am Entwurf im Chat.

## 6. Ablauf an einem Beispiel

1. Die Person lässt im Chat einen Themenbaum „Optik“ entwerfen. Die Redaktion bekommt
   `collectionTreeProposed` mit `proposal_id: "b-123"`, `revision: 1` und `intent: "update"`.
2. Die Person drückt „In großer Ansicht bearbeiten“. Es kommt ein Ereignis mit `revision: 2` und
   `intent: "edit"`, und die Redaktion öffnet ihre Ansicht.
3. In der Ansicht benennt jemand „Farben“ in „Farben und Spektrum“ um. Die Redaktion ruft
   `confirmCollectionTree({proposal_id: "b-123", based_on_revision: 2, tree})` und bekommt
   `{ok: true}`. Der Entwurf im Chat zeigt den neuen Titel.
4. Die Person ändert parallel im Chat einen anderen Knoten. Die nächste Rückgabe der Redaktion mit
   `based_on_revision: 2` bekommt deshalb `{ok: false, grund: "veraltet"}`. Kurz darauf kommt
   `revision: 3` mit dem Stand aus dem Chat, und die Redaktion arbeitet auf ihm weiter.

## 7. Grenzen und offene Punkte

- **Kein Schreiben nach WLO** über diese Anbindung (siehe oben).
- **Nur im selben Browserfenster.** Die Ereignisse laufen im DOM. Die Redaktion muss das Widget
  selbst einbetten; ein Chat in einem anderen Tab oder Fenster erreicht sie nicht.
- **Ein Vorschlag pro Entwurf.** Ein neuer Entwurf im Chat bekommt eine neue `proposal_id`. Die
  Redaktion entscheidet selbst, ob sie mehrere zugleich zeigt.
- **Ereignisse verwalten** (welche Seite welche Ereignisse bekommt, einstellbar im Studio) ist
  angedacht, aber noch nicht gebaut.

Fragen und Wünsche bitte an das Chatbot-Team. Die Entscheidungen hinter dieser Anbindung stehen im
Plan `docs/plans/2026-12-15-themenbaum-redaktion-events.md`.
