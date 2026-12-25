"""Paket U2-d (Plan 2026-11-04, T-13): die Brücke „Als Entwurf bearbeiten“.

Im Bestandsbaum (``ui_themenbaum``) wählt die Person „Als Entwurf bearbeiten“; die Direktaktion
``edit_collection_as_draft`` holt die Sammlung über das Baum-Werkzeug — ohne LLM —, formt einen
Strukturentwurf (Titel, Beschreibung, Schlagworte, ``wlo_id``) und zeigt ihn als offene Frage.
Bestandsknoten erreichen die KI erst, wenn die Person den Entwurf übernimmt oder dazu schreibt.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from boerdi.api.schemas import ChatRequest, ChatResponse, Environment
from boerdi.domain.ui_bloecke import DEBUG_KEY
from boerdi.services import strukturentwurf_aktion as aktion
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import datenquelle, katalog, schalter
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.antwort import OFFENE_FRAGE
from boerdi.ui_module.namen import STRUKTURENTWURF, THEMENBAUM
from boerdi.ui_module.strukturentwurf_bestand import aus_bestand
from tests.helfer_baum import gueltig
from tests.test_preflight_node import _SESSION

WURZEL = "aaaa1111-0000-4000-8000-000000000000"


def _uuid(n: int) -> str:
    return f"bbbb2222-0000-4000-8000-{n:012d}"


def _knoten(n: int, titel: str, **mehr: Any) -> dict:
    return {"nodeId": _uuid(n), "title": titel, "description": f"Über {titel}. " * 40,
            "keywords": [titel, "WLO"], "url": "https://wirlernenonline.de/x", **mehr}


def _payload(**mehr: Any) -> dict:
    return {"parent": WURZEL, "depth": 2, "total": 2, "results": [
        _knoten(1, "Algebra", hasMoreChildren=True, children=[_knoten(2, "Gleichungen"),
                                                              _knoten(3, "Terme")]),
        _knoten(4, "Geometrie")], **mehr}


# ── Umformung ─────────────────────────────────────────────────────────────

def test_aus_dem_bestand_wird_ein_gueltiger_entwurf():
    baum = aus_bestand(_payload(), "Mathematik")
    daten = gueltig(baum)
    assert b.quelle(daten) == "wlo" and b.titel(daten) == "Mathematik"
    angaben = b.boerdi(daten)
    assert angaben["wurzel_wlo_id"] == WURZEL and angaben["gekuerzt"] is True   # hasMoreChildren
    algebra, geometrie = b.oben(daten)
    assert algebra.key == "k1" and algebra.node_id == _uuid(1)
    assert len(algebra.beschreibung) == se.BESCHREIBUNG_ZEICHEN
    assert algebra.schlagworte == ["Algebra", "WLO"]
    assert [k["key"] for k in algebra.kinder] == ["k1-1", "k1-2"]
    assert geometrie.key == "k2" and not geometrie.kinder
    manifest = katalog.katalog()[STRUKTURENTWURF]
    assert katalog.daten_fehler(manifest, baum) == []                                # TV-5: v2


def test_ohne_titel_nimmt_der_entwurf_einen_festen():
    assert b.titel(gueltig(aus_bestand(_payload(), ""))) == "Gliederung aus edu-sharing"


def _viele(oben: int, kinder: int) -> dict:
    return {"parent": WURZEL, "results": [
        _knoten(i, f"T{i}", children=[_knoten(1000 + i * 20 + j, f"U{j}") for j in range(kinder)])
        for i in range(oben)]}


def test_mehr_als_der_deckel_oben_wird_gekappt_und_gekuerzt_gemeldet():
    daten = gueltig(aus_bestand(_viele(31, 5), "Viel"))
    assert len(b.oben(daten)) == se.HOECHSTENS_OBEN and b.boerdi(daten)["gekuerzt"] is True


def test_der_gesamtdeckel_gilt_auch_fuer_den_bestand():
    daten = gueltig(aus_bestand(_viele(31, 12), "Viel"))
    assert b.anzahl(daten) == se.HOECHSTENS_KNOTEN and b.boerdi(daten)["gekuerzt"] is True


@pytest.mark.parametrize("payload", [None, {}, {"results": []}, {"results": [{"title": " "}]}])
def test_ohne_brauchbare_knoten_gibt_es_keinen_entwurf(payload):
    assert aus_bestand(payload, "x") is None


def test_unbrauchbare_kennungen_werden_kein_wlo_verweis():
    p = {"parent": "-userhome-", "results": [{"nodeId": "Mathematik", "title": "Algebra"}]}
    daten = gueltig(aus_bestand(p, "x"))
    assert "wurzel_wlo_id" not in b.boerdi(daten) and b.oben(daten)[0].node_id is None


# ── Direktaktion ──────────────────────────────────────────────────────────

class _Spion:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, *args: Any, **kwargs: Any) -> None:
        self.calls.append({"args": args, **kwargs})


class _Rufer:
    def __init__(self, text: str | None = None, art: str = "") -> None:
        self.calls: list[tuple[str, dict]] = []
        self.text, self.art = (json.dumps(_payload()) if text is None else text), art

    async def __call__(self, werkzeug: str, args: dict) -> tuple[str, str]:
        self.calls.append((werkzeug, dict(args)))
        return self.text, self.art


@pytest.fixture
def db(monkeypatch):
    save, update = _Spion(), _Spion()
    monkeypatch.setattr(aktion, "save_message", save)
    monkeypatch.setattr(aktion, "update_session", update)
    return save, update


def _req(module=(STRUKTURENTWURF, THEMENBAUM), **params: Any) -> ChatRequest:
    return ChatRequest(session_id="bb-1", message="Gliederung als Entwurf bearbeiten",
                       action="edit_collection_as_draft", action_params=params,
                       environment=Environment(ui_module=list(module)))


def _laufen(req: ChatRequest, state: dict | None = None) -> tuple[ChatResponse, dict]:
    state = {} if state is None else state
    return asyncio.run(aktion.handle_edit_collection_as_draft(
        _SESSION, req, state, blocked_tools=[])), state


def test_die_aktion_zeigt_den_entwurf_als_offene_frage(monkeypatch, db):
    rufer = _Rufer()
    monkeypatch.setattr(datenquelle, "_rufen", rufer)
    resp, state = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert rufer.calls == [("browse_collection_tree",
                            {"nodeId": WURZEL, "depth": 2, "maxResults": 31})]
    [block] = resp.ui.ui_bloecke
    assert block.modul == STRUKTURENTWURF and block.art == "abfragen" and block.status == "offen"
    assert b.quelle(gueltig(block.daten)) == "wlo" and resp.quick_replies == []
    assert state["entities"][OFFENE_FRAGE]["block_id"] == block.block_id
    save, update = db
    assert update.calls[0]["entities"][OFFENE_FRAGE]["modul"] == STRUKTURENTWURF
    [gespeichert] = save.calls
    assert gespeichert["args"][2] == "assistant" and DEBUG_KEY in gespeichert["debug"]
    # Ohne LLM: kein Knotentitel im Text der Blase (der Verlauf geht als Text an die KI).
    assert "Algebra" not in resp.content and "Mathematik" in resp.content
    assert resp.debug.tools_called == [STRUKTURENTWURF]


@pytest.mark.parametrize("params", [{"collection_id": "Mathematik", "title": "x"},
                                    {"collection_id": "-userhome-"}, {}])
def test_eine_falsche_kennung_ruft_nichts(monkeypatch, db, params):
    rufer = _Rufer()
    monkeypatch.setattr(datenquelle, "_rufen", rufer)
    resp, _ = _laufen(_req(**params))
    assert rufer.calls == [] and not resp.ui.ui_bloecke


def test_ohne_gemeldetes_oder_aktives_modul_kein_aufruf(monkeypatch, db):
    rufer = _Rufer()
    monkeypatch.setattr(datenquelle, "_rufen", rufer)
    resp, _ = _laufen(_req(module=(THEMENBAUM,), collection_id=WURZEL))
    assert rufer.calls == [] and not resp.ui.ui_bloecke
    monkeypatch.setattr(schalter, "aktiv", lambda name: name != STRUKTURENTWURF)
    resp, _ = _laufen(_req(collection_id=WURZEL))
    assert rufer.calls == [] and "abgeschaltet" in resp.content


def test_ohne_angebotenes_baum_werkzeug_kein_aufruf(monkeypatch, db):
    rufer = _Rufer()
    monkeypatch.setattr(datenquelle, "_rufen", rufer)
    monkeypatch.setattr(aktion, "angebotene_mcp_werkzeuge", lambda **_kw: ["search_wlo_all"])
    resp, _ = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert rufer.calls == [] and not resp.ui.ui_bloecke and resp.quick_replies == []


def test_ein_fehler_des_werkzeugs_ergibt_einen_ehrlichen_satz(monkeypatch, db):
    monkeypatch.setattr(datenquelle, "_rufen", _Rufer("weg", "transport"))
    resp, state = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert not resp.ui.ui_bloecke and "nicht" in resp.content
    assert OFFENE_FRAGE not in state.get("entities", {})
    assert resp.quick_replies                                    # „Nochmal versuchen“


def test_eine_nicht_zugaengliche_sammlung_bekommt_keinen_wiederholen_knopf(monkeypatch, db):
    """N5 (Review, Befund 6): wie bei der Direktaktion „Unterthemen“ — ein zweiter Versuch hülfe
    nicht, also ein eigener Satz und kein „Nochmal versuchen“."""
    r = _Rufer("MCP error [forbidden]: Fehler beim Sub-Sammlungs-Abruf: nicht lesbar (HTTP 403).",
               "tool")
    monkeypatch.setattr(datenquelle, "_rufen", r)
    resp, state = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert not resp.ui.ui_bloecke and "nicht zugänglich" in resp.content
    assert "HTTP 403" not in resp.content
    assert resp.quick_replies == [] and len(r.calls) == 1
    assert OFFENE_FRAGE not in state.get("entities", {})


# ── Review der UI-Module (25.12.2026) ─────────────────────────────────────


@pytest.mark.parametrize("sprache, satz", [("de", "hat keine Unterthemen"),
                                           ("en", "has no subtopics")])
def test_ohne_unterthemen_ein_eigener_satz_ohne_wiederholen_knopf(monkeypatch, db, sprache, satz):
    """Punkt 3: „ließ sich gerade nicht laden“ samt „Nochmal versuchen“ war falsch — die Sammlung
    ist gelesen, sie hat nur keine Unterthemen."""
    leer = {"parent": WURZEL, "depth": 2, "total": 0, "results": [], "truncated": False}
    monkeypatch.setattr(datenquelle, "_rufen", _Rufer(json.dumps(leer)))
    req = _req(collection_id=WURZEL, title="Mathematik")
    req.environment.locale = sprache
    resp, state = _laufen(req)
    assert satz in resp.content and "Mathematik" in resp.content
    assert resp.quick_replies == [] and not resp.ui.ui_bloecke
    assert OFFENE_FRAGE not in state.get("entities", {})


def test_unbrauchbare_punkte_bleiben_ein_ladefehler(monkeypatch, db):
    kaputt = {"parent": WURZEL, "results": [{"nodeId": _uuid(1)}]}       # ohne Titel
    monkeypatch.setattr(datenquelle, "_rufen", _Rufer(json.dumps(kaputt)))
    resp, _ = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert "keine Unterthemen" not in resp.content and resp.quick_replies


def test_die_bruecke_steht_nur_an_einem_baum_mit_punkten():
    from boerdi.ui_module import themenbaum

    leer = themenbaum.daten_aus({"parent": WURZEL, "results": []}, "Mathematik")
    assert "entwurf_moeglich" not in b.boerdi(leer)


@pytest.mark.parametrize("marke, grund, satz", [
    ("childrenUnread", "ausfall", "gerade nicht lesen"),
    ("childrenRefused", "gesperrt", "nicht zugänglich")])
def test_nicht_gelesene_zweige_nennt_die_blase(monkeypatch, db, marke, grund, satz):
    """Punkt 4: der Entwurf zeigte ein Thema ohne Unterthemen, als gäbe es dort keine."""
    payload = {"parent": WURZEL, "results": [_knoten(1, "Algebra", **{marke: True}),
                                             _knoten(4, "Geometrie")]}
    monkeypatch.setattr(datenquelle, "_rufen", _Rufer(json.dumps(payload)))
    resp, _ = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    [block] = resp.ui.ui_bloecke
    assert [p.extras.get("nicht_lesbar") for p in b.punkte(gueltig(block.daten))] == [grund, None]
    assert satz in resp.content and "Algebra" not in resp.content


def test_ohne_nicht_gelesene_zweige_kein_zusatz(monkeypatch, db):
    from boerdi.i18n import bot_text

    monkeypatch.setattr(datenquelle, "_rufen", _Rufer())
    resp, _ = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert resp.content == bot_text("de", "action.draft.header", title="Mathematik")


# ── Verteiler (preflight) ─────────────────────────────────────────────────


def test_der_verteiler_kennt_die_aktion_und_prueft_sie_wie_die_anderen(monkeypatch):
    from boerdi.api.schemas import SafetyDecision
    from boerdi.graph.nodes import preflight as pf_mod
    from boerdi.graph.nodes.preflight import preflight
    from tests.test_preflight_node import _ctx, _patch_db, _patch_handlers, _patch_safety, _Spy

    _patch_handlers(monkeypatch)
    entwurf = _Spy(ChatResponse(session_id="bb-1", content="ENTWURF-OK"))
    monkeypatch.setattr(pf_mod, "handle_edit_collection_as_draft", entwurf)
    _patch_db(monkeypatch)
    safety = _patch_safety(monkeypatch, SafetyDecision(risk_level="low", blocked_tools=["x"]))
    out = asyncio.run(preflight(_ctx(aktion.AKTION, collection_id=WURZEL, title="Mathe"),
                                _SESSION))
    assert out.early_response.content == "ENTWURF-OK"
    assert len(entwurf.calls) == 1 and len(safety.calls) == 1


# ── Review U2 (Frontend, Befund 9): die Brücke nur, wenn der Entwurf aktiv ist ──


def test_der_bestandsbaum_sagt_ob_die_bruecke_geht(monkeypatch):
    from boerdi.ui_module import themenbaum

    payload = {"parent": WURZEL, "results": [_knoten(1, "Algebra")]}
    daten = themenbaum.daten_aus(payload, "Mathematik")
    assert b.boerdi(daten)["entwurf_moeglich"] is True
    assert katalog.daten_fehler(katalog.katalog()[THEMENBAUM], daten) == []
    monkeypatch.setattr(schalter, "aktiv", lambda name: name != STRUKTURENTWURF)
    assert "entwurf_moeglich" not in b.boerdi(themenbaum.daten_aus(payload, "Mathematik"))



def test_drittes_review_2_die_bruecke_merkt_keinen_entwurf(monkeypatch, db):
    """Bestandsknoten erreichen die KI erst, wenn die Person den Entwurf zurückschickt — die
    Brücke schreibt deshalb nichts in den Entwurfs-Speicher der Sitzung."""
    from boerdi.ui_module import strukturentwurf_merken as merken

    monkeypatch.setattr(datenquelle, "_rufen", _Rufer())
    _resp, state = _laufen(_req(collection_id=WURZEL, title="Mathematik"))
    assert merken.KEY not in state["entities"]


def test_drittes_review_8_ohne_titel_ein_ersatz_in_der_sprache_der_person(monkeypatch, db):
    from boerdi.i18n import bot_text

    monkeypatch.setattr(datenquelle, "_rufen", _Rufer())
    req = _req(collection_id=WURZEL)
    req.environment.locale = "en"
    resp, _ = _laufen(req)
    assert b.titel(gueltig(resp.ui.ui_bloecke[0].daten)) == bot_text("en",
                                                                     "action.draft.ohneTitel")
    assert b.titel(gueltig(aus_bestand(_payload(), "", ersatz_titel="X"))) == "X"
