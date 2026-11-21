"""Drittes Bestätigungs-Review (Plan 2026-11-20, §25): 0 CRITICAL, 1 MAJOR, 2 MINOR, 2 NIT.

Der MAJOR (kein Deckel streicht den Bestätigungs-Chip) steht in ``test_abnahme_chip_deckel.py``.
Hier der Rest:

2c [MINOR] Fällt das Merken der Schnellantworten aus, gehen die Text-Chips der Antwort nicht mit
   hinaus (Aktions-Chips und Steuer-Knöpfe bleiben) — POST, Strom und Fehlerblase.
2d Mehr Text-Chips, als das Fenster fasst: dieselbe Antwort (keine ungemerkten Text-Chips).
3  [MINOR] „Plan fortsetzen“ gilt nur als Klick der Person — nicht mit ``from_host``, Tour- oder
   Seiten-Signal.
4  [NIT] Die Studio-Ansicht zeigt die Menge der Abnahme als Zahl, nicht als Liste.
5  [NIT] Eine NEUE Vorschau erbt die Menge nicht (FR-E5, festgehalten); ``uebernehmen`` mit
   ``qr_voll``. (Die Freigabe eines Auftrags mit ``from_host`` über den ganzen Vorlauf steht bei
   den anderen Tests dieser Box: ``tests/test_bestaetigung_folgerunde.py``.)
"""
# ruff: noqa: F811 — importierte Fixtures

from __future__ import annotations

import asyncio
import json
import logging
import time

import pytest

from boerdi.api import chat as chat_api
from boerdi.api.schemas import ChatRequest, ChatResponse, Environment
from boerdi.domain import abnahme_chip
from boerdi.domain.write_anzeige import entities_for_display, merke_vorschau
from boerdi.domain.write_confirm import TOKEN_PLACEHOLDER, remember_pending
from boerdi.i18n.bot_text import bot_text
from boerdi.services import plan_fortsetzen
from boerdi.services import schnellantwort_merker as qr_merker
from tests.test_ablauf_zug import _S
from tests.test_bestaetigung_folgerunde import (  # noqa: F401
    _allow_rate,
    _grund,
    _kein_modell,
    _Welt,
)
from tests.test_bestaetigungs_review import _PLAN_OFFEN
from tests.test_chat_endpoint import client  # noqa: F401  (Fixture)
from tests.test_h_gliederung_loeschen import (  # noqa: F401  (Fixtures ``lage``, ``im_zug``)
    _GELOESCHT,
    _status,
    im_zug,
    lage,
)
from tests.test_h_gliederung_loeschen import _vorschau as _loesch_vorschau
from tests.test_h_review import _chip_anfrage, vorlauf  # noqa: F401  (Fixture ``vorlauf``)
from tests.test_h_review import _req as _h_req
from tests.test_mcp_client import mcp_state  # noqa: F401  (Fixture)

_SID = "bb-0123456789abcdef"
_LABEL = bot_text("de", "action.write.confirmChip")
_AKTION = '__action__|Ja, so ausführen|abnahme_bestaetigen|{"id": "abc"}'
_LOTSE = "__guide__|Zur Suche|https://example.org"
_PLAN_KNOPF = plan_fortsetzen.knopf("de")
_GEMISCHT = ["Ja, bitte", _AKTION, "Mehr Videos", _PLAN_KNOPF, _LOTSE,
             "__action__|Kaputt|foo|{kaputt"]
_OHNE_TEXT = [_AKTION, _PLAN_KNOPF, _LOTSE]


def _zug_mit(chips: list[str]) -> dict:
    return {"response": ChatResponse(session_id=_SID, content="Soll ich suchen?",
                                     quick_replies=list(chips)),
            "session_state": {"entities": {}}}


def _merken_faellt_aus(monkeypatch) -> None:
    async def kaputt(*_a, **_k):
        raise RuntimeError("Sperre nicht bekommen")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", kaputt)


def _merken_gelingt(monkeypatch) -> list:
    geschrieben: list = []

    async def frisch(*_a, **_k):
        return {}

    async def speichern(_session, _sid, *, entities):
        geschrieben.append(entities)

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", frisch)
    monkeypatch.setattr(qr_merker, "update_session", speichern)
    return geschrieben


# ── 2c [MINOR] Ungemerkte Text-Chips gehen nicht hinaus ───────────────────────────────────────

def test_2c_festhalten_meldet_den_ausfall(monkeypatch):
    _merken_faellt_aus(monkeypatch)
    assert asyncio.run(qr_merker.festhalten(_S(), _SID, _zug_mit(_GEMISCHT))) is False


@pytest.mark.parametrize("zustand", [
    _zug_mit(["Ja, bitte"]),                       # gemerkt
    _zug_mit([_AKTION]),                           # nichts zu merken
    {"session_state": {"entities": {}}},           # keine Antwort
    {"response": ChatResponse(session_id=_SID, content=""), "session_state": {}},   # stumm
], ids=["gemerkt", "nur-aktions-chip", "ohne-antwort", "stumm"])
def test_2c_festhalten_meldet_erfolg_auch_wenn_nichts_zu_tun_war(monkeypatch, zustand):
    _merken_gelingt(monkeypatch)
    assert asyncio.run(qr_merker.festhalten(_S(), _SID, zustand)) is True


def test_2c_ohne_text_chips_bleiben_aktions_chips_und_steuer_knoepfe():
    assert qr_merker.ohne_text_chips(_GEMISCHT) == _OHNE_TEXT
    assert qr_merker.ohne_text_chips([]) == [] and qr_merker.ohne_text_chips(None) == []


def test_2c_post_faellt_das_merken_aus_gehen_die_text_chips_nicht_hinaus(
        monkeypatch, client, caplog):
    """DER FALL. Bis hier ging die Antwort mit ihren Text-Chips hinaus, obwohl der Server sie
    sich nicht merken konnte (Sperrfrist, Datenbankfehler) — ihr Klick aus einem Widget ohne
    Merkmal zählte dann wie getippt."""
    from tests.test_chat_endpoint import _patch, _post

    _patch(monkeypatch, result=_zug_mit(_GEMISCHT))
    _merken_faellt_aus(monkeypatch)

    with caplog.at_level(logging.INFO):
        antwort = _post(client)

    assert antwort.status_code == 200 and antwort.json()["content"] == "Soll ich suchen?"
    assert antwort.json()["quick_replies"] == _OHNE_TEXT
    assert "Ja, bitte" not in caplog.text and "Mehr Videos" not in caplog.text, "ohne Inhalt"
    assert any("Text-Chips" in r.getMessage() and r.levelno == logging.WARNING
               for r in caplog.records)


def test_2c_post_gelingt_das_merken_bleiben_alle_chips(monkeypatch, client):
    from tests.test_chat_endpoint import _patch, _post

    _patch(monkeypatch, result=_zug_mit(_GEMISCHT))
    geschrieben = _merken_gelingt(monkeypatch)

    assert _post(client).json()["quick_replies"] == _GEMISCHT
    assert len(geschrieben) == 1


@pytest.mark.asyncio
async def test_2c_im_strom_gehen_ungemerkte_text_chips_nicht_hinaus(monkeypatch):
    from tests.test_chat_stream import _drain, _fabrik, _fake_locks, _patch, _Req
    from tests.test_chat_stream import _req as _strom_anfrage

    async def handschlag(*_a, **_k):
        return {"history": True, "after_id": 7}

    monkeypatch.setattr(chat_api, "handschlag", handschlag)
    _patch(monkeypatch, result=_zug_mit(_GEMISCHT))
    _fake_locks(monkeypatch)
    _merken_faellt_aus(monkeypatch)

    rahmen = await _drain(chat_api._stream_turn(_strom_anfrage(), _Req(), _fabrik()))

    [ergebnis] = [r for r in rahmen if r.startswith("event: result")]
    daten = json.loads(ergebnis.split("data: ", 1)[1])
    assert daten["quick_replies"] == _OHNE_TEXT


def test_2c_die_fehlerblase_ohne_gemerkten_chip_traegt_keinen(monkeypatch, client):
    """„Nochmal versuchen“ ist ein Text-Chip: lässt er sich nicht merken, steht er nicht da."""
    from tests.test_chat_endpoint import _patch, _post

    _patch(monkeypatch, exc=RuntimeError("boom"))
    _merken_faellt_aus(monkeypatch)

    antwort = _post(client)

    assert antwort.status_code == 200 and antwort.json()["content"]
    assert antwort.json()["quick_replies"] == []


# ── 2d Mehr Text-Chips, als das Fenster fasst ─────────────────────────────────────────────────

def test_2d_mehr_text_chips_als_das_fenster_fasst_gelten_als_nicht_gemerkt(monkeypatch):
    """Das Fenster fasst 40 Abdrücke; bis hier wurde der Rest still nicht gemerkt. Praktisch
    unerreichbar (der Deckel der Schnellantworten ist klein) — aber dann geschlossen: die Antwort
    zeigt keinen Text-Chip, den der Server nicht kennt."""
    geschrieben = _merken_gelingt(monkeypatch)
    viele = [f"Chip {nr}" for nr in range(qr_merker.HOECHSTENS + 1)]

    assert asyncio.run(qr_merker.festhalten(_S(), _SID, _zug_mit([*viele, _AKTION]))) is False
    assert geschrieben == []
    genau = viele[:qr_merker.HOECHSTENS]
    assert asyncio.run(qr_merker.festhalten(_S(), _SID, _zug_mit(genau))) is True


# ── 3 [MINOR] „Plan fortsetzen“ gilt nur als Klick der Person ─────────────────────────────────

def _plan_laeuft(im_zug, vorlauf) -> None:
    """Der Löschschritt: Vorschau → Knopf → der Server antwortet ``complete: false``."""
    _loesch_vorschau(im_zug)
    im_zug.skript.append(_PLAN_OFFEN)
    vorlauf(_chip_anfrage(im_zug))
    assert plan_fortsetzen.KEY in im_zug.state["entities"]


@pytest.mark.parametrize("mehr", [
    {"from_host": True},
    {"environment": Environment(locale="de", tour_action="start")},
    {"environment": Environment(locale="de", page_event="context_open")},
], ids=["gastseite", "tour-signal", "seiten-ereignis"])
def test_3_die_gastseite_setzt_keinen_plan_fort(im_zug, vorlauf, mehr):
    """„Plan fortsetzen“ schreibt weiter — hier: es löscht weiter. Bis hier nahm der Server die
    Aktion auch aus einem Zug der Gastseite oder mit Tour- oder Seiten-Signal."""
    _plan_laeuft(im_zug, vorlauf)
    gesendet = len(im_zug.gesendet)
    anfrage = ChatRequest(session_id=_h_req().session_id, message="Plan fortsetzen",
                          action=plan_fortsetzen.AKTION, action_params={},
                          **{"environment": Environment(locale="de"), **mehr})

    antwort = vorlauf(anfrage).early_response

    assert len(im_zug.gesendet) == gesendet, "nichts ging an den Server"
    assert plan_fortsetzen.KEY in im_zug.state["entities"], "der Plan bleibt für die Person"
    assert antwort.content == bot_text("de", "write.planOnlyButton",
                                       knopf=bot_text("de", "action.plan.weiterKnopf"))
    assert _PLAN_KNOPF in antwort.quick_replies
    assert _status(im_zug) == "wartet_freigabe"


def test_3_der_klick_der_person_setzt_weiter_fort(im_zug, vorlauf):
    _plan_laeuft(im_zug, vorlauf)
    im_zug.skript.append(_GELOESCHT)

    antwort = vorlauf(_h_req(message="Plan fortsetzen", action=plan_fortsetzen.AKTION,
                             action_params={})).early_response

    assert "continuationToken" in im_zug.gesendet[-1]["arguments"]
    assert "gelöscht" in antwort.content and _status(im_zug) == "fertig"


def test_3_der_satz_steht_in_beiden_sprachen():
    de, en = (bot_text(s, "write.planOnlyButton", knopf="X") for s in ("de", "en"))
    assert de and en and de != en and "X" in de and "X" in en


# ── 4 [NIT] Die Studio-Ansicht zeigt die Menge als Zahl ───────────────────────────────────────

def test_4_die_studio_ansicht_zeigt_die_menge_der_abnahme_als_zahl():
    abnahme = remember_pending("wlo_create_content", {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s",
                               now=time.time())
    entities = {"thema": "Optik", "_pending_write": abnahme}
    for nr in range(3):
        qr_merker.merken(entities, [f"Chip {nr}"])
    abnahme[qr_merker.ABNAHME_VOLL] = True
    menge = list(abnahme[qr_merker.AN_ABNAHME])

    gezeigt = entities_for_display(entities)

    sicht = gezeigt["_pending_write"]
    assert sicht[qr_merker.AN_ABNAHME] == 3, "die Zahl, nicht die Liste der Abdrücke"
    assert sicht[qr_merker.ABNAHME_VOLL] is True and sicht["token"] == TOKEN_PLACEHOLDER
    assert sicht["tool"] == "wlo_create_content"
    assert not any(a in json.dumps(sicht) for a in menge)
    assert abnahme[qr_merker.AN_ABNAHME] == menge, "die Sitzung selbst bleibt unberührt"


def test_4_ohne_menge_bleibt_die_ansicht_wie_sie_war():
    abnahme = remember_pending("wlo_create_content", {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s",
                               now=time.time())

    sicht = entities_for_display({"_pending_write": abnahme})["_pending_write"]

    assert set(sicht) == set(abnahme) and qr_merker.AN_ABNAHME not in sicht


# ── 5 [NIT] Festgehalten: wer die Menge erbt und wer nicht ────────────────────────────────────

def test_5_eine_neue_vorschau_erbt_die_menge_nicht(monkeypatch):
    """Dokumentiertes Verhalten (Plan §24, FR-E5), hier festgenagelt: ersetzt eine ANDERE Abnahme
    die offene (das Modell legt nach einem Änderungswunsch neu vor), beginnt sie mit dem Fenster
    ihres Zugs. Ein Chip, der älter ist als drei Antworten vor IHRER Vorschau, zählt aus einem
    Client ohne Merkmal wie getippt — die bekannte Grenze des Fensters."""
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    _kein_modell(monkeypatch)
    for _ in range(3):
        assert _grund(welt.zug("Ja")) == "nur_knopf"        # das Fenster altert leer
    alt = welt.offen
    assert len(alt[qr_merker.AN_ABNAHME]) == 2

    # ein anderer Vorgang: neue Abnahme im selben Platz (wie ``tool_loop`` nach neuer Vorschau)
    neu = merke_vorschau(remember_pending("wlo_create_content", {"title": "Anderes Blatt"},
                                          "Bz8-_QmZ2kLpWvRt7NbYcE4s", now=time.time()),
                         "Vorschau: legt „Anderes Blatt“ an.")
    welt.db["_pending_write"] = neu
    welt.zugende(ChatResponse(session_id="bb-1", content="Bitte prüfen.",
                              quick_replies=[abnahme_chip.knopf(_LABEL, neu)]))

    assert qr_merker.AN_ABNAHME not in welt.offen, "nichts geerbt, das Fenster war leer"
    assert _grund(welt.zug("Okay")) == "eingeloest", "die dokumentierte Grenze"


def test_5_uebernehmen_gibt_auch_den_vollen_deckel_weiter():
    alt = {"tool": "x", qr_merker.AN_ABNAHME: ["a" * 16, "b" * 16], qr_merker.ABNAHME_VOLL: True}
    neu: dict = {"tool": "x"}

    qr_merker.uebernehmen(neu, alt)

    assert neu[qr_merker.AN_ABNAHME] == alt[qr_merker.AN_ABNAHME]
    assert neu[qr_merker.ABNAHME_VOLL] is True
    assert qr_merker.war_schnellantwort({"_pending_write": neu}, "nie gezeigt") is True
    ohne: dict = {}
    qr_merker.uebernehmen(ohne, None)
    qr_merker.uebernehmen(ohne, {"tool": "x"})
    assert ohne == {}
