"""Deterministische Attrappe für ``LlmJson`` (TE-5): keine echten LLM-Aufrufe.

Je Schritt eine Antwort: ein dict, eine Funktion ``user -> dict`` oder eine Ausnahme. Ohne
eigene Antwort gelten die Vorgaben unten (Beschreiben, Zuordnen); fehlt beides, scheitert der
Schritt mit :class:`LlmSchrittFehler` (wie ein ausgefallenes Modell).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from boerdi.themenbaum_v2.verfahren import LlmSchrittFehler

_KEY_ZEILE = re.compile(r"^- key: (\S+)", re.M)
_BAUM_ZEILE = re.compile(r"^(k-[\w-]+): ", re.M)
_ID_ZEILE = re.compile(r"^- id: ([^\s|]+)", re.M)


def keys_im_paket(user: str) -> list[str]:
    return _KEY_ZEILE.findall(user.split("## Knoten", 1)[-1])


def beschreibe(user: str) -> dict[str, Any]:
    return {"nodes": [{"key": k, "description": f"{k} erklärt " + "Sache " * 36 + "kurz.",
                       "keywords": ["Begriff", k.removeprefix("k-")]}
                      for k in keys_im_paket(user)]}


def baum_keys(user: str) -> list[str]:
    return _BAUM_ZEILE.findall(user.split("## Inhalte", 1)[0])


def ids_im_paket(user: str) -> list[str]:
    return _ID_ZEILE.findall(user.split("## Inhalte", 1)[-1])


def ordne_erstem_zu(user: str) -> dict[str, Any]:
    erster = baum_keys(user)[0]
    return {"items": [{"id": i, "nodes": [{"key": erster, "confidence": 0.9}]}
                      for i in ids_im_paket(user)]}


VORGABEN: dict[str, Any] = {"describe_nodes": beschreibe, "assign_contents": ordne_erstem_zu}


class Attrappe:
    def __init__(self, **antworten: Any) -> None:
        self.antworten = {**VORGABEN, **antworten}
        self.aufrufe: list[tuple[str, str, str]] = []

    async def __call__(self, schritt: str, system: str, user: str, modell: type[BaseModel],
                       max_tokens: int) -> BaseModel:
        self.aufrufe.append((schritt, system, user))
        antwort = self.antworten.get(schritt)
        if antwort is None:
            raise LlmSchrittFehler(schritt, "unavailable")
        if isinstance(antwort, BaseException):
            raise antwort
        wert = antwort(user) if isinstance(antwort, Callable) else antwort
        return modell.model_validate(wert)

    def zahl(self, schritt: str) -> int:
        return sum(1 for s, _, _ in self.aufrufe if s == schritt)

    def users(self, schritt: str) -> list[str]:
        return [u for s, _, u in self.aufrufe if s == schritt]


def plan(*haupt: tuple[str, list[str]], order: str = "Themenfelder") -> dict[str, Any]:
    """Antwort für ``plan_structure``: (Titel, [Kindtitel]) je Hauptthema."""
    return {"order": order, "levels": ["Themenfeld", "Thema"], "rationale": "weil",
            "description": "Ein Baum zum Thema.",
            "main_topics": [{"title": t, "shorttitle": t[:20],
                             "children": [{"title": c, "shorttitle": c[:20]} for c in kinder]}
                            for t, kinder in haupt]}


def alle_knoten(antwort: dict[str, Any]) -> list[dict[str, Any]]:
    aus: list[dict[str, Any]] = []
    stapel = list(antwort["collection"])
    while stapel:
        k = stapel.pop(0)
        aus.append(k)
        stapel[0:0] = k.get("subcollections", [])
    return aus


def titel(antwort: dict[str, Any]) -> list[str]:
    return [k["title"] for k in alle_knoten(antwort)]


def je_titel(antwort: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {k["title"]: k for k in alle_knoten(antwort)}


def codes(antwort: dict[str, Any]) -> list[str]:
    return [w["code"] for w in antwort["warnings"]]


Antwort = Callable[[str], dict[str, Any]]
