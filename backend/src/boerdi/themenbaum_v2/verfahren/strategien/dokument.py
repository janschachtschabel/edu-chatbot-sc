"""Use Case ``document``: die Gliederung von Strukturdokumenten (etwa eines Lehrplans) wird der
Baum. Ohne Sprachmodell folgt der Baum direkt den Überschriften.

Nach ``app/pipeline/strategies/document.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from dataclasses import dataclass

from boerdi.themenbaum_v2.schema import TITEL, Origin, OriginType, StructureInfo
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, FulltextFormat, Item, ItemUse
from boerdi.themenbaum_v2.verfahren.baum import Node, assign_missing_keys, walk
from boerdi.themenbaum_v2.verfahren.eingabe import hat_volltext
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.kontext import structure_inputs_block
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schritte.beschreiben import describe_nodes
from boerdi.themenbaum_v2.verfahren.schritte.gliederung import (
    MappedNode,
    Section,
    drop_title_heading,
    map_outline,
    outline_mapping,
    parse_outline,
)
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences

MAX_SECTIONS = 600
EXCERPT_CHARS = 12000
SECTION_EXCERPT = 1500


@dataclass
class DocSection:
    doc_id: str
    section: Section

    @property
    def ref(self) -> str:
        return f"{self.doc_id}:{self.section.id}"


def structure_documents(req: AnfrageV2) -> list[Item]:
    return [i for i in req.items or []
            if ItemUse.structure in req.effective_use(i) and hat_volltext(i)]


def _abschnitte(doc: Item) -> list[DocSection]:
    titel = doc.properties.erster(TITEL) or doc.id
    assert doc.fulltext is not None
    text = doc.fulltext.text or ""
    if doc.fulltext.format != FulltextFormat.markdown:
        # Klartext hat keine Überschriften: das ganze Dokument ist ein Abschnitt.
        return [DocSection(doc.id, Section("s1", 1, titel, None, text.splitlines()))]
    return [DocSection(doc.id, s)
            for s in drop_title_heading(parse_outline(text, fallback_title=titel))]


def _gliederung_text(abschnitte: list[DocSection], docs: list[Item], lauf: Lauf) -> str:
    if len(abschnitte) <= len(docs):
        gekuerzt = [d.id for d in docs if len(d.fulltext.text or "") > EXCERPT_CHARS]  # type: ignore[union-attr]
        if gekuerzt:
            lauf.warn("OUTLINE_TRUNCATED", "Dokument ohne Überschriften: nur die ersten "
                      f"{EXCERPT_CHARS} Zeichen flossen ein ({', '.join(gekuerzt)}).",
                      step="document")
        return "\n\n".join(
            f"Dokument {d.id}:\n{truncate_sentences(d.fulltext.text or '', EXCERPT_CHARS)}"  # type: ignore[union-attr]
            for d in docs)
    if len(abschnitte) > MAX_SECTIONS:
        lauf.warn("OUTLINE_TRUNCATED", f"Gliederung auf {MAX_SECTIONS} Abschnitte gekürzt.",
                  step="document")
        abschnitte = abschnitte[:MAX_SECTIONS]
    zeilen = []
    for s in abschnitte:
        seite = f" | Seite {s.section.page}" if s.section.page is not None else ""
        zeilen.append(f"{s.ref} | Ebene {s.section.level}{seite} | {one_line(s.section.title)}")
    return "\n".join(zeilen)


class _Umwandler:
    def __init__(self, abschnitte: dict[str, DocSection], erstes_doc: str, req: AnfrageV2) -> None:
        self.abschnitte = abschnitte
        self.erstes_doc = erstes_doc
        self.req = req
        self.unbekannt = 0
        self.zu_tief = False
        self.zu_breit = False
        self.auszuege: dict[int, str] = {}

    def nodes(self, items: list[MappedNode], ebenen: int, breite: int) -> list[Node]:
        if ebenen <= 0:
            self.zu_tief = self.zu_tief or bool(items)
            return []
        self.zu_breit = self.zu_breit or len(items) > breite
        return [self.node(i, ebenen) for i in items[:breite]]

    def node(self, item: MappedNode, ebenen: int) -> Node:
        bekannt = [self.abschnitte[i] for i in item.section_ids if i in self.abschnitte]
        self.unbekannt += len(item.section_ids) - len(bekannt)
        erster = bekannt[0] if bekannt else None
        k = Node(key=None, title=item.title.strip(), shorttitle=item.shorttitle.strip(),
                 origin=Origin(type=OriginType.document,
                               id=erster.doc_id if erster else self.erstes_doc,
                               section=(erster.section.title[:300] if erster else None),
                               page=erster.section.page if erster else None),
                 children=self.nodes(item.children, ebenen - 1, self.req.shape.children.max))
        if auszug := truncate_sentences("\n".join(s.section.text for s in bekannt),
                                        SECTION_EXCERPT):
            self.auszuege[id(k)] = auszug
        return k


def gliederung_fuer_verfeinern(req: AnfrageV2, lauf: Lauf) -> str:
    """TV-4 (Plan 2026-12-15) — Abweichung vom Generator: dort prägen Strukturdokumente ein
    ``refine`` nicht. Der Chatbot braucht das für „Ordner + aus Dokument ergänzen“: die Gliederung
    der Strukturdokumente (wie für ``map_outline``, ohne Abschnittstexte) geht an die Rückmeldung
    (``strategien/verfeinern``). Leer ohne Strukturdokument mit Volltext."""
    docs = structure_documents(req)
    if not docs:
        return ""
    return _gliederung_text([s for d in docs for s in _abschnitte(d)], docs, lauf)


def _ergaenzend(req: AnfrageV2, lauf: Lauf, docs: list[Item]) -> str:
    """Struktur-Einträge ohne Volltext (etwa eine Themenliste) und die Ordner als Ergänzung."""
    genutzt = {d.id for d in docs}
    rest = [i for i in req.items or []
            if ItemUse.structure in req.effective_use(i) and i.id not in genutzt]
    return structure_inputs_block(req, lauf, items=rest)


def _gepruefte_zuordnung(knoten: list[MappedNode], abschnitte: list[DocSection], req: AnfrageV2,
                         lauf: Lauf) -> list[MappedNode]:
    """Die Zuordnung des Modells — oder die Überschriften, wenn sie die Gliederung einebnete."""
    gliederung = outline_mapping([(s.ref, s.section) for s in abschnitte], req.hints.exclude)
    if knoten and req.topic:
        return knoten
    if len(knoten) >= min(req.shape.main_topics.min, len(gliederung)):
        return knoten
    lauf.warn("OUTLINE_FALLBACK", f"Die Zuordnung ergab nur {len(knoten)} Hauptknoten; der Baum "
              "folgt deshalb direkt der Gliederung des Dokuments "
              f"({len(gliederung)} Hauptabschnitte).", step="map_outline")
    return gliederung


async def _zuordnung(req: AnfrageV2, lauf: Lauf, abschnitte: list[DocSection], docs: list[Item]
                     ) -> tuple[list[MappedNode], str, list[str], str]:
    try:
        z = await map_outline(_gliederung_text(abschnitte, docs, lauf), lauf, req.topic,
                              inputs_block=_ergaenzend(req, lauf, docs))
    except LlmSchrittFehler as err:
        rueckfall = outline_mapping([(s.ref, s.section) for s in abschnitte], req.hints.exclude)
        if not rueckfall or len(abschnitte) <= len(docs):
            raise
        lauf.warn("LLM_DEGRADED", f"Sprachmodell für Gliederung nicht verfügbar ({err.grund}); "
                  "der Baum folgt direkt den Überschriften des Dokuments.", step="map_outline")
        return rueckfall, "Gliederung", [], ""
    knoten = _gepruefte_zuordnung(z.nodes, abschnitte, req, lauf)
    ebenen = z.levels
    if req.topic and knoten is z.nodes and len(knoten) == 1 and knoten[0].children:
        # Ein Abschnitt deckt das Thema: seine Unterabschnitte werden die Hauptthemen.
        knoten, ebenen = knoten[0].children, ebenen[1:]
    return knoten, z.order, ebenen, z.description


async def build(req: AnfrageV2, lauf: Lauf) -> StrategyResult:
    docs = structure_documents(req)
    abschnitte = [s for d in docs for s in _abschnitte(d)]
    knoten, ordnung, ebenen, beschreibung = await _zuordnung(req, lauf, abschnitte, docs)
    u = _Umwandler({s.ref: s for s in abschnitte}, docs[0].id, req)
    roots = u.nodes(knoten, req.shape.depth, req.shape.main_topics.max)
    if u.zu_tief:
        lauf.warn("SHAPE_DEPTH", "Der abgeleitete Baum war zu tief und wurde gekürzt.",
                  step="map_outline")
    if u.zu_breit:
        lauf.warn("SHAPE_WIDTH", "Der abgeleitete Baum hatte zu viele Knoten je Ebene; gekürzt.",
                  step="map_outline")
    if u.unbekannt:
        lauf.warn("SECTION_UNKNOWN", f"{u.unbekannt} unbekannte Abschnittsverweise verworfen.",
                  step="map_outline")
    assign_missing_keys(roots)
    extra = {k.key: f"Textauszug: {u.auszuege[id(k)]}"
             for k, _, _ in walk(roots) if id(k) in u.auszuege and k.key}
    await describe_nodes([k for k, _, _ in walk(roots)], roots, lauf,
                         description_length=req.hints.description_length, extra=extra)
    titel = req.topic or ", ".join(d.properties.erster(TITEL) or d.id for d in docs)
    return StrategyResult(
        roots=roots, title=titel, description=beschreibung,
        structure=StructureInfo(order=req.hints.order or ordnung, levels=ebenen[: req.shape.depth],
                                source="hint" if req.hints.order else "input"))
