"""S1 (Plan 2026-11-20): der Zug eines Bestätigungs-Chips, der nichts eingelöst hat.

Der Vorlauf (``graph/nodes/preflight``) gibt den Chip „Ja, so ausführen“ (Direkt-Aktion
``domain/abnahme_chip.AKTION``) denselben Schritten wie eine getippte Zustimmung: Hinweis zur
Anmeldung, Abnahme eines Laufs, Einlösen (``write_approval.redeem_write_approval``). Antwortet
keiner davon, bleibt genau zweierlei:

- :func:`als_text` — die Kennung passt, aber die Angaben waren zu groß zum Merken: einlösen kann
  nur der Fingerabdruck-Weg der Werkzeug-Schleife. Der Zug geht als Text weiter, wie getippt.
- :func:`gilt_nicht_mehr` — sonst: keine offene Abnahme mehr (schon eingelöst, verworfen) oder
  ihre Frist ist um. Ein fester Satz; der Zug endet hier und erreicht nie das Modell — es läse
  „Ja, so ausführen“ ohne Zusammenhang. Kam derselbe Klick noch einmal an, heißt der Satz „schon
  verarbeitet“ (S1-Review, Befund 3).

Der Chip einer ÄLTEREN Vorschau, während eine neuere offen ist, kommt hier nicht an: den
beantwortet das Einlösen selbst mit der Vorschau, die jetzt gilt
(``write_approval._zustimmung_unklar``).
"""

from __future__ import annotations

import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.schemas import ChatRequest, ChatResponse, DebugInfo
from boerdi.domain import abnahme_chip
from boerdi.domain.write_confirm import is_expired
from boerdi.i18n import bot_text, resolve_locale
from boerdi.services import plan_fortsetzen
from boerdi.services import write_approval as abnahme
from boerdi.services.ablauf import freigabe_zug

logger = logging.getLogger(__name__)

_OFFEN = "_pending_write"


def als_text(req: ChatRequest, session_state: dict) -> bool:
    """Geht dieser Chip-Zug als getippte Zustimmung weiter?

    Nur, wenn alles zutrifft: die Kennung passt zur offenen Abnahme, sie gehört dem Aufrufer und
    ist frisch, ihre Angaben wurden NICHT gemerkt (``write_confirm.MAX_REMEMBERED_ARGS_BYTES``),
    sie ist kein Plan (den löst nur der Vorlauf ein). Die Nachricht ist dabei die glatte
    Zustimmung, die der Chip als Beschriftung trägt (``write_approval.chip_kennung``). Danach
    gelten die Regeln des getippten Ja; das Urteil dieses Zugs („zugestimmt“) hat ``setup`` an
    derselben Kennung gefällt."""
    offen = (session_state.get("entities") or {}).get(_OFFEN)
    if not abnahme_chip.passt(abnahme.chip_kennung(req, session_state), offen):
        return False
    return (abnahme._gehoert_dem_aufrufer(offen)
            and not isinstance(offen.get("args"), dict) and bool(offen.get("token"))
            and not plan_fortsetzen.ist_plan(str(offen.get("tool") or ""))
            and not is_expired(offen, now=time.time()))


async def gilt_nicht_mehr(session: AsyncSession | None, req: ChatRequest,
                          session_state: dict) -> ChatResponse:
    """„Diese Vorschau gilt nicht mehr — mit diesem Klick wurde nichts ausgeführt.“

    Der Satz behauptet nicht, es sei nie etwas geändert worden: nach einem Doppelklick hat der
    erste Klick geschrieben. Was noch als offene Abnahme dalag (abgelaufen, nicht einlösbar),
    fällt hier weg — auch in der Datenbank —, damit der Satz stimmt. Wartet ein Lauf auf seine
    Freigabe, steht „Vorschau erneut zeigen“ darunter.

    **„Das ist schon verarbeitet …“** (S1-Review, Befund 3), wenn der Chip die Kennung der zuletzt
    verbrauchten Abnahme trägt (``write_approval.schon_verarbeitet``): derselbe Klick kam noch
    einmal an — das Widget sendet neu, wenn die Verbindung vor der Annahme abbricht —, und die
    erste Übertragung kann ausgeführt haben. „Mit diesem Klick wurde nichts ausgeführt“ wäre
    dann falsch; auch dem zweiten Klick eines Doppelklicks sagt der neue Satz mehr."""
    lang = resolve_locale(req.environment.locale)
    entities = session_state.setdefault("entities", {})
    # Abschluss-Review (B-2, A-4): nach „ausgelastet“ ist nichts verarbeitet (die Kennung fällt
    # in ``write_approval._liegen_lassen``); gefragt wird mit dem Zustand des Zugs
    verarbeitet = abnahme.schon_verarbeitet(req, session_state)
    if entities.pop(_OFFEN, None) is not None:
        logger.info("Bestätigungs-Chip ohne einlösbare Abnahme — der offene Vorgang fällt weg")
    debug = DebugInfo(pattern="M18", tools_called=[], entities={
        "reason": "chip_verarbeitet" if verarbeitet else "chip_veraltet"})
    knopf = freigabe_zug.weiter_knopf(req.session_id, session_state, lang)
    antwort = ChatResponse(
        session_id=req.session_id,
        content=bot_text(lang, "write.chipDone" if verarbeitet else "write.chipStale"),
        quick_replies=[knopf] if knopf else [], debug=debug)
    await abnahme._persist(session, req, session_state, antwort.content, debug)
    return antwort
