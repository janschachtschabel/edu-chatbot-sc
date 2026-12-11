"""Plan 2026-12-11 (W4): welche Werkzeuge ein Zug genutzt hat — fürs Qualitätsprotokoll."""

from __future__ import annotations

from boerdi.domain.werkzeug_nutzung import NAMENS_MUSTER, PSEUDO_NAMEN, werkzeuge_des_zugs


def _runde(nummer: int, *namen: str) -> dict:
    return {"step": "agent_round", "label": f"Runde {nummer}",
            "data": {"runde": nummer, "werkzeuge": [{"name": n, "argumente": []} for n in namen]}}


def test_agent_zug_zaehlt_jeden_aufruf_samt_der_virtuellen():
    debug = {
        "tools_called": ["search_wlo_content"],
        "trace": [_runde(1, "search_wlo_content", "search_wlo_content"),
                  _runde(2, "ui_inhaltsrahmen", "respond_to_user"),
                  {"step": "agent_stop", "data": {"stop_reason": "text"}}],
    }
    assert werkzeuge_des_zugs(debug) == [
        "search_wlo_content", "search_wlo_content", "ui_inhaltsrahmen", "respond_to_user"]


def test_muster_zug_ohne_zusaetze_und_ohne_pseudo_namen():
    debug = {"tools_called": ["search_wlo_content (prefetch)", "get_collection_contents (Physik)",
                              "error", "context_greeting", "llm_curation", "", None]}
    assert werkzeuge_des_zugs(debug) == ["search_wlo_content", "get_collection_contents"]


def test_ohne_angaben_leer():
    assert werkzeuge_des_zugs({}) == []
    assert werkzeuge_des_zugs({"trace": "kaputt", "tools_called": "auch"}) == []


def test_pseudo_namen_und_muster_fuer_die_datenbank():
    # Dieselbe Bereinigung rechnet die Auswertung in SQL für Zeilen von vor W4
    assert {"error", "context_greeting"} <= PSEUDO_NAMEN
    assert NAMENS_MUSTER == r" \(.*\)$"


def test_abgewiesene_aufrufe_zaehlen_nicht():
    """Review W1–W5, MINOR 5: ein nicht angebotenes Werkzeug, das das Modell trotzdem ruft, ist
    nicht „genutzt“."""
    runde = _runde(1, "ui_inhaltsrahmen", "search_wlo_content")
    runde["data"]["werkzeuge"][0]["abgewiesen"] = True
    assert werkzeuge_des_zugs({"trace": [runde]}) == ["search_wlo_content"]


def test_das_rundenbuch_markiert_den_abgewiesenen_aufruf():
    from boerdi.services.agent_trace import Rundenbuch
    runden: list = []
    buch = Rundenbuch(runden, {})
    buch.beginnen(1, 0.0)
    buch.aufruf("ui_inhaltsrahmen", {"markdown": "x"})
    buch.abgewiesen()
    buch.aufruf("search_wlo_content", {})
    assert [w.get("abgewiesen", False) for w in runden[0]["werkzeuge"]] == [True, False]
