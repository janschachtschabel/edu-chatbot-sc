"""Review der UI-Module (25.12.2026): der Strukturabgleich über ``browse_collection_tree``.

- Nicht gelesene oder abgelehnte Zweige (``childrenUnread``/``childrenRefused``) sind keine
  leeren: Punkte darunter sind „nicht gefunden“, nicht „neu“ — sonst entstünden Dubletten.
- ``truncatedAt`` sagt, WO gekürzt wurde; ist es ein Unterzweig, bleibt „neu“ auf Ebene 1
  verbindlich.
- „Neu“ und „Nicht gefunden“ der Textfassung sagen, wie viele fehlen.
"""

from __future__ import annotations

import asyncio

import pytest

from boerdi.domain import strukturabgleich as sa
from boerdi.services.mcp import client
from boerdi.services.mcp.client import McpAntwort
from boerdi.ui_module.aufruf import Umgebung, asynchron
from boerdi.ui_module.dienst_strukturabgleich import textfassung
from tests.helfer_baum import kurzform

MODUL = "ui_strukturabgleich"
SAMMLUNG = "5e40e372-735c-4b17-bbf7-e827a5702b57"
_ENTWURF = kurzform({"titel": "Physik", "quelle": "ki", "knoten": [
    {"id": "l", "titel": "Licht", "kinder": [{"id": "l1", "titel": "Linsen"}]},
    {"id": "m", "titel": "Mechanik", "kinder": [{"id": "m1", "titel": "Kraft"}]},
    {"id": "w", "titel": "Waerme"}]})


def _baum(licht: dict, **kopf) -> dict:
    return {"parent": SAMMLUNG, "truncated": False, "results": [
        {"nodeId": "L", "title": "Licht", **licht},
        {"nodeId": "M", "title": "Mechanik", "children": [
            {"nodeId": "S", "title": "Statik"}]}], **kopf}


def _abgleich(monkeypatch, baum: dict):
    async def server(tool, args, **_kw):
        assert tool == "browse_collection_tree"
        return McpAntwort("{}", strukturiert=baum)

    async def teile(name):
        return _ENTWURF if name == "draft" else None

    monkeypatch.setattr(client, "call_mcp_tool_antwort", server)
    erg = asyncio.run(asynchron(MODUL, {"sammlung": SAMMLUNG}, Umgebung(teile=teile)))
    assert erg.block is not None
    neu = {z["id"]: z.get("ungewiss", False)
           for z in erg.block.daten["zeilen"] if z["art"] == "neu"}
    return erg, neu


@pytest.mark.parametrize("marke", ["childrenUnread", "childrenRefused"])
def test_unter_einem_nicht_gelesenen_zweig_ist_nichts_sicher_neu(monkeypatch, marke):
    erg, neu = _abgleich(monkeypatch, _baum({marke: True}))
    assert neu == {"l1": True, "m1": False, "w": False}
    daten = erg.block.daten
    assert daten["gekuerzt"] is True and daten["unvollstaendig"] is True
    for text in (erg.text, erg.block.text):
        assert "nicht vollständig gelesen" in text and "größer als gezeigt" not in text


def test_ohne_marke_bleibt_alles_verbindlich(monkeypatch):
    erg, neu = _abgleich(monkeypatch, _baum({}))
    assert neu == {"l1": False, "m1": False, "w": False}
    assert erg.block.daten["gekuerzt"] is False and "unvollstaendig" not in erg.block.daten


def test_ein_gekuerzter_unterzweig_macht_ebene_1_nicht_ungewiss(monkeypatch):
    erg, neu = _abgleich(monkeypatch, _baum({"hasMoreChildren": True, "children": [
        {"nodeId": "F", "title": "Farben"}]}, truncated=True, truncatedAt="L"))
    assert neu == {"l1": True, "m1": False, "w": False}
    assert erg.block.daten["gekuerzt"] is True and "unvollstaendig" not in erg.block.daten
    assert "größer als gezeigt" in erg.text


@pytest.mark.parametrize("kopf", [
    {"truncatedAt": SAMMLUNG},          # die erste Ebene selbst
    {},                                 # ein Server ohne die Angabe
    {"truncatedAt": "unbekannt"},       # ein Zweig, der hier nicht steht
    {"truncatedAt": "M"},               # ein Zweig, der sich selbst nicht gekürzt nennt
])
def test_sonst_bleibt_ebene_1_vorsichtig(monkeypatch, kopf):
    _, neu = _abgleich(monkeypatch, _baum({"hasMoreChildren": True}, truncated=True, **kopf))
    assert neu["w"] is True


@pytest.mark.parametrize("anzahl, gekuerzt", [(sa.WLO_OBEN - 1, False), (sa.WLO_OBEN, True),
                                             (sa.WLO_OBEN + 1, True)])
def test_eine_volle_erste_ebene_bleibt_vorsichtig(anzahl, gekuerzt):
    """So viele, wie wir anfragten: der Server kann oben mehr haben, auch wenn er einen Zweig
    nennt."""
    baum = {"truncated": True, "truncatedAt": "n0", "results": [
        {"nodeId": f"n{i}", "title": f"T{i}", "hasMoreChildren": i == 0} for i in range(anzahl)]}
    assert sa.oben_gekuerzt(baum, sa.wlo_aus(baum)) is gekuerzt


def test_die_liste_ignoriert_die_marken_weiter():
    [w] = sa.wlo_aus_liste({"items": [{"nodeId": "a", "title": "A", "depth": 1,
                                       "childrenUnread": True}]})
    assert w["mehr"] is False


@pytest.mark.parametrize("ungewiss, ueberschrift", [(False, "Neu:"), (True, "Nicht gefunden")])
def test_die_textfassung_sagt_wie_viele_fehlen(ungewiss, ueberschrift):
    def text(anzahl: int) -> str:
        zeilen = [{"id": f"k{i}", "titel": f"T{i}", "ebene": 1, "art": "neu",
                   **({"ungewiss": True} if ungewiss else {})} for i in range(anzahl)]
        return textfassung({"sammlung": {"titel": "S"}, "zeilen": zeilen, "zahlen": {
            "vorhanden": 0, "aehnlich": 0, "neu": anzahl, "nur_in_wlo": 0}})

    assert ueberschrift in text(23)
    assert "- T19\n- … und 3 weitere" in text(23) and "- T20" not in text(23)
    assert "weitere" not in text(20) and "- T19" in text(20)
