"""Die acht Änderungen (add, remove, rename, edit, move, merge, split, describe) am Arbeitsbaum.

Nach ``app/domain/ops.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0). Jede Änderung wird
vor dem Anwenden gegen den Baum geprüft: unbekannte Schlüssel, gesperrte Knoten (samt Ast), Äste
mit gesperrtem Knoten und Zyklen werden als ``CHANGE_REJECTED`` gemeldet statt geraten.
``split`` braucht das Sprachmodell und wird nur gesammelt; ``describe`` nur geprüft und vermerkt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from boerdi.themenbaum_v2.schema import (
    BESCHREIBUNG,
    SCHLAGWORTE,
    TITEL,
    ChangeOp,
    ChangeRecord,
    ChangeSource,
    ContentRef,
    NodeStatus,
    Origin,
    OriginType,
    ServiceWarning,
)
from boerdi.themenbaum_v2.schema_anfrage import Change
from boerdi.themenbaum_v2.verfahren.baum import Node, index, make_key, parent_of, walk


@dataclass
class ApplyResult:
    applied: list[ChangeRecord] = field(default_factory=list)
    rejected: list[ServiceWarning] = field(default_factory=list)
    released_contents: list[ContentRef] = field(default_factory=list)
    pending_splits: list[Change] = field(default_factory=list)


class _Abgelehnt(Exception):
    pass


def protected_keys(roots: list[Node], locked: set[str]) -> set[str]:
    """Gesperrte Schlüssel samt allem darunter."""
    geschuetzt: set[str] = set()
    for knoten, eltern, _ in walk(roots):
        if knoten.key in locked or (eltern is not None and eltern.key in geschuetzt):
            geschuetzt.add(knoten.key or "")
    return geschuetzt


def _geschwister(roots: list[Node], key: str) -> list[Node]:
    eltern = parent_of(roots, key)
    return eltern.children if eltern else roots


def _abloesen(roots: list[Node], key: str) -> Node:
    geschwister = _geschwister(roots, key)
    knoten = next(n for n in geschwister if n.key == key)
    geschwister.remove(knoten)
    return knoten


class _Anwender:
    def __init__(self, roots: list[Node], locked: set[str], source: ChangeSource,
                 taken: set[str]) -> None:
        self.roots = roots
        self.locked = locked
        self.source = source
        self.taken = taken
        self.taken.update(index(roots))
        self.naechste: dict[str, int] = {}
        self.result = ApplyResult()

    def node(self, key: str | None, editable: bool = True) -> Node:
        gefunden = index(self.roots).get(key or "")
        if gefunden is None:
            raise _Abgelehnt(f"unbekannter Schlüssel {key}")
        if editable and key in protected_keys(self.roots, self.locked):
            raise _Abgelehnt(f"{key} ist gesperrt")
        return gefunden

    def whole_branch(self, key: str | None) -> Node:
        """Ersetzt oder gelöst samt Ast: darin darf nichts gesperrt sein."""
        knoten = self.node(key)
        if {n.key for n, _, _ in walk([knoten])} & protected_keys(self.roots, self.locked):
            raise _Abgelehnt(f"unter {key} liegt ein gesperrter Knoten")
        return knoten

    def record(self, change: Change, **ueber: object) -> None:
        daten = change.model_dump(exclude={"properties", "hint"}) | ueber
        self.result.applied.append(ChangeRecord.model_validate({**daten, "from": self.source}))

    def _eltern(self, ref: str) -> Node:
        if ref in index(self.roots):
            return self.node(ref)
        nadel = ref.strip().casefold()
        treffer = [n for n, _, _ in walk(self.roots) if n.title.strip().casefold() == nadel]
        if len(treffer) == 1 and treffer[0].key:
            return self.node(treffer[0].key)
        return self.node(ref)

    def add(self, change: Change) -> None:
        eltern = self._eltern(change.parent) if change.parent else None
        neu = Node(key=make_key(change.title or "", self.taken, self.naechste),
                   title=change.title or "", status=NodeStatus.new,
                   origin=Origin(type=OriginType.feedback))
        (eltern.children if eltern else self.roots).append(neu)
        self.record(change, key=neu.key, parent=eltern.key if eltern else None)

    def remove(self, change: Change) -> None:
        knoten = self.whole_branch(change.key)
        for k, _, _ in walk([knoten]):
            self.result.released_contents.extend(k.contents)
        _abloesen(self.roots, knoten.key or "")
        self.record(change)

    def rename(self, change: Change) -> None:
        knoten = self.node(change.key)
        if (change.title or "").strip() == knoten.title.strip():
            return               # nichts ändert sich, also nichts zu melden
        knoten.title, knoten.shorttitle = change.title or "", ""
        self.record(change)

    def edit(self, change: Change) -> None:
        knoten = self.node(change.key)
        props = change.properties
        assert props is not None   # Pflichtfeld (Change._pflichtfelder)
        if props.werte(BESCHREIBUNG):
            knoten.description = props.erster(BESCHREIBUNG) or ""
        if props.werte(SCHLAGWORTE):
            knoten.keywords = props.werte(SCHLAGWORTE)
        for key, werte in props.root.items():
            if key not in (BESCHREIBUNG, SCHLAGWORTE, TITEL):
                knoten.properties.root[key] = list(werte)
        self.record(change)

    def move(self, change: Change) -> None:
        knoten = self.node(change.key)
        ziel = self.node(change.to) if change.to else None   # None: Hauptebene
        if ziel is not None and ziel.key in {n.key for n, _, _ in walk([knoten])}:
            raise _Abgelehnt(f"{change.key} kann nicht unter sich selbst verschoben werden")
        wohin = ziel.children if ziel is not None else self.roots
        if any(k is knoten for k in wohin):
            return               # liegt schon dort
        _abloesen(self.roots, knoten.key or "")
        wohin.append(knoten)
        self.record(change)

    def merge(self, change: Change) -> None:
        schluessel = list(dict.fromkeys(change.keys or []))
        if len(schluessel) < 2:
            raise _Abgelehnt("mindestens zwei verschiedene Knoten nötig")
        knoten = [self.node(schluessel[0]), *(self.whole_branch(k) for k in schluessel[1:])]
        alle = {n.key for n in knoten}
        for k in knoten:
            if {n.key for n, _, _ in walk(k.children)} & alle:
                raise _Abgelehnt("zusammenzulegende Knoten liegen ineinander")
        erster, rest = knoten[0], knoten[1:]
        je_id = {r.id: r for r in erster.contents}
        for anderer in rest:
            erster.children.extend(anderer.children)
            for r in anderer.contents:
                da = je_id.get(r.id)
                if da is None or r.confidence > da.confidence:
                    je_id[r.id] = r
            _abloesen(self.roots, anderer.key or "")
        erster.contents = list(je_id.values())
        erster.title, erster.shorttitle = change.title or "", ""
        self.record(change, key=erster.key, keys=schluessel)

    def describe(self, change: Change) -> None:
        self.node(change.key)     # geschrieben wird später (Beschreiben, mit Baumkontext)
        self.record(change)

    def split(self, change: Change) -> None:
        self.whole_branch(change.key)
        self.result.pending_splits.append(change)

    def apply(self, change: Change) -> None:
        je_op: dict[ChangeOp, Callable[[Change], None]] = {
            ChangeOp.add: self.add, ChangeOp.remove: self.remove, ChangeOp.rename: self.rename,
            ChangeOp.edit: self.edit, ChangeOp.move: self.move, ChangeOp.merge: self.merge,
            ChangeOp.split: self.split, ChangeOp.describe: self.describe,
        }
        try:
            je_op[change.op](change)
        except _Abgelehnt as grund:
            self.result.rejected.append(ServiceWarning(
                code="CHANGE_REJECTED", message=f"Änderung {change.op} nicht umgesetzt: {grund}.",
                key=change.key, step="apply_changes"))


def apply_changes(roots: list[Node], changes: list[Change], locked: set[str],
                  source: ChangeSource, taken: set[str] | None = None) -> ApplyResult:
    """In Reihenfolge anwenden. ``taken``: Schlüssel, die neue Knoten nicht bekommen dürfen
    (etwa entfernter Knoten); wird um die hier vergebenen ergänzt."""
    anwender = _Anwender(roots, locked, source, taken if taken is not None else set())
    for change in changes:
        anwender.apply(change)
    return anwender.result
