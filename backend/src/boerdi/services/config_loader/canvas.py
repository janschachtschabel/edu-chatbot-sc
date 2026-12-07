"""Canvas config loaders — port of ALT config_loader/canvas.py."""

from __future__ import annotations

from typing import Any

from boerdi.services.config_loader._store import area


def load_canvas_material_types() -> list[dict[str, Any]]:
    return area("05-canvas/material-types").get("material_types") or []


def load_canvas_material_settings() -> dict[str, Any]:
    """Die Einstellungen neben der Typenliste (Materialvorlagen 2026-12-07).

    Kuratiert wie die Nachbarn: ein neuer Schlüssel wirkt erst, wenn er hier steht.
    Ein fehlendes ``agent_werkzeug`` heißt „an“ — wie die Vorgabe im Modell.
    """
    data = area("05-canvas/material-types")
    return {
        "agent_werkzeug": data.get("agent_werkzeug", True) is not False,
        "global_rules": str(data.get("global_rules") or ""),
    }


def load_canvas_type_aliases() -> dict[str, Any]:
    data = area("05-canvas/type-aliases")
    return {
        "aliases": data.get("aliases") or {},
        "short_whitelist": data.get("short_whitelist") or [],
        "lrt_to_type": data.get("lrt_to_type") or {},
    }


def load_canvas_persona_priorities() -> dict[str, Any]:
    data = area("05-canvas/persona-priorities")
    return {"analytical_personas": data.get("analytical_personas") or []}
