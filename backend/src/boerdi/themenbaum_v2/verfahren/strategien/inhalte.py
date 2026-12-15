"""Use Case ``contents``: die Gruppen entstehen aus den Inhalten selbst (ein Aufruf
``group_contents``); die Zuordnung mit Konfidenz folgt im Ablauf.

Nach ``app/pipeline/strategies/contents.py`` und ``steps/group_contents.py`` des
Themenbaumgenerators (``854ec1d``, Apache-2.0). Große Bestände gehen als geschichtete Stichprobe
von 300 Einträgen plus weiteren Titeln ein.

Abweichung vom Generator (Nutzer 15.12., TV-4b): die Inhalte gehen NUR mit Metadaten ein (Titel,
Beschreibung ≤ 300, Schlagworte ≤ 8, Fach, Bildungsstufe), nie mit Volltext oder Auszug — außer
ein Eintrag ist ausdrücklich ein Gliederungsdokument (``eingabe.ist_gliederungsdokument``); dessen
ganzer Text steht dann bei den ergänzenden Eingaben (``kontext``).
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.schema import (
    BESCHREIBUNG,
    FACH,
    SCHLAGWORTE,
    STUFE,
    TITEL,
    OriginType,
    StructureInfo,
)
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, Item, ItemUse
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import assign_missing_keys, collapse_single_children
from boerdi.themenbaum_v2.verfahren.eingabe import ist_gliederungsdokument
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.form import eliminate_generated_duplicates
from boerdi.themenbaum_v2.verfahren.kontext import DESC_LIMIT, structure_inputs_block
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.qualitaet import PLATFORM_STOPWORDS
from boerdi.themenbaum_v2.verfahren.schritte.planen import BranchNode, Cut, to_nodes
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences
from boerdi.themenbaum_v2.verfahren.vokabeln import label

STEP = "group_contents"
SAMPLE_SIZE = 300
MAX_TITLES = 2000
#: Abweichung vom Generator (Nutzer 15.12.): Beschreibung bis 300 Zeichen (Generator: 200).
_TEXT = DESC_LIMIT
_WORT = re.compile(r"[^\W\d_]{4,}")


class Grouping(BaseModel):
    order: str
    levels: list[str] = Field(default_factory=list)
    description: str = ""
    groups: list[BranchNode]


def _detail(item: Item) -> str:
    p = item.properties
    teile = [f"- id: {item.id}", one_line(p.erster(TITEL) or "(ohne Titel)")]
    faecher = list(dict.fromkeys(n for u in p.werte(FACH) if (n := label(u))))
    if faecher:
        teile.append("Fach: " + ", ".join(faecher[:3]))
    # Abweichung vom Generator (Nutzer 15.12.): auch die Bildungsstufe
    if stufen := list(dict.fromkeys(n for u in p.werte(STUFE) if (n := label(u)))):
        teile.append("Bildungsstufe: " + ", ".join(stufen[:3]))
    if beschreibung := p.erster(BESCHREIBUNG):
        teile.append(one_line(truncate_sentences(beschreibung, _TEXT)))
    if schlagworte := p.werte(SCHLAGWORTE):
        teile.append("Schlagworte: " + ", ".join(map(one_line, schlagworte[:8])))
    return " | ".join(teile)


def _schicht(item: Item) -> str:
    p = item.properties
    fach = (p.erster(FACH) or "").strip()
    if fach:
        return f"d:{(label(fach) or fach.rstrip('/').replace('https://', 'http://', 1)).casefold()}"
    for w in p.werte(SCHLAGWORTE):
        klein = w.strip().casefold()
        if klein and klein not in PLATFORM_STOPWORDS:
            return f"k:{klein}"
    for treffer in _WORT.finditer(p.erster(TITEL) or ""):
        klein = treffer.group(0).casefold()
        if klein not in PLATFORM_STOPWORDS:
            return f"t:{klein}"
    return "_other"


def _gleichmaessig(indizes: list[int], zahl: int) -> list[int]:
    if zahl <= 0:
        return []
    if zahl >= len(indizes):
        return indizes
    schritt = len(indizes) / zahl
    return [indizes[int(i * schritt)] for i in range(zahl)]


def _stichprobe(items: list[Item]) -> list[Item]:
    if len(items) <= SAMPLE_SIZE:
        return items
    schichten: dict[str, list[int]] = {}
    for i, item in enumerate(items):
        schichten.setdefault(_schicht(item), []).append(i)
    if len(schichten) == 1:
        return [items[i] for i in _gleichmaessig(list(range(len(items))), SAMPLE_SIZE)]
    quoten = dict.fromkeys(schichten, 0)
    rest = SAMPLE_SIZE
    aktiv = sorted(schichten, key=lambda k: -len(schichten[k]))
    while rest > 0 and aktiv:
        weiter: list[str] = []
        for k in aktiv:
            if rest == 0:
                break
            if quoten[k] < len(schichten[k]):
                quoten[k] += 1
                rest -= 1
                if quoten[k] < len(schichten[k]):
                    weiter.append(k)
        aktiv = weiter
    gewaehlt = sorted(i for k, n in quoten.items() if n > 0
                      for i in _gleichmaessig(schichten[k], n))
    return [items[i] for i in gewaehlt]


def items_block(items: list[Item], lauf: Lauf) -> str:
    probe = _stichprobe(items)
    zeilen = [_detail(i) for i in probe]
    if len(probe) < len(items):
        gewaehlt = {i.id for i in probe}
        rest = [i for i in items if i.id not in gewaehlt]
        if len(rest) > MAX_TITLES:
            lauf.warn("ITEMS_SAMPLED", f"Nur {MAX_TITLES} weitere Titel flossen in die "
                      "Gruppenbildung ein.", step="group")
            rest = rest[:MAX_TITLES]
        zeilen.append("\nWeitere Titel:")
        zeilen.extend(f"- {one_line(i.properties.erster(TITEL) or i.id)[:80]}" for i in rest)
    return "\n".join(zeilen)


def _einzelne_aufloesen(gruppen: list[BranchNode]) -> None:
    for g in gruppen:
        while len(g.children) == 1:
            g.children = g.children[0].children
        _einzelne_aufloesen(g.children)


def _max_tokens(req: AnfrageV2) -> int:
    s = req.shape
    gruppen = sum(s.main_topics.max * s.children.max ** e for e in range(s.depth))
    return min(32000, 1000 + gruppen * (req.hints.description_length * 2 + 60))


async def build(req: AnfrageV2, lauf: Lauf) -> StrategyResult:
    gliedernd = [i for i in req.items or [] if ItemUse.structure in req.effective_use(i)]
    # Abweichung vom Generator (Nutzer 15.12.): nur Gliederungsdokumente mit ihrem Text
    gliederung = [i for i in gliedernd if ist_gliederungsdokument(i)]
    prompt = prompts.render(STEP, context=lauf.context,
                            inputs=structure_inputs_block(req, lauf, items=gliederung),
                            items=items_block(gliedernd, lauf))
    gruppen = await lauf.complete_json(STEP, prompt, Grouping, max_tokens=_max_tokens(req))
    _einzelne_aufloesen(gruppen.groups)   # vor dem Tiefenschnitt, sonst fiele eine Ebene weg
    cut = Cut()
    s = req.shape
    roots = to_nodes(gruppen.groups, s.depth, s.main_topics.max, cut, OriginType.cluster,
                     child_width=s.children.max)
    if cut.depth:
        lauf.warn("SHAPE_DEPTH", "Die Gruppenbildung war zu tief und wurde gekürzt.", step=STEP)
    if cut.width:
        lauf.warn("SHAPE_WIDTH", "Die Gruppenbildung hatte zu viele Gruppen; gekürzt.", step=STEP)
    eliminate_generated_duplicates(roots)
    collapse_single_children(roots)
    assign_missing_keys(roots)
    return StrategyResult(
        roots=roots, title=req.topic or "Sammlung aus Inhalten", description=gruppen.description,
        structure=StructureInfo(order=req.hints.order or gruppen.order,
                                levels=gruppen.levels[: s.depth],
                                source="hint" if req.hints.order else "detected"))
