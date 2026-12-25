"""Die offene Frage eines UI-Moduls im ersten Knoten des Zugs schließen (Paket U1-d1).

Gerufen in ``graph/nodes/setup`` — vor der Schreib-Abnahme (jede Modul-Antwort zählt dort als
NEIN, auch eine verworfene; Review U1-d1) und vor jedem frühen Ausgang. Prüfregeln in
``ui_module/antwort``.

**Jeder Vordergrund-Zug schließt die Frage**, auch ohne Antwort: Danach gehört die nächste Eingabe
der Person keiner Frage mehr, und eine späte ``ui_antwort`` (zweites Fenster, gespeicherter
Verlauf) trifft nichts. Gespeichert wird sofort — wie bei der Schreib-Abnahme gehen nicht alle
Wege nach dem Vorlauf über ``persist`` (Direkt-Aktionen, Tour).

**Ein Hintergrund-Zug** (Kontext-Ping, Tour-Tick; ``domain/hintergrund_zug``) schickt das Widget
von sich aus; er ist keine Antwort der Person. Er lässt die Frage stehen und trägt nie eine
Antwort.

**Ein abgewiesener Zug** (Drosselung, ausgefallene Moderation) bittet die Person, es noch einmal
zu versuchen — die Knoten dafür öffnen die Frage wieder (:func:`frage_wieder_oeffnen`).
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.schemas import ChatRequest
from boerdi.api.schemas_ui import UiInfo
from boerdi.services.db_sessions import (
    antwort_abgewiesen_merken,
    sitzung_entities_frisch,
    update_session,
)
from boerdi.ui_module.antwort import OFFENE_FRAGE, antwort_pruefen

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FrageSchluss:
    """Was der Zug über die offene Frage weiß.

    ``antwort``: die geprüfte Antwort (``ui_module/antwort.antwort_pruefen``) oder ``None``.
    ``frage``: die Frage, die dieser Zug geschlossen hat (``merke_frage``) — ohne geprüfte Antwort
    steht sie gerahmt vor der Nachricht an die KI (Review U1-d1, Befund 3). ``None`` ohne offene
    Frage und im Hintergrund-Zug.
    """

    antwort: dict[str, Any] | None = None
    frage: dict[str, Any] | None = None


async def offene_frage_schliessen(
    session: AsyncSession | None, req: ChatRequest, session_state: dict, *,
    hintergrund: bool = False,
) -> FrageSchluss:
    """Die offene Frage schließen und eine mitgeschickte Antwort prüfen.

    ``hintergrund``: ein Zug, den das Widget von sich aus schickt (Kontext-Ping, Tour-Tick) oder das
    automatische Abholen eines Ablauf-Auftrags (Querschnitts-Review 2026-11-06, M1) — die offene
    Frage bleibt dann offen, eine mitgeschickte Antwort wird verworfen.

    Setzt ``req.ui_antwort`` auf ``None``, wenn sie nicht geprüft übernommen wird — die übrigen
    Knoten sehen dann einen gewöhnlich getippten Zug. Dass eine Antwort KAM, merkt sich ``setup``
    vorher: für die Schreib-Abnahme zählt auch eine verworfene als NEIN.
    """
    if hintergrund:
        if req.ui_antwort is not None:
            logger.info("UI-Antwort in einem Hintergrund-Zug verworfen")
        req.ui_antwort = None
        return FrageSchluss()
    entities = session_state.setdefault("entities", {})
    offen = entities.pop(OFFENE_FRAGE, None)
    geprueft = antwort_pruefen(offen, req.ui_antwort) if req.ui_antwort is not None else None
    if geprueft is None:
        req.ui_antwort = None
    if offen is not None:
        await update_session(session, req.session_id, entities=entities)
    return FrageSchluss(antwort=geprueft, frage=offen if isinstance(offen, dict) else None)


async def frage_wieder_oeffnen(session: AsyncSession | None, req: ChatRequest, session_state: dict,
                               frage: dict[str, Any] | None) -> UiInfo:
    """Die von diesem Zug geschlossene Frage (``ctx.geschlossene_frage``) zurückschreiben, weil er
    mit „versuch es noch einmal“ endet. Zurück kommt ``ui`` der Antwort, mit
    ``frage_wieder_offen`` = Kennung des Blocks — leer, wenn der Zug keine Frage geschlossen hat
    oder das Schreiben scheitert (die Absage geht trotzdem hinaus). Nie bei hohem Risiko rufen."""
    if frage is None:
        return UiInfo()
    block_id = frage.get("block_id")
    try:
        # Nur die Frage, auf einem FRISCH gelesenen Stand unter Sperre (wie der Verweis in
        # ``api/ui_ablage``): was ein Endpunkt außerhalb des Zugs inzwischen schrieb, bleibt
        frisch = await sitzung_entities_frisch(session, req.session_id)
        if frisch is None:
            await session.rollback()
            return UiInfo()
        await antwort_abgewiesen_merken(session, req.session_id, block_id)
        await update_session(session, req.session_id, entities={**frisch, OFFENE_FRAGE: frage})
    except Exception as fehler:  # noqa: BLE001 — wie das Speichern der Absage
        logger.warning("Offene Frage nicht zurückgeschrieben (%s)", type(fehler).__name__)
        with contextlib.suppress(Exception):
            await session.rollback()
        return UiInfo()
    session_state.setdefault("entities", {})[OFFENE_FRAGE] = frage
    return UiInfo(frage_wieder_offen=block_id)
