"""Was eine Strategie an den Ablauf zurückgibt (nach ``app/pipeline/result.py`` des
Themenbaumgenerators, ``854ec1d``, Apache-2.0)."""

from __future__ import annotations

from dataclasses import dataclass, field

from boerdi.themenbaum_v2.schema import ChangeRecord, Question, StructureInfo, Unassigned
from boerdi.themenbaum_v2.verfahren.baum import Node


@dataclass
class StrategyResult:
    roots: list[Node]
    title: str
    description: str = ""
    structure: StructureInfo | None = None
    unassigned: list[Unassigned] = field(default_factory=list)
    changes: list[ChangeRecord] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    shape_checked: bool = True
