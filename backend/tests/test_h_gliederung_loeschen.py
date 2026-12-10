"""Plan 2026-11-20, Paket H (sicherheitsrelevant, löscht im Repositorium): „Gliederungsdatei in WLO
behalten?“ — am Ende von „Themenbaum erstellen“.

Gelöscht wird über ``wlo_delete_own_content`` (MCP ab 1.6.0) nur, wenn ALLES gilt:

- der MCP führt das Werkzeug, die Person ist persönlich angemeldet;
- die Knoten sind reine Gliederungsdateien (Rolle genau ``struktur``, bestätigt), die DIESER Lauf
  über seinen eigenen, fertigen WLO-Upload neu abgelegt hat (derselbe Aufrufer, derselbe Block);
- die Person hat „Aus WLO löschen“ gewählt UND die Vorschau des MCP in der Freigabe-Box freigegeben.

Sonst — fail closed — geht kein Aufruf an den MCP: weder aus dem Ablauf noch aus einem freien Zug
der KI (das Werkzeug steht in keinem Angebot), noch mit fremden Kennungen.
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import pathlib
import time
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from boerdi.api.schemas import ChatRequest, Environment
from boerdi.domain import write_confirm
from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest
from boerdi.i18n.bot_text import bot_text
from boerdi.services import agent_tools, arbeitsstand, response_tool_selection, vorgaenge
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablage import vorgang_teil
from boerdi.services.ablauf import (
    ausloeser,
    freigabe_zug,
    pruefung,
    simulation,
    treiber,
    werkzeuge,
    zug_basis,
)
from boerdi.services.ablauf.freigabe_zug import _vorlegen as _ECHT_VORLEGEN
from boerdi.services.mcp import client, faehigkeiten, tool_args, transport
from boerdi.services.mcp.client import call_mcp_tool_antwort as _ECHT_MCP
from boerdi.services.mcp.tool_defs_curation import CURATION_ARG_MODELS, CURATION_TOOL_DEFINITIONS
from tests._chip import bestaetigungs_chip, chip_teile
from tests._mcp_katalog import serverliste
from tests.test_ablauf_zug import _S, _Speicher
from tests.test_mcp_client import (  # noqa: F401  (Fixture ``mcp_state``)
    _wire_tool_url,
    _wire_transport,
    mcp_state,
)

W = "wlo_delete_own_content"
PERSON = "p:streuwert-a"
BLOCK = "b0000001"
TOKEN = "Schluessel-0123456789abcd"
SITZUNG = "sitzung-0123456789"
_SEED = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml"


def _gl() -> Any:
    """Das neue Modul — einzeln geladen, damit jeder Test für sich rot wird."""
    return importlib.import_module("boerdi.services.ablauf.gliederung_loeschen")


def _el() -> Any:
    return importlib.import_module("boerdi.services.mcp.eigene_loeschung")


@pytest.fixture
def lage(monkeypatch):
    """Angemeldet als ``PERSON``, der MCP führt das Werkzeug."""
    stand = {"auth": True, "kennung": PERSON}
    monkeypatch.setattr(vorgang_teil, "aufrufer_kennung", lambda: stand["kennung"])
    try:
        monkeypatch.setattr(_gl(), "has_personal_auth", lambda: stand["auth"])
    except ModuleNotFoundError:
        pass
    assert faehigkeiten.uebernehmen(serverliste(
        {"name": "search_wlo_content", "input_schema": {"properties": {"query": {}}}},
        {"name": W, "input_schema": {"properties": {"nodeIds": {}}}}))
    yield stand
    faehigkeiten.vergessen()


def _ablage(rollen: tuple[str, ...] = ("struktur", "inhalt", "beides"), *, block: str = BLOCK,
            frueher: list[dict] | None = None) -> dict:
    """Ein Teil ``ablage`` wie nach ``/vorbereiten`` und ``/datei``: Eintrag ``i`` mit Rolle
    ``rollen[i]`` (vom Server bestätigt), abgelegt als ``n-i``."""
    plan = {"folderName": "Physik", "layout": "folder",
            "entries": [{"index": i, "title": f"T{i}", "ext": "pdf", "size": 5,
                         "fileName": f"t{i}.pdf",
                         "role": "content" if r == "inhalt" else "structure"}
                        for i, r in enumerate(rollen)]}
    teil = vorgang_teil.aus_plan(plan, "batch-token-0123456789", block, rollen=list(rollen))
    for i in range(len(rollen)):
        teil = vorgang_teil.mit_ergebnis(teil, i, {"status": "stored", "nodeId": f"n-{i}"})
    if frueher is not None:
        teil["frueher"] = frueher
    return teil


def _lauf(**mehr) -> dict:
    return {"ablauf": "baum", "status": "laeuft", _gl().BLOCK: BLOCK, **mehr}


# ── 1 Was löschbar ist ────────────────────────────────────────────────────────────────────────

def test_nur_die_reine_gliederungsdatei_dieses_uploads_ist_loeschbar(lage):
    """``beides`` (auch Inhalt) und ``inhalt`` (Material) nie."""
    assert _gl().loeschbar(_ablage(), _lauf()) == [{"node_id": "n-0", "name": "t0.pdf"}]


def _nicht_neu(a):
    a["inhalte"][0]["neu"] = False


def _nicht_abgelegt(a):
    a["inhalte"][0]["stand"] = "unverified"


def _unbestaetigt(a):
    a["inhalte"][0]["rolle_bestaetigt"] = False


def _frueher(a):
    a["frueher"] = [{"titel": "T0", "node_id": "n-0", "rolle": "struktur"}]


def _doppelt(a):
    a["inhalte"][1]["node_id"] = "n-0"       # derselbe Knoten steht auch als Material da


@pytest.mark.parametrize("aendern", [_nicht_neu, _nicht_abgelegt, _unbestaetigt, _frueher,
                                     _doppelt, lambda a: a.update(aufrufer="jemand-anders"),
                                     lambda a: a.update(block_id="b9999999"),
                                     lambda a: a.update(format="etwas.anderes@1")])
def test_was_nicht_nachweislich_von_diesem_upload_stammt_ist_nicht_loeschbar(lage, aendern):
    ablage = _ablage()
    aendern(ablage)
    assert _gl().loeschbar(ablage, _lauf()) == []


def test_ohne_anmeldung_ohne_werkzeug_ohne_block_und_fremder_aufrufer(lage):
    gl = _gl()
    assert gl.loeschbar(_ablage(), {"ablauf": "baum"}) == []          # Lauf ohne eigenen Upload
    assert gl.loeschbar(_ablage(), _lauf(**{gl.BLOCK: ""})) == []
    assert gl.loeschbar(None, _lauf()) == []
    lage["auth"] = False
    assert gl.loeschbar(_ablage(), _lauf()) == []                     # abgemeldet
    lage["auth"] = True
    ablage = _ablage()
    lage["kennung"] = "p:jemand-anders"                               # eine andere Person
    assert gl.loeschbar(ablage, _lauf()) == []
    lage["kennung"] = PERSON
    assert gl.loeschbar(ablage, _lauf()) != []
    faehigkeiten.vergessen()                                          # der MCP kennt es nicht
    assert gl.loeschbar(ablage, _lauf()) == []


def test_mehr_als_zehn_gliederungsdateien_werden_nicht_angeboten(lage):
    """Entscheid: das Werkzeug nimmt 1–10 Knoten; mehr bietet der Ablauf nicht an (kein Teilen)."""
    assert len(_gl().loeschbar(_ablage(("struktur",) * 10), _lauf())) == 10
    assert _gl().loeschbar(_ablage(("struktur",) * 11), _lauf()) == []


# ── 2 Der Lauf merkt seinen WLO-Upload (nicht verbraucht) ─────────────────────────────────────

_FREIGABE = {"de": "Das würde aus WLO gelöscht:", "en": "This would be deleted from WLO:"}


def _schritte(nodeids: Any = None) -> list[dict]:
    if nodeids is None:
        nodeids = {"$teil": "gliederung_wlo", "liste": "dateien", "feld": "node_id"}
    return [
        {"id": "laden", "typ": "modul", "modul": "ui_upload", "daten": {"zweck": "bereitstellen"}},
        {"id": "gliederung_wlo", "typ": "werkzeug", "werkzeug": "gliederung_in_wlo",
         "schreibt": "gliederung_wlo", "bei_fehler": "fertig"},
        {"id": "frage", "typ": "nachricht", "text": {"de": "Behalten oder löschen?"},
         "optionen": [
             {"id": "behalten", "label": {"de": "In WLO behalten"}, "ziel": "fertig"},
             {"id": "loeschen", "label": {"de": "Aus WLO löschen (nicht rückgängig)"},
              "ziel": "loeschen"}]},
        {"id": "loeschen", "typ": "werkzeug", "werkzeug": W, "freigabe": _FREIGABE,
         "argumente": {"nodeIds": nodeids},
         "schreibt": "gliederung_geloescht", "bei_fehler": "fertig"},
        {"id": "bericht", "typ": "werkzeug", "werkzeug": "gliederung_bericht",
         "argumente": {"ergebnis": {"$teil": "gliederung_geloescht"},
                       "dateien": {"$teil": "gliederung_wlo"}},
         "schreibt": "gliederung_bericht", "bei_fehler": "fertig"},
        {"id": "fertig", "typ": "ende", "text": {"de": "Fertig."}},
    ]


def _roh(nodeids: Any = None, **mehr) -> dict:
    return {"id": "baum", "titel": {"de": "Baum"}, "aktiv": True,
            "ausloeser": [{"art": "knopf"}], "schritte": _schritte(nodeids), **mehr}


def _ablauf(nodeids: Any = None) -> AblaufArea:
    return AblaufArea.model_validate(_roh(nodeids))


_WLO = {"aktion": "bereitgestellt", "ort": "wlo", "ablage": {"abgebrochen": 0}}
_CHAT = {"aktion": "bereitgestellt", "ort": "chat"}


class _Welt:
    """Teile im Speicher und eine Vorlege-Naht, die mitschreibt, ob die Erlaubnis offen war."""

    def __init__(self, ablage: dict | None, sprache: str = "de"):
        self.teile: dict[str, Any] = {"ablage": ablage} if ablage else {}
        self.vorgelegt: list[tuple[str, dict, bool]] = []
        self.sprache = sprache
        #: H-Review (Befund 1): dürfte der Löschschritt vorlegen (Schreibrecht, Studio, Einbettung)?
        self.vorlegbar = True

    async def lader(self, name: str) -> Any:
        return self.teile.get(name)

    async def vorlegen(self, name: str, args: dict) -> treiber.Vorlage:
        offen = _el().nicht_moeglich(name, args) is None
        self.vorgelegt.append((name, copy.deepcopy(args), offen))
        return treiber.Vorlage("Löscht 1 eigenen Datensatz", TOKEN)

    @property
    def umgebung(self) -> treiber.Umgebung:
        return treiber.Umgebung(teile=self.lader, sprache=self.sprache, vorlegen=self.vorlegen,
                                vorlegbar=lambda _name: self.vorlegbar)

    def nimm(self, aus: treiber.Ausgabe) -> treiber.Ausgabe:
        assert aus is not None
        for name, _typ, wert, _kurz in aus.neue_teile:
            self.teile[name] = wert
        return aus


def _am_upload(ablauf: AblaufArea) -> dict:
    return {"ablauf": ablauf.id, "fassung": treiber.fassung(ablauf), "schritt": "laden",
            "offener_block": BLOCK, "status": treiber.WARTET, "gewaehlt": []}


def _bis_zur_frage(welt: _Welt, ablauf: AblaufArea | None = None) -> treiber.Ausgabe:
    ablauf = ablauf or _ablauf()
    return welt.nimm(asyncio.run(treiber.weiter(ablauf, _am_upload(ablauf), _WLO, welt.umgebung)))


def test_der_lauf_merkt_seinen_wlo_upload_und_ein_flow_start_verbraucht_ihn_nicht(lage):
    from boerdi.services.ablauf import upload_zustimmung

    gl = _gl()
    aus = _bis_zur_frage(_Welt(_ablage()))
    assert aus.lauf[gl.BLOCK] == BLOCK and aus.lauf[upload_zustimmung.BLOCK] == BLOCK
    assert gl.BLOCK != upload_zustimmung.BLOCK
    # der Start des Metadaten-Flows löst die Bindung der Zustimmung — nicht diese
    mit_zustimmung = SimpleNamespace(zustimmung=upload_zustimmung.UPLOAD)
    treiber._upload_bindung(mit_zustimmung, aus.lauf, behalten=False)
    assert upload_zustimmung.BLOCK not in aus.lauf and aus.lauf[gl.BLOCK] == BLOCK


def test_nur_eine_fertige_ablage_in_wlo_bindet(lage):
    ablauf = _ablauf()
    for antwort in (_CHAT, {"aktion": "namen"},
                    {"aktion": "bereitgestellt", "ort": "wlo", "ablage": {"abgebrochen": 1}}):
        aus = asyncio.run(treiber.weiter(ablauf, _am_upload(ablauf), antwort,
                                         _Welt(_ablage()).umgebung))
        assert _gl().BLOCK not in aus.lauf and aus.lauf["status"] == "fertig"   # keine Frage


# ── 3 Die Frage erscheint — oder nicht ────────────────────────────────────────────────────────

@pytest.mark.parametrize(("sprache", "wort"), [("de", "persönlichen Bereich"),
                                               ("en", "personal area")])
def test_die_frage_nennt_die_datei(lage, sprache, wort):
    welt = _Welt(_ablage(), sprache)
    aus = _bis_zur_frage(welt)
    assert aus.lauf["status"] == treiber.WARTET_WAHL and aus.lauf["schritt"] == "frage"
    text = "\n".join(aus.texte)
    assert "t0" in text and wort in text and "t1" not in text and "t2" not in text
    teil = welt.teile["gliederung_wlo"]
    assert teil["dateien"] == [{"node_id": "n-0", "name": "t0.pdf"}]
    assert aus.ki_inhalt is True                      # Dateinamen stammen von der Person


def test_mehrere_dateien_stehen_als_liste_da(lage):
    aus = _bis_zur_frage(_Welt(_ablage(("struktur", "struktur", "inhalt"))))
    text = "\n".join(aus.texte)
    assert "t0" in text and "t1" in text and "t2" not in text


@pytest.mark.parametrize("ablage", [None, "nur_material"])
def test_ohne_gliederungsdatei_keine_frage(lage, ablage):
    welt = _Welt(_ablage(("inhalt", "beides")) if ablage else None)
    aus = _bis_zur_frage(welt)
    assert aus.lauf["status"] == "fertig" and "gliederung_wlo" not in welt.teile
    assert aus.texte == ["Fertig."]


def test_abgemeldet_oder_ohne_werkzeug_keine_frage(lage):
    lage["auth"] = False
    assert _bis_zur_frage(_Welt(_ablage())).lauf["status"] == "fertig"
    lage["auth"] = True
    faehigkeiten.vergessen()
    assert _bis_zur_frage(_Welt(_ablage())).lauf["status"] == "fertig"


# ── 4 Behalten und Löschen im Treiber ─────────────────────────────────────────────────────────

def test_behalten_ruft_nichts(lage):
    welt = _Welt(_ablage())
    lauf = _bis_zur_frage(welt).lauf
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), lauf, "behalten", None, welt.umgebung))
    assert aus.lauf["status"] == "fertig" and welt.vorgelegt == [] and aus.freigabe is None


def _bis_zur_box(welt: _Welt, ablauf: AblaufArea | None = None) -> treiber.Ausgabe:
    ablauf = ablauf or _ablauf()
    lauf = _bis_zur_frage(welt, ablauf).lauf
    return welt.nimm(asyncio.run(treiber.weiter_wahl(ablauf, lauf, "loeschen", None,
                                                     welt.umgebung)))


def test_loeschen_legt_genau_die_gliederung_vor_und_wartet_auf_die_freigabe(lage):
    welt = _Welt(_ablage())
    aus = _bis_zur_box(welt)
    assert welt.vorgelegt == [(W, {"nodeIds": ["n-0"]}, True)]     # Erlaubnis nur für diesen Aufruf
    assert aus.lauf["status"] == treiber.WARTET_FREIGABE
    assert aus.freigabe["werkzeug"] == W and aus.freigabe["args"] == {"nodeIds": ["n-0"]}
    assert aus.freigabe["schluessel"] == TOKEN and _FREIGABE["de"] in aus.texte
    assert _el().nicht_moeglich(W, {"nodeIds": ["n-0"]}) is not None   # danach wieder zu


@pytest.mark.parametrize(("ergebnis", "worte"), [
    ({"complete": True, "items": [{"nodeId": "n-0", "status": "deleted"}]}, ["gelöscht"]),
    ({"complete": True, "items": [{"nodeId": "n-0", "status": "kept", "code": "in_use"}]},
     ["wird verwendet"]),
    ({"unveraendert": True, "items": [{"nodeId": "n-0", "status": "kept", "code": "not_own"}]},
     ["nicht von dir"]),
    ({"complete": True, "items": [{"nodeId": "n-0", "status": "unverified"}]},
     ["nicht bestätigt"]),
    ({"complete": True, "items": [{"nodeId": "n-0", "status": "kept", "code": "neu_erfunden"}]},
     ["bleibt"]),
    # H-Review (Befund 3): ohne Eintrag des Servers steht nichts fest — nie „bleibt in WLO“
    ({"unveraendert": True}, ["nicht bestätigt"]),
])
def test_nach_der_freigabe_steht_je_datei_ein_satz(lage, ergebnis, worte):
    welt = _Welt(_ablage())
    lauf = _bis_zur_box(welt).lauf
    aus = asyncio.run(treiber.weiter_freigabe(_ablauf(), lauf, ergebnis, welt.umgebung))
    text = "\n".join(aus.texte)
    assert aus.lauf["status"] == "fertig" and "t0" in text and "Fertig." in text
    assert all(w in text for w in worte) and "n-0" not in text


@pytest.mark.parametrize("code", ["not_found", "not_own", "not_in_home", "in_use", "is_public",
                                  "is_reference", "not_checked", "is_a_collection",
                                  "is_a_folder", "not_a_record"])
@pytest.mark.parametrize("sprache", ["de", "en"])
def test_jeder_code_des_servers_hat_einen_eigenen_satz(code, sprache):
    satz = bot_text(sprache, f"action.ablauf.gliederung.grund.{code}")
    assert satz and "action." not in satz and " " in satz
    assert satz != bot_text(sprache, "action.ablauf.gliederung.grund.sonst")


def test_nichts_loeschbar_zeigt_keine_box_aber_den_grund(lage):
    """Der MCP antwortet ohne Schlüssel (kein Knoten löschbar) — das Ergebnis je Knoten trägt den
    Grund; ohne Box geht der Lauf zum Satz je Datei."""
    welt = _Welt(_ablage())

    async def ohne_schluessel(name, args):
        return treiber.Vorlage("Keiner der 1 Knoten ist löschbar", None, ergebnis={
            "complete": True, "confirmToken": "nie", "items": [
                {"nodeId": "n-0", "status": "kept", "code": "in_use"}]})

    welt.vorlegen = ohne_schluessel
    aus = _bis_zur_box(welt)
    assert aus.freigabe is None and aus.lauf["status"] == "fertig"
    assert "wird verwendet" in "\n".join(aus.texte)
    assert welt.teile["gliederung_geloescht"]["unveraendert"] is True
    assert "confirmToken" not in welt.teile["gliederung_geloescht"]


# ── 5 Die Wache: fremde Kennungen erreichen den MCP nie ───────────────────────────────────────

@pytest.mark.parametrize("nodeids", [["fremd-1"], ["n-0", "fremd-1"], ["n-1"], ["n-2"], [],
                                     ["n-0", "n-0"], "n-0"])
def test_der_treiber_legt_fremde_kennungen_nicht_vor(lage, nodeids):
    """Ein (im Studio) geänderter Schritt mit festen Kennungen: Material, ``beides``, Fremdes."""
    welt = _Welt(_ablage())
    aus = _bis_zur_box(welt, _ablauf(nodeids))
    assert welt.vorgelegt == [] and aus.freigabe is None
    assert aus.lauf["status"] == "fertig"                  # ``bei_fehler``


def test_ohne_eigenen_upload_legt_der_treiber_nichts_vor(lage):
    """Direktstart am Löschschritt (kein Upload in diesem Lauf): auch die richtige Kennung nicht."""
    ablauf = _ablauf(["n-0"])
    welt = _Welt(_ablage())
    aus = asyncio.run(treiber.starten(ablauf, welt.umgebung, ab=3))
    assert welt.vorgelegt == [] and aus.freigabe is None and aus.lauf["status"] == "fertig"


def test_die_erlaubnis_gilt_nur_fuer_genau_diese_knoten():
    el = _el()
    assert el.nicht_moeglich("wlo_update_content", {"nodeId": "x"}) is None    # andere: unberührt
    assert el.nicht_moeglich(W, {"nodeIds": ["n-0"]})                           # ohne Erlaubnis
    with el.erlaubnis(None):
        assert el.nicht_moeglich(W, {"nodeIds": ["n-0"]})
    with el.erlaubnis({"n-0", "n-1"}):
        assert el.nicht_moeglich(W, {"nodeIds": ["n-0"]}) is None
        assert el.nicht_moeglich(W, {"nodeIds": ["n-1", "n-0"], "confirmToken": "x"}) is None
        for kaputt in (["n-0", "n-2"], [], "n-0", None, ["n-0", 7], ["n-0", "n-0"]):
            assert el.nicht_moeglich(W, {"nodeIds": kaputt}), kaputt
    with el.erlaubnis({f"n-{i}" for i in range(11)}):
        assert el.nicht_moeglich(W, {"nodeIds": [f"n-{i}" for i in range(11)]})   # höchstens 10
    assert el.nicht_moeglich(W, {"nodeIds": ["n-0"]})                           # wieder zu


def test_der_mcp_client_lehnt_ohne_erlaubnis_ab_ohne_zu_senden(mcp_state, monkeypatch):  # noqa: F811
    """Die letzte Wache sitzt am einzigen Weg zum Server — für JEDEN Aufrufer (KI-Schleifen,
    Vorlauf, „Plan fortsetzen“, künftige Wege)."""
    _wire_tool_url(monkeypatch)
    gesendet = _wire_transport(monkeypatch, [])
    for args in ({"nodeIds": ["n-0"]}, {"nodeIds": ["n-0"], "confirmToken": TOKEN},
                 {"nodeIds": ["n-0"], "continuationToken": TOKEN}):
        antwort = asyncio.run(client.call_mcp_tool_antwort(W, args, use_cache=False))
        assert client.is_mcp_error(antwort.text) and antwort.art == "tool"
    assert gesendet == []
    with _el().erlaubnis({"n-0"}):
        asyncio.run(client.call_mcp_tool_antwort(W, {"nodeIds": ["n-9"], "confirmToken": TOKEN}))
        assert gesendet == []
        asyncio.run(client.call_mcp_tool_antwort(W, {"nodeIds": ["n-0"], "confirmToken": TOKEN}))
    assert [(g["tool"], g["arguments"]) for g in gesendet] == [
        (W, {"nodeIds": ["n-0"], "confirmToken": TOKEN})]


# ── 6 Katalog: schreibend, bestätigbar, nur im Ablauf ─────────────────────────────────────────

def test_das_werkzeug_ist_schreibend_bestaetigbar_ein_plan_und_nur_im_ablauf():
    assert W in write_confirm.CURATION_TOOLS and write_confirm.is_confirmable(W)
    assert write_confirm.is_plan(W) and W in write_confirm.NUR_IM_ABLAUF
    assert W in CURATION_ARG_MODELS
    assert W in {t["function"]["name"] for t in CURATION_TOOL_DEFINITIONS}
    assert werkzeuge.freigebbar(W)
    # R-E1 bleibt: das allgemeine Löschen geht aus keinem Ablauf
    for name in ("wlo_delete_content", "wlo_delete_collection", "wlo_delete_collections"):
        assert not werkzeuge.freigebbar(name), name


def test_das_argumentmodell_nimmt_ein_bis_zehn_kennungen():
    modell = CURATION_ARG_MODELS[W]
    assert modell(nodeIds=["a"]).nodeIds == ["a"]
    for kaputt in ([], [f"n-{i}" for i in range(11)], [""], ["x" * 201]):
        with pytest.raises(ValueError):
            modell(nodeIds=kaputt)
    geprueft = tool_args.validate_tool_args(W, {"nodeIds": ["a"], "confirmToken": TOKEN,
                                                "erfunden": 1})
    assert geprueft == {"nodeIds": ["a"], "confirmToken": TOKEN}


def test_die_freie_ki_bekommt_das_werkzeug_nie(lage, monkeypatch):
    """Weder die Agent-Schleife noch ein Muster, das es beim Namen nennt — auch wenn der Server es
    führt und die Person angemeldet ist."""
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: True)
    agent = {t["function"]["name"] for t in agent_tools._mcp_werkzeuge(
        allow_curation=True, blocked_tools=None, tool_mode=None)}
    assert "wlo_update_content" in agent and W not in agent
    assert W not in {t["function"]["name"] for t in agent_tools.build_agent_tools()}
    monkeypatch.setattr(response_tool_selection, "schreiben_erlaubt", lambda: True)
    muster = {t["function"]["name"] for t in response_tool_selection._nameable_tools()}
    assert "wlo_update_content" in muster and W not in muster
    # auch kein KI-Schritt eines Ablaufs
    from boerdi.ui_module import katalog

    assert not pruefung.agent_werkzeug(W, katalog.katalog())


def test_die_werkzeuguebersicht_nennt_den_grund(lage):
    from boerdi.services import agent_tool_overview

    [zeile] = [z for z in agent_tool_overview.werkzeugliste()["tools"] if z["name"] == W]
    assert zeile["offered"] is False
    assert {"code": "workflow_only"} in zeile["locks"]


# ── 7 Prüfung: ohne Voraussetzung, kein Direktstart-Befund ────────────────────────────────────

def _befunde(roh: dict) -> list[str]:
    return pruefung.pruefe(AblaufArea.model_validate(roh))


def test_der_loeschschritt_braucht_keine_voraussetzung_anmeldung_aber_einen_ersatzweg():
    """Wie ein Auftrag mit ``bei_fehler``: ohne Anmeldung legt der Schritt nichts vor."""
    assert _befunde(_roh()) == []
    ohne_ersatz = _roh()
    del ohne_ersatz["schritte"][3]["bei_fehler"]
    assert any("anmeldung" in b.lower() for b in _befunde(ohne_ersatz))
    # jedes andere schreibende Werkzeug braucht die Voraussetzung weiter (FS-5)
    anderes = _roh()
    anderes["schritte"][3] = {
        "id": "loeschen", "typ": "werkzeug", "werkzeug": "wlo_move_collection",
        "freigabe": _FREIGABE, "argumente": {"nodeId": "a", "newParentId": "b"},
        "schreibt": "gliederung_geloescht", "bei_fehler": "fertig"}
    assert any("anmeldung" in b.lower() for b in _befunde(anderes))


def test_direktstart_bleibt_weil_die_frage_davor_auch_nein_sagen_laesst():
    direkt = [{"art": "knopf"}, {"art": "agent", "modus": "direkt"}]
    ablauf = AblaufArea.model_validate(_roh(ausloeser=direkt, wann=["x"]))
    assert not werkzeuge.ablauf_schreibt_ungefragt(ablauf)
    assert werkzeuge.ablauf_schreibt_selbst(ablauf)            # frischer Vorgang wie bisher
    # ohne die Frage davor (der Dienst führt direkt zum Löschen) zählt es als ungefragt
    roh = _roh(ausloeser=direkt, wann=["x"])
    roh["schritte"][2]["optionen"][0]["ziel"] = "loeschen"
    assert werkzeuge.ablauf_schreibt_ungefragt(AblaufArea.model_validate(roh))


def test_nichtssagende_knoepfe_vor_dem_loeschen_sind_ein_befund():
    roh = _roh()
    roh["schritte"][2]["optionen"][1]["label"] = {"de": "Ja"}
    assert _befunde(roh) != []


def test_die_obergrenze_der_schritte_ist_begruendet_angehoben():
    # Paket H: 45; Plan 2026-11-21, Review-Runde 1 (Befund 8): 60
    assert pruefung.MAX_SCHRITTE == 60
    viele = [{"id": f"s{i}", "typ": "nachricht", "text": {"de": "x"}}
             for i in range(pruefung.MAX_SCHRITTE)] + [{"id": "e", "typ": "ende"}]
    roh = {"id": "viele", "titel": {"de": "V"}, "ausloeser": [{"art": "knopf"}],
           "schritte": viele}
    assert _befunde(roh) == ["1 bis 60 Schritte erwartet, 61 gefunden"]


# ── 8 Der Werks-Ablauf „Themenbaum erstellen“ ─────────────────────────────────────────────────

def _seed() -> dict:
    return yaml.safe_load(_SEED.read_text(encoding="utf-8"))


def test_der_seed_fragt_nach_jedem_entwurf_und_loescht_nur_mit_freigabe():
    ablauf = AblaufArea.model_validate(_seed())
    assert pruefung.pruefe(ablauf) == [] and len(ablauf.schritte) <= pruefung.MAX_SCHRITTE
    je = {s.id: s for s in ablauf.schritte}
    for sid in ("entwurf_thema", "entwurf_dokument", "entwurf_inhalte", "entwurf_ordner"):
        assert je[sid].weiter == "gliederung_wlo", sid
    assert je["gliederung_wlo"].werkzeug == "gliederung_in_wlo"
    assert je["gliederung_wlo"].bei_fehler == "ende"
    loeschen = [s for s in ablauf.schritte if s.werkzeug == W]
    assert [s.id for s in loeschen] == ["gliederung_loeschen"]
    assert pruefung.schreibt_mit_freigabe(loeschen[0]) and loeschen[0].bei_fehler
    assert loeschen[0].argumente == {"nodeIds": {"$teil": "gliederung_wlo", "liste": "dateien",
                                                 "feld": "node_id"}}
    frage = je["gliederung_frage"]
    assert {o.id: o.ziel for o in frage.optionen} == {"behalten": "ende",
                                                      "loeschen": "gliederung_loeschen"}
    assert frage.freitext is None and not any(o.synonyme for o in frage.optionen)
    for o in frage.optionen:
        assert set(o.label) == {"de", "en"}
    assert "löschen" in frage.optionen[1].label["de"].lower()
    assert not werkzeuge.ablauf_schreibt_ungefragt(ablauf)      # der Direktstart bleibt


_GLIEDERUNG = {"format": "wlo.gliederung@1", "anzahl": 1, "text": "Die Gliederungsdatei liegt da.",
               "dateien": [{"node_id": "33333333-3333-4333-8333-333333333333",
                            "name": "Rahmenlehrplan.pdf"}]}


def _seed_test(eingaben: list[dict], weg: list[str], status: str = "fertig") -> Any:
    """Der Selbsttest „Lehrplan in WLO nur ablegen“ bis zum Entwurf, dann die Frage."""
    roh = _seed()
    [fall] = [t for t in roh["tests"] if t["name"] == "Lehrplan in WLO nur ablegen"]
    fall = copy.deepcopy(fall)
    fall["werkzeuge"]["gliederung_wlo"] = _GLIEDERUNG
    fall["eingaben"] += eingaben
    assert fall["erwartet"]["weg"][-2:] == ["gliederung_wlo", "ende"]
    fall["erwartet"] = {"weg": fall["erwartet"]["weg"][:-1] + weg, "status": status}
    ablauf = AblaufArea.model_validate({**roh, "tests": []})
    return asyncio.run(simulation.testen(ablauf, AblaufTest.model_validate(fall)))


def test_seed_behalten_endet_ohne_vorlage():
    ergebnis = _seed_test([{"bei": "gliederung_frage", "option": "behalten"}],
                          ["gliederung_frage", "ende"])
    assert ergebnis.ok, ergebnis.abweichungen


def test_seed_loeschen_wartet_auf_die_freigabe_und_berichtet_danach():
    wartet = _seed_test([{"bei": "gliederung_frage", "option": "loeschen"}],
                        ["gliederung_frage", "gliederung_loeschen"], "wartet_freigabe")
    assert wartet.ok, wartet.abweichungen
    fertig = _seed_test([
        {"bei": "gliederung_frage", "option": "loeschen"},
        {"bei": "gliederung_loeschen", "freigabe": "ja", "ergebnis": {
            "complete": True, "items": [{"nodeId": _GLIEDERUNG["dateien"][0]["node_id"],
                                         "status": "deleted"}]}}],
        ["gliederung_frage", "gliederung_loeschen", "gliederung_bericht", "ende"])
    assert fertig.ok, fertig.abweichungen
    assert any("Rahmenlehrplan" in t and "gelöscht" in t for t in fertig.texte)


def test_seed_nein_zur_box_loescht_nichts():
    nein = _seed_test([{"bei": "gliederung_frage", "option": "loeschen"},
                       {"bei": "gliederung_loeschen", "freigabe": "nein"}],
                      ["gliederung_frage", "gliederung_loeschen", "gliederung_loeschen"],
                      "wartet_freigabe")
    assert nein.ok, nein.abweichungen


# ── 9 Im Zug: Vorschau-Box, „Freigeben“, der echte Weg bis zum Transport ──────────────────────

_VORSCHAU = {"result": {"content": [{"type": "text", "text": (
    "Vorschau: Löscht 1 eigenen Datensatz. Unmittelbar vor dem Löschen wird jede Bedingung noch "
    f"einmal geprüft:\n- „T0“: wird gelöscht\nZum Ausführen mit confirmToken: {TOKEN} "
    "wiederholen.")}]}}
_GELOESCHT = {"result": {"content": [{"type": "text", "text": "Eigene Inhalte löschen: 1 von 1."}],
                         "structuredContent": {"complete": True, "items": [
                             {"nodeId": "n-0", "status": "deleted"}]}}}


def _req(**mehr) -> ChatRequest:
    return ChatRequest(session_id=SITZUNG, **{"message": "", **mehr},
                       environment=Environment(locale="de"))


@pytest.fixture
def im_zug(lage, monkeypatch, mcp_state):  # noqa: F811
    """Ein Lauf, der am Löschschritt auf die Freigabe wartet (Vorgang mit ``ablage`` und dem Teil
    ``gliederung_wlo``) — MCP-Client und Vorlauf echt, nur der Transport ist eine Attrappe."""
    sp = _Speicher()
    for name in ("lesen", "anlegen", "teil_setzen", "lauf_setzen", "teil_wert", "beruehren",
                 "alle_loeschen", "alle_sperren", "anonyme_der_sitzung_loeschen",
                 "sitzung_setzen"):
        monkeypatch.setattr(vorgaenge, name, getattr(sp, name))
    for modul in (arbeitsstand, ausloeser):
        monkeypatch.setattr(modul, "has_personal_auth", lambda: lage["auth"])
    # H-Review (Befund 1): „Vorschau erneut zeigen“ verlangt am Löschschritt die persönliche
    # Anmeldung (``freigabe_zug.erneut`` fragt das Modul ``mcp.auth``)
    monkeypatch.setattr(freigabe_zug.mcp_auth, "has_personal_auth", lambda: lage["auth"])
    for modul in (arbeitsstand, freigabe_zug, wa_mod):
        monkeypatch.setattr(modul, "aufrufer_kennung", lambda: lage["kennung"])
    for modul in (freigabe_zug, wa_mod):
        monkeypatch.setattr(modul, "schreiben_erlaubt", lambda: True)
    monkeypatch.setattr(wa_mod, "verborgene_werkzeuge", lambda: frozenset())

    async def nichts(*_a, **_k):
        return None

    for modul in (zug_basis, wa_mod, freigabe_zug):
        monkeypatch.setattr(modul, "save_message", nichts)
        monkeypatch.setattr(modul, "update_session", nichts)
    monkeypatch.setattr(zug_basis, "an_letzte_antwort_anhaengen", nichts)
    monkeypatch.setattr(freigabe_zug, "an_letzte_antwort_anhaengen", nichts)
    monkeypatch.setattr(freigabe_zug, "_vorlegen", _ECHT_VORLEGEN)
    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", _ECHT_MCP)
    monkeypatch.setattr(ausloeser, "_roh_liste", lambda: [_roh()])
    _wire_tool_url(monkeypatch)
    skript: list[dict] = []
    gesendet: list[dict] = []

    async def transport_attrappe(tool_name, arguments=None, *, url=None, **_kw):
        gesendet.append({"tool": tool_name, "arguments": arguments, "url": url})
        return skript.pop(0) if skript else {"result": {"content": []}}

    monkeypatch.setattr(transport, "call_tool", transport_attrappe)
    ablauf = _ablauf()
    aufrufer = arbeitsstand.aufrufer_fuer(SITZUNG)
    v = asyncio.run(sp.anlegen(None, aufrufer=aufrufer, session_id=SITZUNG, titel="Baum",
                               zweck="ablauf", tage=3))
    gespeichert = sp.v[v.id]
    for name, wert in (("ablage", _ablage()),
                       ("gliederung_wlo", {"format": "wlo.gliederung@1", "anzahl": 1,
                                           "dateien": [{"node_id": "n-0", "name": "t0.pdf"}]})):
        gespeichert.akte["teile"][name] = {"typ": "x", "version": 1, "wert": wert,
                                           "zusammenfassung": name}
    gespeichert.akte["lauf"] = {
        "ablauf": ablauf.id, "fassung": treiber.fassung(ablauf), "schritt": "loeschen",
        "offener_block": None, "status": treiber.WARTET_FREIGABE, "freigabe_id": None,
        "gewaehlt": ["loeschen"], "start": "abcd1234", _gl().BLOCK: BLOCK}
    state: dict = {"entities": {arbeitsstand.VERWEIS: arbeitsstand.verweis_fuer(gespeichert,
                                                                                aufrufer)}}
    return SimpleNamespace(speicher=sp, gesendet=gesendet, skript=skript, state=state,
                           vorgang=gespeichert)


def _vorschau(im_zug) -> Any:
    """„Vorschau erneut zeigen“ — der Löschschritt legt mit den Teilen von jetzt vor."""
    client.reset_prepared_writes()          # Zugbeginn (``setup``): die Schlüssel dieses Zugs
    im_zug.skript.append(_VORSCHAU)
    return asyncio.run(freigabe_zug.erneut(_S(), _req(
        action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "baum"}), im_zug.state))


def _ja(im_zug, *, mit_erlaubnis: bool = True) -> Any:
    """Der Knopf unter der Vorschau (H-Review, Befund 5: getippt löst dieses Werkzeug nie ein)."""
    state = im_zug.state
    client.reset_prepared_writes()          # Zugbeginn

    async def lauf():
        vorher = state["entities"].get("_pending_write")
        label, aktion, params = chip_teile(bestaetigungs_chip(vorher))
        anfrage = _req(message=label, action=aktion, action_params=params)

        def einloesen():
            return wa_mod.redeem_write_approval(_S(), anfrage, state)

        antwort = await (_gl().mit_erlaubnis(_S(), anfrage, state, vorher, einloesen)
                         if mit_erlaubnis else einloesen())
        assert antwort is not None
        return await freigabe_zug.nach_einloesen(_S(), anfrage, state, vorher, antwort)

    return asyncio.run(lauf())


def _status(im_zug) -> str:
    return im_zug.vorgang.akte["lauf"]["status"]


def test_zug_vorschau_box_dann_freigeben_loescht_genau_die_gliederung(im_zug):
    antwort = _vorschau(im_zug)
    assert [(g["tool"], g["arguments"]) for g in im_zug.gesendet] == [(W, {"nodeIds": ["n-0"]})]
    [box] = antwort.ui.ui_bloecke
    assert "wird gelöscht" in str(box.model_dump()) and TOKEN not in str(box.model_dump())
    assert TOKEN not in antwort.content
    offen = im_zug.state["entities"]["_pending_write"]
    assert antwort.quick_replies[0] == bestaetigungs_chip(offen)     # S1: mit ihrer Kennung
    assert offen["tool"] == W and offen["args"] == {"nodeIds": ["n-0"]}
    assert offen[freigabe_zug.MARKE]["schritt"] == "loeschen"
    assert _status(im_zug) == treiber.WARTET_FREIGABE

    im_zug.skript.append(_GELOESCHT)
    antwort = _ja(im_zug)
    assert [(g["tool"], g["arguments"]) for g in im_zug.gesendet][1:] == [
        (W, {"nodeIds": ["n-0"], "confirmToken": TOKEN})]
    assert "t0" in antwort.content and "gelöscht" in antwort.content
    assert "Fertig." in antwort.content and _status(im_zug) == "fertig"


def test_zug_ohne_die_erlaubnis_des_laufs_geht_das_ja_nicht_an_den_server(im_zug):
    """Ein Weg, der die Bindung an den Lauf nicht prüft, löscht nichts (fail closed)."""
    _vorschau(im_zug)
    assert im_zug.state["entities"]["_pending_write"]["token"] == TOKEN
    _ja(im_zug, mit_erlaubnis=False)
    assert len(im_zug.gesendet) == 1                    # nur die Vorschau
    assert _status(im_zug) == "fertig"                  # ``bei_fehler``


@pytest.mark.parametrize("aendern", [
    lambda z: z.state["entities"]["_pending_write"]["args"].update(nodeIds=["fremd-1"]),
    lambda z: z.state["entities"]["_pending_write"][freigabe_zug.MARKE].update(id="alt"),
    lambda z: z.state["entities"]["_pending_write"].pop(freigabe_zug.MARKE),
    lambda z: z.vorgang.akte["lauf"].pop(_gl().BLOCK),
    lambda z: z.vorgang.akte["teile"]["ablage"]["wert"]["inhalte"][0].update(rolle="beides"),
    lambda z: z.vorgang.akte["teile"]["ablage"]["wert"].update(aufrufer="jemand-anders"),
])
def test_zug_eine_veraenderte_abnahme_oeffnet_keine_erlaubnis(im_zug, aendern):
    _vorschau(im_zug)
    aendern(im_zug)
    vorher = im_zug.state["entities"]["_pending_write"]
    frei = asyncio.run(_gl().knoten_der_abnahme(_S(), _req(), im_zug.state["entities"], vorher))
    assert frei is None


def test_zug_die_unveraenderte_abnahme_oeffnet_genau_ihre_knoten(im_zug):
    _vorschau(im_zug)
    vorher = im_zug.state["entities"]["_pending_write"]
    frei = asyncio.run(_gl().knoten_der_abnahme(_S(), _req(), im_zug.state["entities"], vorher))
    assert frei == frozenset({"n-0"})
    # eine Abnahme eines anderen Werkzeugs: keine Erlaubnis, kein Lesen
    andere = write_confirm.remember_pending("wlo_update_content", {"nodeId": "n-0"}, TOKEN,
                                            now=time.time(), caller=PERSON)
    assert asyncio.run(_gl().knoten_der_abnahme(_S(), _req(), {}, andere)) is None


def test_zug_abgemeldet_zwischen_frage_und_vorschau_legt_nichts_vor(im_zug, lage):
    lage["auth"] = False
    asyncio.run(freigabe_zug.erneut(_S(), _req(
        action=freigabe_zug.AKTION_ERNEUT, action_params={"ablauf": "baum"}), im_zug.state))
    assert im_zug.gesendet == [] and "_pending_write" not in im_zug.state["entities"]


# H-Review (Befund 8): dass Vorlauf und „Plan fortsetzen“ die Erlaubnis nur über die Bindung
# öffnen, prüft ``tests/test_h_review.py`` am Verhalten — durch den echten Vorlauf-Knoten, bis zum
# Transport (vorher suchte hier ein Test im Quelltext nach ``mit_erlaubnis(``).
