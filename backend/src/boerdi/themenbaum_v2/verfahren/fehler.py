"""Fehler des Verfahrens (statt der HTTP-Fehler des Generators, ``app/errors.py``).

Herkunft: Themenbaumgenerator ``topic-tree-generator-11-2026`` (``854ec1d``, Apache-2.0),
für den Chatbot umgeschrieben. Kein Fehler trägt Prompt- oder Antwortinhalte.
"""

from __future__ import annotations

from typing import Any


class AnfrageFehler(ValueError):
    """Die Anfrage passt nicht (beim Generator HTTP 422). ``code`` wie dort."""

    def __init__(self, code: str, nachricht: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(f"{code}: {nachricht}")
        self.code = code
        self.nachricht = nachricht
        self.details = details or {}


class LlmSchrittFehler(Exception):
    """Ein Schritt bekam keine verwertbare Antwort. ``grund``: deadline, invalid_output,
    unavailable, … — nie Inhalt."""

    def __init__(self, schritt: str, grund: str) -> None:
        super().__init__(f"LLM-Schritt {schritt!r} gescheitert: {grund}")
        self.schritt = schritt
        self.grund = grund


class VerfahrenFehler(RuntimeError):
    """Der Lauf brachte keinen Baum (beim Generator ``LLM_UNAVAILABLE``, HTTP 502/503)."""

    def __init__(self, code: str, nachricht: str, schritt: str | None = None,
                 grund: str | None = None) -> None:
        super().__init__(f"{code}: {nachricht}")
        self.code = code
        self.nachricht = nachricht
        self.schritt = schritt
        self.grund = grund
