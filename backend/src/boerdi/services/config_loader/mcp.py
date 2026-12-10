"""MCP server registry loaders — port of ALT config_loader/mcp.py.

Primary server ``wlo-mcp``: since Plan 2026-12-09 (S10) its URL and server line can be set in
the studio (``url``, ``vertrag``); empty means the environment default (``MCP_SERVER_URL``,
``MCP_CONTRACT``). Save keeps a URL only when it differs from that default and restores the
primary at index 0.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

from boerdi.domain.werkzeug_freigabe import VORGABE_AUS, ohne_vorgabe
from boerdi.services.config_loader import _store
from boerdi.services.config_loader._store import area
from boerdi.services.config_loader.schalter import FEHLT, als_schalter
from boerdi.settings import get_settings

logger = logging.getLogger(__name__)

_PRIMARY_ID = "wlo-mcp"
_UI_META_KEYS = ("url_source", "url_env_var", "url_readonly", "url_vorgabe",
                 "vertrag_vorgabe", "tool_descriptions",
                 "werkzeuge_im_katalog", "werkzeuge_fehlen_am_server", "werkzeuge_verworfen")
_PRIMARY_SKELETON: dict[str, Any] = {
    "id": _PRIMARY_ID,
    "name": "WLO MCP",
    "description": "Primärer WLO-Suchserver",
    "enabled": True,
    "tools": [],
}


#: Server-Linien, die der Eintrag ``vertrag`` nennen darf (wie ``Settings.mcp_contract``).
_VERTRAEGE = frozenset({"auto", "wlo-1.8", "core"})


def _primaer_eintrag() -> dict[str, Any]:
    for server in area("05-knowledge/mcp-servers").get("servers") or []:
        if isinstance(server, dict) and server.get("id") == _PRIMARY_ID:
            return server
    return {}


def hauptserver_vorgabe() -> str:
    """Die Adresse aus der Umgebung (``MCP_SERVER_URL``), ohne Schrägstrich am Ende."""
    return (get_settings().mcp_server_url or "").strip().rstrip("/")


def hauptserver_adresse() -> str:
    """Plan 2026-12-09, S10: die im Studio eingetragene Adresse des Hauptservers, sonst die
    Vorgabe aus der Umgebung (leer, wenn beides fehlt)."""
    eingetragen = str(_primaer_eintrag().get("url") or "").strip().rstrip("/")
    if eingetragen and not _studio_adresse_tauglich(eingetragen):
        # Review 10.12. (4): Altbestand aus der Zeit, als die rohen Wege den Hauptserver nicht
        # prüften — nie im Klartext oder mit Zugangsdaten anmelden
        if eingetragen not in _GEWARNT:
            _GEWARNT.add(eingetragen)
            logger.warning("MCP-Hauptserver: gespeicherte Adresse ungültig (nicht https oder mit "
                           "Zugangsdaten) — es gilt MCP_SERVER_URL")
        return hauptserver_vorgabe()
    return eingetragen or hauptserver_vorgabe()


_GEWARNT: set[str] = set()


def _studio_adresse_tauglich(url: str) -> bool:
    """Was eine im Studio eingetragene Adresse mindestens braucht (wie ``_assert_hauptserver``):
    https, keine Zugangsdaten. Die Vorgabe aus der Umgebung ist ausgenommen."""
    if url == hauptserver_vorgabe():
        return True
    teile = urlsplit(url)
    return teile.scheme.lower() == "https" and teile.username is None and teile.password is None


def hauptserver_vertrag() -> str:
    """Die Server-Linie des Hauptservers: der Eintrag ``vertrag``, sonst ``MCP_CONTRACT``."""
    eingetragen = str(_primaer_eintrag().get("vertrag") or "").strip()
    return eingetragen if eingetragen in _VERTRAEGE else get_settings().mcp_contract


def load_mcp_servers() -> list[dict[str, Any]]:
    servers = area("05-knowledge/mcp-servers").get("servers") or []
    out: list[dict[str, Any]] = []
    for raw in servers:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        server = dict(raw)
        if server["id"] == _PRIMARY_ID:
            server["url"] = hauptserver_adresse()
            # Zweites Review 10.12.: was gilt, nicht was eingetragen ist — ein untauglicher
            # Altbestand gilt nicht, dann ist es die Vorgabe (und das Studio sieht sie bereinigt)
            server["url_source"] = "studio" if server["url"] != hauptserver_vorgabe() else "env"
            server["url_env_var"] = "MCP_SERVER_URL"
            server["url_vorgabe"] = hauptserver_vorgabe()
            server["vertrag_vorgabe"] = get_settings().mcp_contract
            server["url_readonly"] = False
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
    """Persist the registry: strip UI meta and a primary URL equal to the env default (S10);
    primary always restored at index 0 (ALT protection against dropping it). Returns the
    new version; with ``expected_version`` a ``ConfigConflict`` instead of
    overwriting someone else's save (Paket 4, D5)."""
    cleaned: list[dict[str, Any]] = []
    for raw in servers or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        server = {k: v for k, v in raw.items() if k not in _UI_META_KEYS}
        if server["id"] == _PRIMARY_ID:
            # S10: nur eine Adresse festhalten, die von der Vorgabe abweicht — sonst folgt der
            # Eintrag weiter der Umgebung
            url = str(server.get("url") or "").strip().rstrip("/")
            if not url or url == hauptserver_vorgabe():
                server.pop("url", None)
            else:
                server["url"] = url
            if not str(server.get("vertrag") or "").strip():
                server.pop("vertrag", None)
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
        # S10: eine im Studio gesetzte Adresse bleibt (die Vorgabe steht ohnehin nicht drin)
        cleaned.insert(0, restored)

    if _store._store is None:
        raise RuntimeError("config store not bound")
    return await _store._store.put(
        "05-knowledge/mcp-servers", {"servers": cleaned}, updated_by="studio",
        expected_version=expected_version, create_only=create_only,
    )
