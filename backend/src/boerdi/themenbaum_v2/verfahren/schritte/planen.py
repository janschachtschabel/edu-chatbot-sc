"""Gerüst eines erzeugten Baums: Ordnungsprinzip und alle Titel in EINEM Aufruf; dazu das
Auffüllen neuer Knoten aus Freitext und die gemeinsame Umwandlung der Modellantworten.

Nach ``app/pipeline/steps/plan_structure.py``, ``expand_nodes.py`` und ``node_conversion.py`` des
Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.schema import NodeStatus, Origin, OriginType, StructureInfo
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, ExtraTopic
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, path, walk
from boerdi.themenbaum_v2.verfahren.form import EXTRA_TITLES, extra_kind
from boerdi.themenbaum_v2.verfahren.lauf import Lauf

STEP = "plan_structure"
STEP_EXPAND = "expand_nodes"
_EXTRA_ORT = {ExtraTopic.general: "vorn", ExtraTopic.methodology: "hinten"}
_EXTRA_INHALT = {
    ExtraTopic.general: (
        "„Allgemeines“ enthält nur fachübergreifende Grundlagen des ganzen Themas: Einführung und "
        "Überblick, Grundbegriffe und Arbeitsweisen, Geschichte des Fachs, Bezüge zu anderen "
        "Fächern. Ein fachliches Teilgebiet, das zu einem anderen Hauptthema passt, gehört dorthin "
        "und nicht in „Allgemeines“."),
    ExtraTopic.methodology: (
        "„Methodik und Didaktik“ enthält nur Wissen für Lehrende: Unterrichtsplanung, Methoden, "
        "Lernschwierigkeiten und Fehlvorstellungen, Differenzierung, Leistungsbewertung. Keine "
        "fachlichen Inhalte."),
}
_TOKENS_JE_KNOTEN = 32
_HOECHSTENS_TOKENS = 32000


class BranchNode(BaseModel):
    title: str
    shorttitle: str
    description: str
    keywords: list[str] = Field(default_factory=list)
    children: list[BranchNode] = Field(default_factory=list)


class Cut:
    """Merkt, ob die Antwort die Form überschritt (zu tief oder zu breit)."""

    def __init__(self) -> None:
        self.depth = False
        self.width = False


def to_nodes(items: list[BranchNode], levels_left: int, width: int, cut: Cut,
             origin: OriginType = OriginType.topic, child_width: int | None = None) -> list[Node]:
    """Modellknoten → Arbeitsknoten, gekürzt auf die Form; ``width`` gilt für diese Ebene,
    ``child_width`` (Vorgabe ``width``) für alle darunter."""
    if levels_left <= 0:
        cut.depth = cut.depth or bool(items)
        return []
    darunter = width if child_width is None else child_width
    cut.width = cut.width or len(items) > width
    return [Node(key=None, title=i.title.strip(), shorttitle=i.shorttitle.strip(),
                 description=i.description.strip(), keywords=i.keywords,
                 origin=Origin(type=origin),
                 children=to_nodes(i.children, levels_left - 1, darunter, cut, origin))
            for i in items[:width]]


class PlannedChild(BaseModel):
    title: str
    shorttitle: str
    children: list[PlannedChild] = Field(default_factory=list)


class PlannedMain(BaseModel):
    title: str
    shorttitle: str
    from_inputs: bool = False
    children: list[PlannedChild] = Field(default_factory=list)


class StructurePlan(BaseModel):
    order: str
    levels: list[str]
    rationale: str
    description: str
    main_topics: list[PlannedMain]


@dataclass
class PlanResult:
    roots: list[Node]
    structure: StructureInfo
    description: str


def _ordnung(req: AnfrageV2, lauf: Lauf, eingaben: bool) -> str:
    if req.hints.order:
        return f"Nutze das vorgegebene Ordnungsprinzip „{req.hints.order}“ für die oberste Ebene."
    if lauf.preset_order and not eingaben:
        return (f"Nutze das Ordnungsprinzip des Einsatzkontexts „{lauf.preset_order}“ für die "
                "oberste Ebene.")
    if lauf.preset_order:
        return (f"Es ist keines vorgegeben. Der Einsatzkontext empfiehlt „{lauf.preset_order}“, "
                "sofern die ergänzenden Eingaben keine eigene Ordnung mitbringen.")
    return ("Es ist keines vorgegeben. Wähle es nach den Regeln für Ordnungsprinzipien im "
            "Systemprompt.")


def _oben(req: AnfrageV2, lauf: Lauf, eingaben: bool) -> str:
    lo, hi = req.shape.main_topics.min, req.shape.main_topics.max
    extras = req.shape.extra_topics
    namen = ", ".join(f"„{EXTRA_TITLES[e]}“ ({_EXTRA_ORT[e]})" for e in extras)
    ausdruecklich = lauf.explicit_shape.main_topics
    if not ausdruecklich and eingaben:
        mit = f" einschließlich {namen}" if extras else ""
        return ("Es ist keine feste Breite vorgegeben: Richte die Hauptthemen stark an den "
                f"ergänzenden Eingaben aus (bis höchstens {hi} Hauptthemen insgesamt{mit}); "
                "geben die Eingaben keinen klaren Umfang vor, bewege dich im Empfehlungsrahmen "
                "von 5 bis 15 fachlich trennscharfen Hauptthemen.")
    if extras:
        r_lo, r_hi = max(0, lo - len(extras)), max(0, hi - len(extras))
        return (f"Die Hauptebene umfasst insgesamt {lo} bis {hi} Hauptthemen einschließlich "
                f"{namen}: Erzeuge {r_lo} bis {r_hi} fachliche Hauptthemen plus {namen} "
                f"(jeweils mit passenden Unterthemen), sodass `main_topics` insgesamt {lo} bis "
                f"{hi} Einträge hat. Bewege dich in diesem Korridor ({lo}–{hi}); wähle innerhalb "
                "der Spanne nur so viele Knoten, wie fachlich trennscharf sind.")
    art = "verbindlichen Korridor" if ausdruecklich else "Empfehlungsrahmen"
    return (f"Erzeuge {lo} bis {hi} Hauptthemen. Bewege dich in diesem {art} ({lo}–{hi}) und "
            "wähle innerhalb der Spanne nur so viele Knoten, wie fachlich trennscharf sind.")


def _kinder(req: AnfrageV2, lauf: Lauf, eingaben: bool) -> str:
    tiefe = req.shape.depth
    if tiefe < 2:
        return "Erzeuge keine Unterthemen; der Baum hat nur eine Ebene."
    c = req.shape.children
    spanne = (f"nach Struktur der Eingaben (2 bis höchstens {c.max})"
              if (not lauf.explicit_shape.children and eingaben) else f"{c.min} bis {c.max}")
    if tiefe == 2:
        return (f"Erzeuge je Hauptthema {spanne} Unterthemen (2 Ebenen gesamt, nur Titel und "
                "Kurztitel), trenn- und fachlich scharf ohne Überschneidung.")
    return (f"Erzeuge den gesamten Baum über alle {tiefe} Ebenen (nur Titel und Kurztitel): je "
            f"Elternknoten {spanne} Kinder auf jeder Unterebene, auf Ebene {tiefe} ohne weitere "
            "Kinder.")


def _max_tokens(req: AnfrageV2) -> int:
    s = req.shape
    oben = max(s.main_topics.max, len(s.extra_topics))
    knoten = sum(oben * (s.children.max ** ebene) for ebene in range(s.depth))
    return max(4000, min(_HOECHSTENS_TOKENS, 1000 + knoten * _TOKENS_JE_KNOTEN))


def _knoten(titel: str, kurz: str, kinder: list[Node], vorgeschlagen: bool = False) -> Node:
    return Node(key=None, title=titel.strip(), shorttitle=kurz.strip(),
                origin=Origin(type=OriginType.topic),
                status=NodeStatus.suggested if vorgeschlagen else None, children=kinder)


def convert_children(items: list[PlannedChild], levels_left: int, width: int,
                     cut: Cut) -> list[Node]:
    if levels_left <= 0:
        cut.depth = cut.depth or bool(items)
        return []
    cut.width = cut.width or len(items) > width
    return [_knoten(i.title, i.shorttitle,
                    convert_children(i.children, levels_left - 1, width, cut))
            for i in items[:width]]


def _oben_kuerzen(mains: list[PlannedMain], req: AnfrageV2, lauf: Lauf) -> list[PlannedMain]:
    extras = set(req.shape.extra_topics)
    regulaer_max = max(0, req.shape.main_topics.max - len(extras))
    behalten: list[PlannedMain] = []
    regulaer, gesehen = 0, set()
    for m in mains:
        art = extra_kind(m.title)
        if art in extras and art not in gesehen:
            gesehen.add(art)
            behalten.append(m)
        else:
            regulaer += 1
            if regulaer <= regulaer_max:
                behalten.append(m)
    if regulaer > regulaer_max:
        lauf.warn("SHAPE_WIDTH", "Hauptthemen auf insgesamt höchstens "
                  f"{max(req.shape.main_topics.max, len(extras))} gekürzt.", step=STEP)
    return behalten


async def plan_structure(req: AnfrageV2, lauf: Lauf, *, inputs_block: str = "") -> PlanResult:
    s = req.shape
    eingaben = bool(inputs_block.strip())
    prompt = prompts.render(
        STEP, context=lauf.context, inputs=inputs_block,
        order_instruction=_ordnung(req, lauf, eingaben),
        main_instruction=" ".join([_oben(req, lauf, eingaben),
                                   *(_EXTRA_INHALT[e] for e in s.extra_topics)]),
        children_instruction=_kinder(req, lauf, eingaben))
    plan = await lauf.complete_json(STEP, prompt, StructurePlan, max_tokens=_max_tokens(req))
    cut = Cut()
    roots = [_knoten(m.title, m.shorttitle,
                     convert_children(m.children, s.depth - 1, s.children.max, cut),
                     m.from_inputs and eingaben)
             for m in _oben_kuerzen(plan.main_topics, req, lauf)]
    if cut.depth and s.depth >= 2:
        lauf.warn("SHAPE_DEPTH", f"Grundgerüst war tiefer als {s.depth} Ebenen und wurde "
                  "gekürzt.", step=STEP)
    if cut.width:
        lauf.warn("SHAPE_WIDTH", f"Unterthemen auf höchstens {s.children.max} je Knoten gekürzt.",
                  step=STEP)
    preset_bindet = bool(lauf.preset_order) and not req.hints.order and not eingaben
    structure = StructureInfo(
        order=req.hints.order or (lauf.preset_order if preset_bindet else None) or plan.order,
        levels=plan.levels[: s.depth],
        source="hint" if req.hints.order else "preset" if preset_bindet else "detected")
    return PlanResult(roots=roots, structure=structure, description=plan.description)


# --- Neue Knoten aus Freitext auffüllen -------------------------------------------------------

class ExpandedNode(BaseModel):
    key: str
    children: list[PlannedChild] = Field(default_factory=list)


class ExpandResult(BaseModel):
    nodes: list[ExpandedNode]


def _hoehe(k: Node) -> int:
    return 1 + max((_hoehe(c) for c in k.children), default=0)


def shallow_leaves(node: Node, siblings: list[Node]) -> list[tuple[Node, int]]:
    """Blätter eines neuen Asts mit den Ebenen, die ihnen zum tiefsten Nachbarast fehlen."""
    ziel = max((_hoehe(s) for s in siblings if s is not node), default=1)
    gefunden: list[tuple[Node, int]] = []

    def besuche(k: Node, tiefe: int) -> None:
        if not k.children:
            if ziel - tiefe > 0:
                gefunden.append((k, ziel - tiefe))
            return
        for c in k.children:
            besuche(c, tiefe + 1)

    besuche(node, 1)
    return gefunden


def _falten(titel: str) -> str:
    return " ".join(titel.casefold().split())


def _ohne_bekannte(knoten: list[Node], bekannt: set[str]) -> list[Node]:
    aus = []
    for k in knoten:
        if _falten(k.title) in bekannt:
            continue
        bekannt.add(_falten(k.title))
        k.children = _ohne_bekannte(k.children, bekannt)
        aus.append(k)
    return aus


def _als_rueckmeldung(knoten: list[Node]) -> None:
    for k in knoten:
        k.origin = Origin(type=OriginType.feedback)
        _als_rueckmeldung(k.children)


async def expand_nodes(targets: list[tuple[Node, int]], roots: list[Node], lauf: Lauf,
                       width: tuple[int, int]) -> list[Node]:
    """Jedes Ziel (Knoten, Ebenen) mit Unterthemen füllen; gibt die neuen Knoten zurück."""
    from boerdi.themenbaum_v2.verfahren.schritte.beschreiben import render_tree_outline

    zeilen = "\n".join(
        f"- key: {k.key} | Pfad: {' > '.join(path(roots, k.key or ''))} | {n} "
        f"Ebene{'n' if n > 1 else ''}" for k, n in targets)
    prompt = prompts.render(STEP_EXPAND, context=lauf.context,
                            outline=render_tree_outline(roots),
                            width=f"{width[0]} bis {width[1]}", nodes=zeilen)
    antwort = await lauf.complete_json(STEP_EXPAND, prompt, ExpandResult, max_tokens=3000)
    je_key = {k.key: (k, n) for k, n in targets}
    bekannt = {_falten(k.title) for k, _, _ in walk(roots)}
    neu: list[Node] = []
    for item in antwort.nodes:
        treffer = je_key.get(item.key.strip())
        if treffer is None or treffer[0].children:
            continue
        k, n = treffer
        k.children = _ohne_bekannte(convert_children(item.children, n, width[1], Cut()), bekannt)
        _als_rueckmeldung(k.children)
        neu.extend(k.children)
    return neu
