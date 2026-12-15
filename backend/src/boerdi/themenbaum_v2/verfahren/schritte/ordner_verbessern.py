"""``options.improve``: das Sprachmodell schlägt Änderungen an hochgeladenen Ordnern vor; sie
werden wie eine Rückmeldung geprüft und angewendet (Quelle ``service``).

Nach ``app/pipeline/steps/improve_folders.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from boerdi.themenbaum_v2.schema import ChangeSource
from boerdi.themenbaum_v2.schema_anfrage import Change
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, walk
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.operationen import ApplyResult, apply_changes
from boerdi.themenbaum_v2.verfahren.text import one_line

STEP = "improve_folders"
_PROBE = 5


class FolderChange(BaseModel):
    op: Literal["rename", "move", "merge", "add"]
    key: str | None = None
    keys: list[str] | None = None
    parent: str | None = None
    to: str | None = None
    title: str | None = None


class ImproveResult(BaseModel):
    changes: list[FolderChange] = Field(default_factory=list)


def render_folders(roots: list[Node], titel: dict[str, str]) -> str:
    zeilen = []
    for k, _, tiefe in walk(roots):
        probe = ", ".join(titel.get(r.id, r.id) for r in k.contents[:_PROBE])
        zeilen.append(f"{'  ' * (tiefe - 1)}- {k.key}: {one_line(k.title)} | "
                      f"{len(k.contents)} Inhalte" + (f" | {probe}" if probe else ""))
    return "\n".join(zeilen)


def _als_change(c: FolderChange) -> Change | None:
    try:
        return Change.model_validate(c.model_dump())
    except ValidationError:
        return None


async def improve_folders(roots: list[Node], titel: dict[str, str], lauf: Lauf, *,
                          inputs_block: str = "") -> ApplyResult:
    prompt = prompts.render(STEP, context=lauf.context, inputs=inputs_block,
                            folders=render_folders(roots, titel))
    antwort = await lauf.complete_json(STEP, prompt, ImproveResult, max_tokens=3000)
    changes = [c for c in (_als_change(r) for r in antwort.changes) if c is not None]
    if len(changes) < len(antwort.changes):
        lauf.warn("CHANGE_REJECTED", f"{len(antwort.changes) - len(changes)} unvollständige "
                  "Vorschläge verworfen.", step=STEP)
    angewendet = apply_changes(roots, changes, set(), ChangeSource.service)
    for w in angewendet.rejected:
        lauf.warn(w.code, w.message, w.key, STEP)
    return angewendet
