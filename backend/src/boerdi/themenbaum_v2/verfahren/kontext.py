"""Knappe Prompt-Blöcke für ergänzende Eingaben: Einträge mit ``use: structure`` außerhalb ihres
Use Case und die Ordnerstruktur, wenn sie nicht das Gerüst ist (``folders_use``).

Nach ``app/pipeline/inputs_block.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import BESCHREIBUNG, SCHLAGWORTE, TITEL
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, FolderNode, Item, ItemUse, Mode, UseCase
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences

MAX_ITEMS = 50
MAX_FULLTEXT = 5
MAX_FOLDER_LINES = 200
DESC_LIMIT = 300
EXCERPT = 1500
HEADING = "## Ergänzende Eingaben (dürfen zusätzliche Themen anregen)"


def _item_lines(items: list[Item], volltexte: int) -> list[str]:
    zeilen = []
    for item in items:
        teile = [f"- {one_line(item.properties.erster(TITEL) or item.id)}"]
        if beschreibung := item.properties.erster(BESCHREIBUNG):
            teile.append(one_line(truncate_sentences(beschreibung, DESC_LIMIT)))
        if schlagworte := item.properties.werte(SCHLAGWORTE):
            teile.append("Schlagworte: " + ", ".join(map(one_line, schlagworte[:8])))
        if len(teile) > 2:
            zeilen.append(" | ".join(teile))
        else:
            zeilen.append(f"{teile[0]}: {teile[1]}" if len(teile) == 2 else teile[0])
        if volltexte > 0 and item.fulltext and item.fulltext.text and item.fulltext.text.strip():
            zeilen.append(f"  Auszug: {one_line(truncate_sentences(item.fulltext.text, EXCERPT))}")
            volltexte -= 1
    return zeilen


def folders_shape_tree(req: AnfrageV2) -> bool:
    """Die Ordner sind eine ergänzende Strukturquelle (nicht das Gerüst von ``folders``)."""
    return (bool(req.folders) and req.mode == Mode.create and req.use_case != UseCase.folders
            and ItemUse.structure in req.effective_folders_use())


def _folder_lines(folders: list[FolderNode], tiefe: int = 0) -> list[str]:
    zeilen = []
    for f in folders:
        dateien = f" ({len(f.items)} Dateien)" if f.items else ""
        zeilen.append(f"{'  ' * tiefe}- {one_line(f.title)}{dateien}")
        zeilen.extend(_folder_lines(f.subcollections, tiefe + 1))
    return zeilen


def folders_block(req: AnfrageV2, lauf=None) -> str:
    if not folders_shape_tree(req):
        return ""
    zeilen = _folder_lines(req.folders or [])
    if len(zeilen) > MAX_FOLDER_LINES:
        if lauf is not None:
            lauf.warn("INPUTS_TRUNCATED",
                      f"Nur {MAX_FOLDER_LINES} Ordner flossen in die Strukturplanung ein.",
                      step="inputs")
        zeilen = zeilen[:MAX_FOLDER_LINES]
    return ("### Ordnerstruktur des Nutzers (darf Themen und Gliederung anregen)\n"
            + "\n".join(zeilen) + "\n")


def structure_inputs_block(req: AnfrageV2, lauf=None, *, items: list[Item] | None = None) -> str:
    """Struktur-Einträge (alle oder die genannten) plus die Ordner, wo sie den Baum prägen."""
    if items is None:
        items = [i for i in req.items or [] if ItemUse.structure in req.effective_use(i)]
    ordner = folders_block(req, lauf)
    if not items and not ordner:
        return ""
    if len(items) > MAX_ITEMS and lauf is not None:
        lauf.warn("INPUTS_TRUNCATED", f"Nur {MAX_ITEMS} von {len(items)} ergänzenden "
                  "Struktur-Items flossen in die Strukturplanung ein.", step="inputs")
    mit_text = [i.id for i in items[:MAX_ITEMS]
                if i.fulltext and i.fulltext.text and i.fulltext.text.strip()]
    if len(mit_text) > MAX_FULLTEXT and lauf is not None:
        rest = mit_text[MAX_FULLTEXT:]
        lauf.warn("INPUTS_TRUNCATED",
                  f"Nur die Volltexte der ersten {MAX_FULLTEXT} Struktur-Items flossen als Auszug "
                  f"ein; von {', '.join(rest[:20])}{' …' if len(rest) > 20 else ''} nur Titel "
                  "und Beschreibung.", step="inputs")
    if items:
        kopf = "\n".join([HEADING, *_item_lines(items[:MAX_ITEMS], MAX_FULLTEXT)]) + "\n"
    else:
        kopf = HEADING + "\n"
    return kopf + ordner


def folder_paths(req: AnfrageV2) -> dict[str, str]:
    """Item-id → Ordnerpfad, aus ``Item.path`` und, wo die Ordnerzuordnung zählt, aus
    ``folders``."""
    pfade = {i.id: i.path for i in req.items or [] if i.path}
    if not req.folders or ItemUse.content not in req.effective_folders_use():
        return pfade

    def besuche(folders: list[FolderNode], spur: list[str]) -> None:
        for f in folders:
            hier = [*spur, one_line(f.title)]
            for item_id in f.items:
                pfade.setdefault(item_id, ORDNER_TRENNER.join(hier))
            besuche(f.subcollections, hier)

    besuche(req.folders, [])
    return pfade
