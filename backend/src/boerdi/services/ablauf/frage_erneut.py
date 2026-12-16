"""Die offene Frage eines wartenden Laufs erneut zeigen (MS-Fix BE, Befund 2).

Die Wege „Hier weitermachen“, „Du bist schon mitten in …“ und der Hinweis ``kein_treffer`` zeigen
die Frage wieder. An einer Frage mit Chips genügen Text und Chips. An einer Mehrfachauswahl im
Auswahlfeld (``treiber.mehrfach_als_block``) hat sie keine Chips, und das alte Feld antwortet
nicht mehr (``ui_antwort`` schließt die offene Frage mit jedem Zug) — ohne ``freitext`` hinge der
Lauf. Darum kommt dort ein neues Feld: an den Lauf gebunden (``offener_block``) und als offene
Frage gemerkt. Geht das nicht (Block nicht baubar, Konflikt, Client ohne ``ui_entscheidung``),
bleiben es Chips (Einfachwahl).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from boerdi.api.schemas import ChatRequest, ChatResponse
from boerdi.api.schemas_ui import UiInfo
from boerdi.domain.config_models.ablauf import AblaufArea, Schritt
from boerdi.domain.ui_bloecke import DEBUG_KEY, fuer_den_debug_block
from boerdi.i18n import resolve_locale
from boerdi.services import arbeitsstand, vorgaenge
from boerdi.services.ablauf import treiber
from boerdi.services.ablauf import zug_basis as basis
from boerdi.services.ablauf.wahl_zug import knoepfe
from boerdi.ui_module.antwort import merke_frage


async def zeigen(session: Any, req: ChatRequest, session_state: dict, ablauf: AblaufArea,
                 schritt: Schritt, *, vorspann: str, frage: str, frage_im_text: bool = True,
                 danach: Iterable[str] = ()) -> ChatResponse:
    """Die Frage erneut. ``vorspann`` steht darüber; ``frage`` (eingesetzt) ist die Frage des
    Felds — mit Chips steht sie nur mit ``frage_im_text`` unter dem Vorspann. ``danach``: weitere
    Knöpfe hinter den Chips (etwa „Neu starten“)."""
    entities = session_state.setdefault("entities", {})
    if als_feld(req, schritt) and (feld := await _als_feld(
            session, req, entities, ablauf, schritt, vorspann, frage, list(danach))) is not None:
        return feld
    lang = resolve_locale(req.environment.locale)
    text = f"{vorspann}\n\n{frage}".strip() if frage_im_text else vorspann.strip()
    return await basis.fester_text(session, req, text, entities, [
        *knoepfe(ablauf.id, treiber.wahl_angebot(schritt, lang)), *danach])


def als_feld(req: ChatRequest, schritt: Schritt) -> bool:
    """Kommt die Frage dieses Zugs als Auswahlfeld (Studio-Schalter und Client, Befund 4)?"""
    return treiber.mehrfach_als_block(schritt, basis.gemeldete_module(req))


async def _als_feld(session: Any, req: ChatRequest, entities: dict[str, Any], ablauf: AblaufArea,
                    schritt: Schritt, vorspann: str, frage: str,
                    danach: list[str]) -> ChatResponse | None:
    aufrufer = arbeitsstand.aufrufer_fuer(req.session_id)
    vw = arbeitsstand.verweis(entities, aufrufer)
    v = await vorgaenge.lesen(session, vw["id"], aufrufer) if vw else None
    lauf = (v.akte or {}).get("lauf") if v is not None else None
    if (not isinstance(lauf, dict) or lauf.get("ablauf") != ablauf.id
            or lauf.get("schritt") != schritt.id or not treiber.wartet_auf_wahl(lauf, schritt)
            or not basis.gehoert_hierher(v, req.session_id)):
        return None
    umgebung = basis.umgebung(session, req, entities, ())
    aus = treiber.Ausgabe(lauf={**lauf, "status": treiber.WARTET},
                          texte=[t for t in (vorspann.strip(), frage.strip()) if t])
    block = await treiber.mehrfach_block(schritt, aus, umgebung)
    if block is None:
        return None
    aus.lauf["offener_block"] = block.block_id
    try:
        v = await vorgaenge.lauf_setzen(session, v, aus.lauf, status=basis.STATUS[treiber.WARTET],
                                        tage=arbeitsstand.tage())
        await session.commit()
    except vorgaenge.FESTHALTEN_KONFLIKTE:
        await session.rollback()
        return None
    entities[arbeitsstand.VERWEIS] = arbeitsstand.verweis_fuer(v, aufrufer)
    merke_frage(entities, block)
    await basis.update_session(session, req.session_id, entities=entities)
    text = basis.antwort_text(resolve_locale(req.environment.locale), aus)
    await basis.save_message(session, req.session_id, "assistant", text,
                             debug={DEBUG_KEY: fuer_den_debug_block([block])})
    return ChatResponse(session_id=req.session_id, content=text, quick_replies=danach,
                        ui=UiInfo(ui_bloecke=[block], fester_text=False))
