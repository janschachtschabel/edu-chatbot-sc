"""``POST /api/ui/strukturentwurf/vorschlag`` und ``…/redaktion`` (Plan 2026-12-15, TE-2/TE-3).

Die Brücke zur großen Bearbeitungsansicht der Gastseite (Events ``collectionTreeProposed`` /
``collectionTreeConfirmed``, die die Shell feuert bzw. empfängt). Öffentlich wie
``/api/ui/themenbaum/zweig``: kein Zug, keine KI, nichts gespeichert — nur Umwandlung und
Prüfung (``services/strukturentwurf_redaktion``). Die Bremsen gelten trotzdem:
``struktur_rate_limit`` (enger als die Zug-Routen), die Sitzung muss existieren, der Entwurf muss
im Studio aktiv sein, und die Anfrage hat eine feste Obergrenze. Umgerechnet wird in einem Thread
(``asyncio.to_thread``) — ein Entwurf bis 1 MB hielte sonst die Ereignisschleife an.

Fehler ohne Text des Servers: 403 ``aus``, 404 ``sitzung_unbekannt``, 413 ``zu_gross``,
422 ``ungueltig`` (Vorschlag) bzw. ``{"fehler": [...]}`` (Rückweg — die Gründe sagen der
Gastseite, was an ihrem Baum nicht passt; sie stammen aus der Prüfung, nie aus Fremdtext).
"""

from __future__ import annotations

import asyncio
import json
from typing import Annotated, Any, Final

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.deps import get_session
from boerdi.api.ratelimit import struktur_rate_limit
from boerdi.api.schemas import SITZUNGSKENNUNG
from boerdi.api.turn_auth import pruefe_oeffentliche_kennung
from boerdi.db.verbindung import verbindung_freigeben
from boerdi.domain.ui_bloecke import DATEN_DECKEL_BYTES_JE_MODUL
from boerdi.i18n.locale import resolve_locale
from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.services.db_sessions import sitzung_vorhanden
from boerdi.ui_module import schalter
from boerdi.ui_module.namen import STRUKTURENTWURF

public_router = APIRouter(prefix="/api/ui/strukturentwurf", tags=["ui"])

#: Obergrenze je Teil der Anfrage (JSON, UTF-8-Bytes). TV-8 (Review 3, D): derselbe Deckel wie
#: der Block (``ui_bloecke.DATEN_DECKEL_BYTES_JE_MODUL``) — jeder Entwurf, den der Chat zeigt, geht
#: auch an die Redaktion (vorher 400 000: 250 volle Punkte passten nicht).
HOECHSTENS_BYTES: Final = DATEN_DECKEL_BYTES_JE_MODUL[STRUKTURENTWURF]


class VorschlagAnfrage(BaseModel):
    session_id: str = Field(pattern=f"^{SITZUNGSKENNUNG}$")
    #: Block-Daten oder Vormerkung des Strukturentwurfs.
    daten: dict[str, Any]


class VorschlagAntwort(BaseModel):
    #: Der Baum im Format v2 (``metadata``, ``collection``, ``unassigned``).
    tree: dict[str, Any]


class RedaktionAnfrage(BaseModel):
    session_id: str = Field(pattern=f"^{SITZUNGSKENNUNG}$")
    #: Die Block-Daten, auf die sich der Baum bezieht (aus dem Vorschlag).
    basis: dict[str, Any]
    #: Der Baum der Gastseite im Format v2.
    tree: dict[str, Any]
    #: Sprache der Oberfläche für die Hinweise (TV-8, Review 2, MINOR 7); fehlt: deutsch.
    locale: str | None = Field(default=None, max_length=64)


class RedaktionAntwort(BaseModel):
    #: Der Baum als Block-Daten des Strukturentwurfs (Baum v2).
    daten: dict[str, Any]
    hinweise: list[str]


def _groesse(*teile: Any) -> None:
    for teil in teile:
        if len(json.dumps(teil, ensure_ascii=False).encode()) > HOECHSTENS_BYTES:
            raise HTTPException(status_code=413, detail="zu_gross")


async def _bremsen(request: Request, session: AsyncSession, session_id: str) -> None:
    """Review TE, MAJOR 2: anders als der Themenbaum-Zweig zählen diese Aufrufe NICHT in die
    Zugfenster der Sitzung (``check_rate_limit``) — sie folgen jeder Bearbeitung (entprellt) und
    rechnen nur um (kein Modell, nichts gespeichert); sonst bekäme, wer viel im Entwurf arbeitet,
    für seine nächste Nachricht ein 429. Die Drossel je Adresse (``struktur_rate_limit``) bleibt."""
    pruefe_oeffentliche_kennung(request, session_id)
    if not await sitzung_vorhanden(session, session_id):
        raise HTTPException(status_code=404, detail="sitzung_unbekannt")
    await verbindung_freigeben(session)
    if not schalter.aktiv(STRUKTURENTWURF):
        raise HTTPException(status_code=403, detail="aus")


def _vorschlag(daten: dict[str, Any]) -> dict[str, Any] | None:
    _groesse(daten)
    return redaktion.vorschlag(daten)


def _aus_redaktion(anfrage: RedaktionAnfrage) -> redaktion.Ergebnis:
    _groesse(anfrage.basis, anfrage.tree)
    return redaktion.aus_redaktion(anfrage.tree, anfrage.basis, resolve_locale(anfrage.locale))


# B3 (Backend-Review 2): die Größe erst nach der Sitzung — den Rumpf hat FastAPI ohnehin schon
# gelesen (die rohe Obergrenze setzt ``body_limit`` davor); so misst niemand ohne Sitzung 1 MB nach.

@public_router.post("/vorschlag", response_model=VorschlagAntwort)
@struktur_rate_limit
async def strukturentwurf_vorschlag(
    anfrage: VorschlagAnfrage, request: Request, response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> VorschlagAntwort:
    """Ein Entwurf als Baum v2 für ``collectionTreeProposed``."""
    await _bremsen(request, session, anfrage.session_id)
    baum = await asyncio.to_thread(_vorschlag, anfrage.daten)
    if baum is None:
        raise HTTPException(status_code=422, detail="ungueltig")
    return VorschlagAntwort(tree=baum)


@public_router.post("/redaktion", response_model=RedaktionAntwort)
@struktur_rate_limit
async def strukturentwurf_redaktion(
    anfrage: RedaktionAnfrage, request: Request, response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RedaktionAntwort:
    """Der Baum aus ``collectionTreeConfirmed`` als Block-Daten — geprüft wie eine Eingabe der
    Person; geschrieben wird nichts."""
    await _bremsen(request, session, anfrage.session_id)
    ergebnis = await asyncio.to_thread(_aus_redaktion, anfrage)
    if ergebnis.daten is None:
        raise HTTPException(status_code=422, detail={"fehler": ergebnis.fehler[:10]})
    # die Shell setzt die Daten (Baum v2) in den offenen Block
    return RedaktionAntwort(daten=ergebnis.daten, hinweise=ergebnis.hinweise)
