"""Use Case ``topic``: erst das ganze Titel-Gerüst, dann Doppelungen weg, dann die
Beschreibungen in parallelen Paketen.

Nach ``app/pipeline/strategies/topic.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import Origin, OriginType
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, ExtraTopic
from boerdi.themenbaum_v2.verfahren.baum import Node, assign_missing_keys, walk
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.form import (
    EXTRA_TITLES,
    eliminate_generated_duplicates,
    extra_kind,
)
from boerdi.themenbaum_v2.verfahren.kontext import structure_inputs_block
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schritte.beschreiben import describe_nodes
from boerdi.themenbaum_v2.verfahren.schritte.planen import plan_structure


def _extra(art: ExtraTopic) -> Node:
    return Node(key=None, title=EXTRA_TITLES[art], origin=Origin(type=OriginType.topic))


def _hole_extra(roots: list[Node], art: ExtraTopic) -> Node | None:
    for i, k in enumerate(roots):
        if extra_kind(k.title) == art:
            gefunden = roots.pop(i)
            gefunden.title = EXTRA_TITLES[art]
            gefunden.status = None      # gewünscht, also nie ein „Vorschlag“
            return gefunden
    return None


def add_extra_topics(roots: list[Node], req: AnfrageV2) -> list[Node]:
    """„Allgemeines“ vorn, „Methodik und Didaktik“ hinten — geplante werden wiederverwendet."""
    rest = list(roots)
    vorn: list[Node] = []
    hinten: list[Node] = []
    if ExtraTopic.general in req.shape.extra_topics:
        vorn.append(_hole_extra(rest, ExtraTopic.general) or _extra(ExtraTopic.general))
    if ExtraTopic.methodology in req.shape.extra_topics:
        hinten.append(_hole_extra(rest, ExtraTopic.methodology) or _extra(ExtraTopic.methodology))
    return [*vorn, *rest, *hinten]


async def build(req: AnfrageV2, lauf: Lauf) -> StrategyResult:
    plan = await plan_structure(req, lauf, inputs_block=structure_inputs_block(req, lauf))
    roots = add_extra_topics(plan.roots, req)
    eliminate_generated_duplicates(roots)
    assign_missing_keys(roots)
    await describe_nodes([k for k, _, _ in walk(roots)], roots, lauf,
                         description_length=req.hints.description_length)
    return StrategyResult(roots=roots, title=req.topic or "Themenbaum",
                          description=plan.description, structure=plan.structure)
