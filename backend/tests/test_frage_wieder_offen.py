"""Review der UI-Module (25.12.2026), Punkt 5: Drosselung und ausgefallene Moderation beenden den
Zug mit „versuch es noch einmal“. ``setup`` hatte die offene Frage da schon geschlossen — die
zweite Antwort traf nichts mehr. In genau diesen Ausgängen wird die Frage wieder geöffnet, und die
Antwort sagt es (``ui.frage_wieder_offen`` = ``block_id``). Bei hohem Risiko bleibt sie zu.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from boerdi.api import publikum
from boerdi.api.schemas import ChatRequest, ChatResponse, DebugInfo, SafetyDecision
from boerdi.api.schemas_ui import UiInfo
from boerdi.domain import ui_bloecke
from boerdi.domain.ui_bloecke import fuer_den_debug_block, neuer_block
from boerdi.graph import state as state_mod
from boerdi.graph.nodes import preflight as pf_mod
from boerdi.graph.nodes import preflight_ablauf
from boerdi.graph.nodes import pruefung_fehlt as fehlt_mod
from boerdi.graph.nodes import setup as setup_mod
from boerdi.services import ui_antwort as ui_antwort_mod
from boerdi.services import write_approval as wa_mod
from boerdi.services.rate_limits import RateVerdict
from boerdi.services.safety import service as ss
from boerdi.ui_module import antwort
from boerdi.ui_module.antwort import OFFENE_FRAGE
from tests.test_ui_antwort import _BLOCK_ID, _offen, _Spy

_SESSION = object()


class _Frisch(_Spy):
    async def __call__(self, *args, **kwargs):
        ret = await super().__call__(*args, **kwargs)
        return None if ret is None else dict(ret)


def _ctx(frage: dict | None, **anfrage) -> state_mod.TurnContext:
    """Ein Zug nach ``setup``: die Frage ist geschlossen und aus der Sitzung."""
    ctx = state_mod.TurnContext(req=ChatRequest(session_id="bb-1", message="Klasse 6", **anfrage))
    ctx.session_state = {"entities": {"thema": "Optik"}, "turn_count": 1}
    ctx.geschlossene_frage = frage
    return ctx


@pytest.fixture
def gespeichert(monkeypatch):
    spion = _Spy()
    monkeypatch.setattr(ui_antwort_mod, "update_session", spion)
    # was inzwischen in der Datenbank steht — neuer als die ``entities`` des Zugs
    monkeypatch.setattr(ui_antwort_mod, "sitzung_entities_frisch",
                        _Frisch({"thema": "Optik", "_vorgang": {"id": "neu"}}))
    monkeypatch.setattr(ui_antwort_mod, "antwort_abgewiesen_merken", _Spy())
    for modul in (pf_mod, fehlt_mod):
        monkeypatch.setattr(modul, "save_message", _Spy())
        monkeypatch.setattr(modul, "log_turn_quality", _Spy())
    monkeypatch.setattr(pf_mod, "log_safety_event", _Spy())
    return spion


def _gedrosselt(monkeypatch, ctx):
    monkeypatch.setattr(pf_mod, "check_rate_limit", _Spy(
        RateVerdict(allowed=False, reason="session", blocked_message="Moment bitte")))
    return asyncio.run(pf_mod.preflight(ctx, _SESSION))


def _ohne_moderation(monkeypatch, ctx, risiko="low"):
    monkeypatch.setattr(ss, "get_settings",
                        lambda: SimpleNamespace(moderation_failure_mode="closed"))
    ctx.safety = SafetyDecision(risk_level=risiko, reasons=["moderation_unavailable"])
    return asyncio.run(fehlt_mod.pruefung_fehlt(ctx, _SESSION))


@pytest.mark.parametrize("ausgang", [_gedrosselt, _ohne_moderation])
def test_ein_abgewiesener_zug_oeffnet_die_frage_wieder(monkeypatch, gespeichert, ausgang):
    out = ausgang(monkeypatch, _ctx(_offen()))
    assert out.early_response.ui.frage_wieder_offen == _BLOCK_ID
    assert out.session_state["entities"] == {"thema": "Optik", OFFENE_FRAGE: _offen()}
    [ruf] = gespeichert.calls
    assert ruf["args"][1] == "bb-1"
    # nur die Frage, auf dem frisch gelesenen Stand
    assert ruf["kwargs"]["entities"] == {"thema": "Optik", "_vorgang": {"id": "neu"},
                                         OFFENE_FRAGE: _offen()}


@pytest.mark.parametrize("ausgang", [_gedrosselt, _ohne_moderation])
def test_ohne_geschlossene_frage_schreibt_niemand(monkeypatch, gespeichert, ausgang):
    out = ausgang(monkeypatch, _ctx(None))
    assert out.early_response.ui.frage_wieder_offen is None and gespeichert.calls == []


def test_bei_hohem_risiko_bleibt_die_frage_zu(monkeypatch, gespeichert):
    out = _ohne_moderation(monkeypatch, _ctx(_offen()), risiko="high")
    assert out.early_response is not None
    assert out.early_response.ui.frage_wieder_offen is None and gespeichert.calls == []


@pytest.mark.parametrize("risiko, offen", [("low", _BLOCK_ID), ("high", None)])
def test_eine_antwort_im_vorlauf_ohne_moderation(monkeypatch, gespeichert, risiko, offen):
    """Die Direktaktion (und die Modul-Antwort an einem wartenden Lauf) endet schon im Vorlauf."""
    monkeypatch.setattr(ss, "get_settings",
                        lambda: SimpleNamespace(moderation_failure_mode="closed"))
    monkeypatch.setattr(pf_mod, "check_rate_limit", _Spy(RateVerdict(allowed=True)))
    monkeypatch.setattr(pf_mod.arbeitsstand, "auffrischen", _Spy())
    monkeypatch.setattr(pf_mod, "assess_safety", _Spy(
        SafetyDecision(risk_level=risiko, reasons=["moderation_unavailable"])))
    monkeypatch.setattr(preflight_ablauf, "bestimmen", _Spy(preflight_ablauf.Ausloeser(
        im_lauf=None, per_modul=None, per_text=None)))
    ctx = _ctx(_offen(), action="browse_collection", action_params={"collection_id": "c1"})
    out = asyncio.run(pf_mod.preflight(ctx, _SESSION))
    assert out.early_response.ui.frage_wieder_offen == offen
    assert len(gespeichert.calls) == (1 if offen else 0)


def test_scheitert_das_schreiben_geht_die_absage_trotzdem_hinaus(monkeypatch, gespeichert):
    async def kaputt(*_a, **_k):
        raise RuntimeError("Datenbank weg")

    monkeypatch.setattr(ui_antwort_mod, "update_session", kaputt)
    out = _gedrosselt(monkeypatch, _ctx(_offen()))
    assert out.early_response.content == "Moment bitte"
    assert out.early_response.ui.frage_wieder_offen is None
    assert OFFENE_FRAGE not in out.session_state["entities"]


@pytest.mark.parametrize("debug", [None, DebugInfo(pattern="SAFETY: moderation_unavailable")])
def test_das_feld_kommt_an_der_grenze_an(debug):
    resp = ChatResponse(session_id="s", content="x", debug=debug,
                        ui=UiInfo(frage_wieder_offen=_BLOCK_ID))
    assert publikum.antwort_fuer(resp, intern=False).ui.frage_wieder_offen == _BLOCK_ID


def test_der_verlauf_zeigt_die_letzte_antwort_auf_die_frage():
    """Nach einer Abweisung trägt der Verlauf zwei Antworten auf dieselbe Frage — gegolten hat die
    zweite."""
    def nutzer(wahl):
        return {"role": "user", "debug": {antwort.DEBUG_KEY: {
            "block_id": _BLOCK_ID, "daten": {"gewaehlt": [wahl]}}}}

    block = {"block_id": _BLOCK_ID, "art": "abfragen", "status": "offen"}
    antwort.status_ableiten([{"role": "assistant"}, nutzer("a"), {"role": "assistant"},
                             nutzer("b")], [{"ui_bloecke": [block]}, {}, {}, {}])
    assert block["status"] == "beantwortet" and block["antwort"] == {"gewaehlt": ["b"]}


def test_eine_geloeschte_sitzung_wird_nicht_neu_beschrieben(monkeypatch, gespeichert):
    monkeypatch.setattr(ui_antwort_mod, "sitzung_entities_frisch", _Frisch(None))
    out = _gedrosselt(monkeypatch, _ctx(_offen()))
    assert out.early_response.ui.frage_wieder_offen is None and gespeichert.calls == []


# ── Nachprüfung: der ganze Weg und der Verlauf nach dem Neuladen ─────────────────────────────────


def test_die_zweite_antwort_auf_dieselbe_kennung_wird_verarbeitet(monkeypatch, gespeichert):
    """``setup`` schließt, die Drosselung öffnet wieder, der nächste Zug nimmt die Antwort an."""
    lager = {OFFENE_FRAGE: _offen()}

    async def schreiben(_s, _sid, *, entities, **_k):
        lager.clear()
        lager.update(entities)

    async def frisch(*_a, **_k):
        return dict(lager)

    async def zeile(*_a, **_k):
        return {"session_id": "bb-1", "entities": dict(lager), "turn_count": 2}

    monkeypatch.setattr(ui_antwort_mod, "update_session", schreiben)
    monkeypatch.setattr(ui_antwort_mod, "sitzung_entities_frisch", frisch)
    monkeypatch.setattr(setup_mod, "get_or_create_session", zeile)
    monkeypatch.setattr(setup_mod, "get_messages", _Spy(ret=[]))
    monkeypatch.setattr(setup_mod, "verbindung_freigeben", _Spy())
    monkeypatch.setattr(wa_mod, "update_session", _Spy())

    def zug(wahl):
        return asyncio.run(setup_mod.setup(state_mod.TurnContext(req=ChatRequest(
            session_id="bb-1", message="Klasse", ui_antwort={
                "block_id": _BLOCK_ID, "daten": {"gewaehlt": [wahl]}})), _SESSION))

    erster = zug("a")
    assert erster.ui_antwort is not None and OFFENE_FRAGE not in lager
    assert _gedrosselt(monkeypatch, erster).early_response.ui.frage_wieder_offen == _BLOCK_ID
    zweiter = zug("b")
    assert zweiter.ui_antwort["daten"] == {"gewaehlt": ["b"]} and OFFENE_FRAGE not in lager


def _nachricht(wahl=None, **mehr):
    roh = {"block_id": _BLOCK_ID, "daten": {"gewaehlt": [wahl]}, **mehr}
    return {"role": "user", "content": "x", "debug": {antwort.DEBUG_KEY: roh} if wahl else {}}


def _verlauf(*spaeter, offene_frage=None):
    bloecke = fuer_den_debug_block([neuer_block("ui_entscheidung", 1, "abfragen", {
        "frage": "Welche Klasse?", "optionen": _offen()["optionen"]}, "t")])
    bloecke[0]["block_id"] = _BLOCK_ID
    aus = publikum.verlauf_fuer(
        [{"role": "assistant", "content": "?", "debug": {ui_bloecke.DEBUG_KEY: bloecke}},
         *spaeter], False, offene_frage=offene_frage)
    block = aus[0]["ui"]["ui_bloecke"][0]
    return block["status"], block.get("antwort")


@pytest.mark.parametrize("abgewiesen", [_nachricht("a"), _nachricht()])
def test_nach_dem_neuladen_ist_die_wieder_geoeffnete_frage_offen(abgewiesen):
    assert _verlauf(abgewiesen, offene_frage=_BLOCK_ID) == ("offen", None)
    assert _verlauf(abgewiesen, offene_frage="andere")[0] != "offen"


def test_eine_abgewiesene_antwort_gilt_auch_spaeter_nicht():
    """Abgewiesen, danach frei weitergetippt: die Antwort galt nie — veraltet, nicht beantwortet."""
    nie = _nachricht("a", abgewiesen=True)
    assert _verlauf(nie, _nachricht()) == ("veraltet", None)
    assert _verlauf(nie, _nachricht("b")) == ("beantwortet", {"gewaehlt": ["b"]})


@pytest.mark.parametrize("sitzung, status", [
    ({OFFENE_FRAGE: _offen()}, "offen"), ({}, "beantwortet"), (None, "beantwortet"),
    (RuntimeError("weg"), "beantwortet")])
def test_der_endpunkt_liest_die_offene_frage_aus_der_sitzung(monkeypatch, sitzung, status):
    from fastapi.testclient import TestClient

    from boerdi.api import sessions as sessions_api
    from boerdi.api.deps import get_session
    from boerdi.main import create_app

    bloecke = fuer_den_debug_block([neuer_block("ui_entscheidung", 1, "abfragen", {
        "frage": "Welche Klasse?", "optionen": _offen()["optionen"]}, "t")])
    bloecke[0]["block_id"] = _BLOCK_ID

    async def nachrichten(*_a, **_k):
        return [{"id": 1, "role": "assistant", "content": "?",
                 "debug": {ui_bloecke.DEBUG_KEY: bloecke}}, {"id": 2, **_nachricht("a")}]

    async def entities(*_a, **_k):
        if isinstance(sitzung, Exception):
            raise sitzung
        return sitzung

    monkeypatch.setattr(sessions_api, "get_messages", nachrichten)
    monkeypatch.setattr(sessions_api, "sitzung_entities", entities)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: None
    r = TestClient(app).get("/api/sessions/bb-0123456789abcdef0123456789abcdef/messages")
    assert r.status_code == 200
    assert r.json()[0]["ui"]["ui_bloecke"][0]["status"] == status
