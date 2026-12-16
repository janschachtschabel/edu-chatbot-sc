"""Plan 2026-12-15, TE-6 (RE-14): den Strukturentwurf per Text ändern — über das Verfahren v2.

``ui_strukturentwurf`` mit ``vorlage: true`` und ``aendern``. Beschreibungen und Schlagworte der
Person gehen an kein Modell; Rückfragen des Verfahrens erreichen die KI. Seit TV-4 baut v2 jeden
Entwurf (``TOPIC_TREE_DRIVER`` nur noch ``local``/``generator``).
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, treiber, vokabular
from boerdi.ui_module import aufruf
from boerdi.ui_module.namen import STRUKTURENTWURF
from tests.helfer_baum import gueltig, kurzform, punkt, titel_oben

#: Die Vorlage in Kurzform (``helfer_baum.kurzform``); :data:`VORLAGE` ist der Baum v2 dazu.
_ROH = {
    "titel": "Optik", "quelle": "ki", "thema": "Optik", "uebernommen": False, "bearbeitet": True,
    "knoten": [
        {"id": "k1", "titel": "Licht", "beschreibung": "Meine geheime Notiz",
         "keywords": ["privat"], "kinder": [{"id": "k1-1", "titel": "Quellen"},
                                            {"id": "k1-2", "titel": "Ausbreitung"}]},
        {"id": "k2", "titel": "Farben"},
    ],
}
VORLAGE = kurzform(_ROH)


def _rahmen(baum: dict[str, Any], feld: str, uri: str) -> dict[str, Any]:
    """Ein Rahmenwert (``generation.frame``), wirksam an jedem Punkt (wie ``finalize``)."""
    baum["metadata"]["generation"]["frame"][b.FRAME[feld]] = [uri]
    for p in b.punkte(baum):
        p.knoten.setdefault("properties", {})[b.PROPERTY[feld]] = [uri]
    return baum


_KINDER = [{"key": "p2", "title": "Quellen"}, {"key": "p3", "title": "Ausbreitung"}]


def _antwort(collection: list[dict[str, Any]], **mehr: Any) -> dict[str, Any]:
    return {"metadata": {"title": "Optik", "generation": {"frame": {}}},
            "collection": collection, "unassigned": [], **mehr}


@pytest.fixture
def v2_ruf(monkeypatch):
    gesehen: dict[str, Any] = {}
    antwort: dict[str, Any] = {"wert": _antwort([
        {"key": "p1", "title": "Licht", "status": "unchanged", "subcollections": [
            {"key": "p2", "title": "Quellen"}, {"key": "p3", "title": "Ausbreitung"}]},
        {"key": "p4", "title": "Farben", "status": "unchanged"},
        {"key": "k-linsen", "title": "Linsen", "status": "new"},
    ], changes=[{"op": "add", "title": "Linsen", "from": "feedback"}],
        questions=[{"text": "Auch Brillen?", "options": ["Ja", "Nein"]}])}

    async def attrappe(anfrage, *, treiber=None, llm=None, frist_s=0, transport=None,
                       vorgaben="", usage_acc=None, phase=None):
        gesehen.update(anfrage=anfrage, treiber=treiber, vorgaben=vorgaben)
        if isinstance(antwort["wert"], Exception):
            raise antwort["wert"]
        return copy.deepcopy(antwort["wert"])           # die Umwandlung ändert die Antwort

    monkeypatch.setattr(treiber, "erzeuge_baum", attrappe)
    return gesehen, antwort


async def test_aendern_geht_als_refine_und_ergibt_einen_block(v2_ruf):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge  Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    anfrage = gesehen["anfrage"]
    assert anfrage["mode"] == "refine" and anfrage["feedback"] == {"text": "füge Linsen hinzu",
                                                                     "locked": []}
    # Kennungen gehen als Ersatz hinaus (Nach-Review TE, MINOR 3)
    assert [k["key"] for k in anfrage["current_tree"]["collection"]] == ["p1", "p4"]
    assert "k1" not in repr(anfrage["current_tree"]) and "k2" not in repr(anfrage["current_tree"])
    assert gesehen["treiber"] == "local"                 # Vorgabe (TV-4)
    assert erg.block is not None
    daten = gueltig(erg.block.daten)
    assert titel_oben(daten) == ["Licht", "Farben", "Linsen"]
    assert b.quelle(daten) == "ki" and b.boerdi(daten)["thema"] == "Optik"
    assert "Linsen" in erg.text and "Auch Brillen?" in erg.text and "Ja | Nein" in erg.text


async def test_beschreibungen_und_schlagworte_der_person_gehen_an_kein_modell(v2_ruf):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert "geheime Notiz" not in repr(gesehen["anfrage"]) and "privat" not in repr(
        gesehen["anfrage"])
    licht = b.oben(gueltig(erg.block.daten))[0]
    assert licht.beschreibung == "Meine geheime Notiz" and licht.schlagworte == ["privat"]


async def test_ohne_describe_bleibt_der_text_der_person(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([
        {"key": "p1", "title": "Licht", "properties": {"cm:description": ["Von selbst"]},
         "subcollections": _KINDER},
        {"key": "p4", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "füge Linsen hinzu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert b.oben(gueltig(erg.block.daten))[0].beschreibung == "Meine geheime Notiz"


async def test_eine_neue_beschreibung_des_verfahrens_gilt(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([
        {"key": "p1", "title": "Licht", "status": "changed",
         "properties": {"cm:description": ["Neu beschrieben"]}, "subcollections": _KINDER},
        {"key": "p4", "title": "Farben"}], changes=[{"op": "describe", "key": "p1",
                                                    "from": "feedback_text"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "beschreibe Licht neu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert b.oben(gueltig(erg.block.daten))[0].beschreibung == "Neu beschrieben"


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


async def test_mit_v2_baut_das_verfahren_den_entwurf_zum_thema(v2_ruf,
                                                               treiber_local):
    gesehen, _ = v2_ruf
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "fach": "Physik",
                                                   "anzahl_oben": 8, "tiefe": 3},
                                 aufruf.Umgebung(vorgaben="Regeln der Redaktion"))
    anfrage = gesehen["anfrage"]
    assert anfrage["mode"] == "create" and anfrage["use_case"] == "topic"
    assert anfrage["shape"] == {"depth": 3, "main_topics": {"max": 8}}
    # TV-1: die Vorgaben gehen an den Treiber (lokal Systemteil), nicht in die Hinweise
    assert gesehen["vorgaben"] == "Regeln der Redaktion"
    assert "Regeln der Redaktion" not in str(anfrage["hints"].get("context"))
    assert anfrage["frame"]["discipline_uri"]            # Physik → URI
    assert erg.block is not None and b.quelle(gueltig(erg.block.daten)) == "ki"


async def test_auch_ohne_gesetzten_treiber_baut_das_verfahren(monkeypatch, v2_ruf):
    """TV-4 (NV-4): ``classic`` gibt es nicht mehr — ohne Einstellung baut ``local``; ein alter
    Wert ``classic`` gilt als ``local`` (den bisherigen Dienst gibt es seit TV-6 nicht mehr)."""
    for wert in (None, "classic"):
        if wert is None:
            monkeypatch.delenv("TOPIC_TREE_DRIVER", raising=False)
        else:
            monkeypatch.setenv("TOPIC_TREE_DRIVER", wert)
        get_settings.cache_clear()
        erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, aufruf.Umgebung())
        assert v2_ruf[0]["treiber"] == "local" and erg.block is not None
    get_settings.cache_clear()


# ── Durchlauf mit dem lokalen Verfahren (Attrappe statt Modell) ─────────────────────────────

async def test_durchlauf_lokal_mit_materialien(monkeypatch):
    from boerdi.services import strukturentwurf_v2
    from boerdi.themenbaum_v2 import verfahren
    from tests.helfer_themenbaum_verfahren import Attrappe

    node = "0b3c1d2e-1111-2222-3333-444455556666"
    vorlage = kurzform({**_ROH, "knoten": [
        {**_ROH["knoten"][0], "inhalte": [{"i": 0, "name": "a.pdf", "node_id": node}]},
        _ROH["knoten"][1]]})
    deutung = {"changes": [{"op": "rename", "key": "p4", "title": "Farbenlehre"},
                           {"op": "add", "title": "Linsen"}], "questions": []}
    attrappe = Attrappe(interpret_feedback=deutung)
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
    erg = await strukturentwurf_v2.aendern(vorlage, "Farben heißt Farbenlehre, Linsen dazu")
    assert erg.daten is not None, erg.grund
    daten = gueltig(erg.daten)
    titel = titel_oben(daten)
    assert "Farbenlehre" in titel and "Linsen" in titel
    licht = b.oben(daten)[0]
    assert b.inhalte(daten, licht.verweise) == [{"i": 0, "name": "a.pdf", "node_id": node}]
    assert licht.beschreibung == "Meine geheime Notiz"
    prompts = " ".join(u for _, _, u in attrappe.aufrufe)
    assert "geheime Notiz" not in prompts and "privat" not in prompts


# ── Review TE (MAJOR 1/2/3/5, MINOR 1/9) ─────────────────────────────────────────────────────

async def test_review_der_lauf_beschreibt_nicht_alles_neu_und_status_stimmt(monkeypatch):
    from boerdi.services import strukturentwurf_v2
    from boerdi.themenbaum_v2 import verfahren
    from tests.helfer_themenbaum_verfahren import Attrappe

    vorlage = kurzform({**_ROH, "beschreibung": "Wurzeltext der Person",
                        "knoten": [{**k, "beschreibung": k.get("beschreibung")
                                    or f"Text zu {k['titel']}"} for k in _ROH["knoten"]]})
    vorlage["metadata"]["version"] = "v3"
    attrappe = Attrappe(interpret_feedback={"changes": [{"op": "add", "title": "Linsen"}],
                                            "questions": []})
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
    erg = await strukturentwurf_v2.aendern(vorlage, "Linsen dazu")
    assert erg.daten is not None, erg.grund
    beschrieben = [u for s, _, u in attrappe.aufrufe if s == "describe_nodes"]
    keys = {k for u in beschrieben for k in __import__("tests.helfer_themenbaum_verfahren",
                                                       fromlist=["x"]).keys_im_paket(u)}
    assert "p1" not in keys and "p4" not in keys          # nur neue / textlose Punkte
    daten = gueltig(erg.daten)
    status = {p.titel: p.status for p in b.punkte(daten)}
    assert status["Licht"] == "unchanged" and status["Farben"] == "unchanged"
    assert status["Linsen"] == "new"                       # neu
    assert b.beschreibung(daten) == "Wurzeltext der Person"
    assert daten["metadata"].get("version") == "v4"
    assert "Beschreibung liegt vor" not in repr(erg.daten)


async def test_review_verborgene_punkte_gehen_gesperrt_und_ohne_titel(v2_ruf, monkeypatch):
    from boerdi.ui_module import strukturentwurf_text as st

    gesehen, antwort = v2_ruf
    monkeypatch.setattr(st, "sichtbare_ids", lambda _d, *a: {"k1"})
    antwort["wert"] = _antwort([
        {"key": "p1", "title": "Licht", "subcollections": [
            {"key": "p2", "title": "Punkt 1"}, {"key": "p3", "title": "Punkt 2"}]},
        {"key": "p4", "title": "Punkt 3"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    anfrage = repr(gesehen["anfrage"])
    assert "Quellen" not in anfrage and "Farben" not in anfrage and "Ausbreitung" not in anfrage
    assert set(gesehen["anfrage"]["feedback"]["locked"]) == {"p2", "p3", "p4"}
    assert gesehen["anfrage"]["topic"] == "Optik"
    titel = [p.titel for p in b.punkte(gueltig(erg.block.daten))]
    assert titel == ["Licht", "Quellen", "Ausbreitung", "Farben"]


async def test_review_gedeckelte_und_abgelehnte_aenderungen_sagt_die_quittung(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort(
        [{"key": "p1", "title": "Licht", "subcollections": _KINDER},
         {"key": "p4", "title": "Farben"}],
        changes=[{"op": "add", "title": "Linsen", "from": "feedback_text"},
                 {"op": "rename", "key": "p4", "title": "Farben", "from": "feedback_text"}],
        warnings=[{"code": "CHANGE_REJECTED", "message": "Titel X"},
                  {"code": "LIMIT_DEPTH", "message": "y"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "Linsen dazu"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert "add: Linsen" not in erg.text and "rename: Farben" in erg.text
    assert "CHANGE_REJECTED" in erg.text and "LIMIT_DEPTH" in erg.text and "Titel X" not in erg.text


async def test_review_rahmen_und_dokumentfelder_bleiben(v2_ruf):
    _, antwort = v2_ruf
    vorlage = _rahmen(kurzform(_ROH), "rolle",
                      "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher")
    baum_bau.knoten_extra(vorlage, "k1", "fundstelle", "S. 3")
    baum_bau.knoten_extra(vorlage, "k1", "abschnitte", ["a1"])
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER},
                                {"key": "p4", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=vorlage))
    daten = gueltig(erg.block.daten)
    licht, farben = b.oben(daten)
    assert licht.extras.get("fundstelle") == "S. 3" and licht.extras.get("abschnitte") == ["a1"]
    # TV-7: der Rahmen „Rolle“ bleibt — im Rahmen und wirksam an jedem Punkt
    lehrer = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"
    assert b.rahmen(daten)["rolle"] == [lehrer]
    assert all(p.uris("rolle") == [lehrer] for p in b.punkte(daten))
    assert farben.extras.get("ausstehend") is None


def test_review_merken_behaelt_rahmen_version_und_beschreibung():
    # TV-3: gemerkt wird der ganze Baum v2 — Rahmen, Version und Beschreibung inklusive
    from boerdi.ui_module import strukturentwurf_merken as merken

    entities: dict[str, Any] = {}
    vorlage = _rahmen(kurzform({**_ROH, "beschreibung": "Wurzeltext"}), "fach",
                      vokabular.uri_fuer("fach", "Physik"))
    vorlage["metadata"]["version"] = "v3"
    merken._merken(entities, vorlage)
    gemerkt = merken.vorlage(entities)
    assert b.rahmen(gemerkt)["fach"] and b.beschreibung(gemerkt) == "Wurzeltext"
    assert gemerkt["metadata"]["version"] == "v3"


# ── Nach-Review TE (MAJOR 1, MINOR 1–3, NIT 1) ───────────────────────────────────────────────

async def test_nach_review_ein_ohne_aenderung_verlorener_punkt_ist_eine_abweichung(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht",
                                 "subcollections": [{"key": "p2", "title": "Quellen"}]},
                                {"key": "p4", "title": "Farben"}],
                               warnings=[{"code": "LIMIT_NODES", "message": "x"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is None and erg.outcome.error == "abweichung"


async def test_nach_review_entfernen_und_teilen_erklaeren_das_fehlen(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort(
        [{"key": "p1", "title": "Licht"},
         {"key": "k-f1", "title": "Farben eins"}, {"key": "k-f2", "title": "Farben zwei"}],
        changes=[{"op": "remove", "key": "p2", "from": "feedback_text"},
                 {"op": "remove", "key": "p3", "from": "feedback_text"},
                 {"op": "split", "key": "p4", "from": "feedback_text"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is not None
    assert "split: k2" in erg.text and "remove: k1-1" in erg.text


async def test_nach_review_status_gegen_die_angeglichene_vorlage_und_vorschlaege(v2_ruf):
    _, antwort = v2_ruf
    vorlage = _rahmen(kurzform(_ROH), "fach", vokabular.uri_fuer("fach", "Physik"))
    punkt(vorlage, "k2").knoten.update(status="suggested", confidence=0.4)
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER},
                                {"key": "p4", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=vorlage))
    licht, farben = b.oben(gueltig(erg.block.daten))
    assert licht.status == "unchanged"
    assert farben.status == "suggested" and farben.knoten.get("confidence") == 0.4


async def test_nach_review_neue_kennung_gleich_einer_alten_bekommt_einen_zusatz(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER},
                                {"key": "p4", "title": "Farben"},
                                {"key": "k2", "title": "Linsen"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    ids = [p.key for p in b.oben(gueltig(erg.block.daten))]
    assert ids == ["k1", "k2", "k2-n1"]


async def test_nach_review_eine_beschreibung_wie_der_platzhalter_bleibt(v2_ruf):
    _, antwort = v2_ruf
    vorlage = kurzform({**_ROH, "knoten": [{**_ROH["knoten"][0],
                                            "beschreibung": "Beschreibung liegt vor."},
                                           _ROH["knoten"][1]]})
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER},
                                {"key": "p4", "title": "Farben"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=vorlage))
    assert b.oben(gueltig(erg.block.daten))[0].beschreibung == "Beschreibung liegt vor."


async def test_drittes_review_ein_merge_erklaert_den_ast_des_behaltenen_punkts_nicht(v2_ruf):
    _, antwort = v2_ruf
    # k1 (p1) nimmt k2 (p4) auf; die Kinder von k1 fehlen ohne eigene Änderung → verloren
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht"}],
                               changes=[{"op": "merge", "keys": ["p1", "p4"],
                                         "from": "feedback_text"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert erg.block is None and erg.outcome.error == "abweichung"


async def test_drittes_review_ein_merge_mit_erhaltenen_kindern_gilt(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER}],
                               changes=[{"op": "merge", "keys": ["p1", "p4"],
                                         "from": "feedback_text"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert [p.key for p in b.oben(gueltig(erg.block.daten))] == ["k1"]


async def test_drittes_review_der_zusatz_trifft_keine_kennung_der_antwort(v2_ruf):
    _, antwort = v2_ruf
    antwort["wert"] = _antwort([{"key": "p1", "title": "Licht", "subcollections": _KINDER},
                                {"key": "p4", "title": "Farben"},
                                {"key": "k2-n1", "title": "Prismen"},
                                {"key": "k2", "title": "Linsen"}])
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "x"},
                                 aufruf.Umgebung(vorlage=VORLAGE))
    assert [p.key for p in b.oben(gueltig(erg.block.daten))] == ["k1", "k2", "k2-n1", "k2-n2"]
