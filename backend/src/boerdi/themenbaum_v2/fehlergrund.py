"""Warum ein Lauf v2 keinen Baum brachte — als Grund des Chatbots (Plan 2026-12-15, TV-1, NV-9).

Die Gründe und ihre Sätze an die KI sind die des alten Dienstes (``ui_module/dienst_fehler.FEHLER``,
``services/strukturentwurf_dienst._obere_ebene``):

* ``ausgelastet`` — kein Platz beim Anbieter (``LlmAusgelastet``) oder eine Überlast-Antwort
  (HTTP 429, ``openai.RateLimitError``; beim Treiber ``generator`` dessen 429). Abweichung vom
  alten Dienst, der 429 nach der Wiederholung ``voruebergehend`` nannte: die Person bekommt so den
  Satz „das System ist ausgelastet“, der zu einer Überlast passt.
* ``frist`` — die eigene Frist (``TimeoutError``, Schrittgrund ``deadline``).
* ``voruebergehend`` — der Anbieter auch nach einer Wiederholung nicht erreichbar (5xx, Netz;
  :func:`.wiederholen.voruebergehend`), beim Generator Netzfehler und HTTP ≥ 500.
* sonst ``fehler``.

Das Verfahren hüllt die Ursache ein (``VerfahrenFehler`` ← ``LlmSchrittFehler`` ← Ausnahme des
Transports, je ``raise … from``) — darum zählt die ganze Kette. Nie Inhalt, nur Art und Status.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Final

import openai

from boerdi.services.llm_parallel import LlmAusgelastet
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.wiederholen import voruebergehend

AUSGELASTET: Final = "ausgelastet"
FRIST: Final = "frist"
VORUEBERGEHEND: Final = "voruebergehend"
FEHLER: Final = "fehler"
_KETTE_HOECHSTENS: Final = 8


def _kette(fehler: BaseException) -> Iterator[BaseException]:
    e: BaseException | None = fehler
    for _ in range(_KETTE_HOECHSTENS):
        if e is None:
            return
        yield e
        # ``raise … from`` trägt die Ursache; sonst der Fehler, in dessen Behandlung er entstand
        e = e.__cause__ if e.__cause__ is not None else (
            None if e.__suppress_context__ else e.__context__)


def _treiber_status(e: BaseException) -> tuple[str | None, int | None]:
    # spät: der Treiber lädt das Verfahren, das Verfahren nie dieses Modul
    from boerdi.themenbaum_v2.treiber import TreiberFehler

    if isinstance(e, TreiberFehler):
        return e.code, e.status
    return None, None


def _ausgelastet(e: BaseException) -> bool:
    if isinstance(e, LlmAusgelastet | openai.RateLimitError):
        return True
    return _treiber_status(e)[1] == 429


def _frist(e: BaseException) -> bool:
    return isinstance(e, TimeoutError) or (isinstance(e, LlmSchrittFehler)
                                           and e.grund == "deadline")


def _voruebergehend(e: BaseException) -> bool:
    if voruebergehend(e):
        return True
    code, status = _treiber_status(e)
    return code == "GENERATOR_UNREACHABLE" or (status is not None and status >= 500)


def grund(fehler: BaseException) -> str:
    """Der Grund zu ``fehler`` — in der Reihenfolge ausgelastet, frist, voruebergehend, fehler."""
    kette = list(_kette(fehler))
    for pruefe, name in ((_ausgelastet, AUSGELASTET), (_frist, FRIST),
                         (_voruebergehend, VORUEBERGEHEND)):
        if any(pruefe(e) for e in kette):
            return name
    return FEHLER
