"""Server-Linie des Hauptservers erkennen, seine Werkzeugliste intern lesen (Plan 2026-12-09)."""

from __future__ import annotations

import asyncio

import pytest

from boerdi.domain import mcp_vertrag as v
from boerdi.services.mcp import faehigkeiten, transport
from boerdi.settings import get_settings


@pytest.fixture(autouse=True)
def _frisch():
    faehigkeiten.vergessen()
    yield
    faehigkeiten.vergessen()


def _liste(*namen: str) -> list[dict]:
    return [{"name": n, "input_schema": {"properties": {"q": {}}}} for n in namen]


def test_ohne_auskunft_gilt_die_heutige_linie():
    assert faehigkeiten.linie() == v.WLO_18


def test_core_wird_erkannt_und_seine_namen_intern_gefuehrt():
    assert faehigkeiten.uebernehmen(_liste("search_all", "get_node_details"),
                                    software="edu-sharing-mcp")
    assert faehigkeiten.linie() == v.CORE
    assert faehigkeiten.kennt_werkzeug("search_wlo_all")
    assert faehigkeiten.kennt("search_wlo_all", "q")
    assert faehigkeiten.kennt_werkzeug("get_node_details")
    assert not faehigkeiten.kennt_werkzeug("search_all")


def test_die_einstellung_uebersteuert_die_erkennung(monkeypatch):
    monkeypatch.setattr(get_settings(), "mcp_contract", "wlo-1.8")
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    assert faehigkeiten.linie() == v.WLO_18
    assert faehigkeiten.kennt_werkzeug("search_all")


def test_erkunden_liest_den_servernamen_aus_dem_handschlag(monkeypatch):
    async def _entdeckt(url):
        return {"server": {"name": "x", "software": "edu-sharing-mcp"},
                "tools": _liste("auth_status")}

    monkeypatch.setattr(transport, "discover_server", _entdeckt)
    assert asyncio.run(faehigkeiten.erkunden())
    assert faehigkeiten.linie() == v.CORE
    assert faehigkeiten.kennt_werkzeug("wlo_auth_status")


def test_ein_wechsel_zurueck_zum_alten_server_wird_erkannt(monkeypatch):
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    faehigkeiten.uebernehmen(_liste("search_wlo_all"), software="wlo-mcp")
    assert faehigkeiten.linie() == v.WLO_18
    assert faehigkeiten.kennt_werkzeug("search_wlo_all")


def _mitschnitt(monkeypatch, antwort_text: str = "ok") -> list[tuple[str, str]]:
    gesendet: list[tuple[str, str]] = []

    async def _rufen(name, arguments, target_url, *, nachholen=False):
        gesendet.append((name, target_url))
        return {"result": {"content": [{"type": "text", "text": antwort_text}]}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    return gesendet


def test_der_hauptserver_bekommt_den_namen_seiner_linie(monkeypatch):
    gesendet = _mitschnitt(monkeypatch, "Weiter mit `get_collection_text` oder search.")
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_all", {"query": "x"}))
    assert gesendet == [("search_all", transport.resolve_mcp_url())]
    # Der Text nennt dem Modell den internen Namen — so wird das Werkzeug ihm angeboten.
    assert ergebnis["result"]["content"][0]["text"] == (
        "Weiter mit `get_compendium_text` oder search.")


def test_beim_alten_server_bleibt_alles_wie_es_ist(monkeypatch):
    gesendet = _mitschnitt(monkeypatch, "search_all")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_all", {}))
    assert gesendet[0][0] == "search_wlo_all"
    assert ergebnis["result"]["content"][0]["text"] == "search_all"


def test_ein_fremder_server_wird_nie_uebersetzt(monkeypatch):
    gesendet = _mitschnitt(monkeypatch, "search_all")
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_all", {}, url="https://fremd.example/mcp"))
    assert gesendet == [("search_wlo_all", "https://fremd.example/mcp")]
    assert ergebnis["result"]["content"][0]["text"] == "search_all"


def test_auch_eine_fehlermeldung_nennt_interne_namen(monkeypatch):
    async def _rufen(name, arguments, target_url, *, nachholen=False):
        return {"error": {"message": "Unbekannt; meinten Sie search_all?", "kind": "tool"}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste("search_all", "search_content"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_content", {}))
    assert ergebnis["error"]["message"] == "Unbekannt; meinten Sie search_wlo_all?"


def test_angeboten_wird_nur_was_der_server_nennt():
    from boerdi.services.mcp import angebot

    # Ohne Auskunft bleibt alles, wie es war: der Katalog gilt.
    assert angebot.gefuehrt("get_url_text")
    faehigkeiten.uebernehmen(_liste("search_all", "get_node_details"), software="edu-sharing-mcp")
    assert angebot.gefuehrt("search_wlo_all")
    assert not angebot.gefuehrt("get_url_text")
    assert not angebot.gefuehrt("wlo_create_collection_tree")


def test_der_agent_bekommt_kein_werkzeug_das_der_server_nicht_fuehrt():
    from boerdi.services.agent_tools import angebotene_mcp_werkzeuge

    faehigkeiten.uebernehmen(_liste("search_all", "get_node_details"), software="edu-sharing-mcp")
    namen = angebotene_mcp_werkzeuge(allow_curation=False, blocked_tools=None, tool_mode=None)
    assert {"search_wlo_all", "get_node_details"} <= namen
    assert "get_url_text" not in namen
    assert "search_wlo_content" not in namen


def _def(name: str, *parameter: str, pflicht: tuple[str, ...] = ()) -> dict:
    return {"type": "function", "function": {"name": name, "description": "d", "parameters": {
        "type": "object", "properties": {p: {"type": "string"} for p in parameter},
        "required": list(pflicht)}}}


def test_parameter_die_der_server_nicht_nennt_bekommt_das_modell_nicht():
    """Profil ohne Fach-Filter oder älterer Stand: kein Filter, der still verworfen würde."""
    from boerdi.services.mcp import angebot

    faehigkeiten.uebernehmen([{"name": "search_all", "input_schema": {
        "properties": {"query": {}}}}], software="edu-sharing-mcp")
    aus = angebot.nach_faehigkeit(_def("search_wlo_all", "query", "discipline",
                                       pflicht=("query", "discipline")))
    assert list(aus["function"]["parameters"]["properties"]) == ["query"]
    assert aus["function"]["parameters"]["required"] == ["query"]
    muster = angebot.fuer_muster(_def("search_wlo_all", "query", "discipline"))
    assert list(muster["function"]["parameters"]["properties"]) == ["query"]


def test_ohne_werkzeugliste_bleibt_die_definition_unberuehrt():
    from boerdi.services.mcp import angebot

    d = _def("search_wlo_all", "query", "discipline")
    assert angebot.nach_faehigkeit(d) == d


def test_auch_strukturierte_antworten_nennen_interne_namen(monkeypatch):
    async def _rufen(name, arguments, target_url, *, nachholen=False):
        return {"result": {"content": [], "structuredContent": {
            "weiter": ["get_collection_text", {"werkzeug": "search_all", "anzahl": 3}],
            "nodeId": "6d892445-17b2-4618-b980-8a837f553d79"}}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_all", {}))
    assert ergebnis["result"]["structuredContent"] == {
        "weiter": ["get_compendium_text", {"werkzeug": "search_wlo_all", "anzahl": 3}],
        "nodeId": "6d892445-17b2-4618-b980-8a837f553d79"}


def test_das_studio_sieht_beim_neuen_server_die_internen_namen(monkeypatch):
    """Review MAJOR: sonst meldete „fehlt am Server“ jedes umbenannte Werkzeug."""
    from boerdi.services.mcp import tool_descriptions

    async def _liste(url):
        return [{"name": "search_all", "description": "Suche"}]

    tool_descriptions._TOOL_DESC_CACHE.clear()
    monkeypatch.setattr(transport, "discover_server_tools", _liste)
    faehigkeiten.uebernehmen(_liste_von("search_all"), software="edu-sharing-mcp")
    live = asyncio.run(tool_descriptions._live_beschreibungen(
        {"id": "wlo-mcp", "url": "https://haupt.example/mcp"}))
    assert live == {"search_wlo_all": "Suche"}
    tool_descriptions._TOOL_DESC_CACHE.clear()


_liste_von = _liste


def test_ohne_bekannten_servernamen_entscheidet_die_werkzeugliste():
    """Review MINOR: ein Vorschaltrechner mit eigenem Namen darf die Linie nicht verstecken."""
    faehigkeiten.uebernehmen(_liste("search_all", "auth_status"), software="b-api-router")
    assert faehigkeiten.linie() == v.CORE
    assert faehigkeiten.kennt_werkzeug("search_wlo_all")
    faehigkeiten.uebernehmen(_liste("search_wlo_all"), software="")
    assert faehigkeiten.linie() == v.WLO_18


def test_eine_leere_liste_aendert_die_linie_nicht():
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    assert faehigkeiten.uebernehmen([], software="wlo-mcp") is False
    assert faehigkeiten.linie() == v.CORE


def test_ein_fehlendes_werkzeug_geht_nicht_hinaus(monkeypatch):
    """Plan S3: was die Linie nicht führt und der Server nicht nennt, wird lokal abgelehnt."""
    gesendet = _mitschnitt(monkeypatch)
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("wlo_create_collection_tree", {}))
    assert gesendet == []
    assert ergebnis["error"]["kind"] == "tool"
    assert "wlo_create_collection_tree" in ergebnis["error"]["message"]


def test_auch_was_keine_liste_kennt_geht_nicht_hinaus(monkeypatch):
    """Plan 2026-12-17 (E2): vorhanden ist, was ``tools/list`` nennt — nicht eine Liste im Code."""
    gesendet = _mitschnitt(monkeypatch)
    faehigkeiten.uebernehmen(_liste("search_all"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_content", {}))
    assert gesendet == []
    assert ergebnis["error"]["kind"] == "tool"


def test_ein_nachgezogenes_werkzeug_geht_ohne_code_aenderung_hinaus(monkeypatch):
    gesendet = _mitschnitt(monkeypatch)
    faehigkeiten.uebernehmen(_liste("search_all", "move_collection"), software="edu-sharing-mcp")
    assert faehigkeiten.kennt_werkzeug("wlo_move_collection")
    asyncio.run(transport.call_tool("wlo_move_collection", {}))
    assert gesendet == [("move_collection", transport.resolve_mcp_url())]


def test_der_strukturierte_fehler_nennt_interne_namen(monkeypatch):
    async def _rufen(name, arguments, target_url, *, nachholen=False):
        return {"error": {"message": "x", "kind": "tool",
                          "structured": {"hinweis": "nimm search_all"}}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste("search_all", "search_content"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("search_wlo_content", {}))
    assert ergebnis["error"]["structured"] == {"hinweis": "nimm search_wlo_all"}


def test_auswahlwerte_gehen_in_der_form_der_linie_hinaus(monkeypatch):
    gesendet: list[tuple[str, dict]] = []

    async def _rufen(name, arguments, target_url, *, nachholen=False):
        gesendet.append((name, arguments))
        return {"result": {"content": [{"type": "text", "text": "ok"}]}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste("get_collection_overview"), software="edu-sharing-mcp")
    asyncio.run(transport.call_tool("get_collection_overview",
                                    {"collectionId": "x", "include": ["compendium", "stats"]}))
    assert gesendet[0][1]["include"] == ["collectionText", "stats"]
    faehigkeiten.uebernehmen(_liste("get_collection_overview"), software="wlo-mcp")
    asyncio.run(transport.call_tool("get_collection_overview",
                                    {"collectionId": "x", "include": "compendium"}))
    assert gesendet[1][1]["include"] == "compendium"


def test_nachgesetzte_filter_nur_wenn_der_server_sie_kennt():
    from boerdi.services.mcp import angebot

    faehigkeiten.uebernehmen([{"name": "search_content", "input_schema": {"properties": {
        "query": {}, "discipline": {}}}}], software="edu-sharing-mcp")
    args = {"query": "Brüche", "discipline": "Mathematik", "educationalContext": "Sek I",
            "maxResults": 5}
    assert angebot.ohne_unbekannte("search_wlo_content", args, vorher={"query", "maxResults"}) \
        == {"query": "Brüche", "discipline": "Mathematik", "maxResults": 5}
    faehigkeiten.vergessen()
    assert angebot.ohne_unbekannte("search_wlo_content", args, vorher=set()) == args


def test_argumente_fuer_server_nimmt_auch_keine_argumente():
    """Review 10.12., Befund 5: ``call_tool`` erlaubt ``arguments=None``."""
    from boerdi.domain import mcp_vertrag
    assert mcp_vertrag.argumente_fuer_server("search_wlo_all", None, mcp_vertrag.CORE) == {}


def test_das_studio_wartet_vor_dem_ersten_handschlag_auf_die_linie(monkeypatch):
    """Review 10.12. (Befund 6): vor dem ersten Handschlag wurde mit „wlo-1.8“ übersetzt, und
    jedes umbenannte Werkzeug des edu-sharing-mcp galt im Studio als „fehlt am Server“."""
    from boerdi.services.mcp import tool_descriptions

    async def _liste(url):
        return [{"name": "search_all", "description": "Suche"}]

    async def _abfragen() -> bool:
        return faehigkeiten.uebernehmen(_liste_von("search_all"), software="edu-sharing-mcp")

    tool_descriptions._TOOL_DESC_CACHE.clear()
    monkeypatch.setattr(transport, "discover_server_tools", _liste)
    monkeypatch.setattr(faehigkeiten, "_abfragen", _abfragen)
    live = asyncio.run(tool_descriptions._live_beschreibungen(
        {"id": "wlo-mcp", "url": "https://haupt.example/mcp"}))
    assert live == {"search_wlo_all": "Suche"}
    tool_descriptions._TOOL_DESC_CACHE.clear()


def test_der_fehlercode_des_core_kommt_intern_an(monkeypatch):
    """Plan 2026-12-17 (E3): ``confirm_invalid`` + ``expired`` heißt bei uns ``confirm_expired`` —
    so legt die Abnahme neu vor, wie beim heutigen Server."""
    async def _rufen(name, arguments, target_url, *, nachholen=False):
        return {"error": {"message": "abgelaufen", "kind": "tool", "structured": {
            "error": {"code": "confirm_invalid", "reason": "expired", "outcomeOpen": False}}}}

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste("add_to_collection"), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("wlo_add_to_collection", {}))
    assert ergebnis["error"]["structured"]["error"]["code"] == "confirm_expired"


def test_die_gemessene_ablehnung_ohne_anmeldung_kommt_intern_an(monkeypatch):
    """Drahtform gemessen am lokalen core ``b360678`` (Gast, 17.12.): ``auth_required`` heißt bei
    uns ``login_required`` — die Abnahme bittet dann um die Anmeldung."""
    import copy
    import json
    from pathlib import Path

    gemessen = json.loads((Path(__file__).parent / "fixtures" / "mcp_core"
                           / "schreiben_ohne_anmeldung.json").read_text(encoding="utf-8"))
    gesendet: list[str] = []

    async def _rufen(name, arguments, target_url, *, nachholen=False):
        gesendet.append(name)
        return copy.deepcopy(gemessen["antwort"])

    monkeypatch.setattr(transport, "_call_tool", _rufen)
    faehigkeiten.uebernehmen(_liste(gemessen["werkzeug"]), software="edu-sharing-mcp")
    ergebnis = asyncio.run(transport.call_tool("wlo_add_to_collections", {"pairs": []}))
    assert gesendet == ["add_to_collections"]
    fehler = ergebnis["error"]["structured"]["error"]
    assert fehler["code"] == "login_required" and fehler["outcomeOpen"] is False


def test_das_einstufige_loeschen_des_core_bleibt_kein_offener_plan():
    """Plan 2026-12-17 (E5): core ``delete_own_content`` führt keinen ``continuationToken`` — als
    Plan behandelt, endet es nach dem Einlösen ohne offenen Plan; gelöschte Knoten liest der
    Ablauf aus ``items`` (Antwortform aus ``curation-delete-own.ts``)."""
    from boerdi.services import plan_fortsetzen
    from boerdi.services.ablauf.gliederung_loeschen import geloeschte
    from boerdi.services.mcp.client import McpAntwort

    entities: dict = {}
    sc = {"items": [{"nodeId": "n1", "status": "deleted"},
                    {"nodeId": "n2", "status": "kept", "code": "in_use"}]}
    offen = plan_fortsetzen.merke(entities, "wlo_delete_own_content", {"nodeIds": ["n1", "n2"]},
                                  McpAntwort("Eigene Inhalte löschen: 1 von 1 gelöscht.",
                                             strukturiert=sc), caller="c", now=0.0)
    assert offen is False and plan_fortsetzen.KEY not in entities
    assert geloeschte(sc) == ["n1"]


def test_ein_ablage_werkzeug_des_core_ist_bekannt():
    faehigkeiten.uebernehmen(_liste("prepare_file_batch"), software="edu-sharing-mcp")
    assert faehigkeiten.kennt_werkzeug("wlo_prepare_file_batch")


def test_eigene_loeschung_sperrt_auch_den_servernamen():
    """Review 17.12. (MINOR 1): ohne Werkzeugliste darf auch der Name des core nicht ohne
    Erlaubnis des Ablaufs hinaus."""
    from boerdi.services.mcp import eigene_loeschung

    assert eigene_loeschung.nicht_moeglich("delete_own_content", {"nodeIds": ["n1"]})
