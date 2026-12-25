"""Ein Baum v2 als Rumpf für ``createCollectionTree`` von edu-sharing 12 (Plan 2026-12-15, RE-16).

``POST /collection/v1/collections/{repository}/{collection}/tree`` nimmt EINEN Wurzelknoten
``CollectionTreeNode {title, description, properties: {key: [str]}, children}`` und legt ihn samt
Unterknoten in einer Transaktion unter ``{collection}`` an. Die Wurzel ist der Baum selbst
(``metadata.title``), seine Punkte sind ihre Kinder; die Reihenfolge ist die der Liste
(``order=true`` beim Aufruf).

Nur die Abbildung, für das spätere Schreiben über den MCP — bis dahin ruft sie nur ihr Test.
Rein und ohne I/O.
"""

from __future__ import annotations

from typing import Any

from boerdi.themenbaum_v2 import schema as v2

#: Diese Properties stehen als eigene Felder im Rumpf und nicht noch einmal in ``properties``.
_EIGENE_FELDER = (v2.TITEL, v2.BESCHREIBUNG)


def _knoten(k: v2.NodeOut) -> dict[str, Any]:
    aus: dict[str, Any] = {"title": k.title}
    if beschreibung := k.properties.erster(v2.BESCHREIBUNG):
        aus["description"] = beschreibung
    props = {s: w for s, w in k.properties.root.items() if s not in _EIGENE_FELDER and w}
    if props:
        aus["properties"] = props
    aus["children"] = [_knoten(c) for c in k.subcollections if not c.node_id]
    return aus


def collection_tree_body(baum: v2.TopicTree) -> dict[str, Any]:
    """Der Rumpf: Wurzel = Baum, Kinder = Punkte.

    Punkte mit ``nodeId`` (bestehende Sammlungen) gehen samt ihrem Ast nicht mit: der Endpunkt
    legt nur neu an. Neue Punkte unter einer bestehenden Sammlung brauchen einen eigenen Aufruf
    mit ihr als ``{collection}`` — das entscheidet der spätere Schreibschritt."""
    wurzel: dict[str, Any] = {"title": baum.metadata.title or baum.collection[0].title}
    if baum.metadata.description:
        wurzel["description"] = baum.metadata.description
    wurzel["children"] = [_knoten(k) for k in baum.collection if not k.node_id]
    return wurzel
