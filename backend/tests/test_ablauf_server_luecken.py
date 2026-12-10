"""Plan 2026-12-09 (G-5): ein Ablauf, dessen Werkzeug-Schritte der angebundene MCP-Server nicht
führt, wird weder angeboten noch gestartet — er schlüge sonst mitten im Lauf fehl."""

from __future__ import annotations

import pytest

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf import ausloeser, server_luecken
from boerdi.services.mcp import faehigkeiten


@pytest.fixture(autouse=True)
def _frisch():
    faehigkeiten.vergessen()
    yield
    faehigkeiten.vergessen()


def _ablauf(*werkzeuge: str) -> AblaufArea:
    schritte = [{"id": f"s{i}", "typ": "werkzeug", "werkzeug": w}
                for i, w in enumerate(werkzeuge)]
    schritte.append({"id": "ende", "typ": "ende"})
    return AblaufArea.model_validate(
        {"id": "probe", "titel": {"de": "Probe"}, "schritte": schritte})


def _server(*namen: str, software: str = "edu-sharing-mcp") -> None:
    assert faehigkeiten.uebernehmen(
        [{"name": n, "input_schema": {"properties": {"x": {}}}} for n in namen], software=software)


def test_ohne_bekannte_serverliste_fehlt_nichts():
    assert server_luecken.fehlende_werkzeuge(_ablauf("search_wlo_all")) == []


def test_ein_lesender_schritt_den_der_server_fuehrt_ist_da():
    _server("search_all")
    assert server_luecken.fehlende_werkzeuge(_ablauf("search_wlo_all")) == []


def test_ein_schreibender_schritt_den_der_server_nicht_fuehrt_fehlt():
    _server("search_all")
    assert server_luecken.fehlende_werkzeuge(
        _ablauf("search_wlo_all", "wlo_create_collection_tree")) == ["wlo_create_collection_tree"]


def test_ein_dienst_braucht_die_werkzeuge_die_er_ruft():
    _server("search_all")
    assert server_luecken.fehlende_werkzeuge(_ablauf("abdeckung_zaehlen")) == \
        ["count_wlo_content_matches"]


def test_ein_reiner_dienst_braucht_nichts_vom_server():
    _server("search_all")
    assert server_luecken.fehlende_werkzeuge(_ablauf("gliederung_in_wlo")) == []


def test_die_voraussetzung_heisst_server(monkeypatch):
    _server("search_all")
    ablauf = _ablauf("wlo_create_collection_tree")
    assert ausloeser.fehlt(ablauf) == "server"
    assert not ausloeser.erfuellt(ablauf)
