"""Paket F (Plan 2026-11-20): die Übersicht der Abläufe sagt, wodurch ein Ablauf startet und was
er verwendet — gerechnet am Server aus dem geprüften Ablauf (``services/ablauf/uebersicht``), die
Liste trägt Zahlen, ein Beispiel und Namen, nie die Dokumente.
"""

from __future__ import annotations

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.kestra_flows import METADATEN_FLOW, SCHREIBENDE_FLOWS
from boerdi.services.ablauf import uebersicht

_ENDE = {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}


def _ablauf(kennung: str = "probe", **mehr) -> AblaufArea:
    return AblaufArea.model_validate({
        "id": kennung, "titel": {"de": kennung.title()}, "aktiv": True,
        "schritte": [_ENDE], **mehr})


def _sicht(ablauf: AblaufArea, *,
           schreibende: frozenset[str] = SCHREIBENDE_FLOWS) -> uebersicht.Uebersicht:
    return uebersicht.uebersicht(ablauf, schreibende=schreibende)


# ── Startet durch ───────────────────────────────────────────────────────────────────────────

def test_wendungen_zahl_und_erste_als_beispiel():
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "text", "wendungen": ["zeig mir die seite", " rundgang "]},
        {"art": "knopf"},
        {"art": "text", "wendungen": ["rundgang", "führung starten"]}]))
    assert sicht.wendungen == 3                              # ohne die doppelte
    assert sicht.wendung_beispiel == "zeig mir die seite"


def test_ein_langes_beispiel_wird_gekuerzt():
    lang = "bitte zeig mir einmal die ganze webseite von vorn bis hinten"
    sicht = _sicht(_ablauf(ausloeser=[{"art": "text", "wendungen": [lang]}]))
    assert sicht.wendung_beispiel == lang[:uebersicht.BEISPIEL_ZEICHEN - 1] + "…"
    assert len(sicht.wendung_beispiel) == uebersicht.BEISPIEL_ZEICHEN


def test_ohne_text_ausloeser_keine_wendungen():
    sicht = _sicht(_ablauf(ausloeser=[{"art": "knopf"}]))
    assert sicht.wendungen == 0 and sicht.wendung_beispiel == ""


def test_seitenmuster_und_module_der_ausloeser():
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "seite", "muster": ["/home/", "/fach/*"]},
        {"art": "seite", "muster": ["/home/"]},
        {"art": "modul", "modul": "ui_upload", "wenn_teil": "datei"},
        {"art": "modul", "modul": "ui_upload"}]))
    assert sicht.seiten_muster == 2
    assert sicht.start_module == ["ui_upload"]


def test_f9_wendungen_zaehlen_in_ihrer_vergleichsform():
    """Review F/G (F9): gezählt wird, wie der Zug vergleicht (``pruefung.wendung``: klein,
    Leerraum zusammengezogen) — das Beispiel behält die erste Schreibweise."""
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "text", "wendungen": ["Zeig mir  die Seite", "zeig mir die seite", "RUNDGANG"]},
        {"art": "text", "wendungen": ["rundgang ", "führung"]}]))
    assert sicht.wendungen == 3
    assert sicht.wendung_beispiel == "Zeig mir  die Seite"


# ── Verwendet ───────────────────────────────────────────────────────────────────────────────

def test_werkzeuge_module_und_flows_je_einmal_in_der_reihenfolge_des_ablaufs():
    sicht = _sicht(_ablauf(schritte=[
        {"id": "suchen", "typ": "werkzeug", "werkzeug": "search_wlo_all", "schreibt": "treffer"},
        {"id": "frei", "typ": "agent",
         "agent": {"werkzeuge": ["ui_entscheidung", "search_wlo_all", "get_collection_overview"]}},
        {"id": "hoch", "typ": "modul", "modul": "ui_upload"},
        {"id": "nochmal", "typ": "modul", "modul": "ui_upload"},
        {"id": "job", "typ": "auftrag", "flow": "wlo/volltext", "schreibt": "text"},
        {"id": "job2", "typ": "auftrag", "flow": "wlo/volltext", "schreibt": "text2"},
        _ENDE]))
    assert sicht.werkzeuge == ["search_wlo_all", "get_collection_overview"]
    # ein UI-Modul unter den Werkzeugen der KI ist ein UI-Modul, kein Werkzeug
    assert sicht.ui_module == ["ui_entscheidung", "ui_upload"]
    assert sicht.flows == ["wlo/volltext"]
    assert sicht.flow_schreibt is False


def test_f10_ein_ui_modul_zaehlt_nach_dem_katalog_nicht_nach_dem_vorsatz():
    """Review F/G (F10): Liste und Editor zählen gleich — ein UI-Modul ist, was im Katalog der
    Module steht; ein Name, der nur mit ``ui_`` beginnt, bleibt ein Werkzeug."""
    sicht = _sicht(_ablauf(schritte=[
        {"id": "frei", "typ": "agent",
         "agent": {"werkzeuge": ["ui_entscheidung", "ui_gibt_es_nicht"]}}, _ENDE]))
    assert sicht.ui_module == ["ui_entscheidung"] and sicht.werkzeuge == ["ui_gibt_es_nicht"]


def test_ein_flow_schreibt_mit_vermerk_am_schritt_oder_als_bekannt_schreibender_flow():
    mit_vermerk = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": "wlo/sammlung", "schreibt": "t",
         "repo_schreibt": True}, _ENDE])
    assert _sicht(mit_vermerk).flow_schreibt is True
    bekannt = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": METADATEN_FLOW, "schreibt": "t"}, _ENDE])
    assert _sicht(bekannt).flow_schreibt is True
    im_studio = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": "wlo/sammlung", "schreibt": "t"}, _ENDE])
    assert _sicht(im_studio).flow_schreibt is False
    assert _sicht(im_studio, schreibende=frozenset({"wlo/sammlung"})).flow_schreibt is True


def test_ein_ablauf_ohne_alles():
    sicht = _sicht(_ablauf())
    assert (sicht.werkzeuge, sicht.ui_module, sicht.flows, sicht.start_module) == ([], [], [], [])
    assert sicht.flow_schreibt is False and sicht.seiten_muster == 0
