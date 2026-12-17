"""Die internen Werkzeugnamen des Chatbots — Katalog plus die bedingt angebotenen Werkzeuge.

Eine Stelle für zwei Leser: die Werkzeugübersicht des Studios (nur für diese Namen trägt ein
Schalter) und den Rückweg der Server-Linien (``domain/mcp_vertrag``, Plan 2026-12-17): ein Name des
Servers gilt als bekanntes Werkzeug, wenn die Regel der Linie ihn aus einem dieser Namen ergibt.
"""

from __future__ import annotations

from functools import cache


@cache
def nur_wenn_am_server() -> frozenset[str]:
    """N4 (Review, m1): Mehrfachsuche und Baum stehen nicht im Katalog der Lesewerkzeuge; SW-3:
    Kuratier-Werkzeuge im Katalog, aber bedingt; Paket H: eigene löschen (ab MCP 1.6.0)."""
    from boerdi.services.mcp import angebot, eigene_loeschung, sammlungspflege

    return (frozenset(modul.WERKZEUG for modul in angebot.BEDINGT_LESEND)
            | sammlungspflege.WERKZEUGE | {eigene_loeschung.WERKZEUG})


@cache
def interne_namen() -> frozenset[str]:
    """Katalog (lesend + kuratierend) und was nur angeboten wird, wenn der Server es führt."""
    from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
    from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS

    return frozenset(t["function"]["name"] for t in (*TOOL_DEFINITIONS,
                                                     *CURATION_TOOL_DEFINITIONS)
                     ) | nur_wenn_am_server()


@cache
def rueckweg_namen() -> frozenset[str]:
    """:func:`interne_namen` plus Werkzeuge, die nur der Code ruft und die in keinem Katalog stehen
    (Ablage, Paket M6) — für die Zuordnung der Server-Linien, nicht für Studio-Schalter (Review
    17.12., MINOR 2)."""
    from boerdi.services.ablage.mcp_ablage import WERKZEUGE as ABLAGE

    return interne_namen() | ABLAGE
