"""Plan 2026-12-04, BA-1: die Spec für den Eintrag im Dienste-Proxy der b-api.

Die b-api vergibt Rechte je Pfad und Methode NUR aus der OpenAPI des Dienstes; ein Pfad, den das
Widget ruft und der hier fehlt, antwortet hinter der b-api mit 403 — das sähe aus wie „Chatbot
kaputt“. Deshalb: jeder Pfad, den das Widget-Bündel an seine API-Basis schickt, steht in der Spec
(aus dem Quelltext gesammelt), und Verwaltung, Studio und Sitzungstausch stehen nie darin.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from boerdi.api.openapi_public import OEFFENTLICH, PROXY, proxy_spec
from boerdi.main import create_app

_PROJEKTE = Path(__file__).resolve().parents[2] / "frontend" / "projects"
#: Alles, was ins Widget-Bündel geht (Review BA-1: nicht nur ``ui``).
_QUELLEN = tuple(_PROJEKTE / n / "src" for n in ("ui", "ui-module", "widget"))


def _operationen(spec: dict) -> set[tuple[str, str]]:
    return {(pfad, methode) for pfad, ops in spec["paths"].items() for methode in ops}


def _als_muster(pfad: str) -> re.Pattern[str]:
    return re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(pfad)) + "$")


def _widget_pfade() -> set[str]:
    """Pfade, die das Widget an ``${baseUrl}`` (= ``…/api``) hängt, als ``/api/…``."""
    fehlt = [q for q in _QUELLEN if not q.is_dir()]
    if fehlt:
        pytest.fail(f"Widget-Quelltext fehlt: {fehlt} — der Test braucht den ganzen Baum")
    gefunden: set[str] = set()
    for datei in (d for q in _QUELLEN for d in q.rglob("*.ts")):
        if datei.name.endswith(".spec.ts"):
            continue
        text = datei.read_text(encoding="utf-8")
        # Feste Segmente und eingesetzte Werte (`${…}` → ein Segment), z. B. der Verlauf.
        for rest in re.findall(
                r"\$\{(?:this\.)?baseUrl\}((?:/[A-Za-z0-9_-]+|/\$\{[^}]*\})+)", text):
            gefunden.add("/api" + re.sub(r"\$\{[^}]*\}", "x", rest))
        for rest in re.findall(r"\$\{apiBase\}(/api/[A-Za-z0-9_/-]+)", text):
            gefunden.add(rest)
        # Ablage: `${o.basis}/ui/ablage/${s.schritt}` mit den drei Schritten.
        if "/ui/ablage/${s.schritt}" in text:
            gefunden |= {f"/api/ui/ablage/{s}" for s in ("vorbereiten", "datei", "abschluss")}
    return gefunden


def test_die_proxy_spec_steht_unter_eigener_adresse() -> None:
    spec = TestClient(create_app()).get("/openapi-bapi.json").json()
    assert _operationen(spec) == set(PROXY)
    assert set(OEFFENTLICH) <= set(PROXY)


def test_jeder_widget_pfad_steht_in_der_proxy_spec() -> None:
    muster = [_als_muster(p) for p, _ in PROXY]
    pfade = _widget_pfade()
    assert "/api/chat/stream" in pfade and "/api/ui/ablage/datei" in pfade  # Sammler greift
    fehlend = sorted(p for p in pfade if not any(m.match(p) for m in muster))
    assert not fehlend, f"Widget-Pfade ohne Eintrag in PROXY (hinter der b-api 403): {fehlend}"


def test_jede_proxy_operation_gibt_es_in_der_app() -> None:
    voll = create_app().openapi()["paths"]
    for pfad, methode in PROXY:
        assert methode in voll.get(pfad, {}), (pfad, methode)


@pytest.mark.parametrize("verboten", [
    "/studio", "/api/admin", "/api/eval", "/api/config/data", "/api/sitzung", "/api/health",
    "/api/debug", "/widget", "/api/static", "/api/rag", "/api/config/restore",
])
def test_verwaltung_und_tausch_nie_in_der_proxy_spec(verboten: str) -> None:
    spec = proxy_spec(create_app())
    assert not any(p == verboten or p.startswith(verboten + "/") for p in spec["paths"])


def test_die_oeffentliche_spec_bleibt_unveraendert() -> None:
    spec = TestClient(create_app()).get("/openapi.json").json()
    assert _operationen(spec) == set(OEFFENTLICH)


def test_export_schreibt_die_proxy_spec() -> None:
    import importlib.util
    import json

    pfad = Path(__file__).resolve().parents[1] / "scripts" / "export_openapi.py"
    modul_spec = importlib.util.spec_from_file_location("export_openapi", pfad)
    modul = importlib.util.module_from_spec(modul_spec)
    modul_spec.loader.exec_module(modul)
    assert modul.OUT_BAPI.name == "openapi-bapi.json"
    assert _operationen(json.loads(modul.render_bapi())) == set(PROXY)


#: BA-3: GET-Antworten speichert die b-api geteilt, wenn ein Eintrag ohne ``forwardDelegation``
#: läuft (POST nie). Diese GETs sind für alle gleich; jeder andere GET der Proxy-Spec muss
#: ``no-store`` tragen (der Verlauf: ``api/sessions.py``). Neuer GET → hier einordnen.
_GET_FUER_ALLE = {"/api/speech/status", "/api/config/guide-mode"}


def test_persoenliche_get_der_proxy_spec_tragen_no_store() -> None:
    gets = {pfad for pfad, methode in PROXY if methode == "get"}
    persoenlich = gets - _GET_FUER_ALLE
    # Der Verlauf trägt ``private, no-store`` — geprüft in ``test_sessions_router``.
    assert persoenlich == {"/api/sessions/{session_id}/messages"}
