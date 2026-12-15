"""Strukturentwurf ändern per Text (Plan 2026-12-15, TE-6, RE-14) — Teil von ``ui_module/dienst``.

``ui_strukturentwurf`` mit ``vorlage: true`` und ``aendern: "<Wunsch der Person>"``: der Entwurf
geht über das Verfahren v2 (``services/strukturentwurf_v2.aendern``). Die Quittung an die KI nennt
die Änderungen und die Rückfragen des Verfahrens; die KI stellt sie der Person als Frage mit
Schnellantworten. Neue Entwürfe aus einem Thema über v2: :func:`thema_v2`.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Final

from boerdi.services import strukturentwurf_v2 as v2
from boerdi.ui_module.datenquelle import Ergebnis

if TYPE_CHECKING:
    from boerdi.ui_module.katalog import Manifest

#: Was der Lauf wenigstens noch braucht, sonst kein Aufruf (wie ``strukturentwurf_lauf``).
MINDEST_REST_S: Final = 15.0


def _rest(frist_ende: float) -> float:
    return frist_ende - asyncio.get_running_loop().time()


def _quittung(text: str, ergebnis: v2.Ergebnis) -> str:
    teile = [text]
    if ergebnis.aenderungen:
        teile.append("Änderungen des Verfahrens: " + "; ".join(ergebnis.aenderungen) + ".")
    if ergebnis.nicht_umgesetzt:
        # Review TE, MAJOR 2: sonst meldet die KI Erfolg, wo das Verfahren ablehnte oder deckelte
        teile.append("Nicht alles wurde umgesetzt (" + ", ".join(ergebnis.nicht_umgesetzt)
                     + ") — sag der Person, dass ein Teil ihres Wunsches nicht ging; der Entwurf "
                     "zeigt, was umgesetzt ist.")
    if ergebnis.hinweise:
        teile.append("Hinweise: " + " ".join(ergebnis.hinweise[:5]))
    if ergebnis.fragen:
        fragen = []
        for f in ergebnis.fragen:
            optionen = f" (Antworten: {' | '.join(f['optionen'])})" if f["optionen"] else ""
            fragen.append(f"{f['text']}{optionen}")
        teile.append("Rückfragen des Verfahrens — stelle sie der Person, mit den Antworten als "
                     "Schnellantworten; ihre Antwort geht wieder mit aendern ein: "
                     + " / ".join(fragen))
    return "\n".join(teile)


async def aendern(manifest: Manifest, wunsch: str, vorlage: dict[str, Any], *,
                  usage_acc: dict[str, Any] | None, frist_ende: float,
                  block: Callable[[Manifest, dict[str, Any], int], Ergebnis],
                  fehlschlag: Callable[..., Ergebnis], fehler: dict[str, str],
                  fehler_sonst: str, vorgaben: str = "") -> Ergebnis:
    """``vorgaben`` (TV-1): die Vorgaben des Ablaufs (``Umgebung.vorgaben``) gehen auch beim
    Ändern an das Verfahren."""
    modul = manifest["name"]
    rest = _rest(frist_ende)
    if rest < MINDEST_REST_S:
        return fehlschlag(modul, fehler["frist"].format(name=modul), "frist")
    t0 = time.monotonic()
    ergebnis = await v2.aendern(vorlage, wunsch, usage_acc=usage_acc,
                                frist_s=min(v2.FRIST_AENDERN_S, rest), vorgaben=vorgaben)
    latenz_ms = int((time.monotonic() - t0) * 1000)
    if ergebnis.daten is None:
        grund = ergebnis.grund or "fehler"
        return fehlschlag(modul, fehler.get(grund, fehler_sonst).format(name=modul), grund,
                          latenz_ms)
    aus = block(manifest, ergebnis.daten, latenz_ms)
    if aus.block is None:
        return aus
    return aus._replace(text=_quittung(aus.text, ergebnis))


async def thema_v2(args: dict[str, Any], vorgaben: str, *, usage_acc: dict[str, Any] | None,
                   frist_ende: float) -> v2.Ergebnis:
    """Ein neuer Entwurf nur aus dem Thema über das Verfahren v2."""
    rest = _rest(frist_ende)
    if rest < MINDEST_REST_S:
        return v2.Ergebnis(grund="frist")
    return await v2.erzeugen_thema(
        thema=" ".join(str(args["thema"]).split()), fach=args.get("fach"),
        bildungsstufe=args.get("bildungsstufe"), anzahl_oben=int(args.get("anzahl_oben", 10)),
        tiefe=int(args.get("tiefe", 2)), hinweise=str(args.get("hinweise") or ""),
        vorgaben=vorgaben, usage_acc=usage_acc, frist_s=rest)
