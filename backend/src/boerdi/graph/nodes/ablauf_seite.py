"""Hintergrund-Pings vor dem Speichern der Nutzernachricht (Paket AS-7a, Plan 2026-11-09 §5m, F-4).

Der Seiten-Ping eines wartenden Ablaufs ist kein Zug der Person. Er endet hier immer: mit dem
nächsten Schritt (die Seite passt), mit dem Hinweis des Schritts (``abweichung``/``umsehen``,
WF-4 — angezeigt, nicht gespeichert) oder mit einer leeren Antwort, die das Widget nicht zeigt.
So wird kein ``[ablauf-seite]`` gespeichert, und weder die Sicherheitsprüfung noch ein Modell
laufen.

Plan 2026-12-11 (Tour-Rückbau): ein Widget-Bündel aus der Zeit der eingebauten Web-Tour schickt
bei gesetztem Merker noch den Tour-Tick. Er bekommt die leere Antwort mit ``tour.active=false``
— das alte Bündel löscht damit seinen Merker und tickt nicht weiter.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.schemas import ChatResponse
from boerdi.domain.hintergrund_zug import ist_seiten_ping, ist_tour_tick
from boerdi.graph.state import TurnContext
from boerdi.services.ablauf import seite_zug


async def ablauf_seite(ctx: TurnContext, session: AsyncSession) -> TurnContext:
    env = ctx.req.environment
    if ist_seiten_ping(env.page_event):
        ctx.early_response = await seite_zug.angekommen(session, ctx.req, ctx.session_state)
    elif ist_tour_tick(env.tour_action):
        ctx.early_response = ChatResponse(session_id=ctx.req.session_id, content="",
                                          follow_up="none", tour={"active": False})
    return ctx
