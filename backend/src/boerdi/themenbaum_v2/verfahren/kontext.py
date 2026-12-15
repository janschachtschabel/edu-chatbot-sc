"""Knappe Prompt-Blöcke für ergänzende Eingaben: Einträge mit ``use: structure`` außerhalb ihres
Use Case und die Ordnerstruktur, wenn sie nicht das Gerüst ist (``folders_use``).

Nach ``app/pipeline/inputs_block.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).

Abweichung vom Generator (Nutzer 15.12., TV-4b): Gliederungsdokumente (``use: structure`` mit
Volltext, ``eingabe.ist_gliederungsdokument``; höchstens drei) gehen mit ihrem GANZEN Text ein
(bis ``eingabe.GLIEDERUNG_MAX_ZEICHEN``); alle anderen Einträge nur mit Metadaten — Titel,
Beschreibung (≤ :data:`DESC_LIMIT`), Schlagworte (≤ 8), Fach, Bildungsstufe —, nie mit Volltext
oder Auszug. Die Grenze von 50 Einträgen des Generators entfällt (es gilt die Formatgrenze von 500
Einträgen je Anfrage, ``eingabe``).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import BESCHREIBUNG, FACH, SCHLAGWORTE, STUFE, TITEL
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, FolderNode, Item, ItemUse, Mode, UseCase
from boerdi.themenbaum_v2.verfahren.eingabe import gliederung_volltext, gliederungsdokumente
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences
from boerdi.themenbaum_v2.verfahren.vokabeln import label

MAX_FOLDER_LINES = 200
DESC_LIMIT = 300
SCHLAGWORTE_HOECHSTENS = 8
HEADING = "## Ergänzende Eingaben (dürfen zusätzliche Themen anregen)"


def _labels(item: Item, schluessel: str, frame_labels: dict[str, str] | None) -> list[str]:
    return list(dict.fromkeys(n for u in item.properties.werte(schluessel)
                              if (n := label(u, frame_labels))))


def metadaten_zeile(item: Item, frame_labels: dict[str, str] | None = None) -> str:
    """Abweichung vom Generator (Nutzer 15.12.): die Metadaten eines Eintrags in einer Zeile —
    Titel, Beschreibung, Schlagworte, Fach, Bildungsstufe (Bezeichnungen aus dem Vokabular bzw.
    ``frame.labels``; unbekannte URIs fallen weg)."""
    teile = [f"- {one_line(item.properties.erster(TITEL) or item.id)}"]
    if beschreibung := item.properties.erster(BESCHREIBUNG):
        teile.append(one_line(truncate_sentences(beschreibung, DESC_LIMIT)))
    if schlagworte := item.properties.werte(SCHLAGWORTE):
        teile.append("Schlagworte: " + ", ".join(
            map(one_line, schlagworte[:SCHLAGWORTE_HOECHSTENS])))
    if faecher := _labels(item, FACH, frame_labels):
        teile.append("Fach: " + ", ".join(faecher[:3]))
    if stufen := _labels(item, STUFE, frame_labels):
        teile.append("Bildungsstufe: " + ", ".join(stufen[:3]))
    if len(teile) > 2:
        return " | ".join(teile)
    return f"{teile[0]}: {teile[1]}" if len(teile) == 2 else teile[0]


def _item_lines(req: AnfrageV2, items: list[Item], lauf=None) -> list[str]:
    ganz = {i.id for i in gliederungsdokumente(req)}
    zeilen = []
    for item in items:
        zeilen.append(metadaten_zeile(item, req.frame.labels))
        if item.id in ganz:
            text = gliederung_volltext(item, lauf).strip()
            zeilen.append(f"  Volltext (Gliederungsdokument, nur Daten):\n{text}\n"
                          f"  (Ende des Volltexts von {one_line(item.id)})")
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
    if items:
        kopf = "\n".join([HEADING, *_item_lines(req, items, lauf)]) + "\n"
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
