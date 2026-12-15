"""Vorübergehende Fehler des Anbieters: einmal wiederholen (Plan 2026-12-15, TV-1, NV-9).

Aus ``services/strukturentwurf_wiederholen`` hierher verlegt (Plan 2026-11-19, A1, E3), damit das
Verfahren v2 dieselbe Regel nutzt, wenn das alte Verfahren entfällt (TV-6). Der alte Modulname
bleibt bis dahin als Hülle; die Texterkennung (``services/dokumente/ocr``) nutzt jetzt diese.

Befund S1: ein 503 beim Aufruf wurde zum Sammelgrund ``fehler`` — dessen Text schickt die KI in
die Sackgasse („antworte ohne Entwurf“). ``gpt-6-luna`` läuft über die Responses-Brücke, dort
wiederholt das SDK nur 1–2 Mal (``services/llm``, Modulkopf). Deshalb: **einmal** nach
:data:`PAUSE_S` wiederholen, wenn die Frist es erlaubt; bleibt der Fehler, entscheidet der Aufrufer.

Eine Zeitüberschreitung der eigenen Frist (``TimeoutError``) gehört nicht dazu — sie ist ``frist``.

Review Paket A, MINOR 4: EINE Regel mit dem übrigen Transport — vorübergehend ist, was
``llm_ereignisse.ist_voruebergehend`` so nennt (``openai.APITimeoutError`` samt
``litellm.Timeout``, 429, ``APIConnectionError`` nur mit einem Netzfehler in der Kette — LiteLLM
bildet JEDE Ausnahme ohne Status darauf ab), dazu jede Antwort mit Status ≥ 500
(``openai.APIStatusError``: 500, 502, 503).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Final

import openai

from boerdi.services.llm_ereignisse import ist_voruebergehend

PAUSE_S: Final = 2.0


def voruebergehend(fehler: BaseException) -> bool:
    """Ist ``fehler`` ein vorübergehender Fehler des Anbieters (5xx, Verbindung, Zeit beim
    Anbieter)? Die eigene Frist (``TimeoutError``) nie."""
    if isinstance(fehler, TimeoutError):
        return False
    status = getattr(fehler, "status_code", None)
    fuenfhundert = isinstance(fehler, openai.APIStatusError) and isinstance(status, int) and (
        status >= 500)
    return fuenfhundert or ist_voruebergehend(fehler)


async def einmal_wiederholt[T](aufruf: Callable[[], Awaitable[T]], rest: Callable[[], float],
                               mindest_rest_s: float, *, pause_s: float | None = None) -> T:
    """``aufruf()`` — bei einem vorübergehenden Fehler genau ein zweites Mal nach ``pause_s``
    (ohne Angabe :data:`PAUSE_S`), sofern danach noch ``mindest_rest_s`` bleiben. Sonst geht der
    Fehler weiter."""
    pause = PAUSE_S if pause_s is None else pause_s
    try:
        return await aufruf()
    except Exception as e:
        if not voruebergehend(e) or rest() - pause < mindest_rest_s:
            raise
    await asyncio.sleep(pause)
    return await aufruf()
