"""Review G2 (MINOR 4): die Führung als Ablauf Ende zu Ende durch den echten Zug-Graphen.

Führung an, echtes Postgres (Sitzung, Nachrichten, Vorgang): der Startchip der Begrüßung (die
Direktaktion ``ablauf_starten`` mit ``chip: true``, bis Plan 2026-12-11 der Tour-Chip) startet die
Führung, der Seiten-Ping auf der Startseite bringt die Gruppenwahl, ein Seitenwechsel zeigt sie
erneut (G2d), der Chip „Bin mir nicht sicher“ zählt wie getippt (G2a). Was erscheinen muss, sagt
die Mitschrift der früheren Tour (``tests/fixtures/fuehrung-mitschrift.json``). Kein Modell: die
Sicherheitsprüfung nur mit dem Regex-Gate.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from boerdi.api.schemas import ChatRequest, Environment, SafetyDecision
from boerdi.graph.state import TurnContext
from tests import pg_utils
from tests.test_fuehrung_durchspiel import (  # noqa: F401 — Fixture
    MITSCHRIFT,
    ROH,
    _json,
    _sichtbar,
    grenz_sicht,
    grenze,
)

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
    from boerdi.services.ablauf import ausloeser
    from boerdi.services.rate_limits import RateVerdict
    from boerdi.services.safety.regex_gate import regex_gate

    async def frei(*_a, **_k):
        return RateVerdict(allowed=True)

    async def regex(text, signals, **_k):
        return SafetyDecision(risk_level="high" if regex_gate(text, signals or []).enforced_pattern
                              else "low")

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


#: Was der Startchip der Begrüßung schickt (``domain/startchips.chip_zeichenkette``).
_CHIP = {"action": "ablauf_starten", "action_params": {"ablauf": "fuehrung", "chip": True}}
_START = "Führe mich systematisch durch die Webseite."


def _tour(weg: str, zug: int):
    """Was die Tour in diesem Zug des Wegs zeigte (Text, Chips)."""
    return MITSCHRIFT["wege"][weg][zug]["sichtbar"]


def test_startchip_ping_und_text_chip_durch_den_ganzen_zug(db_url, fuehrung_an):
    start, ping = _zuege(db_url, [
        _req(_START, "/impressum/", **_CHIP),
        _req("[ablauf-seite]", "/home/", env={"page_event": "ablauf_seite"})])
    # FS-1 (Entscheid 20.11. abends): die volle Adresse wie der Chip der Tour, nicht ``/home/``
    assert _json(_sichtbar(start)) == _tour("voll_lehrkraft", 0)
    assert start.quick_replies[0].startswith("__fuehrung__|Zur Startseite|https://")
    assert _json(_sichtbar(ping)) == _tour("voll_lehrkraft", 1)

    [erneut] = _zuege(db_url, [_req("[ablauf-seite]", "/impressum/",
                                    env={"page_event": "ablauf_seite"})])
    assert _json(_sichtbar(erneut)) == _tour("seitenwechsel_in_gruppenwahl", 1)      # G2d

    _, _label, aktion, params = ping.quick_replies[-1].split("|", 3)
    [hinweis] = _zuege(db_url, [_req("Bin mir nicht sicher", "/home/", action=aktion,
                                     action_params=json.loads(params))])
    assert _json(_sichtbar(hinweis)) == _tour("unsicher_zweimal", 1)                 # G2a


def test_fs2_nach_dem_kontext_gruss_startet_der_startchip_die_fuehrung(db_url, fuehrung_an,
                                                                       monkeypatch):
    """FS-2 (Plan 2026-11-20, F0), die Serverseite: am Gesprächsanfang geht dem Startchip der
    Kontext-Ping des Widgets voraus (Seitengruß, ``context_open_initial``). Der Gruß, sein Vermerk
    in der Sitzung und der Seitenkontext im Zug halten den Start nicht auf — der Chip startet die
    Führung an der aktuellen Seite. (Die Ursache von FS-2 lag im Widget: der Klick während des
    Pings fiel dort still weg, ``frontend/e2e/chip-waehrend-laden.spec.ts``.)"""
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
        _req(_START, "/home/", sid, env={"page_context": kontext}, **_CHIP)])
    assert gruss.content.strip(), "der Kontext-Gruß blieb aus — der Test prüfte dann nichts"
    assert gruss.debug.pattern.startswith("CTX:") and "skipped" not in gruss.debug.pattern
    assert _json(_sichtbar(start)) == _tour("neu_laden_in_gruppenwahl", 0)


def test_ein_altes_buendel_und_die_getippte_bitte_starten_die_fuehrung(db_url, fuehrung_an):
    """Plan 2026-12-11: ein noch gecachtes Widget-Bündel drückt den Tour-Chip als
    ``tour_action: start`` — das zählt als der erste Ablauf-Chip der Begrüßung (ab Werk die
    Führung). Getippt startet sie über ihre Wendungen. Beides ohne Tour-Zustand: das Widget tickt
    nicht."""
    [chip] = _zuege(db_url, [_req("Web-Tour starten", "/impressum/", "bb-a1chip0123456789ab",
                                  env={"tour_action": "start"})])
    assert _json(_sichtbar(chip)) == _tour("voll_lehrkraft", 0)
    assert chip.tour is None

    [getippt] = _zuege(db_url, [_req("Kannst du die Tour starten?", "/impressum/",
                                     "bb-a1text0123456789ab")])
    assert _json(_sichtbar(getippt)) == _tour("voll_lehrkraft", 0)
    assert getippt.tour is None


def test_zweites_review_2_nach_dem_ausstieg_startet_die_getippte_bitte_die_fuehrung(
        db_url, fuehrung_an, monkeypatch):
    """Zweites F0/A-Review (Plan 2026-11-20), Befund 2: „Abbrechen“ in der Leiste ist ein Ausstieg —
    der Ablauf startet drei Züge lang nicht von selbst. Die getippte Bitte um die Führung ist aber
    ausdrücklich wie der Druck auf ihren Startchip (``zug.text_ausloeser``); ohne die Ausnahme
    ginge der Zug an den normalen Chat."""
    from boerdi.graph import build
    from boerdi.services.ablauf import abbruch_zug

    async def nicht_weiter(*_a, **_k):
        raise AssertionError("der Vorlauf startete die Führung nicht — der Zug ging weiter")

    monkeypatch.setattr(build, "assess", nicht_weiter)
    sid = "bb-r2ausstieg0123456"
    start, _abbruch, getippt = _zuege(db_url, [
        _req(_START, "/impressum/", sid, **_CHIP),
        _req("Abbrechen", "/impressum/", sid, action=abbruch_zug.AKTION),
        _req("Kannst du die Tour starten?", "/impressum/", sid)])
    assert _json(_sichtbar(start)) == _tour("voll_lehrkraft", 0)
    assert _json(_sichtbar(getippt)) == _tour("voll_lehrkraft", 0)
    assert getippt.tour is None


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


_B1_SEITE = "/home/redaktionen/"                  # die Nachstellung aus dem Durchtest


def test_b1_an_der_http_grenze_traegt_die_fuehrung_die_links_der_tour(
        db_url, fuehrung_an, grenze):  # noqa: F811 — Fixture
    """Durchtest 21.11., Befund B-1: der Nachlauf fürs Widget nahm dem festen Text des Ablaufs
    die Link-Zeilen (``web_links``, Linkbox); die Tour behielt sie."""
    ablauf, _ = _zug_grenze_verlauf(db_url, _req(_START, _B1_SEITE, "bb-b1ablauf012345678",
                                                 **_CHIP))
    assert ablauf.tour is None and ablauf.ui.fester_text
    assert ablauf.content.count("](https://") >= 3                      # es gibt Links
    assert (_json(grenz_sicht(ablauf))
            == MITSCHRIFT["wege"]["einstieg_zielgruppenseite"][0]["grenze"])
    assert grenze == []                                        # keine Rückfall-Suche


def test_b1_die_blase_der_fuehrung_sieht_live_aus_wie_im_verlauf(
        db_url, fuehrung_an, grenze):  # noqa: F811 — Fixture
    """B-1, zweite Wirkung: der Verlauf trägt den ganzen Text und keine Linkbox — nach dem
    Neuladen sah dieselbe Blase anders aus als live."""
    live, verlauf = _zug_grenze_verlauf(db_url, _req(
        _START, _B1_SEITE, "bb-b1verlauf01234567", **_CHIP))
    blase = [n for n in verlauf if n["role"] == "assistant"][-1]
    assert live.ui.fester_text and blase["ui"].get("fester_text") is True
    assert blase["content"] == live.content
    assert blase["ui"].get("ui_bloecke", []) == [b.model_dump() for b in live.ui.ui_bloecke]
    assert blase["ui"].get("web_links", []) == [link.model_dump() for link in live.web_links]
