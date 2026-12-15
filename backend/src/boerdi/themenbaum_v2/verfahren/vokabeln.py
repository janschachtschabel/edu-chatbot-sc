"""Bezeichnungen der Vokabular-URIs für das Verfahren — aus dem Schnappschuss des Chatbots.

Nach ``app/vocab/labels.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0); die Daten liefert
:mod:`boerdi.themenbaum_v2.vokabular` (derselbe Schnappschuss wie im Generator).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from functools import cache
from typing import Any

from boerdi.themenbaum_v2 import vokabular

_SCHEMATA = ("discipline", "educationalContext", "hochschulfaechersystematik",
             "intendedEndUserRole")


@cache
def _alle() -> dict[str, str]:
    aus: dict[str, str] = {}
    for name in _SCHEMATA:
        aus.update(vokabular._schema(name)["labels"])  # noqa: SLF001 — derselbe Schnappschuss
    return aus


def caller_label(uri: str, caller: Mapping[str, str] | None) -> str | None:
    """Die eigene Bezeichnung der Anfrage (``frame.labels``), Schreibweisen wie im Schnappschuss."""
    if not caller:
        return None
    ziel = vokabular.normalisiert(uri)
    return next((n for g, n in caller.items() if vokabular.normalisiert(g) == ziel), None)


def label(uri: str, caller: Mapping[str, str] | None = None) -> str | None:
    if not uri:
        return None
    return caller_label(uri, caller) or _alle().get(vokabular.normalisiert(uri))


def is_known(uri: str, caller: Mapping[str, str] | None = None) -> bool:
    return label(uri, caller) is not None


def merge_labels(*schichten: Mapping[str, str]) -> dict[str, str]:
    """Spätere Schichten gewinnen; Schreibweisen derselben URI zählen als eine."""
    zusammen: dict[str, tuple[str, str]] = {}
    for schicht in schichten:
        for uri, name in schicht.items():
            zusammen[vokabular.normalisiert(uri)] = (uri, name)
    return dict(zusammen.values())


def resolve_labels(uris: Iterable[str], caller: Mapping[str, str] | None = None
                   ) -> dict[str, str]:
    aus: dict[str, str] = {}
    for uri in uris:
        if uri not in aus and (name := label(uri, caller)) is not None:
            aus[uri] = name
    return aus


def entries(schema: str, *, max_depth: int | None = None) -> list[dict[str, Any]]:
    daten = vokabular._schema(schema)  # noqa: SLF001
    roh = daten.get("entries") or [
        {"uri": u, "label": n, "depth": 1}
        for u, n in sorted(daten["labels"].items(), key=lambda kv: kv[1])]
    if max_depth is None:
        return list(roh)
    return [e for e in roh if int(e.get("depth", 1)) <= max_depth]
