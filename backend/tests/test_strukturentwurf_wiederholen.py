"""Plan 2026-11-19, A1 (E3, S1): vorübergehende Fehler des Anbieters beim Strukturentwurf.

Welche Fehler als vorübergehend gelten (``themenbaum_v2.wiederholen.voruebergehend``) und welchen
Satz die KI dann bekommt. Die Wiederholung im Lauf v2 prüft ``test_themenbaum_v2_tv1``. Kein echtes
LLM.
"""

from __future__ import annotations

import asyncio

import httpx
import litellm
import pytest

from boerdi.themenbaum_v2 import wiederholen
from boerdi.ui_module import aufruf
from boerdi.ui_module.dienst_fehler import FEHLER
from boerdi.ui_module.namen import STRUKTURENTWURF


def _503() -> Exception:
    return litellm.exceptions.ServiceUnavailableError("503", "openai", "gpt-6-luna")


def _mit_netzfehler(fehler: Exception) -> Exception:
    fehler.__cause__ = httpx.ConnectError("weg")
    return fehler


@pytest.mark.parametrize("fehler", [
    _503(),
    litellm.exceptions.InternalServerError("500", "openai", "m"),
    litellm.exceptions.BadGatewayError("502", "openai", "m"),
    # Review A, MINOR 4: ``litellm.Timeout`` erbt von ``openai.APITimeoutError``
    litellm.exceptions.Timeout("zu langsam", "m", "openai"),
    _mit_netzfehler(litellm.exceptions.APIConnectionError("weg", "openai", "m")),
])
def test_voruebergehend_erkennt_die_klassen_des_anbieters(fehler):
    assert wiederholen.voruebergehend(fehler)


@pytest.mark.parametrize("fehler", [
    ValueError("kaputt"), litellm.exceptions.BadRequestError("400", "m", "openai"),
    TimeoutError(),
    # Review A, MINOR 4: LiteLLM macht JEDE Ausnahme ohne Status zum ``APIConnectionError`` — ohne
    # Netzfehler in der Kette ist es ein Programmfehler, kein vorübergehender
    litellm.exceptions.APIConnectionError("TypeError im Adapter", "openai", "m")])
def test_anderes_ist_nicht_voruebergehend(fehler):
    assert not wiederholen.voruebergehend(fehler)


async def test_der_text_an_die_ki_sagt_gleich_nochmal_statt_ohne_entwurf(monkeypatch):
    from tests.helfer_strukturentwurf_v2 import einsetzen

    einsetzen(monkeypatch, grund="voruebergehend")     # TV-4: Grund des Verfahrens v2
    ende = asyncio.get_running_loop().time() + 60
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"},
                                 aufruf.Umgebung(frist_ende=ende))
    assert erg.block is None and erg.outcome.error == "voruebergehend"
    assert erg.text == FEHLER["voruebergehend"].format(name=STRUKTURENTWURF)
    assert "nochmal" in erg.text and "ohne Entwurf" not in erg.text
    assert "nicht noch einmal auf" in erg.text
