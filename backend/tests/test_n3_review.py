"""Review N3 (19.11.), MINOR 6: node_ids aus ``metadaten`` beim Speichern.

TV-6: die übrigen Befunde (Frist, numpy, Schwelle und Obergrenze der Einbettungs-Zuordnung) galten
der Zuordnung über Einbettungen; sie ist mit dem alten Verfahren entfallen (NV-7).
"""

from __future__ import annotations

import asyncio

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from tests.helfer_baum import gueltig, inhalte_an

_NODE = "33333333-3333-4333-8333-333333333333"


def _speichern(monkeypatch, teile: dict, entwurf: dict) -> dict:
    from boerdi.services import arbeitsstand

    async def teil_wert(s, v, name):
        return teile.get(name)

    monkeypatch.setattr(arbeitsstand.vorgaenge, "teil_wert", teil_wert)
    return asyncio.run(arbeitsstand._entwurf_mit_knoten(None, None, entwurf))


def _entwurf_mit(node_id: str | None = None) -> dict:
    inhalt = {"id": "4", **({"nodeId": node_id} if node_id else {})}
    return baum_bau.neuer_baum(
        "E", [baum_bau.punkt("k1", "Erdbeben", contents=[inhalt])], quelle="ki",
        unassigned=[{"id": "5", "nodeId": _NODE, "reason": "no_matching_node"}],
        angaben={"quelle_block": "blockbsp01", "inhalte": {"4": "Tsunami", "5": "Bruch"}})


def test_node_ids_kommen_auch_aus_metadaten_derselben_auswahl(monkeypatch):
    metadaten = {"format": "wlo.metadaten@1", "block_id": "blockbsp01", "inhalte": [
        {"i": 4, "node_id": _NODE, "titel": "Tsunami"}, {"i": 5, "node_id": "kaputt"}]}
    neu = gueltig(_speichern(monkeypatch, {"metadaten": metadaten}, _entwurf_mit()))
    assert inhalte_an(neu, "k1")[0]["node_id"] == _NODE
    # die des Clients gilt nie, eine ungültige aus ``metadaten`` auch nicht
    assert "node_id" not in b.reste(neu)[0]


def test_metadaten_einer_anderen_auswahl_zaehlen_nicht(monkeypatch):
    metadaten = {"format": "wlo.metadaten@1", "block_id": "anderes01", "inhalte": [
        {"i": 4, "node_id": _NODE}]}
    neu = gueltig(_speichern(monkeypatch, {"metadaten": metadaten}, _entwurf_mit(_NODE)))
    assert "node_id" not in inhalte_an(neu, "k1")[0]
