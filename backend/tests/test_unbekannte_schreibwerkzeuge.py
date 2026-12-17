"""Teil B (Plan 2026-12-17): unbekannte Werkzeuge des Hauptservers rufen — B2, B4, B5.

Invariante: geschrieben wird nur mit persönlicher Anmeldung, nur nach dem Bestätigungs-Chip
der gezeigten Vorschau, genau einmal. Eine Rückfrage (getipptes „ja“) ist keine Zustimmung.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from boerdi.api.schemas import ChatRequest, Environment
from boerdi.domain import abnahme_chip
from boerdi.domain.write_confirm import CONFIRM_TOKEN_FIELD, remember_pending
from boerdi.services import agent_tools
from boerdi.services import write_approval as wa_mod
from boerdi.services.agent_write import WriteGate
from boerdi.services.mcp import auth, client, faehigkeiten, transport
from boerdi.services.mcp import unbekannte_werkzeuge as uk
from boerdi.services.write_approval import redeem_write_approval
from tests.test_mcp_client import mcp_state  # noqa: F401 — Fixture
from tests.test_unbekannte_werkzeuge import KONSTRUIERT, _core
from tests.test_write_approval import _SESSION, _req, _Spy, als_antwort

_LESEN = "wlo-mcp__list_qa_pairs"
_ZWEI = "wlo-mcp__create_qa_pair"
_EIN = "wlo-mcp__create_qa_pair_direct"
_WEG = "wlo-mcp__delete_qa_pair"
_ARGS = {"question": "Was ist ein Bruch?", "answer": "Ein Teil eines Ganzen."}


@pytest.fixture(autouse=True)
def _core_mit_qa(monkeypatch):
    faehigkeiten.vergessen()
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    monkeypatch.setattr(uk, "_registry", lambda: [{
        "id": "wlo-mcp", "name": "WLO MCP",
        "werkzeuge_an": ["create_qa_pair", "create_qa_pair_direct", "delete_qa_pair"]}])
    monkeypatch.setattr(auth, "has_personal_auth", lambda: True)
    yield
    faehigkeiten.vergessen()


def _draht(monkeypatch, *antworten: dict) -> list[dict]:
    """``transport.call_tool`` als Attrappe — zeichnet Name, Argumente und Adresse auf."""
    calls: list[dict] = []
    skript = list(antworten)

    async def _rufen(name, arguments=None, *, url=None, **_k):
        calls.append({"tool": name, "arguments": dict(arguments or {}), "url": url})
        return skript.pop(0) if skript else {"result": {"content": [
            {"type": "text", "text": "ok"}]}}

    monkeypatch.setattr(transport, "call_tool", _rufen)
    return calls


def _rufe(name: str, args: dict):
    async def _los():
        client.reset_prepared_writes()
        antwort = await client.call_mcp_tool_antwort(name, args)
        tor = WriteGate("propose")
        sichtbar = tor.observe(name, args, antwort.text)
        return antwort, sichtbar, tor.offene_abnahme()

    return asyncio.run(_los())


# ── B2/B5: lesend ──────────────────────────────────────────────────────────────────────────

def test_ein_lesendes_geht_unter_seinem_servernamen_an_den_hauptserver(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch)
    antwort, _s, offen = _rufe(_LESEN, {"question": "x"})
    assert calls == [{"tool": "list_qa_pairs", "arguments": {"question": "x"},
                      "url": transport.resolve_mcp_url()}]
    assert antwort.text == "ok" and not antwort.art and offen is None


def test_die_antwort_wird_gekuerzt(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch, {"result": {"content": [{"type": "text", "text": "a" * 40_000}]}})
    antwort, _s, _o = _rufe(_LESEN, {})
    assert len(antwort.text) < 31_000 and "gekürzt" in antwort.text


def test_ein_strukturierter_teil_ohne_text_kommt_flach(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch, {"result": {"content": [], "structuredContent": {
        "pairs": [{"q": "a", "tief": {"x": 1}}], "total": 1}}})
    antwort, _s, _o = _rufe(_LESEN, {})
    assert "total: 1" in antwort.text
    assert "pairs:" in antwort.text


def test_ein_lesendes_landet_nicht_im_cache(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch)
    _rufe(_LESEN, {"question": "x"})
    _rufe(_LESEN, {"question": "x"})
    assert len(calls) == 2


def test_ein_name_des_namensraums_ohne_angebot_geht_nicht_hinaus(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch)
    antwort, _s, _o = _rufe("wlo-mcp__gibt_es_nicht", {})
    assert calls == [] and antwort.art == "tool"


# ── B4: schreibend ─────────────────────────────────────────────────────────────────────────

def test_ein_abgeschaltetes_schreibendes_geht_nicht_hinaus(mcp_state, monkeypatch):  # noqa: F811
    monkeypatch.setattr(uk, "_registry", lambda: [{"id": "wlo-mcp", "name": "WLO MCP"}])
    calls = _draht(monkeypatch)
    antwort, _s, offen = _rufe(_EIN, dict(_ARGS))
    assert calls == [] and antwort.art == "tool" and offen is None


def test_ohne_persoenliche_anmeldung_geht_nichts_hinaus(mcp_state, monkeypatch):  # noqa: F811
    monkeypatch.setattr(auth, "has_personal_auth", lambda: False)
    calls = _draht(monkeypatch)
    for name in (_EIN, _ZWEI):
        antwort, _s, offen = _rufe(name, dict(_ARGS))
        assert antwort.art == "tool" and offen is None
    assert calls == []


def test_einstufig_erst_eine_eigene_rueckfrage_ohne_aufruf(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch)
    antwort, sichtbar, offen = _rufe(_EIN, dict(_ARGS))
    assert calls == []                                    # nichts gesendet
    assert not antwort.art
    assert offen is not None
    merkposten, vorschau = offen
    assert merkposten["tool"] == _EIN and merkposten["args"] == _ARGS
    token = merkposten["token"]
    assert token and token not in sichtbar and token not in vorschau
    assert "create_qa_pair_direct" in vorschau and "Was ist ein Bruch?" in vorschau
    assert "nichts" in vorschau.lower()


def test_einstufig_nach_der_bestaetigung_genau_ein_aufruf(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    _a, _s, offen = _rufe(_EIN, dict(_ARGS))
    token = offen[0]["token"]
    calls = _draht(monkeypatch, {"result": {"content": [{"type": "text", "text": "angelegt"}]}})
    antwort = asyncio.run(client.call_mcp_tool_antwort(
        _EIN, {**_ARGS, CONFIRM_TOKEN_FIELD: token}))
    assert calls == [{"tool": "create_qa_pair_direct", "arguments": _ARGS,
                      "url": transport.resolve_mcp_url()}]
    assert antwort.text == "angelegt"


def test_einstufig_ein_fremder_schluessel_loest_nichts_aus(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch)
    antwort = asyncio.run(client.call_mcp_tool_antwort(
        _EIN, {**_ARGS, CONFIRM_TOKEN_FIELD: "geraten-0123456789abcdef"}))
    assert calls == [] and antwort.code == "confirm_expired" and antwort.art == "tool"


def test_einstufig_der_schluessel_gilt_nur_fuer_seine_angaben(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    _a, _s, offen = _rufe(_EIN, dict(_ARGS))
    calls = _draht(monkeypatch)
    antwort = asyncio.run(client.call_mcp_tool_antwort(
        _EIN, {**_ARGS, "answer": "anders", CONFIRM_TOKEN_FIELD: offen[0]["token"]}))
    assert calls == [] and antwort.code == "confirm_expired"


def test_einstufig_ein_abgelaufener_schluessel_loest_nichts_aus(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    _a, _s, offen = _rufe(_EIN, dict(_ARGS))
    jetzt = time.time
    monkeypatch.setattr(uk.time, "time", lambda: jetzt() + 601)
    calls = _draht(monkeypatch)
    antwort = asyncio.run(client.call_mcp_tool_antwort(
        _EIN, {**_ARGS, CONFIRM_TOKEN_FIELD: offen[0]["token"]}))
    assert calls == [] and antwort.code == "confirm_expired"


def test_einstufig_ohne_antwort_wird_nicht_wiederholt(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    _a, _s, offen = _rufe(_EIN, dict(_ARGS))
    calls = _draht(monkeypatch, {"error": {"kind": "transport", "message": "weg"}},
                   {"result": {"content": [{"type": "text", "text": "doppelt"}]}})
    antwort = asyncio.run(client.call_mcp_tool_antwort(
        _EIN, {**_ARGS, CONFIRM_TOKEN_FIELD: offen[0]["token"]}))
    assert len(calls) == 1 and antwort.art == "transport"


def test_zweistufig_die_vorschau_kommt_vom_server(mcp_state, monkeypatch):  # noqa: F811
    calls = _draht(monkeypatch, {"result": {"content": [{"type": "text", "text": (
        "Bitte prüfen — bisher wurde nichts geändert:\n\nLegt ein QA-Paar an.\n\n"
        "Dazu denselben Aufruf mit confirmToken: ServerSchluessel-0123456789 wiederholen.")}]}})
    _a, sichtbar, offen = _rufe(_ZWEI, dict(_ARGS))
    assert calls[0]["tool"] == "create_qa_pair"
    assert CONFIRM_TOKEN_FIELD not in calls[0]["arguments"]
    assert offen is not None and offen[0]["token"] == "ServerSchluessel-0123456789"
    assert "ServerSchluessel" not in sichtbar and "ServerSchluessel" not in offen[1]


def test_zerstoerend_traegt_einen_deutlichen_hinweis(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    _a, _s, offen = _rufe(_WEG, {"question": "x"})
    assert "⚠" in offen[1] and "nicht rückgängig" in offen[1].lower()
    _a, _s, offen = _rufe(_EIN, dict(_ARGS))
    assert "⚠" not in offen[1]


def test_das_modell_setzt_keinen_schluessel(monkeypatch):
    for name in (_EIN, _ZWEI):
        for modus in ("propose", "execute"):
            tor = WriteGate(modus)
            assert CONFIRM_TOKEN_FIELD not in tor.prepare(
                name, {**_ARGS, CONFIRM_TOKEN_FIELD: "vom-modell-0123456789"})


def test_execute_bestaetigt_unbekannte_nie_im_selben_lauf(mcp_state, monkeypatch):  # noqa: F811
    _draht(monkeypatch)
    tor = WriteGate("execute")

    async def _los():
        client.reset_prepared_writes()
        antwort = await client.call_mcp_tool_antwort(_EIN, dict(_ARGS))
        tor.observe(_EIN, dict(_ARGS), antwort.text)
        return tor.prepare(_EIN, dict(_ARGS))

    assert CONFIRM_TOKEN_FIELD not in asyncio.run(_los())


# ── Angebot an Agent und Muster ────────────────────────────────────────────────────────────

def _agent_namen(**k) -> set[str]:
    return {t["function"]["name"] for t in agent_tools._mcp_werkzeuge(
        blocked_tools=None, tool_mode=None, **k)}


def test_agent_bekommt_lesende_immer_und_schreibende_nur_mit_anmeldung(monkeypatch):
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: True)
    assert {_LESEN, _EIN, _ZWEI, _WEG} <= _agent_namen(allow_curation=True)
    assert _LESEN in _agent_namen(allow_curation=False)
    assert _EIN not in _agent_namen(allow_curation=False)
    assert _EIN not in _agent_namen(allow_curation=True, fremd_nur_lesend=True)
    monkeypatch.setattr(auth, "has_personal_auth", lambda: False)
    namen = _agent_namen(allow_curation=True)
    assert _LESEN in namen and _EIN not in namen and _ZWEI not in namen


def test_im_lesemodus_der_einbettung_nur_lesende(monkeypatch):
    namen = {t["function"]["name"] for t in agent_tools._mcp_werkzeuge(
        allow_curation=True, blocked_tools=None, tool_mode="read-only")}
    assert _LESEN in namen and _EIN not in namen


def test_der_musterweg_nennt_nie_ein_schreibendes(monkeypatch):
    from boerdi.services import response_tool_selection as rts

    monkeypatch.setattr(rts, "schreiben_erlaubt", lambda: True)
    namen = {t["function"]["name"] for t in rts._nameable_tools()}
    assert _LESEN in namen
    assert not namen & {_EIN, _ZWEI, _WEG}


def test_die_datenschutzsperre_kennt_die_unbekannten():
    from boerdi.services.safety import regex_gate

    assert {_LESEN, _EIN} <= set(regex_gate._fremde_dienste())


# ── Einlösen: nur der Chip ─────────────────────────────────────────────────────────────────

@pytest.fixture
def _vorlauf(monkeypatch):
    mcp = _Spy("angelegt")
    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", als_antwort(mcp))
    monkeypatch.setattr(wa_mod, "update_session", _Spy())
    monkeypatch.setattr(wa_mod, "save_message", _Spy())
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    return mcp


def _offen(tool: str = _EIN) -> dict:
    return {"persona_id": "P-AND", "entities": {"_pending_write": remember_pending(
        tool, dict(_ARGS), "lokal-schluessel-0123456789", now=time.time())}}


def _chip(zustand: dict) -> ChatRequest:
    kennung = zustand["entities"]["_pending_write"][abnahme_chip.FELD]
    return ChatRequest(session_id="bb-1", message="Ja, so ausführen", action=abnahme_chip.AKTION,
                       action_params={abnahme_chip.FELD: kennung},
                       environment=Environment(locale="de"))


@pytest.mark.asyncio
async def test_getipptes_ja_loest_ein_unbekanntes_nicht_ein(_vorlauf):
    zustand = _offen()
    assert await redeem_write_approval(_SESSION, _req("Ja, so ausführen"), zustand) is None
    assert _vorlauf.calls == []


@pytest.mark.asyncio
async def test_der_chip_loest_ein_unbekanntes_ein(_vorlauf):
    zustand = _offen()
    antwort = await redeem_write_approval(_SESSION, _chip(zustand), zustand)
    assert antwort is not None and len(_vorlauf.calls) == 1
    (name, args), _k = _vorlauf.calls[0]
    assert name == _EIN and args[CONFIRM_TOKEN_FIELD] == "lokal-schluessel-0123456789"


@pytest.mark.asyncio
async def test_abgeschaltet_zwischen_vorschau_und_chip_wird_verworfen(_vorlauf, monkeypatch):
    zustand = _offen()
    monkeypatch.setattr(uk, "_registry", lambda: [{"id": "wlo-mcp", "name": "WLO MCP"}])
    assert await redeem_write_approval(_SESSION, _chip(zustand), zustand) is None
    assert _vorlauf.calls == [] and "_pending_write" not in zustand["entities"]


@pytest.mark.asyncio
async def test_ohne_anmeldung_wird_verworfen(_vorlauf, monkeypatch):
    zustand = _offen()
    monkeypatch.setattr(auth, "has_personal_auth", lambda: False)
    assert await redeem_write_approval(_SESSION, _chip(zustand), zustand) is None
    assert _vorlauf.calls == []
