"""TV-3 (Plan 2026-12-15): Blockdaten des Strukturentwurfs in Tests lesen.

Seit TV-3 sind die Daten eines Strukturentwurfs ein Baum v2 (``wlo.themenbaum@2``). Viele ältere
Tests prüfen Felder des alten Formats (``knoten``, ``titel``, ``inhalte`` …). :func:`alt` prüft
zuerst, dass die Daten ein gültiger Baum v2 in den Grenzen sind, und liefert dann die verlustfreie
Sicht im alten Format (``umwandlung.entwurf_aus_baum``) — so bleiben die Prüfungen voll erhalten
und gelten zusätzlich für das neue Format.
"""

from __future__ import annotations

from typing import Any

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2.umwandlung import entwurf_aus_baum


def alt(daten: Any) -> dict[str, Any]:
    """Ein Baum v2 (geprüft) in der Sicht des alten Formats; Merker einer Antwort bleiben."""
    assert b.ist_v2(daten), f"kein Baum v2: {sorted(daten) if isinstance(daten, dict) else daten}"
    assert baum_bau.fehler(daten) == [], baum_bau.fehler(daten)
    sicht = entwurf_aus_baum(daten)
    for merker in ("uebernommen", "bearbeitet"):
        if merker in daten:
            sicht[merker] = daten[merker]
    return sicht


def roh_v2(knoten: Any, titel: str = "Entwurf") -> dict[str, Any]:
    """Ein ungeprüfter Baum v2 aus Punkten in der Kurzform des alten Formats (``id``, ``titel``,
    ``kinder``) — für Tests, die auch kaputte Punkte (ohne Kennung oder Titel) brauchen. Ohne
    ``id`` bekommt ein Punkt keinen Schlüssel; Nicht-Listen bleiben stehen."""
    def punkt(k: Any) -> Any:
        if not isinstance(k, dict):
            return k
        aus: dict[str, Any] = {f: w for f, w in k.items() if f not in ("id", "titel", "kinder")}
        if "id" in k:
            aus["key"] = k["id"]
        if "titel" in k:
            aus["title"] = k["titel"]
        if "kinder" in k:
            aus["subcollections"] = ([punkt(c) for c in k["kinder"]]
                                     if isinstance(k["kinder"], list) else k["kinder"])
        return aus

    return {"metadata": {"title": titel},
            "collection": [punkt(k) for k in knoten] if isinstance(knoten, list) else knoten}
