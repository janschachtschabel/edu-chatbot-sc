"""The MCP registry's write and egress endpoints: PUT /mcp-servers and
POST /mcp-servers/discover.

Both carry an SSRF gate (ALT audit T8, 2026-07-05). PUT is *stored* SSRF: a studio
write must not persist an internal/private URL, since the backend POSTs to every
enabled server on each chat turn -- a stored ``http://169.254.169.254`` would turn
the bot into an SSRF proxy that fires once per conversation. Discover is *immediate*
SSRF: it handshakes whatever URL it is handed, so the guard must sit in front of the
egress rather than behind it.

Ports ALT tests/test_config_mcp_servers.py (the PUT cases + discover-rejects-internal)
and the three discover cases from ALT tests/test_config_router.py (url required, tools
on success, failure -> 502) -- they lived over there only because ALT's config router
was still one monolith.

Offline and deterministic exactly as ALT's: numeric IPs mean ``assert_public_url``
resolves without a real DNS round-trip, and both boundaries -- ``save_mcp_servers``
and ``transport.discover_server`` -- are spied, so neither a store write nor a
socket is attempted (TestClient without ``with`` -> no lifespan -> no DB). The
cleaning logic behind the save spy (meta strip, primary restore) is pinned in the P2
loader tests; what is under test here is the endpoints' own gates.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from boerdi.main import create_app
from boerdi.services import config_loader
from boerdi.services.mcp import transport
from boerdi.settings import get_settings

_AUTH = {"X-Studio-Key": "k-studio-testkey"}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()
    return TestClient(create_app())  # no context manager -> lifespan not run


@pytest.fixture()
def saved(monkeypatch) -> list[list]:
    """Spy on the persistence boundary; returns the list of payloads written.

    Since Paket 4 (D5) the boundary also takes ``expected_version`` and answers
    the new version; the spy records the former in ``_SEEN_VERSIONS``.
    """
    calls: list[list] = []
    _SEEN_VERSIONS.clear()
    _SEEN_CREATE.clear()

    async def _save(servers, *, expected_version=None, create_only=False):
        calls.append(servers)
        _SEEN_VERSIONS.append(expected_version)
        _SEEN_CREATE.append(create_only)
        return 4

    monkeypatch.setattr(config_loader, "save_mcp_servers", _save)
    return calls


_SEEN_VERSIONS: list[int | None] = []
_SEEN_CREATE: list[bool] = []


@pytest.fixture()
def discovered(monkeypatch) -> list[str]:
    """Spy on the MCP network boundary; returns the URLs a handshake was tried against."""
    calls: list[str] = []

    async def _discover(url: str) -> dict:
        calls.append(url)
        return {"server": {"name": "Fremd", "description": "Ein Server."},
                "tools": [{"name": "t1", "description": "d"}]}

    monkeypatch.setattr(transport, "discover_server", _discover)
    return calls


def _body(url: str, server_id: str = "extra") -> dict:
    return {"servers": [{
        "id": server_id, "name": "X", "url": url, "enabled": True, "tools": [],
    }]}


def test_put_rejects_internal_url(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://169.254.169.254/mcp"))  # cloud metadata
    assert r.status_code == 400
    assert saved == []  # the rejection must happen BEFORE the write


def test_put_rejects_private_url(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://10.1.2.3/mcp"))
    assert r.status_code == 400
    assert saved == []


def test_put_names_the_offending_server_in_the_error(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://10.1.2.3/mcp", server_id="kaputt"))
    assert "kaputt" in r.json()["detail"]


def test_put_accepts_public_url_and_hands_the_payload_over_verbatim(client, saved) -> None:
    body = _body("http://8.8.8.8/mcp")
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 200
    # ``version`` since Paket 4 (D5): what the store answered.
    assert r.json() == {"status": "saved", "count": 1, "version": 4}
    # The router only validates. Stripping meta fields and restoring the primary
    # is the loader's job, so it must receive the payload untouched.
    assert saved == [body["servers"]]


def test_put_hands_the_expected_version_to_the_store(client, saved) -> None:
    # Paket 4, D5: the Studio sends the version it loaded.
    body = {**_body("http://8.8.8.8/mcp"), "expected_version": 3}
    assert client.put("/api/config/mcp-servers", headers=_AUTH, json=body).status_code == 200
    assert _SEEN_VERSIONS == [3]


def test_put_hands_create_to_the_store(client, saved) -> None:
    # Paket 20 (A3): ohne bekannte Version legt das Studio nur an, statt blind zu überschreiben.
    body = {**_body("http://8.8.8.8/mcp"), "create": True}
    assert client.put("/api/config/mcp-servers", headers=_AUTH, json=body).status_code == 200
    assert (_SEEN_VERSIONS, _SEEN_CREATE) == ([None], [True])


def test_a_conflict_is_a_409_with_who_and_when(client, monkeypatch) -> None:
    from datetime import UTC, datetime

    from boerdi.services.config_conflict import ConfigConflict

    async def _save(servers, *, expected_version=None, create_only=False):
        raise ConfigConflict("05-knowledge/mcp-servers", {
            "version": 5, "updated_by": "studio",
            "updated_at": datetime(2026, 10, 3, 20, 41, tzinfo=UTC)})

    monkeypatch.setattr(config_loader, "save_mcp_servers", _save)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json={**_body("http://8.8.8.8/mcp"), "expected_version": 3})
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["version"] == 5 and d["updated_by"] == "studio"
    assert d["updated_at"].startswith("2026-10-03T20:41")
    assert d["message"]


def test_get_names_the_version_in_a_header(client, monkeypatch) -> None:
    # The body stays a list (only the Studio reads it, but a list is the
    # contract); the version rides in ``X-Config-Version``.
    from boerdi.services.mcp import tool_descriptions

    async def _read(key):
        return {"servers": []}, 7

    async def _load():
        return []

    monkeypatch.setattr(config_loader, "read_area", _read)
    monkeypatch.setattr(tool_descriptions, "load_mcp_servers_with_descriptions", _load)
    r = client.get("/api/config/mcp-servers", headers=_AUTH)
    assert r.status_code == 200
    assert r.headers["X-Config-Version"] == "7"


def test_put_skips_primary_url_validation_for_the_env_default(client, saved, monkeypatch) -> None:
    # The env default (MCP_SERVER_URL) may deliberately point inside the network; the
    # studio echoes it back unchanged, and save_mcp_servers does not persist it.
    monkeypatch.setenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
    get_settings.cache_clear()
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://127.0.0.1:8000/mcp", server_id="wlo-mcp"))
    assert r.status_code == 200
    assert len(saved) == 1


def test_put_checks_a_primary_url_entered_in_the_studio(client, saved) -> None:
    """Plan 2026-12-09, S10: a primary URL set in the studio is stored and then gets the
    personal sign-in of every user — it passes the same public-URL gate as any server."""
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://10.0.0.5/mcp", server_id="wlo-mcp"))
    assert r.status_code == 400
    assert saved == []


def test_put_rejects_an_unknown_server_line(client, saved) -> None:
    body = _body("https://93.184.216.34/mcp", server_id="wlo-mcp")
    body["servers"][0]["vertrag"] = "v9"
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 422
    assert saved == []


def test_put_ignores_servers_without_a_url(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=_body(""))
    assert r.status_code == 200
    assert len(saved) == 1


def test_put_requires_the_studio_key(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", json=_body("http://8.8.8.8/mcp"))
    assert r.status_code == 401
    assert saved == []


def test_put_rejects_a_non_dict_server_entry(client, saved) -> None:
    """``list[dict]`` is the type gate, so a non-dict never reaches the handler
    (which is why the handler's own isinstance branch is unreachable)."""
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json={"servers": ["kein-dict"]})
    assert r.status_code == 422
    assert saved == []


# ── POST /mcp-servers/discover: a one-off handshake with the SSRF guard in front ──


def test_discover_requires_a_url(client, discovered) -> None:
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH)
    assert r.status_code == 400
    # C1-e3: die Meldung folgt `Accept-Language`; ohne Header ist Deutsch die
    # Vorgabe. Gepinnt werden BEIDE Sprachen — der Katalog-Test allein belegt
    # nicht, dass die Wahl den Endpunkt erreicht.
    assert r.json()["detail"] == "Bitte eine Server-URL angeben."
    assert discovered == []  # no URL -> nothing is handshaked


def test_discover_url_message_follows_accept_language(client, discovered) -> None:
    r = client.post(
        "/api/config/mcp-servers/discover",
        headers={**_AUTH, "Accept-Language": "en-GB"},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Please provide a server URL."


def test_discover_rejects_an_internal_url(client, discovered) -> None:
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://10.0.0.5/mcp"})
    assert r.status_code == 400
    assert discovered == []  # the guard blocks BEFORE the egress, not after
    # Paket 9: the reason in the studio's language, not the guard's English.
    assert "nicht erlaubt" in r.json()["detail"]
    assert "Internal" not in r.json()["detail"]


def test_discover_returns_the_tools_on_success(client, discovered) -> None:
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://8.8.8.8/mcp"})
    assert r.status_code == 200
    # Servername und Kurzbeschreibung kommen dazu (Studio „Server hinzufügen“ füllt damit vor);
    # die Liste ``tools`` bleibt in ihrer Form.
    assert r.json() == {"url": "http://8.8.8.8/mcp",
                        "server": {"name": "Fremd", "description": "Ein Server."},
                        "tools": [{"name": "t1", "description": "d"}]}
    assert discovered == ["http://8.8.8.8/mcp"]  # handshaked exactly the given URL


def test_discover_markiert_was_die_laufzeit_verwerfen_wuerde(client, monkeypatch) -> None:
    """Review m2: ein zu großes Schema verwirft die Laufzeit — das Studio soll es sagen."""
    from boerdi.domain.fremdwerkzeug import SCHEMA_HOECHSTENS

    riesig = {"type": "object", "properties": {  # je Text ≤ 2000, zusammen zu groß
        f"p{i}": {"description": "x" * 1000} for i in range(SCHEMA_HOECHSTENS // 1000 + 1)}}

    async def _discover(url: str) -> dict:
        return {"server": {"name": "", "description": ""},
                "tools": [{"name": "ok", "description": ""},
                          {"name": "gross", "description": "", "input_schema": riesig}]}

    monkeypatch.setattr(transport, "discover_server", _discover)
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://8.8.8.8/mcp"})
    tools = {t["name"]: t for t in r.json()["tools"]}
    assert "verworfen" not in tools["ok"]
    assert tools["gross"]["verworfen"] == "schema_zu_gross"


def test_discover_bereinigt_fremde_beschreibungen_und_meldet_ungueltige_namen(
        client, monkeypatch) -> None:
    """Review 2, MINOR-2 / Review 3, MINOR-3: am Endpunkt bereinigt; ein Name mit unsichtbaren
    Zeichen wird nicht umgeschrieben, sondern als verworfen gemeldet."""
    schlecht = "such" + chr(0x200B)

    async def _discover(url: str) -> dict:
        return {"server": {"name": "", "description": ""},
                "tools": [{"name": "a", "description": "x" + chr(10) + "y" + chr(0x202E)},
                          {"name": schlecht, "description": ""}]}

    monkeypatch.setattr(transport, "discover_server", _discover)
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://8.8.8.8/mcp"})
    a, b = r.json()["tools"]
    assert a["description"] == "x y" and "verworfen" not in a
    # Review 4, NIT-5: der verworfene Name wird nur bereinigt angezeigt.
    assert b["name"] == "such" and b["verworfen"] == "name_ungueltig"


def test_discover_prueft_den_namen_nicht_im_event_loop(client, monkeypatch) -> None:
    """Paket 4, C5 (externes Audit F17c): ``getaddrinfo`` blockierte den
    Event-Loop — samt jedem Chat-Zug auf diesem Worker, solange ein langsamer
    Nameserver brauchte."""
    import threading

    from boerdi.api import config as config_api

    faeden: dict[str, int] = {}
    monkeypatch.setattr(config_api, "assert_public_url",
                        lambda url: faeden.setdefault("pruefung", threading.get_ident()))

    async def _discover(url: str) -> dict:
        faeden["schleife"] = threading.get_ident()
        return {"server": {"name": "", "description": ""}, "tools": []}

    monkeypatch.setattr(transport, "discover_server", _discover)
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://8.8.8.8/mcp"})
    assert r.status_code == 200
    assert faeden["pruefung"] != faeden["schleife"]


def test_discover_maps_a_connection_failure_to_502(client, monkeypatch, caplog) -> None:
    async def _boom(url: str) -> list[dict[str, str]]:
        raise RuntimeError("kaputt")

    monkeypatch.setattr(transport, "discover_server", _boom)
    with caplog.at_level(logging.WARNING, logger="boerdi.api.config"):
        r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                        params={"url": "http://8.8.8.8/mcp"})
    assert r.status_code == 502
    assert "Verbindung fehlgeschlagen" in r.json()["detail"]
    # Paket 18E: der Grund stand nur im Studio-Text — jetzt auch im Log (Fehlerart).
    meldungen = [r.getMessage() for r in caplog.records]
    assert any("8.8.8.8" in m and "RuntimeError" in m for m in meldungen), meldungen


def test_discover_detail_traegt_keinen_fremdtext(client, monkeypatch) -> None:
    """Paket 19 (N-12): ``error=e`` brachte den Text des Servers ins Studio — ein ``McpError``
    wiederholt mitunter die Eingabe. Jetzt der Grund ohne Fremdtext und die Fehlernummer."""
    from mcp.shared.exceptions import McpError
    from mcp.types import ErrorData

    async def _boom(url: str) -> list[dict[str, str]]:
        raise McpError(ErrorData(code=-32603, message="Interner Fehler bei KANARIE7Q"))

    monkeypatch.setattr(transport, "discover_server", _boom)
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://8.8.8.8/mcp"})
    assert r.status_code == 502
    detail = r.json()["detail"]
    assert "KANARIE7Q" not in detail
    assert "McpError" in detail and "Fehlernummer" in detail


# ── the OTHER two write paths into the same document ────────────────────────
# The registry lives in the config area ``05-knowledge/mcp-servers``, and two
# generic endpoints can write any area: ``PUT /config/data/{area}`` (the 9-3
# schema form) and ``PUT /config/file`` (its raw-text tab). Both reach the same
# stored URLs the backend POSTs to on every chat turn, so the gate above is only
# a gate if it also covers them -- otherwise an editor just uses the other tab.


@pytest.fixture()
def area_written(monkeypatch) -> list[tuple]:
    """Spy on the generic area write boundary."""
    calls: list[tuple] = []

    async def _write(area_key, data, updated_by="studio", **_condition):  # D5: version
        calls.append((area_key, data))
        return 1

    monkeypatch.setattr(config_loader, "write_area", _write)
    return calls


@pytest.fixture()
def file_written(monkeypatch) -> list[tuple]:
    """Spy on the raw-text write boundary."""
    calls: list[tuple] = []

    async def _write(rel_path, content, **_condition):  # Paket 4 D5: version/create
        calls.append((rel_path, content))
        return 1

    monkeypatch.setattr(config_loader, "write_config_file", _write)
    return calls


def _doc(url: str, server_id: str = "extra") -> dict:
    servers = [{"id": server_id, "name": "X", "url": url, "enabled": True}]
    if server_id != "wlo-mcp":
        # MCP-Review 2026-12-11 (Befund 7): ohne den Hauptserver lehnt der Bereich ab
        servers.insert(0, {"id": "wlo-mcp", "name": "WLO", "enabled": True})
    return {"servers": servers}


def test_generic_area_put_rejects_internal_url(client, area_written) -> None:
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": _doc("http://169.254.169.254/mcp")})
    assert r.status_code == 400
    assert "extra" in r.json()["detail"]
    assert area_written == []


def test_generic_area_put_accepts_public_url(client, area_written) -> None:
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": _doc("http://8.8.8.8/mcp")})
    assert r.status_code == 200
    assert len(area_written) == 1


def test_generic_area_put_rejects_the_env_default_as_primary_url(
        client, area_written, monkeypatch) -> None:
    """Review 10.12. (2): the area editor stores the document as is — a written-out default
    would silently win once MCP_SERVER_URL changes. Left out, the default applies."""
    monkeypatch.setenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
    get_settings.cache_clear()
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": _doc("http://127.0.0.1:8000/mcp/", server_id="wlo-mcp")})
    assert r.status_code == 400
    assert area_written == []


def test_generic_area_put_checks_an_entered_primary_url(client, area_written) -> None:
    """Plan 2026-12-09, S10: the area editor writes the YAML as is — an internal primary URL
    there would take effect, so it meets the same gate as the registry PUT."""
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": _doc("http://127.0.0.1:8000/mcp", server_id="wlo-mcp")})
    assert r.status_code == 400
    assert area_written == []


def test_generic_area_put_leaves_other_areas_alone(client, area_written) -> None:
    # The check is per area, not a global "no private URL anywhere": a display
    # rule or a tour step may legitimately carry any string at all.
    r = client.put("/api/config/data/01-base/device-config", headers=_AUTH,
                   json={"data": {"url": "http://10.1.2.3/x"}})
    assert r.status_code == 200
    assert len(area_written) == 1


def test_raw_file_put_rejects_internal_url(client, file_written) -> None:
    r = client.put("/api/config/file", headers=_AUTH, json={
        "path": "05-knowledge/mcp-servers.yaml",
        "content": "servers:\n  - id: extra\n    url: http://169.254.169.254/mcp\n",
    })
    assert r.status_code == 400
    assert file_written == []


def test_raw_file_put_accepts_public_url(client, file_written) -> None:
    r = client.put("/api/config/file", headers=_AUTH, json={
        "path": "05-knowledge/mcp-servers.yaml",
        # MCP-Review 2026-12-11 (Befund 7): der Hauptserver-Eintrag gehört dazu
        "content": ("servers:\n  - id: wlo-mcp\n"
                    "  - id: extra\n    url: http://8.8.8.8/mcp\n"),
    })
    assert r.status_code == 200
    assert len(file_written) == 1


def _im_ereignis_loop() -> bool:
    import asyncio
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


def test_put_loest_die_adressen_ausserhalb_des_ereignis_loops_auf(client, saved,
                                                                  monkeypatch) -> None:
    # Paket 20 (B1): ``getaddrinfo`` blockiert — im Loop hielte ein langsamer DNS den
    # ganzen Prozess an, nicht nur diesen Aufruf.
    from boerdi.api import config_guards
    im_loop: list[bool] = []
    monkeypatch.setattr(config_guards, "assert_public_url",
                        lambda url: im_loop.append(_im_ereignis_loop()))
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=_body("http://8.8.8.8/mcp"))
    assert r.status_code == 200
    assert im_loop == [False]


def test_wiederherstellen_prueft_ausserhalb_des_ereignis_loops(monkeypatch) -> None:
    # Paket 20 (B1): die Restore-Prüfung löst je weiterem MCP-Server eines ZIPs Namen auf.
    import asyncio

    from boerdi.api import config_snapshots

    class _Halt(Exception):
        pass

    im_loop: list[bool] = []

    def _pruefe(areas, lang):
        im_loop.append(_im_ereignis_loop())
        raise _Halt

    monkeypatch.setattr(config_snapshots, "_lies_zip", lambda blob, lang: {})
    monkeypatch.setattr(config_snapshots, "pruefe_bereiche", _pruefe)
    with pytest.raises(_Halt):
        asyncio.run(config_snapshots._apply_config(b"", "de"))
    assert im_loop == [False]


def test_put_data_prueft_ausserhalb_des_ereignis_loops(client, monkeypatch) -> None:
    # Paket 20 (B1): derselbe Wächter am Bereichs-Speichern (``PUT /config/data``).
    from fastapi import HTTPException

    from boerdi.api import config as config_api
    im_loop: list[bool] = []

    def _waechter(key, data, lang):
        im_loop.append(_im_ereignis_loop())
        raise HTTPException(400, "gestoppt")  # vor dem Schreiben: kein Store nötig

    monkeypatch.setattr(config_api, "_assert_area_document_safe", _waechter)
    r = client.put("/api/config/data/01-base/welcome-config", headers=_AUTH, json={"data": {}})
    assert r.status_code == 400
    assert im_loop == [False]


def test_create_auf_eine_vorhandene_liste_sagt_es_gibt_sie_schon(client, monkeypatch) -> None:
    # Review Paket 20 (5): wie ``/config/data`` die Meldung „gibt es schon“, nicht „geändert von“.
    from datetime import UTC, datetime

    from boerdi.services.config_conflict import ConfigConflict

    async def _save(servers, *, expected_version=None, create_only=False):
        raise ConfigConflict("05-knowledge/mcp-servers", {
            "version": 5, "updated_by": "studio",
            "updated_at": datetime(2026, 10, 31, 20, 0, tzinfo=UTC)})

    monkeypatch.setattr(config_loader, "save_mcp_servers", _save)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json={**_body("http://8.8.8.8/mcp"), "create": True})
    assert r.status_code == 409
    assert r.json()["detail"]["version"] == 5
    assert "schon" in r.json()["detail"]["message"]


# ── Review 4, MINOR-7: Kennungen mit demselben Modellpräfix ──────────────────────
def test_put_lehnt_kennungen_mit_demselben_modellpraefix_ab(client, saved) -> None:
    body = {"servers": [
        {"id": "a.b", "name": "X", "url": "http://8.8.8.8/mcp", "enabled": True},
        {"id": "a_b", "name": "Y", "url": "http://8.8.4.4/mcp", "enabled": True},
    ]}
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 422
    assert "a.b" in r.json()["detail"] and "a_b" in r.json()["detail"]
    assert saved == []


def test_generic_area_put_lehnt_kennungen_mit_demselben_modellpraefix_ab(
        client, area_written) -> None:
    doc = {"servers": [
        {"id": "a.b", "name": "X", "url": "http://8.8.8.8/mcp", "enabled": True},
        {"id": "a_b", "name": "Y", "url": "http://8.8.4.4/mcp", "enabled": True},
    ]}
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH, json={"data": doc})
    assert r.status_code == 422
    assert area_written == []


def test_put_lehnt_dieselbe_kennung_zweimal_ab(client, saved) -> None:
    """Review 5, MINOR-1."""
    body = {"servers": [
        {"id": "x", "name": "X", "url": "http://8.8.8.8/mcp", "enabled": True},
        {"id": "x", "name": "Y", "url": "http://8.8.4.4/mcp", "enabled": True},
    ]}
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 422
    assert saved == []


def test_a_changed_primary_is_fetched_again_right_away(client, saved, monkeypatch) -> None:
    """Plan 2026-12-09, S11: after switching the primary in the studio the saving process
    fetches the new tool list at once (the others on their next tick)."""
    from boerdi.services.mcp import faehigkeiten, tool_descriptions
    abrufe: list[str] = []

    async def _nachfragen() -> bool:
        abrufe.append("ja")
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _nachfragen)
    from boerdi.api import config as api_config
    gestartet: list[str] = []

    def _im_hintergrund(coro):
        gestartet.append(coro.__qualname__)
        coro.close()

    monkeypatch.setattr(api_config, "_spawn_background", _im_hintergrund)
    _handschlag(monkeypatch, software="edu-sharing-mcp", tools=["search_all"])
    tool_descriptions._TOOL_DESC_CACHE["x"] = (0.0, {})
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 200
    assert abrufe == ["ja"] and not tool_descriptions._TOOL_DESC_CACHE
    # Nutzer 10.12.: beim Einbinden einmal prüfen, ob der neue Server ein Vokabular führt
    assert gestartet == ["vokabular_einbinden"]


def test_an_unchanged_primary_is_not_fetched_again(client, saved, monkeypatch) -> None:
    from boerdi.services.mcp import faehigkeiten
    abrufe: list[str] = []

    async def _nachfragen() -> bool:
        abrufe.append("ja")
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _nachfragen)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="extra"))
    assert r.status_code == 200 and abrufe == []


def test_put_rejects_credentials_in_the_primary_url(client, saved) -> None:
    """Review 10.12. (2): user info would be shown in the studio list in clear text."""
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://u:p@93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 400
    assert saved == []


def test_put_requires_https_for_a_primary_url_entered_in_the_studio(client, saved) -> None:
    """Review 10.12. (3): sign-in blocks, session cookies and the service token go there."""
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 400
    assert saved == []


def test_a_put_without_the_primary_keeps_its_studio_address(client, saved, monkeypatch) -> None:
    """Review 10.12. (3): save_mcp_servers keeps the stored studio URL when the body lacks the
    primary — that is no switch, so nothing is forgotten or fetched."""
    from boerdi.api import config as api_config
    from boerdi.services.mcp import faehigkeiten
    abrufe: list[str] = []

    async def _nachfragen() -> bool:
        abrufe.append("ja")
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _nachfragen)
    monkeypatch.setattr(api_config, "hauptserver_adresse", lambda: "https://studio.example/mcp")
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="extra"))
    assert r.status_code == 200 and abrufe == []


def _handschlag(monkeypatch, *, software: str = "", tools: list[str] | None = None,
                fehler: Exception | None = None) -> list[str]:
    """Der Handschlag am neuen Hauptserver (Review 10.12., Befund 3)."""
    gefragt: list[str] = []

    async def _discover(url: str) -> dict:
        gefragt.append(url)
        if fehler is not None:
            raise fehler
        return {"server": {"name": software, "description": "", "software": software},
                "tools": [{"name": n, "description": ""} for n in tools or []]}

    monkeypatch.setattr(transport, "discover_server", _discover)
    return gefragt


def _ohne_nachfrage(monkeypatch) -> None:
    from boerdi.api import config as api_config
    from boerdi.services.mcp import faehigkeiten

    async def _nachfragen() -> bool:
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _nachfragen)
    monkeypatch.setattr(api_config, "_spawn_background", lambda coro: coro.close())


def test_ein_neuer_hauptserver_ohne_antwort_wird_nicht_gespeichert(client, saved, monkeypatch):
    """Review 10.12. (Befund 3): https://example.org/mcp wurde gespeichert, und der Chat sagte
    danach für alle „nicht erreichbar“. Jetzt: erst der Handschlag, dann das Speichern."""
    gefragt = _handschlag(monkeypatch, fehler=ConnectionError("weg"))
    _ohne_nachfrage(monkeypatch)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 400 and "antwortet" in r.json()["detail"]
    assert gefragt == ["https://93.184.216.34/mcp"]
    assert saved == []


def test_ein_fremder_server_wird_nicht_hauptserver(client, saved, monkeypatch):
    """Vorschlag C: Hauptserver nur aus der edu-sharing-Familie (WLO-MCP oder edu-sharing-mcp)."""
    _handschlag(monkeypatch, software="wetter", tools=["get_weather"])
    _ohne_nachfrage(monkeypatch)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 400 and "edu-sharing" in r.json()["detail"]
    assert saved == []


@pytest.mark.parametrize(("software", "tools"), [
    ("wlo-mcp", ["search_wlo_all"]),
    ("edu-sharing-mcp", ["search_all"]),
    # unbekannter Name, bekannte Werkzeuge
    ("vorschaltrechner", ["search_all", "get_node_details"]),
])
def test_ein_server_der_familie_wird_gespeichert(client, saved, monkeypatch, software, tools):
    _handschlag(monkeypatch, software=software, tools=tools)
    _ohne_nachfrage(monkeypatch)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("https://93.184.216.34/mcp", server_id="wlo-mcp"))
    assert r.status_code == 200 and len(saved) == 1


def test_die_vorgabe_und_eine_unveraenderte_adresse_brauchen_keinen_handschlag(
        client, saved, monkeypatch):
    gefragt = _handschlag(monkeypatch, fehler=ConnectionError("weg"))
    _ohne_nachfrage(monkeypatch)
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json={"servers": [{"id": "wlo-mcp", "name": "WLO", "url": "", "enabled": True}]})
    assert r.status_code == 200 and gefragt == []


# ── MCP-Review 2026-12-11, Befund 5: Zugangsdaten in der Adresse eines weiteren Servers ──
# Die Liste zeigt die Adresse im Klartext, die Werkzeugsuche trug sie in der Abfrage (Zugriffslog).

def test_put_rejects_credentials_in_a_further_server_url(client, saved) -> None:
    r = client.put("/api/config/mcp-servers", headers=_AUTH,
                   json=_body("http://nutzer:geheim@8.8.8.8/mcp", server_id="mit-login"))
    assert r.status_code == 400
    assert "mit-login" in r.json()["detail"] and "geheim" not in r.json()["detail"]
    assert saved == []


def test_discover_rejects_credentials_in_the_url(client, discovered) -> None:
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    json={"url": "http://nutzer:geheim@8.8.8.8/mcp"})
    assert r.status_code == 400
    assert "Zugangsdaten" in r.json()["detail"] and "geheim" not in r.json()["detail"]
    assert discovered == []


def test_discover_rejects_credentials_in_the_query_too(client, discovered) -> None:
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    params={"url": "http://nutzer:geheim@8.8.8.8/mcp"})
    assert r.status_code == 400
    assert "Zugangsdaten" in r.json()["detail"]
    assert discovered == []


def test_discover_takes_the_url_from_the_body(client, discovered) -> None:
    """Im Rumpf statt in der Abfrage: Adressen landen sonst in Zugriffslogs."""
    r = client.post("/api/config/mcp-servers/discover", headers=_AUTH,
                    json={"url": "http://8.8.8.8/mcp"})
    assert r.status_code == 200
    assert discovered == ["http://8.8.8.8/mcp"]


# ── MCP-Review 2026-12-11, Befund 6: dasselbe Modell-Tor wie die übrigen Speicherwege ──

def test_put_checks_the_document_against_the_area_model(client, saved) -> None:
    """``tools`` als Text statt Liste machte die Zuordnung zum Teilwort-Vergleich
    (``tool_name in server_tools``)."""
    body = _body("http://8.8.8.8/mcp")
    body["servers"][0]["tools"] = "search_wlo_all"
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["servers", 0, "tools"]
    assert saved == []


def test_put_lets_the_studios_display_fields_through(client, saved) -> None:
    """Die Anzeigefelder des Studios (``_UI_META_KEYS``) entfernt erst der Lader."""
    body = _body("http://8.8.8.8/mcp")
    body["servers"][0]["tool_descriptions"] = {"t1": "d"}
    r = client.put("/api/config/mcp-servers", headers=_AUTH, json=body)
    assert r.status_code == 200



# ── MCP-Review 2026-12-11, Befund 7: Formular und Rohtext schützen den Hauptserver wie die Liste ──

def test_generic_area_put_rejects_a_document_without_the_primary(client, area_written) -> None:
    """Ohne ``wlo-mcp`` fände der Chat keinen Hauptserver — „nicht erreichbar“ für alle."""
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": {"servers": [{"id": "extra", "url": "http://8.8.8.8/mcp"}]}})
    assert r.status_code == 400
    assert "wlo-mcp" in r.json()["detail"]
    assert area_written == []


def test_raw_text_put_rejects_a_document_without_the_primary(client, file_written) -> None:
    r = client.put("/api/config/file", headers=_AUTH, json={
        "path": "05-knowledge/mcp-servers.yaml",
        "content": "servers:\n  - id: extra\n    url: http://8.8.8.8/mcp\n"})
    assert r.status_code == 400
    assert file_written == []


def test_generic_area_put_needs_the_handshake_for_a_new_primary(
        client, area_written, monkeypatch) -> None:
    """Dieselbe Prüfung wie ``PUT /mcp-servers``: antwortet unter der neuen Adresse kein Server
    der edu-sharing-Familie, wird nicht gespeichert."""
    gefragt: list[str] = []

    async def _kein_server(url: str) -> dict:
        gefragt.append(url)
        raise ConnectionError("niemand da")

    monkeypatch.setattr(transport, "discover_server", _kein_server)
    r = client.put("/api/config/data/05-knowledge/mcp-servers", headers=_AUTH,
                   json={"data": _doc("https://8.8.8.8/mcp", server_id="wlo-mcp")})
    assert r.status_code == 400
    assert gefragt == ["https://8.8.8.8/mcp"]
    assert area_written == []
