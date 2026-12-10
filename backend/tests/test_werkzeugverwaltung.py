"""Plan 2026-12-09, Werkzeugverwaltung (WV): die Studio-Seite „Werkzeuge“ zeigt den angebundenen
MCP-Server, was er nicht führt (Werkzeuge, Parameter, Abläufe) und holt seine Liste auf Knopfdruck
neu — mit dem Unterschied zur vorigen."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services import agent_tool_overview as ov
from boerdi.services import agent_tools
from boerdi.services.ablauf import ausloeser
from boerdi.services.mcp import faehigkeiten, werkzeug_abgleich
from boerdi.settings import get_settings


@pytest.fixture(autouse=True)
def _quellen(monkeypatch):
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: False)
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    faehigkeiten.vergessen()
    yield
    faehigkeiten.vergessen()


def _neu(*werkzeuge: tuple[str, tuple[str, ...]]) -> None:
    assert faehigkeiten.uebernehmen(
        [{"name": n, "input_schema": {"properties": {p: {} for p in ps}}} for n, ps in werkzeuge],
        software="edu-sharing-mcp")


def _zeile(liste: dict, name: str) -> dict:
    return next(t for t in liste["tools"] if t["name"] == name)


# ── Server-Angaben ─────────────────────────────────────────────────────


def test_ohne_serverliste_sagt_die_seite_es():
    server = ov.werkzeugliste()["server"]
    assert server["known"] is False
    assert server["line"] == "wlo-1.8" and server["contract"] == "auto"
    assert server["catalog_missing"] == []


def test_der_neue_server_mit_linie_und_luecken():
    _neu(("search_all", ("query",)))
    server = ov.werkzeugliste()["server"]
    assert server["known"] and server["line"] == "core"
    assert server["software"] == "edu-sharing-mcp" and server["tool_count"] == 1
    assert "wlo_create_collection_tree" in server["catalog_missing"]
    assert "search_wlo_all" not in server["catalog_missing"]
    assert server["fetched_at"]


def test_fehlende_parameter_stehen_an_der_zeile():
    _neu(("search_all", ("query",)))
    sperren = _zeile(ov.werkzeugliste(), "search_wlo_all")["locks"]
    params = next(s for s in sperren if s["code"] == "server_params")["params"]
    assert params and "query" not in params


# ── Abläufe als Zeilen ─────────────────────────────────────────────────


def _ablauf(ablauf_id: str, werkzeug: str, ausloeser_art: str = "agent") -> AblaufArea:
    return AblaufArea.model_validate({
        "id": ablauf_id, "titel": {"de": ablauf_id.capitalize()}, "aktiv": True,
        "ausloeser": [{"art": ausloeser_art}],
        "schritte": [{"id": "s", "typ": "werkzeug", "werkzeug": werkzeug},
                     {"id": "ende", "typ": "ende"}]})


def test_ablaeufe_stehen_mit_ihren_luecken_in_der_liste(monkeypatch):
    monkeypatch.setattr(ausloeser, "katalog", lambda: [
        _ablauf("suche", "search_wlo_all"), _ablauf("baum", "wlo_create_collection_tree")])
    _neu(("search_all", ("query",)))
    liste = ov.werkzeugliste()
    suche, baum = _zeile(liste, "ablauf-suche"), _zeile(liste, "ablauf-baum")
    assert suche["kind"] == baum["kind"] == "workflow"
    assert not [s for s in suche["locks"] if s["code"] == "server_lacks"]
    assert {"code": "server_lacks", "tools": ["wlo_create_collection_tree"]} in baum["locks"]
    assert not baum["offered"]


def test_ein_ablauf_ohne_ki_ausloeser_sagt_es(monkeypatch):
    monkeypatch.setattr(ausloeser, "katalog", lambda: [_ablauf("knopf", "search_wlo_all", "knopf")])
    zeile = _zeile(ov.werkzeugliste(), "ablauf-knopf")
    assert {"code": "no_agent_trigger"} in zeile["locks"] and not zeile["offered"]


# ── Neu abrufen mit Unterschied ────────────────────────────────────────


def test_der_unterschied_zweier_listen():
    vorher = {"a": frozenset({"x"}), "b": frozenset({"y"})}
    nachher = {"a": frozenset({"x", "z"}), "c": frozenset()}
    assert werkzeug_abgleich.unterschied(vorher, nachher) == {
        "added": ["c"], "removed": ["b"],
        "changed": [{"name": "a", "added_params": ["z"], "removed_params": []}]}


def test_neu_abrufen_holt_die_liste_und_meldet_den_unterschied(monkeypatch):
    _neu(("search_all", ("query",)))

    async def _fragen() -> bool:
        _neu(("search_all", ("query", "discipline")), ("get_node_details", ("nodeId",)))
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _fragen)
    ergebnis = asyncio.run(werkzeug_abgleich.neu_abrufen())
    assert ergebnis["ok"] is True
    assert ergebnis["added"] == ["get_node_details"] and ergebnis["removed"] == []
    assert ergebnis["changed"] == [{"name": "search_wlo_all", "added_params": ["discipline"],
                                    "removed_params": []}]


def test_die_route_verlangt_den_studio_schluessel(monkeypatch):
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()

    async def _abruf() -> dict:
        return {"ok": False, "added": [], "removed": [], "changed": []}

    import boerdi.api.agent_center as api
    monkeypatch.setattr(api, "neu_abrufen", _abruf)
    from boerdi.main import create_app
    client = TestClient(create_app())
    assert client.post("/api/agent-center/tools/refresh").status_code == 401
    antwort = client.post("/api/agent-center/tools/refresh",
                          headers={"X-Studio-Key": "k-studio-testkey"})
    assert antwort.status_code == 200 and antwort.json()["ok"] is False
    get_settings.cache_clear()


# ── Review 10.12. ──────────────────────────────────────────────────────


def test_die_adresse_kommt_ohne_zugangsdaten_und_abfrage_ins_studio(monkeypatch):
    """MAJOR: ``MCP_SERVER_URL`` kann ``nutzer:geheim@`` oder einen Token in der Abfrage tragen."""
    from boerdi.services.mcp import transport
    monkeypatch.setattr(transport, "resolve_mcp_url",
                        lambda *_a, **_k: "https://nutzer:geheim@mcp.example:8443/mcp?token=abc#x")
    url = ov.werkzeugliste()["server"]["url"]
    assert url == "https://mcp.example:8443/mcp"


def test_die_softwarekennung_faellt_mit_dem_verworfenen_stand():
    _neu(("search_all", ("query",)))
    for _ in range(faehigkeiten.FEHLVERSUCHE_BIS_UNBEKANNT):
        faehigkeiten._gescheitert("Test")
    assert not faehigkeiten.bekannt() and faehigkeiten.software() == ""


def test_ein_ablauf_mit_anmeldung_sagt_warum_er_fehlt(monkeypatch):
    ablauf = _ablauf("anlegen", "search_wlo_all")
    ablauf = ablauf.model_copy(update={"voraussetzungen": ["anmeldung"]})
    monkeypatch.setattr(ausloeser, "katalog", lambda: [ablauf])
    zeile = _zeile(ov.werkzeugliste(), "ablauf-anlegen")
    assert {"code": "needs_sign_in"} in zeile["locks"] and not zeile["offered"]


def test_ablauftitel_in_der_sprache_des_studios(monkeypatch):
    ablauf = _ablauf("suche", "search_wlo_all").model_copy(
        update={"titel": {"de": "Suche", "en": "Search"}})
    monkeypatch.setattr(ausloeser, "katalog", lambda: [ablauf])
    assert _zeile(ov.werkzeugliste("en"), "ablauf-suche")["description"] == "Search"


def test_die_simulation_prueft_den_ablauf_auch_wenn_der_server_ein_werkzeug_nicht_fuehrt():
    """Review 10.12., Befund 3: die Simulation stellt Werkzeuge nach — die Lücke des Live-Servers
    zeigt die Seite „Werkzeuge“, nicht jeder Testfall."""
    from boerdi.domain.config_models.ablauf import AblaufTest
    from boerdi.services.ablauf import simulation
    _neu(("search_all", ("query",)))
    ablauf = _ablauf("baum", "wlo_create_collection_tree")
    ergebnis = asyncio.run(simulation.testen(
        ablauf, AblaufTest.model_validate({"name": "t", "werkzeuge": {"s": {"ok": True}}})))
    assert ergebnis.status != simulation.NICHT_GESTARTET, ergebnis


def test_die_server_angaben_gibt_es_einzeln_fuer_die_seite_mcp_server(monkeypatch):
    """Plan 2026-12-09, S12: der Eintrag des Hauptservers unter „Wissen“ zeigt den Stand, ohne
    die ganze Werkzeugliste zu laden."""
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()
    _neu(("search_all", ("query",)))
    from boerdi.main import create_app
    client = TestClient(create_app())
    assert client.get("/api/agent-center/mcp-status").status_code == 401
    antwort = client.get("/api/agent-center/mcp-status",
                         headers={"X-Studio-Key": "k-studio-testkey"}).json()
    assert antwort["line"] == "core" and antwort["tool_count"] == 1
    assert "wlo_create_collection_tree" in antwort["catalog_missing"]
    get_settings.cache_clear()


def test_festgelegte_art_widerspricht_dem_server(monkeypatch):
    """Auswertung 10.12.: edu-sharing-mcp, aber fest „wlo-1.8“ — das Modell bekam kein Werkzeug und
    antwortete „Ich suche …“ ohne Suche. Die Seite muss den Widerspruch zeigen können."""
    from boerdi.services.mcp import faehigkeiten as f

    monkeypatch.setattr(f, "hauptserver_vertrag", lambda: "wlo-1.8")
    monkeypatch.setattr(ov, "hauptserver_vertrag", lambda: "wlo-1.8")
    _neu(("search_all", ("query",)))
    server = ov.server_angaben()
    assert server["contract"] == "wlo-1.8"
    assert server["detected_line"] == "core"


def test_ohne_widerspruch_steht_die_erkannte_linie_gleich():
    _neu(("search_all", ("query",)))
    server = ov.server_angaben()
    assert server["contract"] == "auto" and server["detected_line"] == "core"
