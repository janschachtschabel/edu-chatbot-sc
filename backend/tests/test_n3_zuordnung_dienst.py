"""Paket N3: die Zuordnung im Dienst ``ui_strukturentwurf`` (``aus_inhalten``), im Format des
Moduls (Eingabe und Antwort), beim Speichern, Merken und Übernehmen."""

from __future__ import annotations

import asyncio

from boerdi.services import strukturentwurf_dienst
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import antwort_fehler, daten_fehler, katalog
from tests import zuordnung_beispiel as bsp
from tests._entwurf import alt

_NODE = "22222222-2222-4222-8222-222222222222"


def _gruppen(_user: str) -> dict:
    return {"order": "Themen", "levels": ["Gruppe"], "description": "Aus den Materialien.",
            "groups": [{"title": t, "shorttitle": t, "description": f"{t} kurz.",
                        "keywords": [t]} for t in ("Vulkane", "Klima")]}


def _zwei_zum_ersten(user: str) -> dict:
    """``assign_contents``: nur die ersten zwei Materialien an den ersten Punkt, der Rest bleibt
    ohne Ort (→ ``nicht_zugeordnet``)."""
    from tests.helfer_themenbaum_verfahren import baum_keys, ids_im_paket

    erster = baum_keys(user)[0]
    return {"items": [{"id": i, "nodes": [{"key": erster, "confidence": 0.9}]}
                      for i in ids_im_paket(user)[:2]]}


def _vorbereiten(monkeypatch):
    """TV-4: der Dienst erzeugt über das Verfahren v2 (lokal) — mit der LLM-Attrappe; die
    Zuordnung macht das Verfahren (``assign_contents``), keine Einbettung mehr."""
    from boerdi.settings import get_settings
    from boerdi.themenbaum_v2 import verfahren
    from boerdi.ui_module import dienst
    from tests.helfer_themenbaum_verfahren import Attrappe

    async def moderieren(_text, **_k):
        return {"flagged": False}

    monkeypatch.delenv("TOPIC_TREE_DRIVER", raising=False)
    get_settings.cache_clear()
    attrappe = Attrappe(group_contents=_gruppen, assign_contents=_zwei_zum_ersten)
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
    monkeypatch.setattr(dienst, "_moderation", lambda *_a, **_k: moderieren)
    return dienst


def _rufe(dienst, teile: dict, args: dict | None = None):
    async def lese(name):
        return teile.get(name)

    return asyncio.run(dienst._strukturentwurf(
        katalog()["ui_strukturentwurf"], args or {"thema": "Erdkunde", "aus_inhalten": True},
        Umgebung(teile=lese)))


def _erste_inhalte(daten: dict) -> list[dict]:
    daten = alt(daten) if "collection" in daten else daten          # TV-3: Baum v2
    return next(k["inhalte"] for k, _ in se.alle(daten["knoten"]) if k.get("inhalte"))


def test_der_entwurf_traegt_inhalte_mit_node_id_und_nicht_zugeordnet(monkeypatch):
    dienst = _vorbereiten(monkeypatch)
    erg = _rufe(dienst, {"metadaten": bsp.teil(mit_node_ids=True)})
    assert erg.block is not None, erg.text
    daten = alt(erg.block.daten)
    inhalte = _erste_inhalte(daten)
    assert [e["name"] for e in inhalte] == [
        "Aufbau eines Schichtvulkans", "Der Ausbruch des Vesuv 79 n. Chr."]
    assert inhalte[0]["node_id"] == "00000000-0000-4000-8000-000000000000"
    # was das Verfahren nicht einsortiert, ist nicht zugeordnet — kein Fehler
    assert len(daten["nicht_zugeordnet"]) == 14 and daten["quelle_block"] == "blockbsp01"
    assert daten_fehler(katalog()["ui_strukturentwurf"], daten) == []


def test_lokal_kommt_die_node_id_aus_der_gebundenen_ablage(monkeypatch):
    dienst = _vorbereiten(monkeypatch)
    ablage = {"block_id": "blockbsp01", "inhalte": [
        {"i": 0, "stand": "stored", "node_id": _NODE}]}
    erg = _rufe(dienst, {"metadaten": bsp.teil(), "struktur": {"block_id": "blockbsp01"},
                         "ablage": ablage})
    erster = _erste_inhalte(erg.block.daten)[0]
    assert erster.pop("konfidenz") == 0.9        # TV-4: die Sicherheit des Verfahrens
    assert erster == {"i": 0, "name": "Aufbau eines Schichtvulkans", "node_id": _NODE}
    # eine Ablage aus einem anderen Feld zählt nicht
    erg = _rufe(dienst, {"metadaten": bsp.teil(), "struktur": {"block_id": "anderes01"},
                         "ablage": {**ablage, "block_id": "anderes01"}})
    assert "node_id" not in _erste_inhalte(erg.block.daten)[0]


def test_ohne_aus_inhalten_keine_zuordnung(monkeypatch):
    from tests.helfer_strukturentwurf_v2 import einsetzen

    dienst = _vorbereiten(monkeypatch)
    attrappe = einsetzen(monkeypatch)
    erg = _rufe(dienst, {"metadaten": bsp.teil()}, {"thema": "Erdkunde"})
    assert "items" not in attrappe.anfrage            # ungebundene Materialien gehen nicht ein
    assert "inhalte" not in alt(erg.block.daten)["knoten"][0]
    assert "nicht_zugeordnet" not in alt(erg.block.daten)


def _entwurf_mit_rest() -> dict:
    return {"titel": "E", "quelle": "ki", "quelle_block": "blockbsp01",
            "knoten": [{"id": "k1", "titel": "Vulkane",
                        "inhalte": [{"i": 0, "name": "A", "node_id": _NODE}]}],
            "nicht_zugeordnet": [{"i": 3, "name": "Bruch\nrechnung", "node_id": _NODE}]}


def test_die_antwort_darf_nicht_zugeordnet_zurueckschicken():
    antwort = {**_entwurf_mit_rest(), "uebernommen": True, "bearbeitet": False}
    antwort["nicht_zugeordnet"][0]["name"] = "Bruchrechnung"
    assert antwort_fehler(katalog()["ui_strukturentwurf"], antwort) == []


def test_node_ids_auch_der_nicht_zugeordneten_nur_vom_server():
    neu = se.mit_knoten_ids(_entwurf_mit_rest(), {3: "33333333-3333-4333-8333-333333333333"})
    assert neu["nicht_zugeordnet"][0]["node_id"] == "33333333-3333-4333-8333-333333333333"
    assert "node_id" not in neu["knoten"][0]["inhalte"][0]
    assert se.knoten_ids_im_entwurf(_entwurf_mit_rest()) == {0: _NODE, 3: _NODE}
    assert se.hat_inhalte({"knoten": [{"id": "k", "titel": "t"}],
                           "nicht_zugeordnet": [{"i": 1, "name": "x"}]})
    assert not se.hat_inhalte({"knoten": [{"id": "k", "titel": "t"}]})


def test_kuratieren_texte_und_grenzen_kennen_nicht_zugeordnet(monkeypatch):
    assert "nicht_zugeordnet" not in se.ohne_inhalte(_entwurf_mit_rest())
    assert se.normalisiert(_entwurf_mit_rest())["nicht_zugeordnet"][0]["name"] == "Bruch rechnung"
    monkeypatch.setattr(se, "HOECHSTENS_INHALTE", 1)
    assert any("2 Inhalte" in f for f in se.fehler(_entwurf_mit_rest()))


def test_merken_behaelt_nicht_zugeordnet_und_kuerzt_es_mit(monkeypatch):
    from boerdi.ui_module import strukturentwurf_merken as merken

    entities: dict = {}
    merken._merken(entities, _entwurf_mit_rest())
    assert alt(entities[merken.KEY]["daten"])["nicht_zugeordnet"][0]["i"] == 3
    monkeypatch.setattr(merken, "HOECHSTENS_ZEICHEN", 10)
    merken._merken(entities, _entwurf_mit_rest())
    assert "nicht_zugeordnet" not in alt(entities[merken.KEY]["daten"])


def test_vertiefen_einer_vorlage_behaelt_die_zuordnung():
    async def llm(_n, *_a):
        return {"knoten": [{"titel": "Neu A"}, {"titel": "Neu B"}]}

    vorlage = _entwurf_mit_rest()
    erzeugt = asyncio.run(strukturentwurf_dienst.erzeugen(
        strukturentwurf_dienst.Auftrag(thema="E", tiefe=2), llm=llm,
        frist_ende=asyncio.new_event_loop().time() + 600, vorlage=vorlage))
    assert erzeugt.daten["nicht_zugeordnet"] == vorlage["nicht_zugeordnet"]
    assert erzeugt.daten["knoten"][0]["inhalte"] == vorlage["knoten"][0]["inhalte"]


def test_anlegen_der_sammlungen_behaelt_inhalte_mit_node_id():
    from boerdi.ui_module.strukturentwurf_bestand import mit_kennungen

    wlo = "44444444-4444-4444-8444-444444444444"
    neu = alt(mit_kennungen(_entwurf_mit_rest(), {"nodes": [
        {"path": "Vulkane", "nodeId": wlo, "status": "created"}]}))
    assert neu["knoten"][0]["wlo_id"] == wlo
    assert neu["knoten"][0]["inhalte"] == [{"i": 0, "name": "A", "node_id": _NODE}]
    assert neu["nicht_zugeordnet"][0]["node_id"] == _NODE
