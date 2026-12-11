"""Plan 2026-12-11 (W1): Schalter für eingebaute Werkzeuge im Bereich ``01-base/engine``."""

from __future__ import annotations

from boerdi.domain import eingebaute_werkzeuge as ew
from boerdi.domain.config_models.engine import EngineArea
from boerdi.services import turn_persist


def test_bekannte_namen_bleiben_unbekannte_fallen_still_weg():
    # Ein Tippfehler darf nie die ganze Anlage auf die Vorgabe (Muster-Engine) werfen.
    area = EngineArea.model_validate({"mode": "agent",
                                      "werkzeuge_aus": ["ui_inhaltsrahmen", "gibtsnicht", 3]})
    assert area.mode == "agent"
    assert area.werkzeuge_aus == ["ui_inhaltsrahmen"]


def test_vorgabe_ist_alles_an():
    assert EngineArea().werkzeuge_aus == []


def test_box_und_ergebnis_tragen_eine_warnung():
    assert ew.MIT_WARNUNG == frozenset({"ui_inhaltsrahmen", "liefere_ergebnis"})
    assert set(ew.SCHALTBAR) >= ew.MIT_WARNUNG


def test_box_aus_schaltet_auch_den_textweg_der_muster_maschine(monkeypatch):
    from boerdi.services import betriebsschalter
    monkeypatch.setattr(betriebsschalter, "eingebaute_aus", lambda: frozenset({"ui_inhaltsrahmen"}))
    assert turn_persist._boxen_erlaubt({"inline_documents": {"enabled": True}}) is False
    monkeypatch.setattr(betriebsschalter, "eingebaute_aus", lambda: frozenset())
    assert turn_persist._boxen_erlaubt({"inline_documents": {"enabled": True}}) is True
