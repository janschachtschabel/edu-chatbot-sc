"""Review UE-E, Gegenprüfung: der zweite Klick auf eine Freigabe-Box und ein Fehler nach dem Start.

Nach einem unklaren Netzfehler öffnet das Widget die Box wieder. War die Entscheidung doch da, sagt
die Antwort, was daraus wurde — je Knopf und je Stand des Auftrags; der Klick startet und stoppt
nichts. Scheitert das Festhalten nach dem Start, endet der Auftrag wieder, und der Satz sagt es.
"""

from __future__ import annotations

import asyncio
import json
import logging

import pytest

from boerdi.i18n import bot_text
from boerdi.services import vorgaenge
from boerdi.services.ablauf import (
    auftrag_freigabe,
    auftrag_freigabe_zug,
    auftrag_vermerk,
    auftrag_zug,
    freigabe_zug,
    treiber,
    zug_basis,
)
from boerdi.services.auftraege import client, mcp_starter
from tests.test_ablauf_auftrag import _pruefe, _starte, freigeschaltet, im_zug  # noqa: F401
from tests.test_ablauf_zug import _S, _req
from tests.test_paket_k_mcp_starter import GESTARTET, JOB, TOKEN, _abgelehnt, _ok
from tests.test_paket_k_zug import KENNUNG, ueber_mcp  # noqa: F401
from tests.test_paket_n4_freigabe import (  # noqa: F401
    FREI,
    _antworten,
    _bestaetigungen,
    _box,
    _katalog,
    _lauf,
    n4,
)
from tests.test_paket_n4_vorschau import _vorschau

AB = auftrag_freigabe_zug.AKTION_VERWERFEN
S = "action.ablauf.auftragEntschieden."
VOR = _vorschau(["n-1 „A“", "n-2 „B“", "n-3 „C“"])
LAEUFT = _ok({"status": "running"})


@pytest.fixture
def lage(n4, monkeypatch):  # noqa: F811
    async def nichts(*_a, **_kw):
        return None
    monkeypatch.setattr(freigabe_zug, "update_session", nichts)
    monkeypatch.setattr(freigabe_zug, "save_message", nichts)
    monkeypatch.setattr(freigabe_zug, "schreiben_erlaubt", lambda: True)
    n4.mcp["antworten"]["wlo_flow_status"] = []
    n4.mcp["antworten"]["wlo_cancel_flow"] = []
    return n4


def _aktion(state, aktion, daten, *, lang="de", session=None):
    anfrage = _req(action=aktion, action_params={"ablauf": "lesen", "id": daten["freigabe"]["id"]})
    anfrage.environment.locale = lang
    fn = auftrag_freigabe_zug.freigeben if aktion == FREI else auftrag_freigabe_zug.verwerfen
    return asyncio.run(fn(session or _S(), anfrage, state))


def _satz(stand: str, aktion: str, *, chip: bool = False, lang: str = "de") -> str:
    was = bot_text(lang, S + "wasAuftrag")               # der Flow der Tests ist nicht Metadaten
    text = bot_text(lang, S + stand, was=was)
    if aktion == AB:
        text = bot_text(lang, S + "nichtAbgebrochen", satz=text)
        if chip:
            text += " " + bot_text(lang, S + "stoppen", knopf=bot_text(
                lang, "action.ablauf.auftragAbbrechenKnopf"))
    return text


def _freigegeben(lage, *mehr) -> tuple[dict, dict]:
    _antworten(lage, VOR, *(mehr or (GESTARTET,)))
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    _aktion(state, FREI, daten)
    return state, daten


def _chips(antwort) -> list[str]:
    return [c.split("|")[2] for c in antwort.quick_replies]


def _nichts_ausgeloest(lage, vorher: int) -> None:
    """Kein weiterer Start, kein Abbruch beim MCP."""
    assert [n for n, _a in lage.mcp["gerufen"][vorher:] if n != "wlo_flow_status"] == []


# ── Zustand × Knopf ───────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("aktion", [FREI, AB])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_laeuft(lage, aktion, lang):
    state, daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_flow_status"] = [LAEUFT]
    n = len(lage.mcp["gerufen"])
    antwort = _aktion(state, aktion, daten, lang=lang)
    assert antwort.content == _satz("laeuft", aktion, chip=True, lang=lang)
    assert auftrag_zug.AKTION_ABBRECHEN in _chips(antwort)     # der genannte Weg steht darunter
    _nichts_ausgeloest(lage, n)
    assert _lauf(state)["status"] == treiber.WARTET_AUFTRAG
    assert lage.ablage.auftraege[0].status == "laeuft"


def test_der_metadaten_flow_heisst_erschliessung():
    assert auftrag_vermerk.was("edusharing.chatbot/node-metadata-write", "de") == "die Erschließung"
    assert bot_text("de", S + "laeuft", was="die Erschließung") == (
        "Deine Freigabe war schon da, die Erschließung läuft.")


@pytest.mark.parametrize("aktion", [FREI, AB])
@pytest.mark.parametrize(("roh", "stand"), [
    (_ok({"status": "succeeded", "outputs": {}}), "fertig"),
    (_ok({"status": "failed", "error": {"code": "FLOW_FAILED"}}), "fehler"),
    (_abgelehnt("unknown_job"), "unklar"),
])
def test_beim_mcp_schon_zu_ende_aber_noch_nicht_abgeholt(lage, aktion, roh, stand):
    state, daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_flow_status"] = [roh]
    antwort = _aktion(state, aktion, daten)
    assert antwort.content == _satz(stand, aktion)
    assert auftrag_zug.AKTION in _chips(antwort)               # „Stand prüfen“ holt es ab


@pytest.mark.parametrize("aktion", [FREI, AB])
@pytest.mark.parametrize("stand", ["fertig", "fehler"])
def test_schon_abgeholt(lage, aktion, stand):
    state, daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_flow_status"] = [
        _ok({"status": "succeeded", "outputs": {}} if stand == "fertig" else {"status": "failed"})]
    _pruefe(state)
    assert lage.ablage.auftraege[0].status == stand
    n = len(lage.mcp["gerufen"])
    assert _aktion(state, aktion, daten).content == _satz(stand, aktion)
    assert len(lage.mcp["gerufen"]) == n


@pytest.mark.parametrize("aktion", [FREI, AB])
def test_danach_abgebrochen(lage, aktion):
    state, daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [_ok({"status": "cancelled"})]
    asyncio.run(auftrag_zug.abbrechen(_S(), _req(
        action=auftrag_zug.AKTION_ABBRECHEN,
        action_params={"ablauf": "lesen", "bestaetigt": True,
                       "kuerzel": client.kuerzel(KENNUNG)}), state))
    assert _aktion(state, aktion, daten).content == _satz("abgebrochen", aktion)


@pytest.mark.parametrize("aktion", [FREI, AB])
def test_start_ohne_klare_antwort(lage, aktion):
    """Der MCP meldete einen offenen Ausgang: wartet, aber „läuft“ wäre geraten."""
    state, daten = _freigegeben(lage, _abgelehnt("rate_limited", outcome_open=True))
    assert mcp_starter.ist_offen(lage.ablage.auftraege[0].job_id)
    assert _aktion(state, aktion, daten).content == _satz("unklar", aktion)


@pytest.mark.parametrize("aktion", [FREI, AB])
def test_freigegeben_aber_nicht_gestartet(lage, aktion):
    state, daten = _freigegeben(lage, _abgelehnt("not_allowed", outcome_open=False))
    assert lage.ablage.auftraege == []
    # hier stimmt „nichts überschrieben“, für beide Knöpfe gleich
    assert _aktion(state, aktion, daten).content == _satz("nichtGestartet", FREI)


@pytest.mark.parametrize(("aktion", "schluessel"), [(FREI, "verworfenFreigeben"),
                                                    (AB, "verworfen")])
def test_zuvor_abgelehnt(lage, aktion, schluessel):
    _antworten(lage, VOR)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    _aktion(state, AB, daten)
    assert _aktion(state, aktion, daten).content == bot_text("de", S + schluessel)
    assert _bestaetigungen(lage) == []


@pytest.mark.parametrize("aktion", [FREI, AB])
@pytest.mark.parametrize("neue_laeuft", [False, True])
def test_neu_vorgelegt(lage, aktion, neue_laeuft):
    """Die alte Box nach einer neuen Vorschau — auch, wenn die neue inzwischen freigegeben ist."""
    _antworten(lage, VOR)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    state["entities"][auftrag_freigabe.KEY]["laeuft_ab"] = 0
    _antworten(lage, _vorschau(["n-1 „A“", "n-2 „B“", "n-3 „C“"], token="ct_neu"))
    neu = _box(_aktion(state, FREI, daten))
    if neue_laeuft:
        _antworten(lage, GESTARTET)
        _aktion(state, FREI, neu)
    n = len(lage.mcp["gerufen"])
    antwort = _aktion(state, aktion, daten)
    assert antwort.content == bot_text("de", S + "neu")
    _nichts_ausgeloest(lage, n)
    assert (auftrag_freigabe.KEY in state["entities"]) is not neue_laeuft


def test_eine_unbekannte_kennung_behauptet_nichts_ueber_den_auftrag(lage):
    state, _daten = _freigegeben(lage)
    for aktion in (FREI, AB):
        antwort = _aktion(state, aktion, {"freigabe": {"id": "ganz-alt"}})
        assert antwort.content == bot_text("de", S + "unbekannt")
        assert "geändert wurde nichts" not in antwort.content


def test_im_gesperrten_lauf_kommt_der_satz_auch(lage):
    from boerdi.graph.nodes import preflight_ablauf
    for aktion in (FREI, AB):
        assert not preflight_ablauf.abgewiesen(aktion, "lesen")


def test_ein_stapel_laeuft_auch_mit_dem_zweiten_teil(lage, monkeypatch):
    _katalog(monkeypatch, aufteilen={"argument": "node_ids", "hoechstens": 2})
    _antworten(lage, _vorschau(["n-1 „A“", "n-2 „B“"]), _vorschau(["n-3 „C“"], token="ct_2"),
               GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    _aktion(state, FREI, daten)
    _antworten(lage, _vorschau(["n-3 „C“"], token="ct_3"),
               _ok({"status": "started", "jobId": "job-2", "flow": "wlo/volltext"}))
    lage.mcp["antworten"]["wlo_flow_status"] = [_ok({"status": "succeeded", "outputs": {}}),
                                                _ok({"status": "running"})]
    _pruefe(state)
    assert _aktion(state, AB, daten).content == _satz("laeuft", AB, chip=True)


def test_der_vermerk_traegt_weder_schluessel_noch_job_und_ist_gedeckelt(lage):
    state, daten = _freigegeben(lage)
    vermerk = json.dumps(state["entities"][auftrag_vermerk.KEY])
    assert TOKEN not in vermerk and JOB not in vermerk
    for i in range(20):
        auftrag_vermerk.merken(state["entities"], f"x{i}", auftrag_vermerk.VERWORFEN)
    assert len(state["entities"][auftrag_vermerk.KEY]) == 5
    assert auftrag_vermerk.eintrag(state["entities"], daten["freigabe"]["id"]) is None


def test_der_vermerk_gilt_nur_fuer_dieselbe_person(lage, monkeypatch):
    state, daten = _freigegeben(lage)
    monkeypatch.setattr(auftrag_vermerk, "aufrufer_kennung", lambda: "jemand-anderes")
    assert _aktion(state, FREI, daten).content == bot_text("de", S + "unbekannt")


# ── Ein Fehler nach dem Start ─────────────────────────────────────────────────────────────────

class _Kaputt(_S):
    """Eine Datenbank-Sitzung, die nach dem Start nichts mehr kann."""

    async def commit(self):
        raise RuntimeError(f"connection lost {TOKEN} {JOB}")

    async def rollback(self):
        raise RuntimeError("connection lost")


def _start_ohne_datenbank(lage, monkeypatch, abbruch, *, fehler=None):
    _antworten(lage, VOR, GESTARTET)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [abbruch]
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    if fehler is None:
        async def weg(*_a, **_k):
            raise RuntimeError("connection lost")
        echt = zug_basis.save_message
        monkeypatch.setattr(zug_basis, "save_message", weg)
        try:
            return state, daten, _aktion(state, FREI, daten, session=_Kaputt())
        finally:
            monkeypatch.setattr(zug_basis, "save_message", echt)

    async def wirft(*_a, **_k):
        raise fehler
    echt = zug_basis.festhalten
    monkeypatch.setattr(zug_basis, "festhalten", wirft)
    try:
        return state, daten, _aktion(state, FREI, daten)
    finally:
        monkeypatch.setattr(zug_basis, "festhalten", echt)


NICHT_BEENDET = _abgelehnt("upstream_error", outcome_open=True)


@pytest.mark.parametrize("fehler", [None, RuntimeError("x"), vorgaenge.VorgangKonflikt("v-1")],
                         ids=["Datenbank weg", "Fehler beim Festhalten", "Konflikt"])
@pytest.mark.parametrize(("abbruch", "stand"), [(_ok({"status": "cancelled"}), "beendet"),
                                                (NICHT_BEENDET, "unklar")])
def test_fehler_nach_dem_start_beendet_den_auftrag(lage, monkeypatch, caplog, fehler, abbruch,
                                                   stand):
    with caplog.at_level(logging.DEBUG):
        state, daten, antwort = _start_ohne_datenbank(lage, monkeypatch, abbruch, fehler=fehler)
    assert ("wlo_cancel_flow", {"jobId": JOB}) in lage.mcp["gerufen"]
    if fehler is None:
        stand = "unklar"                    # nicht nachlesbar, ob der Lauf doch gespeichert ist
    assert antwort.content == bot_text("de", f"action.ablauf.auftragNichtGespeichert.{stand}",
                                       was="der Auftrag")
    assert TOKEN not in caplog.text and JOB not in caplog.text
    if fehler is None:
        return                              # die Attrappe hält ohne ``commit`` schon fest
    # der Lauf wartet noch: kein „nichts überschrieben“, nirgends
    assert _lauf(state)["status"] == treiber.WARTET_FREIGABE
    for aktion in (AB, FREI):
        zweites = _aktion(state, aktion, daten)
        assert zweites.content == _satz(stand, aktion)
        assert _chips(zweites) == [freigabe_zug.AKTION_ERNEUT]
    ende = asyncio.run(freigabe_zug.abbrechen(_S(), _req(
        action=freigabe_zug.AKTION_ABBRECHEN, action_params={"ablauf": "lesen"}), state))
    assert ende.content == bot_text("de", "action.ablauf.freigabeAbgebrochenAuftrag")


@pytest.mark.parametrize(("abbruch", "warnt"), [(_ok({"status": "cancelled"}), False),
                                                (NICHT_BEENDET, True)])
def test_eine_neue_vorschau_warnt_nur_bei_unklarem_ausgang(lage, monkeypatch, abbruch, warnt):
    state, _daten, _a = _start_ohne_datenbank(lage, monkeypatch, abbruch, fehler=RuntimeError("x"))
    _antworten(lage, VOR)
    antwort = asyncio.run(freigabe_zug.erneut(_S(), _req(
        action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "lesen"}), state))
    assert _box(antwort)
    warnung = bot_text("de", "action.ablauf.auftragErneutWarnung")
    assert antwort.content.startswith(warnung) is warnt


def test_wird_der_zug_abgebrochen_endet_der_auftrag_trotzdem(lage, monkeypatch):
    with pytest.raises(asyncio.CancelledError):
        _start_ohne_datenbank(lage, monkeypatch, _ok({"status": "cancelled"}),
                              fehler=asyncio.CancelledError())
    assert ("wlo_cancel_flow", {"jobId": JOB}) in lage.mcp["gerufen"]


def test_nach_dem_abgebrochenen_zug_weiss_der_naechste_klick_davon(lage, monkeypatch):
    _antworten(lage, VOR, GESTARTET)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [_ok({"status": "cancelled"})]
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    async def wirft(*_a, **_k):
        raise asyncio.CancelledError
    with monkeypatch.context() as m:
        m.setattr(zug_basis, "festhalten", wirft)
        with pytest.raises(asyncio.CancelledError):
            _aktion(state, FREI, daten)
    assert _aktion(state, AB, daten).content == _satz("unklar", AB)


def test_ein_fehler_beim_fortsetzen_des_laufs_beendet_den_auftrag(lage, monkeypatch):
    _antworten(lage, VOR, GESTARTET)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [_ok({"status": "cancelled"})]
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    async def wirft(*_a, **_k):
        raise RuntimeError("Teil nicht lesbar")
    monkeypatch.setattr(treiber, "weiter_nach_freigabe", wirft)
    antwort = _aktion(state, FREI, daten)
    assert ("wlo_cancel_flow", {"jobId": JOB}) in lage.mcp["gerufen"]
    assert antwort.content == bot_text("de", "action.ablauf.auftragNichtGespeichert.beendet")
    assert lage.ablage.auftraege == []


def test_ein_fehler_im_start_selbst_ist_unklar(lage, monkeypatch):
    _antworten(lage, VOR)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    async def wirft(*_a, **_k):
        raise RuntimeError("x")
    monkeypatch.setattr(auftrag_zug._Starter, "bestaetigen", wirft)
    assert _aktion(state, FREI, daten).content == bot_text(
        "de", "action.ablauf.auftragStartUnklar", was="der Auftrag")
    assert _aktion(state, AB, daten).content == _satz("unklar", AB)


# ── Die Freigabe ist nach dem Zug noch offen (Fehlerblase mit 200) ────────────────────────────

def test_noch_offen_nur_fuer_diese_vorlage_und_aktion(lage):
    _antworten(lage, VOR, GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    e = state["entities"]
    params = {"ablauf": "lesen", "id": daten["freigabe"]["id"]}
    offen = auftrag_freigabe_zug.noch_offen
    assert offen(_req(action=FREI, action_params=params), e)
    assert offen(_req(action=AB, action_params=params), e)
    assert not offen(_req(action=FREI, action_params={**params, "id": "alt"}), e)
    assert not offen(_req(action=FREI, action_params={"ablauf": "lesen"}), e)
    assert not offen(_req(action_params=params), e)
    _aktion(state, FREI, daten)
    assert not offen(_req(action=FREI, action_params=params), e)
