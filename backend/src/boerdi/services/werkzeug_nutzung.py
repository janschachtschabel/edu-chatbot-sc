"""Werkzeug-Statistik (Plan 2026-12-11, W4) — welche Werkzeuge die Züge eines Zeitraums nutzten.

Quelle ist das Qualitätsprotokoll wie bei der Nutzung (``services/nutzung``), mit denselben
Filtern für Zeitraum, Herkunft und Maschine. Je Zug zählt ``tools_used`` (ab W4: im Agent-Weg
jeder Aufruf samt der virtuellen, ``domain/werkzeug_nutzung``); ältere Zeilen tragen nur
``tools_called`` — dort rechnet die Datenbank dieselbe Bereinigung (Zusatz in Klammern weg,
Pseudo-Namen weg). Ergebnisse und Dauer kommen aus ``tool_outcomes`` (nur echte Werkzeuge).

Alles in SQL: ein Jahr Betrieb sind Hunderttausende Zeilen (wie Review PR #18 zur Nutzung).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Float, case, cast, column, func, literal, select, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from boerdi.db.models import QualityLog
from boerdi.domain.werkzeug_nutzung import ANTWORT_WERKZEUG, NAMENS_MUSTER, PSEUDO_NAMEN
from boerdi.services.nutzung import MASCHINE
from boerdi.services.session_origin import scope_clause

_DATA = QualityLog.data
_LEER = cast(literal("[]"), JSONB)


def _liste(feld: str) -> ColumnElement[Any]:
    return case((func.jsonb_typeof(_DATA[feld]) == "array", _DATA[feld]))


def _name(wert: ColumnElement[str]) -> ColumnElement[str]:
    return func.btrim(func.regexp_replace(wert, NAMENS_MUSTER, ""))


async def werkzeugnutzung(
    session: AsyncSession, start: datetime, end: datetime, scope: str = "all",
    engine: str | None = None,
) -> dict[str, Any]:
    """Je Werkzeug Aufrufe, Züge, Ergebnisse und mittlere Dauer; häufigste zuerst."""
    herkunft = scope_clause(scope, QualityLog.session_id)
    auswahl = [QualityLog.created_at >= start, QualityLog.created_at <= end,
               *(() if herkunft is None else (herkunft,)),
               *(() if not engine else (MASCHINE == engine,))]

    zuege = (await session.execute(
        select(func.count()).select_from(QualityLog).where(*auswahl))).scalar_one()

    aufruf = (func.jsonb_array_elements_text(
        func.coalesce(_liste("tools_used"), _liste("tools_called"), _LEER))
        .table_valued("value").lateral("aufruf"))
    name = _name(aufruf.c.value).label("name")
    gueltig = [*auswahl, name.not_in(sorted(PSEUDO_NAMEN)), name != ""]
    zeilen = (await session.execute(
        select(name, func.count().label("aufrufe"),
               func.count(QualityLog.id.distinct()).label("zuege"))
        .select_from(QualityLog).join(aufruf, true()).where(*gueltig)
        .group_by(name).order_by(func.count().desc(), name))).all()
    mit_werkzeug = (await session.execute(
        select(func.count(QualityLog.id.distinct()))
        .select_from(QualityLog).join(aufruf, true())
        .where(*gueltig, name != ANTWORT_WERKZEUG))).scalar_one()

    ergebnis = (func.jsonb_array_elements(func.coalesce(_liste("tool_outcomes"), _LEER))
                .table_valued(column("value", JSONB)).lateral("ergebnis"))
    werkzeug = _name(ergebnis.c.value["tool"].astext).label("werkzeug")
    status = func.coalesce(ergebnis.c.value["status"].astext, "").label("status")
    dauer = case((func.jsonb_typeof(ergebnis.c.value["latency_ms"]) == "number",
                  cast(ergebnis.c.value["latency_ms"].astext, Float)))
    ergebnisse: dict[str, dict[str, int]] = {}
    dauer_summe: dict[str, tuple[float, int]] = {}
    for wz, st, n, summe, gemessen in (await session.execute(
            select(werkzeug, status, func.count(), func.sum(dauer), func.count(dauer))
            .select_from(QualityLog).join(ergebnis, true()).where(*auswahl)
            .group_by(werkzeug, status))).all():
        ergebnisse.setdefault(wz, {})[st] = n
        alt_summe, alt_n = dauer_summe.get(wz, (0.0, 0))
        dauer_summe[wz] = (alt_summe + float(summe or 0), alt_n + gemessen)

    def _mittel(wz: str) -> float | None:
        summe, n = dauer_summe.get(wz, (0.0, 0))
        return round(summe / n, 2) if n else None

    return {
        "zuege": zuege,
        "zuege_mit_werkzeug": mit_werkzeug,
        "werkzeuge": [{"name": n, "aufrufe": a, "zuege": z, "ergebnisse": ergebnisse.get(n, {}),
                       "dauer_ms_mittel": _mittel(n)} for n, a, z in zeilen],
    }
