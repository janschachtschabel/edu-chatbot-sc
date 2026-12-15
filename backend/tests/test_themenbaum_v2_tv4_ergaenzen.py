"""TV-4 (Plan 2026-12-15): ``refine`` mit Strukturdokument ergänzt den Baum — Abweichung vom
Generator (dort ``INPUT_IGNORED``). Die Gliederung geht mit der Rückmeldung an
``interpret_feedback``; neue Punkte bekommen Unterthemen wie ihre Nachbarn."""

from __future__ import annotations

from boerdi.themenbaum_v2.verfahren import erzeuge
from boerdi.themenbaum_v2.verfahren.strategien.verfeinern import ERGAENZEN_VORGABE, GLIEDERUNG_KOPF
from tests.helfer_themenbaum_verfahren import Attrappe, codes, je_titel, titel

_MD = "# Mechanik\nKräfte wirken.\n# Optik\nLicht bricht.\n# Akustik\nSchall breitet sich aus.\n"


def _k(key: str, title: str, *kinder: dict) -> dict:
    return {"key": key, "title": title, "shorttitle": title[:20],
            "properties": {"cm:title": [title], "cm:description": [f"{title} ist ein Thema."]},
            "subcollections": list(kinder)}


def _anfrage(text: str | None = "Ergänze fehlende Themen.", *, volltext: bool = True) -> dict:
    item: dict = {"id": "dokument", "use": ["structure"], "properties": {"cm:title": ["Plan"]}}
    if volltext:
        item["fulltext"] = {"format": "markdown", "text": _MD}
    anfrage: dict = {
        "mode": "refine", "use_case": "folders", "topic": "Physik",
        "current_tree": {"title": "Physik", "collection": [
            _k("k-mechanik", "Mechanik", _k("k-kraft", "Kraft"), _k("k-hebel", "Hebel")),
            _k("k-optik", "Optik", _k("k-licht", "Licht"), _k("k-linse", "Linse"))]},
        "items": [item], "options": {"assign_contents": False}}
    if text is not None:
        anfrage["feedback"] = {"text": text}
    return anfrage


def _rueckmeldung(user: str) -> dict:
    """Legt an, was in der Gliederung steht und im Baum fehlt (hier: Akustik)."""
    assert GLIEDERUNG_KOPF in user and "Akustik" in user
    return {"changes": [{"op": "add", "title": "Akustik", "parent": None}], "questions": []}


def _unterthemen(user: str) -> dict:
    keys = [z.split("|")[0].removeprefix("- key:").strip() for z in user.splitlines()
            if z.startswith("- key:")]
    return {"nodes": [{"key": k, "children": [{"title": "Schall", "shorttitle": "Schall"},
                                              {"title": "Echo", "shorttitle": "Echo"}]}
                      for k in keys]}


async def test_refine_mit_strukturdokument_ergaenzt_fehlende_themen():
    a = Attrappe(interpret_feedback=_rueckmeldung, expand_nodes=_unterthemen)
    r = await erzeuge(_anfrage(), llm=a)
    assert "Akustik" in titel(r)
    assert je_titel(r)["Akustik"]["status"] == "new"
    assert je_titel(r)["Mechanik"]["status"] == "unchanged"     # bestehende bleiben
    # der neue Punkt bekommt Unterthemen bis zur Tiefe der Nachbarn
    assert [k["title"] for k in je_titel(r)["Akustik"]["subcollections"]] == ["Schall", "Echo"]
    # die Gliederung ging an die Rückmeldung — TV-4b (Nutzer 15.12.): mit dem ganzen Text
    user = a.users("interpret_feedback")[0]
    assert "dokument:s" in user and "Akustik" in user and "Kräfte wirken" in user
    assert "INPUT_IGNORED" not in codes(r)


async def test_ohne_rueckmeldung_gilt_die_vorgabe():
    a = Attrappe(interpret_feedback=_rueckmeldung, expand_nodes=_unterthemen)
    r = await erzeuge(_anfrage(None), llm=a)
    assert "Akustik" in titel(r)
    assert ERGAENZEN_VORGABE in a.users("interpret_feedback")[0]


async def test_ohne_volltext_bleibt_es_beim_hinweis_des_generators():
    a = Attrappe()
    r = await erzeuge(_anfrage(None, volltext=False), llm=a)
    assert "INPUT_IGNORED" in codes(r)
    assert a.zahl("interpret_feedback") == 0
    assert titel(r) == ["Mechanik", "Kraft", "Hebel", "Optik", "Licht", "Linse"]


async def test_refine_ohne_dokument_unveraendert():
    """Ohne Strukturdokument bleibt ``refine`` wie beim Generator: der Text allein."""
    anfrage = _anfrage("Füge Akustik hinzu.")
    anfrage.pop("items")
    seen: list[str] = []

    def rueck(user: str) -> dict:
        seen.append(user)
        return {"changes": [], "questions": []}

    await erzeuge(anfrage, llm=Attrappe(interpret_feedback=rueck))
    assert seen and GLIEDERUNG_KOPF not in seen[0]
