"""MCP server registry loaders — port of ALT config_loader/mcp.py.

Primary server ``wlo-mcp``: URL comes from env MCP_SERVER_URL (settings),
never from YAML/DB; save strips it and restores the primary at index 0.
"""

from __future__ import annotations

import logging
from typing import Any

from boerdi.domain.werkzeug_freigabe import VORGABE_AUS, ohne_vorgabe
from boerdi.services.config_loader import _store
from boerdi.services.config_loader._store import area
from boerdi.services.config_loader.schalter import FEHLT, als_schalter
from boerdi.settings import get_settings

logger = logging.getLogger(__name__)

_PRIMARY_ID = "wlo-mcp"
_UI_META_KEYS = ("url_source", "url_env_var", "url_readonly", "tool_descriptions",
                 "werkzeuge_im_katalog", "werkzeuge_fehlen_am_server", "werkzeuge_verworfen")
_PRIMARY_SKELETON: dict[str, Any] = {
    "id": _PRIMARY_ID,
    "name": "WLO MCP",
    "description": "Primärer WLO-Suchserver",
    "enabled": True,
    "tools": [],
}


def load_mcp_servers() -> list[dict[str, Any]]:
    servers = area("05-knowledge/mcp-servers").get("servers") or []
    out: list[dict[str, Any]] = []
    for raw in servers:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        server = dict(raw)
        if server["id"] == _PRIMARY_ID:
            server["url"] = get_settings().mcp_server_url
            server["url_source"] = "env"
            server["url_env_var"] = "MCP_SERVER_URL"
            server["url_readonly"] = True
        else:
            server["url_source"] = "yaml"
            server["url_readonly"] = False
        out.append(server)
    return out


def get_enabled_mcp_servers() -> list[dict[str, Any]]:
    """Paket 19 (Audit N-21): ein gespeichertes ``enabled: null`` schaltet einen FREMDEN
    Server nicht wieder ein (``null_heisst=False``) — ein fehlender Schlüssel bleibt „an“.
    Der eigene Server (``wlo-mcp``) behält die Vorgabe: ohne ihn sucht der Chat nichts."""
    return [s for s in load_mcp_servers()
            if als_schalter(s.get("enabled", FEHLT), True, name="mcp_servers.enabled",
                            null_heisst=None if s["id"] == _PRIMARY_ID else False)]


async def save_mcp_servers(
    servers: list[dict[str, Any]], *, expected_version: int | None = None,
    create_only: bool = False,
) -> int:
    """Persist the registry: strip UI meta + primary URL; primary always
    restored at index 0 (ALT protection against dropping it). Returns the
    new version; with ``expected_version`` a ``ConfigConflict`` instead of
    overwriting someone else's save (Paket 4, D5)."""
    cleaned: list[dict[str, Any]] = []
    for raw in servers or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        server = {k: v for k, v in raw.items() if k not in _UI_META_KEYS}
        if server["id"] == _PRIMARY_ID:
            server.pop("url", None)  # env-owned, never persisted
        # Review Paket 7, A-10: die angezeigte Vorgabe der Werkzeug-Schalter nicht
        # als gepflegte Liste festschreiben (``werkzeug_freigabe.ohne_vorgabe``).
        cleaned.append(ohne_vorgabe(server, primaer=server["id"] == _PRIMARY_ID,
                                    vorgabe=VORGABE_AUS))

    if not any(s["id"] == _PRIMARY_ID for s in cleaned):
        existing = next(
            (s for s in (area("05-knowledge/mcp-servers").get("servers") or [])
             if isinstance(s, dict) and s.get("id") == _PRIMARY_ID),
            None,
        )
        logger.warning("mcp-servers save without primary — restoring %s", _PRIMARY_ID)
        restored = {k: v for k, v in (existing or _PRIMARY_SKELETON).items()
                    if k not in _UI_META_KEYS}
        restored.pop("url", None)
        cleaned.insert(0, restored)

    if _store._store is None:
        raise RuntimeError("config store not bound")
    return await _store._store.put(
        "05-knowledge/mcp-servers", {"servers": cleaned}, updated_by="studio",
        expected_version=expected_version, create_only=create_only,
    )
