"""Beschreibungen und Schlagworte in parallelen Paketen zu höchstens 10 Knoten.

Nach ``app/pipeline/steps/describe_nodes.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0). Der Prompt ist bis ``## Knoten`` für alle Pakete gleich (Cache-Präfix samt
Gesamtgliederung, damit jeder Knoten trennscharf zu seinen Nachbarn beschrieben wird).
"""

from __future__ import annotations

import asyncio
import logging

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, path, walk
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schluessel_abgleich import match_keys
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences

logger = logging.getLogger(__name__)

STEP = "describe_nodes"
NODES_MARKER = "## Knoten"
BATCH = 10
EXTRA_LIMIT = 1500


class Described(BaseModel):
    key: str
    description: str
    keywords: list[str] = Field(default_factory=list)


class DescribeResult(BaseModel):
    nodes: list[Described]


def render_tree_outline(roots: list[Node], einzug: int = 0) -> str:
    zeilen: list[str] = []
    for k in roots:
        zeilen.append(f"{'  ' * einzug}- {one_line(k.title)}")
        if k.children:
            zeilen.append(render_tree_outline(k.children, einzug + 1))
    return "\n".join(zeilen)


def _zeile(k: Node, roots: list[Node], extra: dict[str, str]) -> str:
    zeile = f"- key: {k.key} | Pfad: {' > '.join(path(roots, k.key or ''))}"
    if info := extra.get(k.key or ""):
        zeile += f"\n  {one_line(truncate_sentences(info, EXTRA_LIMIT))}"
    return zeile


async def _paket(paket: list[Node], praefix: str, roots: list[Node], lauf: Lauf,
                 extra: dict[str, str], woerter: int) -> None:
    zeilen = "\n".join(_zeile(k, roots, extra) for k in paket)
    tokens = min(16000, 600 + len(paket) * (int(woerter * 1.8) + 80))
    antwort = await lauf.complete_json(STEP, f"{praefix}{NODES_MARKER}\n{zeilen}",
                                       DescribeResult, max_tokens=tokens)
    je_key = {k.key: k for k in paket if k.key}
    baum = {k.key for k, _, _ in walk(roots) if k.key}
    passend = match_keys([n.key for n in antwort.nodes], list(je_key), elsewhere=baum)
    unbekannt: list[str] = []
    for i, n in enumerate(antwort.nodes):
        if i in passend:
            k = je_key[passend[i]]
            k.description = n.description.strip()
            k.keywords = n.keywords
        else:
            unbekannt.append(n.key.strip())
    fehlt = [k for k in paket if not k.description]
    if unbekannt and fehlt:
        lauf.warn("DESCRIBE_UNKNOWN_KEY",
                  f"{len(unbekannt)} unbekannte Knotenschlüssel bei Beschreibungen verworfen "
                  f"(z. B. {', '.join(unbekannt[:3])}); {len(fehlt)} Knoten dieses Abschnitts "
                  "bleiben ohne Beschreibung.", fehlt[0].key, STEP)
    elif unbekannt:
        logger.debug("Themenbaum v2: %d überzählige Beschreibungen verworfen", len(unbekannt))


def _ausgewogen(ziele: list[Node], hoechstens: int) -> list[list[Node]]:
    zahl = (len(ziele) + hoechstens - 1) // hoechstens
    basis, rest = divmod(len(ziele), zahl)
    pakete, start = [], 0
    for i in range(zahl):
        groesse = basis + (1 if i < rest else 0)
        pakete.append(ziele[start: start + groesse])
        start += groesse
    return pakete


async def describe_nodes(targets: list[Node], roots: list[Node], lauf: Lauf, *,
                         description_length: int = 60,
                         extra: dict[str, str] | None = None) -> set[str]:
    """Beschreibung und Schlagworte der Ziele füllen (Schlüssel müssen vergeben sein).
    Gibt die Schlüssel gescheiterter Pakete zurück (schon gemeldet)."""
    if not targets:
        return set()
    praefix = prompts.render(STEP, context=lauf.context,
                             outline=render_tree_outline(roots) or "(leer)",
                             nodes="").rstrip() + "\n\n"
    pakete = _ausgewogen(targets, BATCH)
    ergebnisse = await asyncio.gather(
        *(_paket(p, praefix, roots, lauf, extra or {}, description_length) for p in pakete),
        return_exceptions=True)
    frist = False
    gescheitert: set[str] = set()
    for paket, ergebnis in zip(pakete, ergebnisse, strict=True):
        if isinstance(ergebnis, LlmSchrittFehler):
            gescheitert.update(k.key for k in paket if k.key)
            if ergebnis.grund == "deadline":
                frist = True
            else:
                lauf.warn("DESCRIBE_FAILED",
                          f"{len(paket)} Beschreibungen konnten nicht erzeugt werden.",
                          paket[0].key, STEP)
        elif isinstance(ergebnis, BaseException):
            raise ergebnis
    if frist:
        lauf.warn("DEADLINE_EXCEEDED", "Die Frist ist abgelaufen; einige Beschreibungen fehlen.",
                  step=STEP)
    return gescheitert
