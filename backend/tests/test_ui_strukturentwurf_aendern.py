"""Plan 2026-12-15, TE-6 (RE-14): den Strukturentwurf per Text ändern — über das Verfahren v2.

``ui_strukturentwurf`` mit ``vorlage: true`` und ``aendern``. Beschreibungen und Schlagworte der
Person gehen an kein Modell; Rückfragen des Verfahrens erreichen die KI. Mit ``TOPIC_TREE_DRIVER``
≠ ``classic`` baut v2 auch neue Entwürfe zu einem Thema.
"""

from __future__ import annotations

from typing import Any

import pytest

from boerdi.services import strukturentwurf_dienst as dienst
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import treiber
from boerdi.ui_module import aufruf
from boerdi.ui_module.namen import STRUKTURENTWURF

VORLAGE = {
    "titel": "Optik", "quelle": "ki", "thema": "Optik", "uebernommen": False, "bearbeitet": True,
    "knoten": [
        {"id": "k1", "titel": "Licht", "beschreibung": "Meine geheime Notiz",
         "keywords": ["privat"], "kinder": [{"id": "k1-1", "titel": "Quellen"},
                                            {"id": "k1-2", "titel": "Ausbreitung"}]},
        {"id": "k2", "titel": "Farben"},
    ],
}


def _antwort(collection: list[dict[str, Any]], **mehr: Any) -> dict[str, Any]:
    return {"metadata": {"title": "Optik", "generation": {"frame": {}}},
            "collection": collection, "unassigned": [], **mehr}


@pytest.fixture
def v2_ruf(monkeypatch):
    gesehen: dict[str, Any] = {}
    antwort: dict[str, Any] = {"wert": _antwort([
        {"key": "k1", "title": "Licht", "status": "unchanged", "subcollections": [
            {"key": "k1-1", "title": "Quellen"}, {"key": "k1-2", "title": "Ausbreitung"}]},
        {"key": "k2", "title": "Farben", "status": "unchanged"},
        {"key": "k-linsen", "title": "Linsen", "status": "new"},
    ], changes=[{"op": "add", "title": "Linsen", "from": "feedback"}],
        questions=[{"text": "Auch Brillen?", "options": ["Ja", "Nein"]}])}

    async def attrappe(anfrage, *, treiber=None, llm=None, frist_s=0, transport=None):
        gesehen.update(anfrage=anfrage, treiber=treiber)
        if isinstance(antwort["wert"], Exception):
            raise antwort["wert"]
        return antwort["wert"]

    monkeypatch.setattr(treiber, "erzeuge_baum", attrappe)
    return gesehen, antwort


@pytest.fixture
def kein_klassischer(monkeypatch):
    async def nie(*_a, **_k):
        raise AssertionError("der bisherige Dienst darf hier nicht laufen")

    monkeypatch.setattr(dienst, "erzeugen", nie)


async def test_aendern_geht_als_refine_und_ergibt_einen_block(v2_ruf, kein_klassischer):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge  Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    anfrage = gesehen["anfrage"]
    assert anfrage["mode"] == "refine" and anfrage["feedback"] == {"text": "füge Linsen hinzu"}
    assert [k["key"] for k in anfrage["current_tree"]["collection"]] == ["k1", "k2"]
    assert gesehen["treiber"] == "local"                 # Vorgabe classic → Ändern lokal
    assert erg.block is not None
    titel = [k["titel"] for k in erg.block.daten["knoten"]]
    assert titel == ["Licht", "Farben", "Linsen"]
    assert erg.block.daten["quelle"] == "ki" and erg.block.daten["thema"] == "Optik"
    assert "Linsen" in erg.text and "Auch Brillen?" in erg.text and "Ja | Nein" in erg.text


async def test_beschreibungen_und_schlagworte_der_person_gehen_an_kein_modell(v2_ruf):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert "geheime Notiz" not in repr(gesehen["anfrage"]) and "privat" not in repr(
        gesehen["anfrage"])
    licht = erg.block.daten["knoten"][0]
    assert licht["beschreibung"] == "Meine geheime Notiz" and licht["keywords"] == ["privat"]


async def test_ohne_describe_bleibt_der_text_der_person(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([
        {"key": "k1", "title": "Licht", "properties": {"cm:description": ["Von selbst"]}},
        {"key": "k2", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block.daten["knoten"][0]["beschreibung"] == "Meine geheime Notiz"


async def test_eine_neue_beschreibung_des_verfahrens_gilt(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([
        {"key": "k1", "title": "Licht", "status": "changed",
         "properties": {"cm:description": ["Neu beschrieben"]}},
        {"key": "k2", "title": "Farben"}], changes=[{"op": "describe", "key": "k1",
                                                    "from": "feedback_text"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "beschreibe Licht neu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block.daten["knoten"][0]["beschreibung"] == "Neu beschrieben"


@pytest.mark.parametrize("args", [
    {"thema": "Optik", "aendern": "x"},
    {"thema": "Optik", "vorlage": True, "aendern": "x", "vertiefen": ["Licht"]},
])
async def test_aendern_braucht_eine_vorlage_und_steht_allein(v2_ruf, args):
    erg = await aufruf.asynchron(STRUKTURENTWURF, args, aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is None and erg.outcome.error == "argumente" and "anfrage" not in v2_ruf[0]


async def test_scheitert_das_verfahren_bleibt_es_ehrlich(v2_ruf):
    from boerdi.themenbaum_v2.verfahren import VerfahrenFehler

    v2_ruf[1]["wert"] = VerfahrenFehler("LLM_UNAVAILABLE", "x")
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is None and erg.outcome.error == "fehler"


async def test_ein_unbrauchbarer_baum_ergibt_keinen_block(v2_ruf):
    v2_ruf[1]["wert"] = _antwort([{"key": "a b", "title": "x"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is None and erg.outcome.error == "abweichung"


# ── neue Entwürfe zu einem Thema ─────────────────────────────────────────────────────────────

@pytest.fixture
def treiber_local(monkeypatch):
    monkeypatch.setenv("TOPIC_TREE_DRIVER", "local")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def test_mit_v2_baut_das_verfahren_den_entwurf_zum_thema(v2_ruf, kein_klassischer,
                                                               treiber_local):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "fach": "Physik",
                                                   "anzahl_oben": 8, "tiefe": 3},
                                 aufruf.Umgebung(vorgaben="Regeln der Redaktion"))
    anfrage = gesehen["anfrage"]
    assert anfrage["mode"] == "create" and anfrage["use_case"] == "topic"
    assert anfrage["shape"] == {"depth": 3, "main_topics": {"max": 8}}
    assert "Regeln der Redaktion" in anfrage["hints"]["context"]
    assert anfrage["frame"]["discipline_uri"]            # Physik → URI
    assert erg.block is not None and erg.block.daten["quelle"] == "ki"


async def test_ohne_v2_bleibt_der_bisherige_dienst(monkeypatch, v2_ruf):
    gerufen = []

    async def klassisch(auftrag, **_k):
        gerufen.append(auftrag)
        return dienst.Erzeugt({"titel": "Optik", "quelle": "ki",
                               "knoten": [{"id": "k1", "titel": "Licht"}]})

    monkeypatch.setattr(dienst, "erzeugen", klassisch)
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, aufruf.Umgebung())
    assert gerufen and "anfrage" not in v2_ruf[0] and erg.block is not None


# ── Durchlauf mit dem lokalen Verfahren (Attrappe statt Modell) ─────────────────────────────

async def test_durchlauf_lokal_mit_materialien(monkeypatch):
    from boerdi.services import strukturentwurf_v2
    from boerdi.themenbaum_v2 import verfahren
    from tests.helfer_themenbaum_verfahren import Attrappe

    node = "0b3c1d2e-1111-2222-3333-444455556666"
    vorlage = {**VORLAGE, "knoten": [
        {**VORLAGE["knoten"][0], "inhalte": [{"i": 0, "name": "a.pdf", "node_id": node}]},
        VORLAGE["knoten"][1]]}
    deutung = {"changes": [{"op": "rename", "key": "k2", "title": "Farbenlehre"},
                           {"op": "add", "title": "Linsen"}], "questions": []}
    attrappe = Attrappe(interpret_feedback=deutung)
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
    erg = await strukturentwurf_v2.aendern(vorlage, "Farben heißt Farbenlehre, Linsen dazu")
    assert erg.daten is not None, erg.grund
    titel = [k["titel"] for k in erg.daten["knoten"]]
    assert "Farbenlehre" in titel and "Linsen" in titel
    licht = erg.daten["knoten"][0]
    assert licht["inhalte"] == [{"i": 0, "name": "a.pdf", "node_id": node}]
    assert licht["beschreibung"] == "Meine geheime Notiz"
    prompts = " ".join(u for _, _, u in attrappe.aufrufe)
    assert "geheime Notiz" not in prompts and "privat" not in prompts
