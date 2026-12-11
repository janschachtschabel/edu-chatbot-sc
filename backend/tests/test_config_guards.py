"""Schlüssel- und Modellprüfung der generischen Schreibwege (Paket 4, D3).

Externes Audit F07: Das Wiederherstellen schrieb Bereiche ohne Modellprüfung,
und ``.``-Segmente sowie verschachtelte Muster- und Personen-Schlüssel kamen
durch. Ohne Datenbank — die Endpunkt-Tests stehen in
``test_snapshots_endpoints.py`` und ``test_config_data_endpoint.py``.
"""

from __future__ import annotations

import pytest

from boerdi.api.config_guards import is_restorable_area_key, modell_fehler


@pytest.mark.parametrize("key", [
    "01-base/welcome-config",
    "01-base/ohne-modell",            # ohne Modell — kommt trotzdem zurück
    "03-patterns/m01-krisen-empathie",
    "04-personas/p-lk",
])
def test_gueltige_schluessel_kommen_durch(key):
    assert is_restorable_area_key(key)


@pytest.mark.parametrize("key", [
    "01-base/./welcome-config",       # dieselbe Datei unter zweitem Namen
    "./01-base/welcome-config",
    "03-patterns/a/b",                 # je Muster genau ein Blatt
    "04-personas/x/y",
    "03-patterns",                     # die Gruppe selbst ist kein Dokument
    "04-personas",
    "../boese",
    "01-base//x",
    "/01-base/x",
])
def test_ungueltige_schluessel_werden_abgewiesen(key):
    assert not is_restorable_area_key(key)


def test_ein_wert_gegen_das_modell_wird_mit_ort_gemeldet():
    fehler = modell_fehler("01-base/welcome-config",
                           {"welcome": {"start_chips": "not-a-list"}})
    assert fehler
    assert fehler[0]["loc"] == ["welcome", "start_chips"]
    assert "input" not in fehler[0]  # der eingereichte Inhalt geht nicht zurück


def test_ein_gueltiger_bereich_hat_keine_fehler():
    assert modell_fehler("01-base/welcome-config",
                         {"welcome": {"quick_replies": ["a"]}}) == []


def test_ein_bereich_ohne_modell_passiert():
    assert modell_fehler("01-base/ohne-modell", {"top_k": "sieben"}) == []


# ── Paket 4, D6: Lotsen-Regeln mit ungültigem Muster ──────────────────────────

def test_ein_ungueltiges_lotsen_muster_wird_beim_speichern_abgewiesen():
    from fastapi import HTTPException

    from boerdi.api.config_guards import _assert_area_document_safe

    doc = {"message_rules": [
        {"pattern": "oer", "label": "OER", "url": "https://wirlernenonline.de/oer"},
        {"pattern": "(", "label": "Kaputt", "url": "https://wirlernenonline.de/x"},
    ]}
    with pytest.raises(HTTPException) as err:
        _assert_area_document_safe("02-domain/guide-rules", doc, "de")
    assert err.value.status_code == 400
    assert "2" in err.value.detail and "Kaputt" in err.value.detail


def test_gueltige_lotsen_muster_passieren():
    from boerdi.api.config_guards import _assert_area_document_safe

    doc = {"message_rules": [{"pattern": "klima(wandel)?", "label": "K", "url": "https://x"}]}
    _assert_area_document_safe("02-domain/guide-rules", doc, "de")


@pytest.mark.parametrize("key", ["03-patterns/.", "04-personas/.", "03-patterns/.."])
def test_der_formular_weg_weist_punkt_blaetter_ab(key):
    # Prüfer 2026-10-04: `PUT /api/config/data/03-patterns/%2E` legte einen
    # Bereich `03-patterns/.` an. Das Wiederherstellen weist denselben Schlüssel
    # ab — aus einer Sicherung kam er also nie zurück, nur mit einer Warnung.
    from fastapi import HTTPException

    from boerdi.api.config_guards import _resolve_area

    with pytest.raises(HTTPException) as err:
        _resolve_area(key, file_key=True)
    assert err.value.status_code in (400, 404)


def test_ein_nicht_speicherbarer_bereich_steht_mit_sqlstate_im_log(caplog):
    # Zweites Review 4b: Die 400 verschluckte die Ursache. Vorher stand die 500
    # samt Traceback im Log; jetzt steht dort Bereich und SQLSTATE, nie der Inhalt.
    import asyncio

    from starlette.requests import Request

    from boerdi.api.config_antworten import nicht_speicherbar_antwort
    from boerdi.services.config_conflict import BereichNichtSpeicherbar

    anfrage = Request({"type": "http", "method": "PUT", "path": "/", "headers": []})
    fehler = BereichNichtSpeicherbar("01-base/x", sqlstate="22P02")
    with caplog.at_level("WARNING", logger="boerdi.api.config_guards"):
        antwort = asyncio.run(nicht_speicherbar_antwort(anfrage, fehler))
    assert antwort.status_code == 400
    assert [(r.levelname, r.getMessage()) for r in caplog.records] == [
        ("WARNING", "config area '01-base/x' not storable (SQLSTATE 22P02)")]


def test_ein_wert_ohne_json_steht_mit_der_fehlerart_im_log(caplog):
    # Paket 4c, A2: Ohne SQLSTATE nennt das Log die Art des Fehlers, nie den Inhalt.
    import asyncio

    from starlette.requests import Request

    from boerdi.api.config_antworten import nicht_speicherbar_antwort
    from boerdi.services.config_conflict import BereichNichtSpeicherbar

    fehler = BereichNichtSpeicherbar("01-base/x")
    fehler.__cause__ = TypeError("Object of type date is not JSON serializable")
    anfrage = Request({"type": "http", "method": "PUT", "path": "/", "headers": []})
    with caplog.at_level("WARNING", logger="boerdi.api.config_guards"):
        asyncio.run(nicht_speicherbar_antwort(anfrage, fehler))
    assert [r.getMessage() for r in caplog.records] == [
        "config area '01-base/x' not storable (TypeError)"]


def test_eigene_meldungen_der_modelle_kommen_ohne_pydantic_vorsatz():
    """Zweites Review Tour-Rückbau: ein ``ValueError`` im Modell kam im Studio als „Value error,
    Bitte …“ an — der Vorsatz ist Technik, die Meldung ist für die Redaktion geschrieben."""
    fehler = modell_fehler("01-base/welcome-config",
                           {"welcome": {"start_chips": [{"label": "a", "kind": "ablauf"}]}})
    assert fehler[0]["msg"] == "Bitte einen Ablauf wählen (Art „Ablauf starten“)"
