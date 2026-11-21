"""Plan 2026-11-20, drittes Bestätigungs-Review (Befund 1): kein Deckel streicht den Chip.

Der Deckel der Schnellantworten (``display-rules.quick_replies.max_count``, ab Werk 2) strich den
an die Vorschau gebundenen Bestätigungs-Chip, sobald Steuer-Knöpfe neben ihm standen — am
Löschschritt („Aus WLO löschen“) bestätigt aber nur er, und nach „bitte den Knopf“ (``nur_knopf``)
verweist die Antwort ausdrücklich auf ihn. Er ist deshalb ein Steuer-Knopf wie „Vorschau erneut
zeigen“.
"""

from __future__ import annotations

import asyncio

import pytest

from boerdi.api.schemas import ChatRequest, ChatResponse
from boerdi.domain import abnahme_chip, wahl_knopf
from boerdi.domain.wahl_knopf import ist_steuer_knopf
from boerdi.services import config_loader
from boerdi.services import widget_postprocess as wp
from boerdi.services.ablauf import freigabe_zug
from boerdi.services.guide_qr_injector import begrenze_pillen

_ABNAHME = {abnahme_chip.FELD: "kennung-0123456789"}


def _chip() -> str:
    chip = abnahme_chip.knopf("Ja, so ausführen", _ABNAHME)
    assert chip is not None
    return chip


def _nachlauf(qrs: list[str], deckel: int, monkeypatch) -> list[str]:
    monkeypatch.setattr(config_loader, "load_display_rules_config",
                        lambda: {"quick_replies": {"max_count": deckel}})
    resp = ChatResponse(session_id="s-0123456789", content="Vorschau", quick_replies=list(qrs))
    req = ChatRequest(session_id="s-0123456789", message="x")
    return list(asyncio.run(wp._postprocess_response_for_widget_modes(req, resp)).quick_replies)


def test_der_bestaetigungs_chip_ist_ein_steuer_knopf():
    assert ist_steuer_knopf(_chip())
    assert abnahme_chip.AKTION in wahl_knopf._STEUER_AKTIONEN


@pytest.mark.parametrize("deckel", [0, 1, 2, 3, 4])
def test_am_loeschschritt_bleiben_alle_drei_knoepfe(deckel, monkeypatch):
    """Chip, „In WLO behalten“, „Ablauf abbrechen“ — ab Werk gilt der Deckel 2."""
    knoepfe = freigabe_zug.knoepfe("themenbaum", "de", vorgelegt=True, abnahme=_ABNAHME,
                                   werkzeug="wlo_delete_own_content", freigabe_id="f-1")
    assert len(knoepfe) == 3 and f"|{abnahme_chip.AKTION}|" in knoepfe[0]
    assert _nachlauf(knoepfe, deckel, monkeypatch) == knoepfe


@pytest.mark.parametrize("deckel", [0, 1, 2])
def test_am_gewoehnlichen_freigabe_schritt_bleibt_der_chip(deckel, monkeypatch):
    knoepfe = freigabe_zug.knoepfe("themenbaum", "de", vorgelegt=True, abnahme=_ABNAHME)
    assert len(knoepfe) == 2
    assert _nachlauf(knoepfe, deckel, monkeypatch) == knoepfe


@pytest.mark.parametrize("deckel", [0, 1, 2])
def test_die_wiedervorlage_nur_mit_dem_chip_behaelt_ihn(deckel, monkeypatch):
    """Nach „bitte den Knopf“ steht nur der Chip da — auch ``max_count: 0`` nimmt ihn nicht."""
    assert _nachlauf([_chip()], deckel, monkeypatch) == [_chip()]


@pytest.mark.parametrize("deckel", [0, 1, 2])
def test_text_vorschlaege_neben_dem_chip_bleiben_gedeckelt(deckel, monkeypatch):
    aus = _nachlauf(["Mehr zeigen", _chip(), "Noch etwas", "Und das"], deckel, monkeypatch)
    assert _chip() in aus
    assert len([q for q in aus if not q.startswith("__action__|")]) <= deckel


def test_begrenze_pillen_zaehlt_den_chip_nicht_mit():
    assert begrenze_pillen(["a", _chip(), "b", "c"], 2) == ["a", _chip(), "b"]


def test_ein_chip_ohne_kennung_ist_kein_steuer_knopf():
    """Nur die Aktion zählt für den Deckel; ein kaputter Chip löst ohnehin nichts ein."""
    assert not ist_steuer_knopf("Ja, so ausführen")
    assert not ist_steuer_knopf("__action__|kaputt")
