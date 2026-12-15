"""Was jeder Schritt eines Laufs braucht: Sprachmodell, Frist, Anfragekontext, Warnungen.

Nach ``app/pipeline/run_context.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0). Dazu die
Grenzen: die Formregeln des Generators, aber nie über die Deckel des Chatbots
(``ui_module/strukturentwurf``) hinaus.

TV-1 (Plan 2026-12-15, NV-9) — was der alte Dienst konnte: höchstens :func:`parallel` Aufrufe je
Lauf zugleich (Nutzer 15.12.: bis 10; die Schritte sammeln ihre Pakete mit ``asyncio.gather``),
ein vorübergehender Fehler des Anbieters wird einmal wiederholt (``themenbaum_v2.wiederholen``),
und die Vorgaben des Ablaufs stehen als eigener Systemteil hinter ``system.md`` — der Anfang
bleibt so für alle Läufe gleich (Prompt-Cache), und die Vorgaben mischen sich nie unter die Daten
der Person.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Final

from pydantic import BaseModel

from boerdi.services import llm_parallel
from boerdi.themenbaum_v2 import wiederholen
from boerdi.themenbaum_v2.schema import ServiceWarning
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.llm import LlmJson
from boerdi.ui_module import strukturentwurf as se

#: Generator ``MAX_TREE_DEPTH`` (höchstens 4) — der Chatbot trägt ebenfalls 4.
MAX_TIEFE: Final = min(4, se.HOECHSTE_TIEFE)
#: Generator ``MAX_NODES_PER_LEVEL`` 20 — oben deckelt der Chatbot bei 30, je Knoten bei 15.
MAX_OBEN: Final = min(20, se.HOECHSTENS_OBEN)
MAX_KINDER: Final = min(20, se.HOECHSTENS_KINDER)
MAX_KNOTEN: Final = se.HOECHSTENS_KNOTEN
#: Eingabebäume (``current_tree``, ``folders``) wie beim Generator höchstens so groß.
MAX_EINGABE_KNOTEN: Final = 10_000
ITEMS_INLINE_MAX: Final = 500
#: Ziellänge der Beschreibungen ohne Angabe (Generator: 60) — 300 Zeichen sind gut 40 Wörter.
BESCHREIBUNG_WOERTER: Final = 40
GENERATOR_VERSION: Final = "boerdi-lokal-1"
_MINDEST_REST_S: Final = 1.0
#: TV-1: höchstens so viele Aufrufe je Lauf zugleich. Nutzer 15.12.: bis 10 parallel (das alte
#: Verfahren hatte 5). Darüber gilt weiter der Anbieter-Deckel (:func:`parallel`).
PARALLEL: Final = 10
#: TV-1: Überschrift der Vorgaben im Systemteil — derselbe Satz wie im alten Verfahren
#: (``strukturentwurf_prompt.nachrichten``).
VORGABEN_KOPF: Final = ("Vorgaben der Redaktion für diesen Ablauf (sie gehen den allgemeinen "
                        "Regeln vor, nicht dem Antwortformat):\n")


def parallel() -> int:
    """Eigene Parallelität: höchstens :data:`PARALLEL`, höchstens die Hälfte des Anbieter-Deckels
    (``LLM_MAX_CONCURRENCY``, Vorgabe 20 → 10; AcademicCloud 2 → 1) — ein Lauf belegt nie alle
    Plätze des Chats (wie bisher)."""
    return min(PARALLEL, max(1, llm_parallel.anbieter_deckel() // 2))


@dataclass(frozen=True)
class ExplicitShape:
    depth: bool = False
    main_topics: bool = False
    children: bool = False


@dataclass
class Lauf:
    llm: LlmJson
    deadline: float                     # ``time.monotonic()``-Zeitpunkt
    context: str = ""                   # gleicher Anfangsteil aller Prompts dieser Anfrage
    explicit_shape: ExplicitShape = field(default_factory=lambda: ExplicitShape(True, True, True))
    shape_sent: bool = True
    preset_order: str | None = None
    warnings: list[ServiceWarning] = field(default_factory=list)
    llm_calls: int = 0
    failed_calls: int = 0
    #: TV-1: Vorgaben des Ablaufs (Text der Redaktion, nie der Person) — Systemteil, s. Modulkopf
    vorgaben: str = ""
    sperre: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(parallel()))

    def remaining(self) -> float:
        return self.deadline - time.monotonic()

    def expired(self) -> bool:
        return self.remaining() <= 0

    def system(self) -> str:
        """Der Systemteil jedes Aufrufs: ``system.md``, dahinter die Vorgaben (falls da)."""
        if vorgaben := self.vorgaben.strip():
            return f"{prompts.system()}\n\n{VORGABEN_KOPF}{vorgaben}"
        return prompts.system()

    def warn(self, code: str, message: str, key: str | None = None,
             step: str | None = None) -> None:
        self.warnings.append(ServiceWarning(code=code, message=message, key=key, step=step))

    def warn_einmal(self, code: str, message: str, step: str | None = None) -> None:
        """TV-4b: dieselbe Warnung nur einmal (Hilfen, die mehrere Schritte rufen)."""
        if not any(w.code == code and w.message == message for w in self.warnings):
            self.warn(code, message, step=step)

    async def complete_json[M: BaseModel](self, step: str, user: str, model: type[M], *,
                                          max_tokens: int = 4000) -> M:
        """Ein JSON-Aufruf innerhalb der Frist. Jede Störung wird zu :class:`LlmSchrittFehler`,
        damit die Schritte einheitlich ausweichen können."""
        rest = self.remaining()
        if rest < _MINDEST_REST_S:
            raise LlmSchrittFehler(step, "deadline")
        self.llm_calls += 1
        system = self.system()
        try:
            # Das Warten auf einen Platz zählt zur Frist (wie ``strukturentwurf_lauf._gesperrt``)
            async with asyncio.timeout(rest), self.sperre:
                antwort = await wiederholen.einmal_wiederholt(
                    lambda: self.llm(step, system, user, model, max_tokens), self.remaining,
                    _MINDEST_REST_S)
        except LlmSchrittFehler:
            self.failed_calls += 1
            raise
        except TimeoutError as exc:
            self.failed_calls += 1
            raise LlmSchrittFehler(step, "deadline") from exc
        except Exception as exc:  # noqa: BLE001 — Art ins Ergebnis, nie Inhalt
            self.failed_calls += 1
            raise LlmSchrittFehler(step, type(exc).__name__) from exc
        if not isinstance(antwort, model):
            try:
                antwort = model.model_validate(antwort)
            except ValueError as exc:     # pydantic.ValidationError; Inhalt nie ins Ergebnis
                self.failed_calls += 1
                raise LlmSchrittFehler(step, "invalid") from exc
        return antwort
