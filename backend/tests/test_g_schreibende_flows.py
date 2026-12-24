"""Paket G (Plan 2026-11-20, FS-6): die Freigabe der Kestra-Flows sagt je Flow „schreibt ins
Repository“.

Bisher stand nur im Code, welcher Flow schreibt (``SCHREIBENDE_FLOWS``). Jetzt trägt der Bereich
``01-base/kestra-flows`` dazu ``kestra.schreibende_flows`` — eine Teilmenge der freigegebenen
Flows. Wirksam ist die Code-Liste **und** die Kennzeichnung im Studio
(``client.schreibende_flows``): die Code-Liste bleibt Mindestmenge, sie lässt sich nicht abwählen.
Die Zustimmung durch den Upload-Klick bleibt auf den Metadaten-Flow begrenzt.
"""

from __future__ import annotations

import logging

import pytest
from pydantic import ValidationError

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.kestra_flows import (
    METADATEN_FLOW,
    SCHREIBENDE_FLOWS,
    KestraFlowsArea,
)
from boerdi.services.ablauf import pruefung, upload_zustimmung
from boerdi.services.auftraege import client
from boerdi.services.config_loader import kestra_flows as lader
from boerdi.settings import get_settings

ANDERER = "wlo/sammlung-anlegen"


@pytest.fixture
def studio(monkeypatch):
    """Die Freigabe im Studio: ``flows`` und die als schreibend gekennzeichneten."""
    for name in ("B_API_JOBS_START_PATH", "B_API_JOBS_FLOWS"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    lage = {"flows": [METADATEN_FLOW, ANDERER, "wlo/volltext"], "schreibend": [ANDERER]}
    monkeypatch.setattr(client, "load_kestra_flows", lambda: list(lage["flows"]) or None)
    monkeypatch.setattr(client, "load_schreibende_flows", lambda: frozenset(lage["schreibend"]))
    yield lage
    get_settings.cache_clear()


# ── Bereich ─────────────────────────────────────────────────────────────────────────────────

def test_der_bereich_traegt_die_kennzeichnung_als_zweite_liste():
    roh = {"kestra": {"flows": ["wlo/volltext", ANDERER],
                      "schreibende_flows": [f" {ANDERER} ", ANDERER]}}
    kestra = KestraFlowsArea.model_validate(roh).kestra
    assert kestra.flows == ["wlo/volltext", ANDERER]          # die Form der Freigabe bleibt
    assert kestra.schreibende_flows == [ANDERER]              # ohne Leerraum, ohne Doppelte


def test_ein_bestand_ohne_die_kennzeichnung_bleibt_gueltig():
    kestra = KestraFlowsArea.model_validate({"kestra": {"flows": ["wlo/volltext"]}}).kestra
    assert kestra.schreibende_flows == []
    assert KestraFlowsArea.model_validate({}).kestra.schreibende_flows == []


def test_gekennzeichnet_wird_nur_ein_freigegebener_flow():
    """Eine Kennzeichnung ohne Freigabe wirkte auf nichts — und bliebe stehen, wenn der Flow
    später aus anderem Grund freigegeben wird. Seit dem Review F/G (G2) prüft das beim Speichern
    der Wächter, nicht mehr das Modell: was freigegeben ist, hängt bei leerer Studio-Liste an der
    Umgebung (``tests/test_fg_review.py``)."""
    from fastapi import HTTPException

    from boerdi.api.config_guards import _assert_area_document_safe

    with pytest.raises(HTTPException) as fehler:
        _assert_area_document_safe("01-base/kestra-flows", {
            "kestra": {"flows": ["wlo/volltext"], "schreibende_flows": [ANDERER]}}, "de")
    assert fehler.value.status_code == 422 and ANDERER in fehler.value.detail[0]["msg"]
    with pytest.raises(ValidationError):                       # dieselbe Form wie die Freigabe
        KestraFlowsArea.model_validate(
            {"kestra": {"flows": ["wlo/volltext"], "schreibende_flows": ["../etc"]}})


def test_das_schema_fuer_das_studio_kennt_das_feld():
    schema = KestraFlowsArea.model_json_schema()
    feld = schema["$defs"]["KestraFlowsSettings"]["properties"]["schreibende_flows"]
    assert feld["type"] == "array" and feld["items"]["type"] == "string"


# ── Lader ───────────────────────────────────────────────────────────────────────────────────

def test_der_lader_liefert_die_kennzeichnung(monkeypatch):
    monkeypatch.setattr(lader, "area", lambda _k: {
        "kestra": {"flows": ["wlo/volltext", ANDERER], "schreibende_flows": [ANDERER]}})
    assert lader.load_schreibende_flows() == frozenset({ANDERER})
    monkeypatch.setattr(lader, "area", lambda _k: {})
    assert lader.load_schreibende_flows() == frozenset()


def test_ein_unlesbarer_bestand_behaelt_seine_gueltigen_kennzeichnungen(monkeypatch, caplog):
    """Am Validator vorbei gespeichert: ein Zug endet nicht mit einem 500, und die Kennzeichnung
    fällt nicht still weg — sie schützt (ohne sie ginge der Flow den Direktweg ohne Rückfrage)."""
    monkeypatch.setattr(lader, "area", lambda _k: {
        "kestra": {"flows": ["wlo/volltext"], "schreibende_flows": [ANDERER, "../x", 7]}})
    with caplog.at_level(logging.WARNING):
        assert lader.load_schreibende_flows() == frozenset({ANDERER})
    monkeypatch.setattr(lader, "area", lambda _k: {"kestra": {"schreibende_flows": "kaputt"}})
    assert lader.load_schreibende_flows() == frozenset()


# ── Wirksame Menge ──────────────────────────────────────────────────────────────────────────

def test_wirksam_ist_die_code_liste_und_die_kennzeichnung_im_studio(studio):
    assert client.schreibende_flows() == SCHREIBENDE_FLOWS | {ANDERER}


def test_die_code_liste_laesst_sich_nicht_abwaehlen(studio):
    studio["schreibend"] = []
    assert METADATEN_FLOW in client.schreibende_flows()
    assert ANDERER not in client.schreibende_flows()


# ── Prüfung ─────────────────────────────────────────────────────────────────────────────────

def _ablauf(flow: str, **auftrag) -> AblaufArea:
    return AblaufArea.model_validate({
        "id": "probe", "titel": {"de": "Probe"}, "aktiv": True, "ausloeser": [{"art": "knopf"}],
        "voraussetzungen": ["anmeldung"],
        "schritte": [
            {"id": "frage", "typ": "nachricht", "text": {"de": "Los?"}, "optionen": [
                {"id": "ja", "label": {"de": "Sammlung anlegen"}, "ziel": "job"}]},
            {"id": "job", "typ": "auftrag", "flow": flow, "argumente": {},
             "schreibt": "ergebnis", **auftrag},
            {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}]})


def test_ein_im_studio_gekennzeichneter_flow_braucht_den_vermerk_am_schritt(studio):
    befunde = pruefung.pruefe(_ablauf(ANDERER))
    assert any("repo_schreibt" in b and ANDERER in b for b in befunde), befunde
    assert pruefung.pruefe(_ablauf(ANDERER, repo_schreibt=True)) == []


def test_ein_flow_ohne_kennzeichnung_braucht_den_vermerk_nicht(studio):
    assert pruefung.pruefe(_ablauf("wlo/volltext")) == []


def test_ohne_kennzeichnung_im_studio_gilt_die_code_liste_weiter(studio):
    studio["schreibend"] = []
    assert pruefung.pruefe(_ablauf(ANDERER)) == []
    assert any("repo_schreibt" in b for b in pruefung.pruefe(_ablauf(METADATEN_FLOW)))


# ── Zustimmung durch den Upload: nur der Metadaten-Flow ─────────────────────────────────────

def test_die_zustimmung_durch_den_upload_gilt_nicht_fuer_einen_gekennzeichneten_flow(studio):
    """Der Upload-Klick sagt „In edu-sharing ablegen und erschließen“ — er stimmt den Metadaten zu,
    nicht einem anderen schreibenden Flow, auch wenn das Studio ihn als schreibend kennzeichnet."""
    ids = ["11111111-1111-4111-8111-111111111111"]
    s = _ablauf(ANDERER, repo_schreibt=True, zustimmung="upload",
                argumente={"node_ids": {"$teil": "ablage", "liste": "inhalte", "feld": "id"}}
                ).schritte[1]

    class Vorlage:
        probleme: list[str] = []
        args = {"node_ids": ids}
        erst = {"node_ids": ids}

    ablage = {"inhalte": [{"id": ids[0]}], "block": "b1"}
    assert upload_zustimmung.passt(s, {"node_ids": ids}, Vorlage(), ablage, {}) is False


def test_die_pruefung_weist_zustimmung_upload_an_einem_anderen_flow_ab(studio):
    ablauf = AblaufArea.model_validate({
        "id": "probe", "titel": {"de": "Probe"}, "aktiv": True, "ausloeser": [{"art": "knopf"}],
        "voraussetzungen": ["anmeldung"],
        "schritte": [
            {"id": "hoch", "typ": "modul", "modul": "ui_upload", "weiter": "job"},
            {"id": "job", "typ": "auftrag", "flow": ANDERER, "schreibt": "ergebnis",
             "repo_schreibt": True, "zustimmung": "upload",
             "argumente": {"node_ids": {"$teil": "ablage", "liste": "inhalte", "feld": "id"}}},
            {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}]})
    assert pruefung.upload_zustimmung_passt(ablauf, 1) is False


# ── Wächter beim Speichern der Freigabe ─────────────────────────────────────────────────────

def _nutzer(aktiv: bool = True, **auftrag) -> AblaufArea:
    return AblaufArea.model_validate({
        "id": "nutzer", "titel": {"de": "N"}, "aktiv": aktiv, "voraussetzungen": ["anmeldung"],
        "ausloeser": [{"art": "knopf"}],
        "schritte": [{"id": "lauf", "typ": "auftrag", "flow": ANDERER, "schreibt": "t",
                      "weiter": "ende", **auftrag},
                     {"id": "ende", "typ": "ende", "text": {"de": "x"}}]})


def test_kennzeichnen_weist_ab_solange_ein_aktiver_ablauf_den_flow_ohne_vermerk_startet(
        studio, monkeypatch):
    """Sonst liefe der Ablauf weiter den Direktweg ohne Rückfrage, und die Kennzeichnung wirkte
    erst, wenn jemand ihn öffnet und prüft."""
    from fastapi import HTTPException

    from boerdi.api.config_guards import _assert_area_document_safe, pruefe_bereiche
    from boerdi.services.ablauf import ausloeser

    studio["schreibend"] = []
    neu = {"kestra": {"flows": [ANDERER], "schreibende_flows": [ANDERER]}}
    monkeypatch.setattr(ausloeser, "katalog", lambda: [_nutzer()])
    with pytest.raises(HTTPException) as fehler:
        _assert_area_document_safe("01-base/kestra-flows", neu, "de")
    assert fehler.value.status_code == 400
    assert "nutzer" in fehler.value.detail and ANDERER in fehler.value.detail
    # mit Vermerk am Schritt, ausgeschaltet oder ohne Kennzeichnung: in Ordnung
    monkeypatch.setattr(ausloeser, "katalog", lambda: [_nutzer(repo_schreibt=True)])
    _assert_area_document_safe("01-base/kestra-flows", neu, "de")
    monkeypatch.setattr(ausloeser, "katalog", lambda: [_nutzer(aktiv=False)])
    _assert_area_document_safe("01-base/kestra-flows", neu, "de")
    monkeypatch.setattr(ausloeser, "katalog", lambda: [_nutzer()])
    _assert_area_document_safe("01-base/kestra-flows", {"kestra": {"flows": [ANDERER]}}, "de")
    # ein Satz Bereiche (Werksabgleich, Wiederherstellen) ändert die Abläufe womöglich mit
    pruefe_bereiche({"01-base/kestra-flows": neu}, "de")
