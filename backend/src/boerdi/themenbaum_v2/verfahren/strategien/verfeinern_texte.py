"""``describe`` im refine: Vorgaben für das Beschreiben und Meldungen, wenn es ausblieb; ein
``edit`` der Person gewinnt immer gegen ein Neuschreiben.

Nach ``app/pipeline/strategies/refine_describe.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0).
"""

from __future__ import annotations

from boerdi.themenbaum_v2.schema import BESCHREIBUNG, SCHLAGWORTE, ChangeOp, ChangeRecord
from boerdi.themenbaum_v2.schema_anfrage import Change
from boerdi.themenbaum_v2.verfahren.baum import Node, index
from boerdi.themenbaum_v2.verfahren.ergebnis import StrategyResult
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.text import one_line


def describe_hints(changes: list[Change], applied: list[ChangeRecord]) -> dict[str, str]:
    erledigt = {r.key for r in applied if r.op == ChangeOp.describe}
    hinweise: dict[str, list[str]] = {}
    for c in changes:
        if c.op == ChangeOp.describe and c.key in erledigt and c.hint and c.hint.strip():
            hinweise.setdefault(c.key, []).append(one_line(c.hint))
    return {k: f"Vorgabe für die Beschreibung: {' / '.join(t)}" for k, t in hinweise.items()}


def drop_vanished_describes(roots: list[Node], result: StrategyResult, lauf: Lauf) -> None:
    """Ein späteres remove/merge/split nahm den Knoten weg: sein describe fand nicht statt."""
    da = set(index(roots))
    behalten: list[ChangeRecord] = []
    for r in result.changes:
        if r.op == ChangeOp.describe and r.key not in da:
            lauf.warn("CHANGE_REJECTED", f"Änderung describe nicht umgesetzt: {r.key} gibt es nach "
                      "den späteren Änderungen nicht mehr.", r.key, "apply_changes")
        else:
            behalten.append(r)
    result.changes[:] = behalten


def edited_texts(changes: list[Change], applied: list[ChangeRecord]) -> dict[str, set[str]]:
    erledigt = {r.key for r in applied if r.op == ChangeOp.edit}
    aus: dict[str, set[str]] = {}
    for c in changes:
        if c.op != ChangeOp.edit or c.key not in erledigt or c.properties is None:
            continue
        felder = {f for f, p in (("description", BESCHREIBUNG), ("keywords", SCHLAGWORTE))
                  if c.properties.werte(p)}
        if felder and c.key:
            aus.setdefault(c.key, set()).update(felder)
    return aus


def reject_describes_of_edited(edited: dict[str, set[str]], result: StrategyResult,
                               lauf: Lauf) -> set[str]:
    behalten: list[ChangeRecord] = []
    abgelehnt: set[str] = set()
    for r in result.changes:
        if r.op == ChangeOp.describe and r.key in edited:
            abgelehnt.add(r.key)
            lauf.warn("CHANGE_REJECTED", f"Änderung describe nicht umgesetzt: Beschreibung oder "
                      f"Schlagworte von {r.key} wurden im selben Aufruf mit edit gesetzt.",
                      r.key, "apply_changes")
        else:
            behalten.append(r)
    result.changes[:] = behalten
    return abgelehnt


def keep_edited_texts(roots: list[Node], edited: dict[str, set[str]]
                      ) -> dict[str, dict[str, object]]:
    knoten = index(roots)
    return {k: {f: list(getattr(knoten[k], f)) if f == "keywords" else getattr(knoten[k], f)
                for f in felder}
            for k, felder in edited.items() if k in knoten}


def restore_edited_texts(roots: list[Node], gesichert: dict[str, dict[str, object]]) -> None:
    knoten = index(roots)
    for k, felder in gesichert.items():
        for name, wert in felder.items():
            if k in knoten:
                setattr(knoten[k], name, wert)


def described_before(targets: list[Node], refresh: set[str], edited: dict[str, set[str]]
                     ) -> dict[str, str]:
    return {k.key: k.description for k in targets
            if k.key and k.key in refresh and "description" not in edited.get(k.key, set())
            and k.description}


def warn_not_described(roots: list[Node], vorher: dict[str, str], gescheitert: set[str],
                       lauf: Lauf) -> None:
    knoten = index(roots)
    for k, alt in vorher.items():
        n = knoten.get(k)
        if n is not None and n.description == alt and k not in gescheitert:
            lauf.warn("DESCRIBE_FAILED", f"{k} wurde nicht neu beschrieben; die bisherige "
                      "Beschreibung bleibt.", k, "describe_nodes")
