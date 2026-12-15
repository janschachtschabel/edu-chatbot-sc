"""Vorübergehende Fehler des Anbieters beim Strukturentwurf (Plan 2026-11-19, A1, E3).

Plan 2026-12-15, TV-1: die Regel lebt jetzt in :mod:`boerdi.themenbaum_v2.wiederholen` (das
Verfahren v2 nutzt sie auch). Dieses Modul bleibt als Hülle für das alte Verfahren, bis es in TV-6
entfällt — mit eigenem :data:`PAUSE_S`, damit seine Tests die Pause weiter hier setzen können.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Final

from boerdi.themenbaum_v2 import wiederholen as _regel
from boerdi.themenbaum_v2.wiederholen import voruebergehend

__all__ = ["PAUSE_S", "einmal_wiederholt", "voruebergehend"]

PAUSE_S: Final = _regel.PAUSE_S


async def einmal_wiederholt[T](aufruf: Callable[[], Awaitable[T]], rest: Callable[[], float],
                               mindest_rest_s: float) -> T:
    """Wie :func:`boerdi.themenbaum_v2.wiederholen.einmal_wiederholt`, Pause aus diesem Modul."""
    return await _regel.einmal_wiederholt(aufruf, rest, mindest_rest_s, pause_s=PAUSE_S)
