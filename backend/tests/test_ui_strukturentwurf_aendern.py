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
    assert anfrage["mode"] == "refine" and anfrage["feedback"] == {"text": "füge Linsen hinzu",
                                                                     "locked": []}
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


# ── Review TE (MAJOR 1/2/3/5, MINOR 1/9) ─────────────────────────────────────────────────────

async def test_review_der_lauf_beschreibt_nicht_alles_neu_und_status_stimmt(monkeypatch):
    from boerdi.services import strukturentwurf_v2
    from boerdi.themenbaum_v2 import verfahren
    from tests.helfer_themenbaum_verfahren import Attrappe

    vorlage = {**VORLAGE, "version": "v3", "beschreibung": "Wurzeltext der Person",
               "knoten": [{**k, "beschreibung": k.get("beschreibung") or f"Text zu {k['titel']}"}
                          for k in VORLAGE["knoten"]]}
    attrappe = Attrappe(interpret_feedback={"changes": [{"op": "add", "title": "Linsen"}],
                                            "questions": []})
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
    erg = await strukturentwurf_v2.aendern(vorlage, "Linsen dazu")
    assert erg.daten is not None, erg.grund
    beschrieben = [u for s, _, u in attrappe.aufrufe if s == "describe_nodes"]
    keys = {k for u in beschrieben for k in __import__("tests.helfer_themenbaum_verfahren",
                                                       fromlist=["x"]).keys_im_paket(u)}
    assert "k1" not in keys and "k2" not in keys          # nur neue / textlose Punkte
    status = {k["titel"]: k.get("status") for k, _ in __import__(
        "boerdi.ui_module.strukturentwurf", fromlist=["x"]).alle(erg.daten["knoten"])}
    assert status["Licht"] == "unchanged" and status["Farben"] == "unchanged"
    assert status["Linsen"] is None                        # neu
    assert erg.daten["beschreibung"] == "Wurzeltext der Person"
    assert erg.daten.get("version") == "v4"
    assert "Beschreibung liegt vor" not in repr(erg.daten)


async def test_review_verborgene_punkte_gehen_gesperrt_und_ohne_titel(v2_ruf, monkeypatch):
    from boerdi.ui_module import strukturentwurf_text as st

    gesehen, antwort = v2_ruf
    monkeypatch.setattr(st, "sichtbare_ids", lambda _d, *a: {"k1"})
    antwort["wert"] = _antwort([
        {"key": "k1", "title": "Licht", "subcollections": [
            {"key": "k1-1", "title": "Punkt 1"}, {"key": "k1-2", "title": "Punkt 2"}]},
        {"key": "k2", "title": "Punkt 3"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    anfrage = repr(gesehen["anfrage"])
    assert "Quellen" not in anfrage and "Farben" not in anfrage and "Ausbreitung" not in anfrage
    assert set(gesehen["anfrage"]["feedback"]["locked"]) == {"k1-1", "k1-2", "k2"}
    assert gesehen["anfrage"]["topic"] == "Optik"
    titel = [k["titel"] for k, _ in __import__("boerdi.ui_module.strukturentwurf",
                                                fromlist=["x"]).alle(erg.block.daten["knoten"])]
    assert titel == ["Licht", "Quellen", "Ausbreitung", "Farben"]


async def test_review_gedeckelte_und_abgelehnte_aenderungen_sagt_die_quittung(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort(
        [{"key": "k1", "title": "Licht"}, {"key": "k2", "title": "Farben"}],
        changes=[{"op": "add", "title": "Linsen", "from": "feedback_text"},
                 {"op": "rename", "key": "k2", "title": "Farben", "from": "feedback_text"}],
        warnings=[{"code": "CHANGE_REJECTED", "message": "Titel X"},
                  {"code": "LIMIT_DEPTH", "message": "y"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "Linsen dazu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert "add: Linsen" not in erg.text and "rename: Farben" in erg.text
    assert "CHANGE_REJECTED" in erg.text and "LIMIT_DEPTH" in erg.text and "Titel X" not in erg.text


async def test_review_rahmen_und_dokumentfelder_bleiben(v2_ruf):
    _, antwort = v2_ruf
    vorlage = {**VORLAGE, "rahmen": {"rolle_uri": [
        "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"]},
        "knoten": [{**VORLAGE["knoten"][0], "fundstelle": "S. 3", "abschnitte": ["a1"]},
                   {**VORLAGE["knoten"][1], "ausstehend": True}]}
    antwort["wert"] = _antwort([{"key": "k1", "title": "Licht"}, {"key": "k2", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=vorlage))
    licht, farben = erg.block.daten["knoten"]
    assert licht["fundstelle"] == "S. 3" and licht["abschnitte"] == ["a1"]
    assert farben.get("ausstehend") is True


def test_review_merken_behaelt_rahmen_version_und_beschreibung():
    from boerdi.ui_module import strukturentwurf_merken as merken

    assert {"rahmen", "version", "beschreibung"} <= set(merken._FELDER)
