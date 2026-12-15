"""Der Arbeitsbaum aller Schritte und die stabilen Schlüssel ``k-<slug>``.

Nach ``app/domain/tree.py`` und ``app/domain/keys.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0). Abweichung: ein Schlüssel aus ``current_tree``, der nicht der Form des Chatbots
entspricht (``pruefung.SCHLUESSEL``), gilt als fehlend und wird neu vergeben.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field

from pydantic import ValidationError

from boerdi.themenbaum_v2.pruefung import SCHLUESSEL
from boerdi.themenbaum_v2.schema import (
    BESCHREIBUNG,
    KURZTITEL,
    SCHLAGWORTE,
    ContentRef,
    NodeStatus,
    Origin,
    Properties,
)
from boerdi.themenbaum_v2.schema_anfrage import TreeNodeIn


@dataclass
class Node:
    key: str | None
    title: str
    shorttitle: str = ""
    description: str = ""
    keywords: list[str] = field(default_factory=list)
    properties: Properties = field(default_factory=Properties)
    status: NodeStatus | None = None
    origin: Origin | None = None
    confidence: float | None = None
    contents: list[ContentRef] = field(default_factory=list)
    children: list[Node] = field(default_factory=list)
    node_id: str | None = None       # Kennung der Sammlung im Repository, unverändert


def walk(roots: list[Node]) -> Iterator[tuple[Node, Node | None, int]]:
    """Tiefe zuerst, Vorordnung: (Knoten, Eltern, Tiefe) mit Tiefe 1 oben."""
    stapel: list[tuple[Node, Node | None, int]] = [(n, None, 1) for n in reversed(roots)]
    while stapel:
        knoten, eltern, tiefe = stapel.pop()
        yield knoten, eltern, tiefe
        stapel.extend((k, knoten, tiefe + 1) for k in reversed(knoten.children))


def index(roots: list[Node]) -> dict[str, Node]:
    return {n.key: n for n, _, _ in walk(roots) if n.key}


def parent_of(roots: list[Node], key: str) -> Node | None:
    for knoten, eltern, _ in walk(roots):
        if knoten.key == key:
            return eltern
    return None


def path(roots: list[Node], key: str) -> list[str]:
    def suche(knoten: list[Node], spur: list[str]) -> list[str] | None:
        for k in knoten:
            hier = [*spur, k.title]
            if k.key == key:
                return hier
            if gefunden := suche(k.children, hier):
                return gefunden
        return None

    return suche(roots, []) or []


def _origin(daten: dict | None) -> Origin | None:
    if not daten:
        return None
    try:
        return Origin.model_validate(daten)
    except ValidationError:
        return None


def from_tree_in(knoten: list[TreeNodeIn]) -> list[Node]:
    """Eine frühere Antwort als Arbeitsknoten; fehlende Schlüssel bleiben ``None``."""
    aus: list[Node] = []
    for k in knoten:
        props = Properties.model_validate(k.properties.root)
        aus.append(Node(
            key=k.key if k.key and SCHLUESSEL.fullmatch(k.key) else None,
            title=k.title,
            shorttitle=k.shorttitle or props.erster(KURZTITEL) or k.title,
            description=props.erster(BESCHREIBUNG) or "",
            keywords=props.werte(SCHLAGWORTE),
            properties=props,
            origin=_origin(k.origin),
            contents=[ContentRef(id=c.id, nodeId=c.node_id,
                                 confidence=1.0 if c.confidence is None else c.confidence)
                      for c in k.contents],
            children=from_tree_in(k.subcollections),
            node_id=k.node_id,
        ))
    return aus


def drop_untitled(roots: list[Node]) -> list[Node]:
    """Knoten ohne Titel fallen weg, ihre Kinder rücken auf. Gibt die entfernten zurück."""
    entfernt: list[Node] = []

    def saeubern(knoten: list[Node]) -> list[Node]:
        aus: list[Node] = []
        for k in knoten:
            k.children = saeubern(k.children)
            if k.title.strip():
                aus.append(k)
            else:
                entfernt.append(k)
                aus.extend(k.children)
        return aus

    roots[:] = saeubern(roots)
    return entfernt


def collapse_single_children(roots: list[Node]) -> int:
    """Nie genau ein Kind: das einzige Kind geht im Eltern auf (Inhalte und Kinder wandern mit)."""
    aufgeloest = 0
    for knoten, _, _ in walk(roots):
        while len(knoten.children) == 1:
            einzig = knoten.children[0]
            bekannt = {r.id for r in knoten.contents}
            knoten.contents.extend(r for r in einzig.contents if r.id not in bekannt)
            knoten.children = einzig.children
            aufgeloest += 1
    return aufgeloest


# --- Schlüssel --------------------------------------------------------------------------------

_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_NICHT_ALNUM = re.compile(r"[^a-z0-9]+")
_MAX_SLUG = 40


def slugify(titel: str) -> str:
    text = unicodedata.normalize("NFKC", titel).lower().translate(_UMLAUTE)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = _NICHT_ALNUM.sub("-", text).strip("-")[:_MAX_SLUG].strip("-")
    return slug or "knoten"


def make_key(titel: str, vergeben: set[str], naechste: dict[str, int] | None = None) -> str:
    """``k-<slug>``, bei Gleichstand ``-2``, ``-3`` …; ``naechste`` hält die Suche linear."""
    basis = f"k-{slugify(titel)}"
    versucht = naechste.get(basis) if naechste is not None else None
    key = basis if versucht is None else f"{basis}-{versucht}"
    n = 2 if versucht is None else versucht + 1
    while key in vergeben:
        key, n = f"{basis}-{n}", n + 1
    if naechste is not None:
        naechste[basis] = n
    vergeben.add(key)
    return key


def assign_missing_keys(roots: list[Node], reserved: set[str] | None = None) -> None:
    """Jeder Knoten ohne (oder mit doppeltem) Schlüssel bekommt einen neuen; vorhandene bleiben.
    ``reserved`` wird nie vergeben und um die neuen Schlüssel ergänzt."""
    vergeben: set[str] = set()
    offen: list[Node] = []
    for knoten, _, _ in walk(roots):
        if knoten.key and knoten.key not in vergeben:
            vergeben.add(knoten.key)
        else:
            offen.append(knoten)
    gesperrt = vergeben | (reserved or set())
    naechste: dict[str, int] = {}
    for knoten in offen:
        knoten.key = make_key(knoten.title, gesperrt, naechste)
        if reserved is not None:
            reserved.add(knoten.key)
