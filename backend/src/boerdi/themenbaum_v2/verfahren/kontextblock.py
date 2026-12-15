"""Der Anfragekontext: in jedem Prompt einer Anfrage gleich und direkt nach dem festen
Systemteil, damit der Prompt-Cache des Anbieters beide trägt. Deterministisch.

Nach ``app/pipeline/context_block.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, ExtraTopic, Mode, UseCase
from boerdi.themenbaum_v2.verfahren.form import EXTRA_TITLES
from boerdi.themenbaum_v2.verfahren.lauf import ExplicitShape
from boerdi.themenbaum_v2.verfahren.text import one_line
from boerdi.themenbaum_v2.verfahren.vokabeln import label
from boerdi.themenbaum_v2.verfahren.wirksam import explicit_shape, has_structure_inputs

_EXTRA_ORT = {ExtraTopic.general: "vorn", ExtraTopic.methodology: "hinten"}
_OHNE_ZIELGRUPPE = (
    "Bildungsstufe und Zielgruppe: nicht angegeben (keine festlegen, auch nicht Schule; "
    "allgemein verständlich und fachlich korrekt formulieren)")


def _labels(uris: list[str], eigene: dict[str, str], unbekannt: list[str]) -> str:
    namen = []
    for uri in uris:
        name = label(uri, eigene)
        if name is None:
            unbekannt.append(uri)
            name = uri.rstrip("/").rsplit("/", 1)[-1]
        namen.append(name)
    return ", ".join(namen)


def _form_zeile(req: AnfrageV2, exp: ExplicitShape) -> str:
    s = req.shape
    eingabe = has_structure_inputs(req)
    tiefe = f"{s.depth} Ebenen (Vorgabe)" if exp.depth else f"höchstens {s.depth} Ebenen"
    if exp.main_topics:
        oben = f"Hauptebene {s.main_topics.min} bis {s.main_topics.max} Knoten insgesamt (Vorgabe)"
    elif eingabe:
        oben = f"Hauptebene nach Struktur der Eingaben (bis höchstens {s.main_topics.max} Knoten)"
    else:
        oben = (f"Hauptebene {s.main_topics.min} bis {s.main_topics.max} Knoten "
                "(Empfehlungsrahmen)")
    if exp.children:
        kinder = f"je Knoten {s.children.min} bis {s.children.max} Kinder (Vorgabe)"
    elif eingabe:
        kinder = f"je Knoten nach Struktur der Eingaben (2 bis höchstens {s.children.max} Kinder)"
    else:
        kinder = f"je Knoten {s.children.min} bis {s.children.max} Kinder (Empfehlungsrahmen)"
    return f"Form: {tiefe}; {oben}; {kinder}"


def _ordnung_zeile(req: AnfrageV2, preset_order: str | None) -> str:
    if req.hints.order:
        return f"Ordnungsprinzip (Vorgabe): {one_line(req.hints.order)}"
    if not preset_order:
        return "Ordnungsprinzip: keine Vorgabe"
    if not has_structure_inputs(req):
        return f"Ordnungsprinzip (Vorgabe des Einsatzkontexts): {one_line(preset_order)}"
    return (f"Ordnungsprinzip: keine Vorgabe; Empfehlung des Einsatzkontexts: "
            f"{one_line(preset_order)}, nur wenn die Eingaben keine eigene Ordnung mitbringen")


def build_context_block(req: AnfrageV2, *, explicit: ExplicitShape | None = None,
                        preset_order: str | None = None) -> tuple[str, list[str]]:
    """(Block, unbekannte Vokabular-URIs)."""
    unbekannt: list[str] = []
    exp = explicit if explicit is not None else explicit_shape(req)
    h, s, f = req.hints, req.shape, req.frame
    zeilen = ["## Anfragekontext"]
    if req.topic:
        zeilen.append(f"Thema: {one_line(req.topic)}")
    for name, uris in (("Fach", f.discipline_uri), ("Bildungsstufe", f.educational_context_uri),
                       ("Zielgruppe", f.intended_end_user_role_uri)):
        if uris:
            zeilen.append(f"{name}: {_labels(uris, f.labels, unbekannt)}")
    if h.context:
        zeilen.append(f"Zweck und Kontext: {one_line(h.context)}")
    if not (f.educational_context_uri or f.intended_end_user_role_uri or h.context):
        zeilen.append(_OHNE_ZIELGRUPPE)
    if h.include:
        zeilen.append(f"Unbedingt aufnehmen: {'; '.join(map(one_line, h.include))}")
    if h.exclude:
        zeilen.append(f"Ausschließen: {'; '.join(map(one_line, h.exclude))}")
    zeilen.append(_ordnung_zeile(req, preset_order))
    zeilen.append(_form_zeile(req, exp))
    if s.extra_topics and req.mode == Mode.create and req.use_case == UseCase.topic:
        extras = ", ".join(f"„{EXTRA_TITLES[e]}“ ({_EXTRA_ORT[e]})" for e in s.extra_topics)
        zeilen.append("Zusatzthemen auf der Hauptebene (zählen zur Gesamtzahl der Hauptebene "
                      f"dazu, samt Unterthemen): {extras}")
    w = h.description_length
    lo, hi = max(20, int(w * 0.75)), int(w * 1.2)
    zeilen.append(f"Beschreibungen: {lo} bis {hi} Wörter (Ziel {w} Wörter) je Knoten, auch auf "
                  "der untersten Ebene")
    zeilen.append(f"Sprache: {h.language}")
    return "\n".join(zeilen), unbekannt
