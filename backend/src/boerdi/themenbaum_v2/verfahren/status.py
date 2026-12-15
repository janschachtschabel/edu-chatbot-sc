"""Status der Knoten (new, unchanged, changed, moved, suggested) gegenüber der Vorversion oder den
Ordnern.

Nach ``app/domain/diff.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import NodeStatus, OriginType
from boerdi.themenbaum_v2.verfahren.baum import Node, index, walk

ORDNER_TRENNER = "/"


def _eltern(roots: list[Node]) -> dict[str | None, str | None]:
    return {k.key: (e.key if e else None) for k, e, _ in walk(roots)}


def _inhalt_anders(neu: Node, alt: Node) -> bool:
    return (neu.title, neu.description, neu.keywords, neu.properties.root) != (
        alt.title, alt.description, alt.keywords, alt.properties.root)


def mark_status_against_previous(roots: list[Node], previous: list[Node] | None) -> None:
    alte = index(previous or [])
    alte_eltern = _eltern(previous or [])
    neue_eltern = _eltern(roots)
    for knoten, _, _ in walk(roots):
        if knoten.status == NodeStatus.suggested:
            continue
        alt = alte.get(knoten.key or "")
        if alt is None:
            knoten.status = NodeStatus.new
        elif alte_eltern.get(knoten.key) != neue_eltern.get(knoten.key):
            knoten.status = NodeStatus.moved
        elif _inhalt_anders(knoten, alt):
            knoten.status = NodeStatus.changed
        else:
            knoten.status = NodeStatus.unchanged


def _ordnerpfad(knoten: Node) -> list[str] | None:
    if knoten.origin is None or knoten.origin.type != OriginType.folder or not knoten.origin.path:
        return None
    return knoten.origin.path.split(ORDNER_TRENNER)


def mark_status_against_folders(roots: list[Node]) -> None:
    """Ein Knoten aus einem Ordner gilt als verschoben, wenn sein Quellordner nicht im
    Quellordner seines jetzigen Eltern lag; ein umbenannter Ordner gilt als geändert."""

    def besuche(knoten: list[Node], eltern_quelle: list[str] | None) -> None:
        for k in knoten:
            quelle = _ordnerpfad(k)
            if k.status != NodeStatus.suggested:
                if quelle is None:
                    k.status = NodeStatus.new
                elif quelle[:-1] != eltern_quelle:
                    k.status = NodeStatus.moved
                elif quelle[-1] != k.title:
                    k.status = NodeStatus.changed
                else:
                    k.status = NodeStatus.unchanged
            besuche(k.children, quelle)

    besuche(roots, [])
