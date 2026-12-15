"""Ein Lauf v2: Eingabe prüfen → Strategie → gemeinsame Nacharbeit → Antwort.

Nach ``app/pipeline/orchestrator.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0). Die
Strategien bauen den Baum ihres Use Case; was für jeden Baum gilt (Doppelungen, Kurztitel,
Schlüssel, Status, Formprüfung, Deckel), geschieht hier einmal und gleich.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any, Final

from pydantic import ValidationError

from boerdi.themenbaum_v2.schema import ChangeOp, Unassigned, UnassignedReason
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, ItemUse, Mode, UseCase
from boerdi.themenbaum_v2.verfahren import eingabe, wirksam
from boerdi.themenbaum_v2.verfahren.abschluss import FinalizeInput, deckeln, finalize
from boerdi.themenbaum_v2.verfahren.baum import (
    Node,
    assign_missing_keys,
    drop_untitled,
    from_tree_in,
    index,
    walk,
)
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.fehler import AnfrageFehler, LlmSchrittFehler, VerfahrenFehler
from boerdi.themenbaum_v2.verfahren.form import (
    EXTRA_TITLES,
    ShapePlan,
    check_descriptions,
    check_shape,
    dedup_titles,
    extra_kind,
    normalize_shorttitles,
)
from boerdi.themenbaum_v2.verfahren.kontext import folder_paths
from boerdi.themenbaum_v2.verfahren.kontextblock import build_context_block
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.llm import LlmJson, llm_json_dienst
from boerdi.themenbaum_v2.verfahren.operationen import protected_keys
from boerdi.themenbaum_v2.verfahren.qualitaet import (
    check_quality,
    clean_keywords,
    is_history_context,
)
from boerdi.themenbaum_v2.verfahren.schritte.metadaten import infer_metadata
from boerdi.themenbaum_v2.verfahren.schritte.zuordnen import assign_contents
from boerdi.themenbaum_v2.verfahren.status import (
    mark_status_against_folders,
    mark_status_against_previous,
)
from boerdi.themenbaum_v2.verfahren.strategien import (
    dokument,
    inhalte,
    ordner,
    thema,
    verfeinern,
)
from boerdi.themenbaum_v2.verfahren.vokabeln import label

Strategie = Callable[[AnfrageV2, Lauf], Awaitable[StrategyResult]]

STRATEGIEN: Final[dict[UseCase, Strategie]] = {
    UseCase.topic: thema.build, UseCase.folders: ordner.build,
    UseCase.document: dokument.build, UseCase.contents: inhalte.build,
}
#: Vorgabe-Frist eines Laufs (Generator ``REQUEST_TIMEOUT_SECONDS`` 280).
FRIST_S: Final = 240.0


def _ohne_titel(lauf: Lauf, result: StrategyResult) -> None:
    entfernt = drop_untitled(result.roots)
    if not entfernt:
        return
    lauf.warn("UNTITLED_NODE", f"{len(entfernt)} Knoten ohne Titel verworfen; ihre Unterknoten "
              "rücken auf.")
    platziert = {r.id for k, _, _ in walk(result.roots) for r in k.contents}
    gemeldet = {u.id for u in result.unassigned}
    for r in (r for k in entfernt for r in k.contents):
        if r.id not in platziert and r.id not in gemeldet:
            gemeldet.add(r.id)
            result.unassigned.append(Unassigned(id=r.id, nodeId=r.node_id,
                                                reason=UnassignedReason.no_matching_node))


async def _zuordnen(req: AnfrageV2, lauf: Lauf, result: StrategyResult) -> None:
    """Inhalte einsortieren, die die Strategie nicht selbst platziert hat."""
    if not req.options.assign_contents:
        return
    assign_missing_keys(result.roots)
    platziert = {r.id for k, _, _ in walk(result.roots) for r in k.contents}
    gemeldet = {u.id for u in result.unassigned}
    inhalte_ = [i for i in req.items or [] if ItemUse.content in req.effective_use(i)]
    schon = [i.id for i in inhalte_ if i.id in platziert]
    if req.mode == Mode.refine and schon:
        gezeigt = ", ".join(schon[:20]) + (" …" if len(schon) > 20 else "")
        lauf.warn("ITEM_ALREADY_PLACED", f"{len(schon)} Material(ien) sind mit dieser id schon "
                  f"im Baum einsortiert und bleiben dort: {gezeigt}. Ist es ein anderes Material, "
                  "bitte eine eigene id vergeben.", step="assign_contents")
    offen = [i for i in inhalte_ if i.id not in platziert and i.id not in gemeldet]
    if offen:
        result.unassigned.extend(await assign_contents(result.roots, offen, lauf, req.options,
                                                       paths=folder_paths(req)))


def _schlagwort_schutz(req: AnfrageV2, result: StrategyResult,
                       vorher: list[Node] | None) -> set[str]:
    geschuetzt = protected_keys(result.roots, set(req.feedback.locked)) if req.feedback else set()
    if vorher is None:
        return geschuetzt
    alt = index(vorher)
    for k, _, _ in walk(result.roots):
        a = alt.get(k.key or "")
        if a is not None and a.keywords == k.keywords and k.key:
            geschuetzt.add(k.key)
    geschuetzt.update(r.key for r in result.changes if r.op == ChangeOp.edit and r.key)
    return geschuetzt


def _ohne_beschreibungspruefung(req: AnfrageV2, roots: list[Node],
                                vorher: list[Node] | None) -> set[str]:
    if vorher is None:
        return set()
    aus = protected_keys(roots, set(req.feedback.locked)) if req.feedback else set()
    alt = index(vorher)
    for k, _, _ in walk(roots):
        a = alt.get(k.key or "")
        if a is not None and a.description == k.description and k.key:
            aus.add(k.key)
    return aus


def _nacharbeit(req: AnfrageV2, lauf: Lauf, result: StrategyResult) -> None:
    for w in dedup_titles(result.roots, merge=req.mode != Mode.refine):
        lauf.warn(w.code, w.message, w.key, w.step)
    normalize_shorttitles(result.roots)
    vorher = from_tree_in(req.current_tree.collection) if req.current_tree else None
    if vorher is not None:
        assign_missing_keys(vorher)
    assign_missing_keys(result.roots)
    if not req.options.assign_only:
        clean_keywords(result.roots, protected=_schlagwort_schutz(req, result, vorher))
    if req.mode == Mode.refine:
        mark_status_against_previous(result.roots, vorher)
    elif req.use_case == UseCase.folders:
        mark_status_against_folders(result.roots)
    else:
        mark_status_against_previous(result.roots, None)
    if req.options.assign_only:
        return
    if result.shape_checked:
        extra_gewuenscht = set(req.shape.extra_topics)
        extra = sum(1 for r in result.roots if extra_kind(r.title) in extra_gewuenscht)
        mindestens = lauf.explicit_shape.main_topics or not wirksam.has_structure_inputs(req)
        for w in check_shape(result.roots, ShapePlan.from_shape(req.shape), extra=extra,
                             check_main_min=mindestens):
            lauf.warn(w.code, w.message, w.key, w.step)
    erlaubt = {EXTRA_TITLES[a].casefold() for a in req.shape.extra_topics}
    geschichte = is_history_context(
        req.topic, (label(u, req.frame.labels) or "" for u in req.frame.discipline_uri),
        order=req.hints.order)
    for w in check_quality(result.roots, topic=req.topic, allowed_extra=erlaubt,
                           is_history=geschichte):
        lauf.warn(w.code, w.message, w.key, w.step)
    for w in check_descriptions(result.roots, req.hints.description_length,
                                skip_keys=_ohne_beschreibungspruefung(req, result.roots, vorher)):
        lauf.warn(w.code, w.message, w.key, w.step)


def als_anfrage(anfrage: dict[str, Any] | AnfrageV2) -> AnfrageV2:
    if isinstance(anfrage, AnfrageV2):
        return anfrage
    try:
        return AnfrageV2.model_validate(anfrage)
    except ValidationError as exc:
        orte = sorted({".".join(str(t) for t in f["loc"][:4]) for f in exc.errors()})[:5]
        raise AnfrageFehler("INVALID_INPUT", f"Die Anfrage entspricht nicht dem Format v2 "
                            f"(bei {', '.join(orte)}).") from exc


async def erzeuge(anfrage: dict[str, Any] | AnfrageV2, *, llm: LlmJson | None = None,
                  frist_s: float = FRIST_S, modell: str | None = None,
                  vorgaben: str = "") -> dict[str, Any]:
    """Ein Lauf wie ``POST /v2/topic-tree`` des Generators; gibt die Antwort v2 als dict.

    ``vorgaben`` (TV-1): Text der Redaktion aus dem Ablauf — als eigener Systemteil jedes Aufrufs
    (``Lauf.system``), nie in der Anfrage.

    Wirft :class:`AnfrageFehler` (Anfrage passt nicht) oder :class:`VerfahrenFehler` (kein Baum,
    etwa weil das Sprachmodell für das Gerüst ausfiel)."""
    beginn = time.perf_counter()
    req = als_anfrage(anfrage)
    lauf = Lauf(llm=llm or llm_json_dienst(), deadline=time.monotonic() + frist_s,
                vorgaben=vorgaben)
    if req.mode != Mode.refine and req.current_tree is not None:
        lauf.warn("INPUT_IGNORED", "current_tree wird nur bei mode 'refine' genutzt und wurde "
                  "ignoriert.", step="input")
        req = req.model_copy(update={"current_tree": None})
    eingabe.check_request(req)
    lauf.explicit_shape = wirksam.explicit_shape(req)
    lauf.shape_sent = "shape" in req.model_fields_set
    wirksame = wirksam.effective_request(req)
    eingabe.warn_unused_inputs(req, lauf, wirksame.options)
    req = wirksame
    strategie = verfeinern.build if req.mode == Mode.refine else STRATEGIEN[req.use_case]
    lauf.preset_order = wirksam.preset_order(req)
    lauf.context, unbekannt = build_context_block(req, explicit=lauf.explicit_shape,
                                                  preset_order=lauf.preset_order)
    for uri in unbekannt:
        lauf.warn("VOCAB_UNKNOWN", f"Unbekannter Vokabularwert: {uri}", step="context")
    try:
        result = await strategie(req, lauf)
        _ohne_titel(lauf, result)
        await _zuordnen(req, lauf, result)
        if req.options.auto_metadata and not req.options.assign_only:
            await infer_metadata(result.roots, req, lauf)
    except LlmSchrittFehler as err:
        raise VerfahrenFehler("LLM_UNAVAILABLE", "Das Sprachmodell hat keine verwertbare "
                              "Antwort geliefert.", err.schritt, err.grund) from err
    if lauf.expired() and not any(w.code == "DEADLINE_EXCEEDED" for w in lauf.warnings):
        lauf.warn("DEADLINE_EXCEEDED", "Die Frist ist abgelaufen; der Baum ist unvollständig.")
    _nacharbeit(req, lauf, result)
    deckeln(result.roots, result.unassigned, lauf)
    daten = FinalizeInput(roots=result.roots, title=result.title, description=result.description,
                          structure=result.structure, unassigned=result.unassigned,
                          changes=result.changes, questions=result.questions,
                          warnings=lauf.warnings)
    dauer = int((time.perf_counter() - beginn) * 1000)
    return finalize(req, daten, lauf, model=modell, duration_ms=dauer).dump()
