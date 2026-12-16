"""Fundstellen je Punkt aus ``origin`` einer Antwort v2 (NV-2, NV-8) — aus ``anfrage_bau`` gelöst
(TV-8, Review 1, MINOR 9, reine Verschiebung). Rein, ohne I/O.
"""

from __future__ import annotations

from typing import Any

from boerdi.domain.werte import nummer, zeile
from boerdi.ui_module import strukturentwurf as se


def fundstelle(origin: Any) -> str | None:
    """Die Fundstelle eines Punkts aus ``origin`` (``type: document``): Abschnitt, Seite."""
    if not isinstance(origin, dict) or origin.get("type") != "document":
        return None
    abschnitt = zeile(origin.get("section"), se.TITEL_ZEICHEN)
    seite = nummer(origin.get("page"))
    if abschnitt and seite is not None:
        return f"{abschnitt} (S. {seite})"[:se.TITEL_ZEICHEN]
    return abschnitt or (f"S. {seite}" if seite is not None else None)


def fundstellen(antwort: dict[str, Any]) -> dict[str, str]:
    """Schlüssel → Fundstelle je Punkt der Antwort. Zeigen alle oberen Punkte (mindestens zwei)
    dieselbe Stelle, sagt sie nichts und entfällt dort (wie ``ohne_gleiche_fundstelle``)."""
    aus: dict[str, str] = {}
    collection = antwort.get("collection") if isinstance(antwort, dict) else None
    if not isinstance(collection, list):
        return aus

    def gehe(knoten: list[Any]) -> None:
        for k in knoten:
            if not isinstance(k, dict):
                continue
            if isinstance(k.get("key"), str) and (stelle := fundstelle(k.get("origin"))):
                aus[k["key"]] = stelle
            if isinstance(k.get("subcollections"), list):
                gehe(k["subcollections"])

    gehe(collection)
    oben = [aus.get(k.get("key")) for k in collection if isinstance(k, dict)]
    if len(oben) >= 2 and oben[0] and len(set(oben)) == 1:
        for k in collection:
            if isinstance(k, dict):
                aus.pop(k.get("key"), None)
    return aus
