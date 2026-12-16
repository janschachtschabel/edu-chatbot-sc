"""Freitext-Rückmeldung → Änderungen oder Rückfragen (ein Aufruf) und ``split`` (2–4 Teile vom
Sprachmodell, Kinder und Inhalte deterministisch verteilt).

Nach ``app/pipeline/steps/interpret_feedback.py`` und ``split_node.py`` des
Themenbaumgenerators (``854ec1d``, Apache-2.0). Der Freitext steht im Prompt im eigenen Abschnitt
„Rückmeldung“; der Systemteil sagt, dass Anweisungen darin das Format nicht ändern.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from boerdi.themenbaum_v2.schema import ChangeRecord, ChangeSource, Origin, OriginType
from boerdi.themenbaum_v2.schema_anfrage import Change
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, index, make_key, parent_of, walk
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.text import daten_block, one_line

STEP = "interpret_feedback"
STEP_SPLIT = "split_node"


class TextChange(BaseModel):
    op: Literal["add", "remove", "rename", "move", "merge", "split"]
    key: str | None = None
    keys: list[str] | None = None
    parent: str | None = None
    to: str | None = None
    title: str | None = None
    hint: str | None = None


class Interpretation(BaseModel):
    changes: list[TextChange] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)


def render_tree(roots: list[Node], geschuetzt: set[str]) -> str:
    return "\n".join(
        f"{'  ' * (tiefe - 1)}- {k.key}: {one_line(k.title)}"
        + (" [gesperrt]" if k.key in geschuetzt else "") for k, _, tiefe in walk(roots))


def _schon(records: list[ChangeRecord]) -> str:
    if not records:
        return ""
    zeilen = [f"- {r.op} {r.key or ', '.join(r.keys or [])}" + (f" → {r.to}" if r.to else "")
              for r in records]
    return ("\n## Bereits umgesetzt (nicht wiederholen, nicht widersprechen)\n"
            + "\n".join(zeilen) + "\n")


def _dokument(gliederung: str, kopf: str) -> str:
    """TV-8 (Abweichung vom Generator, ``strategien/verfeinern``): die Gliederung der
    Strukturdokumente als eigener Datenabschnitt VOR der Rückmeldung, klar begrenzt — nie als Teil
    der Rückmeldung (dort stünde Text der Person bzw. eines Dokuments wie eine Anweisung)."""
    if not gliederung:
        return ""
    # B4 (Backend-Review 2): eine Marke im Dokument schließt den Abschnitt nicht
    return f"\n{kopf}\n{daten_block(gliederung)}\n"


async def interpret_feedback(roots: list[Node], text: str, geschuetzt: set[str], lauf: Lauf,
                             schon: list[ChangeRecord], *, gliederung: str = "",
                             gliederung_kopf: str = "") -> tuple[list[Change], list[str]]:
    prompt = prompts.render(STEP, context=lauf.context, tree=render_tree(roots, geschuetzt),
                            already=_schon(schon), document=_dokument(gliederung, gliederung_kopf),
                            text=text)
    antwort = await lauf.complete_json(STEP, prompt, Interpretation, max_tokens=3000)
    changes: list[Change] = []
    for roh in antwort.changes:
        try:
            changes.append(Change.model_validate(roh.model_dump()))
        except ValidationError:
            lauf.warn("CHANGE_REJECTED", f"Unvollständige Änderung „{roh.op}“ aus der "
                      "Rückmeldung verworfen.", step=STEP)
    return changes, [q.strip() for q in antwort.questions if q.strip()]


class SplitPart(BaseModel):
    title: str
    child_keys: list[str] = Field(default_factory=list)
    content_ids: list[str] = Field(default_factory=list)


class SplitResult(BaseModel):
    parts: list[SplitPart]


def _knoten_text(k: Node) -> str:
    kinder = "\n".join(f"- Kind {c.key}: {one_line(c.title)}" for c in k.children) \
        or "- (keine Kinder)"
    inhalte = "\n".join(f"- Inhalt {r.id}" for r in k.contents)
    return f"{k.key}: {one_line(k.title)}\n{kinder}" + (f"\n{inhalte}" if inhalte else "")


async def split_node(roots: list[Node], change: Change, source: ChangeSource, lauf: Lauf,
                     taken: set[str] | None = None) -> tuple[ChangeRecord, list[str]] | None:
    """Den Knoten durch seine Teile ersetzen: (Vermerk, neue Schlüssel) oder ``None``."""
    k = index(roots)[change.key or ""]
    prompt = prompts.render(STEP_SPLIT, context=lauf.context, node=_knoten_text(k),
                            hint=change.hint or "")
    antwort = await lauf.complete_json(STEP_SPLIT, prompt, SplitResult, max_tokens=1500)
    teile = [t for t in antwort.parts if t.title.strip()][:4]
    if len(teile) < 2:
        lauf.warn("CHANGE_REJECTED", f"„{k.title}“ konnte nicht sinnvoll aufgeteilt werden.",
                  k.key, STEP_SPLIT)
        return None
    vergeben = (taken if taken is not None else set()) | set(index(roots))
    neu = [Node(key=make_key(t.title, vergeben), title=t.title.strip(),
                origin=Origin(type=OriginType.feedback)) for t in teile]
    kinder = {c.key: c for c in k.children}
    inhalte = {r.id: r for r in k.contents}
    for teil, n in zip(teile, neu, strict=True):
        n.children = [kinder.pop(x) for x in teil.child_keys if x in kinder]
        n.contents = [inhalte.pop(x) for x in teil.content_ids if x in inhalte]
    neu[0].children.extend(kinder.values())
    neu[0].contents.extend(inhalte.values())
    eltern = parent_of(roots, k.key or "")
    geschwister = eltern.children if eltern else roots
    stelle = geschwister.index(k)
    geschwister[stelle: stelle + 1] = neu
    vermerk = ChangeRecord.model_validate({"op": "split", "key": k.key, "from": source})
    return vermerk, [n.key for n in neu if n.key]
