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
    # Plan 2026-12-17 (E1): die Regel trägt auch die neuen Werkzeuge — ohne Eintrag.
    ("search_wlo_content_many", "search_content_many"),
    ("count_wlo_content_matches", "count_content_matches"),
    ("get_wlo_content_text", "get_content_text"),
    ("wlo_create_collection_tree", "create_collection_tree"),
    ("wlo_delete_own_content", "delete_own_content"),
    ("wlo_attach_fulltexts", "attach_fulltexts"),
    ("list_collection_tree", "list_collection_tree"),
])
def test_core_uebersetzt_hin_und_zurueck(intern, server):
    assert v.fuer_server(intern, v.CORE) == server
    assert v.intern(server, v.CORE) == intern


def test_was_der_core_noch_nicht_fuehrt_ordnet_die_regel_schon_zu():
    """Zieht der core ``move_collection`` nach, wird es ohne Code-Änderung genutzt."""
    assert v.fuer_server("wlo_move_collection", v.CORE) == "move_collection"
    assert v.intern("move_collection", v.CORE) == "wlo_move_collection"


def test_ein_unbekannter_servername_bleibt_wie_er_ist():
    assert v.intern("list_qa_pairs", v.CORE) == "list_qa_pairs"
    assert v.text_intern("nimm list_qa_pairs", v.CORE) == "nimm list_qa_pairs"


def test_die_zuordnung_ist_eindeutig():
    """Zwei interne Namen auf demselben Servernamen machten den Rückweg zufällig."""
    from boerdi.services.mcp.katalog_namen import interne_namen

    ziele = [v.fuer_server(n, v.CORE) for n in interne_namen()]
    assert len(ziele) == len(set(ziele))


#: Katalogwerkzeuge, die der core (``b360678``) nicht führt — nur hier gepflegt, die Laufzeit
#: entscheidet an der Werkzeugliste des Servers (Plan 2026-12-17, E2).
_NICHT_BEIM_CORE = {"get_url_text", "wlo_move_collection", "wlo_order_collection",
                    "wlo_list_collection_proposals", "wlo_decide_collection_proposal"}
#: Werkzeuge des core ohne Gegenstück im Katalog (OpenAI-Deep-Research-Paar).
_NUR_BEIM_CORE = {"fetch", "search"}


def test_jedes_katalogwerkzeug_ist_beim_core_zugeordnet_oder_bekannt_fehlend():
    """Wächter gegen Abdrift in beide Richtungen: ein neues Katalogwerkzeug, ein neuer oder
    weggefallener Serverstand fällt auf (Review 17.12.: vorher übersetzte die Gegenprobe ``wlo_*``
    nicht und schlug nie an)."""
    from boerdi.services.mcp.katalog_namen import interne_namen

    offen = {n for n in interne_namen() if v.fuer_server(n, v.CORE) not in _CORE_NAMEN}
    assert offen == _NICHT_BEIM_CORE
    ohne_gegenstueck = {s for s in _CORE_NAMEN if v.intern(s, v.CORE) not in interne_namen()}
    assert ohne_gegenstueck == _NUR_BEIM_CORE


def test_namen_im_text_werden_zurueckuebersetzt():
    text = ("Nimm `search_all` oder get_collection_text; search bleibt, research_all auch. "
            "Dann create_collection_tree.")
    assert v.text_intern(text, v.CORE) == (
        "Nimm `search_wlo_all` oder get_compendium_text; search bleibt, research_all auch. "
        "Dann wlo_create_collection_tree.")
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


@pytest.mark.parametrize(("fehler", "code"), [
    ({"code": "confirm_invalid", "reason": "expired"}, "confirm_expired"),
    ({"code": "confirm_invalid", "reason": "mismatch"}, "confirm_mismatch"),
    # schon benutzt: nicht neu vorlegen (Plan 2026-12-17, E3) — bleibt, wie es ist
    ({"code": "confirm_invalid", "reason": "unknown"}, "confirm_invalid"),
    ({"code": "auth_required", "reason": "personal_login_required"}, "login_required"),
    ({"code": "not_found"}, "not_found"),
    # Review 17.12. (MINOR 3): Volltexte — der Grund ist bei wlo-1.8 der Code
    ({"code": "rejected", "reason": "would_replace_file"}, "would_replace_file"),
    ({"code": "rejected", "reason": "link_record"}, "link_record"),
    ({"code": "rejected", "reason": "exists"}, "exists"),
    ({"code": "rejected", "reason": "not_a_record"}, "not_a_record"),
    ({"code": "rejected", "reason": "changed_since_preview"}, "changed_since_preview"),
    ({"code": "rejected"}, "rejected"),
    ({"code": "nothing_to_do", "reason": "nothing_to_change"}, "no_change"),
    ({"code": "nothing_to_do"}, "no_change"),
])
def test_fehlercodes_des_core_werden_intern(fehler, code):
    neu = v.fehler_intern(fehler, v.CORE)
    assert neu["code"] == code
    assert neu.get("reason") == fehler.get("reason")
    assert v.fehler_intern(fehler, v.WLO_18) == fehler


@pytest.mark.parametrize("name", ["delete_own_wlo_content", "add_wlo_to_collection",
                                  "wlo_gibt_es_nicht"])
def test_die_regel_gilt_nur_fuer_bekannte_interne_namen(name):
    """Review 17.12. (MINOR 1): ein fremder oder verschriebener Name geht roh hinaus —
    spiegelbildlich zum Rückweg, der nur bekannte Namen übersetzt."""
    assert v.fuer_server(name, v.CORE) == name


def test_die_ablage_werkzeuge_haben_einen_rueckweg():
    """Review 17.12. (MINOR 2): die Ablage ruft ihre Werkzeuge direkt — sie stehen in keinem
    Katalog, brauchen aber den Rückweg (sonst kennt ``faehigkeiten`` sie beim core nicht)."""
    assert v.fuer_server("wlo_prepare_file_batch", v.CORE) == "prepare_file_batch"
    assert v.intern("prepare_file_batch", v.CORE) == "wlo_prepare_file_batch"
