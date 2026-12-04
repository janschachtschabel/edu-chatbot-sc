"""Die Werkzeug-Freigabe je MCP-Server erreicht jeden Pfad (Paket 7, S5).

Dieselbe Menge (``agent_tools.verborgene_werkzeuge``) für die Agent-Schleife,
den Muster-Weg und die Werkzeugübersicht im Studio — sonst zeigte das Studio
einen Katalog, den das Modell nicht sieht. Der Registry-GET liefert dem Studio
die wirksame Liste und, welche Werkzeuge der Chatbot überhaupt kennt.
"""

from __future__ import annotations

import asyncio

import pytest

from boerdi.services import agent_tool_overview as ov
from boerdi.services import agent_tools
from boerdi.services import response_tool_selection as rts
from boerdi.services.mcp import tool_descriptions


def _registry(monkeypatch, **primaer) -> None:
    server = {"id": "wlo-mcp", "enabled": True, "tools": ["search_skill", "get_url_text"],
              **primaer}
    monkeypatch.setattr(agent_tools, "load_mcp_servers", lambda: [server])


def _namen(tools) -> set[str]:
    return {t["function"]["name"] for t in tools}


def test_ohne_pflege_bleibt_search_skill_verborgen(monkeypatch):
    _registry(monkeypatch)
    assert "search_skill" not in _namen(agent_tools.build_agent_tools())
    assert "get_url_text" in _namen(agent_tools.build_agent_tools())


def test_das_studio_schaltet_im_agenten_ein_und_aus(monkeypatch):
    _registry(monkeypatch, werkzeuge_aus=["get_url_text"])
    namen = _namen(agent_tools.build_agent_tools())
    assert "search_skill" in namen      # eingeschaltet: steht nicht mehr in der Liste
    assert "get_url_text" not in namen


def test_auch_schreibende_werkzeuge_lassen_sich_abschalten(monkeypatch):
    _registry(monkeypatch, werkzeuge_aus=["wlo_create_content"])
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: True)
    namen = _namen(agent_tools.build_agent_tools(allow_curation=True))
    assert "wlo_create_content" not in namen
    assert "wlo_add_to_collection" in namen


def test_der_muster_weg_folgt_derselben_liste(monkeypatch):
    _registry(monkeypatch, werkzeuge_aus=["get_url_text"])
    monkeypatch.setattr(rts, "schreiben_erlaubt", lambda: False)
    namen = _namen(rts._nameable_tools())
    assert "get_url_text" not in namen
    assert "search_skill" in namen


def test_die_uebersicht_nennt_die_sperre(monkeypatch):
    _registry(monkeypatch, werkzeuge_aus=["get_url_text"])
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: False)
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    zeile = next(t for t in ov.werkzeugliste()["tools"] if t["name"] == "get_url_text")
    assert zeile["offered"] is False
    assert zeile["locks"] == [{"code": "hidden"}]


def test_der_registry_get_liefert_die_wirksame_liste(monkeypatch):
    weiterer = {"id": "x", "enabled": False, "tools": ["suche_x"], "url": "https://x.example"}
    primaer = {"id": "wlo-mcp", "enabled": False, "tools": ["search_skill", "get_url_text"]}
    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers",
                        lambda: [primaer, weiterer])
    servers = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert servers[0]["werkzeuge_aus"] == ["search_skill"]       # Vorgabe sichtbar
    assert servers[0]["werkzeuge_im_katalog"] == ["get_url_text", "search_skill"]
    assert servers[1]["werkzeuge_aus"] == []
    # Werkzeuge eines weiteren Servers kennt der Chatbot nicht — kein Schalter.
    assert servers[1]["werkzeuge_im_katalog"] == []


@pytest.mark.parametrize("schluessel", ["werkzeuge_im_katalog"])
def test_die_katalog_angabe_wird_nicht_gespeichert(schluessel):
    from boerdi.services.config_loader import mcp as mcp_loader
    assert schluessel in mcp_loader._UI_META_KEYS


def test_das_speichern_schreibt_die_vorgabe_nicht_fest(monkeypatch):
    """Review Paket 7, A-10: ein Speichern ohne Änderung an den Schaltern schrieb
    die angezeigte Vorgabe bisher als gepflegte Liste fest."""
    from boerdi.services.config_loader import _store as store_mod
    from boerdi.services.config_loader import mcp as mcp_loader
    geschrieben: list = []

    class _Fake:
        async def put(self, key, data, *, updated_by, expected_version=None, create_only=False):
            geschrieben.append(data)
            return 1

    monkeypatch.setattr(store_mod, "_store", _Fake())
    asyncio.run(mcp_loader.save_mcp_servers([
        {"id": "wlo-mcp", "tools": ["search_skill", "get_url_text"],
         "werkzeuge_aus": ["search_skill"]},
        {"id": "x", "url": "https://x.example", "tools": ["suche_x"],
         "werkzeuge_aus": ["suche_x"]},
    ]))
    primaer, weiterer = geschrieben[0]["servers"]
    assert "werkzeuge_aus" not in primaer               # die Vorgabe: nicht gepflegt
    assert weiterer["werkzeuge_aus"] == ["suche_x"]     # gepflegt bleibt gepflegt


def test_das_speichern_reicht_create_an_den_store(monkeypatch):
    """Paket 20 (A3): ohne Weitergabe schriebe „Trotzdem speichern“ ohne Version wieder
    bedingungslos — der Router-Test ersetzt ``save_mcp_servers`` ganz und sähe das nicht."""
    from boerdi.services.config_loader import _store as store_mod
    from boerdi.services.config_loader import mcp as mcp_loader
    bedingungen: list = []

    class _Fake:
        async def put(self, key, data, *, updated_by, expected_version=None, create_only=False):
            bedingungen.append((expected_version, create_only))
            return 1

    monkeypatch.setattr(store_mod, "_store", _Fake())
    asyncio.run(mcp_loader.save_mcp_servers([{"id": "wlo-mcp"}], create_only=True))
    asyncio.run(mcp_loader.save_mcp_servers([{"id": "wlo-mcp"}], expected_version=7))
    assert bedingungen == [(None, True), (7, False)]


def test_uebernommene_werkzeuge_eines_weiteren_servers_tragen_einen_schalter(monkeypatch):
    """Paket 11 (E): übernommen → der Chatbot bietet es an, also wirkt der Schalter. Seit dem
    Nutzer-Entscheid 2026-12-04 auch ohne ``read_only``."""
    weiterer = {"id": "x", "enabled": True, "url": "https://x.example",
                "werkzeugauswahl": True, "tools": ["suche_x", "aendere_x"],
                "tool_schemas": [{"name": "suche_x", "read_only": True},
                                 {"name": "aendere_x", "read_only": False}]}

    async def _keine(_url):
        return {}

    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers", lambda: [weiterer])
    monkeypatch.setattr(tool_descriptions, "_fetch_tool_descriptions", _keine)
    (server,) = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert server["werkzeuge_im_katalog"] == ["aendere_x", "suche_x"]
    # Review M1: ein Alt-Eintrag ohne Kennzeichen — schreibende ohne Schalter, wie bisher.
    alt = {k: v for k, v in weiterer.items() if k != "werkzeugauswahl"}
    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers", lambda: [alt])
    (server,) = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert server["werkzeuge_im_katalog"] == ["suche_x"]



def test_das_studio_erfaehrt_welche_katalog_werkzeuge_der_server_nicht_fuehrt(monkeypatch):
    """Paket 11 (gemessen 2026-10-15): ``search_skill`` steht im Katalog, der Server führt es nicht
    mehr. Eingeschaltet scheiterte jeder Aufruf — das Studio soll es neben dem Schalter sagen."""
    primaer = {"id": "wlo-mcp", "enabled": True, "url": "https://mcp.example",
               "tools": ["search_skill", "get_url_text"]}

    async def _live(_url):
        return {"get_url_text": "holt Text"}

    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers", lambda: [primaer])
    monkeypatch.setattr(tool_descriptions, "_fetch_tool_descriptions", _live)
    (server,) = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert server["werkzeuge_fehlen_am_server"] == ["search_skill"]


def test_ohne_live_antwort_wird_nichts_als_fehlend_gemeldet(monkeypatch):
    """Ist der Server beim Laden nicht erreichbar, weiß niemand, was fehlt — dann keine Warnung."""
    primaer = {"id": "wlo-mcp", "enabled": True, "url": "https://mcp.example",
               "tools": ["search_skill"]}

    async def _weg(_url):
        return {}

    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers", lambda: [primaer])
    monkeypatch.setattr(tool_descriptions, "_fetch_tool_descriptions", _weg)
    (server,) = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert server["werkzeuge_fehlen_am_server"] == []


def test_die_warnung_wird_nicht_gespeichert():
    from boerdi.services.config_loader.mcp import _UI_META_KEYS

    assert "werkzeuge_fehlen_am_server" in _UI_META_KEYS


# ── Stapel-Ablage und Flows: am Server registriert, dem Modell nie angeboten (2026-11-19) ────

#: Ruft nur das Backend selbst — das Upload-Feld (``services/ablage/mcp_ablage``) und die Abläufe
#: (``services/auftraege/mcp_starter``) —, nie das Modell.
_NUR_BACKEND = ("wlo_prepare_file_batch", "wlo_store_batch_file", "wlo_store_batch_manifest",
                "wlo_list_my_batches", "wlo_start_flow", "wlo_flow_status", "wlo_cancel_flow",
                "wlo_list_flows")


def _seed_registry() -> list[dict]:
    import pathlib

    import yaml

    seeds = pathlib.Path(__file__).resolve().parents[1] / "seeds"
    pfad = seeds / "05-knowledge" / "mcp-servers.yaml"
    return yaml.safe_load(pfad.read_text(encoding="utf-8"))["servers"]


def test_die_backend_werkzeuge_stehen_in_der_liste_des_wlo_servers():
    from boerdi.services.ablage import mcp_ablage
    from boerdi.services.auftraege import mcp_starter

    # Die Liste deckt ab, was beide Dienste tatsächlich rufen.
    assert set(mcp_ablage.WERKZEUGE) | set(mcp_starter.WERKZEUGE) <= set(_NUR_BACKEND)
    [wlo] = [s for s in _seed_registry() if s["id"] == "wlo-mcp"]
    assert [n for n in _NUR_BACKEND if n not in wlo["tools"]] == []


@pytest.fixture
def _alles_registriert_und_gefuehrt(monkeypatch):
    """Die Seed-Registry, ein Server, der jedes Werkzeug führt, und eine Anmeldung mit
    Schreibrecht — der günstigste Fall fürs Anbieten."""
    from boerdi.services.mcp import faehigkeiten
    from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
    from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS

    servers = _seed_registry()
    monkeypatch.setattr(agent_tools, "load_mcp_servers", lambda: servers)
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: True)
    monkeypatch.setattr(rts, "schreiben_erlaubt", lambda: True)
    namen = {*_NUR_BACKEND, *(t["function"]["name"]
                              for t in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS))}
    faehigkeiten.vergessen()
    faehigkeiten.uebernehmen([{"name": n} for n in namen])
    yield
    faehigkeiten.vergessen()


@pytest.mark.usefixtures("_alles_registriert_und_gefuehrt")
def test_der_agent_bekommt_die_backend_werkzeuge_nie():
    namen = _namen(agent_tools.build_agent_tools(allow_curation=True))
    assert "wlo_create_content" in namen          # die Probe ist scharf: Kuratieren ist an
    assert namen.isdisjoint(_NUR_BACKEND)


@pytest.mark.usefixtures("_alles_registriert_und_gefuehrt")
def test_auch_ein_muster_das_sie_nennt_bekommt_sie_nicht():
    aktiv, *_ = rts._select_active_tools(
        classification={}, pattern_output={"tools": [*_NUR_BACKEND, "wlo_create_content"]},
        available_rag_areas=None, rag_config=None,
        _cards_inline_mode=False, _degradation_no_tools=False,
    )
    namen = _namen(aktiv)
    assert "wlo_create_content" in namen
    assert namen.isdisjoint(_NUR_BACKEND)


def test_das_studio_zeigt_fuer_die_backend_werkzeuge_keinen_schalter(monkeypatch):
    """Ohne Schalter lassen sie sich im Studio auch nicht für das Modell einschalten."""
    [wlo] = [dict(s, url="https://mcp.example") for s in _seed_registry() if s["id"] == "wlo-mcp"]

    async def _weg(_url):
        return {}

    monkeypatch.setattr(tool_descriptions.config_loader, "load_mcp_servers", lambda: [wlo])
    monkeypatch.setattr(tool_descriptions, "_fetch_tool_descriptions", _weg)
    (server,) = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert set(server["werkzeuge_im_katalog"]).isdisjoint(_NUR_BACKEND)
