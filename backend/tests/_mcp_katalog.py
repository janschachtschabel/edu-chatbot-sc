"""Eine Werkzeugliste wie vom echten Server: der ganze Katalog, dazu Merker einzelner Tests.

Seit der generischen Anbindung (Plan 2026-12-09) bietet der Chatbot nur an, was der Server in
``tools/list`` nennt. Der echte Server nennt den ganzen Katalog (gemessen 2026-12-09 am Staging-MCP
1.8: alles außer dem ab Werk verborgenen ``search_skill``). Tests, die mit einer Liste nur einen
Merker setzen („der Server kennt Parameter X“), stellen mit :func:`serverliste` die echte Lage nach.
"""

from __future__ import annotations

from typing import Any


def serverliste(*merker: dict[str, Any]) -> list[dict[str, Any]]:
    """Alle Katalogwerkzeuge mit den Parametern unserer Definitionen; ``merker`` ergänzen Parameter
    (gleicher Name) oder fügen Werkzeuge hinzu."""
    from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
    from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS

    liste: dict[str, dict[str, Any]] = {}
    for d in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS):
        fn = d["function"]
        liste[fn["name"]] = {"name": fn["name"], "input_schema": {
            "type": "object", "properties": dict(fn["parameters"].get("properties") or {})}}
    for m in merker:
        eintrag = liste.setdefault(m["name"], {"name": m["name"], "input_schema": {
            "type": "object", "properties": {}}})
        eintrag["input_schema"]["properties"].update(
            (m.get("input_schema") or {}).get("properties") or {})
    return list(liste.values())
