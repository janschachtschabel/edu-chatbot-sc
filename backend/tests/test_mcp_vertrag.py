"""Server-Linien des Hauptservers und ihre Werkzeugnamen (Plan 2026-12-09, generische Anbindung)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from boerdi.domain import mcp_vertrag as v

_CORE = json.loads((Path(__file__).parent / "fixtures" / "mcp_core" / "tools_list.json")
                   .read_text(encoding="utf-8"))
_CORE_NAMEN = {t["name"] for t in _CORE["tools"]}


def _katalog() -> set[str]:
    from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
    from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS

    return {d["function"]["name"] for d in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS)}


def test_die_linie_kommt_aus_serverinfo():
    assert v.aus_serverinfo("edu-sharing-mcp") == v.CORE
    assert v.aus_serverinfo("wlo-mcp") == v.WLO_18
    # Unbekannt oder leer: der heutige Server — so ändert sich ohne Auskunft nichts.
    assert v.aus_serverinfo("") == v.WLO_18
    assert v.aus_serverinfo(None) == v.WLO_18


def test_bei_wlo_18_bleibt_jeder_name_wie_er_ist():
    for name in _katalog():
        assert v.fuer_server(name, v.WLO_18) == name
        assert v.intern(name, v.WLO_18) == name


@pytest.mark.parametrize(("intern", "server"), [
    ("search_wlo_all", "search_all"),
    ("wlo_auth_status", "auth_status"),
    ("get_compendium_text", "get_collection_text"),
    ("get_subject_portals", "list_top_collections"),
    ("get_node_details", "get_node_details"),
])
def test_core_uebersetzt_hin_und_zurueck(intern, server):
    assert v.fuer_server(intern, v.CORE) == server
    assert v.intern(server, v.CORE) == intern


def test_jedes_umbenannte_ziel_fuehrt_der_server_wirklich():
    assert set(v.UMBENANNT[v.CORE].values()) <= _CORE_NAMEN


def test_jedes_katalogwerkzeug_ist_bei_core_zugeordnet_oder_als_fehlend_benannt():
    """Wächter gegen Abdrift: ein neues Katalogwerkzeug oder ein neuer Serverstand fällt auf."""
    offen = {n for n in _katalog()
             if v.fuer_server(n, v.CORE) not in _CORE_NAMEN and n not in v.FEHLT[v.CORE]}
    assert offen == set()
    # Und umgekehrt: was als fehlend gilt, führt der Server tatsächlich nicht.
    assert not {v.fuer_server(n, v.CORE) for n in v.FEHLT[v.CORE]} & _CORE_NAMEN


def test_namen_im_text_werden_zurueckuebersetzt():
    text = "Nimm `search_all` oder get_collection_text; search bleibt, research_all auch."
    assert v.text_intern(text, v.CORE) == (
        "Nimm `search_wlo_all` oder get_compendium_text; search bleibt, research_all auch.")
    assert v.text_intern(text, v.WLO_18) == text


def test_unbekannte_linie_wird_abgelehnt():
    with pytest.raises(ValueError):
        v.fuer_server("search_wlo_all", "gibt-es-nicht")


_WLO18 = json.loads((Path(__file__).parent / "fixtures" / "mcp_wlo18" / "tools_list.json")
                    .read_text(encoding="utf-8"))


def test_beim_alten_server_faellt_kein_katalogwerkzeug_und_kein_parameter_weg():
    """Review: der Zuschnitt auf die Serverliste darf beim heutigen Server nichts wegnehmen.
    Ausnahme ``search_skill``: der Staging-Server führt es nicht, ab Werk ist es verborgen."""
    from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
    from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS

    assert v.erkennen(_WLO18["serverInfo"]["name"], []) == v.WLO_18
    server = {t["name"]: set(t["parameter"]) for t in _WLO18["tools"]}
    fehlt = {}
    for d in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS):
        name = d["function"]["name"]
        if name == "search_skill":
            continue
        eigene = set(d["function"]["parameters"].get("properties") or {})
        if name not in server or eigene - server[name]:
            fehlt[name] = sorted(eigene - server.get(name, set())) or "Werkzeug"
    assert fehlt == {}


def test_die_linie_wird_auch_an_der_werkzeugliste_erkannt():
    core = [t["name"] for t in _CORE["tools"]]
    assert v.erkennen("vorschaltrechner", core) == v.CORE
    assert v.erkennen("vorschaltrechner", [t["name"] for t in _WLO18["tools"]]) == v.WLO_18


def test_text_intern_laesst_adressen_stehen():
    """Review 10.12. (NIT 7): ein Name als Teil einer Adresse ist kein Werkzeugname — in Prosa
    wird er dagegen übersetzt, auch neben ``/``, ``=`` und ``-`` (zweites Review)."""
    text = ("Nutze search_all. Mehr: https://x.example/api/search_all?werkzeug=search_all&x=1 "
            "und <https://y.example/search_all>; sonst search_all/search_content, "
            "der search_all-Weg, tool=search_all.")
    aus = v.text_intern(text, v.CORE)
    assert "https://x.example/api/search_all?werkzeug=search_all&x=1" in aus
    assert "https://y.example/search_all>" in aus
    assert aus.startswith("Nutze search_wlo_all.")
    assert "search_wlo_all/search_wlo_content" in aus
    assert "der search_wlo_all-Weg" in aus and "tool=search_wlo_all." in aus
