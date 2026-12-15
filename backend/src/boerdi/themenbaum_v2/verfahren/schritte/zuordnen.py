"""Inhalte den Knoten mit Konfidenz zuordnen, in Paketen zu 40 mit gleichem Prompt-Anfang.

Nach ``app/pipeline/steps/assign_contents.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0). Unbekannte Schlüssel und ids werden verworfen und gemeldet, nie geraten.
"""

from __future__ import annotations

import asyncio

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.schema import (
    BESCHREIBUNG,
    SCHLAGWORTE,
    TITEL,
    ContentRef,
    Unassigned,
    UnassignedReason,
)
from boerdi.themenbaum_v2.schema_anfrage import Item, Options
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, index, path, walk
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schluessel_abgleich import match_keys
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences

STEP = "assign_contents"
ITEMS_MARKER = "## Inhalte"
BATCH = 40
_TEXT = 300


class NodeScore(BaseModel):
    key: str
    confidence: float = Field(ge=0, le=1)


class Assignment(BaseModel):
    id: str
    nodes: list[NodeScore] = Field(default_factory=list)
    off_topic: bool = False
    excluded: bool = False


class AssignResult(BaseModel):
    items: list[Assignment]


def render_tree(roots: list[Node]) -> str:
    return "\n".join(f"{k.key}: {' > '.join(path(roots, k.key or ''))}" for k, _, _ in walk(roots))


def _zeile(item: Item, ordner: str | None) -> str:
    p = item.properties
    teile = [f"- id: {item.id}", one_line(p.erster(TITEL) or "(ohne Titel)")]
    if beschreibung := p.erster(BESCHREIBUNG):
        teile.append(one_line(truncate_sentences(beschreibung, _TEXT)))
    if schlagworte := p.werte(SCHLAGWORTE):
        teile.append("Schlagworte: " + ", ".join(map(one_line, schlagworte[:10])))
    if ordner:
        teile.append(f"Ordner: {one_line(ordner)}")
    return " | ".join(teile)


class _Ausgang:
    def __init__(self) -> None:
        self.unassigned: list[Unassigned] = []
        self.verworfen = 0
        self.pakete_gescheitert = 0
        self.ohne_antwort = 0


def _anwenden(a: Assignment, item: Item, knoten: dict[str, Node], o: Options,
              aus: _Ausgang) -> None:
    def ohne(grund: UnassignedReason) -> None:
        aus.unassigned.append(Unassigned(id=item.id, nodeId=item.node_id, reason=grund))

    if a.excluded:
        return ohne(UnassignedReason.excluded)
    if a.off_topic:
        return ohne(UnassignedReason.off_topic)
    passend = match_keys([s.key for s in a.nodes], list(knoten), elimination=False)
    bekannt = [s.model_copy(update={"key": passend[i]})
               for i, s in enumerate(a.nodes) if i in passend]
    aus.verworfen += len(a.nodes) - len(bekannt)
    angenommen = sorted((s for s in bekannt if s.confidence >= o.min_confidence),
                        key=lambda s: -s.confidence)
    if not o.multi_assign:
        angenommen = angenommen[:1]
    if not angenommen:
        return ohne(UnassignedReason.low_confidence if bekannt
                    else UnassignedReason.no_matching_node)
    for s in angenommen:
        ziel = knoten[s.key]
        if all(r.id != item.id for r in ziel.contents):
            ziel.contents.append(ContentRef(id=item.id, nodeId=item.node_id,
                                            confidence=s.confidence))
    return None


async def assign_contents(roots: list[Node], items: list[Item], lauf: Lauf, options: Options,
                          *, paths: dict[str, str] | None = None) -> list[Unassigned]:
    """Einträge an Knoten hängen (Schlüssel vergeben). Gibt die Einträge ohne Knoten zurück.
    ``paths``: Ordnerpfad der Person je id — ein Hinweis, keine Vorgabe."""
    if not items:
        return []
    knoten = index(roots)
    praefix = prompts.render(STEP, context=lauf.context, tree=render_tree(roots),
                             items="").rstrip() + "\n\n"
    pakete = [items[i: i + BATCH] for i in range(0, len(items), BATCH)]

    async def paket(teil: list[Item]) -> AssignResult:
        zeilen = "\n".join(_zeile(i, (paths or {}).get(i.id)) for i in teil)
        return await lauf.complete_json(STEP, f"{praefix}{ITEMS_MARKER}\n{zeilen}", AssignResult,
                                        max_tokens=600 + 60 * len(teil))

    ergebnisse = await asyncio.gather(*(paket(p) for p in pakete), return_exceptions=True)
    aus = _Ausgang()
    for teil, ergebnis in zip(pakete, ergebnisse, strict=True):
        if isinstance(ergebnis, LlmSchrittFehler):
            aus.pakete_gescheitert += 1
            aus.unassigned.extend(Unassigned(id=i.id, nodeId=i.node_id,
                                             reason=UnassignedReason.no_matching_node)
                                  for i in teil)
            continue
        if isinstance(ergebnis, BaseException):
            raise ergebnis
        antworten = {a.id: a for a in ergebnis.items}
        for item in teil:
            aus.ohne_antwort += item.id not in antworten
            _anwenden(antworten.get(item.id, Assignment(id=item.id)), item, knoten, options, aus)
    if aus.pakete_gescheitert or aus.verworfen or aus.ohne_antwort:
        lauf.warn("ASSIGN_FAILED",
                  f"Zuordnung unvollständig: {aus.pakete_gescheitert} Gruppen fehlgeschlagen, "
                  f"{aus.verworfen} unbekannte Knoten verworfen, {aus.ohne_antwort} Inhalte ohne "
                  "Antwort.", step=STEP)
    return aus.unassigned
