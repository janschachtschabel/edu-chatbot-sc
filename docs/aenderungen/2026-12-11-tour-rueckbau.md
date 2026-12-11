# 2026-12-11 – Alte Web-Tour ausgebaut, Start-Chips typisiert

Branch `tour-rueckbau`. Die eingebaute Web-Tour (Graph-Knoten `tour`, Bereich
`01-base/website-tour`, `TourController` im Widget) ist ausgebaut. Die Führung über die Webseite
läuft nur noch als Ablauf `06-ablaeufe/fuehrung`. Damit Begrüßung und Abläufe ohne Sonderfeld
zusammenpassen, sind die Start-Chips der Begrüßung jetzt typisiert.

## Entscheide

- **E1:** Ein Start-Chip hat eine Art: `text` (sendet die Beschriftung) oder `ablauf` (startet den
  Ablauf im Feld `ablauf`). `tour_reply`/`tour_chip` entfallen. Alte Felder (`quick_replies`,
  `quick_replies_en`, `tour_reply`, `tour_reply_en`, `tour_chip` am Ablauf) werden beim Lesen
  übersetzt bzw. still verworfen: der frühere Tour-Chip wird zum Ablauf-Chip der Führung.
- **E2:** Ablauf-Chips gibt es in der Begrüßung und auf Seiten-Pills der Kontext-Aktionen
  (Art `ablauf`).
- **E3:** Die Spalte `sessions.tour_state` bleibt vorerst; eine spätere Migration entfernt sie.
  Ebenso bleiben `Environment.tour_action`, `ChatResponse.tour` und leere `tour_reply*` in
  `GET /api/config/guide-mode`, damit gecachte alte Widget-Bündel weiterlaufen
  (`docs/offene-befunde-und-todo.md` §5).

## Was sich ändert

- **Backend**
  - Neu `domain/startchips.py` (Modell, Übersetzung der alten Form, Darstellung als Quick-Reply)
    und `services/ablauf/startchip.py` (wo ein Ablauf als Start-Chip steht, Begrüßung fürs Widget).
  - Ein Ablauf-Chip ist die Direktaktion `ablauf_starten` mit `chip: true`. Er erscheint nur, wenn
    der Ablauf an ist, einen Knopf-Auslöser hat und keine Pflichtfelder verlangt. „Prüfen“ sagt
    am Ablauf, wenn ein Start-Chip nicht erscheint.
  - Die Ausstiegssperre (drei Züge) lässt die getippte Wendung eines Ablaufs durch, der als
    Start-Chip der Begrüßung steht und einen Knopf hat — wie bisher beim Tour-Chip.
  - Altes Bündel: `tour_action: start` startet den ersten Ablauf-Chip der Begrüßung; der Tick
    bekommt eine leere Antwort mit `tour.active = false`.
  - Graph: Knoten `tour` weg, `setup → ablauf_seite`.
  - Liste der Abläufe: `startchip_in` (etwa `["begruessung", "home"]`) statt `tour_chip`/`tour_stand`.
  - Gelöscht: `domain/tour.py`, `tour_i18n.py`, `graph/nodes/tour.py`,
    `seeds/01-base/website-tour.yaml`, `scripts/fuehrung_aus_tour.py`, die Tour-Tests.
  - Neu `scripts/fuehrung_host.py` (stellt alle Adressen der Führung auf einen anderen Host um)
    und `tests/fixtures/fuehrung-mitschrift.json` (Mitschrift der früheren Tour; der
    Durchspiel-Test vergleicht die Führung Zug für Zug damit).
  - Seeds: `welcome-config.yaml` mit `start_chips` (dritter Chip startet die Führung),
    `fuehrung.yaml` ab Werk eingeschaltet.
  - Vertrag `docs/api/openapi-v1.json` neu erzeugt (`StartChipIn`, `startchip_in`,
    `start_chips`; `tour_chip` weg), Zusatz in `docs/api/bewusste-vertragszusaetze.md`.
- **Studio**
  - „Begrüßung“: eine Liste „Start-Chips“ (Beschriftung de/en, Art, Ablauf) statt der
    Quick-Reply-Listen und des Tour-Chip-Felds. Die Markierung „Tour-Chip“ an Listeneinträgen
    (`x-marker`) ist samt Mechanik entfernt.
  - Seite „Tour & Lotse“ heißt „Lotse“; der Reiter „Website-Tour“ ist weg.
  - „Kontext-Aktionen“: Seiten-Pills der Art `ablauf` mit Feld „Ablauf“.
  - „Abläufe“: die Liste zeigt „Start-Chip (Begrüßung, Seiten-Pill home)“.
  - Architekturansicht: Knoten `ablauf_seite` statt `tour`.
- **Widget**
  - `TourController`, Tour-Tick und das Merkzeichen `boerdi_tour_active` sind weg (ein alter Wert
    wird beim Start still gelöscht). Der Eulen-Kopf startet die Führung über den ersten
    Ablauf-Chip der Begrüßung.
  - Ein per `?bsid=` übernommener Aufruf bekommt weiterhin keinen Kontext-Gruß.
  - `isTourMessage` bleibt für wiederhergestellte alte Verläufe.
- **Doku:** `docs/ablaeufe.md` (Start-Chips statt `tour_chip`, Beispiel Führung),
  `docs/uebergabe-betrieb.md` §15 (Deploy-Hinweis, `fuehrung_host.py`),
  `docs/einbindung-kurzanleitung.md` (Felder der Begrüßung), `docs/offene-befunde-und-todo.md`.

## Deploy

- Keine Migration, keine neue Umgebungsvariable. Backend, Studio und Widget-Bündel zusammen.
- Werksabgleich: `01-base/website-tour` fällt weg (eine angepasste Fassung bleibt verwaist),
  Begrüßung und Führung kommen neu. Eine eigene, ausgeschaltete Fassung der Führung einschalten
  oder zur Werksfassung wechseln — sonst fehlt ihr Start-Chip.
- Einzelheiten: `docs/uebergabe-betrieb.md` §15, „Deploy ‚Tour-Rückbau, Start-Chips‘“.
