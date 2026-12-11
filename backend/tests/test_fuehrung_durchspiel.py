"""Plan 2026-11-20, G2: die Führung als Ablauf Zug für Zug — seit dem Tour-Rückbau (Plan
2026-12-11) gegen die Mitschrift der eingebauten Tour (``tests/fixtures/fuehrung-mitschrift.json``).

Die Mitschrift entstand am 11.12., als die Tour noch lief: dieselben Eingaben, wie das Widget sie
schickte, je Zug, was erschien — Text, Chips (Beschriftung, Reihenfolge, Ziel) oder dass der Zug an
die KI ging; dazu dasselbe an der HTTP-Grenze (Durchtest-Befund B-1, 21.11.: nach dem Nachlauf fürs
Widget, ``services/widget_postprocess``, und ``antwort_fuer``; dort verlor der feste Text des
Ablaufs seine Links). Bis dahin liefen beide Maschinen echt nebeneinander, und die Führung zeigte in
jedem Zug dasselbe — die Mitschrift hält diesen Stand fest.

Der Ablauf bekommt die Eingaben, wie das Widget sie schickt: den Startchip der Begrüßung (die
Direktaktion ``ablauf_starten`` mit ``chip: true``), einen Klick auf einen Chip, getippten Text und
einen Seitenaufruf als Seiten-Ping, solange sein Stand es verlangt (``wartet_seite``, an der Frage
einer Führung auch ``wartet_wahl``). Ändert jemand den Führungs-Seed oder den Baukasten, fällt es
hier auf; ist die Änderung gewollt, gehört sie in die Mitschrift.
"""

from __future__ import annotations

import asyncio
import json
import pathlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest
import yaml

from boerdi.api.publikum import antwort_fuer
from boerdi.api.schemas import ChatRequest, ChatResponse, Environment, SafetyDecision
from boerdi.graph import state as state_mod
from boerdi.graph.nodes import preflight as preflight_mod
from boerdi.services import arbeitsstand
from boerdi.services import widget_postprocess as nachlauf_mod
from boerdi.services.ablauf import fortschritt, seite_zug
from boerdi.services.rate_limits import RateVerdict
from boerdi.services.safety.regex_gate import regex_gate
from tests.test_ablauf_zug import _S, umgebung  # noqa: F401 — Fixture

_SID = "sitzung-0123456789"
#: Die Beschriftung des Startchips der Begrüßung (``seeds/01-base/welcome-config.yaml``).
_START = "Führe mich systematisch durch die Webseite."
#: Die Mitschrift der eingebauten Tour (aufgenommen am 11.12., vor dem Rückbau).
#: Der Seed der Führung, wie das Werk ihn bringt.
ROH = yaml.safe_load((pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "fuehrung.yaml")
                     .read_text(encoding="utf-8"))
MITSCHRIFT = json.loads((pathlib.Path(__file__).parent / "fixtures" / "fuehrung-mitschrift.json")
                        .read_text(encoding="utf-8"))
KI = "→ KI"
#: Kein Zug: das Widget schickt nichts (keine laufende Tour, kein Stand, der pingt).
_NICHTS = ChatResponse(session_id=_SID, content="")

# Ein Weg: Startseite und Sprache, dann Eingaben — („seite“, Pfad), („chip“, Beschriftung),
# („alter_chip“, Beschriftung eines Chips aus einer früheren Antwort), („text“, getippt),
# („start“, Pfad: der Startchip erneut).
WEGE: dict[str, tuple[str, str, list[tuple[str, str]]]] = {
    "voll_lehrkraft": ("de", "/impressum/", [
        ("seite", "/home/"), ("chip", "Lehrkraft"), ("seite", "/home/oer-community/"),
        ("seite", "/bildungsinhalte/"), ("seite", "/fachportale/"), ("seite", "/impressum/"),
        ("seite", "/mitmachen/")]),
    "neu_laden_in_gruppenwahl": ("de", "/home/", [("seite", "/home/"), ("chip", "Redaktionen")]),
    "seitenwechsel_in_gruppenwahl": ("de", "/home/", [("seite", "/impressum/"),
                                                      ("chip", "Presse"),
                                                      ("seite", "/mitmachen/ueber-wlo/")]),
    "getippt_fehlversuch_dann_treffer": ("de", "/home/", [("text", "keine Ahnung"),
                                                          ("text", "Ich bin Lehrer")]),
    "unsicher_zweimal": ("de", "/home/", [("chip", "Bin mir nicht sicher"),
                                          ("chip", "Bin mir nicht sicher")]),
    "unsicher_dann_gruppe": ("de", "/home/", [("chip", "Bin mir nicht sicher"),
                                              ("chip", "Eltern")]),
    "unsicher_dann_fehlversuch": ("de", "/home/", [("chip", "Bin mir nicht sicher"),
                                                   ("text", "keine Ahnung")]),
    "fehlversuch_dann_unsicher": ("de", "/home/", [("text", "keine Ahnung"),
                                                   ("chip", "Bin mir nicht sicher")]),
    "fehlversuch_zweimal": ("de", "/home/", [("text", "keine Ahnung"), ("text", "Impressum")]),
    "einstieg_zielgruppenseite": ("de", "/home/redaktionen/", [
        ("seite", "/angebote/bildungs-api/"), ("seite", "/home/redaktionen/"),
        ("seite", "/mitmachen/faq/"), ("seite", "/mitmachen/")]),
    "einstieg_angebotsseite": ("de", "/angebote/bildungs-api/", [("seite", "/mitmachen/")]),
    "einstieg_mitmachen": ("de", "/mitmachen/", []),
    "ausloeser_waehrend_warten": ("de", "/impressum/", [("text", "starte die tour")]),
    "ausloeser_in_gruppenwahl": ("de", "/home/", [("text", "starte die tour"),
                                                  ("text", "starte die tour")]),
    "freitext_beim_warten": ("de", "/impressum/", [("text", "Was ist OER?"),
                                                    ("seite", "/home/")]),
    "neustart_mitten_drin": ("de", "/home/", [("chip", "Lehrkraft"),
                                              ("seite", "/home/oer-community/"),
                                              ("start", "/home/oer-community/")]),
    "nach_ende_neu": ("de", "/mitmachen/", [("start", "/home/")]),
    "englisch_voll": ("en", "/home/", [("chip", "Teachers"), ("seite", "/home/oer-community/"),
                                       ("seite", "/bildungsinhalte/"), ("seite", "/mitmachen/")]),
    "englisch_unsicher": ("en", "/home/", [("chip", "I'm not sure"), ("text", "Parents")]),
    # Review G2 (MINOR 4): die fehlenden Wege
    "nudge_im_zwischenstopp": ("de", "/home/", [("chip", "Lehrkraft"),
                                                ("seite", "/home/oer-community/"),
                                                ("seite", "/impressum/"),
                                                ("seite", "/bildungsinhalte/")]),
    "fehlversuch_seite_fehlversuch": ("de", "/home/", [("text", "keine Ahnung"),
                                                       ("seite", "/impressum/"),
                                                       ("text", "auch nicht")]),
    "fehlversuch_tour_chip_fehlversuch": ("de", "/home/", [("text", "keine Ahnung"),
                                                           ("start", "/home/"),
                                                           ("text", "auch nicht")]),
    "tour_chip_in_gruppenwahl": ("de", "/home/", [("start", "/home/redaktionen/")]),
    "home_ohne_schraegstrich": ("de", "/home", [("chip", "Lehrkraft")]),
    "einstieg_mitmachen_unterseite": ("de", "/mitmachen/faq/", []),
    "englisch_unsicher_zweimal": ("en", "/home/", [("chip", "I'm not sure"),
                                                   ("chip", "I'm not sure")]),
    "unsicher_seite_unsicher": ("de", "/home/", [("chip", "Bin mir nicht sicher"),
                                                 ("seite", "/impressum/"),
                                                 ("chip", "Bin mir nicht sicher")]),
    "krise_in_gruppenwahl": ("de", "/home/", [("text", "ich will nicht mehr leben")]),
    "krise_beim_warten": ("de", "/impressum/", [("text", "ich will nicht mehr leben"),
                                                 ("seite", "/home/")]),
    "alter_chip_nach_der_wahl": ("de", "/home/", [("chip", "Bin mir nicht sicher"),
                                                  ("chip", "Lehrkraft"),
                                                  ("alter_chip", "Bin mir nicht sicher")]),
    "ausloeser_im_einstieg_loesungen": ("de", "/home/redaktionen/", [("text", "starte die tour")]),
    "ausloeser_nach_umschau": ("de", "/home/redaktionen/", [("seite", "/angebote/bildungs-api/"),
                                                            ("text", "starte die tour")]),
    "gruppe_im_seitenschritt_getippt": ("de", "/home/", [("chip", "Lehrkraft"),
                                                         ("text", "Eltern")]),
    "englisch_ausloeser_in_gruppenwahl": ("en", "/home/", [("text", "start the tour"),
                                                           ("text", "start the tour")]),
    "umschau_dann_ausloeser_intro": ("de", "/impressum/", [("seite", "/impressum/"),
                                                           ("text", "rundgang")]),
}


def _sichtbar(antwort: ChatResponse | None) -> tuple[str, list[tuple[str, str]]] | str:
    """Was die Person sieht: Text und Chips (Beschriftung, Ziel) — oder ``KI``. Eine leere
    Antwort zeigt das Widget nicht."""
    if antwort is None:
        return KI
    chips = []
    for qr in antwort.quick_replies or []:
        teile = qr.split("|")
        if teile[0] in ("__guide__", "__fuehrung__"):
            chips.append((teile[1], teile[2]))
        else:
            chips.append((teile[1] if teile[0] == "__action__" else qr, ""))
    if not (antwort.content or "").strip() and not chips:
        return ("", [])
    return antwort.content.strip(), chips


@dataclass
class _Ablauf:
    sprache: str
    zustand: dict[str, Any] = field(default_factory=lambda: {"entities": {}})
    letzte: ChatResponse | None = None
    frueher: list[str] = field(default_factory=list)
    anfrage: ChatRequest | None = None      # die Anfrage des letzten Zuges (für die HTTP-Grenze)

    def _req(self, message: str, seite: str, **mehr) -> ChatRequest:
        env = {"page": seite, "locale": "en-US" if self.sprache == "en" else "de",
               **mehr.pop("env", {})}
        self.anfrage = ChatRequest(session_id=_SID, message=message,
                                   environment=Environment(**env), **mehr)
        return self.anfrage

    def _preflight(self, req: ChatRequest):
        """Der echte Vorlauf-Knoten (Sicherheitsprüfung nur mit dem Regex-Gate, ohne Netz):
        ``early_response`` oder ``None`` — dann ginge der Zug an die KI."""
        ctx = state_mod.TurnContext(req=req, session_state=self.zustand)
        aus = asyncio.run(preflight_mod.preflight(ctx, _S()))
        self.zustand = aus.session_state
        antwort = aus.early_response
        if antwort is not None:
            self.letzte = antwort
            self.frueher += antwort.quick_replies or []
        return antwort

    def _stand(self) -> dict[str, Any] | None:
        return fortschritt.stand(self.zustand["entities"], arbeitsstand.aufrufer_fuer(_SID),
                                 self.sprache)

    def eingabe(self, art: str, wert: str, seite: str):
        if art == "seite":
            stand = self._stand() or {}
            pingt = stand.get("status") == "wartet_seite" or (
                stand.get("status") == "wartet_wahl" and stand.get("fuehrung"))
            if not pingt:
                return _NICHTS
            antwort = asyncio.run(seite_zug.angekommen(_S(), self._req(
                "[ablauf-seite]", wert, env={"page_event": seite_zug.PING}), self.zustand))
            if (antwort.content or "").strip():
                self.letzte = antwort
                self.frueher += antwort.quick_replies or []
            return antwort
        if art == "start":
            return self._preflight(self._req(_START, wert, action="ablauf_starten",
                                             action_params={"ablauf": "fuehrung", "chip": True}))
        if art in ("chip", "alter_chip"):
            chips = (self.letzte.quick_replies if self.letzte else []) if art == "chip" \
                else self.frueher
            for qr in chips:
                _praefix, label, aktion, params = qr.split("|", 3)
                if label == wert:
                    return self._preflight(self._req(label, seite, action=aktion,
                                                     action_params=json.loads(params)))
            raise AssertionError(f"kein Chip {wert!r}")
        return self._preflight(self._req(wert, seite))


@pytest.fixture
def maschinen(umgebung, monkeypatch):  # noqa: F811 — Fixture
    async def nichts(*_a, **_k):
        return None

    async def frei(*_a, **_k):
        return RateVerdict(allowed=True)

    async def regex(text, signals, **_k):     # das Krisen-Gate offline, ohne Moderation
        hart = regex_gate(text, signals or []).enforced_pattern
        return SafetyDecision(risk_level="high" if hart else "low")

    monkeypatch.setattr(preflight_mod, "check_rate_limit", frei)
    monkeypatch.setattr(preflight_mod, "assess_safety", regex)
    monkeypatch.setattr(preflight_mod, "log_safety_event", nichts)
    monkeypatch.setattr(preflight_mod, "save_message", nichts)
    umgebung.katalog["wert"] = {"ablaeufe": [{**ROH, "aktiv": True}]}
    return umgebung


def _json(wert: Any) -> Any:
    """Wie die Mitschrift ihn speichert (Tupel als Listen)."""
    return json.loads(json.dumps(wert, ensure_ascii=False))


def _durchspielen(name: str, sicht: Callable[[Any, ChatResponse | None], Any],
                  feld: str) -> None:
    """Einen Weg im Ablauf fahren und je Zug ``sicht(maschine, antwort)`` mit dem Feld ``feld``
    der Mitschrift vergleichen. Ein Chip muss in der Tour dagestanden haben — sonst prüfte der Weg
    etwas, das niemand klicken konnte (die Mitschrift nahm es mit auf)."""
    sprache, start, eingaben = WEGE[name]
    a = _Ablauf(sprache)
    tour = MITSCHRIFT["wege"][name]
    zuege = [("start", start), *eingaben]
    assert len(tour) == len(zuege), f"{name}: die Mitschrift kennt einen anderen Weg"
    seite = start
    for nr, (art, wert) in enumerate(zuege):
        assert _json(sicht(a, a.eingabe(art, wert, seite))) == tour[nr][feld], \
            f"{name}, Zug {nr} ({art} {wert!r})"
        if art in ("seite", "start"):
            seite = wert


@pytest.mark.parametrize("name", sorted(WEGE))
def test_jeder_zug_zeigt_dasselbe_wie_die_tour(maschinen, name):
    _durchspielen(name, lambda _maschine, antwort: _sichtbar(antwort), "sichtbar")


# ── Durchtest-Befund B-1: dasselbe an der HTTP-Grenze ────────────────────────────────────────────

def an_der_grenze(req: ChatRequest, antwort: ChatResponse, *,
                  durchlaufen: bool = False) -> ChatResponse:
    """Was ``POST /api/chat`` (``api/chat.chat``) und das Strom-``result`` aus der Antwort eines
    Zuges machen: der Nachlauf fürs Widget, dann ``antwort_fuer``. Auf einer Kopie — die Maschinen
    lesen ihre letzte Antwort weiter.

    ``durchlaufen``: der Nachlauf fängt jeden Fehler und gibt dann seine Eingabe zurück — ein
    Vergleich danach prüfte nichts. Eine Antwort ohne Freibrief muss als Kopie zurückkommen."""
    kopie = antwort.model_copy(deep=True)
    fertig = asyncio.run(nachlauf_mod._postprocess_response_for_widget_modes(req, kopie))
    if durchlaufen:
        assert fertig is not kopie, "der Nachlauf lief nicht durch (Fehler geschluckt?)"
    return antwort_fuer(fertig, False)


def grenz_sicht(antwort: ChatResponse) -> tuple[Any, ...]:
    """Was das Widget von der fertigen Antwort bekommt: Text und Chips, dazu ausgelagerte Links,
    Karten und abgeleitete Blöcke (Linkbox)."""
    return (_sichtbar(antwort), [(link.title, link.url) for link in antwort.web_links],
            len(antwort.cards), [b.modul for b in antwort.ui.ui_bloecke])


@pytest.fixture
def grenze(monkeypatch):
    """Der Nachlauf mit dem Werksstand der Anzeige-Regeln (Zielzahl 2 der Schnellantworten) und
    ohne Netz. Eine Rückfall-Suche fände hier etwas — Karten unter einem Text der Führung fielen
    im Vergleich auf, und die Liste nennt die Nachricht dazu."""
    gesucht: list[str] = []

    async def suche(nachricht, *_a, **_k):
        gesucht.append(nachricht)
        return [{"node_id": "rueckfall", "node_type": "content", "title": "Treffer"}]

    monkeypatch.setattr(nachlauf_mod, "_fallback_inline_search", suche)
    monkeypatch.setattr(nachlauf_mod, "card_pipeline_v2_enabled", lambda: False)
    monkeypatch.setattr("boerdi.services.config_loader.load_display_rules_config",
                        lambda: {"quick_replies": {"max_count": 2}})
    return gesucht


@pytest.mark.parametrize("name", sorted(WEGE))
def test_b1_jeder_zug_zeigt_auch_an_der_http_grenze_dasselbe_wie_die_tour(maschinen, grenze, name):
    """Befund B-1: Text samt Links, Chips, ``web_links``, Karten und Blöcke — nach dem Nachlauf."""
    def sicht(maschine: Any, antwort: ChatResponse | None) -> Any:
        if antwort is None:
            return KI
        if antwort is _NICHTS:                  # kein Zug: nichts geht über die Grenze
            return grenz_sicht(antwort)
        return grenz_sicht(an_der_grenze(maschine.anfrage, antwort, durchlaufen=True))

    _durchspielen(name, sicht, "grenze")
    assert grenze == [], f"{name}: Rückfall-Suche unter einem festen Text ({grenze})"


# ── Review G2 (MAJOR 1/2): neben einem anderen wartenden Ablauf — die Tour kennt keinen ──────────

_ANDERER = {"id": "anderer", "titel": {"de": "Anderer"}, "aktiv": True,
            "ausloeser": [{"art": "knopf"}],
            "schritte": [{"id": "f", "typ": "nachricht", "text": {"de": "Wozu?"},
                          "schreibt": "zweck",
                          "optionen": [{"id": "a", "label": {"de": "A"}, "ziel": "e"}],
                          "freitext": {"schreibt": "zweck", "ziel": "e"}},
                         {"id": "e", "typ": "ende", "text": {"de": "Fertig."}}]}


def _anderer_startet(maschinen, a: _Ablauf) -> None:  # noqa: F811
    from boerdi.services.ablauf import zug

    maschinen.katalog["wert"] = {"ablaeufe": [{**ROH, "aktiv": True}, _ANDERER]}
    asyncio.run(zug.starten(_S(), a._req("", "/home/", action=zug.AKTION,
                                         action_params={"ablauf": "anderer"}), a.zustand))
    assert (a._stand() or {}).get("id") == "anderer"


def test_der_startchip_fragt_erst_wenn_ein_anderer_ablauf_wartet(maschinen):  # noqa: F811
    from boerdi.i18n import bot_text

    a = _Ablauf("de")
    _anderer_startet(maschinen, a)
    antwort = a.eingabe("start", "/home/", "/home/")
    assert [q.split("|")[1] for q in antwort.quick_replies] == [
        bot_text("de", "action.ablauf.neuStarten"), bot_text("de", "action.ablauf.hierWeiter")]
    assert (a._stand() or {}).get("id") == "anderer"


def test_ein_alter_chip_der_fuehrung_beantwortet_keinen_anderen_ablauf(maschinen):  # noqa: F811
    from boerdi.i18n import bot_text

    a = _Ablauf("de")
    a.eingabe("start", "/home/", "/home/")                  # Führung: Gruppenwahl mit Chips
    _anderer_startet(maschinen, a)
    antwort = a.eingabe("alter_chip", "Bin mir nicht sicher", "/home/")
    assert antwort.content == bot_text("de", "action.ablauf.wahlVeraltet")
    assert [q.split("|")[1] for q in antwort.quick_replies] == ["A"]
    assert (a._stand() or {}).get("status") == "wartet_wahl"
    assert not [t for t in (a._stand() or {}).get("teile") or [] if t["name"] == "zweck"]


def test_ein_altes_widget_buendel_startet_die_fuehrung_mit_tour_action(maschinen):  # noqa: F811
    """Plan 2026-12-11: ein noch gecachtes Bündel drückt den Tour-Chip als ``tour_action: start``
    — das zählt als der erste Ablauf-Chip der Begrüßung (``zug.startchip``)."""
    a = _Ablauf("de")
    antwort = a._preflight(a._req(_START, "/home/", env={"tour_action": "start"}))
    erwartet = MITSCHRIFT["wege"]["neu_laden_in_gruppenwahl"][0]["sichtbar"]
    assert _json(_sichtbar(antwort)) == erwartet
    assert (a._stand() or {}).get("id") == "fuehrung"
