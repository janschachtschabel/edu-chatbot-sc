"""Werkzeugverwaltung (Plan 2026-12-09): die Werkzeugliste des Hauptservers auf Knopfdruck neu
holen und sagen, was sich geändert hat — nach einem Update oder Austausch des MCP-Servers, ohne
auf den Takt von ``faehigkeiten`` (alle paar Minuten) zu warten.

Namen und Parameter sind die internen (``domain/mcp_vertrag``): so vergleicht die Anzeige auch
über einen Wechsel der Server-Linie hinweg dasselbe Werkzeug.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from boerdi.services.mcp import faehigkeiten


def unterschied(vorher: Mapping[str, frozenset[str]],
                nachher: Mapping[str, frozenset[str]]) -> dict[str, Any]:
    """Hinzugekommene, weggefallene und geänderte Werkzeuge (je mit Parametern)."""
    geaendert = [
        {"name": name, "added_params": sorted(nachher[name] - vorher[name]),
         "removed_params": sorted(vorher[name] - nachher[name])}
        for name in sorted(set(vorher) & set(nachher)) if vorher[name] != nachher[name]]
    return {"added": sorted(set(nachher) - set(vorher)),
            "removed": sorted(set(vorher) - set(nachher)), "changed": geaendert}


async def neu_abrufen() -> dict[str, Any]:
    """Die Liste neu holen. ``ok`` falsch: der Server antwortete nicht brauchbar — der bisherige
    Stand bleibt (wie bei ``faehigkeiten.nachfragen``), der Unterschied ist dann leer."""
    from boerdi.services.mcp import tool_descriptions

    vorher = faehigkeiten.stand()
    ok = await faehigkeiten.nachfragen()
    # Die Studio-Tooltips hängen am selben Server: sonst zeigten sie bis zu 5 Minuten den alten
    tool_descriptions.cache_leeren()
    return {"ok": bool(ok), **unterschied(vorher, faehigkeiten.stand())}
