"""TE-5: refine — die 8 Ops, Freitext → Ops, gesperrte Äste, Rückfragen, assign_only."""

from __future__ import annotations

import pytest

from boerdi.themenbaum_v2.verfahren import erzeuge
from tests.helfer_themenbaum_verfahren import Attrappe, alle_knoten, codes, je_titel, plan, titel


def _k(key: str, title: str, *kinder: dict, inhalte: tuple[str, ...] = (), **props) -> dict:
    return {"key": key, "title": title, "shorttitle": title[:20],
            "properties": {"cm:title": [title], "cm:description": [f"{title} ist ein Thema."],
                           **props},
            "contents": [{"id": i} for i in inhalte], "subcollections": list(kinder)}


def _baum() -> dict:
    return {"version": "v1", "title": "Physik", "description": "Ein Baum.", "collection": [
        _k("k-optik", "Optik", _k("k-licht", "Licht"), _k("k-linsen", "Linsen"),
           inhalte=("m1",)),
        _k("k-mechanik", "Mechanik", _k("k-kraft", "Kraft"), _k("k-energie", "Energie")),
        _k("k-waerme", "Wärme", _k("k-temperatur", "Temperatur")),
    ]}


def _verfeinere(*changes: dict, text: str | None = None, locked: tuple[str, ...] = (),
                **mehr) -> dict:
    fb: dict = {"changes": list(changes), "locked": list(locked)}
    if text is not None:
        fb["text"] = text
    return {"mode": "refine", "use_case": "topic", "topic": "Physik",
            "current_tree": _baum(), "feedback": fb, **mehr}


async def test_add_mit_eltern_und_vermerk():
    a = Attrappe()
    r = await erzeuge(_verfeinere({"op": "add", "title": "Spiegel", "parent": "k-optik"}), llm=a)
    optik = je_titel(r)["Optik"]
    assert [k["title"] for k in optik["subcollections"]] == ["Licht", "Linsen", "Spiegel"]
    spiegel = je_titel(r)["Spiegel"]
    assert spiegel["key"] == "k-spiegel" and spiegel["status"] == "new"
    assert {"op": "add", "key": "k-spiegel", "parent": "k-optik", "title": "Spiegel",
            "from": "feedback_changes"} in r["changes"]
    assert r["metadata"]["version"] == "v2" and r["metadata"]["based_on"] == "v1"
    assert je_titel(r)["Licht"]["status"] == "unchanged"
    assert a.zahl("interpret_feedback") == 0 and a.zahl("split_node") == 0


async def test_remove():
    r = await erzeuge(_verfeinere({"op": "remove", "key": "k-waerme"}), llm=Attrappe())
    assert "Wärme" not in titel(r) and "Temperatur" not in titel(r)


async def test_rename_behaelt_key():
    r = await erzeuge(_verfeinere({"op": "rename", "key": "k-licht", "title": "Lichtausbreitung"}),
                      llm=Attrappe())
    k = je_titel(r)["Lichtausbreitung"]
    assert k["key"] == "k-licht" and k["status"] == "changed"
    assert k["properties"]["cm:title"] == ["Lichtausbreitung"]


async def test_edit_setzt_properties():
    r = await erzeuge(_verfeinere({"op": "edit", "key": "k-kraft", "properties": {
        "cclom:general_keyword": ["Newton", "Hebel"]}}), llm=Attrappe())
    assert je_titel(r)["Kraft"]["properties"]["cclom:general_keyword"] == ["Newton", "Hebel"]


async def test_move_unter_anderen_knoten_und_nach_oben():
    r = await erzeuge(_verfeinere({"op": "move", "key": "k-energie", "to": "k-waerme"},
                                  {"op": "move", "key": "k-licht"}), llm=Attrappe())
    assert [k["title"] for k in je_titel(r)["Wärme"]["subcollections"]] == [
        "Temperatur", "Energie"]
    assert "Licht" in [k["title"] for k in r["collection"]]


async def test_merge_fasst_inhalte_und_kinder_zusammen():
    r = await erzeuge(_verfeinere({"op": "merge", "keys": ["k-optik", "k-waerme"],
                                   "title": "Optik und Wärme"}), llm=Attrappe())
    neu = je_titel(r)["Optik und Wärme"]
    assert {k["title"] for k in neu["subcollections"]} == {"Licht", "Linsen", "Temperatur"}
    assert [c["id"] for c in neu["contents"]] == ["m1"]
    assert "Optik" not in titel(r)


async def test_split_nutzt_als_einzige_op_das_modell():
    teile = {"parts": [{"title": "Licht", "child_keys": ["k-licht"], "content_ids": ["m1"]},
                       {"title": "Linsen", "child_keys": ["k-linsen"]}]}
    a = Attrappe(split_node=teile)
    r = await erzeuge(_verfeinere({"op": "split", "key": "k-optik", "hint": "in zwei Teile"}),
                      llm=a)
    assert a.zahl("split_node") == 1
    oben = [k["title"] for k in r["collection"]]
    assert oben[:2] == ["Licht", "Linsen"] and "Optik" not in oben
    assert {"op": "split", "key": "k-optik", "from": "feedback_changes"} in r["changes"]


async def test_split_ohne_modell_warnt_und_laesst_den_knoten():
    r = await erzeuge(_verfeinere({"op": "split", "key": "k-optik", "hint": "teilen"}),
                      llm=Attrappe())
    assert "Optik" in titel(r) and "SPLIT_FAILED" in codes(r)


async def test_describe_schreibt_neu():
    a = Attrappe()
    r = await erzeuge(_verfeinere({"op": "describe", "key": "k-kraft"}), llm=a)
    assert a.zahl("describe_nodes") == 1
    assert je_titel(r)["Kraft"]["properties"]["cm:description"][0].startswith("k-kraft erklärt")


async def test_unbekannter_key_wird_abgelehnt():
    r = await erzeuge(_verfeinere({"op": "remove", "key": "k-gibtsnicht"}), llm=Attrappe())
    assert "CHANGE_REJECTED" in codes(r) and len(alle_knoten(r)) == 8


async def test_gesperrter_ast_bleibt_unberuehrt():
    r = await erzeuge(_verfeinere({"op": "remove", "key": "k-licht"},
                                  {"op": "rename", "key": "k-optik", "title": "Strahlen"},
                                  locked=("k-optik",)), llm=Attrappe())
    assert ["Optik", "Licht", "Linsen"] == titel(r)[:3]
    assert codes(r).count("CHANGE_REJECTED") == 2


async def test_freitext_wird_zu_ops():
    deutung = {"changes": [{"op": "rename", "key": "k-waerme", "title": "Wärmelehre"},
                           {"op": "remove", "key": "k-energie"}], "questions": []}
    a = Attrappe(interpret_feedback=deutung)
    r = await erzeuge(_verfeinere(text="Wärme heißt Wärmelehre, Energie raus."), llm=a)
    assert "Wärmelehre" in titel(r) and "Energie" not in titel(r)
    assert {c["from"] for c in r["changes"]} == {"feedback_text"}
    prompt = a.users("interpret_feedback")[0]
    assert "- k-waerme: Wärme" in prompt and "Energie raus" in prompt
    hist = r["metadata"]["generation"]["feedback"]
    assert hist == [{"version": "v2", "text": "Wärme heißt Wärmelehre, Energie raus."}]


async def test_freitext_gesperrt_markiert_und_abgelehnt():
    deutung = {"changes": [{"op": "remove", "key": "k-licht"}], "questions": []}
    a = Attrappe(interpret_feedback=deutung)
    r = await erzeuge(_verfeinere(text="Licht weg", locked=("k-optik",)), llm=a)
    assert "Licht" in titel(r)
    assert "- k-optik: Optik [gesperrt]" in a.users("interpret_feedback")[0]


async def test_unklarer_freitext_ergibt_rueckfrage():
    a = Attrappe(interpret_feedback={"changes": [], "questions": [
        "Meinen Sie Optik oder Mechanik?"]})
    r = await erzeuge(_verfeinere(text="Das da ändern."), llm=a)
    assert r["questions"] == [{"text": "Meinen Sie Optik oder Mechanik?"}]
    assert len(alle_knoten(r)) == 8


async def test_freitext_widerspricht_strukturierter_aenderung():
    deutung = {"changes": [{"op": "rename", "key": "k-kraft", "title": "Kräfte"}]}
    a = Attrappe(interpret_feedback=deutung)
    r = await erzeuge(_verfeinere({"op": "remove", "key": "k-kraft"}, text="Kraft umbenennen"),
                      llm=a)
    assert "Kräfte" not in titel(r) and "CHANGE_REJECTED" in codes(r)


async def test_add_aus_freitext_bekommt_unterthemen():
    deutung = {"changes": [{"op": "add", "title": "Akustik"}]}
    ausbau = {"nodes": [{"key": "k-akustik", "children": [
        {"title": "Schall", "shorttitle": "Schall"}, {"title": "Ton", "shorttitle": "Ton"}]}]}
    a = Attrappe(interpret_feedback=deutung, expand_nodes=ausbau)
    r = await erzeuge(_verfeinere(text="Akustik fehlt"), llm=a)
    assert [k["title"] for k in je_titel(r)["Akustik"]["subcollections"]] == ["Schall", "Ton"]


async def test_assign_only_laesst_den_baum_und_sortiert_ein():
    a = Attrappe()
    anfrage = _verfeinere(text="bitte ignorieren", items=[
        {"id": "m9", "properties": {"cm:title": ["Neues Material"]}}],
        options={"assign_only": True})
    r = await erzeuge(anfrage, llm=a)
    assert a.zahl("interpret_feedback") == 0 and "FEEDBACK_IGNORED" in codes(r)
    assert {c["id"] for c in r["collection"][0]["contents"]} == {"m1", "m9"}
    assert r["collection"][0]["properties"]["cm:description"] == ["Optik ist ein Thema."]


async def test_ungueltiger_key_bekommt_neuen():
    baum = _baum()
    baum["collection"][2]["key"] = "ungültig mit leerzeichen"
    anfrage = {**_verfeinere(), "current_tree": baum}
    r = await erzeuge(anfrage, llm=Attrappe())
    assert je_titel(r)["Wärme"]["key"] == "k-waerme"


async def test_create_ignoriert_current_tree():
    a = Attrappe(plan_structure=plan(*[(t, [f"{t} {i}" for i in range(3)])
                                       for t in ("A1", "B1", "C1", "D1", "E1")]))
    r = await erzeuge({"mode": "create", "use_case": "topic", "topic": "Physik",
                       "current_tree": _baum()}, llm=a)
    assert "INPUT_IGNORED" in codes(r) and r["metadata"]["version"] == "v1"


@pytest.mark.parametrize("op", [
    {"op": "add"}, {"op": "rename", "key": "k-licht"}, {"op": "merge", "keys": ["k-licht"],
                                                       "title": "x"},
    {"op": "split", "key": "k-licht"}])
async def test_unvollstaendige_op_wird_abgewiesen(op):
    from boerdi.themenbaum_v2.verfahren import AnfrageFehler
    with pytest.raises(AnfrageFehler):
        await erzeuge(_verfeinere(op), llm=Attrappe())



async def test_deckel_tiefe_4_auch_fuer_uebernommene_baeume():
    tief = _k("k-e1", "E1", _k("k-e2", "E2", _k("k-e3", "E3", _k("k-e4", "E4", _k(
        "k-e5", "E5", inhalte=("m5",))))))
    baum = {"version": "v3", "collection": [tief, *_baum()["collection"]]}
    r = await erzeuge({**_verfeinere(), "current_tree": baum}, llm=Attrappe())
    assert "E5" not in titel(r)
    assert [c["id"] for c in je_titel(r)["E4"]["contents"]] == ["m5"]
    assert "LIMIT_DEPTH" in codes(r) and r["metadata"]["version"] == "v4"


async def test_deckel_gesamt_250_inhalte_werden_unassigned():
    breit = [_k(f"k-o{i}", f"Oben {i}", *[_k(f"k-o{i}-{j}", f"Punkt {i}.{j}",
                                              inhalte=(f"m{i}-{j}",)) for j in range(14)])
             for i in range(20)]
    r = await erzeuge({**_verfeinere(), "current_tree": {"collection": breit}}, llm=Attrappe())
    assert len(alle_knoten(r)) == 250 and "LIMIT_NODES" in codes(r)
    weg = {u["id"] for u in r["unassigned"]}
    assert len(weg) == 300 - 250 and "m19-13" in weg
