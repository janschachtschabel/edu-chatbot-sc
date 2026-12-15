"""Fehlende Vorgaben einer Anfrage füllen: gesendet vor ``current_tree.generation`` (refine) vor
dem Einsatzkontext vor neutralen bzw. eingabegetriebenen Empfehlungen.

Nach ``app/pipeline/effective.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
Abweichung: zwei Breitendeckel (oben :data:`~.lauf.MAX_OBEN`, je Knoten
:data:`~.lauf.MAX_KINDER`) statt eines ``MAX_NODES_PER_LEVEL``.
"""

from __future__ import annotations

from pydantic import BaseModel

from boerdi.themenbaum_v2.schema_anfrage import (
    AnfrageV2,
    ChildRange,
    Frame,
    GenerationIn,
    ItemUse,
    MainRange,
    Shape,
    UseCase,
)
from boerdi.themenbaum_v2.verfahren import vorgaben
from boerdi.themenbaum_v2.verfahren.kontext import folders_shape_tree
from boerdi.themenbaum_v2.verfahren.lauf import (
    BESCHREIBUNG_WOERTER,
    MAX_KINDER,
    MAX_OBEN,
    MAX_TIEFE,
    ExplicitShape,
)
from boerdi.themenbaum_v2.verfahren.vokabeln import merge_labels
from boerdi.themenbaum_v2.verfahren.vorgaben import Preset

_NEUTRAL = Shape(depth=3, main_topics=MainRange(min=5, max=15), children=ChildRange(min=3, max=8))


def _main(lo: int, hi: int) -> MainRange:
    oben = max(1, min(hi, MAX_OBEN))
    return MainRange(min=max(1, min(lo, oben)), max=oben)


def _kinder(lo: int, hi: int) -> ChildRange:
    oben = max(2, min(hi, MAX_KINDER))
    return ChildRange(min=max(2, min(lo, oben)), max=oben)


def has_structure_inputs(req: AnfrageV2) -> bool:
    """Die Struktur stammt aus Dokumenten, Ordnern oder Inhalten."""
    if req.use_case in {UseCase.document, UseCase.contents, UseCase.folders}:
        return True
    if folders_shape_tree(req):
        return True
    return any(ItemUse.structure in req.effective_use(i) for i in req.items or [])


def explicit_shape(req: AnfrageV2) -> ExplicitShape:
    """Welche Maße die Anfrage (oder die geerbte Erzeugung) ausdrücklich setzt."""
    gesendet = req.shape.model_fields_set if "shape" in req.model_fields_set else set()
    gen = req.current_tree.generation if req.current_tree else None
    geerbt: set[str] = set()
    if gen and gen.shape is not None:
        geerbt = set(gen.shape.model_fields_set)
        if has_structure_inputs(req):
            if (gen.shape.main_topics.min, gen.shape.main_topics.max) == (2, MAX_OBEN):
                geerbt.discard("main_topics")
            if (gen.shape.children.min, gen.shape.children.max) == (2, MAX_KINDER):
                geerbt.discard("children")
    aktiv = gesendet | geerbt
    return ExplicitShape(depth="depth" in aktiv, main_topics="main_topics" in aktiv,
                         children="children" in aktiv)


def recommended_shape(req: AnfrageV2, preset: Preset | None = None) -> Shape:
    basis = _NEUTRAL
    if preset is not None and preset.shape is not None and not has_structure_inputs(req):
        basis = basis.model_copy(update={n: getattr(preset.shape, n)
                                         for n in preset.shape.model_fields_set})
    main_lo, main_hi = basis.main_topics.min, basis.main_topics.max
    kind_lo, kind_hi = basis.children.min, basis.children.max
    if has_structure_inputs(req):
        # Eingabegetrieben (etwa ein Lehrplan mit 20 Bereichen): volle Breite bis zum Deckel.
        main_lo, main_hi, kind_lo, kind_hi = 2, MAX_OBEN, 2, MAX_KINDER
    return Shape(depth=min(basis.depth, MAX_TIEFE), main_topics=_main(main_lo, main_hi),
                 children=_kinder(kind_lo, kind_hi), extra_topics=basis.extra_topics)


def _deckeln(shape: Shape) -> Shape:
    return shape.model_copy(update={
        "depth": min(shape.depth, MAX_TIEFE),
        "main_topics": _main(shape.main_topics.min, shape.main_topics.max),
        "children": _kinder(shape.children.min, shape.children.max)})


def _ergaenzt[R: MainRange](gesendet: R, basis: R) -> R:
    """Eine Spanne mit nur einer Grenze nimmt die andere aus der Basis, passend verschoben."""
    da = gesendet.model_fields_set
    if da >= {"min", "max"} or not da:
        return gesendet
    if da == {"min"}:
        return gesendet.model_copy(update={"max": max(basis.max, gesendet.min)})
    return gesendet.model_copy(update={"min": min(basis.min, gesendet.max)})


def _shape(req: AnfrageV2, merged: AnfrageV2, geerbt: Shape | None,
           preset: Preset | None) -> Shape:
    if "shape" not in req.model_fields_set:
        return _deckeln(geerbt) if geerbt is not None else recommended_shape(merged, preset)
    gesendet = req.shape.model_fields_set
    basis = _deckeln(geerbt) if geerbt is not None else recommended_shape(merged, preset)
    neu: dict = {}
    if "depth" not in gesendet:
        neu["depth"] = basis.depth
    if "extra_topics" not in gesendet:
        neu["extra_topics"] = basis.extra_topics
    for name in ("main_topics", "children"):
        neu[name] = (_ergaenzt(getattr(req.shape, name), getattr(basis, name))
                     if name in gesendet else getattr(basis, name))
    return req.shape.model_copy(update=neu)


def _erben[B: BaseModel](geerbt: B, gesendet: B, war_gesendet: bool) -> B:
    if not war_gesendet:
        return geerbt
    return geerbt.model_copy(update={n: getattr(gesendet, n) for n in gesendet.model_fields_set})


def _mit_preset(req: AnfrageV2, merged: AnfrageV2, p: Preset) -> AnfrageV2:
    """Aus dem Kontext füllen, was weder Anfrage noch Erzeugung setzt (ein gesendetes ``[]``
    zählt als gesetzt)."""
    frame_da = req.frame.model_fields_set if "frame" in req.model_fields_set else set()
    frame_neu: dict = {n: getattr(p.frame, n) for n in Frame.URI_FIELDS
                       if not getattr(merged.frame, n) and n not in frame_da}
    frame_neu["labels"] = merge_labels(p.frame.labels, merged.frame.labels)
    hints_da = req.hints.model_fields_set if "hints" in req.model_fields_set else set()
    hints_neu = {}
    if p.hints.context and merged.hints.context is None and "context" not in hints_da:
        hints_neu["context"] = p.hints.context
    return merged.model_copy(update={"frame": merged.frame.model_copy(update=frame_neu),
                                     "hints": merged.hints.model_copy(update=hints_neu)})


def _ohne_altes_preset(gen: GenerationIn, req: AnfrageV2) -> GenerationIn:
    """Ein refine mit anderem Kontext nimmt heraus, was der alte in die Erzeugung schrieb."""
    alt = vorgaben.preset(gen.preset)
    neu: dict = {}
    if alt is not None and gen.frame is not None:
        neu["frame"] = gen.frame.model_copy(update={
            n: [] for n in Frame.URI_FIELDS
            if getattr(alt.frame, n) and getattr(gen.frame, n) == getattr(alt.frame, n)})
    if alt is not None and gen.hints is not None and alt.hints.context == gen.hints.context:
        neu["hints"] = gen.hints.model_copy(update={"context": None})
    if gen.shape is not None:
        schlicht = req.model_copy(update={"use_case": UseCase.topic, "items": None,
                                          "folders": None})
        erfasst = _deckeln(gen.shape).model_dump()
        if any(erfasst == recommended_shape(r, alt).model_dump() for r in (req, schlicht)):
            neu["shape"] = None
    return gen.model_copy(update=neu)


def preset_order(req: AnfrageV2) -> str | None:
    """Das Ordnungsprinzip des Kontexts, wenn die Anfrage keines nennt (bleibt aus
    ``hints.order`` heraus: nur das der Person bindet bei Eingaben mit eigener Struktur)."""
    if req.hints.order:
        return None
    p = vorgaben.preset(req.preset)
    return p.hints.order if p is not None else None


def effective_request(req: AnfrageV2) -> AnfrageV2:
    gen = req.current_tree.generation if req.current_tree else None
    gesendet = req.model_fields_set
    neu: dict = {}
    if gen is not None and "preset" in gesendet and req.preset != gen.preset:
        gen = _ohne_altes_preset(gen, req)
    if gen is not None:
        if "topic" not in gesendet and gen.topic:
            neu["topic"] = gen.topic
        if "preset" not in gesendet and gen.preset:
            neu["preset"] = gen.preset
        if gen.hints is not None:
            neu["hints"] = _erben(gen.hints, req.hints, "hints" in gesendet)
        if gen.options is not None:
            optionen = _erben(gen.options, req.options, "options" in gesendet)
            # ``assign_only`` gilt für einen Aufruf, nicht für den Baum.
            selbst = "options" in gesendet and "assign_only" in req.options.model_fields_set
            neu["options"] = optionen.model_copy(
                update={"assign_only": selbst and req.options.assign_only})
        if gen.frame is not None:
            behalten = req.frame if req.frame.has_uris() else gen.frame
            neu["frame"] = behalten.model_copy(
                update={"labels": merge_labels(gen.frame.labels, req.frame.labels)})
    merged = req.model_copy(update=neu) if neu else req
    p = vorgaben.preset(merged.preset)
    if p is not None:
        merged = _mit_preset(req, merged, p)
    shape = _shape(req, merged, gen.shape if gen is not None else None, p)
    if shape != merged.shape:
        merged = merged.model_copy(update={"shape": shape})
    # Abweichung TE-5: ohne Angabe 40 statt 60 Wörter — der Chatbot deckelt Beschreibungen bei
    # 300 Zeichen (``ui_module.strukturentwurf.BESCHREIBUNG_ZEICHEN``).
    selbst = "hints" in gesendet and "description_length" in req.hints.model_fields_set
    geerbt = gen is not None and gen.hints is not None \
        and "description_length" in gen.hints.model_fields_set
    if not (selbst or geerbt):
        merged = merged.model_copy(update={"hints": merged.hints.model_copy(
            update={"description_length": BESCHREIBUNG_WOERTER})})
    return merged
