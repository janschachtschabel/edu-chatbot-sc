"""Review G2 (MINOR 4): die Führung als Ablauf Ende zu Ende durch den echten Zug-Graphen.

Tour aus, Führung an, echtes Postgres (Sitzung, Nachrichten, Vorgang): der Tour-Chip der Begrüßung
(``Web-Tour starten`` mit ``tour_action: start``) startet die Führung, der Seiten-Ping auf der
Startseite bringt die Gruppenwahl, ein Seitenwechsel zeigt sie erneut (G2d), der Chip „Bin mir
nicht sicher“ zählt wie getippt (G2a). Kein Modell: die Sicherheitsprüfung nur mit dem Regex-Gate.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from boerdi.api.schemas import ChatRequest, Environment, SafetyDecision
from boerdi.graph.state import TurnContext
from tests import pg_utils
from tests.test_fuehrung_durchspiel import grenz_sicht, grenze  # noqa: F401 — Fixture
from tests.test_fuehrung_wie_tour import CFG, ROH

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_g2_fuehrung_graph"
_SID = "bb-g2fuehrung0123456"


@pytest.fixture(scope="module")
def db_url():
    pg_utils.create_migrated_db(_DB)
    yield pg_utils.sqlalchemy_url(_DB)
    pg_utils.drop_db(_DB)


@pytest.fixture
def fuehrung_an(monkeypatch):
    from boerdi.graph.nodes import preflight as preflight_mod
    from boerdi.graph.nodes import tour as tour_mod
    from boerdi.services.ablauf import ausloeser
    from boerdi.services.rate_limits import RateVerdict
    from boerdi.services.safety.regex_gate import regex_gate

    async def frei(*_a, **_k):
        return RateVerdict(allowed=True)

    async def regex(text, signals, **_k):
        return SafetyDecision(risk_level="high" if regex_gate(text, signals or []).enforced_pattern
                              else "low")

    monkeypatch.setattr(tour_mod, "load_website_tour_config", lambda: {**CFG, "enabled": False})
    monkeypatch.setattr(ausloeser, "_roh_liste", lambda: [{**ROH, "aktiv": True}])
    monkeypatch.setattr(preflight_mod, "check_rate_limit", frei)
    monkeypatch.setattr(preflight_mod, "assess_safety", regex)


def _zuege(url: str, anfragen: list[ChatRequest]):
    from boerdi.db.session import make_engine, make_session_factory
    from boerdi.graph.build import build_turn_graph, run_turn
    from boerdi.settings import Settings

    async def ablauf():
        engine = make_engine(Settings(_env_file=None, database_url=url,
                                      db_pool_size=2, db_max_overflow=0))
        antworten = []
        try:
            for req in anfragen:
                async with make_session_factory(engine)() as session:
                    state = await run_turn(build_turn_graph(session=session),
                                           TurnContext(req=req))
                    antworten.append(state.get("early_response") or state.get("response"))
        finally:
            await engine.dispose()
        return antworten

    return asyncio.run(ablauf())


def _req(message: str, seite: str, sid: str = _SID, **mehr) -> ChatRequest:
    env = {"page": seite, "locale": "de", **mehr.pop("env", {})}
    return ChatRequest(session_id=sid, message=message, environment=Environment(**env), **mehr)


def test_tour_chip_ping_und_text_chip_durch_den_ganzen_zug(db_url, fuehrung_an):
    from boerdi.domain import tour

    start, ping = _zuege(db_url, [
        _req("Web-Tour starten", "/impressum/", env={"tour_action": "start"}),
        _req("[ablauf-seite]", "/home/", env={"page_event": "ablauf_seite"})])
    intro = tour.render("intro", CFG)
    assert start.content == intro["text"]
    # FS-1 (Entscheid 20.11. abends): die volle Adresse wie der Chip der Tour, nicht ``/home/``
    assert start.quick_replies == ["__fuehrung__|" + intro["quick_replies"][0].split("|", 1)[1]]
    assert start.quick_replies == ["__fuehrung__|Zur Startseite|" + CFG["base_host"] + "/home/"]
    gruppe = tour.render("group", CFG)
    assert ping.content == gruppe["text"]
    assert [q.split("|")[1] for q in ping.quick_replies] == gruppe["quick_replies"]

    [erneut] = _zuege(db_url, [_req("[ablauf-seite]", "/impressum/",
                                    env={"page_event": "ablauf_seite"})])
    assert erneut.content == gruppe["text"]                       # G2d

    _, _label, aktion, params = ping.quick_replies[-1].split("|", 3)
    [hinweis] = _zuges_chip(db_url, aktion, json.loads(params))
    assert hinweis.content == tour.render("group", CFG, kind="unsure")["text"]   # G2a


def _zuges_chip(url, aktion, params):
    return _zuege(url, [_req("Bin mir nicht sicher", "/home/", action=aktion,
                             action_params=params)])


def test_fs2_nach_dem_kontext_gruss_startet_der_tour_chip_die_fuehrung(db_url, fuehrung_an,
                                                                       monkeypatch):
    """FS-2 (Plan 2026-11-20, F0), die Serverseite: am Gesprächsanfang geht dem Tour-Chip der
    Kontext-Ping des Widgets voraus (Seitengruß, ``context_open_initial``). Der Gruß, sein Vermerk
    in der Sitzung und der Seitenkontext im Zug halten den Start nicht auf — der Chip startet die
    Führung an der aktuellen Seite. (Die Ursache von FS-2 lag im Widget: der Klick während des
    Pings fiel dort still weg, ``frontend/e2e/chip-waehrend-laden.spec.ts``.)"""
    from boerdi.domain import tour
    from boerdi.graph.nodes import context_greeting

    async def nicht_im_bestand(*_a, **_k):      # die Dublettenprüfung fragte sonst den MCP-Server
        return None

    monkeypatch.setattr(context_greeting, "find_existing_by_url", nicht_im_bestand)
    sid = "bb-fs2gruss0123456789"
    kontext = {"page_kind": "other", "page_host": "wp-test.wirlernenonline.de",
               "page_url": "https://wp-test.wirlernenonline.de/home/"}
    gruss, start = _zuege(db_url, [
        _req("[context-open]", "/home/", sid,
             env={"page_event": "context_open_initial", "page_context": kontext}),
        _req("Web-Tour starten", "/home/", sid,
             env={"tour_action": "start", "page_context": kontext})])
    assert gruss.content.strip(), "der Kontext-Gruß blieb aus — der Test prüfte dann nichts"
    assert gruss.debug.pattern.startswith("CTX:") and "skipped" not in gruss.debug.pattern
    gruppe = tour.render("group", CFG)
    assert start.content == gruppe["text"]
    assert [q.split("|")[1] for q in start.quick_replies] == gruppe["quick_replies"]


# ── Paket A (FS-3): Vorrang durch den ganzen Zug — die Tour ist AN ───────────────────────────────

def _tour_an(monkeypatch, *, fuehrung_aktiv: bool) -> None:
    from boerdi.graph.nodes import tour as tour_mod
    from boerdi.services.ablauf import ausloeser

    monkeypatch.setattr(tour_mod, "load_website_tour_config", lambda: {**CFG, "enabled": True})
    monkeypatch.setattr(ausloeser, "_roh_liste", lambda: [{**ROH, "aktiv": fuehrung_aktiv}])


def test_a_die_aktive_fuehrung_nimmt_chip_und_getippte_bitte_auch_wenn_die_tour_an_ist(
        db_url, fuehrung_an, monkeypatch):
    from boerdi.domain import tour

    _tour_an(monkeypatch, fuehrung_aktiv=True)
    intro = tour.render("intro", CFG)
    chip_ablauf = ["__fuehrung__|" + intro["quick_replies"][0].split("|", 1)[1]]

    [chip] = _zuege(db_url, [_req("Web-Tour starten", "/impressum/", "bb-a1chip0123456789ab",
                                  env={"tour_action": "start"})])
    assert (chip.content, chip.quick_replies) == (intro["text"], chip_ablauf)
    assert chip.tour is None                    # kein Tour-Zustand: das Widget tickt nicht

    [getippt] = _zuege(db_url, [_req("Kannst du die Tour starten?", "/impressum/",
                                     "bb-a1text0123456789ab")])
    assert (getippt.content, getippt.quick_replies) == (intro["text"], chip_ablauf)
    assert getippt.tour is None


def test_a_ist_die_fuehrung_aus_gilt_die_eingebaute_tour(db_url, fuehrung_an, monkeypatch):
    from boerdi.domain import tour

    _tour_an(monkeypatch, fuehrung_aktiv=False)
    intro = tour.render("intro", CFG)

    [chip] = _zuege(db_url, [_req("Web-Tour starten", "/impressum/", "bb-a2chip0123456789ab",
                                  env={"tour_action": "start"})])
    assert (chip.content, chip.quick_replies) == (intro["text"], intro["quick_replies"])
    assert chip.tour == {"active": True, "step": "intro", "group": ""}

    [getippt] = _zuege(db_url, [_req("Kannst du die Tour starten?", "/impressum/",
                                     "bb-a2text0123456789ab")])
    assert getippt.tour == {"active": True, "step": "intro", "group": ""}


def test_zweites_review_2_nach_dem_ausstieg_startet_die_getippte_bitte_die_fuehrung(
        db_url, fuehrung_an, monkeypatch):
    """Zweites F0/A-Review (Plan 2026-11-20), Befund 2: „Abbrechen“ in der Leiste ist ein Ausstieg —
    der Ablauf startet drei Züge lang nicht von selbst. Für die getippte Bitte um die Tour tritt
    die eingebaute Tour aber zurück (die Führung trägt die Phrase): ohne die Ausnahme im Vorlauf
    (``zug.text_ausloeser``) ginge der Zug an den normalen Chat, und weder Tour noch Führung
    starteten."""
    from boerdi.domain import tour
    from boerdi.graph import build
    from boerdi.services.ablauf import abbruch_zug

    async def nicht_weiter(*_a, **_k):
        raise AssertionError("der Vorlauf startete die Führung nicht — der Zug ging weiter")

    monkeypatch.setattr(build, "assess", nicht_weiter)
    _tour_an(monkeypatch, fuehrung_aktiv=True)
    sid = "bb-r2ausstieg0123456"
    intro = tour.render("intro", CFG)
    chip_ablauf = ["__fuehrung__|" + intro["quick_replies"][0].split("|", 1)[1]]

    start, _abbruch, getippt = _zuege(db_url, [
        _req("Web-Tour starten", "/impressum/", sid, env={"tour_action": "start"}),
        _req("Abbrechen", "/impressum/", sid, action=abbruch_zug.AKTION),
        _req("Kannst du die Tour starten?", "/impressum/", sid)])
    assert (start.content, start.quick_replies) == (intro["text"], chip_ablauf)
    assert (getippt.content, getippt.quick_replies) == (intro["text"], chip_ablauf)
    assert getippt.tour is None                 # die Führung, nicht die eingebaute Tour


# ── Durchtest-Befund B-1 (21.11.): Führung = Tour auch an der HTTP-Grenze, live = Verlauf ────────

def _zug_grenze_verlauf(url: str, req: ChatRequest):
    """Ein Zug durch den echten Graphen und weiter wie ``POST /api/chat`` (``api/chat.chat``:
    Stand des Laufs, Nachlauf fürs Widget, ``antwort_fuer``) — dazu der Verlauf, wie
    ``GET /api/sessions/{id}/messages`` ihn dem Widget gibt."""
    from boerdi.api import chat as chat_api
    from boerdi.api.publikum import antwort_fuer, verlauf_fuer
    from boerdi.db.session import make_engine, make_session_factory
    from boerdi.graph.build import build_turn_graph, run_turn
    from boerdi.services.db_sessions import get_messages
    from boerdi.services.widget_postprocess import _postprocess_response_for_widget_modes
    from boerdi.settings import Settings

    async def ablauf():
        engine = make_engine(Settings(_env_file=None, database_url=url,
                                      db_pool_size=2, db_max_overflow=0))
        try:
            async with make_session_factory(engine)() as session:
                state = await run_turn(build_turn_graph(session=session), TurnContext(req=req))
                resp = chat_api._anmeldestand(
                    state.get("early_response") or state.get("response"), req, state)
                fertig = antwort_fuer(await _postprocess_response_for_widget_modes(req, resp),
                                      False)
            async with make_session_factory(engine)() as session:
                verlauf = verlauf_fuer(await get_messages(session, req.session_id), False)
        finally:
            await engine.dispose()
        return fertig, verlauf

    return asyncio.run(ablauf())


_B1_START = {"env": {"tour_action": "start"}}     # die Nachstellung aus dem Durchtest: Tour-Chip …
_B1_SEITE = "/home/redaktionen/"                  # … auf einer Zielgruppenseite


def test_b1_an_der_http_grenze_traegt_die_fuehrung_die_links_der_tour(
        db_url, fuehrung_an, grenze, monkeypatch):  # noqa: F811 — Fixture
    """Durchtest 21.11., Befund B-1: der Nachlauf fürs Widget nahm dem festen Text des Ablaufs
    die Link-Zeilen (``web_links``, Linkbox); die Tour behielt sie."""
    _tour_an(monkeypatch, fuehrung_aktiv=True)
    ablauf, _ = _zug_grenze_verlauf(db_url, _req(
        "Web-Tour starten", _B1_SEITE, "bb-b1ablauf012345678", **_B1_START))
    _tour_an(monkeypatch, fuehrung_aktiv=False)
    tour_antwort, _ = _zug_grenze_verlauf(db_url, _req(
        "Web-Tour starten", _B1_SEITE, "bb-b1tour01234567890", **_B1_START))

    assert tour_antwort.tour and ablauf.tour is None and ablauf.ui.fester_text
    assert tour_antwort.content.count("](" + CFG["base_host"] + "/") >= 3   # es gibt Links
    assert grenz_sicht(ablauf) == grenz_sicht(tour_antwort)
    assert grenze == []                                        # keine Rückfall-Suche


def test_b1_die_blase_der_fuehrung_sieht_live_aus_wie_im_verlauf(
        db_url, fuehrung_an, grenze):  # noqa: F811 — Fixture
    """B-1, zweite Wirkung: der Verlauf trägt den ganzen Text und keine Linkbox — nach dem
    Neuladen sah dieselbe Blase anders aus als live."""
    live, verlauf = _zug_grenze_verlauf(db_url, _req(
        "Web-Tour starten", _B1_SEITE, "bb-b1verlauf01234567", **_B1_START))
    blase = [n for n in verlauf if n["role"] == "assistant"][-1]
    assert live.ui.fester_text and blase["ui"].get("fester_text") is True
    assert blase["content"] == live.content
    assert blase["ui"].get("ui_bloecke", []) == [b.model_dump() for b in live.ui.ui_bloecke]
    assert blase["ui"].get("web_links", []) == [link.model_dump() for link in live.web_links]
