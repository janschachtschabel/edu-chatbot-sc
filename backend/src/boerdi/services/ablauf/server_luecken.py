"""Welche MCP-Werkzeuge ein Ablauf braucht, die der angebundene Server nicht führt (Plan
2026-12-09, G-5).

Ein ``werkzeug``-Schritt ruft genau ein Werkzeug; ohne es scheiterte der Lauf mitten drin. Darum
gilt ein solcher Ablauf als „Voraussetzung fehlt“ (:func:`ausloeser.fehlt` → ``"server"``): die
KI schlägt ihn nicht vor, ein Knopf startet ihn nicht, das Studio nennt die Lücke. Ein
``agent``-Schritt braucht nichts Bestimmtes — sein Angebot schneidet ``angebot.gefuehrt`` zu.

Solange die Serverliste unbekannt ist (Start, Ausfall), fehlt nichts: wie beim Angebot an die KI.
"""

from __future__ import annotations

from typing import Any

from boerdi.domain.write_confirm import NUR_IM_ABLAUF
from boerdi.services.ablauf import werkzeuge
from boerdi.services.mcp import faehigkeiten


def _benoetigt(name: str) -> set[str]:
    if name in werkzeuge.LESENDE_MCP or werkzeuge.schreibend(name):
        return {name}
    # Ein Dienst braucht die Werkzeuge, die er ruft. ``gliederung_in_wlo`` nennt das Löschwerkzeug
    # nur, um bei dessen Sperre nicht zu fragen — es ruft es nicht (``werkzeuge.DIENST_MCP``).
    return set(werkzeuge.DIENST_MCP.get(name, ())) - set(NUR_IM_ABLAUF)


def fehlende_werkzeuge(ablauf: Any) -> list[str]:
    """Die internen Namen der Werkzeuge, die ``ablauf`` braucht und der Server nicht führt."""
    if not faehigkeiten.bekannt():
        return []
    noetig: set[str] = set()
    for schritt in ablauf.schritte:
        if schritt.typ == "werkzeug" and schritt.werkzeug:
            noetig |= _benoetigt(schritt.werkzeug)
    return sorted(n for n in noetig if not faehigkeiten.kennt_werkzeug(n))
