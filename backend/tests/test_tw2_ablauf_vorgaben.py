"""Plan 2026-11-11, TW-2: Vorgaben der Redaktion je Ablauf-Schritt gehen an die Module.

- Ein KI-Schritt trägt ``agent.vorgaben`` (je Sprache, Textfläche, höchstens 2000 Zeichen).
  Das ist redaktioneller Text, keine Eingabe der Person.
- Wartet ein Lauf an diesem Schritt, bekommt die Umgebung der Module die Vorgaben, auf beiden
  Wegen (Agent und Muster).
- ``ui_strukturentwurf`` gibt sie an das Verfahren v2 weiter; dort stehen sie im Systemteil
  (``test_themenbaum_v2_tv1``). Die Daten der Person (Thema, Hinweise) bleiben im Nutzerteil.
"""

from __future__ import annotations

import asyncio

import pytest
from pydantic import ValidationError

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf import ki_schritt


def _ablauf(**agent) -> AblaufArea:
    return AblaufArea.model_validate({"id": "tb", "titel": {"de": "TB"}, "schritte": [
        {"id": "entwurf", "typ": "agent", "text": {"de": "Los?"},
         "agent": {"werkzeuge": ["ui_strukturentwurf"], **agent}},
        {"id": "ende", "typ": "ende", "text": {"de": "Ende."}}]})


def test_das_feld_am_ki_schritt_und_seine_grenze():
    schritt = _ablauf(vorgaben={"de": "Lernfelder oben.", "en": "Learning fields first."})
    assert ki_schritt.vorgaben(schritt.schritte[0], "en") == "Learning fields first."
    nur_de = _ablauf(vorgaben={"de": "Lernfelder oben."}).schritte[0]
    assert ki_schritt.vorgaben(nur_de, "en") == "Lernfelder oben."
    assert ki_schritt.vorgaben(_ablauf().schritte[0], "de") == ""
    with pytest.raises(ValidationError):
        _ablauf(vorgaben={"de": "x" * 2001})


def test_der_dienst_gibt_die_vorgaben_der_umgebung_weiter(monkeypatch):
    from boerdi.ui_module import dienst
    from boerdi.ui_module.aufruf import Umgebung
    from boerdi.ui_module.katalog import katalog
    from tests.helfer_strukturentwurf_v2 import einsetzen

    attrappe = einsetzen(monkeypatch, grund="test")     # TV-4: an das Verfahren v2
    asyncio.run(dienst._strukturentwurf(katalog()["ui_strukturentwurf"], {"thema": "Karate"},
                                        Umgebung(vorgaben="Nach Graduierung.")))
    assert attrappe.letzter["vorgaben"] == "Nach Graduierung."


def test_der_muster_weg_reicht_sie_durch(monkeypatch):
    from boerdi.api.schemas_debug import ToolOutcome
    from boerdi.services import tool_loop_module
    from boerdi.ui_module.datenquelle import Ergebnis

    gesehen: dict = {}

    async def asynchron(name, args, umgebung=None):
        gesehen["umgebung"] = umgebung
        return Ergebnis(None, "t", ToolOutcome(tool=name, status="error", error="test"))

    monkeypatch.setattr(tool_loop_module, "asynchron", asynchron)
    for werkzeuge, erwartet in ((frozenset({"ui_strukturentwurf"}), "Nach Graduierung."),
                                (frozenset({"search_wlo_all"}), "")):
        state = {tool_loop_module.VORGABEN_KEY: ("Nach Graduierung.", werkzeuge)}
        asyncio.run(tool_loop_module._ergebnis(
            "ui_strukturentwurf", '{"thema": "Karate"}', ["ui_strukturentwurf"], state,
            tool_loop_module.Vorrunde(), [], [], 0, None))
        # Review TW-2, Befund 4: nur an Module, die der Schritt nennt
        assert gesehen["umgebung"].vorgaben == erwartet


# ── Review TW-2 ───────────────────────────────────────────────────────────────────────────────

def test_review_1_geleerte_vorgaben_sind_nicht_gesetzt():
    from boerdi.services.ablauf import treiber

    leer = _ablauf(vorgaben={"de": " "}, startknopf={"de": ""})
    assert leer.schritte[0].agent.vorgaben is None and leer.schritte[0].agent.startknopf is None
    assert treiber.fassung(leer) == treiber.fassung(_ablauf())
