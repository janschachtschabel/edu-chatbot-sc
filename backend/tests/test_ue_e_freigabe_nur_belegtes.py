"""Review UE-E, letzte Gegenprüfung: die Freigabe schreibender Aufträge sagt nur, was belegt ist.

„Nichts überschrieben“ heißt es nur, wenn für diesen Lauf und Schritt nie ein Start hinausging —
auch nach mehreren neuen Vorschauen. Was der Chat nicht weiß, sagt er neutral.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from boerdi.i18n import bot_text
from boerdi.services import arbeitsstand
from boerdi.services.ablauf import (
    auftrag_freigabe,
    auftrag_freigabe_zug,
    auftrag_vermerk,
    auftrag_zug,
    freigabe_zug,
    treiber,
    zug_basis,
)
from boerdi.services.mcp import auth
from tests.helfer_anmeldung import als_person
from tests.test_ablauf_auftrag import _pruefe, _starte, freigeschaltet, im_zug  # noqa: F401
from tests.test_ablauf_zug import _S, _req
from tests.test_paket_k_mcp_starter import GESTARTET, JOB, _abgelehnt, _ok
from tests.test_paket_k_zug import ueber_mcp  # noqa: F401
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
from tests.test_ue_e_freigabe_zweiter_klick import (  # noqa: F401
    AB,
    LAEUFT,
    NICHT_BEENDET,
    VOR,
    S,
    _aktion,
    _chips,
    _freigegeben,
    _satz,
    lage,
)

A = "action.ablauf."
BEENDET = _ok({"status": "cancelled"})
SCHON_FERTIG = _ok({"status": "already_finished"})
SPRACHEN = pytest.mark.parametrize("lang", ["de", "en"])
AKTIONEN = pytest.mark.parametrize("aktion", [FREI, AB])


def _knopf(state, fn, aktion, lang="de"):
    anfrage = _req(action=aktion, action_params={"ablauf": "lesen"})
    anfrage.environment.locale = lang
    return asyncio.run(fn(_S(), anfrage, state))


def _erneut(state, lang="de"):
    return _knopf(state, freigabe_zug.erneut, freigabe_zug.AKTION_ERNEUT, lang)


def _ablauf_abbrechen(state, lang="de"):
    return _knopf(state, freigabe_zug.abbrechen, freigabe_zug.AKTION_ABBRECHEN, lang)


def _nicht_festgehalten(lage, monkeypatch, abbruch, start=GESTARTET):  # noqa: F811
    """„Freigeben“, der Start geht hinaus, das Festhalten scheitert."""
    _antworten(lage, VOR, start)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [abbruch]
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    async def wirft(*_a, **_k):
        raise RuntimeError("x")
    with monkeypatch.context() as m:
        m.setattr(zug_basis, "festhalten", wirft)
        antwort = _aktion(state, FREI, daten)
    return state, daten, antwort


# ── 1: „kann geschrieben haben“ gehört zu Lauf und Schritt ────────────────────────────────────

@SPRACHEN
@pytest.mark.parametrize("abbruch", [BEENDET, NICHT_BEENDET], ids=["beendet", "unklar"])
@pytest.mark.parametrize("vorlagen", [1, 3])
def test_abbrechen_in_der_neuen_box_verschweigt_den_frueheren_start_nicht(
        lage, monkeypatch, lang, abbruch, vorlagen):  # noqa: F811
    state, alt, _a = _nicht_festgehalten(lage, monkeypatch, abbruch)
    for _i in range(vorlagen):
        _antworten(lage, VOR)
        neu = _box(_erneut(state, lang))
        assert neu["freigabe"]["id"] != alt["freigabe"]["id"]
        for i in range(8):                  # andere Entscheidungen verdrängen den Vermerk nicht
            auftrag_vermerk.merken(state["entities"], f"x{_i}{i}", auftrag_vermerk.VERWORFEN)
    antwort = _aktion(state, AB, neu, lang=lang)
    assert antwort.content.startswith(bot_text(lang, A + "auftragVerworfenFrueher"))
    assert bot_text(lang, A + "auftragVerworfen") not in antwort.content
    assert _lauf(state)["status"] == "fertig"                   # der Ersatzweg, wie sonst
    assert len(_bestaetigungen(lage)) == 1


@SPRACHEN
@pytest.mark.parametrize("abbruch", [BEENDET, NICHT_BEENDET], ids=["beendet", "unklar"])
def test_ablauf_abbrechen_in_der_neuen_box_ebenso(lage, monkeypatch, lang, abbruch):  # noqa: F811
    state, _alt, _a = _nicht_festgehalten(lage, monkeypatch, abbruch)
    _antworten(lage, VOR)
    _erneut(state)
    ende = _ablauf_abbrechen(state, lang)
    assert ende.content == bot_text(lang, A + "freigabeAbgebrochenAuftrag")


def test_auch_ueber_eine_abgelaufene_vorschau_hinweg(lage, monkeypatch):  # noqa: F811
    state, _alt, _a = _nicht_festgehalten(lage, monkeypatch, NICHT_BEENDET)
    _antworten(lage, VOR)
    zweite = _box(_erneut(state))
    state["entities"][auftrag_freigabe.KEY]["laeuft_ab"] = 0
    _antworten(lage, VOR)
    antwort = _aktion(state, FREI, zweite)
    assert bot_text("de", A + "auftragErneutWarnung") in antwort.content
    assert _aktion(state, AB, _box(antwort)).content.startswith(
        bot_text("de", A + "auftragVerworfenFrueher"))


def test_ebenso_nach_einem_festgehaltenen_start_desselben_schritts(lage):  # noqa: F811
    """Der Auftrag lief und scheiterte, der Ablauf führt zum Schritt zurück."""
    state, _daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_flow_status"] = [_ok({"status": "failed"})]
    _pruefe(state)
    [v] = lage.speicher.v.values()
    v.akte["lauf"].update(status=treiber.WARTET_FREIGABE, schritt="lesen", freigabe_id=None)
    state["entities"].pop(auftrag_vermerk.KEY)                  # verdrängt: der Lauf weiß es selbst
    _antworten(lage, VOR)
    neu = _box(_erneut(state))
    assert _aktion(state, AB, neu).content.startswith(bot_text("de", A + "auftragVerworfenFrueher"))


@SPRACHEN
def test_jede_neue_box_warnt_gleich_ueber_welchen_weg(lage, monkeypatch, lang):  # noqa: F811
    """Nachprüfung: die Box nach einer Rückfrage („Ja, noch einmal“) kommt nicht über „Vorschau
    erneut zeigen“ — die Warnung hängt deshalb an der Antwort mit der Box, nicht am Weg."""
    state, _alt, _a = _nicht_festgehalten(lage, monkeypatch, NICHT_BEENDET)
    [v] = lage.speicher.v.values()
    vorlage = {"erst": {}, "token": "t", "laeuft_ab": 9e9, "probleme": [], "schritt": "lesen",
               "id": "neu", "flow": "f/x", "eintraege": [("n", "")]}
    aus = treiber.Ausgabe(lauf={**v.akte["lauf"], "freigabe_id": "neu"}, texte=["Weiter."],
                          auftrag_freigabe=vorlage)
    anfrage = _req(action="irgendein_weg")
    anfrage.environment.locale = lang
    ablauf = SimpleNamespace(id="lesen", schritte=[])
    antwort = asyncio.run(zug_basis.antwort(_S(), anfrage, state, aus, ablauf))
    assert antwort.content.count(bot_text(lang, A + "auftragErneutWarnung")) == 1


@SPRACHEN
def test_ohne_start_bleibt_es_bei_nichts_ueberschrieben(lage, lang):  # noqa: F811
    _antworten(lage, VOR)
    state: dict = {"entities": {}}
    _starte(state, freigeben=False)
    _antworten(lage, VOR)
    neu = _box(_erneut(state))
    assert _aktion(state, AB, neu, lang=lang).content.startswith(
        bot_text(lang, A + "auftragVerworfen"))


def test_ein_anderer_lauf_erbt_den_start_nicht(lage, monkeypatch):  # noqa: F811
    state, _alt, _a = _nicht_festgehalten(lage, monkeypatch, NICHT_BEENDET)
    [v] = lage.speicher.v.values()
    v.akte["lauf"]["start"] = "ein-neuer-lauf"
    _antworten(lage, VOR)
    antwort = _erneut(state)
    assert bot_text("de", A + "auftragErneutWarnung") not in antwort.content
    assert _aktion(state, AB, _box(antwort)).content.startswith(
        bot_text("de", A + "auftragVerworfen"))


# ── 2: „fertig“ nur, wenn es belegt ist ───────────────────────────────────────────────────────

@AKTIONEN
@pytest.mark.parametrize("start", ["offen", "unbekannt"])
def test_nachgesehen_aber_unbekannt_ist_nicht_fertig(lage, aktion, start):  # noqa: F811
    """„Stand prüfen“ geht nach einem offenen Start oder unbekannten Job weiter und bucht
    ``fertig`` — belegt ist das nicht."""
    if start == "offen":
        state, daten = _freigegeben(lage, _abgelehnt("rate_limited", outcome_open=True))
    else:
        state, daten = _freigegeben(lage)
        lage.mcp["antworten"]["wlo_flow_status"] = [_abgelehnt("unknown_job")]
    _pruefe(state)
    assert lage.ablage.auftraege[0].status == "fertig"
    assert _aktion(state, aktion, daten).content == _satz("unklar", aktion)


def _stapel(lage, monkeypatch, *staende):  # noqa: F811
    _katalog(monkeypatch, aufteilen={"argument": "node_ids", "hoechstens": 2})
    _antworten(lage, _vorschau(["n-1 „A“", "n-2 „B“"]), _vorschau(["n-3 „C“"], token="ct_2"),
               GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    _aktion(state, FREI, daten)
    _antworten(lage, _vorschau(["n-3 „C“"], token="ct_3"),
               _ok({"status": "started", "jobId": "job-2", "flow": "wlo/volltext"}))
    for stand in staende:
        lage.mcp["antworten"]["wlo_flow_status"] = [_ok({"status": stand})]
        _pruefe(state)
    return state, daten


@AKTIONEN
@pytest.mark.parametrize("staende", [("failed", "succeeded"), ("succeeded", "failed"),
                                     ("succeeded", "succeeded")])
def test_ein_stapel_sagt_nach_dem_letzten_teil_nichts_ueber_alle(
        lage, monkeypatch, aktion, staende):  # noqa: F811
    state, daten = _stapel(lage, monkeypatch, *staende)
    assert _aktion(state, aktion, daten).content == _satz("vorbei", aktion)


# ── 3: die Abfrage scheitert ──────────────────────────────────────────────────────────────────

@AKTIONEN
@SPRACHEN
@pytest.mark.parametrize("roh", [
    _abgelehnt("upstream_error"), _abgelehnt("login_required"), _ok({"status": "sonstwas"}),
    {"error": {"kind": "timeout", "message": "x"}},
], ids=["upstream", "login", "Statuswort", "Frist"])
def test_abfrage_gescheitert_heisst_nicht_laeuft(lage, aktion, lang, roh):  # noqa: F811
    state, daten = _freigegeben(lage)
    lage.mcp["antworten"]["wlo_flow_status"] = [roh]
    assert _aktion(state, aktion, daten, lang=lang).content == _satz("gestartet", aktion, lang=lang)


def test_nicht_abrufbar_heisst_nicht_laeuft(lage, monkeypatch):  # noqa: F811
    state, daten = _freigegeben(lage)
    monkeypatch.setattr(auftrag_zug, "abrufbar", lambda _j: False)
    assert _aktion(state, FREI, daten).content == _satz("gestartet", FREI)


# ── 4 und 7: ohne Anmeldung ───────────────────────────────────────────────────────────────────

@pytest.fixture
def anmeldung(monkeypatch):
    yield als_person
    als_person(None)


def test_noch_offen_auch_nach_dem_abmelden(anmeldung):
    """Echter Wechsel: angelegt mit Anmeldung, geklickt ohne, dann als jemand anderes."""
    entities: dict = {}
    anmeldung("wlo2.block-a")
    auftrag_freigabe.merken(entities, {
        "flow": "f/x", "erst": {}, "token": "t", "laeuft_ab": 9e9, "eintraege": [],
        "probleme": [], "schritt": "lesen", "id": "f1"}, "lesen", "de")

    def offen(kennung="f1", ablauf="lesen", aktion=FREI):
        return auftrag_freigabe_zug.noch_offen(
            _req(action=aktion, action_params={"ablauf": ablauf, "id": kennung}), entities)

    assert offen()
    anmeldung(None)
    assert not auth.has_personal_auth()
    assert offen() and offen(aktion=AB)
    assert not offen("f2") and not offen(ablauf="anderer") and not offen(kennung=None)
    anmeldung("wlo2.block-b")
    assert auth.has_personal_auth() and not offen()             # einer anderen Person nichts sagen
    anmeldung("wlo2.block-a")
    assert offen()


@AKTIONEN
@SPRACHEN
def test_ohne_anmeldung_bleiben_freigabe_und_verweis(lage, monkeypatch, aktion, lang):  # noqa: F811
    _antworten(lage, VOR, GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    with monkeypatch.context() as m:
        for modul in (auth, arbeitsstand):
            m.setattr(modul, "has_personal_auth", lambda: False)
        antwort = _aktion(state, aktion, daten, lang=lang)
    assert antwort.content == bot_text(lang, A + "freigabeOhneAnmeldung")
    assert _lauf(state)["status"] == treiber.WARTET_FREIGABE
    _aktion(state, FREI, daten)                                  # wieder angemeldet: die Box geht
    assert _lauf(state)["status"] == treiber.WARTET_AUFTRAG


def test_vorschau_erneut_ohne_anmeldung_loescht_den_verweis_nicht(lage, monkeypatch):  # noqa: F811
    _antworten(lage, VOR)
    state: dict = {"entities": {}}
    _starte(state, freigeben=False)
    with monkeypatch.context() as m:
        for modul in (auth, arbeitsstand):
            m.setattr(modul, "has_personal_auth", lambda: False)
        _erneut(state)
        _ablauf_abbrechen(state)
    assert _lauf(state)["status"] == treiber.WARTET_FREIGABE


# ── 5: das Festschreiben wirft, ging aber durch ───────────────────────────────────────────────

class _WirftDanach(_S):
    """``commit`` wirft beim n-ten Mal (und immer danach mit ``bleibt``) — die Attrappen haben da
    schon geschrieben, wie eine Datenbank, deren Antwort verloren ging."""

    def __init__(self, bleibt: bool):
        self.bleibt, self.n = bleibt, 0

    async def commit(self):
        self.n += 1
        if self.n == 1 or self.bleibt:
            raise RuntimeError("connection lost")


@pytest.mark.parametrize(("abbruch", "bleibt", "stand"), [
    (BEENDET, False, "beendet"), (NICHT_BEENDET, False, "unklar"), (BEENDET, True, "unklar")])
def test_doch_gespeichert_startet_keinen_zweiten_teil(
        lage, monkeypatch, abbruch, bleibt, stand):  # noqa: F811
    _katalog(monkeypatch, aufteilen={"argument": "node_ids", "hoechstens": 2})
    _antworten(lage, _vorschau(["n-1 „A“", "n-2 „B“"]), _vorschau(["n-3 „C“"], token="ct_2"),
               GESTARTET)
    lage.mcp["antworten"]["wlo_cancel_flow"] = [abbruch]
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))
    antwort = _aktion(state, FREI, daten, session=_WirftDanach(bleibt))
    assert antwort.content == bot_text("de", A + f"auftragNichtGespeichert.{stand}",
                                       was="der Auftrag")
    if bleibt:
        return
    [v] = lage.speicher.v.values()
    assert v.akte["lauf"]["status"] == "abgebrochen"
    assert lage.ablage.auftraege[0].status == "abgebrochen"
    n = len(lage.mcp["gerufen"])
    _pruefe(state)
    assert len(lage.mcp["gerufen"]) == n                        # kein Teil 2


# ── 6 und 8: neutrale Sätze ───────────────────────────────────────────────────────────────────

@SPRACHEN
def test_unbekannt_raet_nicht(lang):
    satz = bot_text(lang, S + "unbekannt").lower()
    for geraten in ("abgebrochen", "neu vorgelegt", "cancelled", "shown again"):
        assert geraten not in satz


@SPRACHEN
@pytest.mark.parametrize("stand", ["beendet", "unklar"])
def test_nicht_gespeichert_behauptet_weder_start_noch_abbruch(lang, stand):
    satz = bot_text(lang, A + f"auftragNichtGespeichert.{stand}", was="X").lower()
    for geraten in ("start hat geklappt", "abgebrochen", "it started", "cancelled"):
        assert geraten not in satz


def test_offener_start_nicht_gespeichert_ist_unklar(lage, monkeypatch):  # noqa: F811
    _s, _d, antwort = _nicht_festgehalten(lage, monkeypatch, BEENDET,
                                          _abgelehnt("rate_limited", outcome_open=True))
    assert antwort.content == bot_text("de", A + "auftragNichtGespeichert.unklar",
                                       was="der Auftrag")


def test_schon_fertig_ist_nicht_abgebrochen(lage, monkeypatch):  # noqa: F811
    state, daten, antwort = _nicht_festgehalten(lage, monkeypatch, SCHON_FERTIG)
    assert ("wlo_cancel_flow", {"jobId": JOB}) in lage.mcp["gerufen"]
    assert "abgebrochen" not in antwort.content
    assert "abgebrochen" not in _aktion(state, FREI, daten).content


# ── Jeder Satz in beiden Sprachen; nur belegte Sätze sagen „nichts“ ───────────────────────────

SAETZE = [*(S + k for k in (
    "laeuft", "gestartet", "fertig", "fehler", "abgebrochen", "beendet", "unklar", "vorbei",
    "nichtGestartet", "verworfen", "verworfenFreigeben", "neu", "unbekannt")),
    *(A + k for k in (
        "auftragNichtGespeichert.beendet", "auftragNichtGespeichert.unklar", "auftragStartUnklar",
        "auftragErneutWarnung", "freigabeAbgebrochen", "freigabeAbgebrochenAuftrag",
        "auftragVerworfen", "auftragVerworfenFrueher", "freigabeOhneAnmeldung",
        "freigabeNurKnopf"))]


@pytest.mark.parametrize("schluessel", SAETZE)
def test_jeder_satz_steht_in_beiden_sprachen(schluessel):
    de, en = (bot_text(sprache, schluessel, was="X") for sprache in ("de", "en"))
    assert de and en and de != en and "{" not in de + en


@SPRACHEN
@pytest.mark.parametrize("schluessel", [
    S + "gestartet", S + "beendet", S + "unklar", S + "vorbei", S + "unbekannt",
    A + "freigabeNurKnopf", A + "auftragVerworfenFrueher", A + "auftragFreigabeKeins"])
def test_saetze_ohne_beleg_sagen_nicht_nichts_ueberschrieben(lang, schluessel):
    satz = bot_text(lang, schluessel, was="X", n=1).lower()
    for behauptet in ("nichts überschrieben", "wurde nichts geändert", "gestartet wurde nichts",
                      "nothing was started", "nothing will be overwritten"):
        assert behauptet not in satz
