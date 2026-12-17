"""Vom Arbeitsbaum zur Antwort v2: Deckel des Chatbots, Properties aus dem Rahmen, Versionskette,
Aufzeichnung der Erzeugung.

Nach ``app/pipeline/finalize.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0). Neu:
:func:`deckeln` (Tiefe 4, oben 30, je Knoten 15, gesamt 250 — Chatbot-Deckel) und am Ende die
Prüfung :func:`boerdi.themenbaum_v2.pruefung.pruefe`, dieselbe wie für Rückwege der Redaktion.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime

from boerdi.themenbaum_v2 import pruefung
from boerdi.themenbaum_v2.schema import (
    BESCHREIBUNG,
    FACH,
    KURZTITEL,
    ROLLE,
    SCHLAGWORTE,
    STUFE,
    TITEL,
    AntwortV2,
    ChangeRecord,
    Metadata,
    NodeOut,
    NodeStatus,
    Properties,
    Question,
    ServiceWarning,
    StructureInfo,
    Unassigned,
    UnassignedReason,
)
from boerdi.themenbaum_v2.schema_anfrage import (
    AnfrageV2,
    FeedbackEntry,
    Frame,
    Generation,
    InputCounts,
    ItemCounts,
    ItemUse,
    Usage,
)
from boerdi.themenbaum_v2.verfahren.baum import Node, walk
from boerdi.themenbaum_v2.verfahren.fehler import VerfahrenFehler
from boerdi.themenbaum_v2.verfahren.lauf import GENERATOR_VERSION, MAX_KNOTEN, MAX_TIEFE, Lauf
from boerdi.themenbaum_v2.verfahren.text import truncate_sentences
from boerdi.themenbaum_v2.verfahren.vokabeln import caller_label, label, resolve_labels
from boerdi.ui_module import strukturentwurf as se

_VERSION = re.compile(r"^v(\d+)$")
_LEHRKRAFT = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"
_ZIELGRUPPE = {_LEHRKRAFT: "Lehrkräfte",
               "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/learner": "Lernende"}


@dataclass
class FinalizeInput:
    roots: list[Node]
    title: str
    description: str = ""
    structure: StructureInfo | None = None
    unassigned: list[Unassigned] = field(default_factory=list)
    changes: list[ChangeRecord] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    warnings: list[ServiceWarning] = field(default_factory=list)


# --- Deckel des Chatbots ----------------------------------------------------------------------

def deckeln(roots: list[Node], unassigned: list[Unassigned], lauf: Lauf) -> None:
    """Nie über die Deckel des Chatbots: zu tiefe Knoten gehen in ihrem Vorfahren auf Ebene 4
    auf (Inhalte wandern mit), zu breite und überzählige fallen weg (ihre Inhalte werden
    ``unassigned``, sofern sie nicht anderswo hängen)."""
    weg: list[Node] = []
    for k, _, tiefe in list(walk(roots)):
        if tiefe == MAX_TIEFE and k.children:
            bekannt = {r.id for r in k.contents}
            for unter, _, _ in walk(k.children):
                k.contents.extend(r for r in unter.contents if r.id not in bekannt)
                bekannt.update(r.id for r in unter.contents)
            k.children = []
            lauf.warn("LIMIT_DEPTH", f"„{k.title[:40]}“: Unterknoten unter Ebene {MAX_TIEFE} "
                      "aufgelöst; ihre Inhalte hängen hier.", k.key, "limits")
    if len(roots) > se.HOECHSTENS_OBEN:
        weg.extend(roots[se.HOECHSTENS_OBEN:])
        del roots[se.HOECHSTENS_OBEN:]
    for k, _, _ in walk(roots):
        if len(k.children) > se.HOECHSTENS_KINDER:
            weg.extend(k.children[se.HOECHSTENS_KINDER:])
            del k.children[se.HOECHSTENS_KINDER:]
    # Gesamtzahl: in Breitenordnung zählen, das Tiefste und Letzte fällt zuerst.
    zahl, schlange = 0, deque((r, roots) for r in list(roots))
    while schlange:
        k, geschwister = schlange.popleft()
        zahl += 1
        if zahl > MAX_KNOTEN:
            geschwister.remove(k)
            weg.append(k)
            continue
        schlange.extend((c, k.children) for c in list(k.children))
    if not weg:
        return
    lauf.warn("LIMIT_NODES", f"{sum(1 for _ in walk(weg))} Knoten über den Grenzen (oben "
              f"{se.HOECHSTENS_OBEN}, je Knoten {se.HOECHSTENS_KINDER}, gesamt {MAX_KNOTEN}) "
              "weggelassen.", step="limits")
    platziert = {r.id for k, _, _ in walk(roots) for r in k.contents}
    gemeldet = {u.id for u in unassigned}
    for k, _, _ in walk(weg):
        for r in k.contents:
            if r.id not in platziert and r.id not in gemeldet:
                gemeldet.add(r.id)
                unassigned.append(Unassigned(id=r.id, nodeId=r.node_id,
                                             reason=UnassignedReason.no_matching_node))


# --- Antwort ----------------------------------------------------------------------------------

def next_version(jetzt: str | None) -> tuple[str, str | None]:
    """(neue Version, based_on). Unbekannte Versionen zählen als v1."""
    if jetzt is None:
        return "v1", None
    treffer = _VERSION.match(jetzt)
    return f"v{int(treffer.group(1)) + 1 if treffer else 2}", jetzt


def node_properties(k: Node, frame: Frame) -> Properties:
    """Rahmenwerte gelten für jeden Knoten ohne eigenen (engeren) Wert."""
    props = Properties.model_validate(dict(k.properties.root))
    props.root[TITEL] = [k.title]
    props.root[KURZTITEL] = [k.shorttitle or k.title]
    if k.description:
        props.root[BESCHREIBUNG] = [truncate_sentences(k.description, se.BESCHREIBUNG_ZEICHEN)]
    if k.keywords:
        props.root[SCHLAGWORTE] = list(k.keywords)
    else:
        props.root.pop(SCHLAGWORTE, None)
    for prop, werte in ((FACH, frame.discipline_uri), (STUFE, frame.educational_context_uri),
                        (ROLLE, frame.intended_end_user_role_uri)):
        if werte and not props.werte(prop):
            props.root[prop] = list(werte)
    return props


def to_node_out(k: Node, frame: Frame, *, keep_properties: bool = False) -> NodeOut:
    """``keep_properties`` (assign_only): die Properties der Person kommen genau so zurück."""
    props = (Properties.model_validate(dict(k.properties.root)) if keep_properties
             else node_properties(k, frame))
    return NodeOut(key=k.key or "", nodeId=k.node_id, title=k.title,
                   shorttitle=k.shorttitle or k.title, status=k.status or NodeStatus.new,
                   origin=k.origin, confidence=k.confidence, properties=props,
                   contents=k.contents,
                   subcollections=[to_node_out(c, frame, keep_properties=keep_properties)
                                   for c in k.children])


def _zaehlung(req: AnfrageV2) -> InputCounts:
    rollen = [req.effective_use(i) for i in req.items or []]
    return InputCounts(folders=len(req.folders or []), items=ItemCounts(
        structure=sum(ItemUse.structure in r for r in rollen),
        content=sum(ItemUse.content in r for r in rollen)))


def _verlauf(req: AnfrageV2, version: str) -> list[FeedbackEntry]:
    gen = req.current_tree.generation if req.current_tree else None
    verlauf = list(gen.feedback) if gen else []
    if req.feedback and (req.feedback.text or req.feedback.changes) and not req.options.assign_only:
        text = req.feedback.text or f"{len(req.feedback.changes)} strukturierte Änderungen"
        verlauf.append(FeedbackEntry(version=version, text=text))
    return verlauf


def _zielgruppe(f: Frame) -> str:
    namen = (caller_label(r, f.labels) or _ZIELGRUPPE.get(r) or label(r)
             or r.rstrip("/").rsplit("/", 1)[-1] for r in f.intended_end_user_role_uri)
    return ", ".join(dict.fromkeys(namen))


def _vokabel_uris(f: Frame, knoten: list[NodeOut]) -> list[str]:
    uris = [*f.discipline_uri, *f.educational_context_uri, *f.intended_end_user_role_uri]
    stapel = list(knoten)
    while stapel:
        k = stapel.pop(0)
        for prop in (FACH, STUFE, ROLLE):
            uris.extend(k.properties.werte(prop))
        stapel.extend(k.subcollections)
    return uris


def finalize(req: AnfrageV2, daten: FinalizeInput, lauf: Lauf, *, model: str | None,
             duration_ms: int) -> AntwortV2:
    jetzt = (req.current_tree.version or "v1") if req.current_tree else None
    version, based_on = next_version(jetzt)
    gen_alt = req.current_tree.generation if req.current_tree else None
    frame = (gen_alt.frame if req.options.assign_only and gen_alt and gen_alt.frame
             else req.frame)
    collection = [to_node_out(k, req.frame, keep_properties=req.options.assign_only)
                  for k in daten.roots]
    generation = Generation(
        mode=req.mode, use_case=req.use_case, topic=req.topic, preset=req.preset, frame=frame,
        shape=req.shape, hints=req.hints, options=req.options, inputs=_zaehlung(req),
        feedback=_verlauf(req, version), structure=daten.structure,
        usage=Usage(llm_calls=lauf.llm_calls, failed_calls=lauf.failed_calls,
                    duration_ms=duration_ms),
        generator_version=GENERATOR_VERSION, model=model)
    metadata = Metadata(
        title=" ".join(daten.title.split())[: se.TITEL_ZEICHEN].rstrip(),
        description=truncate_sentences(" ".join(daten.description.split()),
                                       se.BESCHREIBUNG_ZEICHEN), target_audience=_zielgruppe(frame),
        created_at=datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        version=version, based_on=based_on,
        vocab_labels=resolve_labels(_vokabel_uris(frame, collection), frame.labels),
        generation=generation.model_dump(mode="json", by_alias=True, exclude_none=True))
    antwort = AntwortV2(metadata=metadata, collection=collection, unassigned=daten.unassigned,
                        changes=daten.changes, questions=daten.questions, warnings=daten.warnings)
    return _geprueft(antwort)


def _geprueft(antwort: AntwortV2) -> AntwortV2:
    """Dieselbe Prüfung wie für Rückwege: kürzt Texte, entfernt unbekannte Werte (als Warnung)."""
    ergebnis = pruefung.pruefe(antwort.dump())
    if ergebnis.baum is None:
        raise VerfahrenFehler("LIMIT_VIOLATED", "Der erzeugte Baum verletzt die Grenzen: "
                              + " ".join(ergebnis.fehler[:3]))
    warnungen = [*antwort.warnings, *(ServiceWarning(code="CHATBOT_LIMIT", message=h,
                                                     step="limits")
                                      for h in ergebnis.hinweise)]
    return AntwortV2(metadata=ergebnis.baum.metadata, collection=ergebnis.baum.collection,
                     unassigned=ergebnis.baum.unassigned, changes=antwort.changes,
                     questions=antwort.questions, warnings=warnungen)
