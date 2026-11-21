"""Plan 2026-11-20, „H-Review behoben“ — die Befunde des Reviews zu Paket H („Gliederungsdatei in
WLO behalten oder löschen“, ``wlo_delete_own_content``; 0 CRITICAL, 1 MAJOR, 7 MINOR, 4 NIT).

Jeder Abschnitt trägt die Nummer seines Befunds. Die Zug-Tests gehen durch den echten Vorlauf
(``graph/nodes/preflight``), den echten MCP-Client und die echte Einlösung — nur der Transport ist
eine Attrappe. Kein Aufruf an einen echten MCP.
"""

from __future__ import annotations

import asyncio
import logging
import pathlib
from dataclasses import replace
from typing import Any

import pytest
import yaml

from boerdi.api.schemas import ChatRequest, Environment, SafetyDecision
from boerdi.domain import abnahme_chip, host_capabilities, write_confirm
from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.graph import state as state_mod
from boerdi.graph.nodes import preflight as pf_mod
from boerdi.i18n.bot_text import bot_text
from boerdi.services import arbeitsstand, plan_fortsetzen, zustimmung_pruefen
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablage import vorgang_teil
from boerdi.services.ablauf import fortschritt, freigabe_zug, treiber, zug_basis
from boerdi.services.mcp import client, faehigkeiten, transport
from boerdi.services.rate_limits import RateVerdict
from tests._chip import bestaetigungs_chip, chip_teile
from tests.test_ablauf_zug import _S
from tests.test_h_gliederung_loeschen import (  # noqa: F401  (Fixtures ``lage``, ``im_zug``)
    _GELOESCHT,
    _VORSCHAU,
    BLOCK,
    SITZUNG,
    TOKEN,
    W,
    _ablage,
    _ablauf,
    _bis_zur_box,
    _bis_zur_frage,
    _el,
    _gl,
    _status,
    _vorschau,
    _Welt,
    im_zug,
    lage,
)
from tests.test_mcp_client import mcp_state  # noqa: F401  (Fixture)
from tests.test_paket_s_zug import _starte as _s_starte
from tests.test_paket_s_zug import im_zug as s_zug  # noqa: F401  (Fixture, anderer Ablauf)

_SEED = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml"
_NICHT_VORBEREITET = {"de": "nichts gelöscht", "en": "nothing was deleted"}


def _req(sprache: str = "de", **mehr: Any) -> ChatRequest:
    return ChatRequest(session_id=SITZUNG, **{"message": "", **mehr},
                       environment=Environment(locale=sprache))


def _nichts_gesendet_ausser_der_vorschau(im_zug) -> bool:  # noqa: F811
    return [(g["tool"], g["arguments"]) for g in im_zug.gesendet] == [(W, {"nodeIds": ["n-0"]})]


# ── Der Vorlauf als Ganzes (Befund 8: Verhalten statt Quelltext-Suche) ────────────────────────

@pytest.fixture
def vorlauf(im_zug, monkeypatch):  # noqa: F811
    """Ein Zug wie im Graphen: das Urteil aus ``setup`` (``discard_stale_approval``), dann der
    echte Vorlauf-Knoten. Gepatcht sind nur Drosselung, Sicherheitsprüfung und Protokoll."""
    async def erlaubt(*_a, **_k):
        return RateVerdict(allowed=True)

    async def nichts(*_a, **_k):
        return None

    async def harmlos(*_a, **_k):
        return SafetyDecision(risk_level="low")

    monkeypatch.setattr(pf_mod, "check_rate_limit", erlaubt)
    monkeypatch.setattr(pf_mod, "_log_early_quality", nichts)
    monkeypatch.setattr(pf_mod, "log_safety_event", nichts)
    monkeypatch.setattr(pf_mod, "save_message", nichts)
    monkeypatch.setattr(pf_mod, "assess_safety", harmlos)
    for name in ("save_message", "update_session"):
        monkeypatch.setattr(plan_fortsetzen, name, nichts)
    monkeypatch.setattr(plan_fortsetzen, "schreiben_erlaubt", lambda: True)
    monkeypatch.setattr(plan_fortsetzen, "aufrufer_kennung", lambda: "p:streuwert-a")

    def zug(anfrage: ChatRequest):
        client.reset_prepared_writes()          # Zugbeginn (``setup``)
        ctx = state_mod.TurnContext(req=anfrage)
        ctx.session_state = {"entities": im_zug.state["entities"]}
        ctx.client_ip = "1.2.3.4"

        async def lauf():
            await wa_mod.discard_stale_approval(_S(), anfrage, ctx.session_state)
            return await pf_mod.preflight(ctx, _S())

        return asyncio.run(lauf())

    return zug


def _chip_anfrage(im_zug, sprache: str = "de") -> ChatRequest:  # noqa: F811
    offen = im_zug.state["entities"]["_pending_write"]
    label, aktion, params = chip_teile(bestaetigungs_chip(offen, sprache))
    return _req(sprache, message=label, action=aktion, action_params=params)


def test_vorlauf_der_knopf_unter_der_vorschau_loescht_genau_die_gliederung(im_zug, vorlauf):  # noqa: F811
    _vorschau(im_zug)
    im_zug.skript.append(_GELOESCHT)

    aus = vorlauf(_chip_anfrage(im_zug))

    assert [(g["tool"], g["arguments"]) for g in im_zug.gesendet][1:] == [
        (W, {"nodeIds": ["n-0"], "confirmToken": TOKEN})]
    assert "gelöscht" in aus.early_response.content and _status(im_zug) == "fertig"


def test_vorlauf_plan_fortsetzen_mit_complete_false_loescht_nur_mit_der_bindung(im_zug, vorlauf):  # noqa: F811
    """Der Server antwortet nach dem Ja mit ``complete: false`` — „Plan fortsetzen“ sendet den
    Fortsetzungs-Schlüssel nur, solange die Bindung an den Lauf steht; danach der Satz je Datei."""
    _vorschau(im_zug)
    weiter = "Weiter-0123456789abcdefgh"
    im_zug.skript.append({"result": {
        "content": [{"type": "text", "text": "Eigene Inhalte löschen: 0 von 1."}],
        "structuredContent": {"complete": False, "continuationToken": weiter,
                              "progress": {"done": 0, "total": 1},
                              "items": [{"nodeId": "n-0", "status": "pending"}]}}})
    erste = vorlauf(_chip_anfrage(im_zug)).early_response
    assert _status(im_zug) == treiber.WARTET_FREIGABE
    assert any(plan_fortsetzen.AKTION in k for k in erste.quick_replies)
    assert weiter not in erste.content

    im_zug.skript.append(_GELOESCHT)
    zweite = vorlauf(_req(message="Plan fortsetzen", action=plan_fortsetzen.AKTION,
                          action_params={})).early_response

    assert [(g["tool"], g["arguments"]) for g in im_zug.gesendet][2:] == [
        (W, {"nodeIds": ["n-0"], "continuationToken": weiter})]
    assert "gelöscht" in zweite.content and _status(im_zug) == "fertig"


def test_vorlauf_plan_fortsetzen_ohne_bindung_sendet_nichts(im_zug, vorlauf):  # noqa: F811
    _vorschau(im_zug)
    im_zug.skript.append({"result": {
        "content": [{"type": "text", "text": "Eigene Inhalte löschen: 0 von 1."}],
        "structuredContent": {"complete": False, "continuationToken": "Weiter-0123456789abcdefgh",
                              "items": [{"nodeId": "n-0", "status": "pending"}]}}})
    vorlauf(_chip_anfrage(im_zug))
    im_zug.vorgang.akte["teile"]["ablage"]["wert"]["inhalte"][0].update(rolle="beides")

    antwort = vorlauf(_req(message="Plan fortsetzen", action=plan_fortsetzen.AKTION,
                           action_params={})).early_response

    assert len(im_zug.gesendet) == 2, "Vorschau und erstes Ja — die Fortsetzung ging nicht hinaus"
    assert "abgelehnt" not in antwort.content.lower()
    assert antwort.content == bot_text(
        "de", "action.ablauf.gliederung.nichtFortgesetzt",
        grund=bot_text("de", "action.ablauf.gliederung.bindung.sonst"))
    assert _status(im_zug) == treiber.WARTET_FREIGABE
    # der Plan bleibt (er kann schon gelöscht haben) — „Plan fortsetzen“ steht wieder da
    assert plan_fortsetzen.KEY in im_zug.state["entities"]
    assert [k.split("|")[2] for k in antwort.quick_replies] == [plan_fortsetzen.AKTION]


def test_vorlauf_scheitert_die_fortsetzung_sagt_der_lauf_je_datei_was_feststeht(im_zug, vorlauf):  # noqa: F811
    """Befund 1: nach einem angelaufenen Plan endet der Lauf nicht still über ``bei_fehler`` —
    was der erste Abschnitt gelöscht hat, steht da; alles andere ist „nicht bestätigt“."""
    teile = im_zug.vorgang.akte["teile"]
    teile["ablage"]["wert"] = _ablage(("struktur", "struktur"))
    teile["gliederung_wlo"]["wert"] = {"format": "wlo.gliederung@1", "anzahl": 2, "dateien": [
        {"node_id": "n-0", "name": "t0.pdf"}, {"node_id": "n-1", "name": "t1.pdf"}]}
    _vorschau(im_zug)
    im_zug.skript.append({"result": {
        "content": [{"type": "text", "text": "Eigene Inhalte löschen: 1 von 2."}],
        "structuredContent": {"complete": False, "continuationToken": "Weiter-0123456789abcdefgh",
                              "items": [{"nodeId": "n-0", "status": "deleted"},
                                        {"nodeId": "n-1", "status": "pending"}]}}})
    vorlauf(_chip_anfrage(im_zug))
    im_zug.skript.append({"error": {"message": "Interner Fehler", "kind": "tool"}})

    antwort = vorlauf(_req(message="Plan fortsetzen", action=plan_fortsetzen.AKTION,
                           action_params={})).early_response

    zeilen = antwort.content.splitlines()
    assert any("t0" in z and "gelöscht" in z for z in zeilen)
    assert any("t1" in z and "nicht bestätigt" in z for z in zeilen)
    assert not any("t1" in z and "bleibt" in z for z in zeilen)
    assert _status(im_zug) == "fertig" and "plan_stand" not in im_zug.vorgang.akte["lauf"]
    stand = {e["node_id"]: e["stand"] for e in teile["ablage"]["wert"]["inhalte"]}
    assert stand == {"n-0": "geloescht", "n-1": "stored"}


def test_nach_abbruch_bleibt_nur_was_feststeht():
    gl = _gl()
    assert gl.nach_abbruch([{"nodeId": "a", "status": "deleted", "x": 1},
                            {"nodeId": "b", "status": "kept", "code": "in_use"},
                            {"nodeId": "c", "status": "pending"},
                            {"nodeId": "d", "status": "failed"}, "kaputt"]) == {
        "complete": False, "items": [{"nodeId": "a", "status": "deleted"},
                                     {"nodeId": "b", "status": "kept", "code": "in_use"}]}
    assert gl.nach_abbruch(None) == {"complete": False, "items": []}


# ── Befund 1 (MAJOR): keine Frage, wenn der Schritt nicht vorlegen könnte; und nie still ──────

def test_b1_im_studio_verborgen_oder_ohne_schreibrecht_fragt_der_ablauf_nicht(lage):  # noqa: F811
    welt = _Welt(_ablage())
    welt.vorlegbar = False
    aus = _bis_zur_frage(welt)
    assert aus.lauf["status"] == "fertig" and "gliederung_wlo" not in welt.teile
    assert aus.texte == ["Fertig."]


def test_b1_ohne_auskunft_oder_ohne_vorlege_naht_fragt_der_ablauf_nicht(lage):  # noqa: F811
    """Fail closed: eine Umgebung, die nicht sagen kann, ob vorgelegt werden dürfte."""
    ablauf = _ablauf()
    lauf = {"ablauf": ablauf.id, "fassung": treiber.fassung(ablauf), "schritt": "laden",
            "offener_block": BLOCK, "status": treiber.WARTET, "gewaehlt": []}
    antwort = {"aktion": "bereitgestellt", "ort": "wlo", "ablage": {"abgebrochen": 0}}
    for aendern in ({"vorlegbar": None}, {"vorlegen": None}, {"gesperrt": frozenset({W})}):
        umgebung = replace(_Welt(_ablage()).umgebung, **aendern)
        aus = asyncio.run(treiber.weiter(ablauf, dict(lauf), antwort, umgebung))
        assert aus.lauf["status"] == "fertig" and aus.texte == ["Fertig."], aendern


def test_b1_die_auskunft_des_zugs_ist_dieselbe_pruefung_wie_beim_vorlegen(im_zug, monkeypatch):  # noqa: F811
    """``werkzeuge_aus`` im Studio, lesende Einbettung, ohne Schreibrecht — wie ``_vorlegen``."""
    umgebung = zug_basis.umgebung(_S(), _req(), im_zug.state["entities"], [])
    assert umgebung.vorlegbar is not None and umgebung.vorlegbar(W) is True
    monkeypatch.setattr(wa_mod, "verborgene_werkzeuge", lambda: frozenset({W}))
    assert umgebung.vorlegbar(W) is False
    monkeypatch.setattr(wa_mod, "verborgene_werkzeuge", lambda: frozenset())
    lesend = ChatRequest(session_id=SITZUNG, message="", environment=Environment(
        locale="de", tool_mode=host_capabilities.LESEND))
    assert zug_basis.umgebung(_S(), lesend, im_zug.state["entities"], []).vorlegbar(W) is False
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: False)
    assert umgebung.vorlegbar(W) is False


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_b1_abgemeldet_nach_der_frage_sagt_dass_nichts_geloescht_wurde(lage, sprache):  # noqa: F811
    welt = _Welt(_ablage(), sprache)
    lauf = _bis_zur_frage(welt).lauf
    lage["auth"] = False                                   # zwischen Frage und Klick
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), lauf, "loeschen", None, welt.umgebung))
    assert welt.vorgelegt == [] and aus.freigabe is None and aus.lauf["status"] == "fertig"
    assert _NICHT_VORBEREITET[sprache] in aus.texte[0] and aus.texte[-1] == "Fertig."
    assert aus.texte[0] == bot_text(sprache, "action.ablauf.gliederung.nichtVorbereitet")


def test_b1_nach_einem_angelaufenen_plan_behauptet_der_satz_nicht_nichts_geloescht(lage):  # noqa: F811
    """Ein Plan hat schon gelöscht, die Vorschau lässt sich danach nicht mehr holen."""
    welt = _Welt(_ablage())
    lauf = {**_bis_zur_box(welt).lauf, "plan_angelaufen": True}
    lage["auth"] = False
    aus = asyncio.run(treiber.erneut_vorlegen(_ablauf(), lauf, welt.umgebung))
    assert _NICHT_VORBEREITET["de"] not in "\n".join(aus.texte)
    assert aus.texte[0] == bot_text("de", "action.ablauf.gliederung.nichtVorbereitetPlan")


def test_b1_ein_anderes_schreibendes_werkzeug_bekommt_den_satz_nicht():
    """Der Satz gehört zum Löschen — „nicht vorgelegt“ heißt sonst weiter nur ``bei_fehler``."""
    roh = {"id": "anders", "titel": {"de": "A"}, "aktiv": True, "ausloeser": [{"art": "knopf"}],
           "voraussetzungen": ["anmeldung"],
           "schritte": [{"id": "s", "typ": "werkzeug", "werkzeug": "wlo_move_collection",
                         "freigabe": {"de": "Das würde umgehängt:"},
                         "argumente": {"nodeId": "a", "newParentId": "b"}, "bei_fehler": "e"},
                        {"id": "e", "typ": "ende", "text": {"de": "Fertig."}}]}

    async def lader(_name):
        return None

    aus = asyncio.run(treiber.starten(AblaufArea.model_validate(roh),
                                      treiber.Umgebung(teile=lader)))
    assert aus.texte == ["Fertig."]


def test_b1_zug_verborgenes_werkzeug_beim_erneuten_vorlegen_endet_nicht_still(im_zug, monkeypatch):  # noqa: F811
    """„Vorschau erneut zeigen“, während das Werkzeug im Studio ausgeschaltet wurde: nichts geht
    hinaus, der Lauf nimmt ``bei_fehler`` — mit dem Satz, dass nichts gelöscht wurde."""
    monkeypatch.setattr(wa_mod, "verborgene_werkzeuge", lambda: frozenset({W}))
    antwort = asyncio.run(freigabe_zug.erneut(_S(), _req(
        action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "baum"}), im_zug.state))
    assert im_zug.gesendet == [] and _status(im_zug) == "fertig"
    assert _NICHT_VORBEREITET["de"] in antwort.content and "Fertig." in antwort.content


def test_b1_ohne_persoenliche_anmeldung_wartet_der_lauf_statt_zu_enden(im_zug, monkeypatch):  # noqa: F811
    """Gastkonto mit Schreibrecht (nicht persönlich): „Vorschau erneut zeigen“ rechnet den Schritt
    nicht — er nähme sonst ``bei_fehler`` und der Lauf wäre zu Ende."""
    monkeypatch.setattr(freigabe_zug.mcp_auth, "has_personal_auth", lambda: False)
    antwort = asyncio.run(freigabe_zug.erneut(_S(), _req(
        action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "baum"}), im_zug.state))
    assert antwort.content == bot_text("de", "action.ablauf.freigabeOhneAnmeldung")
    assert im_zug.gesendet == [] and _status(im_zug) == treiber.WARTET_FREIGABE


# ── Befund 2: die Bindung steht beim „Freigeben“ nicht mehr ───────────────────────────────────

def _faehigkeit_weg(_z):
    faehigkeiten.vergessen()


@pytest.mark.parametrize("aendern", [
    _faehigkeit_weg,                                                       # der MCP führt es nicht
    lambda z: z.vorgang.akte["lauf"].pop(_gl().BLOCK),
    lambda z: z.vorgang.akte["teile"]["ablage"]["wert"]["inhalte"][0].update(rolle="beides"),
], ids=["faehigkeit", "block", "rolle"])
@pytest.mark.parametrize("sprache", ["de", "en"])
def test_b2_ohne_bindung_kein_aufruf_ein_eigener_satz_und_der_lauf_wartet(
        im_zug, vorlauf, aendern, sprache):  # noqa: F811
    _vorschau(im_zug)
    anfrage = _chip_anfrage(im_zug, sprache)
    aendern(im_zug)

    antwort = vorlauf(anfrage).early_response

    assert _nichts_gesendet_ausser_der_vorschau(im_zug)
    assert "_pending_write" not in im_zug.state["entities"]
    assert _NICHT_VORBEREITET[sprache] in antwort.content
    # WLO hat den Aufruf nie gesehen — also auch nichts „abgelehnt“
    assert antwort.content != bot_text(sprache, "write.executeRejected")
    assert "abgelehnt" not in antwort.content and "rejected" not in antwort.content
    assert im_zug.vorgang.akte["lauf"]["status"] == treiber.WARTET_FREIGABE
    assert [k.split("|")[2] for k in antwort.quick_replies] == [
        freigabe_zug.AKTION_ERNEUT, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]


def test_b2_der_grund_steht_in_einfachen_worten_da(im_zug, vorlauf):  # noqa: F811
    _vorschau(im_zug)
    anfrage = _chip_anfrage(im_zug)
    faehigkeiten.vergessen()
    antwort = vorlauf(anfrage).early_response
    assert antwort.content == bot_text(
        "de", "action.ablauf.gliederung.nichtFreigegeben",
        grund=bot_text("de", "action.ablauf.gliederung.bindung.ohne_werkzeug"))


def test_b2_der_lauf_wartet_in_einem_anderen_gespraech_nichts_geht_hinaus(im_zug, vorlauf):  # noqa: F811
    """Der Vorgang wartet inzwischen woanders: der Vorlauf nimmt den Verweis, die Abnahme fällt
    („gehört zu einem Ablauf, der nicht mehr darauf wartet“) — kein Aufruf."""
    _vorschau(im_zug)
    anfrage = _chip_anfrage(im_zug)
    im_zug.vorgang.status = "wartet_person"
    im_zug.vorgang.session_id = "ein-anderes-gespraech-01"

    antwort = vorlauf(anfrage).early_response

    assert _nichts_gesendet_ausser_der_vorschau(im_zug)
    assert "_pending_write" not in im_zug.state["entities"]
    assert antwort.content == bot_text("de", "action.ablauf.freigabeNichtMehrOffen")
    assert im_zug.vorgang.akte["lauf"]["status"] == treiber.WARTET_FREIGABE


@pytest.mark.parametrize("getippt", [False, True], ids=["knopf", "getippt"])
def test_b2_abgemeldet_beim_freigeben_geht_nichts_hinaus(im_zug, vorlauf, lage, monkeypatch,  # noqa: F811
                                                         getippt):
    """Ohne die Anmeldung ist es ein anderer Aufrufer: die Abnahme fällt, nichts wird gesendet —
    und die Person liest, warum (auch nach einem getippten Ja)."""
    from boerdi.services import abnahme_hinweis

    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(abnahme_hinweis, "save_message", nichts)
    _vorschau(im_zug)
    anfrage = _req(message="Ja") if getippt else _chip_anfrage(im_zug)
    lage["auth"] = False
    lage["kennung"] = "d:dienstkonto"

    antwort = vorlauf(anfrage).early_response

    assert _nichts_gesendet_ausser_der_vorschau(im_zug)
    assert "_pending_write" not in im_zug.state["entities"]
    assert antwort.content == bot_text("de", "write.callerChanged")
    assert im_zug.vorgang.akte["lauf"]["status"] == treiber.WARTET_FREIGABE


# ── Befund 3: „bleibt in WLO“ nur, wenn der Server es gesagt hat ──────────────────────────────

_DATEIEN = {"dateien": [{"node_id": "n-0", "name": "t0.pdf"}, {"node_id": "n-1", "name": "t1.pdf"}]}


@pytest.mark.parametrize("ergebnis", [
    {"complete": True, "items": [{"nodeId": "n-0", "status": "deleted"}]},      # n-1 fehlt
    {"complete": True, "items": [{"nodeId": "n-0", "status": "deleted"},
                                 {"nodeId": "n-1", "status": "neu_erfunden"}]},
    {"complete": True, "items": [{"nodeId": "n-0", "status": "deleted"},
                                 {"nodeId": "n-1"}]},
])
@pytest.mark.parametrize(("sprache", "wort", "nie"), [("de", "nicht bestätigt", "bleibt"),
                                                      ("en", "not confirmed", "stays")])
def test_b3_ohne_eintrag_oder_mit_unbekanntem_status_ist_es_nicht_bestaetigt(
        ergebnis, sprache, wort, nie):
    text = _gl().bericht(ergebnis, _DATEIEN, sprache)["text"]
    zeile = next(z for z in text.splitlines() if "t1" in z)
    assert wort in zeile and nie not in zeile


def test_b3_bleibt_steht_nur_bei_status_kept():
    text = _gl().bericht({"items": [{"nodeId": "n-0", "status": "kept", "code": "in_use"},
                                    {"nodeId": "n-1", "status": "kept"}]}, _DATEIEN, "de")["text"]
    assert text.count("bleibt in WLO") == 2 and "wird verwendet" in text


# ── Befund 4: die Wache sitzt am untersten gemeinsamen Weg (``transport.call_tool``) ──────────

def test_b4_der_transport_selbst_sendet_das_loeschen_nie_ohne_erlaubnis(monkeypatch):
    """Vier Module rufen ``transport.call_tool`` direkt (Ablage, Aufträge, Anmeldung,
    Fremdwerkzeuge) — an ``client._einzelaufruf`` vorbei. Die Wache gilt auch für sie."""
    gesendet: list[tuple[str, Any]] = []

    async def unten(tool_name, arguments, target_url, **_kw):
        gesendet.append((tool_name, arguments))
        return {"result": {"content": []}}

    monkeypatch.setattr(transport, "_call_tool", unten)
    monkeypatch.setattr(transport, "resolve_mcp_url", lambda url: url or "http://mcp.test/mcp")

    for args in ({"nodeIds": ["n-0"]}, {"nodeIds": ["n-0"], "confirmToken": TOKEN},
                 {"nodeIds": ["n-0"], "continuationToken": TOKEN}, None):
        antwort = asyncio.run(transport.call_tool(W, args))
        assert antwort["error"]["kind"] == "tool", args
    assert gesendet == []
    # auch an einen fremden Server nicht (``fremdwerkzeuge`` nennt eine eigene Adresse)
    asyncio.run(transport.call_tool(W, {"nodeIds": ["n-0"]}, url="http://fremd.test/mcp"))
    assert gesendet == []
    with _el().erlaubnis({"n-0"}):
        asyncio.run(transport.call_tool(W, {"nodeIds": ["n-9"], "confirmToken": TOKEN}))
        assert gesendet == []
        asyncio.run(transport.call_tool(W, {"nodeIds": ["n-0"], "confirmToken": TOKEN}))
    assert gesendet == [(W, {"nodeIds": ["n-0"], "confirmToken": TOKEN})]
    # jedes andere Werkzeug bleibt unberührt
    asyncio.run(transport.call_tool("wlo_auth_status", {}))
    assert gesendet[-1] == ("wlo_auth_status", {})


# ── Befund 5: nur der Knopf unter der Vorschau — kein getipptes Ja, kein Modell ───────────────

def test_b5_das_urteil_fuer_ein_werkzeug_nur_im_ablauf_fragt_nie_das_modell(monkeypatch):
    async def modell(*_a, **_k):
        raise AssertionError("das Modell urteilt nicht über ein unumkehrbares Löschen")

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", modell)
    urteil = zustimmung_pruefen.urteil
    assert asyncio.run(urteil("Ja", W)) == zustimmung_pruefen.NUR_KNOPF
    assert asyncio.run(urteil("ja, rein damit", W)) != zustimmung_pruefen.JA
    assert asyncio.run(urteil("nein", W)) == zustimmung_pruefen.NEIN
    # jedes andere Werkzeug: wie bisher
    assert asyncio.run(urteil("Ja", "wlo_update_content")) == zustimmung_pruefen.JA


@pytest.mark.parametrize(("sprache", "nachricht"), [("de", "Ja"), ("en", "Yes"),
                                                    ("de", "Ja, so ausführen")])
def test_b5_ein_getipptes_ja_loescht_nicht_und_zeigt_die_vorschau_mit_dem_knopf(
        im_zug, vorlauf, sprache, nachricht):  # noqa: F811
    _vorschau(im_zug)
    vorher = dict(im_zug.state["entities"]["_pending_write"])

    antwort = vorlauf(_req(sprache, message=nachricht)).early_response

    assert _nichts_gesendet_ausser_der_vorschau(im_zug)
    assert antwort.content == bot_text(sprache, "write.confirmOnlyByButton")
    offen = im_zug.state["entities"]["_pending_write"]
    assert offen["id"] == vorher["id"], "dieselbe Abnahme — ihr Knopf gilt weiter"
    assert antwort.quick_replies[0] == bestaetigungs_chip(offen, sprache)
    assert [k.split("|")[2] for k in antwort.quick_replies] == [
        abnahme_chip.AKTION, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]
    assert "wird gelöscht" in str(antwort.ui.model_dump()) and TOKEN not in str(antwort.ui)
    assert _status(im_zug) == treiber.WARTET_FREIGABE

    im_zug.skript.append(_GELOESCHT)
    vorlauf(_chip_anfrage(im_zug, sprache))
    assert _status(im_zug) == "fertig"


def test_b5_das_einloesen_prueft_es_selbst_auch_ohne_das_urteil_aus_setup(im_zug):  # noqa: F811
    """Ein Weg ohne ``setup`` (kein Urteil im Zug): das getippte Ja löst trotzdem nicht ein."""
    _vorschau(im_zug)
    antwort = asyncio.run(wa_mod.redeem_write_approval(_S(), _req(message="Ja, so ausführen"),
                                                       im_zug.state))
    assert antwort is None and _nichts_gesendet_ausser_der_vorschau(im_zug)
    im_zug.state[zustimmung_pruefen.MERKER] = True          # selbst mit einem „ja“-Urteil nicht
    assert asyncio.run(wa_mod.redeem_write_approval(_S(), _req(message="Ja"),
                                                    im_zug.state)) is None
    assert _nichts_gesendet_ausser_der_vorschau(im_zug)


# ── Befund 6: „In WLO behalten“ am wartenden Löschschritt ─────────────────────────────────────

def _aktionen(knoepfe: list[str]) -> list[str]:
    return [k.split("|")[2] for k in knoepfe]


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_b6_die_box_bietet_behalten_an_und_laedt_nicht_zu_aenderungen_ein(im_zug, sprache):  # noqa: F811
    client.reset_prepared_writes()
    im_zug.skript.append(_VORSCHAU)
    antwort = asyncio.run(freigabe_zug.erneut(_S(), _req(
        sprache, action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "baum"}),
        im_zug.state))
    assert _aktionen(antwort.quick_replies) == [
        abnahme_chip.AKTION, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]
    assert antwort.quick_replies[1].split("|")[1] == bot_text(
        sprache, "action.ablauf.gliederung.behaltenKnopf")
    [box] = antwort.ui.ui_bloecke
    inhalt = str(box.model_dump())
    assert bot_text(sprache, "inline.writePreview.ask") not in inhalt
    assert bot_text(sprache, "action.write.confirmChip") in inhalt


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_b6_behalten_beendet_den_lauf_ohne_aufruf(im_zug, vorlauf, sprache):  # noqa: F811
    # Abschluss-Review (A-2): der Knopf trägt die Kennung seiner Vorlage — gedrückt wird der
    # gezeigte Knopf, nicht ein nachgebauter ohne Kennung
    _label, aktion, params = chip_teile(_vorschau(im_zug).quick_replies[1])
    assert aktion == freigabe_zug.AKTION_BEHALTEN

    antwort = vorlauf(_req(sprache, message="In WLO behalten", action=aktion,
                           action_params=params)).early_response

    assert _nichts_gesendet_ausser_der_vorschau(im_zug)
    assert "_pending_write" not in im_zug.state["entities"]
    assert _status(im_zug) == "fertig"
    assert bot_text(sprache, "action.ablauf.gliederung.behaltenGewaehlt") in antwort.content
    assert "Fertig." in antwort.content


def test_b6_nach_einem_nein_steht_behalten_unter_der_antwort(im_zug):  # noqa: F811
    """Die Abnahme ist verworfen (Nein, Frist): der Lauf wartet — mit zwei Wegen weiter."""
    _vorschau(im_zug)
    im_zug.state["entities"].pop("_pending_write")
    assert freigabe_zug.weiter_knopf(SITZUNG, im_zug.state, "de").split("|")[2] == (
        freigabe_zug.AKTION_ERNEUT)
    knopf = freigabe_zug.behalten_knopf(SITZUNG, im_zug.state, "de")
    assert knopf is not None and knopf.split("|")[2] == freigabe_zug.AKTION_BEHALTEN


def test_b6_ein_anderer_freigabe_schritt_bekommt_den_knopf_nicht():
    assert _aktionen(freigabe_zug.knoepfe("x", "de", vorgelegt=False)) == [
        freigabe_zug.AKTION_ERNEUT, freigabe_zug.AKTION_ABBRECHEN]
    assert _aktionen(freigabe_zug.knoepfe("x", "de", vorgelegt=False, werkzeug=W)) == [
        freigabe_zug.AKTION_ERNEUT, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]
    assert freigabe_zug.AKTION_BEHALTEN in pf_mod._DIRECT_ACTIONS


def test_b6_behalten_gilt_nicht_wenn_der_lauf_nicht_an_der_freigabe_wartet(im_zug):  # noqa: F811
    lauf = im_zug.vorgang.akte["lauf"]
    lauf["schritt"], lauf["status"] = "frage", treiber.WARTET_WAHL
    antwort = asyncio.run(freigabe_zug.behalten(_S(), _req(
        action=freigabe_zug.AKTION_BEHALTEN, action_params={"ablauf": "baum"}), im_zug.state))
    assert antwort.content == bot_text("de", "action.ablauf.unbekannt")
    assert im_zug.vorgang.akte["lauf"]["status"] == treiber.WARTET_WAHL


def test_b6_behalten_ueberspringt_keinen_anderen_freigabe_schritt(s_zug):  # noqa: F811
    """Ein nachgebauter Knopf am Freigabe-Schritt eines anderen Werkzeugs: der Lauf wartet weiter
    — „behalten“ gibt es nur am Werkzeug, das nur ein Ablauf ruft."""
    state: dict = {"entities": {}}
    knoepfe = _s_starte(state).quick_replies
    assert freigabe_zug.AKTION_BEHALTEN not in _aktionen(knoepfe)
    anfrage = ChatRequest(session_id="sitzung-0123456789", message="", environment=Environment(
        locale="de"), action=freigabe_zug.AKTION_BEHALTEN, action_params={"ablauf": "anhaengen"})

    antwort = asyncio.run(freigabe_zug.behalten(_S(), anfrage, state))

    assert antwort.content == bot_text("de", "action.ablauf.unbekannt")
    verweis = arbeitsstand.verweis(state["entities"],
                                   arbeitsstand.aufrufer_fuer("sitzung-0123456789"))
    assert verweis["lauf"]["status"] == treiber.WARTET_FREIGABE and s_zug.gerufen == []


# ── Befund 7: die Leiste zählt Halte hinter einem Dienst mit Ausweg zum Ende nicht voraus ─────

def test_b7_am_entwurf_ist_der_letzte_schritt_der_letzte():
    ablauf = AblaufArea.model_validate(yaml.safe_load(_SEED.read_text(encoding="utf-8")))
    for schritt in ("entwurf_thema", "entwurf_dokument", "entwurf_inhalte", "entwurf_ordner"):
        assert fortschritt.position(ablauf, schritt, 8) == (8, 8), schritt
    # an der Frage selbst zählt, was dann noch kommen kann: die Freigabe
    assert fortschritt.position(ablauf, "gliederung_frage", 9) == (9, 10)
    assert fortschritt.position(ablauf, "gliederung_loeschen", 10) == (10, 10)


def test_b7_ein_dienst_ohne_ausweg_zum_ende_zaehlt_weiter_voraus():
    """Die Regel gilt nur, wo ``bei_fehler`` des Dienstes direkt zum Ende führt."""
    def roh(bei_fehler: str) -> dict:
        return {"id": "leiste", "titel": {"de": "L"}, "ausloeser": [{"art": "knopf"}],
                "schritte": [
                    {"id": "a", "typ": "nachricht", "text": {"de": "A?"}, "optionen": [
                        {"id": "ja", "label": {"de": "Weiter so"}, "ziel": "d"}]},
                    {"id": "d", "typ": "werkzeug", "werkzeug": "bereitgestellt",
                     "schreibt": "bereit", "bei_fehler": bei_fehler},
                    {"id": "b", "typ": "nachricht", "text": {"de": "B?"}, "optionen": [
                        {"id": "ja", "label": {"de": "Zum Ende"}, "ziel": "e"}]},
                    {"id": "sonst", "typ": "nachricht", "text": {"de": "Sonst?"}, "optionen": [
                        {"id": "ja", "label": {"de": "Auch zum Ende"}, "ziel": "e"}]},
                    {"id": "e", "typ": "ende"}]}

    assert fortschritt.position(AblaufArea.model_validate(roh("sonst")), "a", 1) == (1, 2)
    assert fortschritt.position(AblaufArea.model_validate(roh("e")), "a", 1) == (1, 1)


# ── Befund 10: die Erlaubnis endet mit dem Block — auch für Tasks, die in ihm entstanden ──────

def test_b10_eine_im_block_gestartete_aufgabe_behaelt_die_erlaubnis_nicht():
    el = _el()

    async def lauf() -> tuple[Any, Any]:
        los = asyncio.Event()

        async def spaeter():
            await los.wait()
            return el.nicht_moeglich(W, {"nodeIds": ["n-0"]})

        with el.erlaubnis({"n-0"}):
            im_block = el.nicht_moeglich(W, {"nodeIds": ["n-0"]})
            aufgabe = asyncio.create_task(spaeter())     # erbt den Kontext des Blocks
        los.set()
        return im_block, await aufgabe

    im_block, danach = asyncio.run(lauf())
    assert im_block is None and danach, "nach dem Block ist die Erlaubnis für jeden zu"


# ── Befund 11: die Argumentzeile im Log nennt die Kennungen dieses Werkzeugs nicht ────────────

def test_b11_das_log_nennt_nur_die_anzahl_der_kennungen(mcp_state, monkeypatch, caplog):  # noqa: F811
    from tests.test_mcp_client import _wire_tool_url, _wire_transport

    _wire_tool_url(monkeypatch)
    _wire_transport(monkeypatch, [{"result": {"content": [{"type": "text", "text": "ok"}]}}])
    geheim = ["kennung-geheim-0001", "kennung-geheim-0002"]
    with caplog.at_level(logging.INFO), _el().erlaubnis(geheim):
        asyncio.run(client.call_mcp_tool_antwort(W, {"nodeIds": geheim}, use_cache=False))
    zeilen = [r.getMessage() for r in caplog.records]
    assert not any("kennung-geheim" in z for z in zeilen), zeilen
    assert any("MCP tool" in z and "2" in z for z in zeilen)
    # andere Werkzeuge behalten ihre Kennungen (Filterfehler finden)
    caplog.clear()
    with caplog.at_level(logging.INFO):
        asyncio.run(client.call_mcp_tool_antwort("get_node_details",
                                                 {"nodeId": "kennung-offen-01"}))
    assert any("kennung-offen-01" in r.getMessage() for r in caplog.records)


# ── Befund 12 und die Texte der Box ───────────────────────────────────────────────────────────

def test_b12_der_seed_nennt_den_knopf_so_wie_er_heisst():
    roh = yaml.safe_load(_SEED.read_text(encoding="utf-8"))
    [schritt] = [s for s in roh["schritte"] if s["id"] == "gliederung_loeschen"]
    for sprache in ("de", "en"):
        text = schritt["freigabe"][sprache]
        assert bot_text(sprache, "action.write.confirmChip") in text, text
        assert "freigibst" not in text and "approve" not in text


# ── Allgemein: gelöschte Knoten gelten in der Ablage nicht mehr als vorhanden ─────────────────

def test_nach_dem_loeschen_steht_der_knoten_in_der_ablage_als_geloescht(lage):  # noqa: F811
    welt = _Welt(_ablage(("struktur", "struktur", "inhalt")))
    lauf = _bis_zur_box(welt).lauf
    ergebnis = {"complete": True, "items": [{"nodeId": "n-0", "status": "deleted"},
                                            {"nodeId": "n-1", "status": "kept", "code": "in_use"}]}
    aus = welt.nimm(asyncio.run(treiber.weiter_freigabe(_ablauf(), lauf, ergebnis,
                                                        welt.umgebung)))
    je = {e["node_id"]: e for e in welt.teile["ablage"]["inhalte"]}
    assert je["n-0"]["stand"] == "geloescht" and je["n-0"]["neu"] is False
    assert je["n-1"]["stand"] == "stored" and je["n-2"]["stand"] == "stored"
    assert [t[0] for t in aus.neue_teile].count(vorgang_teil.TEIL) == 1
    # später fragt der Ablauf nur noch nach dem, was noch da ist
    assert _gl().loeschbar(welt.teile["ablage"], aus.lauf) == [{"node_id": "n-1", "name": "t1.pdf"}]


def test_ohne_geloeschten_knoten_bleibt_die_ablage_wie_sie_war(lage):  # noqa: F811
    welt = _Welt(_ablage())
    lauf = _bis_zur_box(welt).lauf
    aus = asyncio.run(treiber.weiter_freigabe(_ablauf(), lauf, {"complete": True, "items": [
        {"nodeId": "n-0", "status": "kept", "code": "in_use"}]}, welt.umgebung))
    assert vorgang_teil.TEIL not in [t[0] for t in aus.neue_teile]


def test_zug_nach_dem_loeschen_ist_die_gespeicherte_ablage_gezeichnet(im_zug, vorlauf):  # noqa: F811
    _vorschau(im_zug)
    im_zug.skript.append(_GELOESCHT)
    vorlauf(_chip_anfrage(im_zug))
    ablage = im_zug.vorgang.akte["teile"]["ablage"]["wert"]
    assert ablage["inhalte"][0]["stand"] == "geloescht"
    assert arbeitsstand.VERWEIS in im_zug.state["entities"]


def test_die_werkzeuge_nur_im_ablauf_sind_genau_dieses_eine():
    """Die Sätze und Knöpfe dieses Reviews hängen am Löschen eigener Inhalte."""
    assert write_confirm.NUR_IM_ABLAUF == frozenset({W})
