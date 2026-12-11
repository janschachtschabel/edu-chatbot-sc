"""Studio MCP-registry enrichment: tool-description lookup + per-URL TTL cache.

Backs GET /api/config/mcp-servers. The studio renders each server's tool list as
small tags; without descriptions, near-identical names like ``get_node_details``
(single) and ``get_nodes_details`` (bulk) are visually indistinguishable, so the
registry view is enriched with a ``{tool_name: description}`` map for hover-tooltips.

ALT held this in the config *router* (``app/routers/config_mcp.py``); per spec §4
(``api`` = HTTP only, I/O lives in ``services``) it moves here. The 5-min TTL cache
is a module-global — the same shape as ``tool_cache`` and, like it, explicitly
sanctioned by Eiserne Regel 3 ("MCP-TTL-Cache pro Prozess erlaubt, da nur
Performance"): it never affects correctness, only how often the studio's GET pays a
discover round-trip. ``transport``/``config_loader`` are referenced module-qualified
so the network + registry boundaries stay patchable at call time (like ``client.py``).
"""

from __future__ import annotations

import asyncio
import logging
import time

from boerdi.domain import mcp_vertrag
from boerdi.domain.fremdwerkzeug import angebotsfaehig, name_gueltig, verworfene
from boerdi.domain.mcp_herkunft import anzeige_adresse
from boerdi.domain.werkzeug_freigabe import wirksam_aus
from boerdi.obs.drossel import gedrosselt
from boerdi.services import config_loader
from boerdi.services.agent_tools import AUS_DEM_KATALOG
from boerdi.services.config_loader.mcp import _PRIMARY_ID
from boerdi.services.mcp import (
    angebot,
    eigene_loeschung,
    faehigkeiten,
    sammlungspflege,
    transport,
)
from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS
from boerdi.services.url_safety import UnsafeUrlError, assert_public_url

logger = logging.getLogger(__name__)

#: Die Werkzeuge, die der Chatbot kennt und dem Modell anbieten kann — nur für sie
#: hat ein Schalter im Studio eine Wirkung (Paket 7, S5).
#: N4 (Review, m1): dazu die Mehrfachsuche. Sie steht nicht im Katalog der Lesewerkzeuge (angeboten
#: nur, wenn der Server sie führt), braucht aber denselben Schalter.
_NUR_WENN_AM_SERVER = (frozenset(modul.WERKZEUG for modul in angebot.BEDINGT_LESEND)
                       | sammlungspflege.WERKZEUGE    # SW-3: stehen im Katalog, aber bedingt
                       | {eigene_loeschung.WERKZEUG})  # Paket H: erst ab MCP 1.6.0
_KATALOG = frozenset(
    t["function"]["name"] for t in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS)
) | _NUR_WENN_AM_SERVER

# Cache MCP tool descriptions for ~5 min so the studio's GET /mcp-servers doesn't
# pay the discover round-trip on every render. Descriptions change rarely (only on
# MCP-server deploys); a short TTL is fine.
_TOOL_DESC_CACHE: dict[str, tuple[float, dict[str, str]]] = {}
_TOOL_DESC_TTL_S = 300.0


def cache_leeren() -> None:
    """Nach einem Neuabruf der Werkzeugliste (Werkzeugverwaltung): Beschreibungen frisch holen."""
    _TOOL_DESC_CACHE.clear()


async def _fetch_tool_descriptions(url: str) -> dict[str, str]:
    """Get {tool_name: description} for an MCP server, cached.

    Returns an empty dict on any failure so the caller can render the server tile
    without descriptions instead of erroring out.
    """
    now = time.time()
    cached = _TOOL_DESC_CACHE.get(url)
    if cached and (now - cached[0]) < _TOOL_DESC_TTL_S:
        return cached[1]
    # A7 (ALT fix 2026-07-10): do NOT cache errors (no negative caching). The cache
    # write happens only on success; a failure returns {} so the next call contacts
    # the server again instead of blocking for 5 min.
    try:
        tools = await transport.discover_server_tools(url)
    except Exception as e:  # noqa: BLE001 — Kachel ohne Beschreibungen statt Fehler
        # Paket 18E: das Studio zeigte die Werkzeuge ohne Beschreibung, der Grund stand nirgends.
        gedrosselt(logger, logging.WARNING, f"tool_descriptions:{url}", 60.0,
                   "Werkzeugbeschreibungen von %s nicht abrufbar (%s)", anzeige_adresse(url),
                   type(e).__name__)
        return {}
    descs = {
        t["name"]: (t.get("description") or "").strip()
        for t in tools
        if isinstance(t, dict) and t.get("name")
    }
    _TOOL_DESC_CACHE[url] = (now, descs)
    return descs


def _fremd_uebernommen(srv: dict, verworfen: dict[str, str] | None = None) -> set[str]:
    """Paket 11 (E): übernommene Werkzeuge eines weiteren Servers bietet der Chatbot an
    (``domain/fremdwerkzeug``) — also trägt ihr Schalter. Seit dem Nutzer-Entscheid 2026-12-04
    unabhängig von ``read_only`` — außer bei Alt-Einträgen ohne ``werkzeugauswahl`` (Review M1)."""
    if srv.get("id") == _PRIMARY_ID:
        return set()
    # Review 5, MINOR-3: was die Laufzeit verwirft (``verworfene``), trägt keinen Schalter.
    return {str(e.get("name")) for e in srv.get("tool_schemas") or []
            if isinstance(e, dict) and name_gueltig(e.get("name")) and angebotsfaehig(srv, e)
            } - set(verworfen or {})


async def _live_beschreibungen(srv: dict) -> dict[str, str]:
    """Live-Beschreibungen — bei einem weiteren Server erst nach der Adressprüfung (Review 2,
    MINOR-3): seit dem Speichern kann der Name auf eine interne Adresse zeigen. Abgewiesen →
    still keine Beschreibungen, kein Handschlag."""
    if srv.get("id") == _PRIMARY_ID:
        # Plan 2026-12-09 (Review MAJOR): der Hauptserver nennt Werkzeuge in seiner Linie — das
        # Studio vergleicht mit dem Katalog, also mit den internen Namen.
        # Review 10.12. (6): vor dem ersten Handschlag erst die Linie klären
        linie = await faehigkeiten.linie_bestimmt()
        return {mcp_vertrag.intern(name, linie): text
                for name, text in (await _fetch_tool_descriptions(srv["url"])).items()}
    try:
        await asyncio.to_thread(assert_public_url, srv["url"])
    except UnsafeUrlError:
        return {}
    # Fremdtext — bereinigt (Review 3, NIT-4: nur hier; die WLO-Tooltips bleiben roh).
    return {name: transport.fremde_beschreibung(text)
            for name, text in (await _fetch_tool_descriptions(srv["url"])).items()}


def _fuers_studio_bereinigen(srv: dict) -> None:
    """Review 10.12. (Befund 7): die Betriebsadresse geht nur bereinigt ins Studio. Gilt sie
    (keine Studio-Adresse), bleibt das Feld leer — „leer = Vorgabe“ (S12) —, so speichert das
    Studio sie auch nicht als eigene Adresse zurück."""
    if srv.get("url_source") == "env":
        srv["url"] = ""
    srv["url_vorgabe"] = anzeige_adresse(srv.get("url_vorgabe"))


async def load_mcp_servers_with_descriptions() -> list[dict]:
    """The registry (``load_mcp_servers``) with tool descriptions inline.

    Best-effort: only enabled servers that carry a url and a tool list are enriched,
    and a failed handshake degrades to no ``tool_descriptions`` map (empty dict), so
    the studio still renders the tags — just without tooltips.
    """
    servers = config_loader.load_mcp_servers()
    # Review 5, MINOR-3: je gespeichertem Werkzeug, ob die Laufzeit es verwirft (UI-Beiwerk,
    # beim Speichern entfernt) — das Studio zählt diese nicht als angeboten.
    verworfen_je = verworfene(servers, primaer_id=_PRIMARY_ID,
                              primaer_url=transport.resolve_mcp_url())
    for srv in servers:
        if srv.get("id") != _PRIMARY_ID:
            srv["werkzeuge_verworfen"] = verworfen_je.get(str(srv.get("id") or ""), {})
        live: dict[str, str] = {}
        if srv.get("enabled") and srv.get("url") and srv.get("tools"):
            live = await _live_beschreibungen(srv)
            srv["tool_descriptions"] = live
        if srv.get("id") == _PRIMARY_ID:
            _fuers_studio_bereinigen(srv)
        # Paket 11 (gemessen 2026-10-15: ``search_skill`` fehlt am Server): Katalog-Werkzeuge,
        # die der Server laut Live-Abfrage nicht führt — eingeschaltet scheiterte jeder Aufruf.
        # Ohne Live-Antwort weiß das niemand, dann keine Warnung.
        # Nicht für Werkzeuge, die nur angeboten werden, wenn der Server sie führt (Review 2,
        # Befund 3): dort scheitert kein Aufruf, und die Seite „Werkzeuge“ nennt den Grund.
        srv["werkzeuge_fehlen_am_server"] = sorted(
            ((_KATALOG - _NUR_WENN_AM_SERVER) & set(srv.get("tools") or ())) - set(live)
        ) if live else []
        # Paket 7 (S5): die wirksame Liste (die Vorgabe sichtbar gemacht) und
        # welche Werkzeuge überhaupt einen Schalter tragen. Die zweite Angabe ist
        # UI-Beiwerk und wird beim Speichern entfernt (``_UI_META_KEYS``).
        srv["werkzeuge_aus"] = wirksam_aus(
            srv, primaer=srv.get("id") == _PRIMARY_ID, vorgabe=AUS_DEM_KATALOG)
        srv["werkzeuge_im_katalog"] = sorted(
            (_KATALOG & set(srv.get("tools") or ()))
            | _fremd_uebernommen(srv, srv.get("werkzeuge_verworfen")))
    return servers
