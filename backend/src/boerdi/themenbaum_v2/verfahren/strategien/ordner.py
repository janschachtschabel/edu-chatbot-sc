"""Use Case ``folders``: den hochgeladenen Ordnerbaum übernehmen (auf Wunsch verbessert) und
seine Zuordnungen behalten.

Nach ``app/pipeline/strategies/folders.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import TITEL, ContentRef, Origin, OriginType, StructureInfo
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, FolderNode, Item, ItemUse
from boerdi.themenbaum_v2.verfahren.baum import Node, assign_missing_keys, walk
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.kontext import structure_inputs_block
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schritte.beschreiben import describe_nodes
from boerdi.themenbaum_v2.verfahren.schritte.ordner_verbessern import improve_folders
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from boerdi.themenbaum_v2.verfahren.text import one_line

_TITEL_FUER_BESCHREIBUNG = 10


def item_titles(items: list[Item]) -> dict[str, str]:
    return {i.id: one_line(i.properties.erster(TITEL) or i.id) for i in items}


def folders_to_nodes(folders: list[FolderNode], req: AnfrageV2,
                     spur: list[str] | None = None) -> list[Node]:
    je_id = {i.id: i for i in req.items or []}
    behalten = ItemUse.content in req.effective_folders_use()  # sonst später neu zugeordnet
    knoten = []
    for f in folders:
        hier = [*(spur or []), f.title]
        inhalte = [ContentRef(id=i, nodeId=je_id[i].node_id if i in je_id else None,
                              confidence=1.0)
                   for i in f.items
                   if behalten and (i not in je_id
                                    or ItemUse.content in req.effective_use(je_id[i]))]
        knoten.append(Node(key=None, title=f.title,
                           origin=Origin(type=OriginType.folder, path=ORDNER_TRENNER.join(hier)),
                           confidence=1.0, contents=inhalte,
                           children=folders_to_nodes(f.subcollections, req, hier)))
    return knoten


async def build(req: AnfrageV2, lauf: Lauf) -> StrategyResult:
    roots = folders_to_nodes(req.folders or [], req)
    assign_missing_keys(roots)
    titel = item_titles(req.items or [])
    changes = []
    gliedernd = [i.id for i in req.items or [] if ItemUse.structure in req.effective_use(i)]
    if not req.options.improve and gliedernd:
        lauf.warn("INPUT_IGNORED", "Einträge mit Rolle Gliederung prägen bei use_case 'folders' "
                  "die Struktur nur mit options.improve; ihre Gliederungsrolle wurde ignoriert, "
                  f"Inhalte darunter werden trotzdem einsortiert ({', '.join(gliedernd[:20])}).",
                  step="folders")
    if req.options.improve:
        try:
            angewendet = await improve_folders(roots, titel, lauf,
                                               inputs_block=structure_inputs_block(req, lauf))
            changes = angewendet.applied
            assign_missing_keys(roots)
        except LlmSchrittFehler as err:
            lauf.warn("LLM_DEGRADED", f"Sprachmodell für Ordner-Verbesserung nicht verfügbar "
                      f"({err.grund}); Ordnerstruktur unverändert übernommen.",
                      step="improve_folders")
    extra = {k.key: "Inhalte: " + ", ".join(titel.get(r.id, r.id)
                                            for r in k.contents[:_TITEL_FUER_BESCHREIBUNG])
             for k, _, _ in walk(roots) if k.contents and k.key}
    await describe_nodes([k for k, _, _ in walk(roots) if not k.description], roots, lauf,
                         description_length=req.hints.description_length, extra=extra)
    return StrategyResult(
        roots=roots,
        title=req.topic or (roots[0].title if len(roots) == 1 else "Sammlung aus Ordnern"),
        structure=StructureInfo(order="Ordner", levels=[], source="input"),
        changes=changes, shape_checked=req.options.improve)
