"""The studio MCP-registry enrichment: services/mcp/tool_descriptions.py.

GET /api/config/mcp-servers enriches every enabled server that has a url and a
tool list with a ``{tool_name: description}`` map, so the studio can render
hover-tooltips that disambiguate near-identical tool names (``get_node_details``
single vs ``get_nodes_details`` bulk). The descriptions come from a one-off MCP
handshake, cached per URL for 5 min so the studio's GET doesn't pay the round-trip
on every render.

Ports ALT's three ``_fetch_tool_descriptions`` unit cases (normalize, cache-per-url,
failure-not-cached / A7) plus the enrichment-rule case from ALT
tests/test_config_router.py. In ALT this logic sat in the config router; here it is
a service (spec §4: I/O out of the api layer), so the unit tests drive the service
directly and one thin HTTP test pins the GET wiring.

Offline: the network boundary ``transport.discover_server_tools`` is spied (ALT
mocked the internal ``_fetch_tool_descriptions`` instead; spying the true boundary
exercises the real cache + normalize + loop). The per-process TTL cache — which
Eiserne Regel 3 explicitly permits ("MCP-TTL-Cache pro Prozess erlaubt, da nur
Performance") — is reset per test so one test's write can't leak into the next.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from boerdi.main import create_app
from boerdi.services import config_loader
from boerdi.services.mcp import tool_descriptions, transport
from boerdi.settings import get_settings

_AUTH = {"X-Studio-Key": "k-studio-testkey"}


@pytest.fixture(autouse=True)
def _fresh_cache(monkeypatch) -> None:
    """Start each test with an empty TTL cache so writes don't bleed across tests."""
    monkeypatch.setattr(tool_descriptions, "_TOOL_DESC_CACHE", {})


@pytest.fixture()
def handshakes(monkeypatch) -> list[str]:
    """Spy the MCP network boundary; returns the URLs a handshake was tried against."""
    calls: list[str] = []

    async def _discover(url):
        calls.append(url)
        return [{"name": "a", "description": "d"}]

    monkeypatch.setattr(transport, "discover_server_tools", _discover)
    return calls


async def test_fetch_normalizes_entries(monkeypatch) -> None:
    async def _discover(url):
        return [{"name": "a", "description": "  d  "}, {"name": "b"},
                {"ohne_name": 1}, "kein-dict"]

    monkeypatch.setattr(transport, "discover_server_tools", _discover)
    out = await tool_descriptions._fetch_tool_descriptions("http://u")
    # trimmed; missing description -> ""; nameless dict + non-dict entry dropped.
    assert out == {"a": "d", "b": ""}


async def test_fetch_caches_per_url(handshakes) -> None:
    await tool_descriptions._fetch_tool_descriptions("http://u")
    await tool_descriptions._fetch_tool_descriptions("http://u")
    await tool_descriptions._fetch_tool_descriptions("http://v")
    assert handshakes == ["http://u", "http://v"]  # the second u came from the cache


async def test_fetch_failure_is_not_cached(monkeypatch) -> None:
    # A7 (ALT fix 2026-07-10): a failure is NOT cached. The cache write happens only
    # on success, so the next call retries the server instead of blocking for 5 min.
    calls: list[str] = []

    async def _boom(url):
        calls.append(url)
        raise RuntimeError("down")

    monkeypatch.setattr(transport, "discover_server_tools", _boom)
    assert await tool_descriptions._fetch_tool_descriptions("http://u") == {}
    assert await tool_descriptions._fetch_tool_descriptions("http://u") == {}
    assert calls == ["http://u", "http://u"]  # retried, not served from a negative cache


async def test_enriches_only_enabled_with_url_and_tools(monkeypatch, handshakes) -> None:
    servers = [
        {"id": "a", "enabled": True, "url": "http://x", "tools": ["t"]},
        {"id": "b", "enabled": False, "url": "http://y", "tools": ["t"]},
        {"id": "c", "enabled": True, "url": "http://z", "tools": []},
    ]
    monkeypatch.setattr(config_loader, "load_mcp_servers",
                        lambda: [dict(s) for s in servers])
    # Review 2, MINOR-3: weitere Server erst nach der Adressprüfung — hier gilt jede als öffentlich.
    monkeypatch.setattr(tool_descriptions, "assert_public_url", lambda _url: None)
    out = await tool_descriptions.load_mcp_servers_with_descriptions()
    assert handshakes == ["http://x"]  # only the enabled server with a url and tools
    assert out[0]["tool_descriptions"] == {"a": "d"}
    assert "tool_descriptions" not in out[1]  # disabled
    assert "tool_descriptions" not in out[2]  # no tools


async def test_eine_interne_adresse_eines_weiteren_servers_wird_nicht_befragt(
        monkeypatch, handshakes) -> None:
    """Review 2, MINOR-3: der Studio-GET fragte jeden weiteren Server ohne Adressprüfung — seit
    dem Speichern kann der Name auf eine interne Adresse zeigen. Abgewiesen: still, kein
    Handschlag. Der WLO-Server (Adresse aus der Umgebung) bleibt ungeprüft."""
    from boerdi.services.url_safety import UnsafeUrlError

    geprueft: list[str] = []

    def _intern(url: str) -> None:
        geprueft.append(url)
        raise UnsafeUrlError("Internal URLs not allowed")

    monkeypatch.setattr(tool_descriptions, "assert_public_url", _intern)
    monkeypatch.setattr(config_loader, "load_mcp_servers", lambda: [
        {"id": "wlo-mcp", "enabled": True, "url": "http://intern:8080/mcp", "tools": ["t"]},
        {"id": "x", "enabled": True, "url": "http://10.0.0.5/mcp", "tools": ["t"]},
    ])
    out = await tool_descriptions.load_mcp_servers_with_descriptions()
    assert handshakes == ["http://intern:8080/mcp"]
    assert geprueft == ["http://10.0.0.5/mcp"]
    assert out[1]["tool_descriptions"] == {}


async def test_nur_fremde_beschreibungen_werden_bereinigt(monkeypatch) -> None:
    """Review 3, NIT-4: WLO-Tooltips bleiben wie auf main; fremde werden bereinigt."""
    roh = "Zeile" + chr(10) + "zwei"

    async def _discover(url):
        return [{"name": "t", "description": roh}]

    monkeypatch.setattr(transport, "discover_server_tools", _discover)
    monkeypatch.setattr(tool_descriptions, "assert_public_url", lambda _url: None)
    monkeypatch.setattr(config_loader, "load_mcp_servers", lambda: [
        {"id": "wlo-mcp", "enabled": True, "url": "http://intern:8080/mcp", "tools": ["t"]},
        {"id": "x", "enabled": True, "url": "https://x.example/mcp", "tools": ["t"]},
    ])
    wlo, fremd = await tool_descriptions.load_mcp_servers_with_descriptions()
    assert wlo["tool_descriptions"] == {"t": roh}
    assert fremd["tool_descriptions"] == {"t": "Zeile zwei"}


def test_get_endpoint_returns_the_enriched_list(monkeypatch) -> None:
    """The GET endpoint is a one-liner over the service — pin that it awaits the
    service and serialises its result (offline: the service is spied)."""
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()

    async def _enriched():
        return [{"id": "a", "tool_descriptions": {"t": "d"}}]

    monkeypatch.setattr(tool_descriptions, "load_mcp_servers_with_descriptions", _enriched)
    client = TestClient(create_app())  # no context manager -> lifespan not run
    r = client.get("/api/config/mcp-servers", headers=_AUTH)
    assert r.status_code == 200
    assert r.json() == [{"id": "a", "tool_descriptions": {"t": "d"}}]


async def test_fetch_fehler_meldet_host_und_fehlerart(monkeypatch, caplog) -> None:
    """Paket 18E: Das Studio zeigte Werkzeuge ohne Beschreibung, der Grund stand nirgends."""
    async def _kaputt(_url):
        raise ConnectionError("Verbindung abgelehnt")

    monkeypatch.setattr(transport, "discover_server_tools", _kaputt)

    with caplog.at_level(logging.WARNING, logger=tool_descriptions.__name__):
        assert await tool_descriptions._fetch_tool_descriptions("http://kaputt.invalid") == {}

    meldungen = [r.getMessage() for r in caplog.records]
    assert any("kaputt.invalid" in m and "ConnectionError" in m for m in meldungen), meldungen


def test_r4_ungueltige_namen_tragen_keinen_schalter() -> None:
    """Review 4, NIT-2: was die Laufzeit nie anbietet, bekommt auch keinen Schalter."""
    srv = {"id": "x", "werkzeugauswahl": True, "tool_schemas": [
        {"name": "ok"}, {"name": " leer"}, {"name": "   "}, {"name": "a" + chr(0x200B)}, {}]}
    assert tool_descriptions._fremd_uebernommen(srv) == {"ok"}



async def test_r5_get_meldet_verworfene_und_gibt_ihnen_keinen_schalter(monkeypatch) -> None:
    """Review 5, MINOR-3: der GET trägt je weiterem Server ``werkzeuge_verworfen`` (Regel der
    Laufzeit, auch über Server hinweg); verworfene bekommen keinen Schalter."""
    async def _discover(url):
        return []

    monkeypatch.setattr(transport, "discover_server_tools", _discover)
    monkeypatch.setattr(transport, "resolve_mcp_url", lambda: "http://intern:8080/mcp")
    monkeypatch.setattr(tool_descriptions, "assert_public_url", lambda _url: None)
    monkeypatch.setattr(config_loader, "load_mcp_servers", lambda: [
        {"id": "wlo-mcp", "enabled": True, "url": "http://intern:8080/mcp", "tools": []},
        {"id": "x", "enabled": True, "url": "https://x.example/mcp", "werkzeugauswahl": True,
         "tools": ["ok", "q"], "tool_schemas": [
             {"name": "ok"},
             {"name": "q", "input_schema": {"type": "object", "properties": {
                 "a" + chr(0x200B): {"type": "string"}}}}]},
    ])
    wlo, fremd = await tool_descriptions.load_mcp_servers_with_descriptions()
    assert "werkzeuge_verworfen" not in wlo
    assert fremd["werkzeuge_verworfen"] == {"q": "schema_ungueltig"}
    assert "q" not in fremd["werkzeuge_im_katalog"] and "ok" in fremd["werkzeuge_im_katalog"]
